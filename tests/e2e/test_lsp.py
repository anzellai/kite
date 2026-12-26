"""End-to-end LSP tests through `kite mcp` with real servers (gopls, sky lsp).

Usage: python3 -I tests/e2e/test_lsp.py <kite-binary> [test names...]
Run inside the pinned dev shell, so gopls and sky are on PATH. Waits are
deterministic: every tool call settles until no request to a server is in
flight, and `diagnostics` with `wait` waits for a publishDiagnostics after the
last change (both bounded).
"""
import os
import re
import shutil
import sys
import tempfile
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kite_mcp import Kite  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "lsp-fixtures")
BINARY = None
TESTS = []
WAIT = 20000  # ms; a cold gopls or sky lsp start is a few seconds


def test(fn):
    TESTS.append(fn)
    return fn


class Project:
    """A fresh copy of one fixture project and a `kite mcp` in it. No
    kite.toml unless `config` is given: the defaults must work."""

    def __init__(self, name, files, config=None, env=None):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="kite-lsp-"))
        shutil.copytree(os.path.join(FIXTURES, name), self.dir, dirs_exist_ok=True)
        cfg = None
        if config is not None:
            cfg = os.path.join(self.dir, "kite.toml")
            with open(cfg, "w") as f:
                f.write(config)
        self.k = Kite(BINARY, self.dir, files=files, config=cfg, env=env, size="30x100")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.k.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def read(self, name):
        with open(os.path.join(self.dir, name)) as f:
            return f.read()

    def write(self, name, text):
        with open(os.path.join(self.dir, name), "w") as f:
            f.write(text)


def eq(got, want, what=""):
    if got != want:
        raise AssertionError(f"{what}: want {want!r}, got {got!r}")


def ok(cond, what):
    if not cond:
        raise AssertionError(what)


def cur(s):
    return (s["cursor"]["line"], s["cursor"]["col"])


def ready(p):
    """Wait for the first diagnostics of the current file (the server is up
    and has looked at it)."""
    d = p.k.call("diagnostics", wait=WAIT)
    ok(d["fresh"], f"no diagnostics published: {d}")
    return d


# ── gopls ─────────────────────────────────────────────────────────────
@test
def go_starts_with_no_config():
    with Project("go", ["main.go"]) as p:
        s = p.k.state()
        eq(s["language"], "go", "language")
        eq(s["lsp"]["status"], "gopls", "status")
        eq([sv["status"] for sv in s["lsp"]["servers"]], ["ready"], "one server, ready")
        eq(s["lsp"]["servers"][0]["root"], p.dir, "root is the go.mod directory")
        d = ready(p)
        eq(d["count"], 0, "clean file")
        ok("gopls" in p.k.screen()["lines"][-2], "status line names the server")


@test
def go_diagnostic_unused_variable():
    with Project("go", ["main.go"]) as p:
        ready(p)
        p.k.keys(":11<ret>o")
        p.k.call("type", text="unused := 3")
        p.k.keys("<esc>")
        d = p.k.call("diagnostics", wait=WAIT, min=1)
        eq(d["count"], 1, "one diagnostic")
        x = d["diagnostics"][0]
        eq((x["line"], x["col"], x["severity"]), (12, 2, "error"), "where")
        ok("unused" in x["message"] and "not used" in x["message"], x["message"])
        s = p.k.state()
        eq(len(s["diagnostics"]), 1, "state carries the diagnostics")
        scr = p.k.screen()
        status = scr["lines"][-2]
        ok("E1" in status, f"status counts the error: {status!r}")
        row = [l for l in scr["lines"] if "unused := 3" in l][0]
        ok("●" in row, f"gutter sign: {row!r}")
        # ]d from the top goes to it, [d wraps round to it.
        s = p.k.keys("gg]d")
        eq(cur(s), (12, 2), "]d")
        ok("not used" in s["message"], s["message"])
        s = p.k.keys("gg[d")
        eq(cur(s), (12, 2), "[d wraps")
        # SPC d picks it, SPC D too.
        s = p.k.keys("gg<space>d")
        eq(s["picker"]["title"], "diagnostics", "SPC d")
        eq(s["picker"]["count"], 1, "one item")
        s = p.k.keys("<ret>")
        eq(cur(s), (12, 2), "picked")
        s = p.k.keys("<space>D")
        eq(s["picker"]["title"], "workspace diagnostics", "SPC D")
        ok(s["picker"]["items"][0].startswith("main.go:12:2"), s["picker"]["items"])
        p.k.keys("<esc>")
        # Fixing it clears it.
        p.k.keys(":12<ret>xd")
        d = p.k.call("diagnostics", wait=WAIT)
        eq(d["count"], 0, "fixed")
        eq(p.k.state()["diagnostics"], [], "state cleared")


