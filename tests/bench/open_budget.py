"""Open-time guard: opening a 10 MB / 200,000-line file must stay fast.

Usage: python3 -B -I tests/bench/open_budget.py <kite-binary>

The file is made in a temporary directory. Kite opens it three times; the best
of the three (time to the first screen) must be within OPEN_BUDGET_MS, the
resident memory after the open within RSS_BUDGET_MB, and the median of 30
`j` keys within KEY_BUDGET_MS. The budgets are about twice what a quiet
machine measures (about 70 ms, 130-160 MB and under 2 ms), so a busy machine
still passes, while a return of the 200-260 ms open of a whole-text pass on the
first-paint path (a second decode, a full rebuild of the text, a hash) fails.
"""
import os
import shutil
import statistics
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tui"))
sys.path.insert(0, HERE)
from ptykite import PtyKite, reap_all, rss_kb, watchdog  # noqa: E402
from bench import make  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget_scale import SCALE  # noqa: E402

OPEN_BUDGET_MS = round(150 * SCALE, 2)
RSS_BUDGET_MB = 260
KEY_BUDGET_MS = round(10 * SCALE, 2)
LINES = 200000


def main():
    binary = os.path.abspath(sys.argv[1])
    watchdog(240)
    d = tempfile.mkdtemp(prefix="kite-open-budget-")
    try:
        make(os.path.join(d, "big.txt"), LINES)
        opens, rss, keys = [], [], []
        for _ in range(3):
            k = PtyKite(binary, ["big.txt"], d, rows=50, cols=160)
            try:
                if not k.wait_frames(1, contains=b"200000 lines)", timeout=60):
                    print("FAIL: the file never opened", k.buf[-300:])
                    sys.exit(1)
                opens.append((time.perf_counter() - k.t0) * 1000.0)
                time.sleep(0.3)
                rss.append(rss_kb(k.pid) / 1024.0)
                keys += [k.key(b"j") for _ in range(10)]
            finally:
                k.close()
        best, mem, key = min(opens), min(rss), statistics.median(keys)
        print(
            f"open {LINES} lines: best {best:.0f} ms of {[round(x) for x in opens]} "
            f"(budget {OPEN_BUDGET_MS}); RSS {mem:.0f} MB (budget {RSS_BUDGET_MB}); "
            f"j p50 {key:.2f} ms (budget {KEY_BUDGET_MS})"
        )
        bad = []
        if best > OPEN_BUDGET_MS:
            bad.append(f"open took {best:.0f} ms, over {OPEN_BUDGET_MS} ms")
        if mem > RSS_BUDGET_MB:
            bad.append(f"RSS {mem:.0f} MB, over {RSS_BUDGET_MB} MB")
        if key > KEY_BUDGET_MS:
            bad.append(f"j p50 {key:.2f} ms, over {KEY_BUDGET_MS} ms")
        if bad:
            print("FAIL: " + "; ".join(bad))
            sys.exit(1)
        print("open budget ok")
    finally:
        reap_all()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
