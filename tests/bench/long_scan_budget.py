"""Scan budget: every key that scans a line must work, at a constant stack and
in bounded time, on a word of 5,000,000 characters and on one 10 MB line.

Usage: python3 -B -I tests/bench/long_scan_budget.py <kite-binary> [--report]

Before this guard, `w` or `e` inside a word of about 3,000,000 characters
ended Kite with an unclassified RecursionLimit panic: the line scans were
local recursive functions, which the Sky compiler does not turn into loops.

Each case runs some keys to get into place (not timed), then the keys under
test (timed). The timed call must finish within its budget, Kite must still
answer, and the result is checked where it is known (the head of the
selection, or the text it selected).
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

# The longest one timed call may take, per key. A walk over a million lines
# (`}`, `mip`, a search with no match) reads every line once: measured about
# 3.3 s on the development Mac, so those cases have their own budget.
BUDGET_MS = round(4000 * SCALE, 2)
LINES_BUDGET_MS = round(8000 * SCALE, 2)
# A call past this is killed (the run fails, it does not hang).
kite_mcp.CALL_TIMEOUT = 60

WORD = 5_000_000

# Fixture 1: "x " + a 5,000,000-character word + " end".
#   cols: x=0, space=1, word 2..WORD+1, space WORD+2, "end" WORD+3..WORD+5
W0 = 2
WEND = WORD + 1
CASES_WORD = [
    # (name, setup keys, timed keys, check(state) -> error or None)
    ("w", "gg0l", "w", lambda s: head_is(s, 0, WEND + 1)),
    ("e", "gg0ll", "e", lambda s: head_is(s, 0, WEND)),
    ("b", "gg$b", "b", lambda s: head_is(s, 0, W0)),
    # `ge` is Helix's "go to the last line" in Kite (there is no Vim `ge`).
    ("ge", "gg0" + str(WORD // 2) + "l", "ge", lambda s: head_is(s, 1, 0)),
    ("W", "gg0l", "W", lambda s: head_is(s, 0, WEND + 1)),
    ("B", "gg$b", "B", lambda s: head_is(s, 0, W0)),
    ("E", "gg0ll", "E", lambda s: head_is(s, 0, WEND)),
    ("f (to the far end)", "gg0ll", "fe", lambda s: head_is(s, 0, WEND + 2)),
    ("t (to the far end)", "gg0ll", "td", lambda s: head_is(s, 0, WEND + 3)),
    ("F (back to the start)", "gg$", "Fx", lambda s: head_is(s, 0, 0)),
    ("mm (no bracket)", "gg0ll", "mm", None),
    ("%", "gg0", "%", None),
    ("miw", "gg0" + str(WORD // 2) + "l", "miw",
     lambda s: sel_is(s, (0, W0), (0, WEND))),
    ("*", "gg0ll", "*", None),
    ("n", "", "n", None),
    ("N", "", "N", None),
]

# Fixture 2: one 10 MB line of words and brackets, then a short line.
UNIT = "foo(bar) [baz] {q} 'x' "
REPS = 10_000_000 // len(UNIT) + 1
MID = (REPS // 2) * len(UNIT)  # the start of a UNIT in the middle
# Line 2: one bracket pair round 9,000,000 characters.
FAR = 9_000_001
LINE2 = "(" + "ab " * 3_000_000 + ")"
CASES_LINE = [
    ("w", "gg0" + str(MID) + "l", "w", lambda s: head_is(s, 0, MID + 2)),
    ("e", "gg0" + str(MID) + "l", "e", lambda s: head_is(s, 0, MID + 2)),
    ("b", "gg0" + str(MID) + "l", "b", None),
    ("ge", "gg0" + str(MID) + "l", "ge", None),
    ("W B E", "gg0" + str(MID) + "l", "WBE", None),
    ("f t", "gg0" + str(MID) + "l", "f{t}", None),
    ("mm", "gg0" + str(MID + 3) + "l", "mm", lambda s: head_is(s, 0, MID + 7)),
    ("mm (unmatched)", "gg$", "mm", None),
    ("mi(", "gg0" + str(MID + 4) + "l", "mi(",
     lambda s: sel_is(s, (0, MID + 4), (0, MID + 6))),
    ("mi'", "gg0" + str(MID + 20) + "l", "mi'",
     lambda s: sel_is(s, (0, MID + 20), (0, MID + 20))),
    ("miw", "gg0" + str(MID + 1) + "l", "miw",
     lambda s: sel_is(s, (0, MID), (0, MID + 2))),
    ("*", "gg0" + str(MID) + "l", "*", None),
    ("n", "", "n", None),
    ("search with no match", "gg0", "/zzzz<ret>", None),
    ("search to the line end", "gg0", "/ZZEND<ret>",
     lambda s: sel_is(s, (0, len(UNIT) * REPS), (0, len(UNIT) * REPS + 4))),
    ("s regex in the whole line", "gg0x", "sZZEND<ret>",
     lambda s: sel_is(s, (0, len(UNIT) * REPS), (0, len(UNIT) * REPS + 4))),
    ("mm (far match)", "ggj0", "mm", lambda s: head_is(s, 1, FAR)),
    ("mm (far match, back)", "ggj$", "mm", lambda s: head_is(s, 1, 0)),
    ("mi( (far pair)", "ggj0" + str(FAR // 2) + "l", "mi(",
     lambda s: sel_is(s, (1, 1), (1, FAR - 1))),
    ("screen in the middle", "gg0" + str(MID) + "l", "SCREEN", None),
    ("screen at the end", "gg$", "SCREEN", None),
    ("%", "gg0", "%", None),
    ("$", "gg0", "$", None),
]


# The MCP state counts lines and columns from 1; the cases count from 0.
# Fixture 3: one paragraph of 1,000,000 lines.
LINES = 1_000_000
CASES_LINES = [
    ("mip", "gg", "mip", lambda s: sel_is(s, (0, 0), (LINES - 1, 1))),
    ("}", "gg", "}", lambda s: head_is(s, LINES - 1, 0)),
    ("{", "G", "{", lambda s: head_is(s, 0, 0)),
    ("set wrap", "", ":set wrap", None),
    ("999999j with wrap", "gg", "999999j", lambda s: head_is(s, LINES - 1, 0)),
    ("999999k with wrap", "G", "999999k", lambda s: head_is(s, 0, 0)),
    ("search with no match", "gg", "/zzzz<ret>", None),
]


def head_is(s, line, col):
    h = s["selection"]["head"]
    if (h["line"] - 1, h["col"] - 1) != (line, col):
        return f"head {(h['line'], h['col'])}, expected {(line, col)}"
    return None


def sel_is(s, a, b):
    sel = s["selection"]
    got = sorted([(sel["anchor"]["line"] - 1, sel["anchor"]["col"] - 1),
                  (sel["head"]["line"] - 1, sel["head"]["col"] - 1)])
    if got != sorted([a, b]):
        return f"selection {got}, expected {sorted([a, b])}"
    return None


def run(binary, name, text, cases, report, name_="f.txt", budget=BUDGET_MS):
    d = tempfile.mkdtemp(prefix="kite-scan-budget-")
    bad = []
    k = None
    try:
        with open(os.path.join(d, name_), "w") as f:
            f.write(text)
        # No language server: the budget is Kite's own (#19).
        cfg = os.path.join(d, "kite.toml")
        with open(cfg, "w") as f:
            f.write("[lsp.python]\nenabled = false\n")
        k = Kite(binary, d, files=[name_], size="30x120", config=cfg)
        k.state()
        for label, setup, keys, check in cases:
            k.keys("<esc>")
            if setup:
                k.keys(setup)
            t0 = time.perf_counter()
            try:
                if keys == "SCREEN":
                    k.screen()
                    s = k.state()
                elif keys.startswith(":"):
                    k.call("command", command=keys[1:])
                    s = k.state()
                else:
                    s = k.keys(keys)
            except Exception as e:  # noqa: BLE001
                bad.append(f"{name} {label}: {e} (rc={k.proc.poll()})")
                break
            ms = (time.perf_counter() - t0) * 1000.0
            err = check(s) if check else None
            ok = ms <= budget and err is None
            line = f"{name:10} {label:24} {ms:8.0f} ms" + (f"  {err}" if err else "") \
                + (f"  message: {s.get('message')}" if s.get("error") else "")
            if report or not ok:
                print(line, flush=True)
            if ms > budget:
                bad.append(f"{line}: over the {budget} ms budget")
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
    bad += run(binary, "5M word", "x " + "a" * WORD + " end\nnext line\n",
               CASES_WORD, report)
    bad += run(binary, "10MB line", UNIT * REPS + "ZZEND\n" + LINE2 + "\nshort\n",
               CASES_LINE, report, name_="f.py")
    bad += run(binary, "1M lines", "x\n" * LINES, CASES_LINES, report,
               budget=LINES_BUDGET_MS)
    if bad:
        print("FAIL:")
        for b in bad:
            print("  " + b)
        sys.exit(1)
    print(f"ok: {len(CASES_WORD)} cases on a {WORD:,}-character word, "
          f"{len(CASES_LINE)} on a {len(UNIT) * REPS:,}-character line and "
          f"{len(CASES_LINES)} on {LINES:,} lines, each within its budget "
          f"({BUDGET_MS} ms, {LINES_BUDGET_MS} ms on the million lines)")


if __name__ == "__main__":
    main()