@test
def references_show_lines_of_files_not_open():
    with Project("go", ["main.go"]) as p:
        ready(p)
        s = p.k.keys(":12<ret>fD;gr")
        eq(s["picker"]["title"], "references", "gr")
        items = s["picker"]["items"]
        ok(any(i.startswith("util.go:6:6") and "func Describe(p Point) string" in i for i in items),
           f"the line of a file that is not open: {items}")
        ok(any(i.startswith("main.go:12:14") and "fmt.Println(Describe(p))" in i for i in items), items)
        p.k.keys("<esc>")


@test
def go_definition_references_hover():
    with Project("go", ["main.go"]) as p:
        ready(p)
        p.k.keys(":12<ret>fD;")
        s = p.k.keys("gd")
        eq(s["file"], "util.go", "gd opens the other file")
        eq(cur(s), (6, 6), "at func Describe")
        s = p.k.keys("<C-o>")
        eq((s["file"], cur(s)), ("main.go", (12, 14)), "C-o comes back")
        s = p.k.keys("gr")
        eq(s["picker"]["title"], "references", "gr")
        eq(s["picker"]["count"], 2, "declaration and call")
        ok(any(i.startswith("util.go:6:6") for i in s["picker"]["items"]), s["picker"]["items"])
        ok(any(i.startswith("main.go:12:14") for i in s["picker"]["items"]), s["picker"]["items"])
        p.k.keys("<esc>")
        s = p.k.keys("K")
        ok(s["popup"] is not None and s["popup"]["kind"] == "hover", f"popup {s['popup']}")
        ok("func Describe(p Point) string" in s["popup"]["text"], s["popup"]["text"])
        ok("returns the point as text" in s["popup"]["text"], "doc comment")
        scr = p.k.screen()["text"]
        ok("func Describe(p Point) string" in scr, "the box is on the screen")
        s = p.k.keys("<esc>")
        eq(s["popup"], None, "Esc closes")
        eq(cur(s), (12, 14), "and does not move")
        # gy on p goes to the Point type.
        s = p.k.keys(":11<ret>^gy")
        eq(cur(s), (5, 6), "gy: type Point")
        ok(not s["message"].endswith("…"), f"the 'type definition…' message is gone once the answer is in: {s['message']!r}")
        s = p.k.keys(":11<ret>^gd")
        ok(not s["message"].endswith("…"), f"the 'definition…' message is gone once the answer is in: {s['message']!r}")
        # gi on a type with no interface: says so, no crash.
        s = p.k.keys("gi")
        ok(s["mode"] == "normal", "gi answered")


@test
def go_rename_across_files():
    with Project("go", ["main.go"]) as p:
        ready(p)
        s = p.k.keys(":12<ret>fD;<space>r")
        eq(s["mode"], "rename", "prompt")
        eq(s["prompt"], "Describe", "prefilled with the word")
        s = p.k.keys("<C-u>Show<ret>")
        ok("2 file" in s["message"] or "file(s)" in s["message"], s["message"])
        eq(p.k.line(12), "\tfmt.Println(Show(p))", "open buffer edited")
        eq(p.k.state()["dirty"], True, "left unsaved")
        ok("func Show(p Point) string" in p.read("util.go"), "file not open: changed on disk")
        ok("Describe" not in p.read("util.go"), "no old name left in util.go")
        # The server was told about the change on disk: main.go has no error.
        d = p.k.call("diagnostics", path="main.go", wait=WAIT)
        eq(d["count"], 0, f"no undefined name after the rename: {d['diagnostics']}")
        s = p.k.keys("u")
        eq(p.k.line(12), "\tfmt.Println(Describe(p))", "u undoes the rename in the buffer")


