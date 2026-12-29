"""End-to-end tests of four more language servers through `kite mcp`:
rust-analyzer, typescript-language-server, clangd and pyright.

Usage: python3 -I tests/e2e/test_lsp_servers.py <kite-binary> [test names...]
Run inside the pinned dev shell (nix develop): every server, and what each
needs (cargo and rustc, the typescript package), comes from the flake, never
from the host PATH. Each project is a fresh copy of a fixture under
tests/e2e/lsp-fixtures/ with no kite.toml: the built-in server table picks the
server. For each server the tests check a diagnostic, `gd` to another file,
`K` and semantic tokens. Every wait is bounded.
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
WAIT = 60000  # ms; a cold rust-analyzer loads the workspace and the sysroot
TOKENS_WAIT = 20  # s; semantic tokens are not waited for by a call


def test(fn):
    TESTS.append(fn)
    return fn


class Project:
    """A fresh copy of one fixture project and a `kite mcp` in it."""

    def __init__(self, name, files):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="kite-lsp-"))
        shutil.copytree(os.path.join(FIXTURES, name), self.dir, dirs_exist_ok=True)
        # A call may take up to $KITE_MCP_CALL_MS (default 15 s), and a
        # `diagnostics` wait ends there too. A cold rust-analyzer on a loaded
        # host takes longer than 15 s to load the crate (18 s measured with 8
        # busy CPU loops on an M-series Mac), so the call limit is set to the
        # wait this file states, which makes WAIT the real bound.
        self.k = Kite(BINARY, self.dir, files=files, size="30x100",
                      env={"KITE_MCP_CALL_MS": str(WAIT + 5000)})

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.k.close()
        shutil.rmtree(self.dir, ignore_errors=True)


def eq(got, want, what=""):
    if got != want:
        raise AssertionError(f"{what}: want {want!r}, got {got!r}")


def ok(cond, what):
    if not cond:
        raise AssertionError(what)


def cur(s):
    return (s["cursor"]["line"], s["cursor"]["col"])


def started(p, language, command):
    s = p.k.state()
    eq(s["language"], language, "language")
    eq([(sv["command"], sv["status"]) for sv in s["lsp"]["servers"]],
       [(command, "ready")], "one server, ready")
    eq(s["lsp"]["servers"][0]["root"], p.dir, "root is the fixture directory")
    d = p.k.call("diagnostics", wait=WAIT)
    ok(d["fresh"], f"no diagnostics published: {d}")
    eq(d["count"], 0, f"clean file: {d['diagnostics']}")


def diagnostic(p, line, text, want):
    """Open a line below `line`, type `text`, and wait for an error whose
    message has every word of `want`, on the new line."""
    p.k.keys(f":{line}<ret>o")
    p.k.call("type", text=text)
    p.k.keys("<esc>")
    d = p.k.call("diagnostics", wait=WAIT, min=1)
    errs = [x for x in d["diagnostics"] if x["line"] == line + 1 and x["severity"] == "error"]
    ok(errs, f"an error on line {line + 1}: {d['diagnostics']}")
    ok(any(all(w in x["message"] for w in want) for x in errs), f"message has {want}: {errs}")
    s = p.k.state()
    status = p.k.screen()["lines"][-2]
    ok(re.search(r"\bE\d", status), f"status counts the error: {status!r}")
    ok(len(s["diagnostics"]) >= 1, "state carries the diagnostics")
    # Undoing the line clears it.
    p.k.keys("u")
    d = p.k.call("diagnostics", wait=WAIT)
    eq([x for x in d["diagnostics"] if x["severity"] == "error"], [], "cleared after u")


def goto_and_hover(p, keys, here, there, hover):
    """`keys` puts the cursor on a call, `gd` goes to its definition in
    another file, C-o comes back, `K` shows the hover text."""
    # A server that still reports work in progress (`$/progress`:
    # rust-analyzer indexing on a cold runner) may answer gd with nothing.
    # Wait, bounded, for the work it reports to end.
    end = time.time() + WAIT / 1000
    busy = p.k.state()["lsp"]["servers"][0]["busy"]
    while busy and time.time() < end:
        time.sleep(0.2)
        busy = p.k.state()["lsp"]["servers"][0]["busy"]
    eq(busy, [], "the server's work in progress has ended")
    p.k.keys(keys)
    s = p.k.keys("gd")
    # rust-analyzer reports its work as several steps one after the other
    # ("Roots Scanned" can start after the others ended), so an empty list
    # above does not mean it is done; Kite then says the server is still
    # working. Ask again while it says so, within the same bound.
    while s["error"] and "still working" in s["message"] and time.time() < end:
        time.sleep(0.5)
        s = p.k.keys("gd")
    eq(s["error"], False, f"gd: {s['message']}")
    eq((s["file"], cur(s)), there, "gd opens the other file at the definition")
    s = p.k.keys("<C-o>")
    eq((s["file"], cur(s)), here, "C-o comes back")
    s = p.k.keys("K")
    ok(s["popup"] is not None and s["popup"]["kind"] == "hover", f"popup {s['popup']} {s['message']}")
    for h in hover:
        ok(h in s["popup"]["text"], f"{h!r} in hover {s['popup']['text']!r}")
    s = p.k.keys("<esc>")
    eq(s["popup"], None, "Esc closes")


def tokens(p, want):
    """Wait (bounded) until the highlights come from the server, then check
    that each (line, col, kind) in `want` is one of them."""
    end = time.time() + TOKENS_WAIT
    s = p.k.state()
    while s["highlightSource"] != "lsp" and time.time() < end:
        time.sleep(0.2)
        s = p.k.state()
    eq(s["highlightSource"], "lsp", "semantic tokens from the server")
    hl = {(h["line"], h["col"], h["kind"]) for h in s["highlights"]}
    for w in want:
        ok(w in hl, f"{w} in {sorted(hl)}")


# ── rust-analyzer ─────────────────────────────────────────────────────
@test
def rust_analyzer_diagnostic_gd_hover_tokens():
    with Project("rust", ["src/main.rs"]) as p:
        started(p, "rust", "rust-analyzer")
        # A native rust-analyzer diagnostic (no cargo check needed, and not
        # one of the experimental ones, which are off by default).
        diagnostic(p, 6, "let q = Point { x: 1 };", ["missing structure fields", "y"])
        # The first gd may meet the workspace load (content modified):
        # Kite sends it again, so one gd is enough.
        goto_and_hover(p, ":7<ret>fd;", ("src/main.rs", (7, 20)),
                       ("src/util.rs", (7, 8)),
                       ["pub fn describe(p: &Point) -> String", "Returns the point as text."])
        tokens(p, [(1, 1, "keyword"), (5, 4, "function"), (6, 13, "type"), (7, 5, "macro")])


# ── typescript-language-server ────────────────────────────────────────
@test
def typescript_diagnostic_gd_hover_tokens():
    with Project("ts", ["main.ts"]) as p:
        started(p, "typescript", "typescript-language-server")
        diagnostic(p, 4, 'const n: number = "text";', ["string", "number"])
        goto_and_hover(p, ":5<ret>fd;", ("main.ts", (5, 15)),
                       ("util.ts", (7, 17)),
                       ["describe(p: Point): string", "Returns the point as text."])
        # typescript-language-server sends tokens for names only (no
        # keywords), so only names are checked.
        tokens(p, [(3, 10, "function"), (4, 12, "type"), (4, 22, "property")])


# ── clangd ────────────────────────────────────────────────────────────
@test
def clangd_diagnostic_gd_hover_tokens():
    with Project("c", ["main.c"]) as p:
        started(p, "c", "clangd")
        diagnostic(p, 4, "int n = missing;", ["undeclared identifier", "missing"])
        # gd on a call goes to the declaration in the header (clangd has
        # not indexed util.c yet on a cold start).
        goto_and_hover(p, ":5<ret>fd;", ("main.c", (5, 12)),
                       ("util.h", (10, 5)),
                       ["int describe(struct point p)", "Returns the sum of the coordinates."])
        tokens(p, [(3, 5, "function"), (4, 12, "type"), (5, 12, "function")])


# ── pyright ───────────────────────────────────────────────────────────
@test
def pyright_diagnostic_gd_hover_and_no_tokens():
    # pyright-langserver is first in the built-in python list, so it starts
    # with no kite.toml when it is on PATH.
    with Project("pyright", ["main.py"]) as p:
        started(p, "python", "pyright-langserver")
        diagnostic(p, 5, 'n: int = "text"', ["not assignable", "int"])
        goto_and_hover(p, ":6<ret>fd;", ("main.py", (6, 11)),
                       ("util.py", (10, 5)),
                       ["def describe(p: Point) -> str", "Returns the point as text."])
        # pyright has no semanticTokensProvider (the semantic tokens are in
        # basedpyright and Pylance, not pyright), so the built-in colouring
        # stays. Checked here so a change on either side is seen.
        time.sleep(1)
        s = p.k.state()
        eq(s["highlightSource"], "builtin", "no semantic tokens from pyright")
        ok(any(h["kind"] == "keyword" for h in s["highlights"]), "the built-in colouring")


def main():
    global BINARY
    BINARY = os.path.abspath(sys.argv[1])
    only = sys.argv[2:] if len(sys.argv) > 2 else None
    for tool in ("rust-analyzer", "cargo", "rustc", "typescript-language-server",
                 "tsserver", "clangd", "pyright-langserver"):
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
