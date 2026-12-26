"""Kite inside tmux (a real terminal multiplexer, not a bare pty).

A private tmux server (its own socket, no user config) runs kite on a file.
The test types through `tmux send-keys` and reads the screen with
`tmux capture-pane`:

- the file shows, with colour (an SGR colour sequence) on a Python file
- Insert mode, typing, Esc, and `:w` write the file
- Alt-: from Insert mode (tmux sends Esc then `:`) opens the command line
- a paste through `tmux paste-buffer -p` (bracketed when Kite asks for it)
  puts the text in once, with its indent kept
- a resize of the tmux window redraws at the new size
- `:q` ends kite and the pane

Usage: python3 -B -I tests/tui/tmux.py <kite-binary>
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


class Tmux:
    def __init__(self, env):
        self.sock = f"kite-test-{os.getpid()}"
        self.env = env

    def run(self, *args, check_rc=True):
        r = subprocess.run(["tmux", "-L", self.sock, "-f", "/dev/null", *args],
                           env=self.env, capture_output=True, text=True, timeout=20)
        if check_rc and r.returncode != 0:
            raise RuntimeError(f"tmux {' '.join(args)}: {r.stderr.strip()}")
        return r.stdout

    def screen(self, escapes=False):
        args = ["capture-pane", "-p", "-t", "k"]
        if escapes:
            args.insert(1, "-e")
        return self.run(*args)

    def wait_for(self, pred, what, timeout=15.0):
        end = time.monotonic() + timeout
        last = ""
        while time.monotonic() < end:
            try:
                last = self.screen()
            except RuntimeError:
                last = ""
            if pred(last):
                return True
            time.sleep(0.1)
        check(False, f"{what} (screen was:\n{last})")
        return False

    def keys(self, *keys):
        self.run("send-keys", "-t", "k", *keys)


def read(path):
    with open(path) as f:
        return f.read()


def main():
    binary = os.path.abspath(sys.argv[1])
    if shutil.which("tmux") is None:
        check(False, "tmux is on PATH (it is in the flake dev shell)")
        sys.exit(1)
    d = tempfile.mkdtemp(prefix="kite-tmux-")
    env = dict(os.environ)
    env["HOME"] = d
    env["XDG_CONFIG_HOME"] = os.path.join(d, ".no-config")
    env["XDG_CACHE_HOME"] = os.path.join(d, ".cache")
    env.pop("KITE_CONFIG", None)
    env.pop("KITE_SIZE", None)
    env.pop("TMUX", None)
    t = Tmux(env)
    try:
        path = os.path.join(d, "a.py")
        with open(path, "w") as f:
            f.write("def first():\n    return 1\n")
        t.run("new-session", "-d", "-s", "k", "-x", "100", "-y", "30", "-c", d,
              f"{binary} a.py")
        t.run("set-option", "-t", "k", "remain-on-exit", "on")
        t.wait_for(lambda s: "def first():" in s, "the file shows in tmux")
        coloured = t.screen(escapes=True)
        check("\x1b[38;" in coloured or "\x1b[3" in coloured, "the Python file has colour (an SGR colour sequence)")

        t.keys("g", "g", "O")
        t.keys("-l", "# typed in tmux")
        t.keys("Escape")
        time.sleep(0.3)
        t.keys(":", "w", "Enter")
        ok = t.wait_for(lambda s: "# typed in tmux" in s, "the typed text shows")
        end = time.monotonic() + 10
        while time.monotonic() < end and not read(path).startswith("# typed in tmux\n"):
            time.sleep(0.1)
        check(ok and read(path).startswith("# typed in tmux\n"), "Insert, Esc and :w write the file")

        # Alt-: from Insert mode: tmux sends Esc and ':' at once.
        t.keys("G", "o")
        t.keys("-l", "x = 2")
        t.keys("M-:")
        t.keys("-l", "w")
        t.keys("Enter")
        end = time.monotonic() + 10
        while time.monotonic() < end and "x = 2" not in read(path):
            time.sleep(0.1)
        check("x = 2\n" in read(path), "Alt-: from Insert mode opens the command line (:w ran)")

        # A paste through tmux, with indent.
        t.run("set-buffer", "-b", "p", "if True:\n    y = 3\n")
        t.keys("G", "o")
        t.keys("Escape")
        t.run("paste-buffer", "-p", "-d", "-b", "p", "-t", "k")
        time.sleep(0.5)
        t.keys("Escape")
        t.keys(":", "w", "Enter")
        end = time.monotonic() + 10
        while time.monotonic() < end and "    y = 3" not in read(path):
            time.sleep(0.1)
        text = read(path)
        check(text.count("if True:") == 1 and "\n    y = 3\n" in text and "        y = 3" not in text,
              f"a tmux paste goes in once, its indent kept ({text!r})")

        # Resize: the tmux window grows, and Kite redraws at the new size.
        t.run("resize-window", "-t", "k", "-x", "120", "-y", "40")
        def redrawn(s):
            rows = s.split("\n")
            return len(rows) >= 40 and any("a.py" in r for r in rows[36:41])
        check(t.wait_for(redrawn, "the status line moves to the new last row after a resize"),
              "a resize redraws at the new size")

        t.keys(":", "q", "Enter")
        def ended():
            out = t.run("list-panes", "-t", "k", "-F", "#{pane_dead}", check_rc=False)
            return out.strip() == "1"
        end = time.monotonic() + 10
        while time.monotonic() < end and not ended():
            time.sleep(0.1)
        check(ended(), ":q ends kite")
    finally:
        t.run("kill-server", check_rc=False)
        shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
