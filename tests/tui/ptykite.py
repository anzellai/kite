"""Drive the real kite TUI in a pseudo-terminal.

Every kite frame ends with ESC[?25h (cursor shown at its place), so a key's
latency is the time from write() to that marker.
"""
import fcntl
import os
import pty
import re
import select
import signal
import struct
import subprocess
import termios
import time

FRAME_END = b"\x1b[?25h"
ANSI = re.compile(rb"\x1b\[[0-9;?]*[ -/]*[@-~]")


def rss_kb(pid):
    out = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return int(out) if out else -1


# Every child started, so a failing test can still kill them all (reap_all).
CHILDREN = []


def reap_all():
    """Kill every child that is still running and close its pty."""
    for k in CHILDREN:
        if k.exit_code is None:
            k.signal(signal.SIGKILL)
    for k in CHILDREN:
        if k.exit_code is None:
            k.kill(5.0)
        try:
            os.close(k.fd)
        except OSError:
            pass


def watchdog(seconds):
    """Fail the whole run after `seconds`: SIGALRM raises TimeoutError in the
    main thread, so the test's `finally` still kills the children."""
    def fire(signum, frame):
        raise TimeoutError(f"test run took longer than {seconds} s")
    signal.signal(signal.SIGALRM, fire)
    signal.alarm(seconds)


class PtyKite:
    def __init__(self, binary, args, cwd, rows=50, cols=160, env=None, fixed_size=True):
        self.t0 = time.perf_counter()
        e = dict(os.environ)
        e["HOME"] = cwd
        e["XDG_CONFIG_HOME"] = os.path.join(cwd, ".no-config")
        e.pop("KITE_CONFIG", None)
        e.pop("KITE_SIZE", None)
        if fixed_size:
            e["KITE_SIZE"] = f"{rows}x{cols}"
        if env:
            e.update(env)
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(cwd)
            os.execve(binary, [binary] + list(args), e)
        self.pid, self.fd = pid, fd
        self.exit_code = None
        CHILDREN.append(self)
        self.resize(rows, cols)
        self.buf = b""

    def resize(self, rows, cols):
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def read_until(self, pred, timeout=30.0):
        end = time.perf_counter() + timeout
        while True:
            if pred(self.buf):
                return True
            if len(self.buf) > (64 << 20):
                # A child that floods the pty: keep the tail only.
                self.buf = self.buf[-(1 << 20):]
            left = end - time.perf_counter()
            if left <= 0:
                return False
            r, _, _ = select.select([self.fd], [], [], left)
            if r:
                try:
                    chunk = os.read(self.fd, 1 << 20)
                except OSError:
                    return False
                if not chunk:
                    return False
                self.buf += chunk

    def wait_frames(self, n=1, contains=None, timeout=30.0):
        def pred(b):
            if b.count(FRAME_END) < n:
                return False
            if contains is None:
                return True
            return contains in self.last_frame_of(b)
        return self.read_until(pred, timeout)

    @staticmethod
    def last_frame_of(b):
        body = b.rsplit(FRAME_END, 1)[0]
        return body.rsplit(b"\x1b[2J", 1)[-1]

    def last_frame(self):
        return self.last_frame_of(self.buf)

    def screen_text(self):
        return ANSI.sub(b"", self.last_frame()).decode("utf-8", "replace").split("\r\n")

    def key(self, data, frames=1, contains=None, timeout=30.0):
        self.buf = b""
        t = time.perf_counter()
        os.write(self.fd, data)
        ok = self.wait_frames(frames, contains, timeout)
        dt = (time.perf_counter() - t) * 1000.0
        # Kite may draw the same frame twice for one key (a second update
        # stores the editor for the emergency exit); read until the output is
        # quiet so the next key never sees a frame from this one.
        self.drain()
        if not ok:
            raise RuntimeError(f"timeout on key {data!r}; tail={self.buf[-300:]!r}")
        return dt

    def drain(self, quiet=0.04, limit=5.0):
        """Read until the output is quiet for `quiet` seconds, or for at most
        `limit` seconds (a child that never stops writing)."""
        end = time.perf_counter() + limit
        while time.perf_counter() < end:
            r, _, _ = select.select([self.fd], [], [], quiet)
            if not r:
                return
            try:
                chunk = os.read(self.fd, 1 << 20)
            except OSError:
                return
            if not chunk:
                return
            self.buf += chunk

    def typed(self, data, timeout=30.0):
        """Send bytes one key at a time, waiting for a frame after each."""
        for b in data:
            self.key(bytes([b]), timeout=timeout)

    def wait_exit(self, timeout=5.0):
        """The exit code, or None when the child is still running after
        `timeout` seconds. The pty is drained meanwhile, so a child that is
        writing never blocks on a full pty. Never blocks for longer."""
        if self.exit_code is not None:
            return self.exit_code
        end = time.time() + timeout
        while True:
            self.read_until(lambda b: False, 0.05)
            self.buf = self.buf[-65536:]
            try:
                pid, status = os.waitpid(self.pid, os.WNOHANG)
            except ChildProcessError:
                self.exit_code = -1
                return self.exit_code
            if pid:
                self.exit_code = os.waitstatus_to_exitcode(status)
                return self.exit_code
            if time.time() >= end:
                return None

    def signal(self, sig):
        try:
            os.kill(self.pid, sig)
        except ProcessLookupError:
            pass

    def kill(self, timeout=10.0):
        """SIGKILL the child and reap it, draining the pty while waiting (a
        child stuck writing to a full pty cannot finish exiting otherwise).
        Gives up after `timeout` seconds; never blocks forever."""
        self.signal(signal.SIGKILL)
        return self.wait_exit(timeout)

    def close(self, timeout=10.0):
        """Quit with :q!, else kill. Esc goes alone and the frame is awaited
        first: the runtime reads ESC followed at once by ':' as Alt-:."""
        if self.exit_code is None:
            try:
                self.buf = b""
                os.write(self.fd, b"\x1b")
                self.wait_frames(1, timeout=1.0)
                self.drain(limit=1.0)
                os.write(self.fd, b":q!\r")
            except OSError:
                pass
            if self.wait_exit(3.0) is None:
                self.kill(timeout)
        try:
            os.close(self.fd)
        except OSError:
            pass
