"""The speed of this machine against the machine the budgets were set on.

The time budgets in tests/bench are set on the reference machine (Apple M1,
macOS, idle: the numbers in each budget's docstring). A slower machine, such
as a shared CI runner, runs the same code more slowly. SCALE is how much
slower this machine is on a fixed single-thread workload (string building,
dict and list work, hashing: the kind of work an editor does), clamped to
1.0 .. 3.0. Each time budget is multiplied by SCALE; a memory budget is not.
A budget over its scaled limit still fails.

KITE_BUDGET_SCALE (a number) skips the measurement, for example to check the
budgets at exactly 1.0 on the reference machine.
"""
import hashlib
import os
import time

# Best of 7 runs of workload() on the reference machine (Apple M1, idle).
REFERENCE_S = 0.113
MIN_SCALE, MAX_SCALE = 1.0, 3.0


def workload():
    d = {}
    parts = []
    for i in range(360_000):
        s = "line %d of text\n" % i
        parts.append(s.upper())
        d[s] = len(s)
        if i % 7 == 0:
            d.pop(s)
    text = "".join(parts)
    h = hashlib.sha256()
    for i in range(0, len(text), 4096):
        h.update(text[i:i + 4096].encode())
    return sorted(d.values())[len(d) // 2], h.hexdigest()


def measure():
    best = None
    for _ in range(7):
        t = time.perf_counter()
        workload()
        took = time.perf_counter() - t
        best = took if best is None else min(best, took)
    return best


def _scale():
    given = os.environ.get("KITE_BUDGET_SCALE")
    if given:
        return float(given), "KITE_BUDGET_SCALE"
    took = measure()
    raw = took / REFERENCE_S
    return max(MIN_SCALE, min(MAX_SCALE, raw)), f"workload {took * 1000:.0f} ms, reference {REFERENCE_S * 1000:.0f} ms, ratio {raw:.2f}"


SCALE, WHY = _scale()
print(f"budget scale {SCALE:.2f} ({WHY})", flush=True)

if __name__ == "__main__":
    pass
