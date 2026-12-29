"""End-to-end tests of files on disk: line endings, recovery files, changes
on disk, counts, indent style, read-only buffers, atomic writes, clusters.

Usage: python3 -I tests/e2e/test_files.py <kite-binary> [test names...]
Every test starts a fresh `kite mcp` in a fresh copy of the fixtures.
"""
import os
import shutil
import sys
import tempfile
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fakelister  # noqa: E402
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


def rec_header(raw):
    """The header fields of a recovery file (the lines before `--`)."""
    head = raw.split(b"\n--\n", 1)[0].decode()
    lines = head.split("\n")
    out = {"version": lines[0]}
    for l in lines[1:]:
        if "=" in l:
            key, val = l.split("=", 1)
            out[key] = val
    return out


def rec_body(raw):
    return raw.split(b"\n--\n", 1)[1]


def rec_all(k):
    """{name: (header, body)} of every file in the recovery store."""
    out = {}
    for n in k.recovery_files():
        raw = open(os.path.join(k.recover_dir, n), "rb").read()
        out[n] = (rec_header(raw), rec_body(raw))
    return out


def copies(k):
    """The recovery files that hold text (not only "this instance has the
    file open")."""
    return {n: v for n, v in rec_all(k).items() if v[0].get("state") == "copy"}


def kill(k):
    k.proc.kill()
    k.proc.wait(timeout=10)


@test
def recovery_store_is_private_and_one_file_per_instance():
    import re
    c = Ctx(files=())
    put(c, "r.txt", "one\ntwo\n")
    with c as k:
        k.call("open", path="r.txt")
        files = k.recovery_files()
        eq(len(files), 1, "an open file has this instance's file in the store (as a Vim swap file)")
        name = files[0]
        assert re.fullmatch(r"[0-9a-f]{32}-r[0-9]+\.kite-recover", name), name
        h, body = rec_all(k)[name]
        eq((h["version"], h["path"], h["pid"], h["state"]),
           ("kite-recover 2", os.path.realpath(c.path("r.txt")), str(k.proc.pid), "open"), "the header")
        assert h["host"] and h["started"].isdigit() and h["ending"] == "lf", h
        eq(oct(os.stat(os.path.join(k.recover_dir, name)).st_mode & 0o777), "0o600", "private to the user")
        eq(oct(os.stat(k.recover_dir).st_mode & 0o777), "0o700", "in a private directory")
        k.keys("Ahi<esc>")
        h, body = rec_all(k)[name]
        eq((h["state"], body), ("copy", b"onehi\ntwo\n"), "an edit puts the text in the same file")
        assert re.fullmatch(r"[0-9a-f]{64}", h["digest"]) and h["size"] == "8" and h["mtime"].isdigit(), h
        eq([n for n in os.listdir(c.dir) if "recover" in n], [], "nothing beside the file")
        s = k.keys("u")
        eq(s["dirty"], False, "undone to the saved text")
        eq(rec_all(k)[name][0]["state"], "open", "a clean buffer keeps no copy")
        k.keys("Abye<esc>")
        eq(list(copies(k)), [name], "written again")
        k.keys(":w<ret>")
        eq((list(copies(k)), k.recovery_files()), ([], [name]), "a save drops the copy")
        k.keys(":bc<ret>")
        eq(k.recovery_files(), [], "closing the buffer removes the instance's file")


@test
def a_key_during_the_copy_of_a_large_buffer_is_answered_at_once():
    """The recovery copy of a large buffer (here 100,010 lines) is written on
    its own task, after 1 s with no change. A key that comes while the copy is
    written is answered at once; before, the session wrote the copy itself and
    the key waited for the whole write (375 ms once on a Linux runner, with a
    1,000,000-line file). The copy's temporary file is a FIFO here, so the
    write cannot end until the test reads it: the key must be answered while
    the write is still under way. Then the copy reads back whole."""
    import select
    import threading
    c = Ctx(files=())
    put(c, "big.txt", "x\n" * 100010)
    with c as k:
        k.call("open", path="big.txt")
        files = k.recovery_files()
        eq(len(files), 1, "the open marker")
        tmp = os.path.join(k.recover_dir, files[0] + ".tmp")
        os.mkfifo(tmp, 0o600)
        # Open the reading end now (it does not wait), so the copy's open of
        # the FIFO does not wait either; its write then fills the pipe and
        # waits until the test reads.
        fd = os.open(tmp, os.O_RDONLY | os.O_NONBLOCK)
        k.keys("xd")
        time.sleep(1.5)  # the copy's timer (1 s) fires: its write waits on the FIFO
        got = {}

        def send():
            try:
                got["state"] = k.keys("j")
            except Exception as e:  # noqa: BLE001
                got["error"] = e
        t = threading.Thread(target=send)
        t0 = time.perf_counter()
        t.start()
        t.join(5)
        answered = not t.is_alive()
        waited = (time.perf_counter() - t0) * 1000.0
        # Read the FIFO, so the write ends (and the thread too, if it waits).
        raw = b""
        end = time.time() + 30
        while time.time() < end:
            if not select.select([fd], [], [], 0.2)[0]:
                continue
            chunk = os.read(fd, 65536)
            if not chunk and raw:
                break
            raw += chunk
        os.close(fd)
        t.join(30)
        assert answered, "a key during the copy's write was not answered in 5 s"
        assert "error" not in got, got
        assert waited < 2000, f"the key waited {waited:.0f} ms"
        eq(got["state"]["cursor"]["line"], 2, "the key moved the cursor")
        h, body = rec_header(raw), rec_body(raw)
        eq((h["state"], body.count(b"\n")), ("copy", 100009), "the copy is the whole text (xd took one line)")


