# Changelog

## Unreleased

- Built with Sky 0.35.8, a patch of the toolchain (flake.nix pins it by
  SHA-256). No change to keys, options or `kite.toml`.

## v0.1.8

- Built with Sky 0.35.5, a patch of the toolchain (flake.nix pins it by
  SHA-256). No change to keys, options or `kite.toml`.

## v0.1.7

- Built with Sky 0.35.4, a patch of the toolchain (flake.nix pins it by
  SHA-256). No change to keys, options or `kite.toml`.

## v0.1.6

- Built with Sky 0.35.3, a patch of the toolchain (flake.nix pins it by
  SHA-256). No change to keys, options or `kite.toml`.

## v0.1.5

- The file picker (`SPC f`, `SPC F`) and the grep picker (`SPC /`) open on
  the same frame as the key and fill while `fd` / `git ls-files` / `find` or
  `rg` / `grep` runs: the title shows `files (shown/total…)` until it ends.
  You can type and move meanwhile. Closing the picker (Esc, Enter, another
  picker) stops the lister and its children. Before, the picker opened only
  once the lister had listed everything: 0.7 s at 1,000,000 files, 7 to
  25 s in a home folder of millions.
- The picker's filter keeps each item's lower-case label, filters what is
  shown when the filter grows, and tests at most 100,000 items an update, so
  a key draws in about 10 ms at 1,000,000 files (it took about 290 ms) and
  the count finishes on the next frames. No item is left out.
- `kite mcp` runs a picker's lister inside the call and answers once it has
  ended, as before; at the call's limit it stops the lister and the picker
  keeps what arrived. The picker in `state` has `scanning`.
- New tests: `tests/tui/picker_stream.py`, `tests/bench/picker_budget.py`
  (300,000 files), `tests/PickerTest.sky`, and lister tests in
  `tests/e2e/test_files.py`.
- `kite mcp` and the release SBOM now state Kite's version. Both said
  `0.1.0` in every release.

## v0.1.4

- Built with Sky 0.35.2, a security patch of the toolchain (flake.nix pins
  it by SHA-256). No change to keys, options or `kite.toml`.
