"""MCP call budget: one `kite mcp` call on a 1,000,000-line file must stay fast.

Usage: python3 -B -I tests/bench/mcp_budget.py <kite-binary>

The file is made in a temporary directory and opened with `kite mcp`. The
open is not timed. Each call below is timed on its own, and each must stay
within CALL_BUDGET_MS. A call must cost in proportion to the visible window
and the change, never to the size of the file: before this guard, `keys "xd"`
and `keys "ihello<esc>"` took 0.6 to 1.3 s on this file, because every call
fired the queued timers (the recovery copy writes the whole text) and checked
the file on disk.

The recovery copy of the large buffer is written on its own task: a key that
comes while the copy is made and written is answered at once. Before, the
session made and wrote the 50 MB copy itself, so a key sent during the copy
waited for all of it (375 ms once on a Linux runner). The last check sends
`j` every few milliseconds right through a copy, so a key always lands inside
it.
"""
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "e2e"))
sys.path.insert(0, HERE)
from kite_mcp import Kite  # noqa: E402
from bench import make  # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget_scale import SCALE  # noqa: E402

CALL_BUDGET_MS = round(100 * SCALE, 2)
LINES = 1000000

# (label, tool, arguments). Run in order: each call sees the state the one
# before it left.
CALLS = [
    ("keys xd", "keys", {"keys": "xd"}),
    ("keys ihello<esc>", "keys", {"keys": "ihello<esc>"}),
    ("keys j", "keys", {"keys": "j"}),
    ("state", "state", {}),
    ("screen", "screen", {}),
    ("keys G", "keys", {"keys": "G"}),
    ("keys u", "keys", {"keys": "u"}),
    ("keys xd (2)", "keys", {"keys": "xd"}),
    ("state (2)", "state", {}),
    ("keys %", "keys", {"keys": "%"}),
    ("state (all selected)", "state", {}),
    ("keys <esc>", "keys", {"keys": "<esc>"}),
]


def copy_stamp(k):
    """The (name, mtime) of the recovery copy in the store, or None. A
    `.tmp` file is a write still under way: the copy is in the store only
    once it is renamed."""
    for n in k.recovery_files():
        if n.endswith(".tmp"):
            continue
        p = os.path.join(k.recover_dir, n)
        try:
            with open(p, "rb") as f:
                if b"\nstate=copy\n" in f.read(4096):
                    return (n, os.stat(p).st_mtime_ns)
        except FileNotFoundError:
            pass
    return None


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-mcp-budget-")
    k = None
    try:
        make(os.path.join(d, "big.txt"), LINES)
        t0 = time.perf_counter()
        k = Kite(binary, d, files=["big.txt"], size="50x160")
        st = k.state()
        opened = (time.perf_counter() - t0) * 1000.0
        if st.get("lineCount") not in (LINES, LINES + 1):
            print("FAIL: the file did not open", str(st)[:300])
            sys.exit(1)
        print(f"open {LINES} lines (not budgeted): {opened:.0f} ms")
        bad = []
        for label, tool, args in CALLS:
            t = time.perf_counter()
            k.call(tool, **args)
            ms = (time.perf_counter() - t) * 1000.0
            print(f"  {label:<22} {ms:8.1f} ms")
            if ms > CALL_BUDGET_MS:
                bad.append(f"{label} took {ms:.0f} ms")
        # The selection text in `state` is cut to its first 2000 characters.
        k.keys("%")
        sel = k.state()["selection"]["text"]
        if len(sel) != 2000:
            bad.append(f"selection.text of the whole file is {len(sel)} characters, not 2000")
        k.keys("<esc>")
        # The recovery copy of the large buffer is not written before a call
        # answers: it keeps its 1 s delay and is written while the session
        # waits for the next request, as in the terminal.
        copy = None
        for _ in range(60):
            time.sleep(0.1)
            copy = copy_stamp(k)
            if copy:
                break
        if not copy:
            bad.append("no recovery copy of the changed buffer after an idle wait")
        t = time.perf_counter()
        k.keys("j")
        ms = (time.perf_counter() - t) * 1000.0
        print(f"  {'keys j (after idle)':<22} {ms:8.1f} ms")
        if ms > CALL_BUDGET_MS:
            bad.append(f"keys j after the idle copy took {ms:.0f} ms")
        # Keys during the copy: a change, then `j` every 5 ms for 2.5 s. The
        # copy starts 1 s after the change and takes tens of milliseconds or
        # more, so some of the keys come while it is made and written.
        k.keys("xd")
        start = time.perf_counter()
        worst = 0.0
        sent = 0
        while time.perf_counter() - start < 2.5:
            t = time.perf_counter()
            k.keys("j")
            worst = max(worst, (time.perf_counter() - t) * 1000.0)
            sent += 1
            time.sleep(0.005)
        print(f"  {'keys j (during copy)':<22} {worst:8.1f} ms (worst of {sent})")
        after = copy_stamp(k)
        if after is None or after == copy:
            bad.append("no new recovery copy while the keys were sent")
        if worst > CALL_BUDGET_MS:
            bad.append(f"keys j during the idle copy took {worst:.0f} ms")
        if bad:
            print(f"FAIL (budget {CALL_BUDGET_MS} ms a call): " + "; ".join(bad))
            sys.exit(1)
        print(f"mcp budget ok (budget {CALL_BUDGET_MS} ms a call)")
    finally:
        if k is not None:
            k.close()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
