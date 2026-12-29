# Version numbers

Kite uses [semantic versioning](https://semver.org): `MAJOR.MINOR.PATCH`.
This page says what each kind of release promises about the keys, the
commands, the options in `kite.toml`, the `kite` command line and the
`kite mcp` tools.

## Before 1.0 (now)

- A **patch** (0.1.2 to 0.1.3) fixes bugs. It never stops a `kite.toml` from
  loading, and it does not change what a key or a command does, except to fix
  a bug.
- A **minor** (0.1 to 0.2) can change or remove a key, a command, an option or
  an MCP tool. Each such change is in `CHANGELOG.md` under that release, with
  the old name and the new one, and what to change in a `kite.toml`.
- An option Kite no longer knows is a warning in `kite --health` and on start,
  not an error. Kite still starts.

## From 1.0

- A **patch** only fixes bugs.
- A **minor** only adds: new keys, commands, options and tools. A `kite.toml`
  that works on 1.x works on every later 1.x.
- A **major** (1.x to 2.0) is the only release that can change or remove a
  key, a command, an option, a command-line flag or an MCP tool. Its
  CHANGELOG section lists each change with the old form and the new one.

The key profiles (`hybrid`, `helix`, `vim`) are part of this promise. A fix
that makes a `helix` or `vim` key do what Helix or Vim does is a bug fix.

## Which releases get fixes

Only the latest release. `kite upgrade` installs it. See
[SECURITY.md](../SECURITY.md) for security fixes.

## How it is checked

`tests/e2e/test_lists.py` (in CI) checks that `src/Kite/Version.sky` names the
newest `CHANGELOG.md` release with `-dev` after it, or, on a release commit
(no `## Unreleased` section), the release itself. It also checks that each
heading is a version or `Unreleased`, and that `version` in `sky.toml` (the
SBOM reads it) is the newest release. The release workflow refuses a tag that has no
`## vX.Y.Z` heading in `CHANGELOG.md`.