- The first recovery copy of a buffer read without a digest no longer hashes
  the file's text in the key's update: a task hashes it and the copy is
  written when the digest comes. On a 10 MB line a key that came at that
  moment waited 12 to 19 ms on a laptop (#19).
- The long-line budget takes the median of nine `A` keys, as it does for
  every other key: one sample took 50.1 ms once on a macOS runner while the
  median stays at 2 to 7 ms. Under CPU load the scheduler holds any one key
  40 to 60 ms, with no garbage collection near it, so one sample does not
  measure a key (#19).
- The range operator, scan and `type` budgets turn the language server off,
  as the scroll budget does: clangd parsing the 1,000,000-line C file on the
  same cores made `gg=G` take 5.6 s once on a 3-core macOS runner, where it
  takes 2.3 to 3.0 s (#19).

## v0.1.3

- `kite mcp` writes the recovery copy of a large buffer (a long line, or
  more than 100,000 lines) on its own task, and both front ends make the
  copy's text there, not in the key's update. A key that came while the copy
  of a 1,000,000-line file was written waited for the whole copy: about
  100 ms on a laptop and 375 ms once on a Linux runner. It now waits about
  3 ms. Writes and deletes of the recovery store still run one at a time, in
  order, and the end of input waits for them.
- `n` and `N` on a line over 100,000 characters search a window round the
  cursor (it grows until it holds a whole match) instead of listing every
  match of the line: eight `N` with `[0-9]+` on a 10 MB line took 16.6 s and
  now take 8 ms. A pattern with `^`, `$`, `\b`, `\B`, `\A` or `\z` is still
  searched in the whole line (#13).
- The pair keys (`mm`, `mi(`, `ma(`, `md`, `mr`) pass over the lines that
  have neither bracket with one string search a line: `ma(` with no pair on
  200,000 lines took 0.74 s and now takes 0.14 s (#12).
- LSP: Kite follows `$/progress`. The MCP state lists each server's work in
  progress (`busy`), and an empty `gd` answer while the server still works
  (rust-analyzer indexing) says so, not just "no definition found".
- LSP: Kite pulls diagnostics from a server that offers them
  (`textDocument/diagnostic`, rust-analyzer gives its own only that way), after
  each open and change and on `workspace/diagnostic/refresh`, and shows them
  with the pushed ones. A push no longer ends a `diagnostics` wait on such a
  server: the pull for the current copy does.
- LSP: a `publishDiagnostics` older than the diagnostics Kite already has
  for the document (a newer push or a pull answer) is dropped: rust-analyzer
  can send the one for the copy before an edit or an undo after it, which put
  back a diagnostic the edit took away. A push labelled with an older version
  but newer than anything shown is kept (pylsp labels a lint with the version
  from when it was asked for), and only a push for the current copy ends a
  `diagnostics` wait.
- LSP: Kite takes `workspace/semanticTokens/refresh`, so tokens that failed
  while the server loaded its workspace come once it is ready.
- LSP: a "content modified" or "server cancelled" answer is sent again (three
  tries in all) and is not shown as an error.
- A save is durable: the temporary file is flushed to disk (`fsync`) before
  the rename, and the directory after it, so a power loss leaves the old text
  or the new. A file written in place (more than one hard link, a directory
  Kite cannot write) is flushed too. LSP edits to a file that is not open go
  through the same save.
- `:tools` is another name for `:health`.
- A build from a checkout says the last release with `-dev`
  (`0.1.2-dev`, it said `0.1.0-dev`).
- CI runs every test group of `make test` (unit, build, e2e, pty, bench) on
  Linux and macOS, a kill during a save, Kite inside tmux, and `install.sh`
  in clean Ubuntu and Alpine containers on amd64 and arm64.
- New docs: CONTRIBUTING.md, issue and pull request templates,
  docs/versions.md (what a version promises), docs/terminal-checklist.md,
  docs/tutorial.md, docs/from-helix.md, docs/from-vim.md,
  docs/comparison.md, docs/benchmarks.md.
- docs/keys.md: `C-z` suspends (the table said it was not supported).
- A macro that plays itself more than once (`qaj@a@aq`) or with a count
  (`9@a` inside `a`) no longer hangs the editor. A key that fails stops the
  whole play (as in Vim), a count stops when a play changes nothing, and one
  `@` plays at most 100,000 keys. Found by the new random-key test.
- A `[commands]` entry with the name of a built-in command (`format`) never
  ran, and nothing said so. Kite now shows a kite.toml warning that names it.
- A command that prints `open path:line` and a `message` keeps its message
  after the file is read (the file's line count replaced it).
- Tests: `tests/UndoPropertyTest.sky` (random edits, undo all, redo all),
  `tests/e2e/test_random_keys.py` (seeded random keys on 200,000 lines),
  `tests/e2e/test_recipes.py` (the plugin recipes of `docs/recipes.md`).
- `docs/recipes.md`: tested shell-command recipes (git blame of the line, jq
  on the selection, a formatter for a language with no server, sorting
  lines, a test runner that opens the failing line).
- The dev shell has jq and shfmt.

## v0.1.2

- `kite upgrade` replaces the `kite` that is running (its absolute path,
  symlinks resolved), not `~/.local/bin/kite` or `$KITE_INSTALL_DIR/kite`.
  It writes `kite.new` beside it and renames it over the old file. When it
  cannot write that folder it fails with a message that names the path and
  says to re-run the installer. `$KITE_INSTALL_DIR` is for `install.sh` only.
- `kite upgrade` removes its temporary folder after a success and after a
  failure.
- A paste over 1 MiB in Normal mode is one paste and one undo step. The
  terminal delivers such a paste in 1 MiB pieces; Kite joins them, so the
  paste is also line-wise or not by its whole text.
- `kite --health` and `:health`: the program of each tool job (files, grep,
  replace, tags), the language server of each language, the config file and
  its warnings, the key profile and the indent defaults.
- New MCP tool `paste`: a terminal paste, in 1 MiB pieces for a large text.
- Built with Sky 0.34.5.

## v0.1.1

- Key profiles: `[editor] keys = "hybrid"` (the default), `"helix"` or
  `"vim"`.
- The indent unit comes from kite.toml (`[languages.<name>] indent`), then
  `.editorconfig`, then the indent increases in the file, then the usual
  indent of the language. `>` and `<` use it.
- README: a show-and-tell video, a "Why Kite" section, the Quick start keys
  of the hybrid profile, Ctrl-C in the vim profile.
- CI runs every test suite, checks formatting and does a release dry run on
  every pull request.

## v0.1.0

- The first release: a modal terminal editor written in Sky, with language
  servers, shell-command plugins, an MCP driver, `install.sh` and
  `kite upgrade`.
