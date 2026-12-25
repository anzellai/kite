"""End-to-end tests through `kite mcp` for typing code: the closers Kite put
on their own lines (nested blocks), which blank lines Kite empties, the indent
rules by language, the default indent of a language, and comment, quote and
list continuation (Enter, `o`, `O`, Tab, S-Tab).

Usage: python3 -I tests/e2e/test_indent.py <kite-binary> [test names...]
Every case starts a fresh `kite mcp` in a fresh directory.
"""
import os
import re
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_kite  # noqa: E402
from test_vim import run_files  # noqa: E402

TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


@test
def every_closer_kite_put_is_stepped_over_in_nested_blocks():
    run_files([
        ("a.go", "", "ifunc f() {<ret>if a {<ret>b()<ret>}<ret>}<esc>",
         "func f() {\n\tif a {\n\t\tb()\n\t}\n}\n"),
        ("a.ts", "", "ifunction f() {<ret>if (a) {<ret>b();<ret>}<ret>}<esc>",
         "function f() {\n  if (a) {\n    b();\n  }\n}\n"),
        ("a.rs", "", "ifn f() {<ret>if a {<ret>b();<ret>}<ret>}<esc>",
         "fn f() {\n    if a {\n        b();\n    }\n}\n"),
        ("a.go", "", "ifunc f() {<ret>x := []int{<ret>1,<ret>}<ret>}<esc>",
         "func f() {\n\tx := []int{\n\t\t1,\n\t}\n}\n"),
        ("a.go", "", "ifunc f() {<ret>x()<esc>o}<esc>", "func f() {\n\tx()\n}\n"),
        ("a.go", "", "ifunc f() {<ret>x()<ret><esc>i}<esc>", "func f() {\n\tx()\n}\n"),
        ("a.go", "", "ifunc f() {<ret>if a {<ret>b()<esc>o}<esc>o}<esc>",
         "func f() {\n\tif a {\n\t\tb()\n\t}\n}\n"),
        # A closer typed after an undo is a new one: the record is gone.
        ("a.go", "", "ifunc f() {<ret><esc>uUggji}<esc>", "func f() {\n}\n}\n"),
        # A closer the file already had stays.
        ("a.go", "func f() {\n\tx\n}\n", "jA<ret>}<esc>", "func f() {\n\tx\n}\n}\n"),
    ])


@test
def only_the_indent_kite_put_is_emptied():
    run_files([
        ("a.py", "def f():\n    \n    x\n", "jA<esc>", "def f():\n    \n    x\n"),
        ("a.py", "def f():\n    \n    x\n", "jA<ret>y<esc>", "def f():\n    \n    y\n    x\n"),
        ("a.py", "def f():\n    \n    x\n", "jo<esc>", "def f():\n    \n\n    x\n"),
        ("a.py", "x\n", "o    <esc>", "x\n    \n"),
        ("a.py", "def f():\n", "A<ret><tab><esc>", "def f():\n        \n"),
        ("a.go", "\tx\n\t\n", "jA<ret>y<esc>", "\tx\n\t\n\ty\n"),
        ("a.go", "\tx\n", "A<ret><tab><esc>", "\tx\n\t\t\n"),
        ("a.py", "def f():\n", "o<esc>", "def f():\n\n"),
        ("a.py", "def f():\n", "A<ret><ret>x<esc>", "def f():\n\n    x\n"),
    ])


@test
def indent_rules_follow_helix_and_neovim():
    run_files([
        ("a.py", "def f():\n", "A<ret>return 1<ret>x<esc>", "def f():\n    return 1\nx\n"),
        ("a.py", "for a in b:\n", "A<ret>if a:<ret>break<ret>y<esc>",
         "for a in b:\n    if a:\n        break\n    y\n"),
        ("a.py", "def f():\n", "A<ret>pass<ret>x<esc>", "def f():\n    pass\nx\n"),
        ("a.py", "def f():\n", "A<ret>raise E<ret>x<esc>", "def f():\n    raise E\nx\n"),
        ("a.py", "", "idef f(x):<ret>if x:<ret>return 1<ret>else:<ret>return 2<esc>",
         "def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n"),
        ("a.py", "if a:\n    if b:\n        x\n    y\n", "GA<ret>elif c:<esc>",
         "if a:\n    if b:\n        x\n    y\nelif c:\n"),
        ("a.py", "try:\n    x()\n", "GA<ret>except E:<ret>pass<ret>finally:<esc>",
         "try:\n    x()\nexcept E:\n    pass\nfinally:\n"),
        ("a.py", "", "iif x:  # note<ret>y<esc>", "if x:  # note\n    y\n"),
        ("a.py", "", "iif s == '#':<ret>y<esc>", "if s == '#':\n    y\n"),
        ("a.go", "", "iswitch x {<ret>case 1:<ret>f()<ret>default:<ret>g()<ret>}<esc>",
         "switch x {\ncase 1:\n\tf()\ndefault:\n\tg()\n}\n"),
        ("a.go", "", "if(a,<ret>b)<esc>", "f(a,\n\tb)\n"),
        ("a.js", "", "i/**<ret>x<esc>", "/**\n * x\n"),
        ("a.js", "", "i/**<ret>doc<ret>*/<esc>", "/**\n * doc\n */\n"),
        ("a.c", "", "i/*<ret>a<ret>*/<ret>x<esc>", "/*\n * a\n */\nx\n"),
        ("a.ts", "  /**\n", "A<ret>y<esc>", "  /**\n   * y\n"),
        ("a.js", "", "iif (x)<ret>y();<ret>z();<esc>", "if (x)\n  y();\nz();\n"),
        ("a.sh", "",
         "icase $x in<ret>a)<ret>echo<ret>;;<ret>b)<ret>echo<ret>;;<ret>esac<esc>",
         "case $x in\n    a)\n        echo\n        ;;\n    b)\n        echo\n        ;;\nesac\n"),
        ("a.yaml", "", "ikey: |<ret>text<esc>", "key: |\n  text\n"),
        ("a.yaml", "", "ikey: ><ret>text<esc>", "key: >\n  text\n"),
    ])