@test
def go_completion_struct_field():
    with Project("go", ["main.go"]) as p:
        ready(p)
        p.k.keys(":12<ret>o")
        # keys: true types each character as a key, so completion opens.
        s = p.k.call("type", keys=True, text="fmt.Println(p.")
        eq(s["mode"], "insert", "still inserting")
        ok(s["completion"] is not None, "completion open")
        items = s["completion"]["items"]
        ok("X" in items and "Y" in items, f"fields offered: {items}")
        ok(s["popup"] is not None and s["popup"]["kind"] == "signature", "signature help after (")
        ok("Println" in s["popup"]["text"], s["popup"]["text"])
        s = p.k.call("type", keys=True, text="Y")
        eq(s["completion"]["items"], ["Y"], "typing narrows")
        s = p.k.keys("<tab>")
        eq(s["completion"], None, "accepted")
        eq(p.k.line(13), "\tfmt.Println(p.Y", "Tab accepts")
        s = p.k.call("type", keys=True, text=")")
        eq(s["popup"], None, ") closes the signature")
        s = p.k.keys("<esc>")
        eq(s["mode"], "normal", "Esc leaves Insert")
        # Auto completion after a pause on identifier characters. No item is
        # preselected (Helix), so Enter breaks the line; C-n then Enter accepts.
        p.k.keys("o")
        s = p.k.call("type", keys=True, text="Descr")
        ok(s["completion"] is not None and "Describe" in s["completion"]["items"], f"auto completion: {s['completion']}")
        eq(s["completion"]["index"], -1, "no item is preselected")
        s = p.k.keys("<ret>")
        eq((p.k.line(14), p.k.line(15), s["completion"]), ("\tDescr", "\t", None), "Enter with no item chosen breaks the line")
        s = p.k.call("type", keys=True, text="Descr")
        ok(s["completion"] is not None, "list open again")
        s = p.k.keys("<C-n><ret>")
        eq(p.k.line(15), "\tDescribe", "C-n then Enter accepts")
        s = p.k.keys("<esc>")
        # Esc on the list closes it and leaves Insert, as in Helix and Vim.
        p.k.keys("o")
        s = p.k.call("type", keys=True, text="fmt.Pri")
        ok(s["completion"] is not None, "list open")
        s = p.k.keys("<C-n>")
        eq(s["completion"]["index"], 0, "C-n moves to the first item")
        s = p.k.keys("<esc>")
        eq((s["mode"], s["completion"]), ("normal", None), "one Esc closes the list and leaves Insert")
        # <esc>:w<ret> with the list open writes, and types nothing.
        p.k.keys("o")
        s = p.k.call("type", keys=True, text="fmt.Pri")
        ok(s["completion"] is not None, "list open again")
        s = p.k.keys("<esc>:w<ret>")
        eq((s["mode"], s["dirty"]), ("normal", False), "Esc then :w writes")
        ok(":w" not in p.k.text(), "no :w typed into the buffer")


@test
def go_enter_with_the_list_open_breaks_the_line():
    # The Judge's case: bbb with bbbccc offered, then Enter. No item is
    # preselected (Helix), so Enter gives a new line and closes the list.
    with Project("go", ["main.go"]) as p:
        ready(p)
        p.k.keys(":12<ret>o")
        p.k.call("type", keys=True, text="bbbccc := 2")
        p.k.keys("<ret>")
        s = p.k.call("type", keys=True, text="_ = bbb")
        n = s["cursor"]["line"]
        ok(s["completion"] is not None and "bbbccc" in s["completion"]["items"], f"the list offers bbbccc: {s['completion']}")
        s = p.k.keys("<ret>")
        eq((p.k.line(n), p.k.line(n + 1), s["cursor"]["line"], s["mode"], s["completion"]),
           ("\t_ = bbb", "\t", n + 1, "insert", None), "bbb<ret> gives a new line")
        s = p.k.keys("<esc>")
        eq(p.k.line(n), "\t_ = bbb", "the word stays as typed")
        # Tab and C-y accept (the first item when none is chosen).
        p.k.keys("o")
        s = p.k.call("type", keys=True, text="_ = bbb")
        ok(s["completion"] is not None, "list open for C-y")
        s = p.k.keys("<C-y>")
        eq((p.k.line(s["cursor"]["line"]).strip(), s["completion"]), ("_ = bbbccc", None), "C-y accepts the first item")


