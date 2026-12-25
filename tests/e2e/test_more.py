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
