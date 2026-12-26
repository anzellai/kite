"""Shared helpers for the key-profile end-to-end tests (test_profile_*.py):
a fresh project with a kite.toml that sets `[editor] keys`, and the runner."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_kite  # noqa: E402
from kite_mcp import Kite  # noqa: E402
from test_kite import eq  # noqa: E402,F401

TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


class Dir:
    def __init__(self, profile, files, extra=""):
        self.dir = tempfile.mkdtemp(prefix="kite-profile-")
        subprocess.run(["git", "init", "-q", self.dir], check=True)
        for name, data in files.items():
            with open(os.path.join(self.dir, name), "w", newline="") as f:
                f.write(data)
        with open(os.path.join(self.dir, "kite.toml"), "w") as f:
            if profile is not None:
                f.write(f'[editor]\nkeys = "{profile}"\n')
            f.write(extra)
        self.cache = tempfile.mkdtemp(prefix="kite-cache-")

    def kite(self, files=()):
        return Kite(test_kite.BINARY, self.dir, files=list(files),
                    config=os.path.join(self.dir, "kite.toml"),
                    env={"XDG_CACHE_HOME": self.cache})

    def read(self, name):
        with open(os.path.join(self.dir, name)) as f:
            return f.read()

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        shutil.rmtree(self.cache, ignore_errors=True)


def text(k):
    return k.text().rstrip("\n")


def sel(s):
    a, h = s["selection"]["anchor"], s["selection"]["head"]
    return ((a["line"], a["col"]), (h["line"], h["col"]))


def edits(profile, cases):
    """Each case: (content, keys, text after). The file is also written with
    :w and read back from disk."""
    for content, keys, want in cases:
        d = Dir(profile, {"a.txt": content + "\n"})
        k = d.kite(["a.txt"])
        try:
            k.keys(keys)
            eq(text(k), want, f"{profile} {content!r} {keys}")
            s = k.keys("<esc>:w<ret>")
            eq(s["mode"], "normal", f"{keys}: back in Normal mode")
            eq(d.read("a.txt").rstrip("\n"), want, f"{keys}: on disk after :w")
        finally:
            k.close()
            d.close()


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
