"""End-to-end tests through `kite mcp` for the helix key profile
(`[editor] keys = "helix"`): select then act, no Vim operator grammar,
Helix's goto, match, view and space menus, and `:keys`. Also the profile
setting itself: an unknown profile warns and Kite keeps the hybrid keys.

Usage: python3 -I tests/e2e/test_profile_helix.py <kite-binary> [test names...]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_e2e import Dir, edits, eq, main, sel, test, text  # noqa: F401

CASES = [
    ("foo bar", "wd", "bar"),
    ("foo bar", "d", "oo bar"),
    ("abc", "dd", "c"),
    ("foo bar baz", "dw", "oo bar baz"),
    ("a\nb", "xd", "b"),
    ("a\nb\nc", "xxd", "c"),
    ("foo bar", "ecX<esc>", "X bar"),
    ("foo bar", "eyP", "foofoo bar"),
    ("foo bar", "%d", ""),
    ("AB cd", "e`", "ab cd"),
    ("ab cd", "e<A-`>", "AB cd"),
    ("abc", "duU", "bc"),
    ("a\nb", "xJ", "a b"),
    ("foo(a, b)", "f(mi(d", "foo()"),
    ("foo bar", "ems(", "(foo) bar"),
    ("foo bar", "vlld", " bar"),
    ("abc", "QadQqa", "c"),
    ("foo bar", "w;d", "foobar"),
    ("a b a", ":s/a/c/g<ret>", "c b c"),
]


@test
def helix_edits_match_helix():
    edits("helix", CASES)


@test
def helix_selections():
    d = Dir("helix", {"a.txt": "foo bar\nbaz\n"})
    k = d.kite(["a.txt"])
    try:
        s = k.keys("w")
        eq(s["selection"]["text"], "foo ", "w selects")
        s = k.keys("<A-;>")
        eq(sel(s), ((1, 4), (1, 1)), "A-; flips (positions count from 1)")
        s = k.keys(";")
        eq(sel(s), ((1, 1), (1, 1)), "; collapses")
        s = k.keys("d")
        eq(s["pending"], "", "d never waits")
        s = k.keys("ge")
        eq(s["cursor"]["line"], 2, "ge: last line")
        s = k.keys("gg")
        eq(s["cursor"]["line"], 1, "gg: first line")
        s = k.keys("gl")
        eq(s["cursor"]["col"], 6, "gl: line end (\"oo bar\" after d)")
    finally:
        k.close()
        d.close()


@test
def helix_space_menu_and_keys_command():
    d = Dir("helix", {"a.txt": "a\n"})
    k = d.kite(["a.txt"])
    try:
        s = k.keys("<space>?")
        eq(s["picker"]["title"], "keys and commands (helix)", "space ?")
        k.keys("<esc>")
        s = k.keys(":keys<ret>")
        eq(s["picker"]["title"], "keys and commands (helix)", ":keys")
        k.keys("<esc>")
        s = k.keys("<space>f")
        for _ in range(50):
            if s["mode"] == "picker":
                break
            s = k.state()
        eq(s["picker"]["title"].startswith("files"), True, "space f")
    finally:
        k.close()
        d.close()


@test
def unknown_profile_warns_and_keeps_hybrid():
    d = Dir("emacs", {"a.txt": "foo bar\n"})
    k = d.kite(["a.txt"])
    try:
        s = k.state()
        eq(any('keys = "emacs"' in w and "using hybrid" in w for w in s["warnings"]),
           True, f"warning: {s['warnings']}")
        k.keys("wd")
        eq(text(k), "bar", "hybrid: w then d acts on the selection")
        s = k.keys("<space>?")
        eq(s["picker"]["title"], "keys and commands", "hybrid help title")
    finally:
        k.close()
        d.close()


@test
def keys_overrides_apply_on_top_of_the_profile():
    d = Dir("helix", {"a.txt": "abc\n"}, extra='[keys.normal]\n"Z" = "delete"\n')
    k = d.kite(["a.txt"])
    try:
        k.keys("Z")
        eq(text(k), "bc", "user key on top of helix")
        k.keys("U")
        eq(text(k), "bc", "U is Helix redo (nothing to redo)")
    finally:
        k.close()
        d.close()


if __name__ == "__main__":
    main()
