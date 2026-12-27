"""Search and pair budget: `n` / `N` with a dense pattern on a 10 MB line, and
the pair keys with no pair on 200,000 lines (issues #12 and #13).

Usage: python3 -B -I tests/bench/search_pair_budget.py <kite-binary> [--report]

Before the fixes, `N` with `[0-9]+` on a line of several MB listed every
match of the whole line for each step (about 0.45 s a step, `8N` 3.6 s), and
`ma(` or `mr([` with no pair round the cursor read the buffer one character
at a time to its start and its end (about 1.5 s on 200,000 lines).

Each case runs some keys to get into place (not timed), then the keys under
test (timed against the budget), and checks where the selection is.
"""
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "e2e"))
import kite_mcp  # noqa: E402
from kite_mcp import Kite  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget_scale import SCALE  # noqa: E402

# One timed call (eight steps of n or N, or one pair key).
SEARCH_BUDGET_MS = round(300 * SCALE, 2)
PAIR_BUDGET_MS = round(300 * SCALE, 2)
# A pair found round 200,000 lines: the scan reads 300,000 lines (back to the
# open, then on to the close). Measured about 410 ms on the reference machine.
PAIR_FOUND_BUDGET_MS = round(800 * SCALE, 2)
kite_mcp.CALL_TIMEOUT = 60

# A 10 MB line where `[0-9]+` matches every 6 characters: "12 ab " repeated,
# with one run of 10,000 'z' in the middle (a match longer than the first
# search window), then "ZZEND".
UNIT = "12 ab "
REPS = 10_000_000 // len(UNIT)
MID = (REPS // 2) * len(UNIT)
ZRUN = 10_000
LINE = UNIT * (REPS // 2) + "z" * ZRUN + " " + UNIT * (REPS // 2) + "ZZEND"
ZAT = MID
AFTER = MID + ZRUN + 1  # the first unit after the z run

PAIR_LINES = 200_000


def sel(s):
    a, h = s["selection"]["anchor"], s["selection"]["head"]
    return ((a["line"] - 1, a["col"] - 1), (h["line"] - 1, h["col"] - 1))


def match_at(col, length=2):
    return ((0, col), (0, col + length - 1))


def search_cases():
    # (label, setup keys, timed keys, the selection it must give)
    start = AFTER + 60 * len(UNIT)  # a unit start well after the z run
    return [
        ("8N, [0-9]+", f"gg0{start}l/[0-9]+<ret>", "8N",
         match_at(start + len(UNIT) - 8 * len(UNIT))),
        ("8n, [0-9]+", f"gg0{start}l/[0-9]+<ret>", "8n",
         match_at(start + len(UNIT) + 8 * len(UNIT))),
        # From the unit after the z run: the first N goes to that unit, the
        # second over the 10,000 z (no match in the first window) to the
        # unit before them.
        ("2N over the z run", f"gg0{AFTER}l/[0-9]+<ret>", "2N",
         match_at(MID - len(UNIT))),
        ("n onto a 10,000-character match", f"gg0{MID - 3}l/z+<ret>", "",
         ((0, ZAT), (0, ZAT + ZRUN - 1))),
        ("N back to a 10,000-character match", f"gg0{AFTER + 30}l/z+<ret>", "N",
         ((0, ZAT), (0, ZAT + ZRUN - 1))),
        # An anchored pattern is searched in the whole line, so ^ is the
        # line start, never a window start.
        ("n with ^", f"gg0{start}l/^12<ret>", "n", match_at(0)),
        ("N to the line end", "gg0/ZZEND<ret>", "N",
         ((0, len(LINE) - 5), (0, len(LINE) - 1))),
    ]


def pair_cases():
    mid = PAIR_LINES // 2
    return [
        ("ma( with no pair", f"{mid}G", "ma(", None),
        ("mr([ with no pair", f"{mid}G", "mr([", None),
        ("md{ with no pair", f"{mid}G", "md{", None),
    ]


def run(binary, name, text, cases, budget, report, file_name, want_error):
    d = tempfile.mkdtemp(prefix="kite-search-pair-")
    bad = []
    k = None
    try:
        with open(os.path.join(d, file_name), "w") as f:
            f.write(text)
        k = Kite(binary, d, files=[file_name], size="30x120")
        k.state()
        for label, setup, keys, want in cases:
            k.keys("<esc>")
            if setup:
                s = k.keys(setup)
            t0 = time.perf_counter()
            if keys:
                s = k.keys(keys)
            ms = (time.perf_counter() - t0) * 1000.0
            err = None
            if want is not None and sel(s) != want and tuple(reversed(sel(s))) != want:
                err = f"selection {sel(s)}, expected {want}"
            if want_error and keys and not s.get("error"):
                err = f"expected 'no surrounding pair', got {s.get('message')!r}"
            line = f"{name:10} {label:36} {ms:8.0f} ms (budget {budget})" + (f"  {err}" if err else "")
            print(line, flush=True)
            if ms > budget:
                bad.append(f"{line}: over the budget")
            elif err:
                bad.append(line)
        if k.proc.poll() is not None:
            bad.append(f"{name}: kite exited ({k.proc.poll()})")
    finally:
        if k:
            k.close()
        shutil.rmtree(d, ignore_errors=True)
    return bad


def main():
    binary = os.path.abspath(sys.argv[1])
    report = "--report" in sys.argv[2:]
    bad = []
    bad += run(binary, "10MB line", LINE + "\nshort\n", search_cases(),
               SEARCH_BUDGET_MS, report, "f.txt", False)
    pairs = "".join(f"line {i} of text with no brackets\n" for i in range(PAIR_LINES))
    bad += run(binary, "200k lines", pairs, pair_cases(), PAIR_BUDGET_MS,
               report, "p.txt", True)
    # A pair round the whole file: found, and not slower than with no pair.
    whole = "(\n" + pairs + ")\n"
    bad += run(binary, "200k pair", whole,
               [("mi( round 200,000 lines", f"{PAIR_LINES // 2}G", "mi(", None)],
               PAIR_FOUND_BUDGET_MS, report, "q.txt", False)
    if bad:
        print("FAIL:")
        for b in bad:
            print("  " + b)
        sys.exit(1)
    print("search and pair budget ok")


if __name__ == "__main__":
    main()