@test
def recovery_after_a_crash_is_offered_and_loaded():
    c = Ctx(files=())
    put(c, "r.txt", "one\ntwo\n")
    with c as k:
        k.call("open", path="r.txt")
        k.keys("Abye<esc>")
        kill(k)
        k2 = reopen(c, ["r.txt"], {"XDG_CACHE_HOME": k.cache})
        try:
            s = k2.state()
            eq((s["dirty"], k2.text()), (False, "one\ntwo\n"), "the file opens as it is on disk")
            assert s["recovery"] is not None, s
            eq((s["recovery"]["stale"], s["recovery"]["pid"], len(s["recoveries"])), (False, k.proc.pid, 1), "one offer")
            assert ":recover" in s["message"] and ":recover-discard" in s["message"], s["message"]
            assert "[recover?]" in k2.screen()["text"], "the status line shows it"
            s = k2.keys(":recover<ret>")
            eq((k2.text(), s["dirty"], s["recovery"]), ("onebye\ntwo\n", True, None), ":recover loads it")
            eq(len(copies(k2)), 2, "the old copy stays until the save, beside this instance's own copy")
            k2.keys(":w<ret>")
            eq(get(c, "r.txt"), b"onebye\ntwo\n", "and :w writes it")
            eq(copies(k2), {}, "the save deletes the recovered copy and the own copy")
        finally:
            k2.close()


@test
def recovery_discard_and_stale():
    c = Ctx(files=())
    put(c, "r.txt", "one\n")
    with c as k:
        k.call("open", path="r.txt")
        k.keys("Ax<esc>")
        kill(k)
        put(c, "r.txt", "changed\n")
        k2 = reopen(c, ["r.txt"], {"XDG_CACHE_HOME": k.cache})
        try:
            s = k2.state()
            eq(s["recovery"]["stale"], True, "the file changed after the copy")
            assert "changed on disk since" in s["message"], s["message"]
            s = k2.keys(":recover-discard<ret>")
            eq((s["recovery"], s["dirty"]), (None, False), "discard keeps the buffer")
            eq(copies(k2), {}, "and deletes the copy")
            s = k2.keys(":recover<ret>")
            eq(s["message"], "no recovery copy for this buffer", "nothing left")
            k2.keys("Ay<esc>")
            eq(len(copies(k2)), 1, "written")
            k2.keys(":bc!<ret>")
            eq(k2.recovery_files(), [], ":bc! drops the changes and the instance's file")
        finally:
            k2.close()


@test
def two_instances_never_touch_each_other():
    c = Ctx(files=())
    put(c, "a.txt", "base\n")
    with c as a:
        a.call("open", path="a.txt")
        b = reopen(c, ["a.txt"], {"XDG_CACHE_HOME": a.cache})
        try:
            s = b.state()
            assert f"also open in Kite pid {a.proc.pid}" in s["message"], s["message"]
            eq(s["recovery"], None, "a live instance's file is no offer")
            a.keys("ggiAAA<esc>")
            b.keys("GoBBB unsaved work<esc>")
            got = copies(a)
            eq(len(got), 2, "one copy per instance")
            eq(sorted(v[1] for v in got.values()), [b"AAAbase\n", b"base\nBBB unsaved work\n"], "each holds its own text")
            a.keys(":w<ret>")
            eq([v[1] for v in copies(b).values()], [b"base\nBBB unsaved work\n"], "A's save leaves B's copy alone")
            s = b.keys(":recover-discard<ret>")
            eq(s["message"], "no recovery copy for this buffer", "a live instance's copy cannot be discarded")
            eq(len(copies(b)), 1, "and is still there")
            kill(b)
            c2 = reopen(c, ["a.txt"], {"XDG_CACHE_HOME": a.cache})
            try:
                s = c2.state()
                eq(len(s["recoveries"]), 1, "the dead instance's copy is offered")
                assert f"also open in Kite pid {a.proc.pid}" in s["message"], s["message"]
                c2.keys(":recover<ret>")
                eq(c2.text(), "base\nBBB unsaved work\n", "and loads")
            finally:
                c2.close()
        finally:
            b.close()


