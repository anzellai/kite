"""Range operator budget: `gg=G`, `gg>G` and `gggUG` over 1,000,000 lines
cost in proportion to the lines.

Usage: python3 -B -I tests/bench/range_op_budget.py <kite-binary>

Before, `gg=G` on 1,000,000 lines took 29.6 s (each line looked at the 400
lines above it twice), and `>G` / `gUG` about 3.2 s.
The file is C: blocks in blocks, so `=` has real work on every line. A plain
text file is timed too (`=` leaves it as it is).

The C language server is turned off (kite.toml `[lsp.c] enabled = false`), as
in scroll_budget.py: the budget is Kite's, and clangd parsing the 1,000,000
lines on the same cores made `gg=G` take 5.6 s once on a 3-core macOS runner
where it takes 2.3 to 3.0 s (#19).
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

LINES = 1000000
BUDGETS = {k: round(v * SCALE, 2) for k, v in {"gg=G": 3.0, "gg>G": 1.5, "gggUG": 1.5}.items()}


def c_source(n):
    # A function of 10 lines, again and again, all at column 0: `=` must
    # indent the body of each.
    block = [
        "int f(int a) {",
        "if (a > 0) {",
        "a = a - 1;",
        "} else {",
        "a = a + 1;",
        "}",
        "while (a) {",
        "a--;",
        "}",
        "return a;",
    ]
    out = []
    while len(out) < n:
        out.extend(block)
        out.append("}")
    return out[:n]


def timed(k, keys):
    t = time.perf_counter()
    st = k.keys(keys)
    return time.perf_counter() - t, st


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-range-budget-")
    k = None
    bad = []
    try:
        src = c_source(LINES)
        with open(os.path.join(d, "big.c"), "w") as f:
            f.write("\n".join(src) + "\n")
        with open(os.path.join(d, "big.txt"), "w") as f:
            for i in range(LINES):
                f.write(f"line {i} alpha beta gamma\n")
        with open(os.path.join(d, "kite.toml"), "w") as f:
            f.write("[lsp.c]\nenabled = false\n")
        for name in ["big.c", "big.txt"]:
            k = Kite(binary, d, files=[name], config=os.path.join(d, "kite.toml"), size="30x100")
            k.state()
            for keys in ["gg=G", "gg>G", "gggUG"]:
                took, st = timed(k, keys)
                budget = BUDGETS[keys]
                print(f"{name} {keys} on {LINES} lines: {took:.2f} s (budget {budget} s)", flush=True)
                if took > budget:
                    bad.append(f"{name} {keys} took {took:.1f} s")
                if st.get("lineCount") not in (LINES, LINES + 1):
                    bad.append(f"{name} {keys}: lineCount {st.get('lineCount')}")
                if keys == "gg=G" and name == "big.c":
                    got = [k.line(i) for i in range(1, 12)]
                    want = ["int f(int a) {", "    if (a > 0) {", "        a = a - 1;",
                            "    } else {", "        a = a + 1;", "    }", "    while (a) {",
                            "        a--;", "    }", "    return a;", "}"]
                    if got != want:
                        bad.append(f"= gave {got}")
                took, _ = timed(k, "u")
                print(f"  u: {took:.2f} s", flush=True)
                if took > 3.0 * SCALE:
                    bad.append(f"{name} u after {keys} took {took:.1f} s")
            k.close()
            k = None
        if bad:
            print("FAIL: " + "; ".join(bad))
            sys.exit(1)
        print("range operator budget ok")
    finally:
        if k:
            k.close()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