@test
def go_semantic_highlighting():
    with Project("go", ["main.go"]) as p:
        ready(p)
        s = p.k.state()
        eq(s["highlightSource"], "lsp", "gopls gives semantic tokens")
        hl = {(h["line"], h["col"], h["kind"]) for h in s["highlights"]}
        ok((1, 1, "keyword") in hl, f"package is a keyword: {sorted(hl)[:8]}")
        ok((5, 6, "type") in hl, f"Point is a type: {sorted(hl)[:12]}")
        ok(any(k == "function" for (_, _, k) in hl), "a function")
        p.k.keys("G")
        scr = p.k.screen()
        ok(any(x["style"] == "syntax-keyword" and x["text"] == "package" for x in scr["styles"][0]), scr["styles"][0])
        # After an edit the tokens follow the new text.
        n = p.k.keys("G")["cursor"]["line"]
        s = p.k.keys("ovar Zed = 1<esc>")
        eq(s["highlightSource"], "lsp", "still from gopls after an edit")
        # An edit does not wait for the tokens: a later call shows them.
        end = time.time() + 10
        while True:
            hl = {(h["line"], h["col"], h["kind"]) for h in s["highlights"]}
            if (n + 1, 1, "keyword") in hl or time.time() > end:
                break
            time.sleep(0.2)
            s = p.k.state()
        ok((n + 1, 1, "keyword") in hl, sorted(hl)[-6:])
        p.k.keys("u")


def token_texts(p, s):
    """Each highlight token of a state as (kind, the text it covers)."""
    lines = p.k.text().split("\n")
    out = []
    for h in s["highlights"]:
        line = lines[h["line"] - 1] if h["line"] - 1 < len(lines) else ""
        out.append((h["kind"], line[h["col"] - 1:h["endCol"] - 1]))
    return out


@test
def go_semantic_tokens_move_with_an_edit_at_once():
    # The stored tokens are moved by each edit at once (lines added or
    # removed, columns in the line), so a colour never lands on the wrong
    # text, even before the server's next answer.
    with Project("go", ["main.go"]) as p:
        ready(p)
        s = p.k.state()
        eq(s["highlightSource"], "lsp", "gopls gives semantic tokens")
        before = set(token_texts(p, s))
        ok(("keyword", "package") in before, f"package is a keyword: {sorted(before)[:6]}")
        for keys, what in [("ggO// top<esc>", "a line above"),
                           (":5<ret>Ilong_<esc>", "text before a word"),
                           ("ggdd", "a line deleted"),
                           (":6<ret>A x<esc>", "text at a line end")]:
            s = p.k.keys(keys)
            got = token_texts(p, s)
            # A new answer may colour the typed text ("long_", "x") too.
            bad = [t for t in got if t not in before and t[0] != "comment"
                   and "long_" not in t[1] and t[1].strip() != "x"]
            ok(not bad, f"{what}: every token is on the text it coloured before: {bad}")
            before |= set(got)
        s = p.k.keys("gg")
        hl = {(h["line"], h["col"], h["kind"]) for h in s["highlights"]}
        ok((1, 1, "keyword") in hl, f"package is still a keyword on line 1: {sorted(hl)[:6]}")


