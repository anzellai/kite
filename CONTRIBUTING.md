# Contributing to Kite

Thank you for your help. This page says how to build Kite, how to test a
change, and how CI decides if a pull request can merge.

## Questions, bugs and ideas

- A question or a bug: open an issue with the **Bug report** form. Paste the
  output of `kite --version` and `kite --health`, and name your OS and
  terminal.
- An idea for a feature: open an issue with the **Feature request** form.
- A security problem: do not open an issue. See [SECURITY.md](SECURITY.md).

## Set up

Every tool is pinned in `flake.nix` (Sky, Go, rg, fd, sd, the language
servers that the tests use, tmux). Install [Nix](https://nixos.org/download)
with flakes, then:

```sh
nix develop            # a shell with every tool
make build             # kite-out/kite
./kite-out/kite README.md
```

Do not use the host's own `sky` or `go`. The pinned versions are the ones CI
uses.

## Test

```sh
nix develop -c make test                  # every group, one after the other
nix develop -c ./scripts/test.sh e2e      # one group
nix develop -c python3 -B -I tests/e2e/test_files.py kite-out/kite   # one file
```

The groups are `unit`, `build`, `e2e`, `pty` and `bench`.
[docs/testing.md](docs/testing.md) says what each test checks. The `bench`
group holds time and memory budgets. A budget over its limit is a failure.

## Rules for a change

1. **One test for each change.** A bug fix starts with a test that fails
   without the fix. A new key, command or option gets a test that uses it.
   Put a test of the pure core in `tests/*Test.sky`, and a test of keys,
   files or the screen in `tests/e2e/` (through `kite mcp`). Put a test of the
   real terminal in `tests/tui/`.
2. **Every test file is in a group of `scripts/test.sh`.** The test
   `tests/e2e/test_lists.py` fails when a file is in no group.
3. **Format.** Run `sky fmt` on every `.sky` file you change. CI runs
   `sky fmt --check` on every tracked `.sky` file.
4. **Docs.** A change a user can see updates the doc that describes it
   (`docs/keys.md`, `docs/commands.md`, `docs/files.md` and others), and gets a
   line in the `## Unreleased` section of `CHANGELOG.md`.
5. **A failure that comes and goes is a bug.** Do not re-run CI until it is
   green. Find the cause, or open an issue with the link to the failed run.

## How CI decides

`.github/workflows/ci.yml` runs on each pull request:

- `test` on Linux and macOS: the format check and every group of
  `scripts/test.sh` (unit, build, e2e, pty, bench), then a release dry run
  (cross-compile, package, `install.sh`, `kite upgrade --check`).
- `install` on Linux amd64 and arm64, in clean Ubuntu and Alpine containers:
  `install.sh` from the branch against the latest release, then
  `kite --version`, `kite --health` and a save.
- `security`: gitleaks, actionlint, `sky audit` and the licence check.

A pull request merges when every job is green.

## Versions and releases

See [docs/versions.md](docs/versions.md) for what a version number promises.

`src/Kite/Version.sky` says the newest release with `-dev` after it (for
example `0.1.3-dev`). The release commit adds the `## vX.Y.Z` heading to
`CHANGELOG.md` (the `Unreleased` items move under it) and sets
`src/Kite/Version.sky` and `version` in `sky.toml` to `X.Y.Z` (the SBOM
reads `sky.toml`). The first change after it adds `## Unreleased` again and
sets `X.Y.Z-dev` in `Version.sky`. A `vX.Y.Z` tag then runs
`.github/workflows/release.yml`, which refuses a tag with no CHANGELOG
heading. Only the maintainer tags a release.
