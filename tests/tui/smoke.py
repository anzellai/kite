"""Smoke test of the real terminal UI: start, type, save, resize, quit.

Usage: python3 -I tests/tui/smoke.py <kite-binary>
"""
import os
import shutil
import signal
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


def signal_recovery(binary, d, sig, idle=1.6):
    """An edit, a second of idle (or none), then the signal (a closed terminal
    tab, a kill, an outside SIGINT): Kite saves the unsaved text before it
    exits (`Sub.onQuitSignal`), so a new kite offers it from the recovery
    file even when the signal comes at once after the edit."""
    name = f"sig{int(sig)}-{int(idle * 10)}.txt"
    with open(os.path.join(d, name), "w") as f:
        f.write("first\n")
    k = PtyKite(binary, [name], d, rows=20, cols=70)
    check(k.wait_frames(1, contains=name.encode(), timeout=20), f"starts on {name}")
    k.key(b"A", contains=b" INS ")
    k.typed(b" more")
    k.key(b"\x1b", contains=b" NOR ")
    # Keep reading the pty while waiting, as a terminal does.
    k.read_until(lambda b: False, idle)
    k.signal(sig)
    code = k.wait_exit(10.0)
    want = {signal.SIGHUP: 129, signal.SIGTERM: 143, signal.SIGINT: 130}[sig]
    check(code == want, f"{signal.Signals(sig).name} after {idle} s ends kite (exit {code}, want {want})")
    check(open(os.path.join(d, name)).read() == "first\n", "the file itself is untouched")
    k2 = PtyKite(binary, [name], d, rows=20, cols=70)
    check(k2.wait_frames(1, contains=b":recover", timeout=20), f"after {signal.Signals(sig).name} a new kite offers :recover")
    k2.typed(b":recover\r")
    check(any("first more" in line for line in k2.screen_text()), ":recover loads the unsaved text")
    k2.typed(b":w\r")
    k2.read_until(lambda b: False, 0.5)
    check(open(os.path.join(d, name)).read() == "first more\n", ":w writes it")
    k2.close()


def first_file_is_current(binary, d):
    """`kite b1.txt b2.txt`: the first file is the buffer on screen, every
    time (the reads finish in any order)."""
    with open(os.path.join(d, "b1.txt"), "w") as f:
        f.write("first file\n")
    with open(os.path.join(d, "b2.txt"), "w") as f:
        f.write("second file\n")
    seen = []
    for _ in range(4):
        k = PtyKite(binary, ["b1.txt", "b2.txt"], d, rows=20, cols=70)
        k.wait_frames(1, contains=b" line", timeout=20)
        k.read_until(lambda b: False, 0.4)
        rows = k.screen_text()
        seen.append(("first" if any("first file" in line for line in rows) else "second")
                    + (" 1/2" if any(line.rstrip().endswith("1/2") for line in rows) else " ?/2"))
        k.close()
    check(seen == ["first 1/2"] * 4, f"kite b1.txt b2.txt shows b1.txt, buffer 1/2, every time ({seen})")


def stuck_child_cannot_hang():
    """A child that ignores SIGTERM and SIGHUP and never stops writing: close()
    still returns in bounded time, and the child is reaped. So `make test`
    cannot hang on a child that does not exit."""
    k = PtyKite("/bin/sh", ["-c", "trap '' TERM HUP INT; while :; do echo stuck; done"], tempfile.gettempdir(), rows=10, cols=40)
    k.read_until(lambda b: len(b) > 1000, 5.0)
    t0 = time.time()
    k.close(timeout=10.0)
    took = time.time() - t0
    check(k.exit_code is not None and took < 20, f"close() of a stuck child returns and reaps it ({took:.1f} s, exit {k.exit_code})")
    k = PtyKite("/bin/sh", ["-c", "kill -STOP $$; echo never"], tempfile.gettempdir(), rows=10, cols=40)
    time.sleep(0.3)
    t0 = time.time()
    k.close(timeout=10.0)
    check(k.exit_code is not None and time.time() - t0 < 20, "close() of a stopped child returns and reaps it")


