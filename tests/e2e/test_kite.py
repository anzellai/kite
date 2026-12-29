"""End-to-end tests: drive `kite mcp` and check state, buffer and screen.

Usage: python3 -I tests/e2e/test_kite.py <kite-binary>
Every test starts a fresh `kite mcp` in a fresh copy of the fixtures.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kite_mcp import Kite  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures")
BINARY = None
TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


class Ctx:
    def __init__(self, files=("t.txt",), config=True, env=None, size="24x80"):
        self.dir = tempfile.mkdtemp(prefix="kite-e2e-")
        shutil.copytree(FIXTURES, self.dir, dirs_exist_ok=True)
        os.rename(os.path.join(self.dir, "gitignore.fixture"), os.path.join(self.dir, ".gitignore"))
        subprocess.run(["git", "init", "-q", self.dir], check=True)
        cfg = os.path.join(self.dir, "kite.toml") if config else None
        self.k = Kite(BINARY, self.dir, files=files, config=cfg, env=env, size=size)

    def __enter__(self):
        return self.k

    def __exit__(self, *exc):
        self.k.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def path(self, name):
        return os.path.join(self.dir, name)


def eq(got, want, what=""):
    if got != want:
        raise AssertionError(f"{what}: want {want!r}, got {got!r}")


def cur(s):
    return (s["cursor"]["line"], s["cursor"]["col"])


def sel(s):
    a, h = s["selection"]["anchor"], s["selection"]["head"]
    return ((a["line"], a["col"]), (h["line"], h["col"]))


def seltext(s):
    return s["selection"]["text"]


# ── Protocol ───────────────────────────────────────────────────────


@test
def protocol_initialize_and_tools():
    c = Ctx()
    with c as k:
        r = k.initialize["result"]
        eq(r["protocolVersion"], "2025-06-18", "protocol")
        eq(r["serverInfo"]["name"], "kite", "server")
        printed = subprocess.run([BINARY, "--version"], capture_output=True, text=True, check=True).stdout
        eq("kite " + r["serverInfo"]["version"], printed.strip(), "server version")
        names = [t["name"] for t in k.request("tools/list")["result"]["tools"]]
        eq(sorted(names), sorted(["open", "keys", "type", "paste", "state", "buffer", "screen", "command", "close", "diagnostics"]), "tools")
        eq(k.request("ping")["result"], {}, "ping")
        eq(k.request("no/such")["error"]["code"], -32601, "unknown method")


@test
def protocol_parse_error():
    c = Ctx()
    with c as k:
        k.proc.stdin.write("{not json\n")
        k.proc.stdin.flush()
        import json
        reply = json.loads(k.proc.stdout.readline())
        eq(reply["error"]["code"], -32700, "parse error")
        eq(k.state()["file"], "t.txt", "still alive")


# ── Move ───────────────────────────────────────────────────────────


@test
def move_hjkl_and_arrows():
    with Ctx() as k:
        eq(cur(k.keys("l")), (1, 2), "l")
        eq(cur(k.keys("j")), (2, 2), "j")
        eq(cur(k.keys("h")), (2, 1), "h")
        eq(cur(k.keys("k")), (1, 1), "k")
        eq(cur(k.keys("<right><right><down>")), (2, 3), "arrows right down")
        eq(cur(k.keys("<left><up>")), (1, 2), "arrows left up")
        eq(cur(k.keys("hhhh")), (1, 1), "h stops at col 1")


@test
def move_sticky_column():
    with Ctx() as k:
        k.keys("$")  # line 1 end (col 16)
        eq(cur(k.keys("jjj")), (4, 1), "blank line clamps")
        eq(cur(k.keys("j")), (5, 5), "column comes back (nu xi has 5)")


@test
def move_words():
    with Ctx() as k:
        s = k.keys("w")
        eq(seltext(s), "alpha ", "w selects word and space")
        s = k.keys("w")
        eq(seltext(s), "beta ", "w again")
        s = k.keys("e")
        eq(seltext(s), "gamma", "e")
        s = k.keys("b")
        eq(seltext(s), "gamma", "b selects back over the word")
        eq(sel(s), ((1, 16), (1, 12)), "b is reversed")


@test
def move_long_words():
    with Ctx() as k:
        k.keys("j^")  # line 2 first non-blank: "delta (epsilon [zeta] eta) theta"
        s = k.keys("W")
        eq(seltext(s), "delta ", "W")
        s = k.keys("E")
        eq(seltext(s), "(epsilon", "E takes punctuation")
        s = k.keys("B")
        eq(seltext(s), "(epsilon", "B")
        s = k.keys("w")
        eq(seltext(s), "epsilon ", "w from punctuation selects the next word")


@test
def move_line_positions():
    with Ctx() as k:
        k.keys("j")
        eq(cur(k.keys("$")), (2, 34), "$ line end")
        eq(cur(k.keys("0")), (2, 1), "0 line start")
        eq(cur(k.keys("^")), (2, 3), "^ first non-blank")
        eq(cur(k.keys("gl")), (2, 34), "gl")
        eq(cur(k.keys("gh")), (2, 1), "gh")
        eq(cur(k.keys("gs")), (2, 3), "gs")


@test
def move_top_bottom():
    with Ctx() as k:
        eq(cur(k.keys("G")), (7, 1), "G")
        eq(cur(k.keys("gg")), (1, 1), "gg")
        eq(cur(k.keys("ge")), (7, 1), "ge")


@test
def move_pages():
    with Ctx(files=("long.txt",), size="12x80") as k:
        # body = 10 rows, half page = 5
        eq(cur(k.keys("<C-d>")), (6, 1), "C-d")
        eq(cur(k.keys("<C-d>")), (11, 1), "C-d again")
        eq(cur(k.keys("<C-u>")), (6, 1), "C-u")
        eq(cur(k.keys("<C-f>")), (16, 1), "C-f")
        eq(cur(k.keys("<C-b>")), (6, 1), "C-b")
        s = k.keys("<C-f><C-f><C-f>")
        eq(cur(s), (36, 1), "3 pages")
        scr = k.screen()
        assert any(line.startswith(" 36 ") or line.startswith("36 ") for line in scr["lines"]), scr["lines"]


@test
def move_find_and_repeat():
    with Ctx() as k:
        s = k.keys("fa")
        eq(seltext(s), "alpha", "f selects to the char")
        s = k.keys(";")
        eq(cur(s), (1, 10), "; repeats the find (beta's a)")
        s = k.keys(";")
        eq(cur(s), (1, 13), "; again (gamma)")
        s = k.keys(",")
        eq(cur(s), (1, 10), ", repeats backwards")
        s = k.keys("0tb")
        eq(cur(s), (1, 6), "t stops before")
        s = k.keys("$Fa")
        eq(cur(s), (1, 13), "F")
        s = k.keys("$Ta")
        eq(cur(s), (1, 14), "T")
        s = k.keys("0fz")
        eq(s["error"], True, "f with no match is an error message")


@test
def move_paragraph():
    with Ctx() as k:
        eq(cur(k.keys("}")), (4, 1), "} to the blank line")
        eq(cur(k.keys("}")), (7, 1), "} to the end")
        eq(cur(k.keys("{")), (4, 1), "{ back")
        eq(cur(k.keys("{")), (1, 1), "{ to the top")


@test
def move_match_bracket():
    with Ctx() as k:
        k.keys("j")
        s = k.keys("mm")  # first bracket after the cursor is '(' at col 9; match is ')' at col 28
        eq(cur(s), (2, 28), "mm finds the bracket on the line and jumps to its match")
        eq(cur(k.keys("mm")), (2, 9), "mm back")
        s = k.keys("G<up>f{mm")
        eq(cur(s), (6, 24), "mm on {")


@test
def move_jump_list():
    with Ctx() as k:
        k.keys("G")
        eq(cur(k.keys("<C-o>")), (1, 1), "C-o")
        eq(cur(k.keys("<C-i>")), (7, 1), "C-i")
        eq(cur(k.keys("<C-o>")), (1, 1), "C-o again")
        eq(cur(k.keys("<tab>")), (7, 1), "tab is C-i")


# ── Select ─────────────────────────────────────────────────────────


@test
def select_extend_mode():
    with Ctx() as k:
        s = k.keys("vll")
        eq(s["mode"], "select", "v")
        eq(seltext(s), "alp", "extends")
        s = k.keys("w")
        eq(seltext(s), "alpha ", "word motion extends from the anchor")
        s = k.keys("v")
        eq(s["mode"], "normal", "v again")
        s = k.keys("vj<esc>")
        eq((s["mode"], seltext(s)), ("normal", "t"), "esc collapses and leaves")


@test
def select_lines():
    with Ctx() as k:
        s = k.keys("x")
        eq(seltext(s), "alpha beta gamma\n", "x")
        s = k.keys("x")
        eq(seltext(s), "alpha beta gamma\n  delta (epsilon [zeta] eta) theta\n", "x again extends")
        s = k.keys("<esc>ggjjX")
        eq(seltext(s), "iota \"kappa\" 'lambda' `mu`\n", "X selects the line")
        s = k.keys("X")
        eq(sel(s)[1], (2, 1), "X again extends up")
        eq(seltext(s), "  delta (epsilon [zeta] eta) theta\niota \"kappa\" 'lambda' `mu`\n", "two lines")


@test
def select_all_and_collapse():
    with Ctx() as k:
        s = k.keys("%")
        eq(seltext(s), open(os.path.join(FIXTURES, "t.txt")).read(), "% selects all")
        s = k.keys(";")
        eq(sel(s)[0], sel(s)[1], "; collapses")


@test
def select_text_objects():
    with Ctx() as k:
        k.keys("j")
        eq(seltext(k.keys("fpmiw")), "epsilon", "miw")
        eq(seltext(k.keys("maw")), "epsilon ", "maw takes the space")
        eq(seltext(k.keys("mi(")), "epsilon [zeta] eta", "mi(")
        eq(seltext(k.keys("ma(")), "(epsilon [zeta] eta)", "ma(")
        eq(seltext(k.keys("Fzmi[")), "zeta", "mi[")
        eq(seltext(k.keys("ma]")), "[zeta]", "ma]")
        k.keys("<esc>j")
        eq(seltext(k.keys("0fkmi\"")), "kappa", "mi\"")
        eq(seltext(k.keys("ma\"")), "\"kappa\"", "ma\"")
        eq(seltext(k.keys("flmi'")), "lambda", "mi'")
        eq(seltext(k.keys("fmmi`")), "mu", "mi`")
        k.keys("<esc>jjj")
        eq(seltext(k.keys("Frmi<lt>")), "rho", "mi<")
        eq(seltext(k.keys("mi{")), "pi <rho> sigma", "mi{")
        eq(seltext(k.keys("ma{")), "{pi <rho> sigma}", "ma{")
        eq(seltext(k.keys("gg0miW")), "alpha", "miW")
        eq(seltext(k.keys("gg0mip")), "alpha beta gamma\n  delta (epsilon [zeta] eta) theta\niota \"kappa\" 'lambda' `mu`\n", "mip")
        eq(seltext(k.keys("gg0map")), "alpha beta gamma\n  delta (epsilon [zeta] eta) theta\niota \"kappa\" 'lambda' `mu`\n\n", "map takes the blank line")


# ── Act ────────────────────────────────────────────────────────────


@test
def act_delete_change_yank():
    with Ctx() as k:
        k.keys("wd")
        eq(k.line(1), "beta gamma", "wd")
        eq(k.state()["register"], "alpha ", "d yanks")
        k.keys("wcXY <esc>")
        eq(k.line(1), "XY gamma", "c")
        s = k.state()
        eq((s["mode"], s["dirty"]), ("normal", True), "mode and dirty")
        k.keys("xd")
        eq(k.line(1), "  delta (epsilon [zeta] eta) theta", "xd deletes the line")


@test
def act_yank_paste():
    with Ctx() as k:
        k.keys("ey")
        eq(k.state()["register"], "alpha", "y")
        k.keys("p")
        eq(k.line(1), "alphaalpha beta gamma", "p after")
        k.keys("u0P")
        eq(k.line(1), "alphaalpha beta gamma", "P before")
        k.keys("uxyp")
        eq(k.lines()[:3], ["alpha beta gamma", "alpha beta gamma", "  delta (epsilon [zeta] eta) theta"], "line paste goes below")
        k.keys("uP")
        eq(k.lines()[:2], ["alpha beta gamma", "alpha beta gamma"], "line paste above")
        k.keys("uGxyp")
        eq(k.lines()[-3:], ["end", "end", ""], "paste a line after the last line")


@test
def act_replace_char():
    with Ctx() as k:
        k.keys("erz")
        eq(k.line(1), "zzzzz beta gamma", "r")
        k.keys("xr-")
        eq(k.line(1), "----------------", "r on a line keeps the newline")


@test
def act_line_end_ops():
    with Ctx() as k:
        k.keys("lD")
        eq(k.line(1), "a", "D")
        eq(k.state()["register"], "lpha beta gamma", "D yanks")
        k.keys("jlCxyz<esc>")
        eq(k.line(2), " xyz", "C")
        k.keys("ggYjp")
        eq(k.lines()[:3], ["a", " xyz", "a"], "Y yanks the line")


@test
def act_join():
    with Ctx() as k:
        k.keys("J")
        eq(k.line(1), "alpha beta gamma delta (epsilon [zeta] eta) theta", "J")
        k.keys("xxJ")
        eq(k.line(1), "alpha beta gamma delta (epsilon [zeta] eta) theta iota \"kappa\" 'lambda' `mu`", "J on a selection of lines")


@test
def act_case_indent():
    with Ctx() as k:
        k.keys("w~")
        eq(k.line(1), "ALPHA beta gamma", "~")
        k.keys("~")
        eq(k.line(1), "alpha beta gamma", "~ again")
        # t.txt indents with 2 spaces ("  delta"), so > and < use 2.
        k.keys(">")
        eq(k.line(1), "  alpha beta gamma", ">")
        k.keys("xx>")
        eq(k.lines()[:2], ["    alpha beta gamma", "    delta (epsilon [zeta] eta) theta"], "> on lines")
        k.keys("<")
        eq(k.lines()[:2], ["  alpha beta gamma", "  delta (epsilon [zeta] eta) theta"], "<")


@test
def act_undo_redo():
    with Ctx() as k:
        k.keys("wdwd")
        eq(k.line(1), "gamma", "two deletes")
        k.keys("u")
        eq(k.line(1), "beta gamma", "u")
        k.keys("u")
        s = k.state()
        eq((k.line(1), s["dirty"]), ("alpha beta gamma", False), "u back to clean")
        k.keys("U")
        eq(k.line(1), "beta gamma", "U")
        k.keys("ihello <esc>")
        eq(k.line(1), "hello beta gamma", "insert")
        k.keys("u")
        eq(k.line(1), "beta gamma", "an insert session is one undo step")
        s = k.keys("uu")
        eq(s["message"], "already at the oldest change", "nothing more to undo")


@test
def act_repeat():
    with Ctx() as k:
        k.keys("wd")
        k.keys(".")
        eq(k.line(1), "gamma", ". repeats d on the new selection")
        k.keys("jA!<esc>")
        k.keys("j.")
        eq(k.lines()[1:3], ["  delta (epsilon [zeta] eta) theta!", "iota \"kappa\" 'lambda' `mu`!"], ". repeats an insert")
        k.keys("u")
        eq(k.line(3), "iota \"kappa\" 'lambda' `mu`", "u undoes the repeat")


@test
def act_surround():
    with Ctx() as k:
        k.keys("miwms(")
        eq(k.line(1), "(alpha) beta gamma", "ms(")
        k.keys("j")
        k.keys("fzmd[")
        eq(k.line(2), "  delta (epsilon zeta eta) theta", "md[")
        k.keys("j0fkmr\"'")
        eq(k.line(3), "iota 'kappa' 'lambda' `mu`", "mr\"'")
        k.keys("G<up>f<lt>lmr<lt>[")
        eq(k.line(6), "omicron {pi [rho] sigma}", "mr<[")


# ── Insert ─────────────────────────────────────────────────────────


@test
def insert_entry_keys():
    with Ctx() as k:
        k.keys("wiX<esc>")
        eq(k.line(1), "Xalpha beta gamma", "i inserts before the selection")
        k.keys("ggwaY<esc>")
        eq(k.line(1), "Xalpha Ybeta gamma", "a appends after the selection")
        k.keys("jIZ<esc>")
        eq(k.line(2), "  Zdelta (epsilon [zeta] eta) theta", "I at the first non-blank")
        k.keys("A;<esc>")
        eq(k.line(2), "  Zdelta (epsilon [zeta] eta) theta;", "A at the end")
        k.keys("onew<esc>")
        eq(k.line(3), "  new", "o opens below with the indent")
        k.keys("Oabove<esc>")
        eq(k.line(3), "  above", "O opens above")


@test
def insert_editing_keys():
    with Ctx() as k:
        s = k.keys("A one<bs><bs>")
        eq((k.line(1), s["mode"]), ("alpha beta gamma o", "insert"), "backspace")
        k.keys("<ret>")
        eq(k.lines()[:2], ["alpha beta gamma o", ""], "Enter")
        k.keys("<bs>")
        eq(k.line(1), "alpha beta gamma o", "backspace joins lines")
        k.keys("<home><del>")
        eq(k.line(1), "lpha beta gamma o", "home + delete")
        k.keys("<end><C-w>")
        eq(k.line(1), "lpha beta gamma ", "C-w deletes a word")
        k.keys("<C-w>")
        eq(k.line(1), "lpha beta ", "C-w again")
        k.keys("<tab>x")
        eq(k.line(1), "lpha beta   x", "tab is the file's indent unit (2 spaces in t.txt)")
        k.keys("<left><left>Q")
        eq(k.line(1), "lpha beta  Q x", "left in insert")
        k.keys("<right>R")
        eq(k.line(1), "lpha beta  Q Rx", "right in insert")
        k.keys("<down>W")
        eq(k.line(2), "  delta (epsilWon [zeta] eta) theta", "down keeps the column")
        k.keys("<up>V")
        eq(k.line(1), "lpha beta  Q RxV", "up")
        s = k.keys("<esc>")
        eq(s["mode"], "normal", "esc")


@test
def insert_auto_indent():
    with Ctx() as k:
        k.keys("jAx<ret>y<esc>")
        eq(k.lines()[1:3], ["  delta (epsilon [zeta] eta) thetax", "  y"], "Enter keeps the indent")
        k.keys("0i<ret><esc>")
        eq(k.lines()[2:4], ["", "  y"], "Enter at col 1")


@test
def insert_type_tool():
    with Ctx() as k:
        s = k.call("type", text="hi there\nnext ")
        eq(s["mode"], "normal", "type returns to normal")
        eq(k.lines()[:2], ["hi there", "next alpha beta gamma"], "type inserts with newlines")


# ── Search ─────────────────────────────────────────────────────────


@test
def search_forward_backward():
    text = open(os.path.join(FIXTURES, "t.txt")).read().split("\n")
    hits = [(i + 1, j + 1) for i, line in enumerate(text) for j in range(len(line)) if line.startswith("eta", j)]
    with Ctx() as k:
        s = k.keys("/eta<ret>")
        eq((sel(s)[0], seltext(s)), (hits[0], "eta"), "/ selects the first match")
        eq(cur(s), (hits[0][0], hits[0][1] + 2), "the head is the match end")
        eq(sel(k.keys("n"))[0], hits[1], "n")
        eq(sel(k.keys("n"))[0], hits[2], "n again")
        eq(sel(k.keys("N"))[0], hits[1], "N")
        s = k.keys("?alpha<ret>")
        eq(sel(s)[0], (1, 1), "? backwards")
        s = k.keys("/nothing-here<ret>")
        eq(s["error"], True, "not found")


@test
def search_regex():
    with Ctx() as k:
        s = k.keys("/[a-z]+ta<ret>")
        eq((sel(s)[0], seltext(s)), ((1, 7), "beta"), "a regex pattern")
        s = k.keys("n")
        eq(seltext(s), "delta", "n with a regex")
        s = k.keys("gg/(epsilon<ret>")
        eq((sel(s)[0], seltext(s)), ((2, 9), "(epsilon"), "an invalid regex is plain text")


@test
def search_wraps_and_star():
    with Ctx() as k:
        s = k.keys("G/alpha<ret>")
        eq((cur(s)[0], s["message"]), (1, "search wrapped"), "wraps")
        s = k.keys("gg0*")
        eq(seltext(s), "alpha", "* searches the word under the cursor")


# ── Commands, files and buffers ────────────────────────────────────


@test
def command_write_and_reopen():
    c = Ctx()
    with c as k:
        k.keys("wd")
        s = k.keys(":w<ret>")
        eq(s["dirty"], False, ":w clears dirty")
        assert s["message"].startswith("written t.txt"), s["message"]
        eq(open(c.path("t.txt")).read().split("\n")[0], "beta gamma", "file on disk")
        k.call("close")
        s = k.call("open", path="t.txt")
        eq(k.line(1), "beta gamma", "reopened")
        k.keys("wd")
        k.call("command", command="w copy.txt")
        eq(open(c.path("copy.txt")).read().split("\n")[0], "gamma", ":w path")
        eq(k.state()["file"], "copy.txt", ":w path renames the buffer")


@test
def command_quit_rules():
    with Ctx() as k:
        k.keys("xd")
        s = k.keys(":q<ret>")
        eq((s["quit"], s["error"]), (False, True), ":q refuses with unsaved changes")
        s = k.keys(":q!<ret>")
        eq(s["quit"], True, ":q!")
    c = Ctx()
    with c as k:
        k.keys("xd")
        s = k.keys(":wq<ret>")
        eq(s["quit"], True, ":wq")
        eq(open(c.path("t.txt")).read().split("\n")[0], "  delta (epsilon [zeta] eta) theta", "written")
    with Ctx() as k:
        eq(k.keys(":q<ret>")["quit"], True, ":q when clean")


@test
def command_edit_new_file_and_buffers():
    c = Ctx()
    with c as k:
        s = k.keys(":e long.txt:20<ret>")
        eq((s["file"], cur(s)), ("long.txt", (20, 1)), ":e path:line")
        s = k.keys(":e brand/new.txt<ret>")
        eq((s["file"], s["newFile"], s["lineCount"]), ("brand/new.txt", True, 1), "new file")
        k.keys("ihello<esc>:w<ret>")
        eq(open(c.path("brand/new.txt")).read(), "hello\n", "new file written with its directory")
        eq(len(k.state()["buffers"]), 3, "three buffers")
        eq(k.keys(":bn<ret>")["file"], "t.txt", ":bn wraps")
        eq(k.keys(":bp<ret>")["file"], "brand/new.txt", ":bp")
        eq(k.keys(":bp<ret>")["file"], "long.txt", ":bp again")
        eq(k.keys("gn")["file"], "brand/new.txt", "gn")
        s = k.keys(" b")
        eq(s["mode"], "picker", "SPC b")
        eq(s["picker"]["items"], ["t.txt", "long.txt", "brand/new.txt"], "buffer list")
        s = k.keys("long<ret>")
        eq(s["file"], "long.txt", "pick a buffer")
        s = k.keys(":20<ret>")
        eq(cur(s), (20, 1), ":<number>")


@test
def command_sd():
    with Ctx() as k:
        k.keys(":sd a A<ret>")
        eq(k.line(1), "AlphA betA gAmmA", ":sd on the whole buffer")
        eq(k.line(2), "  deltA (epsilon [zetA] etA) thetA", "every line")
        k.keys("u")
        k.keys("x:sd '(\\w+) (\\w+)' '$2 $1'<ret>")
        eq(k.lines()[:2], ["beta alpha gamma", "  delta (epsilon [zeta] eta) theta"], ":sd on the selection only, with a regex")


@test
def command_user_commands():
    with Ctx() as k:
        k.keys("x:upper<ret>")
        eq(k.lines()[:2], ["ALPHA BETA GAMMA", "  delta (epsilon [zeta] eta) theta"], "replace protocol")
        s = k.keys(":wc<ret>")
        eq(s["message"], "7 lines", "message protocol")
        s = k.keys(":jump<ret>")
        eq((s["file"], cur(s)), ("long.txt", (5, 1)), "open protocol")
        s = k.keys(":choose<ret>")
        eq((s["mode"], s["picker"]["items"]), ("picker", ["long.txt:3", "t.txt:2"]), "pick protocol")
        s = k.keys("<C-n><ret>")
        eq((s["file"], cur(s)), ("t.txt", (2, 1)), "picking opens path:line")
        s = k.keys("^:env x<ret>")
        eq(s["message"], "t.txt 2 3 x delta", "env vars")
        s = k.keys(" x")
        eq(s["message"], "7 lines", "a [keys.normal] binding runs a command")


@test
def command_unknown_and_errors():
    with Ctx() as k:
        s = k.keys(":frobnicate<ret>")
        eq((s["error"], s["message"]), (True, "unknown command: frobnicate"), "unknown")
        s = k.keys(":fails<ret>")
        eq(s["error"], True, "a failing command is an error")
        assert "boom" in s["message"], s["message"]


# ── Space menu, pickers and tree ───────────────────────────────────


@test
def space_file_picker():
    with Ctx() as k:
        s = k.keys(" f")
        eq(s["mode"], "picker", "SPC f")
        items = s["picker"]["items"]
        assert "long.txt" in items and "sub/deep.txt" in items and "t.txt" in items, items
        assert "ignored.txt" not in items, "fd respects .gitignore"
        s = k.keys("deep")
        eq(s["picker"]["items"], ["sub/deep.txt"], "filter")
        s = k.keys("<ret>")
        eq((s["mode"], s["file"]), ("normal", "sub/deep.txt"), "Enter opens")
        s = k.keys(" F")
        eq(s["picker"]["items"], ["sub/deep.txt", "sub/other.txt"], "SPC F lists the file's directory")
        s = k.keys("<esc>")
        eq((s["mode"], s["picker"]), ("normal", None), "Esc closes")


@test
def picker_navigation():
    with Ctx() as k:
        s = k.keys(" f")
        n = s["picker"]["count"]
        eq(k.keys("<C-n>")["picker"]["index"], 1, "C-n")
        eq(k.keys("<down>")["picker"]["index"], 2, "down")
        eq(k.keys("<C-p>")["picker"]["index"], 1, "C-p")
        eq(k.keys("<up><up>")["picker"]["index"], n - 1, "up wraps")
        s = k.keys("sub txt")
        eq(s["picker"]["items"], ["sub/deep.txt", "sub/other.txt"], "words filter")
        s = k.keys("<bs><bs><bs><bs>")
        eq(s["picker"]["filter"], "sub", "backspace")
        scr = k.screen()["text"]
        assert "files" in scr and "> sub" in scr, scr


@test
def space_grep():
    with Ctx() as k:
        s = k.keys(" /")
        eq(s["mode"], "grep", "SPC / prompts")
        s = k.keys("zeta<ret>")
        eq(s["mode"], "picker", "grep results")
        assert s["picker"]["items"] == ["t.txt:2:19:  delta (epsilon [zeta] eta) theta"], s["picker"]["items"]
        s = k.keys("<ret>")
        eq((s["file"], cur(s)), ("t.txt", (2, 19)), "Enter goes to the match")
        s = k.keys(" /no-such-text-anywhere<ret>")
        eq((s["mode"], s["error"]), ("normal", True), "no matches")


@test
def space_help_and_save():
    c = Ctx()
    with c as k:
        s = k.keys(" ?")
        eq(s["mode"], "picker", "SPC ?")
        s = k.keys("space f")
        assert any("pick a file" in i for i in s["picker"]["items"]), s["picker"]["items"]
        k.keys("<esc>")
        k.keys("wd w")
        eq(k.state()["dirty"], False, "SPC w saves")
        eq(open(c.path("t.txt")).read().split("\n")[0], "beta gamma", "on disk")
        s = k.keys(" ?upper tr<ret>")
        eq(k.line(1), "BETA GAMMA", "SPC ? runs the chosen entry")


@test
def space_clipboard():
    c = Ctx(env={"KITE_CLIPBOARD_COPY": "cat > clip.out", "KITE_CLIPBOARD_PASTE": "printf pasted"})
    with c as k:
        s = k.keys("e y")
        eq(s["message"], "copied to the clipboard", "SPC y")
        eq(open(c.path("clip.out")).read(), "alpha", "clipboard content")
        k.keys(" p")
        eq(k.line(1), "alphapasted beta gamma", "SPC p")


@test
def space_tree():
    with Ctx() as k:
        s = k.keys(" e")
        t = s["tree"]
        eq((t["visible"], t["focused"], s["mode"]), (True, True, "tree"), "SPC e")
        assert "sub/" in t["rows"] and "t.txt" in t["rows"], t["rows"]
        assert "ignored.txt" not in t["rows"], ".gitignore respected"
        eq(t["rows"][0], "sub/", "directories first")
        s = k.keys("l")
        assert "  deep.txt" in s["tree"]["rows"], s["tree"]["rows"]
        s = k.keys("jl")
        eq((s["file"], s["tree"]["focused"], s["tree"]["visible"]), ("sub/deep.txt", False, True), "l opens a file")
        s = k.keys(" e")
        eq(s["tree"]["focused"], True, "SPC e focuses again")
        s = k.keys("h")
        eq(s["tree"]["current"], "sub", "h goes to the parent")
        s = k.keys("h")
        assert "  deep.txt" not in s["tree"]["rows"], "h collapses"
        s = k.keys("<ret>")
        assert "  deep.txt" in s["tree"]["rows"], "Enter expands"
        scr = k.screen(rows=10, cols=80)["lines"]
        assert scr[0].startswith(" ▾ sub/"), scr[0]
        assert "│" in scr[0], scr[0]
        s = k.keys("q")
        eq((s["tree"]["visible"], s["mode"]), (False, "normal"), "q closes")


# ── Screen ─────────────────────────────────────────────────────────


@test
def screen_layout():
    with Ctx(size="10x50") as k:
        k.keys("j")
        scr = k.screen()
        lines = scr["lines"]
        eq(len(lines), 10, "rows")
        assert all(len(line) == 50 for line in lines), [len(x) for x in lines]
        eq(lines[0], "  1 alpha beta gamma".ljust(50), "relative number above")
        eq(lines[1][:8], "  2   de", "current line shows its own number")
        eq(lines[2][:4], "  1 ", "relative below")
        assert lines[8].startswith(" NOR  t.txt "), lines[8]
        assert lines[8].rstrip().endswith("2:1"), lines[8]
        eq(scr["cursor"], {"row": 2, "col": 5, "shape": "block"}, "cursor on the text")
        k.keys("i")
        scr = k.screen()
        eq(scr["cursor"]["shape"], "underline", "insert cursor")
        assert scr["lines"][8].startswith(" INS "), scr["lines"][8]
        k.keys("<esc>:w")
        scr = k.screen()
        eq(scr["lines"][9].rstrip(), ":w", "command line")
        eq(scr["cursor"], {"row": 10, "col": 3, "shape": "block"}, "cursor in the command line")
        k.keys("<esc>wd")
        assert "[+]" in k.screen()["lines"][8], "dirty mark"
        s = k.keys("g")
        assert k.screen()["lines"][8].rstrip().split()[-2] == "g", k.screen()["lines"][8]


@test
def screen_scrolls_and_resizes():
    with Ctx(files=("long.txt",), size="10x40") as k:
        k.keys("50gg" if False else ":50<ret>")
        scr = k.screen()
        nums = [line[:4].strip() for line in scr["lines"][:8]]
        assert "50" in nums, nums
        big = k.screen(rows=30, cols=100)
        eq((len(big["lines"]), len(big["lines"][0])), (30, 100), "resized")
        eq(k.state()["cursor"]["line"], 50, "cursor kept")


@test
def screen_selection_and_tabs():
    with Ctx(files=("tabs.txt",), size="6x30") as k:
        scr = k.screen()
        eq(scr["lines"][0], "  1 a   b".ljust(30), "tab expands to 4")
        k.keys("ll")
        eq(k.screen()["cursor"]["col"], 9, "cursor after a tab")
        assert "·" in scr["lines"][1], "control characters are shown as a dot"


@test
def startup_without_config():
    c = Ctx(config=False)
    with c as k:
        s = k.state()
        eq((s["file"], s["error"]), ("t.txt", False), "no config needed")
        eq(k.keys(" w")["dirty"], False, "defaults work")


@test
def startup_bad_config_warns():
    c = Ctx(config=False)
    c.k.close()
    with open(c.path("bad.toml"), "w") as f:
        f.write("[editor]\ntab-width = 'wide'\n")
    c.k = Kite(BINARY, c.dir, files=["t.txt"], config=c.path("bad.toml"))
    with c as k:
        s = k.state()
        eq(s["error"], True, "warning shown")
        assert "tab-width" in s["message"], s["message"]


@test
def startup_scratch_buffer():
    c = Ctx(files=())
    with c as k:
        s = k.state()
        eq(s["file"], "", "scratch")
        k.keys("ihi<esc>")
        s = k.keys(":w<ret>")
        eq(s["error"], True, ":w needs a name")
        s = k.keys(":w named.txt<ret>")
        eq((s["file"], s["dirty"]), ("named.txt", False), ":w names it")
        eq(open(c.path("named.txt")).read(), "hi\n", "written")


@test
def insert_mode_binding():
    c = Ctx()
    with c as k:
        s = k.keys("ihi<C-s>")
        eq((s["mode"], s["dirty"]), ("insert", False), "[keys.insert] C-s runs :w and stays in insert")
        eq(open(c.path("t.txt")).read().split("\n")[0], "hialpha beta gamma", "written")


@test
def example_config_loads_clean():
    c = Ctx(config=False)
    c.k.close()
    root = os.path.dirname(os.path.dirname(HERE))
    c.k = Kite(BINARY, c.dir, files=["t.txt"], config=os.path.join(root, "kite.toml.example"))
    with c as k:
        s = k.state()
        eq((s["error"], s["message"]), (False, "t.txt (7 lines)"), "kite.toml.example has no warnings")
        eq(k.keys(":upper<ret>")["message"], "upper: replaced", "its commands work")


@test
def script_pipe_without_handshake():
    d = tempfile.mkdtemp(prefix="kite-pipe-")
    try:
        with open(os.path.join(d, "notes.txt"), "w") as f:
            f.write("one\ntwo\n")
        req = '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"keys","arguments":{"keys":"xd:w<ret>"}}}'
        env = dict(os.environ, HOME=d, XDG_CONFIG_HOME=os.path.join(d, "x"))
        env.pop("KITE_CONFIG", None)
        t0 = time.time()
        out = subprocess.run(["sh", "-c", f"printf '%s\\n' '{req}' | {BINARY} mcp notes.txt"], cwd=d, env=env,
                             capture_output=True, text=True, timeout=20)
        eq(out.returncode, 0, "exit code")
        assert time.time() - t0 < 5, "exits soon after stdin closes"
        assert '"dirty":false' in out.stdout, out.stdout[:300]
        eq(open(os.path.join(d, "notes.txt")).read(), "two\n", "edited and written")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ── Round 3: paths with spaces, Ctrl-C, counts, polish ─────────────


def tool_error(k, name, **arguments):
    r = k.request("tools/call", {"name": name, "arguments": arguments})["result"]
    assert r.get("isError"), f"{name} should fail: {r}"
    return r["content"][0]["text"]


@test
def open_path_with_spaces():
    c = Ctx()
    os.makedirs(c.path("dir with space"))
    with open(c.path("dir with space/my file.txt"), "w") as f:
        f.write("spaced one\nspaced two\n")
    with c as k:
        s = k.call("open", path="dir with space/my file.txt")
        eq((s["file"], s["error"]), ("dir with space/my file.txt", False), "open takes the path as given")
        eq(k.lines()[:2], ["spaced one", "spaced two"], "the file's text")
        s = k.call("open", path="dir with space/my file.txt:2")
        eq(cur(s), (2, 1), "path:line works with spaces")
        k.keys("<esc>i")
        s = k.call("open", path="t.txt")
        eq((s["file"], s["mode"]), ("t.txt", "normal"), "open from Insert mode")


@test
def colon_paths_with_spaces():
    c = Ctx()
    with c as k:
        s = k.keys(":w new spaced.txt<ret>")
        eq(s["error"], True, "unquoted spaces are refused")
        assert "too many file names" in s["message"], s["message"]
        assert not os.path.exists(c.path("new")), "never writes `new`"
        s = k.keys(':w "new spaced.txt"<ret>')
        eq((s["file"], s["error"]), ("new spaced.txt", False), ':w "quoted"')
        assert os.path.exists(c.path("new spaced.txt")), "written"
        s = k.keys(r":w other\ spaced.txt<ret>")
        eq(s["file"], "other spaced.txt", ":w with backslash-escaped spaces")
        s = k.keys(":e 'new spaced.txt'<ret>")
        eq(s["file"], "new spaced.txt", ":e 'single quoted'")
        s = k.keys(":e a b<ret>")
        eq(s["error"], True, ":e a b is refused")
        s = k.call("command", command=r"o other\ spaced.txt")
        eq(s["file"], "other spaced.txt", ":o with an escaped space")


@test
def ctrl_c_never_quits():
    c = Ctx()
    with c as k:
        s = k.keys("ihello<C-c>")
        eq((s["mode"], s["quit"]), ("normal", False), "C-c in Insert leaves Insert")
        eq(k.lines()[0], "helloalpha beta gamma", "the text stays")
        s = k.keys("<C-c>")
        eq((s["quit"], s["dirty"]), (False, True), "C-c in Normal never quits")
        eq(k.lines()[0], "# helloalpha beta gamma", "it toggles the line comment (# for .txt)")
        k.keys("<C-c>")
        eq(k.lines()[0], "helloalpha beta gamma", "and back")
        s = k.keys(":q<ret>")
        eq(s["quit"], False, ":q refuses with unsaved changes")
        s = k.keys(":qa<ret>")
        eq(s["quit"], False, ":qa refuses with unsaved changes")
        s = k.keys(":qa!<ret>")
        eq(s["quit"], True, ":qa! quits")


@test
def comment_tokens_by_language():
    c = Ctx()
    with open(c.path("m.go"), "w") as f:
        f.write("package main\n\nfunc main() {\n\tx := 1\n\ty := 2\n}\n")
    with open(c.path("k2.toml"), "w") as f:
        f.write('[languages.go]\ncomment = "#"\n')
    with c as k:
        k.call("open", path="m.go")
        k.keys(":4<ret>xxgc")
        eq(k.lines()[3:5], ["\t// x := 1", "\t// y := 2"], "gc on two Go lines")
        k.keys("gc")
        eq(k.lines()[3:5], ["\tx := 1", "\ty := 2"], "gc again uncomments")
        k.keys("<esc>gggcc")
        eq(k.lines()[0], "// package main", "gcc on the first line")
        k.close()
        c.k = k = Kite(BINARY, c.dir, files=["m.go"], config=c.path("k2.toml"))
        k.keys("<C-c>")
        eq(k.lines()[0], "# package main", "[languages.go] comment overrides")


@test
def counts():
    with Ctx() as k:
        s = k.keys("3j")
        eq(cur(s), (4, 1), "3j")
        s = k.keys("3")
        eq((s["count"], s["pending"]), (3, ""), "the count waits")
        assert " 3 " in k.screen()["lines"][-2], k.screen()["lines"][-2]
        s = k.keys("<esc>")
        eq(s["count"], 0, "Esc clears it")
        s = k.keys("5G")
        eq(cur(s), (5, 1), "5G")
        s = k.keys("2gg")
        eq(cur(s), (2, 1), "2gg")
        s = k.keys("gg2x")
        eq(sel(s), ((1, 1), (2, len(k.lines()[1]) + 1)), "2x selects two lines")
        s = k.keys(";gg2w")
        eq(seltext(s), "alpha beta ", "2w selects two words")
        k.keys("d")
        eq(k.lines()[0], "gamma", "then d deletes them")
        k.keys("u2>")
        eq(k.lines()[0], "    alpha beta gamma", "2> indents twice (2 spaces each in t.txt)")


@test
def type_inserts_exactly():
    with Ctx() as k:
        s = k.call("type", text="if x:\n\tpass\n  end")
        eq(k.lines()[:3], ["if x:", "\tpass", "  endalpha beta gamma"], "no auto-indent, a tab stays a tab")
        eq(s["mode"], "normal", "type from Normal returns to Normal")
        k.keys("j0A<ret>z<esc>")
        line = k.lines()[4]
        eq(line, "  z", "typed Enter in Insert mode still keeps the indent")


@test
def diagnostics_for_a_file_not_open():
    with Ctx() as k:
        msg = tool_error(k, "diagnostics", path="long.txt")
        assert "open" in msg and "long.txt" in msg, msg
        r = k.call("diagnostics", path="t.txt")
        eq(r["file"], "t.txt", "an open file works")
        r = k.call("diagnostics", path="./t.txt")
        eq(r["file"], "t.txt", "./ is the same file")


@test
def unknown_tool_is_invalid_params():
    with Ctx() as k:
        r = k.request("tools/call", {"name": "nope", "arguments": {}})
        eq(r["error"]["code"], -32602, "invalid params")
        assert "nope" in r["error"]["message"], r


@test
def all_config_warnings():
    c = Ctx(config=False)
    c.k.close()
    with open(c.path("bad.toml"), "w") as f:
        f.write("[editor]\ntab-width = 'wide'\n[nope]\n[languages.go]\ncomment = 'a b c'\n")
    c.k = Kite(BINARY, c.dir, files=["t.txt"], config=c.path("bad.toml"))
    with c as k:
        s = k.state()
        eq(len(s["warnings"]), 3, "state has every warning")
        assert "(+2 more: :messages)" in s["message"], s["message"]
        s = k.keys(":messages<ret>")
        eq(s["picker"]["total"], 3, ":messages lists them all")


@test
def config_search_order_xdg_first():
    c = Ctx(config=False)
    c.k.close()
    os.makedirs(c.path("xdg/kite"))
    os.makedirs(c.path(".config/kite"))
    with open(c.path("xdg/kite/kite.toml"), "w") as f:
        f.write("[nope-xdg]\n")
    with open(c.path(".config/kite/kite.toml"), "w") as f:
        f.write("[nope-home]\n")
    c.k = Kite(BINARY, c.dir, files=["t.txt"], env={"XDG_CONFIG_HOME": c.path("xdg")})
    with c as k:
        assert "nope-xdg" in k.state()["message"], k.state()["message"]
        k.close()
        os.remove(c.path("xdg/kite/kite.toml"))
        c.k = k = Kite(BINARY, c.dir, files=["t.txt"], env={"XDG_CONFIG_HOME": c.path("xdg")})
        assert "nope-home" in k.state()["message"], k.state()["message"]


@test
def binary_file_read_only_and_saved_byte_for_byte():
    c = Ctx()
    data = bytes([0x7F, 0x45, 0x4C, 0x46, 0, 1, 2, 0xFF, 0xFE, 0x0A, 0x80, 0x00, 0x0A]) + b"tail"
    with open(c.path("b.bin"), "wb") as f:
        f.write(data)
    with c as k:
        s = k.call("open", path="b.bin")
        eq(s["error"], True, "a warning")
        assert "binary" in s["message"], s["message"]
        s = k.keys("xd")
        eq(s["dirty"], False, "edits are refused")
        assert "read-only" in s["message"], s["message"]
        k.keys(":w copy.bin<ret>")
        eq(open(c.path("copy.bin"), "rb").read(), data, "saving keeps every byte")


@test
def wide_characters_take_two_cells():
    c = Ctx()
    with open(c.path("w.txt"), "w") as f:
        f.write("中文ab😀c\n")
    with c as k:
        k.call("open", path="w.txt")
        scr = k.screen(rows=6, cols=30)
        s = k.keys("4l")
        scr = k.screen()
        eq(scr["cursor"]["col"], 4 + 2 + 2 + 1 + 1 + 1, "cursor after 中文ab: 4 gutter + 2 + 2 + 1 + 1, from 1")
        s = k.keys("l")
        eq(k.screen()["cursor"]["col"], 4 + 6 + 1 + 2, "the emoji is two cells too")
        row = k.screen()["lines"][0]
        width = sum(2 if (0x4E00 <= ord(ch) <= 0x9FFF or ord(ch) >= 0x1F300) else 1 for ch in row)
        eq(width, 30, "the row is exactly the screen width")


# ── Last line and end of file ──────────────────────────────────────


def eof_ctx(text, config=None):
    """A Ctx with e.txt holding `text` (and kite.toml text `config`)."""
    c = Ctx(config=False)
    c.k.close()
    with open(c.path("e.txt"), "w") as f:
        f.write(text)
    cfg = None
    if config is not None:
        cfg = c.path("eof.toml")
        with open(cfg, "w") as f:
            f.write(config)
    c.k = Kite(BINARY, c.dir, files=["e.txt"], config=cfg)
    return c


def written(c, keys="<esc>:w<ret>"):
    c.k.keys(keys)
    with open(c.path("e.txt")) as f:
        return f.read()


@test
def eof_change_last_line_keeps_the_text():
    c = eof_ctx("a foo\nb foo\n")
    with c as k:
        s = k.keys("Gxcnew")
        eq((s["mode"], cur(s)), ("insert", (2, 4)), "Insert after the typed text")
        eq(k.text(), "a foo\nnew\n", "the typed text is in the buffer")
        eq(written(c), "a foo\nnew\n", ":w writes the changed last line")
    for text, want in [("a foo\nb foo", "a foo\nnew"), ("a foo\n", "new\n"), ("a foo", "new"),
                       ("a foo\n\n", "a foo\nnew\n")]:
        c = eof_ctx(text)
        with c as k:
            eq(written(c, "Gxcnew<esc>:w<ret>"), want, f"c on the last line of {text!r}")
    c = eof_ctx("a foo\nb foo\n")
    with c as k:
        eq(written(c, "%cnew<esc>:w<ret>"), "new\n", "c on the whole buffer")


@test
def eof_replace_adds_no_line():
    cases = [
        ("a foo\nb foo\n", "Gx", "sd foo baz", "a foo\nb baz\n"),
        ("a foo\nb foo\n", "%", "sd foo baz", "a baz\nb baz\n"),
        ("a foo\nb foo\n", "ggx", "sd foo baz", "a baz\nb foo\n"),
        ("a foo\nb foo", "Gx", "sd foo baz", "a foo\nb baz"),
        ("a foo\nb foo", "%", "sd foo baz", "a baz\nb baz"),
        ("a foo\n", "x", "sd foo baz", "a baz\n"),
        ("a foo", "x", "sd foo baz", "a baz"),
        ("a foo\nb foo\n", "%", "upper", "A FOO\nB FOO\n"),
        ("a foo\nb foo\n", "Gx", "upper", "a foo\nB FOO\n"),
        ("a foo\nb foo", "%", "upper", "A FOO\nB FOO"),
    ]
    for text, sel_keys, command, want in cases:
        c = eof_ctx(text, config="[commands]\nupper = 'echo replace; tr a-z A-Z'\n")
        with c as k:
            k.keys(sel_keys)
            s = k.call("command", command=command)
            assert s["message"].endswith("replaced"), s["message"]
            eq(k.text(), want, f"{command} on {sel_keys} of {text!r}: buffer")
            eq(written(c), want, f"{command} on {sel_keys} of {text!r}: file")


@test
def eof_case_and_other_edits():
    cases = [
        ("a foo\nb foo\n", "%~", "A FOO\nB FOO\n"),
        ("a foo\nb foo\n", "Gx~", "a foo\nB FOO\n"),
        ("a foo\nb foo", "%~", "A FOO\nB FOO"),
        ("a foo\nb foo\n", "Gxr<ret>", "a foo\n\n"),
        ("a foo\nb foo\n", "Gxms(", "a foo\n(b foo)\n"),
        ("a foo\nb foo\n", "Gxd", "a foo\n"),
        ("a foo\nb foo\n", "GxyGp", "a foo\nb foo\nb foo\n"),
        ("a foo\nb foo\n", "%J", "a foo b foo\n"),
        ("a foo\nb foo\n", "Gx>", "a foo\n    b foo\n"),
        ("a foo\nb foo\n", "Gxcnew<esc>u", "a foo\nb foo\n"),
    ]
    for text, keys, want in cases:
        c = eof_ctx(text)
        with c as k:
            eq(written(c, keys + "<esc>:w<ret>"), want, f"{keys} on {text!r}")


# ── MCP quit, Insert-mode sequences ────────────────────────────────


@test
def mcp_quit_points_at_close():
    with Ctx() as k:
        for cmd in [":q<ret>", ":x<ret>"]:
            s = k.keys(cmd)
            assert "close tool" in s["message"], (cmd, s["message"])
            eq(s["error"], False, f"{cmd}: not an error")
        k.keys("xd")
        s = k.keys(":q!<ret>")
        assert "close tool" in s["message"], s["message"]
    c = Ctx()
    with c as k:
        k.keys("xd")
        s = k.keys(":wq<ret>")
        assert s["message"].startswith("written t.txt") and "close tool" in s["message"], s["message"]
        eq(open(c.path("t.txt")).read().split("\n")[0], "  delta (epsilon [zeta] eta) theta", ":wq writes")
        eq(k.keys("ix<esc>")["mode"], "normal", "the session goes on")


@test
def insert_sequence_jk():
    cfg = '[keys.insert]\n"j k" = "normal_mode"\n'
    c = eof_ctx("abc\n", config=cfg)
    with c as k:
        s = k.keys("ijk")
        eq((s["mode"], k.text()), ("normal", "abc\n"), "j k leaves Insert and types nothing")
        s = k.keys("ij")
        eq(s["mode"], "insert", "a lone j stays in Insert")
        eq(k.text(), "jabc\n", "the timeout types the lone j")
        s = k.keys("xjjk")
        eq((s["mode"], k.text()), ("normal", "jxjabc\n"), "j j k types one j")
        eq(k.keys("ij<esc>")["mode"], "normal", "Esc after j")
        eq(k.text(), "jxjjabc\n", "and the j is typed")
        s = k.call("type", text="jk")
        eq((s["mode"], k.text()), ("normal", "jxjkjjabc\n"), "the type tool inserts text exactly")


@test
def repeat_typed_text():
    cfg = '[keys.insert]\n"j k" = "normal_mode"\n'
    with eof_ctx("abc\n") as k:
        k.keys("ijk<esc>.")
        want = k.text()
    with eof_ctx("abc\n", config=cfg) as k:
        k.call("type", text="jk")
        s = k.keys(".")
        eq((s["mode"], k.text()), ("normal", want), ". repeats typed jk as text")
    with eof_ctx("abc\n") as k:
        k.keys("ix<ret>y<esc>.")
        want = k.text()
    with eof_ctx("abc\n") as k:
        k.call("type", text="x\ny")
        s = k.keys(".")
        eq((s["mode"], k.text()), ("normal", want), ". repeats typed text with a newline")


# ── Round 5: first file, limits, key names, commands ──────────────


@test
def first_file_on_the_command_line_is_current():
    for _ in range(3):
        with Ctx(files=("t.txt", "long.txt", "tabs.txt")) as k:
            s = k.state()
            eq(s["file"], "t.txt", "the first file is the current buffer")
            eq([b["file"] for b in s["buffers"]], ["t.txt", "long.txt", "tabs.txt"], "buffers in command-line order")


@test
def screen_size_is_capped():
    with Ctx() as k:
        msg = tool_error(k, "screen", rows=5000, cols=80)
        assert "at most 1000" in msg, msg
        msg = tool_error(k, "screen", rows=24, cols=1001)
        assert "at most 1000" in msg, msg
        eq(len(k.screen(rows=1000, cols=1000)["lines"]), 1000, "1000 rows is allowed")


@test
def unknown_key_names_are_errors():
    with Ctx() as k:
        msg = tool_error(k, "keys", keys="i<nosuchkey>")
        assert "unknown key" in msg and "<nosuchkey>" in msg, msg
        eq(k.line(1), "alpha beta gamma", "nothing was typed")
        eq(k.state()["mode"], "normal", "and no key of the call ran")
        s = k.keys("ix<C-[>")
        eq((s["mode"], k.line(1)), ("normal", "xalpha beta gamma"), "<C-[> is Esc")
        k.keys("<S-Tab>")
        eq(k.keys("<lt>")["mode"], "normal", "<S-Tab> and <lt> are keys")


@test
def write_all_list_and_quit_all():
    with Ctx(files=("t.txt", "long.txt")) as k:
        k.keys("ione <esc>:bn<ret>itwo <esc>")
        s = k.keys(":wa<ret>")
        eq([b["dirty"] for b in s["buffers"]], [False, False], ":wa writes every buffer")
        s = k.keys(":ls<ret>")
        assert "t.txt" in s["message"] and "long.txt" in s["message"], s["message"]
        assert s["message"].startswith("1 t.txt") or "1 t.txt" in s["message"], s["message"]
        k.keys("ithree <esc>")
        s = k.keys(":wqa<ret>")
        assert "kite mcp keeps running" in s["message"], s["message"]
        eq([b["dirty"] for b in s["buffers"]], [False, False], ":wqa writes every buffer")
        k.keys("ifour <esc>")
        s = k.keys(":xa<ret>")
        eq([b["dirty"] for b in s["buffers"]], [False, False], ":xa writes every buffer")


@test
def one_line_is_singular():
    c = Ctx(files=())
    with open(c.path("one.txt"), "w") as f:
        f.write("only\n")
    with c as k:
        s = k.call("open", path="one.txt")
        assert s["message"].endswith("one.txt (1 line)"), s["message"]
        s = k.keys(":w<ret>")
        assert "1 line" in s["message"] and "1 lines" not in s["message"], s["message"]


@test
def sd_with_no_match_changes_nothing():
    with Ctx() as k:
        s = k.keys(":sd nosuchword other<ret>")
        eq((s["message"], s["dirty"]), ("sd: no match", False), "no match, the buffer stays clean")
        k.keys(":upper<ret>")
        k.keys(":w<ret>")
        s = k.keys(":upper<ret>")
        eq((s["message"], s["dirty"]), ("upper: no change", False), "a command whose output is its input changes nothing")


@test
def clean_buffer_reloads_when_the_file_changes():
    c = Ctx(files=("t.txt",))
    with c as k:
        k.state()
        with open(c.path("t.txt"), "w") as f:
            f.write("new text\n")
        time.sleep(0.05)
        s = k.state()
        eq((k.text(), s["dirty"], s["diskChanged"]), ("new text\n", False, False), "a clean buffer follows the file")
        assert "reloaded" in s["message"], s["message"]
        k.keys("ix<esc>")
        with open(c.path("t.txt"), "w") as f:
            f.write("newer\n")
        s = k.state()
        eq((k.text(), s["diskChanged"]), ("xnew text\n", True), "a dirty buffer keeps its text and the warning")

def main():
    global BINARY
    BINARY = os.path.abspath(sys.argv[1])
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
