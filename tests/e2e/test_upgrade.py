"""`kite upgrade` / `kite update` against a local fake release
($KITE_RELEASE_DIR): no network.

Usage: python3 -B -I tests/e2e/test_upgrade.py <kite-binary>
"""
import hashlib
import io
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile

failures = []


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what, flush=True)
    if not cond:
        failures.append(what)


def asset():
    osname = {"Darwin": "darwin", "Linux": "linux"}[platform.system()]
    arch = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}[platform.machine().lower()]
    return f"kite-{osname}-{arch}.tar.gz"


def make_release(d, version, script, corrupt=False):
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "VERSION"), "w") as f:
        f.write(version + "\n")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        data = script.encode()
        info = tarfile.TarInfo("kite")
        info.size = len(data)
        info.mode = 0o755
        t.addfile(info, io.BytesIO(data))
    raw = buf.getvalue()
    with open(os.path.join(d, asset()), "wb") as f:
        f.write(raw + (b"x" if corrupt else b""))
    with open(os.path.join(d, "SHA256SUMS"), "w") as f:
        f.write(f"{hashlib.sha256(raw).hexdigest()}  {asset()}\n")
        f.write(f"{'0' * 64}  kite-other-thing.tar.gz\n")


def run(binary, args, rel, dest, home, tmp):
    env = {"PATH": "/usr/bin:/bin", "HOME": home, "KITE_RELEASE_DIR": rel, "KITE_INSTALL_DIR": dest, "TMPDIR": tmp}
    return subprocess.run([binary] + args, env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)


