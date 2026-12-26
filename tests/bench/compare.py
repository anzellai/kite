"""Drive any terminal editor in a pty and measure it the same way.

Usage:
  python3 -B -I tests/bench/compare.py --make DIR
      write small.txt, lines-200k.txt and line-10mb.txt into DIR
  python3 -B -I tests/bench/compare.py NAME FILE [--runs 5] [--keys 100] [--warmup 1] -- CMD [ARGS...]
      start CMD ARGS FILE in a pty, measure, print one JSON line per run
      and a median line (after one warm-up run that is not counted)

What it measures, for every editor alike:
  start-up   time from fork() to the first output that, with the escape
             sequences taken out, holds the marker word that starts the file
  rss        resident memory 1 s after the first paint, summed over the
             editor's process and every process under it (Neovim runs its
             TUI and its core as two processes)
  key        Insert mode (`i`), then a `z` per key: the time from write() to
             the first output that holds a `z` with the escapes taken out.
             The files hold no `z`, and no editor's status line has one.
             After each key the harness waits until the output is quiet for
             40 ms, so a key never sees the output of the key before it.

The pty is 50 rows by 160 columns, TERM=xterm-256color. HOME and
XDG_CONFIG_HOME point at an empty temporary directory, so each editor runs
with its default config. The harness answers the terminal queries an editor
may wait for at start-up (device status, primary device attributes, cursor
position, background colour), so no editor waits for a timeout that a real terminal
would never cause.
"""
import fcntl
import json
import os
import pty
import random
import re
import select
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import tempfile
import termios
import time

MARKER = b"KITEBENCHSTART"
WORDS = "alpha beta gamma delta kite buffer model view editor chunk array line".split()
ROWS, COLS = 50, 160
# The queries the harness answers, as a terminal would.
QUERIES = [
    (b"\x1b[5n", "DSR status"),
    (b"\x1b[c", "DA1"),
    (b"\x1b[0c", "DA1"),
    (b"\x1b[6n", "cursor position"),
    (b"\x1b]11;?", "background colour"),
    (b"\x1b]10;?", "foreground colour"),
]
ESC_SEQ = re.compile(
    rb"\x1b\[[0-9;?<>=!:$ ]*[@-~]"          # CSI
    rb"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC
    rb"|\x1bP[^\x1b]*\x1b\\"                 # DCS
    rb"|\x1b[()*+][0-9A-Za-z]"               # charset
    rb"|\x1b[0-9A-Za-z=>\\]"                 # two-byte escapes
)


def make(d):
    os.makedirs(d, exist_ok=True)
    rnd = random.Random(1)

    def line():
        return " ".join(rnd.choice(WORDS) for _ in range(7)).ljust(49)[:49]

    with open(os.path.join(d, "small.txt"), "w") as f:
        f.write(MARKER.decode() + " " + line() + "\n")
        for _ in range(99):
            f.write(line() + "\n")
    with open(os.path.join(d, "lines-200k.txt"), "w") as f:
        f.write(MARKER.decode() + " " + line() + "\n")
        for _ in range(199999):
            f.write(line() + "\n")
    with open(os.path.join(d, "line-10mb.txt"), "w") as f:
        parts = [MARKER.decode()]
        size = len(MARKER)
        while size < 10_000_000:
            w = rnd.choice(WORDS)
            parts.append(w)
            size += len(w) + 1
        f.write(" ".join(parts) + "\n")
    for n in ("small.txt", "lines-200k.txt", "line-10mb.txt"):
        p = os.path.join(d, n)
        print(n, os.path.getsize(p), "bytes", sum(1 for _ in open(p, "rb")), "lines")


def tree_rss_kb(root):
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,rss="], capture_output=True, text=True).stdout
    kids, rss = {}, {}
    for row in out.splitlines():
        parts = row.split()
        if len(parts) != 3:
            continue
        pid, ppid, r = (int(x) for x in parts)
        kids.setdefault(ppid, []).append(pid)
        rss[pid] = r
    total, count, todo = 0, 0, [root]
    while todo:
        p = todo.pop()
        if p in rss:
            total += rss[p]
            count += 1
        todo.extend(kids.get(p, []))
    return total, count


