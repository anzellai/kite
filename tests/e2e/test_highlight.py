"""End-to-end tests through `kite mcp` for the built-in colouring: block
comments and strings over several lines, keyword lists and Markdown.

Usage: python3 -I tests/e2e/test_highlight.py <kite-binary> [test names...]
Every test starts a fresh `kite mcp` in a fresh copy of the fixtures. The
language servers of the languages here are turned off in kite.toml, so the
colours always come from the built-in colouring.
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_kite  # noqa: E402
from kite_mcp import Kite  # noqa: E402
from test_kite import Ctx, eq  # noqa: E402

TESTS = []

NO_SERVERS = ["c", "cpp", "go", "python", "typescript", "javascript", "rust", "bash",
              "toml", "yaml", "nix", "lua", "markdown", "sky"]


def test(fn):
    TESTS.append(fn)
    return fn


class Fresh:
    """A Ctx whose kite.toml turns the language servers off, with `files`
    ({name: text}) written before kite starts."""

    def __init__(self, files, size="24x80"):
        self.c = Ctx(files=(), size=size)
        self.c.k.close()
        with open(self.c.path("kite.toml"), "a") as f:
            for lang in NO_SERVERS:
                f.write(f"\n[lsp.{lang}]\nenabled = false\n")
        for name, text in files.items():
            with open(self.c.path(name), "w", newline="") as f:
                f.write(text)
        self.k = Kite(test_kite.BINARY, self.c.dir, files=[], config=self.c.path("kite.toml"), size=size)

    def __enter__(self):
        return self.k

    def __exit__(self, *exc):
        self.k.close()
        self.c.__exit__(*exc)


def kinds(s, line):
    return [(h["col"], h["endCol"], h["kind"]) for h in s["highlights"] if h["line"] == line]


def lines_of(s):
    return sorted({h["line"] for h in s["highlights"]})


def opened(k, name):
    s = k.call("open", path=name)
    eq(s["highlightSource"], "builtin", f"no server for {name}")
    return s


@test
def block_comment_when_the_window_starts_inside_it():
    text = "int a = 1;\n" * 40 + "/* start\n   middle\nend */ int b = 2;\n" + "int c = 3;\n" * 60
    with Fresh({"x.c": text}) as k:
        opened(k, "x.c")
        k.keys(":set so=0<ret>")
        s = k.keys("42Gzt")
        eq(s["top"], 42, "line 42 at the top")
        assert 41 not in lines_of(s), "the opener is above the window"
        eq(kinds(s, 42), [(1, 10, "comment")], "the middle line is a comment")
        got = kinds(s, 43)
        assert (1, 7, "comment") in got, got
        assert (8, 11, "keyword") in got and (16, 17, "number") in got, got
        eq(kinds(s, 44), [(1, 4, "keyword"), (9, 10, "number")], "after the comment")
        # The opener on screen too.
        s = k.keys("gg40Gzt")
        eq(kinds(s, 41), [(1, 9, "comment")], "the opener line")


@test
def comment_opener_inside_a_string_opens_nothing():
    with Fresh({"s.c": 'char *s = "/* no";\nint x = 1;\n'}) as k:
        s = opened(k, "s.c")
        assert (11, 18, "string") in kinds(s, 1), kinds(s, 1)
        eq(kinds(s, 2), [(1, 4, "keyword"), (9, 10, "number")], "no comment after a string with /*")


@test
def python_triple_quoted_string():
    text = 's = """first\nsecond line\nend""" + x\ndef f():\n    return None\n'
    with Fresh({"p.py": text}) as k:
        s = opened(k, "p.py")
        assert (5, 13, "string") in kinds(s, 1), kinds(s, 1)
        eq(kinds(s, 2), [(1, 12, "string")], "inside the string")
        eq(kinds(s, 3), [(1, 7, "string")], "the closer line")
        assert (1, 4, "keyword") in kinds(s, 4), kinds(s, 4)
        assert (5, 11, "keyword") in kinds(s, 5) and (12, 16, "keyword") in kinds(s, 5), kinds(s, 5)


@test
def go_and_typescript_backtick_strings():
    text = "var s = `a\nb /* not */\nc` // done\nx := 1\n"
    with Fresh({"m.go": text, "t.ts": "const t = `a\nb`;\n"}) as k:
        s = opened(k, "m.go")
        assert (1, 4, "keyword") in kinds(s, 1) and (9, 11, "string") in kinds(s, 1), kinds(s, 1)
        eq(kinds(s, 2), [(1, 12, "string")], "a raw string over lines")
        eq(kinds(s, 3), [(1, 3, "string"), (4, 11, "comment")], "the closer line")
        eq(kinds(s, 4), [(6, 7, "number")], "after the string")
        s = opened(k, "t.ts")
        assert (1, 6, "keyword") in kinds(s, 1), kinds(s, 1)
        eq(kinds(s, 2), [(1, 3, "string")], "a template string over lines")


@test
def keyword_languages():
    files = {
        "run.sh": 'if [ -f x ]; then echo "y"; fi\n',
        "c.toml": "[server]\non = true\n",
        "c.yaml": "name: kite\n- debug: yes\n",
        "Makefile": "ifeq ($(A),1)\nendif\n",
        "Dockerfile": "from alpine AS base\nRUN echo hi\n",
        "d.nix": "let x = 1; in x\n",
        "q.sql": "SELECT * from t WHERE a = 1\n",
        "l.lua": "local function f() end\n--[[ one\ntwo ]] x = [[ s\nt ]]\n",
        "r.rs": "fn main() {}\n",
    }
    with Fresh(files) as k:
        s = opened(k, "run.sh")
        got = kinds(s, 1)
        assert (1, 3, "keyword") in got and (14, 18, "keyword") in got and (29, 31, "keyword") in got, got
        s = opened(k, "c.toml")
        eq(kinds(s, 1), [(1, 9, "type")], "a TOML table header")
        assert (1, 3, "property") in kinds(s, 2) and (6, 10, "keyword") in kinds(s, 2), kinds(s, 2)
        s = opened(k, "c.yaml")
        eq(kinds(s, 1), [(1, 5, "property")], "a YAML key")
        eq(kinds(s, 2), [(3, 8, "property"), (10, 13, "keyword")], "a YAML key in a list and yes")
        s = opened(k, "Makefile")
        assert (1, 5, "keyword") in kinds(s, 1), kinds(s, 1)
        eq(kinds(s, 2), [(1, 6, "keyword")], "endif")
        s = opened(k, "Dockerfile")
        got = kinds(s, 1)
        assert (1, 5, "keyword") in got and (13, 15, "keyword") in got, got
        assert (1, 4, "keyword") in kinds(s, 2), kinds(s, 2)
        s = opened(k, "d.nix")
        got = kinds(s, 1)
        assert (1, 4, "keyword") in got and (12, 14, "keyword") in got, got
        s = opened(k, "q.sql")
        got = kinds(s, 1)
        assert (1, 7, "keyword") in got and (10, 14, "keyword") in got and (17, 22, "keyword") in got, got
        s = opened(k, "l.lua")
        got = kinds(s, 1)
        assert (1, 6, "keyword") in got and (7, 15, "keyword") in got and (20, 23, "keyword") in got, got
        eq(kinds(s, 2), [(1, 9, "comment")], "a Lua block comment opens")
        got = kinds(s, 3)
        assert (1, 7, "comment") in got and (12, 16, "string") in got, got
        eq(kinds(s, 4), [(1, 5, "string")], "a Lua long string closes")
        s = opened(k, "r.rs")
        assert (1, 3, "keyword") in kinds(s, 1), kinds(s, 1)


@test
def markdown_parts():
    text = ("# Title\n"
            "Some `code` and *em* and **bold** and [link](http://x).\n"
            "<!-- a\n"
            "comment -->\n"
            "```go\n"
            "x := 1 /* no */\n"
            "```\n"
            "after\n")
    with Fresh({"r.md": text}) as k:
        s = opened(k, "r.md")
        eq(kinds(s, 1), [(1, 8, "keyword")], "a heading")
        eq(kinds(s, 2), [(6, 12, "string"), (17, 21, "constant"), (26, 34, "constant"),
                         (39, 45, "function"), (45, 55, "property")], "inline parts")
        eq(kinds(s, 3), [(1, 7, "comment")], "a comment opens")
        eq(kinds(s, 4), [(1, 12, "comment")], "a comment closes")
        eq(kinds(s, 5), [(1, 6, "string")], "a fence opens")
        eq(kinds(s, 6), [(1, 16, "string")], "inside the fence")
        eq(kinds(s, 7), [(1, 4, "string")], "a fence closes")
        eq(kinds(s, 8), [], "after the fence")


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
