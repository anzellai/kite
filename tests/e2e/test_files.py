"""End-to-end tests of files on disk: line endings, recovery files, changes
on disk, counts, indent style, read-only buffers, atomic writes, clusters.

Usage: python3 -I tests/e2e/test_files.py <kite-binary> [test names...]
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
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(c.path(name), mode, newline="" if mode == "w" else None) as f:
        f.write(data)


def get(c, name):
    with open(c.path(name), "rb") as f:
        return f.read()


def reopen(c, files, env=None):
    """A second kite mcp in the same directory and recovery cache."""
    e = {"XDG_CACHE_HOME": c.k.cache}
    if env:
        e.update(env)
    return Kite(test_kite.BINARY, c.dir, files=files, config=os.path.join(c.dir, "kite.toml"), env=e)


# ── Line endings ───────────────────────────────────────────────────


@test
def crlf_edits_keep_line_endings():
    cases = [
        ("Axy<esc>", "ab\r\ncd\r\n", "abxy\r\ncd\r\n"),
        ("$a!<esc>", "ab\r\ncd\r\n", "ab!\r\ncd\r\n"),
        ("ea!<esc>", "ab\r\ncd\r\n", "ab!\r\ncd\r\n"),
        ("lD", "abc\r\ncd\r\n", "a\r\ncd\r\n"),
        ("lCz<esc>", "abc\r\ncd\r\n", "az\r\ncd\r\n"),
        ("llli<ret><esc>", "abcd\r\n", "abc\r\nd\r\n"),
        ("onew<esc>", "ab\r\ncd\r\n", "ab\r\nnew\r\ncd\r\n"),
        ("GxcZ<esc>", "ab\r\ncd\r\n", "ab\r\nZ\r\n"),
        ("Jx", "ab\r\ncd\r\n", "ab cd\r\n"),
        ("xdp", "ab\r\ncd", "cd\r\nab"),
    ]
    for keys, text, want in cases:
        c = Ctx(files=())
        put(c, "w.txt", text)
        with c as k:
            k.call("open", path="w.txt")
            k.keys(keys + ":w<ret>")
            eq(get(c, "w.txt"), want.encode(), f"CRLF file after {keys!r}")


@test
def crlf_is_shown_and_agrees_everywhere():
    c = Ctx(files=())
    put(c, "w.txt", "hello\r\nworld\r\n")
    with c as k:
        s = k.call("open", path="w.txt")
        eq(s["lineEnding"], "crlf", "the state names the ending")
        s = k.keys("$")
        eq(cur(s), (1, 5), "$ stops on the last character, not on a \\r")
        eq(seltext(s), "o", "the selection holds no \\r")
        eq(k.text(), "hello\r\nworld\r\n", "the buffer tool answers as the file is written")
        eq(k.call("buffer", start=1, end=2)["text"], "hello\r\nworld", "a range too")
        row = k.screen(rows=5, cols=40)["lines"][-2]
        assert "CRLF" in row, row
        assert "·" not in k.screen()["text"], "no \\r drawn as a control character"
        # A command gets the text as it is in the file; its output comes back
        # without "\r" in the lines.
        k.keys("%")
        k.call("command", command="upper")
        eq(k.text(), "HELLO\r\nWORLD\r\n", "a filter keeps the ending")
        k.keys(":w<ret>")
        eq(get(c, "w.txt"), b"HELLO\r\nWORLD\r\n", "written with CRLF")


@test
def crlf_mixed_and_line_ending_command():
    c = Ctx(files=())
    put(c, "m.txt", "a\r\nb\r\nc\nd\r\n")
    with c as k:
        s = k.call("open", path="m.txt")
        assert "mixed line endings (3 CRLF, 1 LF)" in s["message"], s["message"]
        eq(s["error"], True, "the mixed note is a warning")
        eq(s["lineEnding"], "crlf", "the majority wins")
        k.keys(":w<ret>")
        eq(get(c, "m.txt"), b"a\r\nb\r\nc\r\nd\r\n", "every break written with the majority")
        s = k.keys(":line-ending lf<ret>")
        eq((s["dirty"], s["lineEnding"]), (True, "lf"), ":line-ending changes the buffer")
        k.keys(":w<ret>")
        eq(get(c, "m.txt"), b"a\nb\nc\nd\n", "written with LF")
        s = k.keys("u")
        eq(s["lineEnding"], "crlf", "u undoes the change of ending")
        s = k.keys(":set-line-ending crlf<ret>")
        assert "already" in s["message"], s["message"]
        s = k.keys(":line-ending<ret>")
        eq(s["message"], "line ending: CRLF", "no argument says the ending")
        s = k.keys(":line-ending dos<ret>")
        eq(s["message"], ":line-ending lf|crlf", "a bad argument shows the form")
    c = Ctx(files=())
    put(c, "lf.txt", "a\r\nb\nc\n")
    with c as k:
        s = k.call("open", path="lf.txt")
        eq(s["lineEnding"], "lf", "LF majority")
        k.keys(":w<ret>")
        eq(get(c, "lf.txt"), b"a\nb\nc\n", "the CRLF line is written with LF")


# ── Recovery files ─────────────────────────────────────────────────


@test
def recovery_file_written_and_offered():
    c = Ctx(files=())
    put(c, "r.txt", "one\ntwo\n")
    with c as k:
        k.call("open", path="r.txt")
        eq(k.recovery_files(), [], "no recovery file for a clean buffer")
        k.keys("Ahi<esc>")
        files = k.recovery_files()
        eq(len(files), 1, "an edit writes a recovery file")
        raw = open(os.path.join(k.recover_dir, files[0]), "rb").read()
        assert raw.startswith(b"kite-recover 1\npath=" + os.path.realpath(c.path("r.txt")).encode()), raw[:120]
        assert raw.endswith(b"\n--\nonehi\ntwo\n"), raw
        eq(oct(os.stat(os.path.join(k.recover_dir, files[0])).st_mode & 0o777), "0o600", "private to the user")
        eq(oct(os.stat(k.recover_dir).st_mode & 0o777), "0o700", "in a private directory")
        s = k.keys("u")
        eq(s["dirty"], False, "undone to the saved text")
        eq(k.recovery_files(), [], "a buffer clean again loses its recovery file")
        k.keys("Abye<esc>")
        eq(len(k.recovery_files()), 1, "written again")
        cache = k.cache
        # The session ends without a save (a crash, a closed terminal).
        k.proc.kill()
        k.proc.wait(timeout=10)
        k2 = reopen(c, ["r.txt"], {"XDG_CACHE_HOME": cache})
        try:
            s = k2.state()
            eq(s["dirty"], False, "the file opens as it is on disk")
            eq(k2.text(), "one\ntwo\n", "the disk text")
            assert s["recovery"] is not None, s
            eq(s["recovery"]["stale"], False, "the file did not change since")
            assert ":recover" in s["message"] and ":recover-discard" in s["message"], s["message"]
            assert "[recover?]" in k2.screen()["text"], "the status line shows it"
            s = k2.keys(":recover<ret>")
            eq((k2.text(), s["dirty"], s["recovery"]), ("onebye\ntwo\n", True, None), ":recover loads it")
            k2.keys(":w<ret>")
            eq(get(c, "r.txt"), b"onebye\ntwo\n", "and :w writes it")
            eq(k2.recovery_files(), [], "the save deletes the recovery file")
        finally:
            k2.close()


@test
def recovery_discard_and_stale_and_quit():
    c = Ctx(files=())
    put(c, "r.txt", "one\n")
    with c as k:
        k.call("open", path="r.txt")
        k.keys("Ax<esc>")
        cache = k.cache
        k.proc.kill()
        k.proc.wait(timeout=10)
        put(c, "r.txt", "changed\n")
        k2 = reopen(c, ["r.txt"], {"XDG_CACHE_HOME": cache})
        try:
            s = k2.state()
            eq(s["recovery"]["stale"], True, "the file changed after the recovery file")
            assert "changed on disk since" in s["message"], s["message"]
            s = k2.keys(":recover-discard<ret>")
            eq((s["recovery"], s["dirty"]), (None, False), "discard keeps the buffer")
            eq(k2.recovery_files(), [], "and deletes the file")
            s = k2.keys(":recover<ret>")
            eq(s["message"], "no recovery file for this buffer", "nothing left")
            # A recovery file with the same text as the file is removed quietly.
            k2.keys("Ay<esc>")
            eq(len(k2.recovery_files()), 1, "written")
            k2.keys(":bc!<ret>")
            eq(k2.recovery_files(), [], ":bc! drops the changes and the recovery file")
        finally:
            k2.close()


# ── Changes on disk ────────────────────────────────────────────────


@test
def write_refuses_a_file_changed_on_disk():
    c = Ctx(files=())
    put(c, "real.txt", "abc\n")
    with c as k:
        k.call("open", path="real.txt")
        put(c, "real.txt", "CHANGED ON DISK\n")
        s = k.state()
        eq(s["diskChanged"], True, "a stat on the next call sees the change")
        assert "changed on disk" in s["message"], s["message"]
        assert "[changed on disk]" in k.screen()["text"], "the status line says so"
        k.keys("A?<esc>")
        msg = tool_error(k, "keys", keys=":w<ret>")
        assert ":w!" in msg and ":reload" in msg, msg
        eq(get(c, "real.txt"), b"CHANGED ON DISK\n", "the change on disk is kept")
        eq(k.state()["dirty"], True, "the buffer keeps its changes")
        s = k.keys(":reload<ret>")
        assert ":reload!" in s["message"], s["message"]
        s = k.keys(":w!<ret>")
        eq(get(c, "real.txt"), b"abc?\n", ":w! overwrites")
        eq((s["dirty"], s["diskChanged"]), (False, False), "clean after :w!")
        # After Kite's own write, a later :w is fine.
        k.keys("A1<esc>:w<ret>")
        eq(get(c, "real.txt"), b"abc?1\n", "a write after a write")


@test
def reload_reads_the_file_again():
    c = Ctx(files=())
    put(c, "f.txt", "old\n")
    with c as k:
        k.call("open", path="f.txt")
        put(c, "f.txt", "new text\r\nline 2\r\n")
        s = k.keys(":reload<ret>")
        eq((k.text(), s["dirty"], s["lineEnding"]), ("new text\r\nline 2\r\n", False, "crlf"), ":reload reads it")
        k.keys("Ax<esc>")
        put(c, "f.txt", "third\n")
        s = k.keys(":reload!<ret>")
        eq((k.text(), s["dirty"]), ("third\n", False), ":reload! drops the changes")
        s = k.keys("u")
        eq(k.text(), "new textx\r\nline 2\r\n", "u brings the dropped text back")
        # A file created after a new buffer opened is not overwritten.
        s = k.call("open", path="n.txt")
        put(c, "n.txt", "someone else\n")
        k.keys("imine<esc>")
        tool_error(k, "keys", keys=":w<ret>")
        eq(get(c, "n.txt"), b"someone else\n", "kept")
        # A file deleted on disk can be written again.
        k.keys(":w!<ret>")
        os.remove(c.path("n.txt"))
        s = k.keys("Aa<esc>:w<ret>")
        eq(get(c, "n.txt"), b"minea\n", "a deleted file is written again")


# ── Counts ─────────────────────────────────────────────────────────


@test
def counts_go_past_99999():
    c = Ctx(files=())
    put(c, "b.txt", "".join(f"L{i}\n" for i in range(1, 200001)))
    with c as k:
        k.call("open", path="b.txt")
        s = k.keys("100000gg")
        eq(cur(s), (100000, 1), "100000gg")
        s = k.keys("xd")
        eq(k.line(100000), "L100001", "100000ggxd deletes line 100000")
        eq(k.line(99999), "L99999", "line 99999 stays")
        s = k.keys("150000G")
        eq(cur(s), (150000, 1), "150000G")
        s = k.keys("9999999gg")
        eq(cur(s)[0], 199999, "a count past the end goes to the last line")
        s = k.keys("99999999")
        assert "count too large" in s["message"], s["message"]
        eq(s["count"], 0, "the count is dropped, not cut down")
        s = k.keys("gg10000000j")
        eq(cur(s)[0], 199999, "a huge count of j stops at the end")
        t0 = time.time()
        s = k.keys("10000000u")
        assert time.time() - t0 < 20, "a huge undo count stops at the oldest change"


# ── Indent style ───────────────────────────────────────────────────


@test
def indent_keeps_the_file_style():
    c = Ctx(files=())
    put(c, "m.go", "package m\n\nfunc f() {\n\tx := 1\n}\n")
    put(c, "Makefile", "all:\n")
    put(c, "two.py", "def f():\n  a = 1\n  return 1\n\n\tlegacy\n")
    with c as k:
        s = k.call("open", path="m.go")
        eq(s["indent"], "tab", "a Go file indents with tabs")
        k.keys("4gg>")
        eq(k.line(4), "\t\tx := 1", "> on a tab line adds a tab")
        k.keys("3gg>")
        eq(k.line(3), "\tfunc f() {", "> on a line with no indent uses the file's unit")
        k.keys("4gg<")
        eq(k.line(4), "\tx := 1", "< removes one tab")
        k.keys("4ggA<ret>y<esc>")
        eq(k.line(5), "\ty", "Enter keeps the tab indent")
        k.keys("oz<esc>")
        eq(k.line(6), "\tz", "o keeps the tab indent")
        k.keys("A<tab>w<esc>")
        eq(k.line(6), "\tz\tw", "Tab inserts a tab")
        s = k.call("open", path="Makefile")
        eq(s["indent"], "tab", "a Makefile indents with tabs, even with no indented line")
        k.keys("A<ret><tab>cc -o x<esc>:w<ret>")
        eq(get(c, "Makefile"), b"all:\n\tcc -o x\n", "a recipe line starts with a tab")
        s = k.call("open", path="two.py")
        eq(s["indent"], "2 spaces", "the smallest space indent")
        k.keys("gg>")
        eq(k.line(1), "  def f():", "> adds the file's 2 spaces")
        k.keys("3gg>")
        eq(k.line(3), "    return 1", "a space line gets the space unit")
        k.keys("5gg>")
        eq(k.line(5), "\t\tlegacy", "a tab line in a space file still gets a tab")


# ── Read-only buffers ──────────────────────────────────────────────


@test
def read_only_buffer_says_so():
    c = Ctx(files=())
    put(c, "b.bin", b"\x00\x01abc\n")
    put(c, "ro.txt", "ro\n")
    os.chmod(c.path("ro.txt"), 0o444)
    with c as k:
        s = k.call("open", path="b.bin")
        eq(s["readOnly"], True, "a binary buffer is read-only")
        for key in ["A", "i", "o", "d", "p", "r", ">", "J", "~", "<C-c>"]:
            s = k.keys("<esc>" + key)
            assert s["message"].startswith("read-only buffer"), (key, s["message"])
        assert "[RO]" in k.screen()["text"], "the status line shows [RO]"
        s = k.call("open", path="ro.txt")
        eq((s["readOnly"], s["writable"]), (False, False), "a file without write permission")
        assert s["message"].startswith("read-only file"), s["message"]
        assert "[RO]" in k.screen()["text"], "[RO] for it too"
        s = k.keys("A!<esc>:w<ret>")
        assert "cannot write ro.txt" in s["message"], s["message"]
        eq(get(c, "ro.txt"), b"ro\n", "a file without write permission is never replaced")


# ── Writes ─────────────────────────────────────────────────────────


@test
def writes_are_atomic_and_keep_links_and_modes():
    c = Ctx(files=())
    put(c, "real.txt", "abc\n")
    put(c, "s.sh", "#!/bin/sh\necho hi\n")
    os.chmod(c.path("s.sh"), 0o750)
    os.symlink("real.txt", c.path("link.txt"))
    put(c, "h1.txt", "hard\n")
    os.link(c.path("h1.txt"), c.path("h2.txt"))
    with c as k:
        k.call("open", path="s.sh")
        ino = os.stat(c.path("s.sh")).st_ino
        k.keys("GA x<esc>:w<ret>")
        eq(get(c, "s.sh"), b"#!/bin/sh\necho hi x\n", "written")
        eq(oct(os.stat(c.path("s.sh")).st_mode & 0o777), "0o750", "the mode is kept")
        assert os.stat(c.path("s.sh")).st_ino != ino, "replaced by a rename (a new inode)"
        k.call("open", path="link.txt")
        k.keys("A!<esc>:w<ret>")
        eq(os.path.islink(c.path("link.txt")), True, "a symlink stays a symlink")
        eq(get(c, "real.txt"), b"abc!\n", "the write goes to the link target")
        k.call("open", path="h1.txt")
        k.keys("A!<esc>:w<ret>")
        eq(get(c, "h2.txt"), b"hard!\n", "the other hard link sees the new text")
        leftovers = [n for n in os.listdir(c.dir) if ".kite-save-" in n]
        eq(leftovers, [], "no temporary file is left")


@test
def empty_file_gets_a_final_newline():
    c = Ctx(files=())
    put(c, "e.txt", "")
    with c as k:
        k.call("open", path="e.txt")
        k.keys(":w<ret>")
        eq(get(c, "e.txt"), b"\n", "an empty file is written as one empty line")


# ── Clusters ───────────────────────────────────────────────────────

FAMILY = "\U0001F468\u200D\U0001F469\u200D\U0001F467"


@test
def combining_marks_are_one_cell():
    def run(keys, want_text, want_sel=None):
        c = Ctx(files=())
        put(c, "g.txt", "ae\u0301b " + FAMILY + "x\n")
        with c as k:
            k.call("open", path="g.txt")
            s = k.keys(keys)
            if want_sel is not None:
                eq(seltext(s), want_sel, f"selection after {keys!r}")
            eq(k.text(), want_text, f"text after {keys!r}")
            return k.screen(rows=4, cols=30)
    base = "ae\u0301b " + FAMILY + "x\n"
    scr = run("l", base, "e\u0301")
    eq(scr["cursor"]["col"], 4 + 2, "the cursor on é is one cell")
    run("ld", "ab " + FAMILY + "x\n")
    run("lrz", "azb " + FAMILY + "x\n")
    scr = run("ll", base, "b")
    eq(scr["cursor"]["col"], 4 + 3, "l steps over the combining mark")
    scr = run("llll", base, FAMILY)
    eq(scr["cursor"]["col"], 4 + 5, "the family emoji is one cluster")
    run("lllld", "ae\u0301b x\n")
    run("llllrz", "ae\u0301b zx\n")
    scr = run("$h", base, FAMILY)
    eq(scr["cursor"]["col"], 4 + 5, "h from the end lands on the cluster start")
    scr = run("$", base, "x")
    eq(scr["cursor"]["col"], 4 + 7, "the family takes two cells")
    run("lli<bs><esc>", "ab " + FAMILY + "x\n")
    run("la!<esc>", "ae\u0301!b " + FAMILY + "x\n")
    scr = run("", base)
    row = scr["lines"][0]
    assert row.startswith("  1 ae\u0301b " + FAMILY + "x "), repr(row)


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
