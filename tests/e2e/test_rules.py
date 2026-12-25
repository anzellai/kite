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
        # Helix: y yanks "foo ", i inserts, "wP" is text (no text-object retry).
        ("foo bar baz\n", "wyiwP", "wPfoo bar baz"),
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
def same_operator_key_after_a_selection_is_the_vim_line_operator():
    # d / y acted on an explicit selection, and the next key is the same
    # operator key (a count may come between): Kite puts the text back and
    # runs Vim's dd / yy on the cursor line. There is no cc rescue (c is
    # Helix: the keys after it are text). Nothing is left waiting.
    cases = [
        ("a\nb foo\nc\nd\n", "/foo<ret>dd", "a\nc\nd", "b foo\n"),
        ("a\nb foo\nc\nd\n", "/foo<ret>ddj", "a\nc\nd", "b foo\n"),
        ("a\nb foo\nc\nd\n", "yypdd", "a\nb foo\nc\nd", "a\n"),
        ("a b c\nz\n", "*dd", "z", "a b c\n"),
        ("a b c\nz\n", "*ddj", "z", "a b c\n"),
        ("a\nb foo\nc\nd\n", "/foo<ret>d2d", "a\nd", "b foo\nc\n"),
        ("a\nb foo\nc\nd\n", "/foo<ret>yy", "a\nb foo\nc\nd", "b foo\n"),
        ("a\nb foo\nc\nd\n", "/foo<ret>y2yP", "a\nb foo\nc\nb foo\nc\nd", None),
        # Helix: c changes the selection and "cX" is text (no cc rescue).
        ("    abc def\nz\n", "wccX<esc>", "cXabc def\nz", None),
        ("abc def\nz\n", "wc2cX<esc>", "2cXdef\nz", None),
        ("abc def\nz\n", "wddj", "z", None),
    ]
    for content, keys, want, _ in cases:
        d = Dir({"a.txt": content})
        k = d.kite(["a.txt"])
        try:
            s = k.keys(keys)
            eq(text(k), want, f"{content!r} {keys}")
            eq(s["pending"], "", f"{keys}: nothing waits")
        finally:
            k.close()
            d.close()
    # The register holds the lines, so p puts them back as lines.
    d = Dir({"a.txt": "a\nb foo\nc\n"})
    k = d.kite(["a.txt"])
    try:
        k.keys("/foo<ret>ddp")
        eq(text(k), "a\nc\nb foo", "dd put the line in the register")
        k.keys("u")
        eq(text(k), "a\nc", "u undoes the paste")
        k.keys("u")
        eq(text(k), "a\nb foo\nc", "one more u brings the line back: the selection delete left no step")
    finally:
        k.close()
        d.close()
    # Any other key after the operator acts as usual.
    cases = [
        ("a\nb foo\nc\nd\n", "/foo<ret>dj", "a\nb \nc\nd"),
        ("abc def\nz\n", "wdx", "def\nz"),
        ("abc def ghi\n", "wd3l", "def ghi"),
        ("a\nb foo\nc\nd\n", "/foo<ret>yp", "a\nb foofoo\nc\nd"),
    ]
    for content, keys, want in cases:
        d = Dir({"a.txt": content})
        k = d.kite(["a.txt"])
        try:
            s = k.keys(keys)
            eq(text(k), want, f"{content!r} {keys}")
            eq(s["pending"], "", f"{keys}: nothing waits")
        finally:
            k.close()
            d.close()


def run_cases(cases):
    for name, content, keys, want in cases:
        d = Dir({name: content})
        k = d.kite([name])
        try:
            k.keys(keys)
            eq(k.text(), want, f"{name} {content!r} {keys}")
        finally:
            k.close()
            d.close()


@test
def indent_like_enter_for_o_and_O():
    run_cases([
        ("a.go", "func f() {\n}\n", "ox<esc>", "func f() {\n\tx\n}\n"),
        ("a.go", "func f() {\n}\n", "jOx<esc>", "func f() {\n\tx\n}\n"),
        ("a.py", "if x:\n", "oy<esc>", "if x:\n    y\n"),
        ("a.js", "f(a, [\n]);\n", "jOx<esc>", "f(a, [\n  x\n]);\n"),
        ("a.txt", "  a\n", "ob<esc>", "  a\n  b\n"),
    ])


