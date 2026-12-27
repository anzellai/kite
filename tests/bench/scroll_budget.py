"""Scroll guard for the built-in colouring of blocks over lines.

Usage: python3 -B -I tests/bench/scroll_budget.py <kite-binary>

The file is a 200,000-line `.c` file in a temporary directory, with its
language server turned off (kite.toml `[lsp.c] enabled = false`), so the
colours come from the built-in colouring. A block comment opens on line 3
and closes on line 60, and every second line holds a `/* note */` comment, so
the scan back from above the window (300 lines) reads every second line in
full: the worst case of that scan. Kite opens it in a pty; the guard measures
the median of 40 `C-d` keys and the slowest of `G` and `gg` (each three
times).

Each key draws a new window, so the colouring of the window and the scan back
run on every key. With the scan back, a quiet machine measures `C-d` at
about 4 ms and `G` / `gg` at under 10 ms, a loaded one 10-12 ms and 15 ms
(the colouring of each line on its own measured 3 ms and 8-9 ms). A first
version that matched with capture groups took 23 ms a `C-d` on a quiet
machine, which this guard fails. The budgets have room for a busy machine.
"""
import os
import shutil
import statistics
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tui"))
from ptykite import PtyKite, reap_all, watchdog  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget_scale import SCALE  # noqa: E402

LINES = 200000
OPEN_BUDGET_MS = round(300 * SCALE, 2)
SCROLL_BUDGET_MS = round(20 * SCALE, 2)
JUMP_BUDGET_MS = round(30 * SCALE, 2)


def make(path):
    with open(path, "w") as f:
        f.write("#include <stdio.h>\nint main(void) {\n/* a block comment\n")
        for i in range(4, 60):
            f.write(f"   line {i} of the comment\n")
        f.write("   end of it */\n")
        for i in range(61, LINES + 1):
            if i % 2:
                f.write(f"    int v{i} = {i}; /* note */ char *s = \"text\";\n")
            else:
                f.write(f"    if (v > {i}) {{ return printf(\"%d\", v); }}\n")


def main():
    binary = os.path.abspath(sys.argv[1])
    watchdog(240)
    d = tempfile.mkdtemp(prefix="kite-scroll-budget-")
    try:
        make(os.path.join(d, "big.c"))
        with open(os.path.join(d, "kite.toml"), "w") as f:
            f.write("[lsp.c]\nenabled = false\n")
        k = PtyKite(binary, ["--config", "kite.toml", "big.c"], d, rows=50, cols=160)
        try:
            if not k.wait_frames(1, contains=b"200000 lines)", timeout=60):
                print("FAIL: the file never opened", k.buf[-300:])
                sys.exit(1)
            open_ms = (time.perf_counter() - k.t0) * 1000.0
            time.sleep(0.3)
            k.drain()
            scrolls = [k.key(b"\x04") for _ in range(40)]
            jumps = []
            for _ in range(3):
                jumps.append(k.key(b"G"))
                k.key(b"g")
                jumps.append(k.key(b"g"))
        finally:
            k.close()
        scroll, jump = statistics.median(scrolls), max(jumps)
        print(
            f"scroll {LINES} lines (.c, built-in colouring): open {open_ms:.0f} ms "
            f"(budget {OPEN_BUDGET_MS}); C-d p50 {scroll:.2f} ms (budget {SCROLL_BUDGET_MS}); "
            f"G / gg max {jump:.2f} ms (budget {JUMP_BUDGET_MS})"
        )
        bad = []
        if open_ms > OPEN_BUDGET_MS:
            bad.append(f"open took {open_ms:.0f} ms, over {OPEN_BUDGET_MS} ms")
        if scroll > SCROLL_BUDGET_MS:
            bad.append(f"C-d p50 {scroll:.2f} ms, over {SCROLL_BUDGET_MS} ms")
        if jump > JUMP_BUDGET_MS:
            bad.append(f"G / gg max {jump:.2f} ms, over {JUMP_BUDGET_MS} ms")
        if bad:
            print("FAIL: " + "; ".join(bad))
            sys.exit(1)
        print("scroll budget ok")
    finally:
        reap_all()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