@test
def go_format_on_save_and_format():
    d = os.path.realpath(tempfile.mkdtemp(prefix="kite-lsp-"))
    try:
        shutil.copytree(os.path.join(FIXTURES, "go"), d, dirs_exist_ok=True)
        with open(os.path.join(d, "bad.go"), "w") as f:
            f.write("package main\n\nfunc   helper( )  int {\nreturn 1\n}\n")
        k = Kite(BINARY, d, files=["bad.go"], size="30x100")
        try:
            k.call("diagnostics", wait=WAIT)
            s = k.keys(":w<ret>")
            ok(s["message"].startswith("written"), s["message"])
            eq(open(os.path.join(d, "bad.go")).read(), "package main\n\nfunc helper() int {\n\treturn 1\n}\n", "formatted on save")
            eq(s["dirty"], False, "clean after the write")
            # SPC = on a messy buffer formats it without writing.
            k.keys("ggo")
            k.call("type", text="var   x =   1")
            k.keys("<esc>")
            s = k.keys("<space>=")
            ok("\nvar x = 1\n" in k.text(), f"SPC = formats: {k.text()!r}")
            eq(s["dirty"], True, "not written")
        finally:
            k.close()
        # format-on-save = false keeps the text as typed.
        with open(os.path.join(d, "bad.go"), "w") as f:
            f.write("package main\n\nfunc   helper( )  int {\nreturn 1\n}\n")
        cfg = os.path.join(d, "kite.toml")
        with open(cfg, "w") as f:
            f.write("[editor]\nformat-on-save = false\n")
        k = Kite(BINARY, d, files=["bad.go"], config=cfg, size="30x100")
        try:
            k.call("diagnostics", wait=WAIT)
            k.keys("Gx~u:w<ret>")
            eq(open(os.path.join(d, "bad.go")).read(), "package main\n\nfunc   helper( )  int {\nreturn 1\n}\n", "not formatted")
        finally:
            k.close()
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def go_symbols_and_code_actions():
    with Project("go", ["main.go"]) as p:
        ready(p)
        s = p.k.keys("<space>s")
        eq(s["picker"]["title"], "symbols", "SPC s")
        labels = s["picker"]["items"]
        ok(any("Point" in l for l in labels) and any("main" in l for l in labels), labels)
        ok(any("X" in l and "Point" in l for l in labels), f"fields under the struct: {labels}")
        s = p.k.keys("Point<ret>")
        eq(cur(s), (5, 6), "picked the type")
        # An unused import: the code action removes it.
        p.k.keys(":3<ret>o")
        p.k.call("type", text='import "os"')
        p.k.keys("<esc>")
        d = p.k.call("diagnostics", wait=WAIT, min=1)
        ok(any('"os" imported and not used' in x["message"] for x in d["diagnostics"]), d)
        s = p.k.keys(":4<ret><space>a")
        eq(s["picker"]["title"], "code actions", f"SPC a: {s['message']}")
        items = s["picker"]["items"]
        fix = [i for i, t in enumerate(items) if "import" in t.lower() or "remove" in t.lower()]
        ok(fix, f"an import fix is offered: {items}")
        s = p.k.keys("<C-n>" * fix[0] + "<ret>")
        ok('import "os"' not in p.k.text(), f"import removed: {s['message']}\n{p.k.text()}")


@test
def go_lsp_info_restart_quit():
    with Project("go", ["main.go"]) as p:
        ready(p)
        s = p.k.call("command", command="lsp-info")
        eq(s["picker"]["title"], "language servers", "lsp-info")
        row = s["picker"]["items"][0]
        ok("go" in row and "gopls" in row and "ready" in row and p.dir in row, row)
        p.k.keys("<esc>")
        s = p.k.call("command", command="lsp-restart")
        eq([sv["status"] for sv in s["lsp"]["servers"]], ["ready"], "restarted")
        d = p.k.call("diagnostics", wait=WAIT)
        ok(d["fresh"], "the new server publishes")
        s = p.k.keys("gg<space>s")
        eq(s["picker"]["title"], "symbols", "requests work after the restart")
        p.k.keys("<esc>")
        s = p.k.call("command", command="q")
        eq(s["quit"], True, "quit")
        eq([sv["status"] for sv in s["lsp"]["servers"]], ["stopped"], "shut down on quit")


@test
def go_two_buffers_share_one_server():
    with Project("go", ["main.go", "util.go"]) as p:
        s = p.k.state()
        eq(len(s["lsp"]["servers"]), 1, "one server for both files")
        p.k.call("diagnostics", path="util.go", wait=WAIT)
        p.k.call("diagnostics", path="main.go", wait=WAIT)
        # An edit in util.go is seen from main.go: rename the function in
        # util.go, and main.go gets an undefined-name error.
        # The first file on the command line (main.go) is current.
        p.k.keys(":e util.go<ret>:6<ret>wmiwcDesc<esc>")
        eq(p.k.state()["file"], "util.go", "editing util.go")
        d = p.k.call("diagnostics", path="main.go", wait=WAIT, min=1)
        ok(any("Describe" in x["message"] for x in d["diagnostics"]), d)


