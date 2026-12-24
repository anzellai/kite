"""Smoke test of the real terminal UI: start, type, save, resize, quit.

Usage: python3 -I tests/tui/smoke.py <kite-binary>
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ptykite import PtyKite  # noqa: E402

failures = []


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what, flush=True)
    if not cond:
        failures.append(what)


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-tui-")
    try:
        with open(os.path.join(d, "a.txt"), "w") as f:
            f.write("first line\nsecond line\n")

        k = PtyKite(binary, ["a.txt"], d, rows=20, cols=70)
        check(k.wait_frames(1, contains=b"a.txt (2 lines)", timeout=20), "starts and draws a Normal-mode frame")
        frame = k.last_frame()
        check(b"\x1b[1 q" in frame, "Normal mode uses a blinking block cursor (ESC[1 q)")
        check(any("first line" in line for line in k.screen_text()), "shows the file")
        k.key(b"i", contains=b" INS ")
        check(b"\x1b[3 q" in k.last_frame(), "Insert mode uses a blinking underline cursor (ESC[3 q)")
        for ch in b"hello ":
            k.key(bytes([ch]))
        check(any("hello first line" in line for line in k.screen_text()), "typing shows on screen")
        k.key(b"\x1b", contains=b" NOR ")
        for ch in b":w":
            k.key(bytes([ch]))
        k.key(b"\r", frames=2, contains=b"written a.txt")
        check(open(os.path.join(d, "a.txt")).read() == "hello first line\nsecond line\n", ":w writes the file")
        k.key(b"x")
        k.key(b"d")
        for ch in b":q":
            k.key(bytes([ch]))
        k.key(b"\r", contains=b"unsaved changes")
        check(True, ":q refuses with unsaved changes")
        for ch in b":q!":
            k.key(bytes([ch]))
        os.write(k.fd, b"\r")
        code = k.wait_exit(5.0)
        check(code == 0, f":q! exits 0 (got {code})")
        check(b"\x1b[0 q" in k.buf, "the cursor shape is reset on exit")
        os.close(k.fd)

        # Resize: no KITE_SIZE, so kite reads `stty size` once a second.
        k = PtyKite(binary, ["a.txt"], d, rows=20, cols=70, fixed_size=False)
        check(k.wait_frames(1, contains=b" NOR ", timeout=20), "starts without KITE_SIZE")
        rows0 = len(k.screen_text())
        k.buf = b""
        k.resize(30, 90)
        ok = k.read_until(lambda b: b.count(b"\x1b[?25h") >= 1 and len(PtyKite.last_frame_of(b).split(b"\r\n")) == 30, 5.0)
        check(rows0 == 20 and ok, f"redraws at the new size after a resize ({rows0} -> 30 rows)")
        k.close()

        # Language server in the terminal UI (gopls from the dev shell).
        if shutil.which("gopls"):
            g = os.path.join(d, "go")
            here = os.path.dirname(os.path.abspath(__file__))
            shutil.copytree(os.path.join(here, "..", "e2e", "lsp-fixtures", "go"), g)
            k = PtyKite(binary, ["main.go"], g, rows=24, cols=90)
            check(k.wait_frames(1, contains=b"gopls  ", timeout=30), "gopls starts: the status line names it")
            k.typed(b":11\r")
            k.typed(b"o")
            k.typed(b"unused := 3")
            k.key(b"\x1b", contains=b" NOR ")
            check(k.read_until(lambda b: b"E1" in PtyKite.last_frame_of(b), 30.0), "a diagnostic arrives: E1 in the status line")
            check(any("\u25cf" in line and "unused := 3" in line for line in k.screen_text()), "the gutter sign is on the line")
            k.typed(b"o")
            k.typed(b"fmt.Pri")
            check(k.read_until(lambda b: b"Println" in PtyKite.last_frame_of(b), 30.0), "completion opens after a pause while typing")
            k.typed(b"\t")
            check(any("fmt.Println" in line for line in k.screen_text()), "Tab accepts the completion")
            k.key(b"\x1b", contains=b" NOR ")
            k.typed(b"xd")
            k.typed(b":13\rfD;gd")
            check(k.read_until(lambda b: b"util.go" in PtyKite.last_frame_of(b), 30.0), "gd opens util.go")
            k.typed(b":q!")
            os.write(k.fd, b"\r")
            code = k.wait_exit(10.0)
            check(code == 0, f":q! with a server running exits 0 (got {code})")
            os.close(k.fd)
        else:
            check(False, "gopls is on PATH (run inside the dev shell)")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
