"""Long-line guard: a 10 MB file on ONE line must stay fast.

Usage: python3 -B -I tests/bench/long_line_budget.py <kite-binary> [--report]

The file is `{"k0":0,"k1":1,...,"k599999":599999}` (about 10 MB, one line) in a
temporary directory. Kite opens it in a pty; then the guard measures the median
time of keys that move on the line (`l`, `w`, `e`), of keys that type on it
(Insert mode at the start and at the end of the line), the time of `:w` to its
"written" message, the time of the first screen, and the resident memory.

Before the fix (977defe) a key took 130-180 ms, `:w` 7-10 s and RSS was
500-900 MB: every key copied, re-measured and re-rendered the whole line. Now
a key takes 2-5 ms and `:w` 100-170 ms. The key and write budgets are about
three times that, so a busy machine still passes. The live heap after the
run is about 20 MB (the line itself and its pieces); RSS is 240-300 MB
because the Sky runtime sets GOGC=400 (the heap may grow to five times the
live size before a collection), so the RSS budget is 400 MB: far under the
old figure, with room for the collector's timing.

Every key budget is on the median of its samples, `A` too (nine times from
the start of the line). One sample is not a measure of a key: on a shared
runner the scheduler can hold any key 40-60 ms while the median stays at
4-7 ms. `A` was one sample, and took 50.1 ms once on a macOS runner (#19);
the same stall came back locally under CPU load for `l`, `w`, `a` and `z` as
well, with no collection near it.
"""
import os
import shutil
import statistics
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tui"))
from ptykite import PtyKite, reap_all, rss_kb, watchdog  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget_scale import SCALE  # noqa: E402

KEYS = 600000
OPEN_BUDGET_MS = round(1500 * SCALE, 2)
KEY_BUDGET_MS = round(15 * SCALE, 2)
WRITE_BUDGET_MS = round(1500 * SCALE, 2)
RSS_BUDGET_MB = 400
APPENDS = 9


def make(path):
    with open(path, "w") as f:
        f.write("{" + ",".join(f'"k{i}":{i}' for i in range(KEYS)) + "}\n")


def main():
    binary = os.path.abspath(sys.argv[1])
    watchdog(300)
    d = tempfile.mkdtemp(prefix="kite-long-line-")
    try:
        path = os.path.join(d, "one.json")
        make(path)
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            original = f.read()
        k = PtyKite(binary, ["one.json"], d, rows=50, cols=160)
        try:
            if not k.wait_frames(1, contains=b"1 line", timeout=120):
                print("FAIL: the file never opened", k.buf[-300:])
                sys.exit(1)
            open_ms = (time.perf_counter() - k.t0) * 1000.0
            time.sleep(0.5)
            k.drain()
            moves = [k.key(c) for c in [b"l"] * 15 + [b"w"] * 10 + [b"e"] * 10]
            k.key(b"I")
            start = [k.key(b"a") for _ in range(15)]
            k.key(b"\x1b")
            time.sleep(0.2)
            k.drain()
            # `A` from the start of the line, nine times: its median is
            # budgeted, as every other key's is (#19).
            appends = []
            for _ in range(APPENDS):
                k.key(b"0")
                appends.append(k.key(b"A"))
                k.key(b"\x1b")
            k.key(b"A")
            end = [k.key(b"z") for _ in range(15)]
            k.key(b"\x1b")
            time.sleep(0.2)
            k.drain()
            for ch in b":w":
                k.key(bytes([ch]))
            t = time.perf_counter()
            k.key(b"\r", contains=b"written", timeout=120)
            write_ms = (time.perf_counter() - t) * 1000.0
            mem = rss_kb(k.pid) / 1024.0
        finally:
            k.close()
        with open(path, "rb") as f:
            data = f.read()
        if data != b"a" * 15 + original[:-1] + b"z" * 15 + b"\n":
            print("FAIL: the written file is wrong:", len(data), data[:40], data[-40:])
            sys.exit(1)
        move, typ_s, typ_e = statistics.median(moves), statistics.median(start), statistics.median(end)
        end_move = statistics.median(appends)
        print(
            f"one line of {size / 1e6:.1f} MB: open {open_ms:.0f} ms (budget {OPEN_BUDGET_MS}); "
            f"move p50 {move:.2f} ms, type at start p50 {typ_s:.2f} ms, A p50 {end_move:.2f} ms (max {max(appends):.1f}), "
            f"type at end p50 {typ_e:.2f} ms (budget {KEY_BUDGET_MS}); "
            f":w {write_ms:.0f} ms (budget {WRITE_BUDGET_MS}); RSS {mem:.0f} MB (budget {RSS_BUDGET_MB})"
        )
        if "--report" in sys.argv:
            return
        bad = []
        if open_ms > OPEN_BUDGET_MS:
            bad.append(f"open {open_ms:.0f} ms")
        for name, v in (("move", move), ("type at start", typ_s), ("type at end", typ_e), ("A", end_move)):
            if v > KEY_BUDGET_MS:
                bad.append(f"{name} {v:.1f} ms")
        if write_ms > WRITE_BUDGET_MS:
            bad.append(f":w {write_ms:.0f} ms")
        if mem > RSS_BUDGET_MB:
            bad.append(f"RSS {mem:.0f} MB")
        if bad:
            print("FAIL: over budget: " + "; ".join(bad))
            sys.exit(1)
        print("long line budget ok")
    finally:
        reap_all()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
