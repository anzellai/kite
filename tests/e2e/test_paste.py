"""A paste over 1 MiB, delivered in 1 MiB pieces as a terminal delivers a
bracketed paste, is one paste and one undo step (kite mcp `paste` tool).

Usage: python3 -B -I tests/e2e/test_paste.py <kite-binary>
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kite_mcp import Kite  # noqa: E402

failures = []


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what, flush=True)
    if not cond:
        failures.append(what)


def text_of(k):
    b = k.call("buffer")
    return b["text"] if isinstance(b, dict) else b


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-paste-")
    try:
        with open(os.path.join(d, "a.txt"), "w") as f:
            f.write("one\ntwo\n")
        line = "y" * 99 + "\n"
        # 3 MiB of lines that end with a newline: line-wise, as `p` does. The
        # pieces end in the middle of a line, so a piece taken as its own
        # paste would go in char-wise and in the wrong place.
        big = line * (3 * 1024 * 1024 // 100 + 7)
        # And an exact number of pieces (no shorter last piece).
        exact = ("z" * 1023 + "\n") * (2 * 1024)
        for name, text in (("3 MiB", big), ("exactly 2 MiB", exact)):
            k = Kite(binary, d, files=["a.txt"])
            try:
                st = k.call("paste", text=text)
                check(st.get("mode") == "normal", f"{name}: back in Normal mode ({st.get('mode')})")
                got = text_of(k)
                check(got == "one\n" + text + "two\n", f"{name}: pasted once, line-wise below line 1 (len {len(got)})")
                k.keys("u")
                check(text_of(k) == "one\ntwo\n", f"{name}: one u undoes the whole paste")
                st = k.keys("u")
                check("oldest" in (st.get("message") or ""), f"{name}: and it was one undo step ({st.get('message')!r})")
                k.keys("<C-r>")
                check(text_of(k) == "one\n" + text + "two\n", f"{name}: one redo puts it back")
            finally:
                k.close()
        # A small paste in Normal mode is unchanged: it goes in at once.
        k = Kite(binary, d, files=["a.txt"])
        try:
            k.call("paste", text="hi")
            check(text_of(k) == "ohine\ntwo\n", f"a small paste goes after the cursor ({text_of(k)!r})")
        finally:
            k.close()
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
