"""The terminal UI is idle after edits to a large Python file with pylsp on.

Usage: python3 -B -I tests/tui/lsp_idle.py <kite-binary>
Run inside the dev shell (pylsp comes from the flake).

A large document (a line over 16,384 bytes, or over 100,000 lines) is sent to
the server on a timer while it changes. Before the fix every fired tick, stale
or not, armed the next one, so the ticks never stopped: the editor woke up and
woke up several times a second for ever, and the server never got the edit.
Now the server reports the typed name, and the editor then goes quiet: no
CPU, and no byte written for server messages that change nothing on screen
(an unchanged frame is not painted again).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ptykite import ANSI, FRAME_END, PtyKite, reap_all, watchdog  # noqa: E402


def cpu_seconds(pid):
    t = subprocess.run(["ps", "-o", "time=", "-p", str(pid)],
                       capture_output=True, text=True).stdout.strip()
    secs = 0.0
    for p in t.replace("-", ":").split(":"):
        secs = secs * 60 + float(p)
    return secs


def published(log):
    """The (version, messages) of each publishDiagnostics in a server log."""
    out = []
    try:
        data = open(log, "rb").read()
    except OSError:
        return out
    i = 0
    while True:
        h = data.find(b"Content-Length: ", i)
        if h < 0:
            return out
        e = data.find(b"\r\n\r\n", h)
        n = int(data[h + 16:data.find(b"\r\n", h)])
        body = data[e + 4:e + 4 + n]
        i = e + 4 + n
        try:
            j = json.loads(body)
        except ValueError:
            continue
        if j.get("method") == "textDocument/publishDiagnostics":
            p = j["params"]
            out.append((p.get("version"), [x["message"][:40] for x in p["diagnostics"]][:2]))


def run(binary, name, text):
    d = tempfile.mkdtemp(prefix="kite-lsp-idle-")
    k = None
    try:
        with open(os.path.join(d, name), "w") as f:
            f.write(text)
        cfg = os.path.join(d, "kite.toml")
        # pylsp through a wrapper that keeps a copy of what it sends, so a
        # failure can say which diagnostics the server published.
        log = os.path.join(d, "pylsp-out.log")
        wrapper = os.path.join(d, "pylsp-logged")
        with open(wrapper, "w") as f:
            f.write(f'#!/bin/sh\npylsp "$@" | tee -a "{log}"\n')
        os.chmod(wrapper, 0o755)
        with open(cfg, "w") as f:
            f.write(f'[lsp.python]\ncommand = "{wrapper}"\n')
        k = PtyKite(binary, ["--config", cfg, name], d, rows=20, cols=80)
        if not k.wait_frames(1, contains=name.encode(), timeout=30):
            return f"{name}: no first frame"
        # Let pylsp start and open the document.
        k.read_until(lambda b: False, 4.0)
        # A name pyflakes does not know, typed key by key on a new last line.
        k.key(b"G")
        k.key(b"o", contains=b" INS ")
        k.typed(b"zz = no_such_name_q")
        k.key(b"\x1b", contains=b" NOR ")
        # The copy reaches pylsp, which reports the whole typed name. The
        # status line cannot show it: it may already count one error for a
        # part of the name (pylsp lints each copy it gets while the name is
        # typed), and an unchanged frame is not written again, so a wait for
        # a new frame with "E1" passed or failed by timing (2026-12-27). The
        # diagnostics list (SPC d) shows the messages: ask for it until it
        # names the whole name.
        want = b"undefined name 'no_such_name_q'"
        end = time.monotonic() + 90.0
        found = False
        while not found and time.monotonic() < end:
            k.buf = b""
            os.write(k.fd, b" d")
            k.read_until(lambda b: want in ANSI.sub(b"", k.last_frame_of(b)), 2.0)
            found = want in ANSI.sub(b"", k.last_frame_of(k.buf))
            os.write(k.fd, b"\x1b")
            k.drain()
        print(f"  {name}: published {published(log)}", flush=True)
        if not found:
            return (f"{name}: the server never reported the typed name (the edit was not sent); "
                    f"screen {k.screen_text()[-4:]!r}; published {published(log)}")
        k.read_until(lambda b: False, 1.0)
        k.buf = b""
        c0 = cpu_seconds(k.pid)
        k.read_until(lambda b: False, 3.0)
        used = cpu_seconds(k.pid) - c0
        frames = k.buf.count(FRAME_END)
        print(f"  {name}: idle 3 s after edits: {frames} frames, {used:.2f} s CPU", flush=True)
        if used > 0.5:
            return f"{name}: not idle ({used:.2f} s CPU in 3 s, {frames} frames)"
        # pylsp goes on sending messages (logs, progress) that change nothing
        # on screen: no frame is written for them. A frame that changed (a
        # late diagnostic or colour) is written whole and then once more as
        # the plain frame (see `Render.ansiWith`); never a third time.
        k.buf = b""
        k.read_until(lambda b: False, 6.0)
        frames = [f.replace(b"\t", b"") for f in k.buf.split(b"\x1b[?2026l") if FRAME_END in f]
        repeats = sum(1 for i in range(2, len(frames))
                      if frames[i] == frames[i - 1] == frames[i - 2])
        print(f"  {name}: next 6 s: {len(frames)} frames, {repeats} repeated", flush=True)
        if repeats:
            return f"{name}: {repeats} unchanged frames written again in 6 s"
        return None
    finally:
        if k:
            k.close()
        shutil.rmtree(d, ignore_errors=True)


def quiet_after_open(binary):
    """A small Python file with pylsp and no input: once the first
    diagnostics are on screen, nothing more is written."""
    d = tempfile.mkdtemp(prefix="kite-lsp-quiet-")
    k = None
    try:
        with open(os.path.join(d, "q.py"), "w") as f:
            f.write("import os\n\n\ndef f(x):\n    return x + 1\n")
        cfg = os.path.join(d, "kite.toml")
        with open(cfg, "w") as f:
            f.write('[lsp.python]\ncommand = "pylsp"\n')
        k = PtyKite(binary, ["--config", cfg, "q.py"], d, rows=20, cols=80)
        if not k.wait_frames(1, contains=b"q.py", timeout=30):
            return "q.py: no first frame"
        # pyflakes reports the unused import: W1.
        if not k.read_until(lambda b: b"W1" in k.last_frame_of(b), 60.0):
            return "q.py: the server never reported the unused import"
        k.read_until(lambda b: False, 2.0)
        k.buf = b""
        k.read_until(lambda b: False, 10.0)
        print(f"  q.py: 10 s after the diagnostics: {len(k.buf)} bytes", flush=True)
        if k.buf:
            return f"q.py: {len(k.buf)} bytes written in 10 s with no input"
        return None
    finally:
        if k:
            k.close()
        shutil.rmtree(d, ignore_errors=True)


def main():
    binary = os.path.abspath(sys.argv[1])
    if shutil.which("pylsp") is None:
        print("FAIL: pylsp is not on PATH; run inside the dev shell (nix develop)")
        sys.exit(1)
    watchdog(240)
    bad = []
    try:
        r = quiet_after_open(binary)
        if r:
            bad.append(r)
        for name, text in [
            ("long.py", "x = [" + ", ".join(str(i) for i in range(3000)) + "]\n"),
            ("many.py", "".join(f"x{i} = {i}\n" for i in range(120000))),
        ]:
            r = run(binary, name, text)
            if r:
                bad.append(r)
    finally:
        reap_all()
    if bad:
        print("FAIL: " + "; ".join(bad))
        sys.exit(1)
    print("tui idle with pylsp ok")


if __name__ == "__main__":
    main()
