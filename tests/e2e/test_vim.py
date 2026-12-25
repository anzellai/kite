"""End-to-end tests through `kite mcp` for the Vim keys a Vim user types
without thinking: the rescue of `dd` / `cc` / `yy` after an explicit
selection keeps the register and the count, the rule of when it rescues,
the case operators (`gU` `gu` `g~`), `S`, `==`, `>>` / `<<`, and the
numbered registers.

Usage: python3 -I tests/e2e/test_vim.py <kite-binary> [test names...]
Every case starts a fresh `kite mcp` in a fresh directory.
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_kite  # noqa: E402
from test_kite import eq  # noqa: E402
from test_rules import Dir  # noqa: E402

TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


T = "alpha one\nbeta foo two\ngamma foo three\ndelta\n"
T8 = "".join(f"l{i} a\n" for i in range(1, 9))


def run(cases, name="a.txt"):
    """Each case: (content, keys, want text, want pending or None)."""
    bad = []
    for case in cases:
        content, keys, want = case[0], case[1], case[2]
        pend = case[3] if len(case) > 3 else ""
        d = Dir({name: content})
        k = d.kite([name])
        try:
            s = k.keys(keys)
            got = k.text()
            if got != want or (pend is not None and s["pending"] != pend):
                bad.append(f"{keys!r}: got {got!r} pending {s['pending']!r},"
                           f" want {want!r} pending {pend!r} ({s.get('message')!r})")
        finally:
            k.close()
            d.close()
    if bad:
        raise AssertionError("\n    " + "\n    ".join(bad))


@test
def a_rescue_keeps_the_named_register():
    run([
        (T, 'w"ayy"ap', "alpha one\nalpha one\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, '/foo<ret>"ayy"ap', "alpha one\nbeta foo two\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, 'w"add"ap', "beta foo two\nalpha one\ngamma foo three\ndelta\n"),
        (T, '"ayyjw"Ayy"ap',
         "alpha one\nbeta foo two\nalpha one\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, 'jjjyyggw"_ddp', "beta foo two\ndelta\ngamma foo three\ndelta\n"),
        (T, 'w"_ddp', "beta foo two\ngamma foo three\ndelta\n"),
        # Helix: no text-object retry, so i inserts and the rest is text.
        (T, 'w"ayiw"ap', 'w"apalpha one\nbeta foo two\ngamma foo three\ndelta\n'),
        (T, 'w"ayiwP', "wPalpha one\nbeta foo two\ngamma foo three\ndelta\n"),
        # Helix: c deletes "alpha " into a, "c" is text.
        (T, 'w"acc<esc>j"aP', "cone\nalpha beta foo two\ngamma foo three\ndelta\n"),
    ])


@test
def a_rescue_keeps_the_count_before_the_operator():
    run([
        (T, "/foo<ret>2dd", "alpha one\ndelta\n"),
        (T, "w2dd", "gamma foo three\ndelta\n"),
        (T, "w3dd", "delta\n"),
        (T, "ww2dd", "alpha one\ndelta\n"),
        (T, "w2yyP", "alpha one\nbeta foo two\n" + T),
        (T8, "w2d3d", "l7 a\nl8 a\n"),
        (T8, "/l3<ret>2dd", "l1 a\nl2 a\nl5 a\nl6 a\nl7 a\nl8 a\n"),
        # Helix: no cc rescue, the second c is text.
        (T8, "w2cc<esc>", "ca\nl2 a\nl3 a\nl4 a\nl5 a\nl6 a\nl7 a\nl8 a\n"),
    ])


@test
def a_count_on_a_word_object_counts_words_and_blanks():
    # Vim: each word and each run of blanks is one object for `iw`; `aw`
    # is a word with its blanks.
    s = "aa bb cc dd\n"
    run([
        (s, "lll2diw", "aa cc dd\n"),
        (s, "lll3diw", "aa  dd\n"),
        (s, "lll2daw", "aa dd\n"),
        # Helix after an explicit selection: d acts, i inserts, the rest is text.
        (s, "w2diw", "wbb cc dd\n"),
        (s, "w2ciwX<esc>", "iwXbb cc dd\n"),
        (s, "wd2iw", "wbb cc dd\n"),
        (s, "lll9diw", "aa \n"),
    ])


@test
def the_rescue_never_undoes_a_selection_over_lines_or_of_whole_lines():
    # x, X, % and a selection over several lines: d deletes it, and the
    # next d is a fresh operator on the new cursor.
    run([
        (T, "xxdd", "gamma foo three\ndelta\n", "d"),
        (T, "3xdd", "delta\n", "d"),
        (T, "%dd", "\n", "d"),
        (T, "xdd", "beta foo two\ngamma foo three\ndelta\n", "d"),
        (T, "xxddd", "delta\n"),
        (T, "jXdd", "alpha one\ngamma foo three\ndelta\n", "d"),
        ("x\ny\nb\n", "yjpdd", "x\ny\nb\n", "d"),
        (T, "3wdd", "foo two\ngamma foo three\ndelta\n", "d"),
        # y keeps its selection, so the second y yanks it again.
        (T, "xxyy", T, ""),
        (T, "xxdiw", "wgamma foo three\ndelta\n", ""),
    ])
    # The cases where the selection lay on the cursor line still rescue.
    run([
        (T, "/foo<ret>dd", "alpha one\ngamma foo three\ndelta\n"),
        (T, "wdd", "beta foo two\ngamma foo three\ndelta\n"),
        # Helix: no cc rescue.
        (T, "wccX<esc>", "cXone\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, "edd", "beta foo two\ngamma foo three\ndelta\n"),
        (T, "jwbdd", "alpha one\ngamma foo three\ndelta\n"),
        (T, "jfodd", "alpha one\ngamma foo three\ndelta\n"),
        (T, "jtodd", "alpha one\ngamma foo three\ndelta\n"),
        (T, "/foo<ret>*dd", "alpha one\nbeta foo two\ndelta\n"),
        (T, "yypdd", T),
        (T, "/foo<ret>d2d", "alpha one\ndelta\n"),
        (T, 'w"_dd', "beta foo two\ngamma foo three\ndelta\n"),
        (T, "wddu", T),
        (T, "wddu<C-r>", "beta foo two\ngamma foo three\ndelta\n"),
        (T, "qawddq@a", "gamma foo three\ndelta\n"),
        (T, "wdd.", "gamma foo three\ndelta\n"),
    ])


@test
def numbered_registers_keep_yanks_and_deletes():
    run([
        (T, 'yyjdd"0p', "alpha one\ngamma foo three\nalpha one\ndelta\n"),
        (T, 'dd"1p', "beta foo two\nalpha one\ngamma foo three\ndelta\n"),
        (T, 'dddd"2p', "gamma foo three\nalpha one\ndelta\n"),
        (T, 'dddd"1p', "gamma foo three\nbeta foo two\ndelta\n"),
        (T, 'wyy"0p', "alpha one\nalpha one\nbeta foo two\ngamma foo three\ndelta\n"),
        # A delete inside a line goes to "-, not "1.
        (T, 'ddwd"1p', "foo two\nalpha one\ngamma foo three\ndelta\n"),
        (T, 'ddwd"-p', "fbeta oo two\ngamma foo three\ndelta\n"),
        # "_ keeps nothing, also out of the numbered registers.
        (T, 'dd"_dd"1p', "gamma foo three\nalpha one\ndelta\n"),
        # A named yank leaves "0; a delete of lines goes to "1 also with a
        # named register (Vim).
        (T, 'yy"add"0p', "beta foo two\nalpha one\ngamma foo three\ndelta\n"),
        (T, 'jyyk"ayy"0p', "alpha one\nbeta foo two\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, '"add"1p', "beta foo two\nalpha one\ngamma foo three\ndelta\n"),
    ])


def run_files(cases):
    """Each case: (file name, content, keys, want text)."""
    bad = []
    for name, content, keys, want in cases:
        d = Dir({name: content})
        k = d.kite([name])
        try:
            s = k.keys(keys)
            got = k.text()
            if got != want or s["pending"] != "":
                bad.append(f"{name} {content!r} {keys!r}: got {got!r} pending {s['pending']!r},"
                           f" want {want!r} ({s.get('message')!r})")
        finally:
            k.close()
            d.close()
    if bad:
        raise AssertionError("\n    " + "\n    ".join(bad))


@test
def case_operators_take_motions_objects_and_selections():
    run([
        (T, "gUiw", "ALPHA one\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, "gUU", "ALPHA ONE\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, "gUgU", "ALPHA ONE\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, "2gUU", "ALPHA ONE\nBETA FOO TWO\ngamma foo three\ndelta\n"),
        (T, "gUj", "ALPHA ONE\nBETA FOO TWO\ngamma foo three\ndelta\n"),
        (T, "wgU", "ALPHA one\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, "gUiww.", "ALPHA ONE\nbeta foo two\ngamma foo three\ndelta\n"),
        (T, "gUiwu", T),
        ("ABC Def\n", "guu", "abc def\n"),
        ("ABC Def\n", "guiw", "abc Def\n"),
        ("Abc\n", "g~~", "aBC\n"),
        ("abc def\n", "g~w", "ABC def\n"),
        ("abc def\n", "xg~", "ABC DEF\n"),
        ("abc def\n", "gU<esc>", "abc def\n"),
    ])


@test
def S_changes_lines_as_cc():
    run([
        ("    abc\nx\n", "SX<esc>", "    X\nx\n"),
        ("a\nb\nc\n", "2SX<esc>", "X\nc\n"),
        ("a\nb\n", '"aS<esc>j"ap', "\nb\na\n"),
        ("a\nb\nc\n", "xxSX<esc>", "X\nc\n"),
    ])


@test
def shift_operators_move_one_level():
    run_files([
        ("a.go", "x\n", ">>", "\tx\n"),
        ("a.go", "\t\tx\n", "<<", "\tx\n"),
        ("a.go", "x\n", "<<", "x\n"),
        ("a.py", "a\nb\nc\n", "3>>", "    a\n    b\n    c\n"),
        ("a.py", "a\nb\nc\n", ">j", "    a\n    b\nc\n"),
        ("a.py", "a\nb\n\nc\n", ">ip", "    a\n    b\n\nc\n"),
        ("a.py", "a\n", ">>.", "        a\n"),
        ("a.py", "a\n", "x>", "    a\n"),
        ("a.py", "        a\n    b\n", "x<", "    a\n    b\n"),
        ("a.py", "a\nb\n", ">>j>>u", "    a\nb\n"),
    ])


@test
def reindent_follows_the_language_rules():
    run_files([
        ("a.go", "func f() {\nx := 1\n}\n", "j==", "func f() {\n\tx := 1\n}\n"),
        ("a.go", "func f() {\nx := 1\nif y {\nz()\n}\n}\n", "=G",
         "func f() {\n\tx := 1\n\tif y {\n\t\tz()\n\t}\n}\n"),
        ("a.go", "switch x {\ncase 1:\nf()\ndefault:\ng()\n}\n", "=G",
         "switch x {\ncase 1:\n\tf()\ndefault:\n\tg()\n}\n"),
        ("a.js", "if (a) {\nb();\n}\n", "=G", "if (a) {\n  b();\n}\n"),
        ("a.go", "func f() {\nx\ny\n}\n", "jxx=", "func f() {\n\tx\n\ty\n}\n"),
        ("a.py", "if x:\ny = 1\n", "j==", "if x:\n    y = 1\n"),
        ("a.py", "if x:\n    y = 1\nz = 2\n", "=G", "if x:\n    y = 1\nz = 2\n"),
        ("a.go", "func f() {\n\t\t\tx\n}\n", "j==u", "func f() {\n\t\t\tx\n}\n"),
    ])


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
