"""End-to-end tests through `kite mcp` for pick lines from tools, counts on
waiting keys, command-line history and completion, Vim operators, soft wrap,
auto-pairs, block selection, the references preview, large counts and
Esc + : in one read.

Usage: python3 -I tests/e2e/test_editing.py <kite-binary> [test names...]
Every test starts a fresh `kite mcp` in a fresh directory.
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_kite  # noqa: E402
from kite_mcp import Kite  # noqa: E402
from test_kite import cur, eq, seltext  # noqa: E402

TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


class Dir:
    """A temp directory with files and a kite.toml, and a kite mcp in it."""

    def __init__(self, files, config="", open_=None, size="24x80", cache=None):
        self.dir = tempfile.mkdtemp(prefix="kite-ed-")
        subprocess.run(["git", "init", "-q", self.dir], check=True)
        for name, data in files.items():
            self.put(name, data)
        with open(os.path.join(self.dir, "kite.toml"), "w") as f:
            f.write(config)
        self.cache = cache or tempfile.mkdtemp(prefix="kite-cache-")
        self.size = size
        self.open_ = open_
        self.k = self.start()

    def start(self):
        k = Kite(test_kite.BINARY, self.dir, files=[self.open_] if self.open_ else [],
                 config=os.path.join(self.dir, "kite.toml"),
                 env={"XDG_CACHE_HOME": self.cache}, size=self.size)
        return k

    def put(self, name, data):
        full = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", newline="") as f:
            f.write(data)

    def __enter__(self):
        return self.k

    def __exit__(self, *exc):
        self.k.close()
        shutil.rmtree(self.dir, ignore_errors=True)


def one(text, name="p.txt", config="", size="24x80"):
    return Dir({name: text}, config=config, open_=name, size=size)


# ── 1. Pick lines from rg, grep and fd ─────────────────────────────

PICK_CONFIG = r"""
[commands]
todo = 'echo pick; rg --vimgrep TODO .'
vg = 'echo pick; rg --vimgrep TODO a.txt'
rgn = 'echo pick; rg -n --with-filename TODO a.txt'
grn = 'echo pick; grep -Hn TODO a.txt'
fdp = 'echo pick; fd --type f b.txt'
colon = 'echo pick; rg --vimgrep -F "NOTE" "w:1:x.txt"'
coltext = 'printf "pick\na.txt:2:3:x: y: z\n"'
whole = 'printf "pick\nc.txt:2\n"'
"""


@test
def pick_lines_from_rg_grep_and_fd_open_the_file_there():
    files = {
        "a.txt": "one\nx TODO one\n",
        "b.txt": "bee\n",
        "w:1:x.txt": "aaa\nNOTE: b: c\n",
        "c.txt:2": "the whole name\n",
        "c.txt": "c1\nc2\n",
    }
    d = Dir(files, config=PICK_CONFIG)
    with d as k:
        s = k.keys(":todo<ret>")
        eq(s["mode"], "picker", "the todo command opens a picker")
        s = k.keys("TODO one<ret>")
        eq((s["file"], cur(s)), ("a.txt", (2, 3)), "rg --vimgrep TODO . (documented plugin)")
        s = k.keys(":vg<ret><ret>")
        eq((s["file"], cur(s)), ("a.txt", (2, 3)), "rg --vimgrep: path:line:col:text")
        k.keys("gg")
        s = k.keys(":rgn<ret><ret>")
        eq((s["file"], cur(s)), ("a.txt", (2, 1)), "rg -n: path:line:text")
        k.keys("gg")
        s = k.keys(":grn<ret><ret>")
        eq((s["file"], cur(s)), ("a.txt", (2, 1)), "grep -n: path:line:text")
        s = k.keys(":fdp<ret><ret>")
        eq((s["file"], cur(s)), ("b.txt", (1, 1)), "fd: a bare path")
        s = k.keys(":colon<ret><ret>")
        eq((s["file"], cur(s)), ("w:1:x.txt", (2, 1)), "a name with colons, then line:col:text")
        k.keys(":e a.txt<ret>gg")
        s = k.keys(":coltext<ret><ret>")
        eq((s["file"], cur(s)), ("a.txt", (2, 3)), "text with colons after line:col")
        s = k.keys(":whole<ret><ret>")
        eq((s["file"], k.line(1)), ("c.txt:2", "the whole name"), "a file of the whole name wins")
        names = [b["file"] for b in k.state()["buffers"]]
        assert not any("TODO" in n or n.count(":") > 2 for n in names), names


# ── 2. Counts on keys that wait ────────────────────────────────────


@test
def count_plays_a_macro_n_times():
    with one("a\nb\nc\nd\ne\nf\ng\n") as k:
        k.keys("qaA!<esc>jq")
        eq(k.lines()[:2], ["a!", "b"], "recorded once")
        k.keys("3@a")
        eq(k.lines()[:5], ["a!", "b!", "c!", "d!", "e"], "3@a plays 3 times")
        k.keys("2@@")
        eq(k.lines()[:7], ["a!", "b!", "c!", "d!", "e!", "f!", "g"], "2@@ plays the last macro 2 times")
    with one("x1\ny\nx2\ny\nx3\ny\nx4\n") as k:
        k.keys("qb/x<ret>A?<esc>q")
        eq(k.lines()[2], "x2?", "the macro with a search ran once")
        k.keys("2@b")
        eq(k.lines(), ["x1", "y", "x2?", "y", "x3?", "y", "x4?", ""], "2@b with a search inside")


@test
def counts_reach_registers_replace_and_comments():
    with one("one\ntwo\nthree\nfour\n") as k:
        k.keys('2"ayy')
        k.keys('G"ap')
        eq(k.lines(), ["one", "two", "three", "four", "one", "two", ""], '2"ayy yanks 2 lines into a')
    with one("one\ntwo\nthree\nfour\n") as k:
        k.keys('"a2yyG"ap')
        eq(k.lines(), ["one", "two", "three", "four", "one", "two", ""], '"a2yy too')
    with one("abcdef\n") as k:
        k.keys("3rx")
        eq(k.line(1), "xxxdef", "3rx replaces 3 characters")
    with one("a\nb\nc\nd\n", name="p.sh") as k:
        k.keys("3gcc")
        eq(k.lines(), ["# a", "# b", "# c", "d", ""], "3gcc comments 3 lines")


# ── 3. Command-line history and completion ─────────────────────────


@test
def command_and_search_history():
    d = one("abc\nabd\nxyz\n")
    with d as k:
        k.keys(":set ts=8<ret>")
        k.keys(":noh<ret>")
        k.keys("/ab<ret>")
        s = k.keys(":<up>")
        eq(s["prompt"], "noh", "Up: the last command")
        s = k.keys("<up>")
        eq(s["prompt"], "set ts=8", "Up again: the one before")
        s = k.keys("<down>")
        eq(s["prompt"], "noh", "Down: back")
        s = k.keys("<down>")
        eq(s["prompt"], "", "Down past the newest: the text typed")
        s = k.keys("<esc>:se<C-p>")
        eq(s["prompt"], "set ts=8", "C-p with a prefix: only matching entries")
        s = k.keys("<esc>/<up>")
        eq((s["mode"], s["prompt"]), ("search", "ab"), "search has its own history")
        k.keys("<esc>")
        k.close()
        hist = os.path.join(d.cache, "kite", "history")
        assert os.path.exists(hist), "history file in the cache"
        eq(stat.S_IMODE(os.stat(hist).st_mode), 0o600, "history file mode")
        d.k = d.start()
        k = d.k
        s = k.keys(":<up>")
        eq(s["prompt"], "noh", "history is kept across restarts")
        s = k.keys("<esc>/<C-p>")
        eq(s["prompt"], "ab", "search history across restarts")
        k.keys("<esc>")
        many = "".join(f":echo{i}<ret>" for i in range(320))
        k.keys(many)
        k.close()
        with open(hist) as f:
            n = sum(1 for _ in f)
        assert n <= 400, f"history is bounded, got {n} lines"
        d.k = d.start()


@test
def command_line_tab_completion():
    files = {"p.txt": "x\n", "sub/deep.txt": "d\n", "my notes.txt": "n\n", "sub/other.txt": "o\n"}
    cfg = "[commands]\nupper = 'echo replace; tr a-z A-Z'\nuptime-now = 'uptime'\n"
    d = Dir(files, config=cfg, open_="p.txt")
    with d as k:
        s = k.keys(":lsp-<tab>")
        eq(s["prompt"], "lsp-info", "Tab completes the first command")
        scr = k.screen()
        bottom = scr["lines"][-1] + scr["lines"][-2]
        assert "lsp-info" in bottom and "lsp-restart" in bottom, scr["lines"][-2:]
        s = k.keys("<tab>")
        eq(s["prompt"], "lsp-restart", "Tab again: the next candidate")
        s = k.keys("<S-tab>")
        eq(s["prompt"], "lsp-info", "S-Tab: back")
        s = k.keys("<esc>:e su<tab>")
        eq(s["prompt"], "e sub/", "a directory gets a trailing /")
        s = k.keys("d<tab>")
        eq(s["prompt"], "e sub/deep.txt", "a path in a directory")
        s = k.keys("<esc>:w my<tab>")
        eq(s["prompt"], 'w "my notes.txt"', "a path with a space is quoted")
        s = k.keys("<esc>:set relat<tab>")
        eq(s["prompt"], "set relativenumber", ":set options")
        s = k.keys("<esc>:upp<tab>")
        eq(s["prompt"], "upper", "user [commands] names")
        s = k.keys("<esc>:upt<tab>")
        eq(s["prompt"], "uptime-now", "user commands with a dash")
        k.keys("<esc>")


# ── Vim operators ──────────────────────────────────────────────────


@test
def vim_linewise_operators_dd_yy_cc():
    with one("one\ntwo\nthree\nfour\nfive\n") as k:
        k.keys("dd")
        eq(k.lines(), ["two", "three", "four", "five", ""], "dd deletes the line")
        k.keys("u3dd")
        eq(k.lines(), ["four", "five", ""], "3dd deletes 3 lines")
        k.keys("u")
        k.keys("yyP")
        eq(k.lines(), ["one", "one", "two", "three", "four", "five", ""], "yy then P")
        k.keys("u2yyGp")
        eq(k.lines()[-3:], ["one", "two", ""], "2yy yanks 2 lines")
        k.keys("G")
        k.keys("dd")
        eq(k.lines()[-2:], ["one", ""], "dd on the last line")
    with one("  indented line\nnext\n") as k:
        s = k.keys("ccnew<esc>")
        eq(k.lines(), ["  new", "next", ""], "cc keeps the indent")
        eq(s["mode"], "normal", "back in Normal")
        k.keys("u2ccx<esc>")
        eq(k.lines(), ["  x", ""], "2cc changes 2 lines")


@test
def vim_operator_with_motion():
    with one("one two three\nfour five\nsix\nseven\n") as k:
        k.keys("dw")
        eq(k.line(1), "two three", "dw")
        k.keys("u")
        k.keys("2dw")
        eq(k.line(1), "three", "2dw")
        k.keys("u")
        k.keys("d2w")
        eq(k.line(1), "three", "d2w")
        k.keys("u")
        k.keys("4ld$")
        eq(k.line(1), "one ", "d$")
        k.keys("u0")
        k.keys("dj")
        eq(k.lines(), ["six", "seven", ""], "dj deletes 2 lines")
        k.keys("u")
        k.keys("8ldb")
        eq(k.line(1), "one three", "db is exclusive")
        k.keys("u0")
        k.keys("dte")
        eq(k.line(1), "e two three", "dt")
        k.keys("u0")
        k.keys("dfe")
        eq(k.line(1), " two three", "df")
        k.keys("u0")
        k.keys("dl")
        eq(k.line(1), "ne two three", "dl deletes one character")
        k.keys("u0")
        k.keys("4lciwTWO<esc>")
        eq(k.line(1), "one TWO three", "ciw")
        k.keys("u0")
        k.keys("cwONE<esc>")
        eq(k.line(1), "ONE two three", "cw works like ce")
        k.keys("u0")
        k.keys("dw.")
        eq(k.line(1), "three", ". repeats dw")
        k.keys("uu")
        k.keys("ggjdG")
        eq(k.lines(), ["one two three", ""], "dG")
        k.keys("u")
        k.keys('gg"add"ap')
        eq(k.lines()[:2], ["four five", "one two three"], '"add then "ap')
    with one("alpha beta\ngamma\n") as k:
        k.keys("6ldw")
        eq(k.lines(), ["alpha ", "gamma", ""], "dw on the last word keeps the line break")
    with one("one two three\n") as k:
        k.keys("wd")
        eq(k.line(1), "two three", "w then d: an explicit selection acts at once (Helix)")
        k.keys("u0xd")
        eq(k.text(), "\n", "x then d deletes the line")
    with one("abc\n") as k:
        s = k.keys("d<esc>")
        eq((k.line(1), s["mode"]), ("abc", "normal"), "d then Esc cancels")
        s = k.keys("dp")
        eq(k.line(1), "abc", "d then a key that is not a motion changes nothing")


# ── Soft wrap ──────────────────────────────────────────────────────


@test
def soft_wrap_and_screen_line_moves():
    long = "a" * 30 + " " + "b" * 30 + " " + "c" * 30
    d = one(long + "\nshort\n", size="10x40")
    with d as k:
        rows = k.screen()["lines"]
        assert "short" in rows[1], ("nowrap by default", rows[:4])
        k.keys(":set wrap<ret>")
        rows = k.screen()["lines"]
        assert "short" not in rows[1] and "bbbb" in rows[1], rows[:4]
        assert "short" in rows[3], rows[:4]
        s = k.keys("j")
        eq(s["cursor"]["line"], 1, "j moves by screen line when wrapped")
        assert s["cursor"]["col"] > 30, s["cursor"]
        s = k.keys("k")
        eq(cur(s), (1, 1), "k: back one screen line")
        s = k.keys("gj")
        eq(s["cursor"]["line"], 2, "gj moves by buffer line when wrapped")
        s = k.keys("gk")
        eq(s["cursor"]["line"], 1, "gk moves by buffer line when wrapped")
        k.keys(":set nowrap<ret>gg")
        s = k.keys("j")
        eq(s["cursor"]["line"], 2, "j by buffer line with nowrap")
        s = k.keys("ggk")
        eq(cur(s), (1, 1), "k at top")
    d2 = one(long + "\nshort\n", size="10x40", config="[editor]\nwrap = true\n")
    with d2 as k:
        rows = k.screen()["lines"]
        assert any("bbbb" in r for r in rows[1:3]), rows[:4]


# ── Auto-pairs ─────────────────────────────────────────────────────


@test
def auto_pairs_in_insert_mode():
    with one("\n") as k:
        k.keys("ifoo(<esc>")
        eq(k.line(1), "foo()", "( adds )")
        k.keys('cc"x"<esc>')
        eq(k.line(1), '"x"', 'a typed closer quote steps over')
        k.keys("cc[1]<esc>")
        eq(k.line(1), "[1]", "typed ] steps over")
        k.keys("cc{<bs>x<esc>")
        eq(k.line(1), "x", "Backspace removes an empty pair")
        k.keys("ccdon't<esc>")
        eq(k.line(1), "don't", "an apostrophe after a letter is not paired")
    with one("\n", config="[editor]\nauto-pairs = false\n") as k:
        k.keys("ifoo(<esc>")
        eq(k.line(1), "foo(", "auto-pairs = false")


# ── Block (column) selection ───────────────────────────────────────


@test
def block_select_C_v():
    with one("abcd\nefgh\nijkl\nmnop\n") as k:
        k.keys("l<C-v>jjl")
        s = k.state()
        eq(s["mode"], "block", "C-v: block mode")
        k.keys("d")
        eq(k.lines(), ["ad", "eh", "il", "mnop", ""], "d deletes the block")
        k.keys("u")
        k.keys("gg0l<C-v>jIX<esc>")
        eq(k.lines()[:3], ["aXbcd", "eXfgh", "ijkl"], "I inserts on every line of the block")
        k.keys("u")
        k.keys("gg0<C-v>jlAY<esc>")
        eq(k.lines()[:3], ["abYcd", "efYgh", "ijkl"], "A appends after the block")
        k.keys("u")
        k.keys("gg0<C-v>jjcZ<esc>")
        eq(k.lines()[:4], ["Zbcd", "Zfgh", "Zjkl", "mnop"], "c changes the block")
        k.keys("u")
        s = k.keys("gg<C-v>j<esc>")
        eq(s["mode"], "normal", "Esc ends block mode")


# ── Large counts ───────────────────────────────────────────────────


@test
def large_counts_are_fast():
    d = one(" ".join(["w"] * 200000) + "\n" + "x" * 1600000 + "\n")
    with d as k:
        t0 = time.time()
        s = k.keys("j1500000l")
        dt = time.time() - t0
        eq(cur(s), (2, 1500001), "1500000l")
        assert dt < 1.5, f"1500000l took {dt:.2f} s"
        t0 = time.time()
        s = k.keys("1400000h")
        dt = time.time() - t0
        eq(cur(s), (2, 100001), "1400000h")
        assert dt < 1.5, f"1400000h took {dt:.2f} s"
        s = k.keys("gg3w")
        eq(s["selection"]["head"]["col"], 6, "3w (small count)")
        t0 = time.time()
        s = k.keys("gg150000w")
        dt = time.time() - t0
        assert dt < 1.5, f"150000w took {dt:.2f} s"
        eq(s["selection"]["head"]["line"], 1, "w stays on the line")
        eq(s["selection"]["head"]["col"], 300000, "150000w as 3w scaled")


# ── Esc and : in one read ──────────────────────────────────────────


@test
def alt_colon_from_insert_is_esc_then_colon():
    d = one("abc\n")
    with d as k:
        s = k.keys("ix<A-:>w<ret>")
        eq(s["mode"], "normal", "A-: in Insert is Esc then :")
        with open(os.path.join(d.dir, "p.txt")) as f:
            eq(f.read(), "xabc\n", ":w ran")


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