@test
def a_language_has_its_usual_indent():
    run_files([
        ("a.rb", "", "idef f<ret>x<esc>", "def f\n  x\n"),
        ("a.yaml", "", "ikey:<ret>a: 1<esc>", "key:\n  a: 1\n"),
        ("a.js", "", "if(<ret>x<esc>", "f(\n  x\n)\n"),
        ("a.json", "", "i[<ret>1<esc>", "[\n  1\n]\n"),
        ("a.nix", "", "i{<ret>a = 1;<esc>", "{\n  a = 1;\n}\n"),
        ("a.lua", "", "ifunction f()<ret>x()<esc>", "function f()\n  x()\n"),
        ("a.py", "", "iif x:<ret>y<esc>", "if x:\n    y\n"),
        ("a.rs", "", "ifn f() {<ret>x<esc>", "fn f() {\n    x\n}\n"),
        ("a.go", "", "ifunc f() {<ret>x<esc>", "func f() {\n\tx\n}\n"),
        # The file's own indent wins.
        ("a.js", "if (a) {\n    b();\n}\n", "jox<esc>", "if (a) {\n    b();\n    x\n}\n"),
        ("a.py", "if a:\n  b\n", "jox<esc>", "if a:\n  b\n  x\n"),
    ])


@test
def comments_quotes_and_lists_go_on():
    run_files([
        ("a.go", "// hello\n", "ox<esc>", "// hello\n// x\n"),
        ("a.go", "// hello\n", "Ox<esc>", "// x\n// hello\n"),
        ("a.py", "    # a\n", "ob<esc>", "    # a\n    # b\n"),
        ("a.go", "//\n", "ox<esc>", "//\nx\n"),
        ("a.md", "- a\n", "ob<esc>", "- a\n- b\n"),
        ("a.md", "1. a\n", "ob<esc>", "1. a\n2. b\n"),
        ("a.md", "---\n", "A<ret>x<esc>", "---\nx\n"),
        ("a.md", "* * *\n", "A<ret>x<esc>", "* * *\nx\n"),
        ("a.md", "***\n", "A<ret>x<esc>", "***\nx\n"),
        ("a.md", "- - -\n", "A<ret>x<esc>", "- - -\nx\n"),
        ("a.md", "> a\n", "A<ret>b<ret><ret>c<esc>", "> a\n> b\nc\n"),
        ("a.md", "> - a\n", "A<ret>b<esc>", "> - a\n> - b\n"),
        ("a.md", "- a\n", "A<ret><tab>b<esc>", "- a\n    - b\n"),
        ("a.md", "1. a\n", "A<ret><tab>b<esc>", "1. a\n    2. b\n"),
        ("a.md", "- a\n    - b\n", "jA<S-tab>c<esc>", "- a\n- bc\n"),
        ("a.md", "- a\n", "A<ret>b<tab>c<esc>", "- a\n- b    c\n"),
    ])


def lt(cases):
    """Type a literal `<` as the key <lt> (a bare `<` starts a key name)."""
    keys = re.compile(r"<(ret|esc|lt|tab|S-tab)>")
    out = []
    for name, content, k, want in cases:
        parts = keys.split(k)
        # split keeps the captured names at odd places.
        text = "".join(p.replace("<", "<lt>") if i % 2 == 0 else f"<{p}>"
                       for i, p in enumerate(parts))
        out.append((name, content, text, want))
    return out