@test
def an_ignored_offer_still_protects_new_typing():
    c = Ctx(files=())
    put(c, "y.txt", "y1\n")
    with c as a:
        a.call("open", path="y.txt")
        a.keys("GoOLD<esc>")
        kill(a)
        b = reopen(c, ["y.txt"], {"XDG_CACHE_HOME": a.cache})
        b.state()
        time.sleep(1.1)  # the copies have different times: newest first
        b.keys("GoNEW IMPORTANT WORK<esc>")
        eq(len(copies(b)), 2, "the offer is pending and the new typing has its own copy")
        kill(b)
        c3 = reopen(c, ["y.txt"], {"XDG_CACHE_HOME": a.cache})
        try:
            s = c3.state()
            eq([r["pid"] for r in s["recoveries"]], [b.proc.pid, a.proc.pid], "every copy is offered, newest first")
            c3.keys(":recover<ret>")
            assert "recover" in c3.screen()["text"] and str(b.proc.pid) in c3.screen()["text"], "a picker of the copies"
            c3.keys("<esc>")
            c3.keys(":recover 1<ret>")
            eq(c3.text(), "y1\nNEW IMPORTANT WORK\n", ":recover 1 loads the newest")
            c3.keys(":w<ret>")
            s = c3.state()
            eq([r["pid"] for r in s["recoveries"]], [a.proc.pid], "the older copy is still offered after the save")
            c3.keys(":recover-discard<ret>")
            eq(copies(c3), {}, "discarded")
        finally:
            c3.close()


# ── Changes on disk ────────────────────────────────────────────────


@test
def write_refuses_a_file_changed_on_disk():
    c = Ctx(files=())
    put(c, "real.txt", "abc\n")
    with c as k:
        k.call("open", path="real.txt")
        # Unsaved changes: the buffer keeps them (a clean one would reload).
        k.keys("A?<esc>")
        put(c, "real.txt", "CHANGED ON DISK\n")
        s = k.state()
        eq(s["diskChanged"], True, "a stat on the next call sees the change")
        assert "changed on disk" in s["message"], s["message"]
        assert "[changed on disk]" in k.screen()["text"], "the status line says so"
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
        k.keys("4gg>>")
        eq(k.line(4), "\t\tx := 1", "> on a tab line adds a tab")
        k.keys("3gg>>")
        eq(k.line(3), "\tfunc f() {", "> on a line with no indent uses the file's unit")
        k.keys("4gg<<")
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
        k.keys("gg>>")
        eq(k.line(1), "  def f():", "> adds the file's 2 spaces")
        k.keys("3gg>>")
        eq(k.line(3), "    return 1", "a space line gets the space unit")
        k.keys("5gg>>")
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
    run("ldl", "ab " + FAMILY + "x\n")
    run("lrz", "azb " + FAMILY + "x\n")
    scr = run("ll", base, "b")
    eq(scr["cursor"]["col"], 4 + 3, "l steps over the combining mark")
    scr = run("llll", base, FAMILY)
    eq(scr["cursor"]["col"], 4 + 5, "the family emoji is one cluster")
    run("lllldl", "ae\u0301b x\n")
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


REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@test
def kite_sources_indent_by_four():
    # Their doc comments have bullet lines indented by 2; the code uses 4.
    c = Ctx(files=())
    names = ["Indent.sky", "Block.sky", "Pairs.sky", "Keymap.sky"]
    for n in names:
        with open(os.path.join(REPO, "src", "Kite", n), encoding="utf-8") as f:
            put(c, n, f.read())
    with c as k:
        for n in names:
            s = k.call("open", path=n)
            eq((s["indent"], s["indentSource"]), ("4 spaces", "detected"), n)
        k.call("open", path="Indent.sky")
        first = k.line(1)
        k.keys("gg>>")
        eq(k.line(1), "    " + first, ">> in src/Kite/Indent.sky adds 4 spaces")
        s = k.keys(":set<ret>")
        assert s["message"].startswith("indent=4 (detected)"), s["message"]


