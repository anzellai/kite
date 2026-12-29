"""A slow fake `fd` and `rg` for the streaming picker tests.

`install(dir)` writes them into `dir/bin` and returns the environment that
puts them first on PATH. The picker's script finds them with `command -v`,
as it finds the real ones. They write in pieces with pauses, split a name
across two writes (in the middle of a UTF-8 character, and a NUL in the next
write), and wait in a `sleep MARK` child, so a test can see that the picker
shows before the lister ends and that closing it leaves no process.

KITE_FAKE_FD: unset (stream, then wait in `sleep MARK`, then print
`last.txt`), `fail` (stderr and exit 1), `slow` (one name, then wait).
"""
import os
import signal
import subprocess
import time

# Unique to this test run, so pgrep never matches another run's sleep.
MARK = "31%05d.5" % (os.getpid() % 100000)

FD = r"""#!/bin/sh
# A fake fd for the picker tests (tests/e2e/fakelister.py).
case "$KITE_FAKE_FD" in
fail) echo "fd: permission denied" >&2; exit 1 ;;
slow) printf 'first.txt\0'; sleep "$KITE_FAKE_MARK"; exit 0 ;;
esac
printf './a.txt\0b/c\303'
sleep 0.4
printf '\251.txt\0d'
sleep 0.4
printf '.txt\0'
sleep "$KITE_FAKE_MARK"
printf 'last.txt\0'
"""

RG = r"""#!/bin/sh
# A fake rg for the picker tests (tests/e2e/fakelister.py).
printf 't.txt\0002:19:a ze'
sleep 0.3
printf 'ta\r\nu.txt\0001:1:zeta\n'
"""


def install(d, mark=MARK, mode=None):
    b = os.path.join(d, "bin")
    os.makedirs(b, exist_ok=True)
    for name, text in (("fd", FD), ("rg", RG)):
        p = os.path.join(b, name)
        with open(p, "w") as f:
            f.write(text)
        os.chmod(p, 0o755)
    env = {"PATH": b + os.pathsep + os.environ.get("PATH", ""), "KITE_FAKE_MARK": mark}
    if mode:
        env["KITE_FAKE_FD"] = mode
    return env


def marker_pids(mark=MARK):
    """The pids of the fake lister's `sleep MARK`, if any still runs."""
    out = subprocess.run(["pgrep", "-f", "sleep " + mark], capture_output=True, text=True).stdout
    return [int(x) for x in out.split()]


def running(mark=MARK, timeout=5.0):
    """True once a `sleep MARK` runs, waiting up to `timeout` seconds."""
    end = time.time() + timeout
    while not marker_pids(mark):
        if time.time() > end:
            return False
        time.sleep(0.05)
    return True


def tree(d):
    """The processes whose command names `d` or this run's mark, for a
    failure message."""
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,command="], capture_output=True, text=True).stdout
    return [line.strip() for line in out.splitlines() if d in line or MARK in line]


def gone(mark=MARK, timeout=3.0):
    """True when no `sleep MARK` runs, waiting up to `timeout` seconds."""
    end = time.time() + timeout
    while marker_pids(mark):
        if time.time() > end:
            return False
        time.sleep(0.05)
    return True


def reap(mark=MARK):
    """Kill what a failed test left of this run's fake lister."""
    for pid in marker_pids(mark):
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