@test
def a_closer_kite_put_on_its_own_line_is_stepped_over():
    run_cases([
        ("a.go", "", "ifunc f() {<ret>x := 1<ret>}<esc>", "func f() {\n\tx := 1\n}\n"),
        ("a.go", "", "ifunc f() {<ret>}<esc>", "func f() {\n}\n"),
        ("a.go", "", "ifunc f() {<ret>x := 1}<esc>", "func f() {\n\tx := 1\n}\n"),
        ("a.js", "", "ifoo(function() {<ret>x()<ret>});<esc>", "foo(function() {\n  x()\n});\n"),
        ("a.js", "", "ix = [<ret>1,<ret>],<esc>", "x = [\n  1,\n],\n"),
        ("a.py", "", "ix = f(<ret>1<ret>)<esc>", "x = f(\n    1\n)\n"),
        # A closer the file already had (not one Kite put in) stays.
        ("a.go", "func f() {\n\tx\n}\n", "jA<ret>}<esc>", "func f() {\n\tx\n}\n}\n"),
    ])


@test
def a_line_left_with_only_its_indent_is_emptied():
    run_cases([
        ("a.go", "func f() {\n}\n", "o<esc>", "func f() {\n\n}\n"),
        ("a.go", "", "ifunc f() {<ret><esc>", "func f() {\n\n}\n"),
        ("a.go", "", "ifunc f() {<ret><ret>x<esc>", "func f() {\n\n\tx\n}\n"),
        ("a.go", "func f() {\n\ty\n}\n", "jo<up><esc>", "func f() {\n\ty\n\n}\n"),
        # A line that had blanks before Kite came is left alone.
        ("a.txt", "a\n   \nb\n", "ji<esc>", "a\n   \nb\n"),
    ])


@test
def backspace_in_space_indent_goes_to_the_previous_stop():
    run_cases([
        ("a.py", "if x:\n", "A<ret><bs>y<esc>", "if x:\ny\n"),
        ("a.py", "x = 1\n", "o      <bs>z<esc>", "x = 1\n    z\n"),
        ("a.py", "x = 1\n", "o        <bs><bs>z<esc>", "x = 1\nz\n"),
        ("a.py", "x = 1\n", "oa  <bs>z<esc>", "x = 1\na z\n"),
    ])


@test
def indent_rules_by_language():
    run_cases([
        ("a.py", "if x:\n    y\n", "jA<ret>else:<ret>z<esc>", "if x:\n    y\nelse:\n    z\n"),
        ("a.py", "try:\n    y\n", "jA<ret>except E:<ret>z<ret>finally:<esc>",
         "try:\n    y\nexcept E:\n    z\nfinally:\n"),
        ("a.py", "if a:\n    if b:\n        x\n    y\n", "GA<ret>elif c:<esc>",
         "if a:\n    if b:\n        x\n    y\nelif c:\n"),
        ("a.yaml", "", "ikey:<ret>a: 1<esc>", "key:\n  a: 1\n"),
        ("a.yaml", "items:\n", "A<ret>- name: a<ret>value: b<esc>", "items:\n  - name: a\n    value: b\n"),
        ("a.sh", "", "iif x; then<ret>echo<ret>fi<esc>", "if x; then\n    echo\nfi\n"),
        ("a.sh", "", "ifor i in a; do<ret>echo<ret>done<ret>x<esc>", "for i in a; do\n    echo\ndone\nx\n"),
        ("a.sh", "", "iif x; then<ret>a<ret>else<ret>b<ret>fi<esc>", "if x; then\n    a\nelse\n    b\nfi\n"),
        ("a.lua", "", "ifunction f()<ret>return 1<ret>end<esc>", "function f()\n  return 1\nend\n"),
        ("a.lua", "", "iif x then<ret>y()<ret>end<esc>", "if x then\n  y()\nend\n"),
        ("a.rb", "", "ix.each do |y|<ret>p y<ret>end<esc>", "x.each do |y|\n  p y\nend\n"),
        ("a.rb", "", "idef f<ret>if x<ret>y<ret>end<ret>end<esc>", "def f\n  if x\n    y\n  end\nend\n"),
    ])


@test
def comments_and_list_items_go_on_and_stop():
    run_cases([
        ("a.go", "// hello\n", "A<ret>world<ret><ret>x<esc>", "// hello\n// world\nx\n"),
        ("a.go", "\t// hello\n", "A<ret>w<esc>", "\t// hello\n\t// w\n"),
        ("a.py", "# a\n", "A<ret>b<esc>", "# a\n# b\n"),
        ("a.lua", "-- a\n", "A<ret>b<esc>", "-- a\n-- b\n"),
        ("a.lisp", "; a\n", "A<ret>b<esc>", "; a\n; b\n"),
        ("a.sh", "#!/bin/sh\n", "A<ret>x<esc>", "#!/bin/sh\nx\n"),
        ("a.md", "- a\n", "A<ret>b<ret><ret>c<esc>", "- a\n- b\nc\n"),
        ("a.md", "* a\n", "A<ret>b<esc>", "* a\n* b\n"),
        ("a.md", "1. a\n", "A<ret>b<esc>", "1. a\n2. b\n"),
        ("a.md", "- [x] a\n", "A<ret>b<esc>", "- [x] a\n- [ ] b\n"),
        ("a.md", "# Title\n", "A<ret>x<esc>", "# Title\nx\n"),
    ])


