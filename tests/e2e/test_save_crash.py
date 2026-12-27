"""A save is durable and atomic: a kill during `:w` leaves the old text or
the new, whole, and the data is flushed to disk before the rename.

1. Kill (SIGKILL) `kite mcp` at many points during the save of a 32 MB file,
   from just after `:w` is sent to after the save has ended. After each kill
   the file on disk is exactly the old text or exactly the new text.
2. Where `strace` is on PATH (Linux): the system calls of one save are, in
   order, an fsync of the temporary file, the rename over the file, and an
   fsync of its directory. With KITE_REQUIRE_STRACE=1 (CI on Linux) a
   missing strace is a failure, not a skip.

Usage: python3 -B -I tests/e2e/test_save_crash.py <kite-binary>
"""
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kite_mcp import Kite  # noqa: E402

failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


LINE = "the quick brown fox jumps over the lazy dog 0123456789\n"
OLD = LINE * 600_000  # about 32 MB
NEW = "NEW\n" + OLD


def save_time(binary, work, path):
    """How long one `:w` of the new text takes here (seconds)."""
    with open(path, "w") as f:
        f.write(OLD)
    k = Kite(binary, work, files=[path])
    try:
        k.keys("ggONEW<esc>")
        t = time.monotonic()
        k.keys(":w<ret>")
        took = time.monotonic() - t
    finally:
        k.close()
    with open(path) as f:
        check(f.read() == NEW, "a save with no kill writes the new text")
    return took


def kill_during_save(binary, work, path, delay):
    with open(path, "w") as f:
        f.write(OLD)
    k = Kite(binary, work, files=[path])
    try:
        k.keys("ggONEW<esc>")
        k.next_id += 1
        msg = {"jsonrpc": "2.0", "id": k.next_id, "method": "tools/call",
               "params": {"name": "keys", "arguments": {"keys": ":w<ret>"}}}
        k.proc.stdin.write(json.dumps(msg) + "\n")
        k.proc.stdin.flush()
        time.sleep(delay)
        k.proc.send_signal(signal.SIGKILL)
        k.proc.wait(timeout=10)
    finally:
        try:
            k.proc.kill()
        except Exception:
            pass
    with open(path) as f:
        data = f.read()
    state = "old" if data == OLD else "new" if data == NEW else "BROKEN"
    return state, len(data)


def strace_order(binary, work, path):
    strace = shutil.which("strace")
    if not strace:
        if os.environ.get("KITE_REQUIRE_STRACE") == "1":
            check(False, "strace is on PATH (KITE_REQUIRE_STRACE=1)")
        else:
            print("not run: the system-call order check needs strace (Linux)")
        return
    with open(path, "w") as f:
        f.write("old\n")
    log = os.path.join(work, "..", "strace.log")
    wrapper = os.path.join(work, "..", "kite-strace")
    with open(wrapper, "w") as f:
        f.write("#!/bin/sh\nexec %s -f -qq -y -o %s -e trace=fsync,fdatasync,rename,renameat,renameat2 %s \"$@\"\n"
                % (strace, log, binary))
    os.chmod(wrapper, 0o755)
    k = Kite(wrapper, work, files=[path])
    try:
        k.keys("ggONEW<esc>:w<ret>")
    finally:
        k.close()
    with open(log) as f:
        calls = [ln for ln in f.read().splitlines() if "kite-save-" in ln or os.path.basename(path) in ln
                 or re.search(r"fsync\(\d+<%s>" % re.escape(os.path.realpath(work)), ln)]
    real = os.path.realpath(path)
    rdir = os.path.dirname(real)
    i_sync_tmp = next((i for i, ln in enumerate(calls) if re.match(r".*f(data)?sync\(\d+<[^>]*\.kite-save-\d+>", ln)), None)
    i_rename = next((i for i, ln in enumerate(calls) if "rename" in ln and ".kite-save-" in ln
                     and ('"%s"' % real in ln or '"%s"' % path in ln)), None)
    i_sync_dir = next((i for i, ln in enumerate(calls)
                       if re.match(r".*f(data)?sync\(\d+<%s>\)" % re.escape(rdir), ln)), None)
    for ln in calls:
        print("   " + ln)
    check(i_sync_tmp is not None, "the temporary file is flushed (fsync)")
    check(i_rename is not None, "the temporary file is renamed over the file")
    check(i_sync_dir is not None, "the directory is flushed (fsync) after the rename")
    if None not in (i_sync_tmp, i_rename, i_sync_dir):
        check(i_sync_tmp < i_rename < i_sync_dir, "the order is fsync(temporary file), rename, fsync(directory)")
    with open(path) as f:
        check(f.read() == "NEW\nold\n", "the traced save wrote the new text")


def main():
    binary = os.path.abspath(sys.argv[1])
    seed = int(os.environ.get("KITE_SEED", "20261226"))
    rnd = random.Random(seed)
    d = tempfile.mkdtemp(prefix="kite-save-crash-")
    try:
        work = os.path.join(d, "work")
        os.makedirs(work)
        path = os.path.join(work, "big.txt")
        took = save_time(binary, work, path)
        print(f"one :w of {len(NEW) / 1e6:.1f} MB: {took * 1000:.0f} ms (seed {seed})")
        # Delays from 0 to past the end of a save, so the kill lands before,
        # during and after the write, the fsync and the rename.
        span = max(took * 1.5, 0.05)
        seen = {"old": 0, "new": 0, "BROKEN": 0}
        for n in range(24):
            delay = span * n / 23 if n % 2 == 0 else rnd.uniform(0, span)
            state, size = kill_during_save(binary, work, path, delay)
            seen[state] += 1
            if state == "BROKEN":
                check(False, f"kill after {delay * 1000:.0f} ms: the file is whole ({size} bytes)")
        check(seen["BROKEN"] == 0, f"every kill left the old or the new text whole ({seen['old']} old, {seen['new']} new)")
        strace_order(binary, work, path)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
