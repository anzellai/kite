"""File picker budget: 300,000 files, in the real terminal UI (pty).

Usage: python3 -B -I tests/bench/picker_budget.py <kite-binary>

The files (empty) are made in a temporary directory and removed after. Kite
starts there and `space f` opens the picker. The picker must draw its first
frame within OPEN_BUDGET_MS of the key, whatever the lister still has to do
(it streams), and once every file is listed, each typed key and each
backspace must draw within KEY_BUDGET_MS (the filter runs in bounded steps;
its count finishes on the next frames). The resident memory with every file
listed must stay within RSS_BUDGET_MB.

On the reference machine (Apple M1): the first frame under 10 ms, a key about
20 ms (before streaming: a key about 115 ms, and the picker opened only after
the lister ended),
RSS about 120 MB. Budgets: the open and a key at 100 ms and 60 ms (scaled),
RSS 250 MB.
"""
import os
import re
import shutil
import statistics
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tui"))
sys.path.insert(0, HERE)
from ptykite import FRAME_END, PtyKite, reap_all, rss_kb, watchdog  # noqa: E402
from budget_scale import SCALE  # noqa: E402

FILES = 300_000
OPEN_BUDGET_MS = round(100 * SCALE, 2)
KEY_BUDGET_MS = round(60 * SCALE, 2)
RSS_BUDGET_MB = 250
DONE = re.compile(rb" files \((\d+)/(\d+)\) ")


def make_tree(root):
    per = 1000
    for i in range(0, FILES, per):
        d = os.path.join(root, "pkg%03d" % (i // (per * 20)), "Mod%04d" % (i // per))
        os.makedirs(d, exist_ok=True)
        for j in range(i, min(FILES, i + per)):
            os.close(os.open(os.path.join(d, "File_%06d.txt" % j), os.O_CREAT | os.O_WRONLY, 0o644))


def frame_ms(k, data, contains=None, timeout=30.0):
    """The time from writing `data` to the next frame (that shows `contains`)."""
    k.buf = b""
    t = time.perf_counter()
    os.write(k.fd, data)
    if not k.read_until(
            lambda b: FRAME_END in b and (contains is None or contains in PtyKite.last_frame_of(b)),
            timeout):
        raise RuntimeError(f"no frame after {data!r}")
    took = (time.perf_counter() - t) * 1000.0
    return took


def settle(k, timeout=120.0):
    """Read until the picker's count is final (no `…`)."""
    ok = k.read_until(lambda b: DONE.search(PtyKite.last_frame_of(b)) is not None, timeout)
    k.drain(quiet=0.2)
    return ok


def main():
    binary = os.path.abspath(sys.argv[1])
    watchdog(600)
    d = tempfile.mkdtemp(prefix="kite-picker-budget-")
    try:
        t = time.time()
        make_tree(d)
        print(f"made {FILES} files in {time.time() - t:.1f} s", flush=True)
        opens, keys, bss, rss = [], [], [], []
        for _ in range(2):
            k = PtyKite(binary, [], d, rows=50, cols=160)
            try:
                if not k.wait_frames(1, timeout=60):
                    print("FAIL: kite never drew")
                    sys.exit(1)
                k.drain(quiet=0.3)
                opens.append(frame_ms(k, b" f", contains=b" files ("))
                if not settle(k):
                    print("FAIL: the list never completed", k.buf[-300:])
                    sys.exit(1)
                m = DONE.search(k.last_frame())
                if int(m.group(2)) != FILES:
                    print(f"FAIL: listed {m.group(2)} of {FILES} files")
                    sys.exit(1)
                rss.append(rss_kb(k.pid) / 1024.0)
                # Each key filters every file: the first matches draw at once.
                for ch in b"0123":
                    keys.append(frame_ms(k, bytes([ch])))
                    settle(k)
                for _ in range(3):
                    bss.append(frame_ms(k, b"\x7f"))
                    settle(k)
            finally:
                k.close()
        best, key, bs, mem = min(opens), statistics.median(keys), statistics.median(bss), min(rss)
        print(
            f"picker on {FILES} files: first frame best {best:.0f} ms of {[round(x) for x in opens]} "
            f"(budget {OPEN_BUDGET_MS}); key p50 {key:.1f} ms of {[round(x) for x in keys]}, "
            f"backspace p50 {bs:.1f} ms (budget {KEY_BUDGET_MS}); RSS {mem:.0f} MB (budget {RSS_BUDGET_MB})"
        )
        bad = []
        if best > OPEN_BUDGET_MS:
            bad.append(f"first frame {best:.0f} ms, over {OPEN_BUDGET_MS} ms")
        if key > KEY_BUDGET_MS:
            bad.append(f"key p50 {key:.1f} ms, over {KEY_BUDGET_MS} ms")
        if bs > KEY_BUDGET_MS:
            bad.append(f"backspace p50 {bs:.1f} ms, over {KEY_BUDGET_MS} ms")
        if mem > RSS_BUDGET_MB:
            bad.append(f"RSS {mem:.0f} MB, over {RSS_BUDGET_MB} MB")
        if bad:
            print("FAIL: " + "; ".join(bad))
            sys.exit(1)
        print("picker budget ok")
    finally:
        reap_all()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
