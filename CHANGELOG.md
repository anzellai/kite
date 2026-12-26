# Changelog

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