def mouse_paste_and_modes(binary, d):
    """SGR mouse (wheel scrolls, a click moves the cursor), a paste with no
    bracketed-paste marks keeps its own indent, a bracketed paste too, and the
    modes Kite asks for are turned off at exit."""
    name = "mouse.txt"
    with open(os.path.join(d, name), "w") as f:
        f.write("".join(f"row {i:03d}\n" for i in range(1, 101)))
    k = PtyKite(binary, [name], d, rows=20, cols=70)
    check(k.wait_frames(1, contains=b"(100 lines)", timeout=20), "starts on mouse.txt")
    check(b"\x1b[?1006h" in k.buf and b"\x1b[?2004h" in k.buf,
          "the runtime asks for SGR mouse reports and bracketed paste (App.withMouse, App.withPaste)")
    k.key(b"\x1b[<65;10;5M", contains=b"row 004")
    top = [line for line in k.screen_text() if "row " in line][0]
    check("row 004" in top, f"the wheel scrolls three lines ({top.strip()!r})")
    k.key(b"\x1b[<64;10;5M")
    top = [line for line in k.screen_text() if "row " in line][0]
    check("row 001" in top, f"the wheel up scrolls back ({top.strip()!r})")
    k.key(b"\x1b[<0;9;6M")
    k.key(b"\x1b[<0;9;6m")
    status = k.screen_text()[-2]
    check("6:5" in status, f"a click moves the cursor to row 6, column 5 ({status.strip()!r})")
    # A raw paste: one write, no ESC[200~ marks, into an indented line.
    k.key(b"ggO", contains=b" INS ")
    k.key(b"    if x:", contains=b"if x:")
    os.write(k.fd, b"\r        y = 1\r        z = 2\r")
    k.read_until(lambda b: False, 0.6)
    k.key(b"\x1b", contains=b" NOR ")
    k.key(b"\x1b[200~if a:\n    b\x1b[201~")
    k.read_until(lambda b: False, 0.3)
    for ch in b":w":
        k.key(bytes([ch]))
    k.key(b"\r", contains=b"written")
    text = open(os.path.join(d, name)).read().split("\n")
    check(text[:4] == ["    if x:", "        y = 1", "        z = 2", "if a:"] or text[:5] == ["    if x:", "        y = 1", "        z = 2", "", "row 001"],
          f"a raw paste keeps its own indent, not doubled ({text[:5]!r})")
    check(any(l == "    b" for l in text[:8]), f"a bracketed paste is typed as it is ({text[:8]!r})")
    for ch in b":q!":
        k.key(bytes([ch]))
    os.write(k.fd, b"\r")
    k.wait_exit(5.0)
    check(b"\x1b[?1000l" in k.buf and b"\x1b[?2004l" in k.buf, "the mouse and paste modes are off at exit")


def ctrl_z_suspends(binary, d):
    """Ctrl-Z in Kite started from an interactive shell: the shell gets the
    terminal back and prints its prompt; `fg` brings Kite back with the whole
    frame, and a change made to the file meanwhile is seen at once (the
    clean buffer reloads)."""
    name = "susp.txt"
    path = os.path.join(d, name)
    with open(path, "w") as f:
        f.write("before stop\n")
    sh = PtyKite("/bin/bash", ["--norc", "--noprofile", "-i"], d, rows=20, cols=70,
                 env={"PS1": "SH$ ", "KITE_BIN": binary}, fixed_size=False)
    try:
        check(sh.read_until(lambda b: b"SH$ " in b, 10.0), "bash starts with job control")
        sh.buf = b""
        os.write(sh.fd, f'"$KITE_BIN" {name}\r'.encode())
        check(sh.wait_frames(1, contains=b"efore stop", timeout=20), "kite starts from the shell")
        sh.drain(0.3)
        sh.buf = b""
        os.write(sh.fd, b"\x1a")
        ok = sh.read_until(lambda b: b"SH$ " in b, 10.0)
        check(ok and b"\x1b[?1049l" in sh.buf, "Ctrl-Z gives the terminal back: the main screen and the shell prompt")
        with open(path, "w") as f:
            f.write("changed while stopped\n")
        sh.buf = b""
        os.write(sh.fd, b"fg\r")
        ok = sh.read_until(lambda b: b"hanged while stopped" in sh.last_frame_of(b) or b"Stopped" in b, 10.0)
        if ok and b"Stopped" in sh.buf and b"hanged while stopped" not in sh.last_frame_of(sh.buf):
            # Sky runtime bug anzellai/sky#476: one App.suspend sometimes
            # stops twice (about 1 run in 15). Said out loud, then a second
            # fg; the rest of the checks still hold.
            print("  note  the Sky runtime stopped kite a second time after fg (sky#476); fg again", flush=True)
            sh.read_until(lambda b: b"SH$ " in b.rsplit(b"Stopped", 1)[-1], 5.0)
            sh.buf = b""
            os.write(sh.fd, b"fg\r")
            ok = sh.read_until(lambda b: b"hanged while stopped" in sh.last_frame_of(b), 10.0)
        check(ok, "fg brings kite back, and the change on disk shows at once")
        sh.drain(0.3)
        sh.buf = b""
        for ch in b":q":
            sh.key(bytes([ch]))
        os.write(sh.fd, b"\r")
        check(sh.read_until(lambda b: b"SH$ " in b, 10.0), ":q after fg quits back to the shell")
        os.write(sh.fd, b"exit\r")
        sh.wait_exit(5.0)
    finally:
        sh.kill(5.0)


