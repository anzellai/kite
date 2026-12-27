"""The shell-command recipes of docs/recipes.md, run through `kite mcp`.

The recipes live in tests/e2e/recipe-fixtures/kite.toml. Each ```toml block
of docs/recipes.md must be in that file word for word, so the docs show what
this test runs. Tools: git, jq, shfmt, python3 (all in the nix dev shell).

Usage: python3 -B -I tests/e2e/test_recipes.py <kite-binary>
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kite_mcp import Kite  # noqa: E402

CONFIG = os.path.join(HERE, "recipe-fixtures", "kite.toml")
DOC = os.path.join(HERE, "..", "..", "docs", "recipes.md")
failures = []

GIT_ENV = {
    "GIT_AUTHOR_NAME": "Ada Lovelace", "GIT_AUTHOR_EMAIL": "ada@example.test",
    "GIT_COMMITTER_NAME": "Ada Lovelace", "GIT_COMMITTER_EMAIL": "ada@example.test",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
}


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what, flush=True)
    if not cond:
        failures.append(what)


def write(d, name, text):
    with open(os.path.join(d, name), "w") as f:
        f.write(text)


def git(d, *args, date=None):
    env = dict(os.environ)
    env.update(GIT_ENV)
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    subprocess.run(["git", *args], cwd=d, env=env, check=True, capture_output=True, timeout=30)


def session(binary, d, name):
    return Kite(binary, d, files=[name], config=CONFIG,
                env={"PYTHONDONTWRITEBYTECODE": "1", **GIT_ENV})


def test_docs_match():
    doc = open(DOC).read()
    fixture = open(CONFIG).read()
    blocks = re.findall(r"```toml\n(.*?)```", doc, re.S)
    check(len(blocks) >= 5, f"docs/recipes.md has a toml block per recipe ({len(blocks)})")
    for b in blocks:
        first = b.strip().splitlines()[0]
        check(b in fixture, f"docs/recipes.md block {first!r} is in the fixture word for word")


def test_blame(binary, d):
    write(d, "notes.txt", "line one\nline two\nline three\n")
    git(d, "init", "-q")
    git(d, "add", "notes.txt")
    git(d, "commit", "-q", "-m", "first notes", date="2026-01-02T03:04:05Z")
    write(d, "notes.txt", "line one\nline two, changed\nline three\n")
    git(d, "commit", "-q", "-am", "change line two", date="2026-03-04T05:06:07Z")
    k = session(binary, d, "notes.txt")
    try:
        warnings = k.state().get("warnings")
        check(warnings == [], f"the recipe config has no warnings ({warnings})")
        st = k.keys(":blame<ret>")
        msg = st.get("message") or ""
        check(re.fullmatch(r"[0-9a-f]{7,} Ada Lovelace 2026-01-02: first notes", msg) is not None,
              f"blame line 1: hash, author, date, summary ({msg!r})")
        st = k.keys("j<space>B")
        msg = st.get("message") or ""
        check(msg.endswith("Ada Lovelace 2026-03-04: change line two"),
              f"blame line 2 with SPC B: the second commit ({msg!r})")
        k.keys("onew<esc>:w<ret>")
        msg = k.keys(":blame<ret>").get("message") or ""
        check(msg == "not committed yet", f"blame of a line not committed ({msg!r})")
        check(k.text() == "line one\nline two, changed\nnew\nline three\n", "blame changes no text")
    finally:
        k.close()
    write(d, "untracked.txt", "x\n")
    k = session(binary, d, "untracked.txt")
    try:
        st = k.keys(":blame<ret>")
        check(st.get("error") is True and "blame exited" in (st.get("message") or ""),
              f"blame of an untracked file is an error ({st.get('message')!r})")
    finally:
        k.close()


def test_jq(binary, d):
    write(d, "data.json", '{"b": 1, "items": [1, 2]}\n')
    k = session(binary, d, "data.json")
    try:
        k.keys(":jq<ret>")
        check(k.text() == '{\n  "b": 1,\n  "items": [\n    1,\n    2\n  ]\n}\n',
              f"jq pretty-prints the whole buffer ({k.text()!r})")
        k.keys(":jq -c .items<ret>")
        check(k.text() == "[1,2]\n", f"jq -c .items keeps the part, on one line ({k.text()!r})")
        k.keys("u")
        check(k.text().startswith('{\n  "b": 1,'), "one u undoes one jq")
        k.keys(":jq '.items | length'<ret>")
        check(k.text() == "2\n", f"a filter with blanks, quoted as in a shell ({k.text()!r})")
        k.keys("u")
        before = k.text()
        st = k.keys(":jq .[<ret>")
        check(st.get("error") is True and k.text() == before,
              f"a bad filter changes nothing and is an error ({st.get('message')!r})")
    finally:
        k.close()
    write(d, "mixed.txt", 'title\n{"a": [1, 2], "b": "x"}\nend\n')
    k = session(binary, d, "mixed.txt")
    try:
        k.keys("jx:jq .a<ret>")
        check(k.text() == "title\n[\n  1,\n  2\n]\nend\n",
              f"jq on the selected line only ({k.text()!r})")
        k.keys("u")
        st = k.keys("ggx:jq .<ret>")
        check(st.get("error") is True and k.text() == 'title\n{"a": [1, 2], "b": "x"}\nend\n',
              f"a selection that is not JSON changes nothing ({st.get('message')!r})")
    finally:
        k.close()


def test_format(binary, d):
    write(d, "run.sh", 'if [ -n "$1" ]; then\necho  "yes"\n      case $1 in\na) echo a;;\nesac\nfi\n')
    k = session(binary, d, "run.sh")
    try:
        k.keys(":fmt<ret>")
        want = 'if [ -n "$1" ]; then\n  echo "yes"\n  case $1 in\n    a) echo a ;;\n  esac\nfi\n'
        check(k.text() == want, f"shfmt formats a shell script ({k.text()!r})")
        k.keys("u")
        check(k.text().startswith('if [ -n "$1" ]; then\necho  "yes"'), "one u undoes the format")
        k.keys("ggOif then<esc>")
        before = k.text()
        st = k.keys(":fmt<ret>")
        check(st.get("error") is True and k.text() == before,
              f"a script shfmt cannot parse is left as it is ({st.get('message')!r})")
    finally:
        k.close()
    write(d, "conf.json", '{"z":[true,null]}\n')
    k = session(binary, d, "conf.json")
    try:
        k.keys(":fmt<ret>")
        check(k.text() == '{\n  "z": [\n    true,\n    null\n  ]\n}\n', f"format of JSON uses jq ({k.text()!r})")
    finally:
        k.close()
    write(d, "plain.txt", "a  b\n")
    k = session(binary, d, "plain.txt")
    try:
        st = k.keys(":fmt<ret>")
        check(st.get("message") == "no formatter for plain.txt" and k.text() == "a  b\n",
              f"no formatter for another file ({st.get('message')!r})")
    finally:
        k.close()


def test_sort(binary, d):
    write(d, "list.txt", "top\npear\napple\npear\nfig\nbottom\n")
    k = session(binary, d, "list.txt")
    try:
        k.keys("jxxxx:sortu<ret>")
        check(k.text() == "top\napple\nfig\npear\nbottom\n", f"sortu sorts the selected lines ({k.text()!r})")
    finally:
        k.close()


def test_runner(binary, d):
    write(d, "calc.py", "def add(a, b):\n    return a - b\n")
    test_src = ("import unittest\n\nfrom calc import add\n\n\n"
                "class CalcTest(unittest.TestCase):\n"
                "    def test_zero(self):\n"
                "        self.assertEqual(add(0, 0), 0)\n\n"
                "    def test_add(self):\n"
                "        self.assertEqual(add(1, 2), 3)\n")
    write(d, "test_calc.py", test_src)
    k = session(binary, d, "calc.py")
    try:
        st = k.keys(":test<ret>")
        f = st.get("file") or ""
        check(f.endswith("test_calc.py") and st.get("cursor", {}).get("line") == 11,
              f"test opens the failing line (test_calc.py:11): {f}:{st.get('cursor')}")
        check("FAIL: test_add" in (st.get("message") or ""), f"and names the test ({st.get('message')!r})")
        k.keys(":e calc.py<ret>j:s/a - b/a + b/<ret>:w<ret>")
        check(k.text() == "def add(a, b):\n    return a + b\n", f"fixed calc.py ({k.text()!r})")
        st = k.keys("<space>T")
        check(st.get("message") == "tests passed" and (st.get("file") or "").endswith("calc.py"),
              f"SPC T: tests pass, the file stays ({st.get('message')!r})")
    finally:
        k.close()


def main():
    binary = os.path.abspath(sys.argv[1])
    missing = [t for t in ("git", "jq", "shfmt", "python3") if shutil.which(t) is None]
    if missing:
        print(f"  FAIL  missing tools: {', '.join(missing)} (run inside `nix develop`)")
        sys.exit(1)
    test_docs_match()
    for t in (test_blame, test_jq, test_format, test_sort, test_runner):
        d = tempfile.mkdtemp(prefix="kite-recipes-")
        try:
            t(binary, d)
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