class Pty:
    def __init__(self, argv, cwd, home):
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": home,
            "XDG_CONFIG_HOME": os.path.join(home, ".config"),
            "XDG_CACHE_HOME": os.path.join(home, ".cache"),
            "XDG_DATA_HOME": os.path.join(home, ".local", "share"),
            "XDG_STATE_HOME": os.path.join(home, ".local", "state"),
            "TERM": "xterm-256color",
            "LANG": "en_US.UTF-8",
            "LC_ALL": "en_US.UTF-8",
        }
        # The Helix wrapper from nixpkgs sets its runtime itself; nothing else
        # is passed through, so no user config reaches any editor.
        self.t0 = time.perf_counter()
        pid, fd = pty.fork()
        if pid == 0:
            try:
                fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
                os.chdir(cwd)
                os.execvpe(argv[0], argv, env)
            finally:
                os._exit(127)
        self.pid, self.fd = pid, fd
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
        self.buf = b""
        self.answered = 0
        self.seen = set()

    def answer(self, chunk):
        """Reply to the queries a terminal would answer."""
        for q, label in QUERIES:
            if q in chunk:
                self.seen.add(label)
        replies = b""
        replies += b"\x1b[0n" * chunk.count(b"\x1b[5n")
        replies += b"\x1b[?62;22c" * chunk.count(b"\x1b[c")
        replies += b"\x1b[?62;22c" * chunk.count(b"\x1b[0c")
        replies += b"\x1b[1;1R" * chunk.count(b"\x1b[6n")
        replies += b"\x1b]11;rgb:1e1e/1e1e/2e2e\x1b\\" * chunk.count(b"\x1b]11;?")
        replies += b"\x1b]10;rgb:cdcd/d6d6/f4f4\x1b\\" * chunk.count(b"\x1b]10;?")
        if replies:
            self.answered += 1
            os.write(self.fd, replies)

    def read_some(self, timeout):
        r, _, _ = select.select([self.fd], [], [], max(0.0, timeout))
        if not r:
            return None
        try:
            chunk = os.read(self.fd, 1 << 20)
        except OSError:
            return b""
        self.answer(chunk)
        return chunk

    def wait_text(self, needle, timeout):
        """Wait until the output since the last reset shows `needle` once the
        escapes are taken out. True, or False on a timeout or an exit."""
        end = time.perf_counter() + timeout
        while True:
            if needle in ESC_SEQ.sub(b"", self.buf[-(1 << 16):]):
                return True
            left = end - time.perf_counter()
            if left <= 0:
                return False
            chunk = self.read_some(left)
            if chunk == b"":
                return False
            if chunk:
                self.buf += chunk
                if len(self.buf) > (8 << 20):
                    self.buf = self.buf[-(1 << 20):]

    def drain(self, quiet=0.04, limit=5.0):
        end = time.perf_counter() + limit
        while time.perf_counter() < end:
            chunk = self.read_some(quiet)
            if not chunk:
                return

    def key(self, data, needle, timeout=30.0):
        self.buf = b""
        t = time.perf_counter()
        os.write(self.fd, data)
        ok = self.wait_text(needle, timeout)
        dt = (time.perf_counter() - t) * 1000.0
        self.drain()
        if not ok:
            raise RuntimeError(f"no echo of {data!r}; tail={self.buf[-200:]!r}")
        return dt

    def close(self):
        try:
            os.write(self.fd, b"\x1b")
            self.drain(0.2, 1.0)
            os.write(self.fd, b":q!\r")
        except OSError:
            pass
        end = time.time() + 5
        while time.time() < end:
            self.read_some(0.05)
            pid, _ = os.waitpid(self.pid, os.WNOHANG)
            if pid:
                break
        else:
            # Only the process this harness started, and its children.
            out = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout
            kids = {}
            for row in out.splitlines():
                a, b = (int(x) for x in row.split())
                kids.setdefault(b, []).append(a)
            todo, mine = [self.pid], []
            while todo:
                p = todo.pop()
                mine.append(p)
                todo.extend(kids.get(p, []))
            for p in mine:
                try:
                    os.kill(p, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            os.waitpid(self.pid, 0)
        try:
            os.close(self.fd)
        except OSError:
            pass


def one_run(cmd, src, nkeys):
    home = tempfile.mkdtemp(prefix="edbench-home-")
    work = tempfile.mkdtemp(prefix="edbench-work-")
    for sub in (".config", ".cache", ".local/share", ".local/state"):
        os.makedirs(os.path.join(home, sub), exist_ok=True)
    name = os.path.basename(src)
    shutil.copy(src, os.path.join(work, name))
    p = Pty(cmd + [name], work, home)
    try:
        if not p.wait_text(MARKER, 120):
            raise RuntimeError(f"never painted the file; tail={p.buf[-300:]!r}")
        startup = (time.perf_counter() - p.t0) * 1000.0
        p.drain(0.2, 10.0)
        time.sleep(1.0)
        p.drain(0.05, 1.0)
        rss, procs = tree_rss_kb(p.pid)
        p.key(b"i", b"", 5)  # enter Insert mode; any output will do
        time.sleep(0.2)
        p.drain()
        keys = [p.key(b"z", b"z") for _ in range(nkeys)]
        return {
            "startup_ms": startup,
            "rss_mb": rss / 1024.0,
            "procs": procs,
            "key_p50_ms": statistics.median(keys),
            "key_p95_ms": sorted(keys)[int(round(0.95 * (len(keys) - 1)))],
            "answered_queries": p.answered,
            "queries": sorted(p.seen),
        }
    finally:
        p.close()
        shutil.rmtree(home, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)


def main():
    if sys.argv[1] == "--make":
        make(sys.argv[2])
        return
    sep = sys.argv.index("--")
    opts, cmd = sys.argv[1:sep], sys.argv[sep + 1:]
    name, src = opts[0], os.path.abspath(opts[1])
    runs = int(opts[opts.index("--runs") + 1]) if "--runs" in opts else 5
    nkeys = int(opts[opts.index("--keys") + 1]) if "--keys" in opts else 100
    warmup = int(opts[opts.index("--warmup") + 1]) if "--warmup" in opts else 1
    # A warm-up run, not counted: the first start of a binary also pays for
    # reading it from disk (and, on macOS, for checking its signature).
    for _ in range(warmup):
        one_run(cmd, src, 5)
    results = []
    for i in range(runs):
        r = one_run(cmd, src, nkeys)
        r.update({"editor": name, "file": os.path.basename(src), "run": i + 1})
        print(json.dumps(r), flush=True)
        results.append(r)
    med = {k: statistics.median(r[k] for r in results)
           for k in ("startup_ms", "rss_mb", "key_p50_ms", "key_p95_ms")}
    med.update({"editor": name, "file": os.path.basename(src), "median_of": runs,
                "procs": results[-1]["procs"]})
    print(json.dumps(med), flush=True)


if __name__ == "__main__":
    main()
