"""The test lists and the version stay in step.

1. Every test file (tests/e2e/test_*.py, the tests/tui programs, the
   tests/bench/*_budget.py budgets) is run by a group of scripts/test.sh.
2. CI runs every group of scripts/test.sh on Linux and macOS.
3. The version in src/Kite/Version.sky is the newest CHANGELOG release with
   `-dev` after it (a build from a checkout), or the release itself on a
   release commit (no `## Unreleased` section), and the release workflow
   refuses a tag with no CHANGELOG heading.
4. The version in sky.toml (the SBOM reads it) is the newest CHANGELOG
   release.

Usage: python3 -B -I tests/e2e/test_lists.py
"""
import glob
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
failures = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures.append(what)


def read(p):
    with open(os.path.join(ROOT, p)) as f:
        return f.read()


def main():
    script = read("scripts/test.sh")
    helpers = {"tests/tui/ptykite.py"}
    tests = sorted(glob.glob("tests/e2e/test_*.py", root_dir=ROOT)
                   + glob.glob("tests/tui/*.py", root_dir=ROOT)
                   + glob.glob("tests/bench/*_budget.py", root_dir=ROOT))
    for t in tests:
        if t in helpers:
            continue
        check(re.search(r"python3 -B -I %s\b" % re.escape(t), script) is not None,
              f"scripts/test.sh runs {t}")

    ci = read(".github/workflows/ci.yml")
    for group in ("unit", "build", "e2e", "pty", "bench"):
        check(re.search(r"scripts/test\.sh %s\b" % group, ci) is not None,
              f"CI runs the {group} group")
    check("ubuntu-latest" in ci and "macos-latest" in ci, "CI runs on Linux and macOS")

    version = re.search(r'^    "([^"]+)"$', read("src/Kite/Version.sky"), re.M).group(1)
    changelog = read("CHANGELOG.md")
    released = re.findall(r"^## v(\d+\.\d+\.\d+)$", changelog, re.M)
    check(bool(released), "CHANGELOG.md has a release heading")
    headings = re.findall(r"^## (.+)$", changelog, re.M)
    if released:
        # A release commit (no Unreleased section) names its release; any
        # other commit names the newest release with -dev after it.
        want = released[0] if "Unreleased" not in headings else released[0] + "-dev"
        check(version == want,
              f"src/Kite/Version.sky says {want} ({version!r})")
        # The SBOM of a release takes its version from sky.toml.
        project = re.search(r'^version = "([^"]+)"$', read("sky.toml"), re.M)
        check(project is not None and project.group(1) == released[0],
              f"sky.toml says {released[0]} ({project and project.group(1)!r})")
    check(all(h == "Unreleased" or re.fullmatch(r"v\d+\.\d+\.\d+", h) for h in headings),
          "each CHANGELOG heading is a version or Unreleased")
    check(headings.count("Unreleased") <= 1 and (not "Unreleased" in headings or headings[0] == "Unreleased"),
          "Unreleased, when there, is the first heading")
    release = read(".github/workflows/release.yml")
    check("CHANGELOG.md" in release and "## v$v" in release,
          "the release workflow refuses a tag with no CHANGELOG heading")

    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
