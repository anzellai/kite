"""Kite pty benchmark: per-key latency and memory on a big file.

Usage: python3 -I tests/bench/bench.py <kite-binary> <file> [--n 200]
Make a test file with: python3 -I tests/bench/bench.py --make big.txt 200000
The file is edited in a temporary copy, never in place.
"""
import os
import random
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tui"))
from ptykite import PtyKite, rss_kb  # noqa: E402

WORDS = "alpha beta gamma delta kite buffer model view editor chunk array line".split()


def make(path, lines):
    rnd = random.Random(1)
    with open(path, "w") as f:
        for _ in range(lines):
            f.write(" ".join(rnd.choice(WORDS) for _ in range(7)).ljust(49)[:49] + "\n")


def pct(xs, p):
    xs = sorted(xs)
    return xs[max(0, min(len(xs) - 1, int(round(p / 100.0 * (len(xs) - 1)))))]


def summary(name, xs):
    return f"| {name} | {len(xs)} | {pct(xs, 50):.2f} | {pct(xs, 95):.2f} | {max(xs):.2f} |"


def main():
    if sys.argv[1] == "--make":
        make(sys.argv[2], int(sys.argv[3]))
        return
    binary, src = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 200
    d = tempfile.mkdtemp(prefix="kite-bench-")
    name = os.path.basename(src)
    shutil.copy(src, os.path.join(d, name))
    lines = sum(1 for _ in open(src, "rb"))
    k = PtyKite(binary, [name], d, rows=50, cols=160)
    try:
        if not k.wait_frames(1, contains=b"lines)", timeout=60):
            print("never opened", k.buf[-300:])
            return
        open_ms = (time.perf_counter() - k.t0) * 1000.0
        time.sleep(0.3)
        print(f"file: {name}, {lines} lines, {os.path.getsize(src) / 1e6:.1f} MB")
        print(f"open to first screen: {open_ms:.0f} ms; RSS after open: {rss_kb(k.pid) / 1024:.0f} MB")
        res = {}
        res["j (move down)"] = [k.key(b"j") for _ in range(n)]
        k.key(b"g"), k.key(b"g")
        # Go to the middle of the file.
        for ch in f":{lines // 2}".encode():
            k.key(bytes([ch]))
        k.key(b"\r")
        k.key(b"i")
        res["type a char (insert)"] = [k.key(b"z") for _ in range(n)]
        res["Enter (split a line)"] = [k.key(b"\r") for _ in range(n)]
        k.key(b"\x1b")
        res["o (open a line)"] = []
        for _ in range(n):
            res["o (open a line)"].append(k.key(b"o"))
            k.key(b"\x1b")
        res["u (undo)"] = [k.key(b"u") for _ in range(n)]
        res["U (redo)"] = [k.key(b"U") for _ in range(n)]
        res["x d (delete a line)"] = []
        for _ in range(n):
            k.key(b"x")
            res["x d (delete a line)"].append(k.key(b"d"))
        print("| key | n | p50 ms | p95 ms | max ms |")
        print("|---|---|---|---|---|")
        for label, xs in res.items():
            print(summary(label, xs))
        # Editor time is the sum of what key() measures: from the write to the
        # frame that answers it. It leaves out the quiet wait key() does after
        # each frame (drain), which is harness time, not editor time.
        t = time.perf_counter()
        edits = []
        for i in range(2000):
            edits.append(k.key(b"a") + k.key(b"y") + k.key(b"\x1b"))
            if i % 100 == 0:
                k.key(b"j")
        wall = time.perf_counter() - t
        time.sleep(0.5)
        print(
            f"2000 edits (a y Esc, each one undo step): editor time {sum(edits) / 1000.0:.2f} s, "
            f"per edit p50 {pct(edits, 50):.2f} ms, p95 {pct(edits, 95):.2f} ms, max {max(edits):.2f} ms; "
            f"RSS after: {rss_kb(k.pid) / 1024:.0f} MB"
        )
        print(f"  (wall time {wall:.1f} s, including the harness's 40 ms quiet wait after each key)")
    finally:
        k.close()
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