@test
def a_file_with_only_doc_bullets_uses_the_language_default():
    c = Ctx(files=())
    put(c, "a.sky", "module A exposing (f)\n\n{-| Doc.\n  - a\n  - b\n-}\nf = 1\n")
    put(c, "b.yaml", "a:\n  b: 1\n  c:\n    d: 2\n")
    with c as k:
        s = k.call("open", path="a.sky")
        eq((s["indent"], s["indentSource"]), ("4 spaces", "default"), "Sky default")
        s = k.call("open", path="b.yaml")
        eq((s["indent"], s["indentSource"]), ("2 spaces", "detected"), "a 2-space YAML file")


@test
def editorconfig_sets_the_indent():
    c = Ctx(files=())
    put(c, ".editorconfig",
        "root = true\n\n[*]\nindent_style = space\nindent_size = 2\n\n"
        "[*.go]\nindent_style = tab\n\n[Makefile]\nindent_style = tab\n")
    os.makedirs(c.path("sub"), exist_ok=True)
    put(c, "sub/.editorconfig", "[*.{py,sky}]\nindent_size = 3\n")
    put(c, "a.sky", "f =\n    1\n\ng =\n    2\n")
    put(c, "sub/b.py", "def f():\n    x\n")
    put(c, "c.go", "package c\n\nfunc f() {\n    x()\n}\n")
    put(c, "Makefile", "all:\n")
    with c as k:
        s = k.call("open", path="a.sky")
        eq((s["indent"], s["indentSource"]), ("2 spaces", "editorconfig"), "[*] wins over detection")
        k.keys("gg>>")
        eq(k.line(1), "  f =", ">> uses the .editorconfig unit")
        s = k.call("open", path="sub/b.py")
        eq((s["indent"], s["indentSource"]), ("3 spaces", "editorconfig"), "the nearest file wins")
        s = k.call("open", path="c.go")
        eq((s["indent"], s["indentSource"]), ("tab", "editorconfig"), "[*.go]")
        s = k.call("open", path="Makefile")
        eq(s["indent"], "tab", "[Makefile]")
        s = k.keys(":set sw=4<ret>:set<ret>")
        assert s["message"].startswith("indent=4 (:set)"), s["message"]


# ── Pickers that a lister fills ────────────────────────────────────


def fake_ctx(mark=fakelister.MARK, mode=None, env=None):
    """A Ctx whose PATH finds the fake slow fd and rg first; the fake's
    directory goes with the Ctx."""
    fake = tempfile.mkdtemp(prefix="kite-fake-")
    e = fakelister.install(fake, mark=mark, mode=mode)
    e.update(env or {})
    c = Ctx(env=e)
    c.fake = fake
    return c


def drop_fake(c):
    fakelister.reap()
    shutil.rmtree(c.fake, ignore_errors=True)


@test
def file_picker_streams_from_a_slow_lister():
    # The fake fd writes in pieces, splits a name across writes (inside a
    # UTF-8 character, and its NUL in the next write) and waits in a child.
    c = fake_ctx(mark="1.2")
    try:
        with c as k:
            t = time.time()
            s = k.keys(" f")
            took = time.time() - t
            eq(s["picker"]["items"], ["a.txt", "b/cé.txt", "d.txt", "last.txt"], "every item, whole")
            eq((s["picker"]["scanning"], s["message"]), (False, "files: 4"), "the call returns once the lister ended")
            assert took >= 1.2, took
            s = k.keys("cé<ret>")
            eq(s["file"], "b/cé.txt", "a filter and Enter in the same call")
    finally:
        drop_fake(c)


@test
def file_picker_lister_failure_says_why():
    c = fake_ctx(mode="fail")
    try:
        with c as k:
            s = k.keys(" f")
            eq((s["mode"], s["error"], s["message"]), ("normal", True, "files: fd: permission denied"), "fails")
    finally:
        drop_fake(c)


@test
def file_picker_lister_stops_at_the_call_limit():
    c = fake_ctx(mode="slow", env={"KITE_MCP_CALL_MS": "1500"})
    try:
        with c as k:
            t = time.time()
            s = k.keys(" f")
            took = time.time() - t
            assert took < 5, took
            eq(s["picker"]["items"], ["first.txt"], "the picker keeps what arrived")
            assert "time limit" in s["message"] and s["error"], s["message"]
            assert fakelister.gone(), "the lister was closed"
    finally:
        drop_fake(c)


@test
def grep_picker_streams_lines():
    c = fake_ctx()
    try:
        with c as k:
            s = k.keys(" /zeta<ret>")
            eq(s["picker"]["items"], ["t.txt:2:19:a zeta", "u.txt:1:1:zeta"], "lines split across writes, CR dropped")
            s = k.keys("<ret>")
            eq((s["file"], cur(s)), ("t.txt", (2, 19)), "Enter goes to the match")
    finally:
        drop_fake(c)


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