def snapshot(root):
    """Every path under root with its size and mtime (what must not change)."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for n in dirnames + filenames:
            p = os.path.join(dirpath, n)
            st = os.lstat(p)
            out[p] = (st.st_size, st.st_mtime_ns)
    return out


def copy_of(binary, d, name):
    """A copy of kite in its own folder, to run and be replaced."""
    folder = os.path.join(d, name)
    os.makedirs(folder)
    path = os.path.join(folder, "kite")
    shutil.copy2(binary, path)
    return path


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-upgrade-e2e-")
    try:
        home = os.path.join(d, "home")
        # Decoys: the default install path and $KITE_INSTALL_DIR hold a kite
        # that `kite upgrade` must never touch.
        os.makedirs(os.path.join(home, ".local", "bin"))
        with open(os.path.join(home, ".local", "bin", "kite"), "w") as f:
            f.write("decoy home\n")
        dest = os.path.join(d, "bin")
        os.makedirs(dest)
        with open(os.path.join(dest, "kite"), "w") as f:
            f.write("decoy install dir\n")
        tmp = os.path.join(d, "tmp")
        os.makedirs(tmp)
        current = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=20).stdout.split()[-1]
        rel = os.path.join(d, "rel")
        make_release(rel, "v9.9.9", "#!/bin/sh\necho fake kite 9.9.9\n")
        guarded = {**snapshot(home), **snapshot(dest), **snapshot(rel)}

        mine = copy_of(binary, d, "run1")
        before = open(mine, "rb").read()
        r = run(mine, ["upgrade", "--check"], rel, dest, home, tmp)
        check(r.returncode == 0 and f"{current} -> 9.9.9 is available" in r.stdout, f"--check reports the new release ({r.returncode}, {r.stdout!r}, {r.stderr!r})")
        check(open(mine, "rb").read() == before, "--check installs nothing")
        check(os.listdir(tmp) == [], f"--check leaves no temporary folder ({os.listdir(tmp)})")

        r = run(mine, ["upgrade"], rel, dest, home, tmp)
        check(r.returncode == 0 and f"{current} -> 9.9.9" in r.stdout and os.path.realpath(mine) in r.stdout, f"upgrade prints old -> new and the running path ({r.stdout!r}, {r.stderr!r})")
        out = subprocess.run([mine], capture_output=True, text=True, timeout=20).stdout
        check(out == "fake kite 9.9.9\n", f"the running copy is replaced and runs ({out!r})")
        check(oct(os.stat(mine).st_mode & 0o777) == "0o755", "it is executable (0755)")
        check(os.listdir(os.path.dirname(mine)) == ["kite"], f"no kite.new is left ({os.listdir(os.path.dirname(mine))})")
        check(os.listdir(tmp) == [], f"no temporary folder is left ({os.listdir(tmp)})")
        check({**snapshot(home), **snapshot(dest), **snapshot(rel)} == guarded, "~/.local/bin/kite, $KITE_INSTALL_DIR and the release are not touched")

        # Run through a symlink: the file it points at is replaced, the link stays.
        real = copy_of(binary, d, "run2")
        links = os.path.join(d, "links")
        os.makedirs(links)
        link = os.path.join(links, "kite")
        os.symlink(real, link)
        r = run(link, ["upgrade"], rel, dest, home, tmp)
        check(r.returncode == 0 and os.path.islink(link) and open(real).read() == "#!/bin/sh\necho fake kite 9.9.9\n", f"through a symlink the target file is replaced, the link stays ({r.stdout!r}, {r.stderr!r})")

        # A running binary in a folder Kite cannot write: a clear error.
        ro = copy_of(binary, d, "readonly")
        os.chmod(os.path.dirname(ro), 0o555)
        try:
            r = run(ro, ["upgrade"], rel, dest, home, tmp)
            check(r.returncode == 1 and f"cannot replace {os.path.realpath(ro)}" in r.stderr and "install.sh" in r.stderr, f"an unwritable folder fails naming the path and the installer ({r.returncode}, {r.stderr!r})")
            check(open(ro, "rb").read() == before and os.listdir(os.path.dirname(ro)) == ["kite"], "and the binary is unchanged")
            check(os.listdir(tmp) == [], f"a failed upgrade leaves no temporary folder ({os.listdir(tmp)})")
        finally:
            os.chmod(os.path.dirname(ro), 0o755)

        # A release that is the running version: nothing to do.
        same = os.path.join(d, "same")
        make_release(same, "v" + current, "#!/bin/sh\necho same\n")
        mine = copy_of(binary, d, "run3")
        r = run(mine, ["update"], same, dest, home, tmp)
        check(r.returncode == 0 and "is the latest release" in r.stdout and open(mine, "rb").read() == before, f"`kite update` on the latest version changes nothing ({r.stdout!r})")

        # A download whose bytes do not match SHA256SUMS: refused.
        bad = os.path.join(d, "bad")
        make_release(bad, "v9.9.9", "#!/bin/sh\necho bad\n", corrupt=True)
        r = run(mine, ["upgrade"], bad, dest, home, tmp)
        check(r.returncode == 1 and "checksum mismatch" in r.stderr, f"a wrong checksum is refused ({r.returncode}, {r.stderr!r})")
        check(open(mine, "rb").read() == before, "and nothing is installed")
        check(os.listdir(tmp) == [], f"and no temporary folder is left ({os.listdir(tmp)})")
        check({**snapshot(home), **snapshot(dest), **snapshot(rel)} == guarded, "the decoys are still not touched")

        # install.sh from the same kind of release directory.
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "install.sh")
        dest4 = os.path.join(d, "bin4")
        env = {"PATH": "/usr/bin:/bin", "HOME": home, "KITE_RELEASE_DIR": rel, "KITE_INSTALL_DIR": dest4}
        make_release(rel, "v9.9.9", "#!/bin/sh\necho kite 9.9.9\n")
        r = subprocess.run(["sh", script], env=env, capture_output=True, text=True, timeout=60)
        check(r.returncode == 0 and "installed kite 9.9.9" in r.stdout and "add it to PATH" in r.stdout, f"install.sh installs and prints the PATH hint ({r.returncode}, {r.stdout!r}, {r.stderr!r})")
        dest5 = os.path.join(d, "bin5")
        env["KITE_INSTALL_DIR"] = dest5
        env["KITE_RELEASE_DIR"] = bad
        r = subprocess.run(["sh", script], env=env, capture_output=True, text=True, timeout=60)
        check(r.returncode == 1 and "checksum mismatch" in r.stderr and not os.path.exists(os.path.join(dest5, "kite")), f"install.sh refuses a wrong checksum ({r.stderr!r})")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
