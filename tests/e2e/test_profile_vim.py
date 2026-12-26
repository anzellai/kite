"""End-to-end tests through `kite mcp` for the vim key profile
(`[editor] keys = "vim"`): Normal mode is cursor-first, d / c / y always wait
for a motion or a text object, counts, registers, `.`, Visual, Visual Line
and Visual Block mode, `:` commands, undo and redo, the space-leader keys,
and `:keys`.

Usage: python3 -I tests/e2e/test_profile_vim.py <kite-binary> [test names...]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_e2e import Dir, edits, eq, main, sel, test, text  # noqa: F401

CASES = [
    ("foo bar baz", "dw", "bar baz"),
    ("foo bar baz", "wdw", "foo baz"),
    ("foo bar baz", "2dw", "baz"),
    ("foo bar baz", "d2w", "baz"),
    ("foo bar baz", "wD", "foo "),
    ("foo bar baz", "3x", " bar baz"),
    ("foo bar baz", "x..", " bar baz"),
    ("foo bar", "wX", "foobar"),
    ("abc", "sQ<esc>", "Qbc"),
    ("foo bar baz", "ciwzap<esc>", "zap bar baz"),
    ("foo bar baz", "wcwX<esc>", "foo X baz"),
    ("foo(a, b)", "f(ci(x<esc>", "foo(x)"),
    ("a\nb\nc", "dd", "b\nc"),
    ("a\nb\nc", "2dd", "c"),
    ("foo bar\nx", "wdd", "x"),
    ("a\nb\nc", "dj", "c"),
    ("a\nb", "yyp", "a\na\nb"),
    ("foo bar", "yiwP", "foofoo bar"),
    ("foo bar", '"ayiww"aP', "foo foobar"),
    ("foo bar baz", "dww.", "bar "),
    ("foo bar baz", "dwu", "foo bar baz"),
    ("foo bar baz", "dwu<C-r>", "bar baz"),
    ("foo bar", "gUiw", "FOO bar"),
    ("foo bar", "gUU", "FOO BAR"),
    ("foo bar baz", "wiX<esc>", "foo Xbar baz"),
    ("foo bar baz", "waX<esc>", "foo bXar baz"),
    ("ab\ncd\nef", "vjd", "d\nef"),
    ("ab\ncd\nef", "Vjd", "ef"),
    ("foo bar", "viwd", " bar"),
    ("FOO bar", "veu", "foo bar"),
    ("foo bar", "vllod", " bar"),
    ("abcd\nefgh", "<C-v>jld", "cd\ngh"),
    ("abcd\nefgh", "<C-v>jIX<esc>", "Xabcd\nXefgh"),
    ("foo bar", "qaxq@a", "o bar"),
    ("a b a", ":s/a/c/g<ret>", "c b c"),
]


@test
def vim_edits_match_vim():
    edits("vim", CASES)


@test
def vim_w_moves_the_cursor_with_no_selection():
    d = Dir("vim", {"a.txt": "foo bar baz\n"})
    k = d.kite(["a.txt"])
    try:
        s = k.keys("w")
        eq(sel(s), ((1, 5), (1, 5)), "w (positions count from 1)")
        eq(s["selection"]["text"], "b", "one cell")
        s = k.keys("e")
        eq(sel(s), ((1, 7), (1, 7)), "e")
        s = k.keys("/baz<ret>")
        eq(sel(s), ((1, 9), (1, 9)), "a search lands on the match start")
        s = k.keys("ve")
        eq(s["mode"], "select", "v is Visual mode")
        eq(sel(s), ((1, 9), (1, 11)), "Visual mode keeps the selection")
    finally:
        k.close()
        d.close()


@test
def vim_operator_waits_and_shows_in_pending():
    d = Dir("vim", {"a.txt": "foo bar\n"})
    k = d.kite(["a.txt"])
    try:
        s = k.keys("wd")
        eq(s["pending"], "d", "d waits after w")
        s = k.keys("<esc>")
        eq(s["pending"], "", "Esc cancels")
        eq(text(k), "foo bar", "nothing changed")
    finally:
        k.close()
        d.close()


@test
def vim_space_leader_keys():
    d = Dir("vim", {"a.txt": "a\n", "b.txt": "b\n"})
    k = d.kite(["a.txt"])
    try:
        for keys, title in [("<space>ff", "files"), ("<space>fb", "buffers"),
                            ("<space>?", "keys and commands (vim)")]:
            s = k.keys(keys)
            for _ in range(50):
                if s["mode"] == "picker":
                    break
                s = k.state()
            eq(s["mode"], "picker", keys)
            eq(s["picker"]["title"].startswith(title), True, f"{keys}: {s['picker']['title']}")
            k.keys("<esc>")
        s = k.keys("<space>e")
        eq(s["tree"]["visible"], True, "space e opens the file tree")
    finally:
        k.close()
        d.close()


@test
def vim_keys_command_lists_the_vim_table():
    d = Dir("vim", {"a.txt": "a\n"})
    k = d.kite(["a.txt"])
    try:
        s = k.keys(":keys<ret>")
        eq(s["picker"]["title"], "keys and commands (vim)", ":keys")
        s = k.keys("Vim x")
        eq(any(i.startswith("x ") for i in s["picker"]["items"]), True,
           f"x is delete_char: {s['picker']['items']}")
        k.keys("<esc>")
        s = k.keys(":keys<ret>(select)")
        eq(s["picker"]["count"] >= 5, True, f"Visual keys listed: {s['picker']['items']}")
    finally:
        k.close()
        d.close()


@test
def vim_zz_writes_and_quits_message():
    d = Dir("vim", {"a.txt": "abc\n"})
    k = d.kite(["a.txt"])
    try:
        k.keys("x")
        k.keys("ZZ")
        eq(d.read("a.txt"), "bc\n", "ZZ writes the file")
    finally:
        k.close()
        d.close()


if __name__ == "__main__":
    main()
