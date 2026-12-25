"""End-to-end tests through `kite mcp` for the editing rules: the waiting
operator in the state, the explicit-selection rule of d / c / y, auto-pairs
in real snippets, block select, and the command-line history of two Kites
running at once.

Usage: python3 -I tests/e2e/test_rules.py <kite-binary> [test names...]
Every test starts a fresh `kite mcp` in a fresh directory.
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_kite  # noqa: E402
from kite_mcp import Kite  # noqa: E402
from test_kite import eq  # noqa: E402

TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


class Dir:
    def __init__(self, files, cache=None):
        self.dir = tempfile.mkdtemp(prefix="kite-rules-")
        subprocess.run(["git", "init", "-q", self.dir], check=True)
        for name, data in files.items():
            with open(os.path.join(self.dir, name), "w", newline="") as f:
                f.write(data)
        with open(os.path.join(self.dir, "kite.toml"), "w") as f:
            f.write("")
        self.cache = cache or tempfile.mkdtemp(prefix="kite-cache-")

    def kite(self, files=()):
        return Kite(test_kite.BINARY, self.dir, files=list(files),
                    config=os.path.join(self.dir, "kite.toml"),
                    env={"XDG_CACHE_HOME": self.cache})

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        shutil.rmtree(self.cache, ignore_errors=True)


def text(k):
    return k.text().rstrip("\n")


@test
def pending_shows_the_waiting_operator():
    d = Dir({"a.txt": "abc\ndef\nghi\n"})
    k = d.kite(["a.txt"])
    try:
        eq(k.keys("ld")["pending"], "d", "d after l waits and shows d")
        eq(k.keys("<esc>j2c")["pending"], "2c", "2c after j shows 2c")
        eq(k.keys("<esc>y")["pending"], "y", "y shows y")
        s = k.keys("<esc>")
        eq(s["pending"], "", "Esc ends it")
        s = k.keys("w")
        eq(s["selection"]["explicit"], True, "w makes an explicit selection")
        s = k.keys("<esc>l")
        eq(s["selection"]["explicit"], False, "l makes a plain cursor")
    finally:
        k.close()
        d.close()


@test
def one_cell_explicit_selections_act_at_once():
    cases = [
        ("abc x def\n", "/x<ret>d", "abc  def"),
        ("a,b\n", "wcX<esc>", "aXb"),
        ("a,b c\n", "wd", "ab c"),
        ("x a b\n", "wed", "x  b"),
        ("a b a\n", "*d", "a b "),
        ("abc\ndef\nghi\n", "jdj", "abc"),
        ("abc\n", "ldl", "ac"),
        ("foo bar baz\n", "wyiwP", "foo barbar baz"),
    ]
    for content, keys, want in cases:
        d = Dir({"a.txt": content})
        k = d.kite(["a.txt"])
        try:
            k.keys(keys)
            eq(text(k), want, f"{content.strip()!r} {keys}")
        finally:
            k.close()
            d.close()


@test
def auto_pairs_type_real_snippets():
    cases = [
        ("a.py", 'iprint(f"{name}")<esc>', 'print(f"{name}")'),
        ("a.py", "iprint(f'x={x}')<esc>", "print(f'x={x}')"),
        ("a.go", 'ifmt.Sprintf("%d", n)<esc>', 'fmt.Sprintf("%d", n)'),
        ("a.js", "ix = `${a}`<esc>", "x = `${a}`"),
        ("a.rs", "ifn f<lt>'a>(x: &'a str) {}<esc>", "fn f<'a>(x: &'a str) {}"),
        ("a.go", "ifunc f() {<ret>x := 1<esc>", "func f() {\n\tx := 1\n}"),
    ]
    for name, keys, want in cases:
        d = Dir({name: ""})
        k = d.kite([name])
        try:
            k.keys(keys)
            eq(text(k), want, f"{name} {keys}")
        finally:
            k.close()
            d.close()


@test
def block_operators_act_on_the_rectangle():
    cases = [
        ("abcd\nefgh\n", "<C-v>jlrz", "zzcd\nzzgh"),
        ("abcd\nefgh\n", "<C-v>jl~", "ABcd\nEFgh"),
        ("abcd\nefgh\nijkl\nmnop\n", "<C-v>jdjj.", "bcd\nfgh\njkl\nnop"),
        ("abcd\nef\nijklmn\n", "<C-v>jj$A;<esc>", "abcd;\nef;\nijklmn;"),
        ("abcd\nefgh\n", "<C-v>jly$p", "abcdab\nefghef"),
        ("\tab\nxxxxab\n", "<C-v>jld", "ab\nab"),
    ]
    for content, keys, want in cases:
        d = Dir({"a.txt": content})
        k = d.kite(["a.txt"])
        try:
            k.keys(keys)
            eq(text(k), want, f"{content!r} {keys}")
        finally:
            k.close()
            d.close()
    d = Dir({"a.txt": "abcd\nefgh\n"})
    k = d.kite(["a.txt"])
    try:
        s = k.keys("<C-v>jp")
        eq((s["error"], s["mode"]), (True, "block"), "p on a block is refused, the block stays")
        eq(text(k), "abcd\nefgh", "nothing changed")
    finally:
        k.close()
        d.close()


@test
def two_kites_keep_each_others_history():
    d = Dir({"a.txt": "foo bar\nline2\n"})
    a = d.kite(["a.txt"])
    b = d.kite(["a.txt"])
    try:
        a.keys(":set wrap<ret>")
        b.keys(":set nu<ret>")
        a.keys("/bar<ret>")
        b.keys(":2<ret>")
    finally:
        a.close()
        b.close()
    path = os.path.join(d.cache, "kite", "history")
    try:
        with open(path) as f:
            got = f.read()
        eq(got, ":set wrap\n:set nu\n:2\n/bar\n", "every entry of both Kites")
        eq(oct(os.stat(path).st_mode & 0o777), "0o600", "history file mode")
        left = [n for n in os.listdir(os.path.dirname(path)) if n.startswith("history.tmp")]
        eq(left, [], "no temporary file is left")
        c = d.kite(["a.txt"])
        try:
            s = c.keys(":<up>")
            eq(s["prompt"], "2", "the newest entry comes first")
            s = c.keys("<up><up>")
            eq(s["prompt"], "set wrap", "the oldest last")
        finally:
            c.close()
    finally:
        d.close()


@test
def history_never_writes_through_a_link():
    d = Dir({"a.txt": "x\n", "victim.txt": "precious\n"})
    try:
        os.makedirs(os.path.join(d.cache, "kite"))
        link = os.path.join(d.cache, "kite", "history")
        os.symlink(os.path.join(d.dir, "victim.txt"), link)
        k = d.kite(["a.txt"])
        try:
            k.keys(":set wrap<ret>")
        finally:
            k.close()
        with open(os.path.join(d.dir, "victim.txt")) as f:
            eq(f.read(), "precious\n", "the link's target is not written")
        eq(os.path.islink(link), False, "the link is replaced by the history file")
    finally:
        d.close()


def main():
    test_kite.BINARY = os.path.abspath(sys.argv[1])
    only = sys.argv[2:] if len(sys.argv) > 2 else None
    passed = failed = 0
    t0 = time.time()
    for fn in TESTS:
        if only and fn.__name__ not in only:
            continue
        try:
            fn()
            passed += 1
            print(f"  ok    {fn.__name__}", flush=True)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  FAIL  {fn.__name__}: {e}", flush=True)
            if os.environ.get("KITE_E2E_TRACE"):
                traceback.print_exc()
    print(f"{passed} passed, {failed} failed ({passed + failed} total) in {time.time() - t0:.1f} s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
