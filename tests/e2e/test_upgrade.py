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


def run(binary, args, rel, dest, home):
    env = {"PATH": "/usr/bin:/bin", "HOME": home, "KITE_RELEASE_DIR": rel, "KITE_INSTALL_DIR": dest}
    return subprocess.run([binary] + args, env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-upgrade-e2e-")
    try:
        home = os.path.join(d, "home")
        os.makedirs(home)
        dest = os.path.join(d, "bin")
        current = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=20).stdout.split()[-1]
        rel = os.path.join(d, "rel")
        make_release(rel, "v9.9.9", "#!/bin/sh\necho fake kite 9.9.9\n")

        r = run(binary, ["upgrade", "--check"], rel, dest, home)
        check(r.returncode == 0 and f"{current} -> 9.9.9 is available" in r.stdout, f"--check reports the new release ({r.returncode}, {r.stdout!r}, {r.stderr!r})")
        check(not os.path.exists(os.path.join(dest, "kite")), "--check installs nothing")

        r = run(binary, ["upgrade"], rel, dest, home)
        target = os.path.join(dest, "kite")
        check(r.returncode == 0 and f"{current} -> 9.9.9" in r.stdout and target in r.stdout, f"upgrade prints old -> new and where ({r.stdout!r}, {r.stderr!r})")
        out = subprocess.run([target], capture_output=True, text=True, timeout=20).stdout if os.path.exists(target) else ""
        check(out == "fake kite 9.9.9\n", f"the new binary is in place and runs ({out!r})")
        check(oct(os.stat(target).st_mode & 0o777) == "0o755" if os.path.exists(target) else False, "it is executable (0755)")
        check(not os.path.exists(target + ".new"), "no kite.new is left")

        # A release that is the running version: nothing to do.
        same = os.path.join(d, "same")
        make_release(same, "v" + current, "#!/bin/sh\necho same\n")
        r = run(binary, ["update"], same, os.path.join(d, "bin2"), home)
        check(r.returncode == 0 and "is the latest release" in r.stdout and not os.path.exists(os.path.join(d, "bin2", "kite")), f"`kite update` on the latest version changes nothing ({r.stdout!r})")

        # A download whose bytes do not match SHA256SUMS: refused.
        bad = os.path.join(d, "bad")
        make_release(bad, "v9.9.9", "#!/bin/sh\necho bad\n", corrupt=True)
        dest3 = os.path.join(d, "bin3")
        r = run(binary, ["upgrade"], bad, dest3, home)
        check(r.returncode == 1 and "checksum mismatch" in r.stderr, f"a wrong checksum is refused ({r.returncode}, {r.stderr!r})")
        check(not os.path.exists(os.path.join(dest3, "kite")), "and nothing is installed")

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