@test
def no_config_every_space_tool_on_a_go_file():
    """No kite.toml at all: a Go file opens with diagnostics and every
    space-menu entry works."""
    with Project("go", ["main.go"]) as p:
        os.system(f"git init -q {p.dir}")
        ready(p)
        checks = [
            ("<space>f", "picker", "files"),
            ("<space>F", "picker", "files in"),
            ("<space>b", "picker", "buffers"),
            ("<space>?", "picker", "keys and commands"),
            ("<space>s", "picker", "symbols"),
            ("<space>a", "picker", "code actions"),
        ]
        for keys, mode, title in checks:
            s = p.k.keys(keys)
            eq(s["mode"], mode, keys)
            ok(s["picker"]["title"].startswith(title), f"{keys}: {s['picker']['title']}")
            p.k.keys("<esc>")
        s = p.k.keys("<space>/")
        eq(s["mode"], "grep", "SPC / prompt")
        s = p.k.keys("Describe<ret>")
        eq(s["picker"]["title"].split(":")[0].startswith("grep"), True, s["picker"]["title"])
        p.k.keys("<esc>")
        s = p.k.keys("<space>e")
        eq(s["tree"]["visible"], True, "SPC e")
        p.k.keys("q")
        s = p.k.keys("<space>d")
        ok(s["message"] == "no diagnostics in this file" or s["mode"] == "picker", s["message"])
        s = p.k.keys("<space>D")
        ok(s["message"] == "no diagnostics" or s["mode"] == "picker", s["message"])
        p.k.keys("<esc>")
        s = p.k.keys(":12<ret>fD;<space>r")
        eq(s["mode"], "rename", "SPC r")
        p.k.keys("<esc>")
        s = p.k.keys("<space>=")
        ok(s["message"] in ("already formatted", "formatted"), s["message"])
        s = p.k.keys("<space>w")
        ok(s["message"].startswith("written main.go"), s["message"])
        s = p.k.keys("xY<space>y")
        if any(shutil.which(t) for t in ("pbcopy", "wl-copy", "xclip")):
            eq(s["error"], False, f"SPC y: {s['message']}")
        else:
            # A host with no clipboard tool (a Linux CI runner): SPC y says so.
            ok(s["error"] and "no clipboard tool" in s["message"], f"SPC y with no clipboard tool: {s['message']}")


# ── sky lsp ───────────────────────────────────────────────────────────
@test
def sky_diagnostic_definition_hover():
    with Project("sky", ["src/Main.sky"]) as p:
        s = p.k.state()
        eq(s["language"], "sky", "language")
        eq(s["lsp"]["servers"][0]["command"], "sky", "sky lsp")
        eq(s["lsp"]["servers"][0]["root"], p.dir, "root is the sky.toml directory")
        d = p.k.call("diagnostics", wait=WAIT, min=1)
        ok(d["count"] >= 1, f"a type error: {d}")
        x = d["diagnostics"][0]
        eq((x["line"], x["severity"]), (13, "error"), f"on the call: {x}")
        s = p.k.state()
        eq(s["highlightSource"], "lsp", "sky lsp gives semantic tokens")
        ok(any(h["kind"] == "keyword" for h in s["highlights"]), f"a keyword: {s['highlights'][:5]}")
        p.k.keys(":13<ret>fg;")
        s = p.k.keys("K")
        ok(s["popup"] is not None and "String" in s["popup"]["text"], f"hover: {s['popup']} {s['message']}")
        s = p.k.keys("<esc>gd")
        eq(s["file"], "src/Main.sky", "same file")
        ok(cur(s)[0] in (7, 8), f"gd to greet: {cur(s)}")