@test
def html_and_xml_tags_indent_and_closing_tags_dedent():
    run_files(lt([
        ("a.html", "", "i<div><ret>x<esc>", "<div>\n  x\n"),
        ("a.html", "", "i<div><ret>x<ret></div><esc>", "<div>\n  x\n</div>\n"),
        ("a.html", "", "i<ul><ret><li>a</li><ret><li>b</li><ret></ul><ret>z<esc>",
         "<ul>\n  <li>a</li>\n  <li>b</li>\n</ul>\nz\n"),
        ("a.html", "", 'i<div class="a"><ret><p><ret>t<ret></p><ret></div><esc>',
         '<div class="a">\n  <p>\n    t\n  </p>\n</div>\n'),
        # Void and self-closing tags, comments and the doctype open nothing.
        ("a.html", "", "i<br><ret><img src=x /><ret><!-- c --><ret><!DOCTYPE html><ret>x<esc>",
         "<br>\n<img src=x />\n<!-- c -->\n<!DOCTYPE html>\nx\n"),
        # Enter between an open tag and its closing tag puts the closer on its
        # own line.
        ("a.html", "<div></div>\n", "5li<ret>x<esc>", "<div>\n  x\n</div>\n"),
        ("a.xml", "", "i<a><ret><b><ret>1<ret></b><ret></a><esc>",
         "<a>\n  <b>\n    1\n  </b>\n</a>\n"),
        # = re-indents a whole document.
        ("a.html", "<div>\n<p>\nt\n</p>\n</div>\n", "gg=G",
         "<div>\n  <p>\n    t\n  </p>\n</div>\n"),
        # A closing tag goes to its own open tag, by name, past an <li> or
        # <p> whose end tag was left out (HTML allows it).
        ("a.html", "", "i<ul><ret><li>a<ret></ul><ret>z<esc>",
         "<ul>\n  <li>a\n</ul>\nz\n"),
        ("a.html", "", "i<div><ret><p>t<ret></div><esc>",
         "<div>\n  <p>t\n</div>\n"),
        ("a.html", "<ul>\n<li>a\n<li>b\n</ul>\n", "gg=G",
         "<ul>\n  <li>a\n    <li>b\n</ul>\n"),
        # Nested lists still match their own tags.
        ("a.html", "", "i<ul><ret><li><ul><ret><li>x</li><ret></ul><ret></li><ret></ul><esc>",
         "<ul>\n  <li><ul>\n    <li>x</li>\n  </ul>\n  </li>\n</ul>\n"),
    ]))


@test
def css_and_html_default_to_two_spaces_and_c_to_four():
    run_files(lt([
        ("a.css", "", "ia {<ret>color: red;<esc>", "a {\n  color: red;\n}\n"),
        ("a.scss", "", "ia {<ret>b {<ret>c: d;<esc>", "a {\n  b {\n    c: d;\n  }\n}\n"),
        ("a.html", "", "i<p><ret>x<esc>", "<p>\n  x\n"),
        ("a.c", "", "iint f() {<ret>return 0;<esc>", "int f() {\n    return 0;\n}\n"),
    ]))


@test
def sky_elm_and_haskell_indent_rules():
    run_files([
        # A definition: Enter after `=` indents the body.
        ("a.sky", "", "if x =<ret>x + 1<esc>", "f x =\n    x + 1\n"),
        ("a.elm", "", "if x =<ret>x + 1<esc>", "f x =\n    x + 1\n"),
        ("a.hs", "", "if x =<ret>x + 1<esc>", "f x =\n    x + 1\n"),
        # let ... in: the bindings go one level in, `in` goes back to the let.
        ("a.sky", "", "if x =<ret>let<ret>y = x<ret>in<ret>y<esc>",
         "f x =\n    let\n        y = x\n    in\n        y\n"),
        ("a.sky", "", "if x =<ret>let<ret>y =<ret>x<ret>in<esc>",
         "f x =\n    let\n        y =\n            x\n    in\n"),
        # Elm: elm-format puts the body at the `in`.
        ("a.elm", "", "if x =<ret>let<ret>y = x<ret>in<ret>y<esc>",
         "f x =\n    let\n        y = x\n    in\n    y\n"),
        ("a.hs", "", "if x =<ret>let<ret>y = x<ret>in<ret>y<esc>",
         "f x =\n    let\n        y = x\n    in\n        y\n"),
        # case ... of, and a branch's `->`.
        ("a.sky", "", "icase m of<ret>Just x -><ret>x<esc>", "case m of\n    Just x ->\n        x\n"),
        ("a.elm", "", "icase m of<ret>Nothing -><ret>0<esc>", "case m of\n    Nothing ->\n        0\n"),
        ("a.hs", "", "icase m of<ret>Nothing -><ret>0<esc>", "case m of\n    Nothing ->\n        0\n"),
        # if / then / else.
        ("a.sky", "", "iif a then<ret>1<ret>else<ret>2<esc>", "if a then\n    1\nelse\n    2\n"),
        # A comparison at the end of a line is not a definition.
        ("a.sky", "", "ia ==<ret>b<esc>", "a ==\nb\n"),
        # = re-indents a let block and leaves top-level definitions alone.
        ("a.sky", "f x =\nlet\ny = x\nin\ny\n\ng = 1\n", "gg=G",
         "f x =\n    let\n        y = x\n    in\n        y\n\ng = 1\n"),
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
