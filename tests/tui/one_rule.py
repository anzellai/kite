"""The one rule of d / c / y in the real terminal UI, typed as a person types:
0.25 s between keys, then :wq, then the file on disk is checked. With an
explicit selection the operator acts at once (Helix) and the keys after it are
never read back as part of a Vim operator; `dd` / `yy` straight after `d` /
`y` on a one-line selection is the one exception (docs/keys.md).

Usage: python3 -I tests/tui/one_rule.py <kite-binary>
"""
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ptykite import PtyKite, reap_all, watchdog  # noqa: E402

ESC = "\x1b"
CASES = [
    ("foo bar\n", list("wcclass ") + [ESC], "class bar\n"),
    ("foo bar\n", list("wcawful") + [ESC], "awfulbar\n"),
    ("foo bar\n", list('wca"x"') + [ESC], 'a"x"bar\n'),
    ("foo bar\nl2\nl3\n", list("wc2cd") + [ESC], "2cdbar\nl2\nl3\n"),
    ("foo bar baz\n", list("/bar\rcccc") + [ESC], "foo ccc baz\n"),
    ("foo bar\nc d\n", list("wdiprint ") + [ESC], "print bar\nc d\n"),
    ("foo bar\nc d\n", list("wdiwhile ") + [ESC], "while bar\nc d\n"),
    ("foo bar\nc d\n", list("wdd"), "c d\n"),
    ("foo x\nb\nc\n", list("wd2d"), "c\n"),
    ("foo bar\nz\n", list('w"ayy"ap'), "foo bar\nfoo bar\nz\n"),
]


def main():
    binary = os.path.abspath(sys.argv[1])
    root = tempfile.mkdtemp(prefix="kite-onerule-")
    watchdog(300)
    failures = []
    try:
        for i, (content, keys, want) in enumerate(CASES):
            d = os.path.join(root, str(i))
            os.mkdir(d)
            path = os.path.join(d, "a.txt")
            with open(path, "w") as f:
                f.write(content)
            k = PtyKite(binary, ["a.txt"], d, rows=20, cols=70)
            if not k.wait_frames(1, contains=b"a.txt", timeout=20):
                failures.append(f"case {i}: no first frame")
                k.kill()
                continue
            for key in keys + [":", "w", "q", "\r"]:
                os.write(k.fd, key.encode())
                k.read_until(lambda b: False, 0.25)
            code = k.wait_exit(10.0)
            if code is None:
                k.kill()
            got = open(path).read()
            name = "".join(keys).replace(ESC, "<esc>").replace("\r", "<ret>")
            ok = got == want and code == 0
            print(("  ok    " if ok else "  FAIL  ") + f"{content!r} {name} :wq -> {got!r} (exit {code})", flush=True)
            if not ok:
                failures.append(f"{name}: want {want!r}, got {got!r} (exit {code})")
            try:
                os.close(k.fd)
            except OSError:
                pass
    finally:
        reap_all()
        shutil.rmtree(root, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s) of {len(CASES)}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