def esc_colon_in_one_read(binary, d):
    """Esc then :w and Enter, all in one write (fast typing or a paste of
    keys): the runtime may read Esc + ':' as Alt-':'. Kite takes an unbound
    Alt key as Esc and then the key, so the file is written."""
    name = "esc.txt"
    with open(os.path.join(d, name), "w") as f:
        f.write("abc\n")
    k = PtyKite(binary, [name], d, rows=20, cols=70)
    check(k.wait_frames(1, contains=name.encode(), timeout=20), "starts on esc.txt")
    k.key(b"i", contains=b" INS ")
    k.typed(b"x")
    os.write(k.fd, b"\x1b:w\r")
    k.read_until(lambda b: b"written" in b, 3.0)
    check(open(os.path.join(d, name)).read() == "xabc\n", "ESC :w Enter in one read writes the file")
    rows = k.screen_text()
    check(any(" NOR " in line for line in rows), "and Kite is back in Normal mode")
    check(not any(":wx" in line or "w\r" in line for line in rows), "no :w typed into the text")
    k.close()


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-tui-")
    watchdog(900)
    try:
        stuck_child_cannot_hang()
        mouse_paste_and_modes(binary, d)
        ctrl_z_suspends(binary, d)
        esc_colon_in_one_read(binary, d)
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

        # Resize: no KITE_SIZE, so kite gets the size from Sub.terminalSize.
        k = PtyKite(binary, ["a.txt"], d, rows=20, cols=70, fixed_size=False)
        check(k.wait_frames(1, contains=b" NOR ", timeout=20), "starts without KITE_SIZE")
        rows0 = len(k.screen_text())
        k.buf = b""
        k.resize(30, 90)
        ok = k.read_until(lambda b: b.count(b"\x1b[?25h") >= 1 and len(k.last_frame_of(b).split(b"\r\n")) == 30, 5.0)
        check(rows0 == 20 and ok, f"redraws at the new size after a resize ({rows0} -> 30 rows)")
        k.close()

        # Ctrl-C is a key in every terminal (App.withCtrlCAsKey): the plain
        # 0x03 byte leaves Insert mode, and in Normal mode toggles the line
        # comment. It never ends Kite. A key in the kitty keyboard protocol
        # (a terminal set to send it) reads the same.
        with open(os.path.join(d, "c.py"), "w") as f:
            f.write("x = 1\ny = 2\n")
        k = PtyKite(binary, ["c.py"], d, rows=20, cols=70)
        check(k.wait_frames(1, contains=b"c.py (2 lines)", timeout=20), "starts on c.py")
        k.key(b"i", contains=b" INS ")
        k.key(b"\x03", contains=b" NOR ")
        check(True, "plain Ctrl-C leaves Insert mode")
        k.key(b"\x03")
        check(any(line.startswith("  1 # x = 1") for line in k.screen_text()), "plain Ctrl-C in Normal mode comments the line (#)")
        k.key(b"\x03")
        check(any(line.startswith("  1 x = 1") for line in k.screen_text()), "a second Ctrl-C takes the comment off")
        k.key(b"\x1b[99;5u")
        check(any(line.startswith("  1 # x = 1") for line in k.screen_text()), "a kitty-protocol Ctrl-C reads the same")
        # A kitty-protocol Esc leaves Insert mode as Esc does. It is sent in
        # Insert mode, where it changes the frame: an Esc in Normal mode with
        # nothing to clear changes nothing, so Kite writes no frame for it
        # (the test once waited for one there and passed only when a late
        # frame of the key before arrived in time; it failed on a macOS
        # runner, 2026-12-26).
        k.key(b"i", contains=b" INS ")
        k.key(b"\x1b[27u", contains=b" NOR ")
        check(True, "a kitty-protocol Esc leaves Insert mode")
        check(k.wait_exit(0.5) is None, "Ctrl-C never ends Kite")
        # SIGINT from outside (kill -INT): the unsaved change goes to a
        # recovery file in the store, then Kite exits 130.
        k.signal(signal.SIGINT)
        code = k.wait_exit(10.0)
        store = os.path.join(d, ".cache", "kite", "recover")
        recs = [os.path.join(store, n) for n in (os.listdir(store) if os.path.isdir(store) else [])]
        rec = [r for r in recs if open(r, "rb").read().endswith(b"\n--\n# x = 1\ny = 2\n")]
        check(code == 130, f"an outside SIGINT with unsaved changes exits 130 (got {code})")
        check(len(rec) == 1 and f"\npid={k.pid}\n".encode() in open(rec[0], "rb").read(), f"the unsaved buffer is in this instance's file in the store ({recs})")
        check(rec and oct(os.stat(rec[0]).st_mode & 0o777) == "0o600" and oct(os.stat(store).st_mode & 0o777) == "0o700", "private: 0600 in a 0700 directory")
        check(not [n for n in os.listdir(d) if n.endswith(".kite-recover")], "nothing beside the file (it could be committed)")
        check(open(os.path.join(d, "c.py")).read() == "x = 1\ny = 2\n", "the file itself is untouched")
        check(bool(rec) and rec[0].encode() in k.buf, "the exit names the recovery file")
        os.close(k.fd)

        # An outside SIGINT with nothing unsaved: exit 130, no recovery file.
        k = PtyKite(binary, ["a.txt"], d, rows=20, cols=70)
        check(k.wait_frames(1, contains=b"a.txt", timeout=20), "starts on a.txt again")
        k.read_until(lambda b: False, 0.5)
        k.signal(signal.SIGINT)
        code = k.wait_exit(10.0)
        left = [n for n in os.listdir(store) if f"\npid={k.pid}\n".encode() in open(os.path.join(store, n), "rb").read()]
        check(code == 130 and not os.path.exists(os.path.join(d, "a.txt.kite-recover")) and not left, f"SIGINT with nothing unsaved exits 130 and leaves nothing (got {code}, {left})")
        os.close(k.fd)
        # The copy of c.py is offered by the next kite, which loads it.
        k = PtyKite(binary, ["c.py"], d, rows=20, cols=70)
        check(k.wait_frames(1, contains=b":recover", timeout=20), "the next kite on c.py offers the SIGINT copy")
        k.typed(b":recover\r")
        check(any("# x = 1" in line for line in k.screen_text()), ":recover loads it")
        k.close()

        first_file_is_current(binary, d)
        signal_recovery(binary, d, signal.SIGHUP)
        signal_recovery(binary, d, signal.SIGTERM)
        # At once after the edit: before the 1 s recovery timer fires.
        signal_recovery(binary, d, signal.SIGHUP, idle=0.1)
        signal_recovery(binary, d, signal.SIGTERM, idle=0.1)

        # Outside a terminal.
        import subprocess
        r = subprocess.run([binary, "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
        check(r.returncode == 0 and r.stdout.startswith("kite "), f"--version works outside a terminal ({r.returncode}, {r.stdout!r})")
        r = subprocess.run([binary, "--help"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
        check(r.returncode == 0 and "kite mcp" in r.stdout, "--help works outside a terminal")
        r = subprocess.run([binary, "a.txt"], cwd=d, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
        check(r.returncode == 2 and r.stderr.strip() == "kite needs a terminal; use `kite mcp` for scripting (kite --help)", f"no terminal: one clear line ({r.returncode}, {r.stderr!r})")
        r = subprocess.run([binary, "a.txt"], cwd=d, input="x", capture_output=True, text=True, timeout=20)
        check(r.returncode == 2 and "kite mcp" in r.stderr and "Tui.program" not in r.stderr, f"piped stdin: the same line ({r.returncode}, {r.stderr!r})")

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
            check(k.read_until(lambda b: b"E1" in k.last_frame_of(b), 30.0), "a diagnostic arrives: E1 in the status line")
            check(any("\u25cf" in line and "unused := 3" in line for line in k.screen_text()), "the gutter sign is on the line")
            k.typed(b"o")
            k.typed(b"fmt.Pri")
            check(k.read_until(lambda b: b"Println" in k.last_frame_of(b), 30.0), "completion opens after a pause while typing")
            k.typed(b"\t")
            check(any("fmt.Println" in line for line in k.screen_text()), "Tab accepts the completion")
            k.key(b"\x1b", contains=b" NOR ")
            k.typed(b"xd")
            k.typed(b":13\rfD;gd")
            check(k.read_until(lambda b: b"util.go" in k.last_frame_of(b), 30.0), "gd opens util.go")
            k.typed(b":q!")
            os.write(k.fd, b"\r")
            code = k.wait_exit(10.0)
            check(code == 0, f":q! with a server running exits 0 (got {code})")
            os.close(k.fd)
        else:
            check(False, "gopls is on PATH (run inside the dev shell)")
    except Exception as e:  # noqa: BLE001
        check(False, f"no exception: {e!r}")
    finally:
        reap_all()
        shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
