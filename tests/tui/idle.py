"""Idle output: with no input, Kite writes nothing to the terminal. A
repaint of an unchanged frame is about 5 KB, so a once-a-second tick that
repaints costs over 10 KB/s on an idle editor (and wakes a remote terminal).

The run starts Kite on a file, lets the start-up work end (the file read, the
git and history reads), then counts the bytes written in 5 s with no input.
Both ways the size is known are checked: KITE_SIZE fixed, and the real
terminal size from the runtime (`Sub.terminalSize`). Then a resize and a change of
the file on disk must still reach the screen.

Usage: python3 -I tests/tui/idle.py <kite-binary>
"""
import os
import re
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ptykite import PtyKite, reap_all, watchdog  # noqa: E402

failures = []


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what, flush=True)
    if not cond:
        failures.append(what)


def idle_bytes(k, seconds):
    k.buf = b""
    k.read_until(lambda b: False, seconds)
    return len(k.buf)


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-idle-")
    watchdog(240)
    try:
        path = os.path.join(d, "a.txt")
        with open(path, "w") as f:
            f.write("".join(f"line {i}\n" for i in range(200)))
        for fixed in (True, False):
            how = "KITE_SIZE" if fixed else "Sub.terminalSize"
            k = PtyKite(binary, ["a.txt"], d, rows=24, cols=80, fixed_size=fixed)
            check(k.wait_frames(1, contains=b"a.txt", timeout=20), f"{how}: first frame")
            # The start-up work ends within a second or two.
            k.read_until(lambda b: False, 2.5)
            n = idle_bytes(k, 5.0)
            check(n == 0, f"{how}: no output in 5 s with no input (got {n} bytes, {n / 5:.0f} B/s)")
            # A key still repaints.
            k.key(b"j")
            check(any("line" in r for r in k.screen_text()), f"{how}: a key repaints")
            # A key that changes few rows (the terminal painter then writes
            # only those, each ended by ESC[K): the cursor placement at the
            # end of the frame is never followed by an erase, which would
            # clear the cursor's line from the cursor on.
            k.key(b"w")
            k.key(b"w")
            bad = re.search(rb"\x1b\[\d+;\d+H\x1b\[\d q\x1b\[\?25h\x1b\[0m\x1b\[K", k.buf)
            check(bad is None and any("line 1" in r for r in k.screen_text()), f"{how}: no erase after the cursor placement")
            k.close()
        # The size watch still works: a resize reaches the screen.
        k = PtyKite(binary, ["a.txt"], d, rows=20, cols=70, fixed_size=False)
        check(k.wait_frames(1, contains=b"a.txt", timeout=20), "resize: first frame")
        k.read_until(lambda b: False, 2.0)
        k.buf = b""
        k.resize(30, 90)
        ok = k.read_until(lambda b: b.count(b"\x1b[?25h") >= 1 and len(k.last_frame_of(b).split(b"\r\n")) == 30, 5.0)
        check(ok, "a resize still redraws at the new size")
        # A change on disk still reaches the status line of a clean buffer.
        time.sleep(1.1)
        with open(path, "w") as f:
            f.write("changed on disk\n")
        ok = k.read_until(lambda b: b"changed on disk" in k.last_frame_of(b), 8.0)
        check(ok, "a change on disk is still seen (the clean buffer reloads)")
        k.read_until(lambda b: False, 2.5)
        n = idle_bytes(k, 3.0)
        check(n == 0, f"idle again after the reload (got {n} bytes in 3 s)")
        k.close()
    except Exception as e:  # noqa: BLE001
        check(False, f"no exception: {e!r}")
    finally:
        reap_all()
        shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