# ── missing and broken servers ────────────────────────────────────────
@test
def missing_server_is_silent():
    # A PATH with no language server at all.
    env = {"PATH": "/usr/bin:/bin"}
    with Project("go", ["main.go"], env=env) as p:
        s = p.k.state()
        eq(s["lsp"]["status"], "no LSP", "status")
        eq((s["message"], s["error"]), ("main.go (13 lines)", False), "no error message")
        ok("no LSP" in p.k.screen()["lines"][-2], "status line")
        s = p.k.keys("gd")
        ok("no language server" in s["message"], s["message"])
        s = p.k.keys("K<space>d")
        eq(s["mode"], "normal", "nothing breaks")
        s = p.k.call("diagnostics", wait=200)
        eq(s["count"], 0, "no diagnostics")
        # A file with no known language shows nothing at all.
        s = p.k.call("open", path="go.mod.txt")
        eq(s["lsp"]["status"], "", "no language, no LSP text")


@test
def broken_override_shows_a_message():
    with Project("go", ["main.go"], config='[lsp.go]\ncommand = "no-such-lsp-xyz"\nargs = ["--stdio"]\n') as p:
        s = p.k.state()
        ok(s["error"] and "cannot start no-such-lsp-xyz" in s["message"], s["message"])
        eq(s["lsp"]["status"], "LSP failed", "status")
        s = p.k.keys("xd")
        eq(s["lineCount"], 12, "editing works")
    # A server that starts and exits at once.
    with Project("go", ["main.go"], config='[lsp.go]\ncommand = "sh"\nargs = ["-c", "exit 3"]\n') as p:
        s = p.k.state()
        if "exited" not in s["message"]:
            # The exit can arrive with the next read.
            s = p.k.call("diagnostics", wait=2000)
            s = p.k.state()
        ok(s["error"] and "exited" in s["message"], s["message"])
        s = p.k.keys("ggxd")
        eq(s["lineCount"], 12, "editing works")
    # enabled = false: no server, and the status says so.
    with Project("go", ["main.go"], config="[lsp.go]\nenabled = false\n") as p:
        s = p.k.state()
        eq((s["lsp"]["status"], s["lsp"]["servers"]), ("LSP off", []), "off")


# ── pylsp, and calls that must stay bounded ──────────────────────────
PYLSP = '[lsp.python]\ncommand = "pylsp"\n'


def cpu_seconds(pid):
    """CPU time a process used so far (user + system), from ps."""
    import subprocess
    t = subprocess.run(["ps", "-o", "time=", "-p", str(pid)],
                       capture_output=True, text=True).stdout.strip()
    parts = t.replace("-", ":").split(":")
    secs = 0.0
    for p in parts:
        secs = secs * 60 + float(p)
    return secs


def timed(fn, budget, what):
    t = time.time()
    r = fn()
    took = time.time() - t
    ok(took < budget, f"{what}: {took:.1f} s, budget {budget} s")
    return r


def large_python_edits(text):
    """Edit a large Python document (Buffer.isLarge) with pylsp on: every
    call answers in time, the server gets the edit, and the editor is idle
    (no CPU) once it is sent."""
    with Project("py", [], config=PYLSP) as p:
        p.write("x.py", text)
        p.k.close()
        p.k = Kite(BINARY, p.dir, files=["x.py"], config=os.path.join(p.dir, "kite.toml"),
                   env={"KITE_LSP_WAIT_MS": "3000"}, size="30x100")
        s = timed(p.k.state, 10, "open")
        eq(s["lsp"]["status"], "pylsp", "pylsp runs")
        timed(lambda: p.k.keys("A + 9<esc>"), 10, "first edit")
        timed(lambda: p.k.keys("ggI#<esc>"), 10, "second edit")
        timed(lambda: p.k.keys("u"), 10, "undo")
        # A name pyflakes does not know, at the end: once the copy reaches
        # the server it reports it.
        timed(lambda: p.k.keys("Go<esc>"), 10, "open a line")
        timed(lambda: p.k.call("type", text="zz = no_such_name_q"), 10, "type")
        timed(lambda: p.k.keys("<esc>"), 10, "esc")
        # pylsp may still publish for an earlier copy (it lints on a timer, and
        # pyflakes on 120,000 lines takes a while): ask until it reports the
        # name, each call bounded.
        end = time.time() + 90
        seen = []
        while time.time() < end:
            d = timed(lambda: p.k.call("diagnostics", wait=3000, min=1), 10, "diagnostics")
            seen = d["diagnostics"][:3]
            if any("no_such_name_q" in x["message"] for x in d["diagnostics"]):
                break
            time.sleep(1)
        ok(any("no_such_name_q" in x["message"] for x in seen),
           f"the server saw the edit: {seen}")
        # Idle: nothing re-arms a timer, so no CPU is spent.
        pid = p.k.proc.pid
        c0 = cpu_seconds(pid)
        time.sleep(3)
        used = cpu_seconds(pid) - c0
        ok(used < 0.5, f"idle kite mcp used {used:.2f} s of CPU in 3 s")


