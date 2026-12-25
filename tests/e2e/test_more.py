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
