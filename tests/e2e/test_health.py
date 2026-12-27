"""`kite --health` and `:health`: the tools, language servers, config file,
config warnings, key profile and indent defaults, in a fixed layout.

Usage: python3 -B -I tests/e2e/test_health.py <kite-binary>
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kite_mcp import Kite  # noqa: E402

failures = []


def check(cond, what):
    print(("  ok    " if cond else "  FAIL  ") + what, flush=True)
    if not cond:
        failures.append(what)


def shim(bindir, name):
    p = os.path.join(bindir, name)
    with open(p, "w") as f:
        f.write("#!/bin/sh\nexit 0\n")
    os.chmod(p, 0o755)
    return p


def section(text, title):
    """The lines of one section (after its title, up to a blank line)."""
    lines = text.split("\n")
    i = lines.index(title)
    out = []
    for l in lines[i + 1:]:
        if l == "":
            break
        out.append(l)
    return out


def main():
    binary = os.path.abspath(sys.argv[1])
    d = tempfile.mkdtemp(prefix="kite-health-")
    try:
        d = os.path.realpath(d)
        bindir = os.path.join(d, "bin")
        os.makedirs(bindir)
        rg = shim(bindir, "rg")
        gopls = shim(bindir, "gopls")
        shim(bindir, "my-pyls")
        cfg = os.path.join(d, "kite.toml")
        with open(cfg, "w") as f:
            f.write('[editor]\nkeys = "vim"\ntab-width = 8\nno-such-key = 1\n\n'
                    '[lsp.rust]\nenabled = false\n\n[lsp.python]\ncommand = "my-pyls"\n\n'
                    '[languages.sky]\nindent = 4\n')
        env = {"PATH": bindir, "HOME": d}
        r = subprocess.run([binary, "--health", "--config", cfg], env=env, capture_output=True, text=True, timeout=30)
        out = r.stdout
        print(out)
        check(r.returncode == 0, f"kite --health exits 0 ({r.returncode}, {r.stderr!r})")
        check(out.startswith("kite ") and out.split("\n")[0].endswith(" health"), "the first line names kite and its version")
        check(section(out, "config") == ["  " + cfg], "the config file path")
        warn = section(out, "config warnings")
        check(len(warn) >= 1 and any("no-such-key" in w for w in warn), f"the config warning ({warn})")
        check(section(out, "keys") == ["  vim"], "the key profile")
        ind = section(out, "indent")
        check(ind[0].split() == ["tab-width", "8"], f"the tab width ({ind[0]!r})")
        check("sky 4" in ind[1], f"the kite.toml indent ({ind[1]!r})")
        check("go tab" in ind[2] and "python 4" in ind[2], f"the language defaults ({ind[2]!r})")
        tools = section(out, "tools")
        names = [t.split()[0] for t in tools]
        check(names == ["files", "grep", "replace", "tags"], f"the four tool jobs in order ({names})")
        check(tools[1].split()[1:3] == ["rg", rg], f"grep finds rg on PATH ({tools[1]!r})")
        check("not found (tried fd, git, find)" in tools[0], f"files: none on PATH ({tools[0]!r})")
        check("not found (tried sd)" in tools[2], f"replace: no sd ({tools[2]!r})")
        servers = {l.split()[0]: l for l in section(out, "language servers")}
        check(servers["go"].split()[1:3] == ["gopls", gopls], f"go: gopls found ({servers['go']!r})")
        check("off (kite.toml)" in servers["rust"], f"rust: off in kite.toml ({servers['rust']!r})")
        check("my-pyls" in servers["python"] and "(kite.toml)" in servers["python"], f"python: the kite.toml server ({servers['python']!r})")
        check("not found" in servers["c"], f"c: not found ({servers.get('c')!r})")

        r2 = subprocess.run([binary, "--health", "--config", cfg], env=env, capture_output=True, text=True, timeout=30)
        check(r2.stdout == out, "the report is stable (the same twice)")

        r = subprocess.run([binary, "--health"], env={"PATH": bindir, "HOME": os.path.join(d, "nohome")}, capture_output=True, text=True, timeout=30)
        check(r.returncode == 0 and section(r.stdout, "config") == ["  none (defaults)"] and section(r.stdout, "keys") == ["  hybrid"], f"no config: the defaults ({r.stdout[:200]!r})")
        r = subprocess.run([binary, "--health", "--config", os.path.join(d, "missing.toml")], env=env, capture_output=True, text=True, timeout=30)
        check(r.returncode == 1 and "missing.toml" in r.stderr, f"a missing --config file is an error ({r.returncode}, {r.stderr!r})")

        # :health in the editor: the same report, in a picker.
        work = os.path.join(d, "work")
        os.makedirs(work)
        k = Kite(binary, work, config=cfg, env={"PATH": bindir + ":/usr/bin:/bin"})
        try:
            k.call("command", command="health")
            st = k.state()
            picker = st.get("picker") or {}
            check(picker.get("title") == "health", f":health opens the health picker ({picker.get('title')!r})")
            screen = k.call("screen")
            text = screen["text"] if isinstance(screen, dict) else screen
            check("health" in text and "config" in text, ":health shows the report")
            k.keys("<esc>")
            k.call("command", command="tools")
            picker = (k.state().get("picker") or {})
            check(picker.get("title") == "health", f":tools is another name for :health ({picker.get('title')!r})")
        finally:
            k.close()
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