@test
def pylsp_long_line_edits_are_bounded():
    large_python_edits("x = [" + ", ".join(str(i) for i in range(3000)) + "]\n")


@test
def pylsp_120000_lines_edits_are_bounded():
    large_python_edits("".join(f"x{i} = {i}\n" for i in range(120000)))


@test
def a_server_that_never_answers_cannot_hold_a_call():
    # It answers initialize, then never answers a request, and floods log
    # notifications. Every call still answers within the wait.
    cfg = ('[lsp.python]\ncommand = "python3"\nargs = ["-u", "-B", "-I", "fake_lsp.py"]\n')
    with Project("fake", [], config=cfg) as p:
        p.write("a.py", "x = 1\n")
        p.k.close()
        p.k = Kite(BINARY, p.dir, files=["a.py"], config=os.path.join(p.dir, "kite.toml"),
                   env={"KITE_LSP_WAIT_MS": "1500"}, size="30x100")
        timed(p.k.state, 6, "open")
        for keys in ["K", "gd", "A2<esc>", "<space>=", ":w<ret>", "ggK"]:
            timed(lambda: p.k.keys(keys), 6, keys)
        eq(p.k.text(), "x = 12\n", "edits still work")


@test
def a_slow_server_never_holds_an_edit_an_undo_or_a_write():
    # The server takes a second over every change before it reads on, and
    # answers requests after 30 s. On 40,000 lines (about 1 MB, sent whole on
    # each change) an edit and an undo wait for nothing, and a write that asks
    # for a format waits no longer than KITE_LSP_WAIT_MS.
    cfg = ('[lsp.python]\ncommand = "python3"\nargs = ["-u", "-B", "-I", "slow_lsp.py"]\n')
    wait = 3000
    with Project("slow", [], config=cfg) as p:
        p.write("a.py", "".join(f"def f{i}(x):\n    return x + {i}\n" for i in range(20000)))
        p.k.close()
        p.k = Kite(BINARY, p.dir, files=["a.py"], config=os.path.join(p.dir, "kite.toml"),
                   env={"KITE_LSP_WAIT_MS": str(wait)}, size="30x100")
        timed(p.k.state, 6, "open")
        for keys in ["Gox<esc>", "u", "u", "ggdd", "u", "ggOimport os<esc>", "u", "50%", "jdd", "u"]:
            timed(lambda: p.k.keys(keys), 1.5, keys)
        timed(lambda: p.k.call("type", text="z = 1\n"), 1.5, "type")
        timed(lambda: p.k.keys(":w<ret>"), wait / 1000 + 1.5, ":w")
        timed(lambda: p.k.keys("u"), 1.5, "u after :w")
        timed(lambda: p.k.keys(":w<ret>"), wait / 1000 + 1.5, ":w again")
        eq(p.k.state()["dirty"], False, "written")


def main():
    global BINARY
    BINARY = os.path.abspath(sys.argv[1])
    only = sys.argv[2:] if len(sys.argv) > 2 else None
    for tool in ("gopls", "sky", "pylsp"):
        if shutil.which(tool) is None:
            print(f"FAIL: {tool} is not on PATH; run inside the dev shell (nix develop)")
            sys.exit(1)
    passed = failed = 0
    t0 = time.time()
    for fn in TESTS:
        if only and fn.__name__ not in only:
            continue
        t1 = time.time()
        try:
            fn()
            passed += 1
            print(f"  ok    {fn.__name__} ({time.time() - t1:.1f} s)", flush=True)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  FAIL  {fn.__name__}: {e}", flush=True)
            if os.environ.get("KITE_E2E_TRACE"):
                traceback.print_exc()
    print(f"{passed} passed, {failed} failed ({passed + failed} total) in {time.time() - t0:.1f} s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
