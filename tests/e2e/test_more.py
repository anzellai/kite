"""End-to-end tests through `kite mcp` for directories, more keys and
commands, long lines, highlighting and path rules.

Usage: python3 -I tests/e2e/test_more.py <kite-binary> [test names...]
Every test starts a fresh `kite mcp` in a fresh copy of the fixtures.
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_kite  # noqa: E402
from kite_mcp import Kite  # noqa: E402
from test_kite import Ctx, cur, eq, seltext, tool_error  # noqa: E402

TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


def put(c, name, data):
    full = c.path(name)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", newline="") as f:
        f.write(data)


def get(c, name):
    with open(c.path(name), encoding="utf-8", newline="") as f:
        return f.read()


# ── Directories ────────────────────────────────────────────────────


@test
def directory_argument_opens_the_tree():
    for arg in (".", "sub"):
        c = Ctx(files=(arg,))
        with c as k:
            s = k.state()
            t = s["tree"]
            eq((t["visible"], t["focused"], s["mode"]), (True, True, "tree"), f"kite {arg}")
            assert "is a directory" not in s["message"], s["message"]
            if arg == "sub":
                eq(t["rows"], ["deep.txt", "other.txt"], "rooted at sub")
                s = k.keys("<tab><space>f")
                eq(s["picker"]["items"], ["sub/deep.txt", "sub/other.txt"], "SPC f under the root")
            else:
                assert "sub/" in t["rows"], t["rows"]
            eq(s["file"], "", "no buffer for the directory")


@test
def edit_command_opens_a_directory():
    c = Ctx()
    with c as k:
        s = k.keys(":e sub<ret>")
        assert "is a directory" not in s["message"], s["message"]
        eq((s["tree"]["visible"], s["tree"]["rows"]), (True, ["deep.txt", "other.txt"]), ":e sub")
        s = k.keys("l")
        eq(s["file"], "sub/deep.txt", "l opens from the new root")
        s = k.call("open", path="sub")
        eq(s["tree"]["visible"], True, "open tool on a directory")


# ── Highlighting ───────────────────────────────────────────────────


def kinds(s, line):
    return [(h["col"], h["endCol"], h["kind"]) for h in s["highlights"] if h["line"] == line]


@test
def builtin_highlighting_without_a_server():
    c = Ctx(files=())
    with c as k:
        put(c, "data.json", '{"name": "kite", "n": [1, 2.5]}\n')
        put(c, "app.conf", 'key = "value" # note 42\n')
        put(c, "plain.txt", 'just "words" 12\n')
        s = k.call("open", path="data.json")
        eq(s["highlightSource"], "builtin", "no server for JSON here")
        got = kinds(s, 1)
        assert (2, 8, "string") in got, got
        assert (10, 16, "string") in got, got
        assert (24, 25, "number") in got and (27, 30, "number") in got, got
        assert (1, 2, "bracket") in got and (31, 32, "bracket") in got, got
        scr = k.screen()
        styles = scr["styles"][0]
        assert {"col": 6, "width": 6, "style": "syntax-string", "text": '"name"'} in styles, styles
        assert any(x["style"] == "syntax-number" and x["text"] == "2.5" for x in styles), styles
        s = k.call("open", path="app.conf")
        got = kinds(s, 1)
        assert (7, 14, "string") in got and (15, 24, "comment") in got, got
        s = k.call("open", path="plain.txt")
        eq(kinds(s, 1), [], "a file of no known language has no colours")


@test
def builtin_highlighting_follows_edits_and_theme_keys():
    c = Ctx(files=())
    with c as k:
        put(c, "x.json", '[1]\n')
        s = k.call("open", path="x.json")
        s = k.keys('A, "s"<esc>')
        got = kinds(s, 1)
        assert (6, 9, "string") in got, got
    # A [theme] syntax key changes the colour; an unknown one is a warning.
    c = Ctx(files=())
    with c as k:
        k.close()
        with open(c.path("kite.toml"), "a") as f:
            f.write('\n[theme]\nsyntax-string = "#ff0000"\nsyntax-nope = "#00ff00"\n')
        k2 = Kite(test_kite.BINARY, c.dir, files=[], config=c.path("kite.toml"))
        try:
            s = k2.state()
            assert any("syntax-nope" in w for w in s["warnings"]), s["warnings"]
            assert not any("syntax-string" in w for w in s["warnings"]), s["warnings"]
        finally:
            k2.close()


@test
def long_line_highlighting_reads_only_the_window():
    c = Ctx(files=())
    with c as k:
        put(c, "one.json", "{" + ",".join(f'"k{i}":{i}' for i in range(5000)) + "}\n")
        s = k.call("open", path="one.json")
        s = k.keys("40000l")
        got = kinds(s, 1)
        assert got and all(a >= 40000 - 400 for a, _, _ in got), got[:3]
        assert any(kind == "string" for _, _, kind in got), got[:5]


# ── More keys ──────────────────────────────────────────────────────


def fresh(text, name="p.txt", size="24x80"):
    """A Ctx with one file of `text`, opened."""
    c = Ctx(files=(), size=size)
    put(c, name, text)
    c.k.call("open", path=name)
    return c


@test
def line_select_V():
    c = fresh("a\nb\nc\nd\n")
    with c as k:
        s = k.keys("Vj")
        eq((s["mode"], seltext(s)), ("select", "a\nb\n"), "V then j selects two whole lines")
        k.keys("d")
        eq(k.text(), "c\nd\n", "V j d")
        k.keys("ugg")
        s = k.keys("jjVk")
        eq(seltext(s), "b\nc\n", "V then k from line 3")
        s = k.keys("V")
        eq((s["mode"], seltext(s)), ("normal", "b"), "V again leaves line select")


@test
def redo_zz_and_ZZ():
    c = fresh("one\ntwo\n")
    with c as k:
        k.keys("xd")
        k.keys("u")
        eq(k.text(), "one\ntwo\n", "u")
        k.keys("<C-r>")
        eq(k.text(), "two\n", "C-r redoes")
        s = k.keys("Aa<esc>ZZ")
        eq(s["quit"], True, "ZZ quits")
        eq(get(c, "p.txt"), "twoa\n", "ZZ writes first")
    c = fresh("x\n")
    with c as k:
        s = k.keys("xdZQ")
        eq((s["quit"], get(c, "p.txt")), (True, "x\n"), "ZQ quits without a write")
    c = fresh("".join(f"line {i}\n" for i in range(1, 61)), size="12x80")
    with c as k:
        s = k.keys("30Gzz")
        eq(s["top"], 30 - 5, "zz: line 30 in the middle of 10 rows")
        s = k.keys("zt")
        eq(s["top"], 30 - 3, "zt keeps scrolloff")
        s = k.keys("zb")
        eq(s["top"], 30 - 10 + 1 + 3, "zb")


@test
def goto_file_gf():
    c = Ctx(files=())
    with c as k:
        put(c, "notes.txt", "see sub/two.txt:2 here\nand other.txt there\n")
        put(c, "sub/two.txt", "first\nsecond\n")
        put(c, "sub/other.txt", "x\n")
        k.call("open", path="notes.txt")
        s = k.keys("4lgf")
        eq((s["file"], cur(s)[0]), ("sub/two.txt", 2), "gf on path:line")
        s = k.call("open", path="sub/other.txt")
        put(c, "sub/rel.txt", "other.txt\n")
        s = k.call("open", path="sub/rel.txt")
        s = k.keys("gf")
        eq(s["file"], "sub/other.txt", "gf looks beside the current file")
        put(c, "none.txt", "missing.txt\n")
        k.call("open", path="none.txt")
        s = k.keys("gf")
        assert "no file missing.txt" in s["message"], s["message"]


@test
def increment_decrement_and_C_a():
    c = fresh("x = 41 and -3, 007\n")
    with c as k:
        k.keys("+")
        eq(k.line(1), "x = 42 and -3, 007\n".rstrip("\n"), "+ on the first number after the cursor")
        k.keys("5+")
        eq(k.line(1), "x = 47 and -3, 007", "a count adds it")
        k.keys("<C-x>-")
        eq(k.line(1), "x = 45 and -3, 007", "C-x and - take one")
        k.keys("w")
        k.keys("w+")
        eq(k.line(1), "x = 45 and -2, 007", "a minus sign is part of the number")
        k.keys("$+")
        eq(k.line(1), "x = 45 and -2, 008", "leading zeros stay")
        s = k.keys("$<C-a>")
        eq(cur(s), (1, 1), "C-a goes to the line start (the Helix and Neovim mirror habit)")
        s = k.keys("<C-e>")
        eq(cur(s)[1], 18, "C-e goes to the line end")
        s = k.keys("i<C-e>!<esc>")
        eq(k.line(1), "x = 45 and -2, 008!", "Insert C-e")


@test
def replace_mode_R():
    c = fresh("abcdef\nab\n")
    with c as k:
        s = k.keys("Rxy")
        eq(s["mode"], "replace", "R is Replace mode")
        k.keys("<esc>")
        eq(k.line(1), "xycdef", "R types over")
        k.keys("0Rxyz<bs><bs><esc>")
        eq(k.line(1), "xycdef", "Backspace in R puts the text back")
        k.keys("jlRxyz<esc>")
        eq(k.line(2), "axyz", "R past the line end adds")


@test
def substitute_commands_and_ampersand():
    c = fresh("a a\na a\nb b\n")
    with c as k:
        k.keys(":s/a/X/<ret>")
        eq(k.text(), "X a\na a\nb b\n", ":s on the cursor line, first match")
        k.keys("j&")
        eq(k.text(), "X a\nX a\nb b\n", "& repeats it on the next line")
        k.keys(":%s/(\\w) (\\w)/$2-$1/g<ret>")
        eq(k.text(), "a-X\na-X\nb-b\n", ":%s with groups and g")
        k.keys("u")
        s = k.keys(":%s#a#Q#g<ret>")
        eq(k.text(), "X Q\nX Q\nb b\n", "another delimiter")
        s = k.keys(":%s/zzz/y/<ret>")
        assert "pattern not found" in s["message"], s["message"]
        s = k.keys(":1,2s/X/Y/<ret>")
        eq(k.text(), "Y Q\nY Q\nb b\n", ":N,Ms")
        s = k.keys(":s/a/b/c<ret>")
        assert "not supported" in s["message"], s["message"]


@test
def select_regex_s_and_star_whole_word():
    c = fresh("aa bbb cc bbbb\nfoo foobar foo\n")
    with c as k:
        s = k.keys("xsb+<ret>")
        eq(seltext(s), "bbb", "s selects the first match in the selection")
        s = k.keys("n")
        eq(seltext(s), "bbbb", "n goes on to the next match")
        s = k.keys("j0*")
        eq((cur(s), seltext(s)), ((2, 14), "foo"), "* skips foobar: whole words only")


@test
def macros_and_registers():
    c = fresh("a\nb\nc\nd\n")
    with c as k:
        s = k.keys("qq")
        assert "recording @q" in s["message"], s["message"]
        k.keys("A!<esc>jq")
        eq(k.text(), "a!\nb\nc\nd\n", "the recorded keys ran once")
        k.keys("@q")
        eq(k.text(), "a!\nb!\nc\nd\n", "@q plays it")
        k.keys("@@")
        eq(k.text(), "a!\nb!\nc!\nd\n", "@@ plays the last one")
        s = k.keys("@z")
        assert "no macro" in s["message"], s["message"]
    c = fresh("one\ntwo\nthree\n")
    with c as k:
        k.keys('x"ay')
        k.keys('jx"by')
        k.keys('jx"_d')
        s = k.state()
        k.keys('gg"bP')
        eq(k.text(), "two\none\ntwo\n", '"bP pastes register b; "_d kept nothing')
        k.keys('"aP')
        eq(k.text(), "one\ntwo\none\ntwo\n", '"aP pastes register a')
        k.keys('ggx"Ay<esc>')
        k.keys('G"ap')
        eq(k.text(), "one\ntwo\none\ntwo\none\none\n", '"A appends to a')


@test
def noh_set_edit_bang_cq_and_splits():
    c = fresh("abc\nabd\n")
    with c as k:
        k.keys("/ab<ret>")
        scr = k.screen()
        marks = [x for row in scr["styles"] for x in row if x["style"] == "search-match"]
        assert len(marks) >= 1, scr["styles"][:2]
        k.keys(":noh<ret>")
        scr = k.screen()
        marks = [x for row in scr["styles"] for x in row if x["style"] == "search-match"]
        eq(marks, [], ":noh hides the matches")
        s = k.keys(":set ts=8 nonu<ret>")
        assert s["message"].startswith("set "), s["message"]
        s = k.keys(":set<ret>")
        assert "tabstop=8" in s["message"] and "nonumber" in s["message"], s["message"]
        scr = k.screen()
        assert scr["lines"][0].startswith("abc"), scr["lines"][0]
        s = k.keys(":set bogus<ret>")
        assert "unknown option" in s["message"], s["message"]
        k.keys("xd")
        s = k.keys(":e!<ret>")
        eq((k.text(), s["dirty"]), ("abc\nabd\n", False), ":e! drops the changes")
        s = k.keys(":vs<ret>")
        assert "not supported yet" in s["message"], s["message"]
        s = k.keys(":sp<ret>")
        assert "not supported yet" in s["message"], s["message"]
        s = k.keys("<C-z>")
        assert "no terminal to suspend" in s["message"], s["message"]
        eq(s["quit"], False, "C-z in kite mcp does not end the session")
        s = k.keys("x:cq<ret>")
        eq(s["quit"], True, ":cq quits")
        eq(get(c, "p.txt"), "abc\nabd\n", ":cq writes nothing")


# ── Names with a colon ─────────────────────────────────────────────


@test
def colon_names_open_rule():
    c = Ctx(files=())
    with c as k:
        put(c, "a:2", "exact name\n")
        put(c, "b", "one\ntwo\nthree\n")
        s = k.call("open", path="a:2")
        eq((s["file"], k.line(1)), ("a:2", "exact name"), "a file of the whole name opens")
        s = k.call("open", path="b:2")
        eq((s["file"], cur(s)), ("b", (2, 1)), "no file b:2: open b at line 2")
        s = k.call("open", path="b:3:2")
        eq((s["file"], cur(s)), ("b", (3, 2)), "path:line:col")
        s = k.call("open", path="new:thing")
        eq(s["file"], "new:thing", "a colon before a non-number is part of the name")
    c = Ctx(files=("a:2",))
    with c as k:
        put(c, "x", "")
    d = test_kite.tempfile.mkdtemp(prefix="kite-colon-")
    with open(os.path.join(d, "c:5"), "w") as f:
        f.write("boot\n")
    k = Kite(test_kite.BINARY, d, files=["c:5"])
    try:
        s = k.state()
        eq((s["file"], k.line(1)), ("c:5", "boot"), "a command-line name with a colon")
    finally:
        k.close()


@test
def grep_picker_reads_colons_in_names():
    c = Ctx(files=())
    with c as k:
        put(c, "w:1:x.txt", "zzneedle: here\n")
        s = k.keys("<space>/zzneedle<ret>")
        items = [i for i in s["picker"]["items"] if "zzneedle" in i]
        assert items and items[0].startswith("w:1:x.txt:1:1:"), items
        s = k.keys("<ret>")
        eq((s["file"], cur(s)), ("w:1:x.txt", (1, 1)), "the grep match opens the right file")


# ── Recovery marker at end of input ────────────────────────────────


@test
def mcp_eof_removes_its_recovery_marker():
    c = Ctx(files=("t.txt",))
    with c as k:
        k.state()
        for _ in range(50):
            if k.recovery_files():
                break
            time.sleep(0.05)
            k.state()
        assert k.recovery_files(), "a marker while the session runs"
        k.close()
        eq(k.recovery_files(), [], "end of input removes the marker")
    c = Ctx(files=("t.txt",))
    with c as k:
        k.keys("xd")
        for _ in range(60):
            if any(open(os.path.join(k.recover_dir, f)).read().count("\n") > 3 for f in k.recovery_files()):
                break
            time.sleep(0.05)
            k.state()
        k.close()
        eq(len(k.recovery_files()), 1, "a buffer with unsaved changes keeps its copy")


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
