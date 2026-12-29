"""The file picker streams in the real terminal UI (pty).

Usage: python3 -B -I tests/tui/picker_stream.py <kite-binary>

A fake `fd` (tests/e2e/fakelister.py) writes its names in pieces with pauses,
splits one name across two writes (inside a UTF-8 character), and then waits
in a `sleep` child. The picker must show before the lister ends, items must
arrive while it runs, a filter typed meanwhile keeps only matching new items,
and Esc (also at once after `space f`) or a SIGTERM to Kite must leave no
process of the lister.
"""
import os
import re
import shutil
import signal
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "e2e"))
from ptykite import PtyKite, reap_all, watchdog  # noqa: E402
import fakelister  # noqa: E402

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        failures.append(what)


def title(k):
    m = re.search(r"files \((\d+)/(\d+)(…?)\)", "\n".join(k.screen_text()))
    return (int(m.group(1)), int(m.group(2)), m.group(3) == "…") if m else None


def wait_title(k, want, timeout=10.0):
    def pred(b):
        k.buf = b
        return title(k) == want
    return k.read_until(pred, timeout)


def start(d, env):
    k = PtyKite(BINARY, [], d, rows=20, cols=80, env=env)
    if not k.wait_frames(1, timeout=30):
        raise RuntimeError("kite never drew")
    k.drain()
    return k


def streams_and_filters(d, env):
    k = start(d, env)
    try:
        k.buf = b""
        t = time.perf_counter()
        os.write(k.fd, b" f")
        check(k.wait_frames(1, contains=" files (".encode(), timeout=5), "the picker opens at once")
        check((time.perf_counter() - t) < 0.4, "before the lister's first pause ends")
        check(wait_title(k, (1, 1, True)), "the first name arrives while the lister runs")
        k.key(b"c")
        check(wait_title(k, (1, 3, True)), "a filter typed during the scan: the new matching name joins, the other does not")
        text = "\n".join(k.screen_text())
        check("b/cé.txt" in text, "a name split inside a UTF-8 character reads whole")
        check("d.txt" not in text, "a new name that does not match stays out")
        k.key(b"\r")
        check(title(k) is None, "Enter opens the match")
        check(fakelister.gone(), "opening a file stops the lister and its child")
    finally:
        k.close()
        fakelister.reap()


def esc_stops(d, env, at_once):
    k = start(d, env)
    try:
        os.write(k.fd, b" f")
        if not at_once:
            wait_title(k, (1, 1, True))
            k.drain()
        os.write(k.fd, b"\x1b")
        k.drain(quiet=0.3)
        time.sleep(1.0)
        what = "Esc at once after space f" if at_once else "Esc during the scan"
        check(fakelister.gone() and not fakelister.marker_pids(), what + " leaves no lister process")
        check(title(k) is None, what + " closes the picker")
    finally:
        k.close()
        fakelister.reap()


def sigterm_stops(d, env):
    k = start(d, env)
    try:
        os.write(k.fd, b" f")
        wait_title(k, (1, 1, True))
        time.sleep(1.0)
        check(bool(fakelister.marker_pids()), "the lister waits in its child")
        k.signal(signal.SIGTERM)
        k.wait_exit(5.0)
        check(fakelister.gone(), "a SIGTERM to Kite leaves no lister process")
    finally:
        k.close()
        fakelister.reap()


def main():
    global BINARY
    BINARY = os.path.abspath(sys.argv[1])
    watchdog(120)
    d = tempfile.mkdtemp(prefix="kite-picker-stream-")
    try:
        env = fakelister.install(d)
        streams_and_filters(d, env)
        esc_stops(d, env, at_once=False)
        esc_stops(d, env, at_once=True)
        sigterm_stops(d, env)
    finally:
        reap_all()
        fakelister.reap()
        shutil.rmtree(d, ignore_errors=True)
    if failures:
        print(f"FAIL: {len(failures)} check(s): " + "; ".join(failures))
        sys.exit(1)
    print("picker stream ok")


if __name__ == "__main__":
    main()
