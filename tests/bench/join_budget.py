"""Join budget: `J` over N lines costs in proportion to the joined text.

Usage: python3 -B -I tests/bench/join_budget.py <kite-binary>

`ggVGJ` joins every line of a 500,000-line file into one line. Before the
join was linear it took 0.18 s on 5,000 lines, 2.8 s on 20,000, 42.6 s on
80,000 and did not finish on 500,000 (each step trimmed and copied the whole
joined text so far).
"""
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "e2e"))
from kite_mcp import Kite  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget_scale import SCALE  # noqa: E402

LINES = 500000
BUDGET_S = round(8.0 * SCALE, 2)


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-join-budget-")
    k = None
    try:
        with open(os.path.join(d, "big.txt"), "w") as f:
            for i in range(LINES):
                f.write(f"line {i} foo  \n")
        k = Kite(binary, d, files=["big.txt"], size="30x100")
        k.state()
        t = time.perf_counter()
        st = k.keys("ggVGJ")
        took = time.perf_counter() - t
        print(f"ggVGJ on {LINES} lines: {took:.2f} s (budget {BUDGET_S} s)")
        bad = []
        if took > BUDGET_S:
            bad.append(f"took {took:.1f} s")
        if st.get("lineCount") not in (1, 2):
            bad.append(f"lineCount {st.get('lineCount')}")
        head = k.call("buffer", start=1, end=1)["text"]
        want = "line 0 foo line 1 foo line 2 foo"
        if not head.startswith(want):
            bad.append(f"joined text starts {head[:40]!r}")
        if not head.rstrip().endswith(f"line {LINES - 1} foo"):
            bad.append(f"joined text ends {head[-30:]!r}")
        t = time.perf_counter()
        k.keys("u")
        undo = time.perf_counter() - t
        print(f"u: {undo:.2f} s")
        if k.state()["lineCount"] not in (LINES, LINES + 1):
            bad.append("u did not put the lines back")
        if undo > BUDGET_S:
            bad.append(f"u took {undo:.1f} s")
        if bad:
            print("FAIL: " + "; ".join(bad))
            sys.exit(1)
        print("join budget ok")
    finally:
        if k:
            k.close()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