def cursor(s):
    return (s["cursor"]["line"], s["cursor"]["col"])


@test
def vertical_moves_keep_the_screen_column():
    d = Dir({"a.txt": "\tx\nabcdefgh\n\u65e5\u672cxy\nabcdefgh\nab\nabcdefgh\n"})
    k = d.kite(["a.txt"])
    try:
        s = k.keys("l")
        eq(cursor(s), (1, 2), "on x after the tab")
        s = k.keys("j")
        eq(cursor(s), (2, 5), "j keeps the cell of x (after a 4-cell tab)")
        s = k.keys("gg0jlllj")
        eq(cursor(s), (3, 2), "cell 3 is the second half of a wide character")
        s = k.keys("j")
        eq(cursor(s), (4, 4), "back on cell 3, not on the 2nd character")
        s = k.keys("$jj")
        eq(cursor(s), (6, 8), "the goal stays over a short line")
        s = k.keys("gg0l<C-v>jj")
        eq((s["selection"]["anchor"]["col"], s["selection"]["head"]["col"]), (2, 3),
           "a block keeps the screen column over a wide character")
    finally:
        k.close()
        d.close()


@test
def block_o_swaps_corners_and_x_deletes_the_block():
    d = Dir({"a.txt": "abcd\nefgh\n"})
    k = d.kite(["a.txt"])
    try:
        s = k.keys("<C-v>jl")
        eq((cursor(s), (s["selection"]["anchor"]["line"], s["selection"]["anchor"]["col"])),
           ((2, 2), (1, 1)), "block")
        s = k.keys("o")
        eq((cursor(s), (s["selection"]["anchor"]["line"], s["selection"]["anchor"]["col"])),
           ((1, 1), (2, 2)), "o: opposite corner")
        eq((s["mode"], text(k)), ("block", "abcd\nefgh"), "o changed no text")
        s = k.keys("O")
        eq((cursor(s), (s["selection"]["anchor"]["line"], s["selection"]["anchor"]["col"])),
           ((1, 2), (2, 1)), "O: the other corner of the same line")
        s = k.keys("x")
        eq(text(k), "cd\ngh", "x deletes the block")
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

# The one rule (docs/keys.md): with an explicit selection the operator acts at
# once, Helix style, and the keys after it are never read back as part of a
# Vim operator. Each case is a Judge reproduction where the old rescue lost
# text; the file on disk after :w is checked too.
ONE_RULE = [
    ("foo bar\n", "wcclass <esc>", "class bar\n"),
    ("foo bar\n", "wcawful<esc>", "awfulbar\n"),
    ("foo bar\n", 'wca"x"<esc>', 'a"x"bar\n'),
    ("foo bar\nl2\nl3\n", "wc2cd<esc>", "2cdbar\nl2\nl3\n"),
    ("foo bar baz\n", "/bar<ret>cccc<esc>", "foo ccc baz\n"),
    ("foo bar\nc d\n", "wdiprint <esc>", "print bar\nc d\n"),
    ("foo bar\nc d\n", "wdiwhile <esc>", "while bar\nc d\n"),
    ("foo bar baz\n", "wyiw<esc>", "wfoo bar baz\n"),
    ("f(a) b\nz\n", "xda(<esc>", "z()\n"),
    # The one exception: dd / yy straight after d / y on a one-line selection.
    ("foo bar\nc d\n", "wdd", "c d\n"),
    ("foo x\nb\nc\n", "wd2d", "c\n"),
]


@test
def the_one_rule_never_reads_keys_back_after_an_explicit_selection():
    for content, keys, want in ONE_RULE:
        d = Dir({"a.txt": content})
        k = d.kite(["a.txt"])
        try:
            s = k.keys(keys)
            eq(k.text(), want, f"{content!r} {keys}")
            eq(s["pending"], "", f"{keys}: nothing waits")
            k.keys(":w<ret>")
            with open(os.path.join(d.dir, "a.txt")) as f:
                eq(f.read(), want, f"{keys}: the file on disk after :w")
        finally:
            k.close()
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
