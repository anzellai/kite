# Kite

Kite is a modal text editor for the terminal, written in
[Sky](https://github.com/anzellai/sky). It needs no config, its plugins are
shell commands, it finds your language servers on `PATH`, and an AI agent can
drive it over MCP.

[![Kite in 85 seconds: zero config, LSP from PATH, a shell plugin, Vim and Helix habits, and an agent over MCP](docs/media/show-and-tell.gif)](docs/media/show-and-tell.mp4)

85 seconds, captions on screen. [Full-size MP4](docs/media/show-and-tell.mp4).
How it is made: [docs/media/show-and-tell.md](docs/media/show-and-tell.md).

Status: early, before 1.0. Keys and options can still change between releases.
What must work, and how it is checked, before Kite is announced:
[docs/roadmap.md](docs/roadmap.md).

## Why Kite

I use Kite every day. It exists because the editors I used each asked for
something I did not want to give. Each point below has a dated source in
[docs/media/claims.md](docs/media/claims.md).

| The pain | What Kite does |
|---|---|
| **Neovim: a config to maintain.** The reference starter config is a 1,000-line `init.lua`, and plugin managers change (packer.nvim is unmaintained since 2023; Neovim 0.12 added its own, `vim.pack`). | **Zero config.** Every option has a default, so no file is needed. When you want one, it is one small `kite.toml`: colours, a few options, keys and commands. There is no init script to debug after an update. |
| **Helix: no plugins yet.** Helix's plugin system is still an open pull request (since 2023), and the last release is July 2025. | **Plugins are shell commands, as in Kakoune.** A plugin is one line in `[commands]`; it gets the file, cursor and selection, and its output opens a picker, replaces text or opens a file. Use `rg`, `fd`, `sd`, `jq`, or any script you already have. Nothing to install, nothing to keep up. |
| **Heavy IDEs.** VS Code is a desktop app of up to 500 MB on disk, outside the terminal. | **One terminal binary.** It also works over SSH. Language servers just work: Kite starts the usual server for the file's language when it is on `PATH` (gopls, rust-analyzer, pyright, clangd, `sky lsp` and more). |
| **New keys to learn.** A new editor often means new habits. | **Your habits keep working.** Kite selects then acts, as Helix does, and keeps the Vim motions: with nothing selected, `d` `c` `y` wait for a motion (`dd`, `dw`, `ciw`, `3yy`). Or pick a key profile, `hybrid`, `helix` or `vim`, with one line in `kite.toml` ([docs/keys.md](docs/keys.md#profiles-hybrid-helix-or-vim)). |
| **AI agents work beside the editor, not in it.** | **A native MCP driver.** `kite mcp` runs the same editor core headless, so an agent sends keys and sees exactly what the terminal shows: the screen, the buffer, the diagnostics. |
| **Editors crash and lose work.** | **Built in Sky, a language aimed at correctness.** Sky's goal is "if it compiles, it works": no nulls, exhaustive `case`, typed effects, so whole classes of crashes are ruled out when Kite compiles. And when the terminal closes, unsaved buffers go to a private recovery store first. |

**One trade-off, on purpose: highlighting.** Kite has no grammar files and no
tree-sitter. The colours come from the language server's semantic tokens.

- The plus: there is nothing to install or keep up to date. A language has
  full colour as soon as its server is on `PATH`.
- The cost: a language with no server gets only the built-in colouring
  (comments, strings, numbers, brackets, the keywords of common languages,
  Markdown), and a file of an unknown language has no colour. With a server,
  the built-in colours show first and the server's colours replace them when
  it answers.

Details: [docs/highlighting.md](docs/highlighting.md).

## What you get

- Keys: Helix-style select-then-act, with the Vim motions that read better,
  or a `helix` or `vim` profile for the keys your hands already know.
  Counts, macros (`3@a`), block select (`C-v`), soft wrap, auto-pairs, and a
  `:` and `/` history with Tab completion. The full table is in
  [docs/keys.md](docs/keys.md).
- Search, file finding and replace go to fast system tools (`fd`, `rg`, `sd`).
  A plugin is a shell line in `kite.toml` ([docs/commands.md](docs/commands.md)).
- Language servers: diagnostics, go to definition, references, hover, rename,
  code actions, symbols, completion, signature help and format on save
  ([docs/lsp.md](docs/lsp.md)).
- Highlighting with no grammar files: colours from the language server's
  semantic tokens, else a small built-in colouring
  ([docs/highlighting.md](docs/highlighting.md)).
- Long lines stay fast: a line of megabytes (a minified file, a one-line JSON
  dump) is held in pieces, so a key reads and copies only the part it needs
  ([docs/files.md](docs/files.md#long-lines)).
- An MCP driver for agents and scripts ([docs/mcp.md](docs/mcp.md)).

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/anzellai/kite/main/install.sh | sh
```

macOS and Linux on amd64 and arm64, glibc or musl (the binary is static). On
Windows, run it inside WSL 2: WSL is Linux to the script and to Kite. The
script downloads the latest release, checks its SHA-256 against the
release's `SHA256SUMS`, and installs `~/.local/bin/kite` (or
`$KITE_INSTALL_DIR/kite`). When the GitHub CLI is installed it also checks the
build provenance (`gh attestation verify`); it does not need it.

`kite upgrade` (or `kite update`) fetches the latest release, checks it the
same way and replaces the `kite` that is running (wherever it is, symlinks
resolved; `$KITE_INSTALL_DIR` is for `install.sh` only). It prints the old and
the new version and leaves no temporary files. When it cannot write the
running binary's folder it says so and names the path: re-run the installer
then. `kite upgrade --check` only reports.

`kite --health` (`:health` or `:tools` in the editor) lists what Kite found: the program
for each tool job (files, grep, replace, tags), the language server for each
language, the config file and its warnings, the key profile and the indent
defaults.
`kite --version` prints the version of the release (the last release and
`-dev`, for example `0.1.2-dev`, for a build from a checkout).

With Nix, no install is needed:

```sh
nix run github:anzellai/kite -- README.md   # first run builds into ~/.cache/kite
```

From source: see [Build and test](#build-and-test).

### Verify a download

```sh
sha256sum -c --ignore-missing SHA256SUMS            # macOS: shasum -a 256 -c --ignore-missing SHA256SUMS
gh attestation verify kite-linux-amd64.tar.gz -R anzellai/kite
cosign verify-blob --bundle SHA256SUMS.sigstore.json \
  --certificate-identity-regexp '^https://github.com/anzellai/kite/' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com SHA256SUMS
```

Each release also carries the SBOM of the Go modules linked into Kite
(`kite-<tag>.sbom.cdx.json`, CycloneDX, and `kite-<tag>.sbom.spdx.json`,
SPDX). Security reports: [SECURITY.md](SECURITY.md).

## Quick start

```sh
kite notes.md          # a file
kite src/main.go:42    # a file at a line
kite .                 # the file tree of a directory
```

These are the default keys (the `hybrid` profile). For Helix's or Vim's own
keys, see [Keys: hybrid, helix or vim](#keys-hybrid-helix-or-vim).

- `SPC ?` lists every key. `i` `a` `o` enter Insert mode, Esc leaves it.
- `w` `b` `e`, `f` `t`, `gg` `G`, `/` and `n` move as in Vim. `x` selects a
  line, `d` `c` `y` act on the selection, or wait for a Vim motion with
  nothing selected (`dd`, `dw`, `ciw`, `3yy`).
- `SPC f` finds a file (`fd`), `SPC /` searches (`rg`), `gd` goes to a
  definition, `K` shows hover, `u` / `U` undo and redo.
- `:w` writes, `:q` quits (it refuses while a buffer has unsaved changes;
  `:q!` drops them). Ctrl-Z suspends to the shell, `fg` comes back.

The full table: [docs/keys.md](docs/keys.md).

More docs: a first session in [docs/tutorial.md](docs/tutorial.md), notes for
[Helix users](docs/from-helix.md) and [Vim users](docs/from-vim.md), how Kite
compares with Helix, Neovim and Kakoune ([docs/comparison.md](docs/comparison.md)),
and measured start-up, key latency and memory
([docs/benchmarks.md](docs/benchmarks.md)).

## Keys: hybrid, helix or vim

Keep the keys your hands know. One line in `kite.toml` picks the profile:

```toml
[editor]
keys = "vim"   # hybrid (the default), helix or vim
```

- `hybrid`: Kite's own keys, as above. Helix's select-then-act, and Vim
  operators when nothing is selected.
- `helix`: Helix's default keymap. `w` selects, `d` `c` `y` act on the
  selection, no `dd` / `dw` grammar, the `g` `m` `z` and space menus.
- `vim`: Vim's Normal mode. Motions move the cursor, `d` `c` `y` wait for a
  motion or a text object (`dw`, `ciw`, `3dd`), `x` `s` `D` `C`, Visual
  (`v`), Visual Line (`V`) and Visual Block (`C-v`), `u` and `C-r`. Kite's
  pickers, file tree and language server keys are on the space leader
  (`SPC f f`, `SPC f g`, `SPC e`, `SPC r n`, `SPC c a`) and Neovim's `gd`,
  `grr`, `K`, `[d`.

The commands, registers, counts, undo and `.` are the same in all three. Your
`[keys.normal]` lines apply on top of the profile. `:keys` lists the keys of
the profile in use. The three tables, and the keys of Helix and Vim that Kite
has no command for: [docs/keys.md](docs/keys.md#profiles-hybrid-helix-or-vim).

## Ctrl-C and signals

Ctrl-C never quits and never drops changes. In Insert mode it leaves Insert,
like Esc (the Vim habit). In Normal mode it toggles the line comment of the
selected lines (the Helix habit; `gcc` and `gc` do the same, Vim style). In
the `vim` profile it is Esc in Normal mode too, and `gcc` comments.
Quitting is `:q`, `:q!`, `:qa`, `:qa!`, `:wq`, `:x`, or `:wqa` / `:xa`
(write every buffer, then quit). `:wa` writes every buffer and `:ls` lists
them.

Ctrl-C is a key in every terminal (no terminal protocol is needed). Ctrl-Z
suspends Kite to the shell; `fg` brings it back, and a file changed meanwhile
is read again at once.

When the terminal tab closes (SIGHUP), on a `kill` (SIGTERM) or a SIGINT from
outside the terminal (`kill -INT`), Kite first writes every buffer with
unsaved changes to its copy in the recovery store (`~/.cache/kite/recover/`,
readable only by you, never beside the file), prints where (when the terminal is
still there), and exits with status 129, 143 or 130. Kite also keeps that
copy while you edit (1 second after the last change). The next `kite` on the
file offers `:recover` ([docs/files.md](docs/files.md#recovery-files)).
Nothing is lost.

## Configuration

`--config FILE`, else `$KITE_CONFIG`, else `$XDG_CONFIG_HOME/kite/kite.toml`,
else `~/.config/kite/kite.toml`. [kite.toml.example](kite.toml.example) has
every option with its default:

```toml
[theme]
background = "#1e1e2e"

[editor]
tab-width = 4
line-numbers = "relative"   # relative, absolute or off
scrolloff = 3
format-on-save = true
key-timeout = 300           # ms an Insert-mode sequence waits for its next key
keys = "hybrid"             # key profile: hybrid, helix or vim

[lsp.python]                # only to change the built-in servers
command = "pylsp"

[keys.normal]
"C-s" = ":w"
"space u" = ":upper"

[keys.insert]
"j k" = "normal_mode"       # Vim's "jk to escape"

[commands]
upper = 'echo replace; tr a-z A-Z'

[languages.ini]             # only to change a comment token (C-c, gc)
comment = ";"
```

A bad value shows a warning at start-up and keeps the default. Start-up
shows the first warning; `:messages` lists every one, and the full text of
errors that the status line only names (a language server's own error).

A file with a NUL byte in its first 8 KB opens as binary: read-only, with a
warning. `:w` still writes it, byte for byte.

Files: CRLF files keep their line ending (the status line shows `CRLF`), the
indent style comes from kite.toml, `.editorconfig` or the file (tabs in Go and
Makefiles; `:set` shows which), writes are atomic
(temporary file and rename, keeping the mode, symlinks and hard links), `:w`
refuses a file another program changed (`:w!`, `:reload`; a buffer with no
unsaved changes reloads by itself), and every unsaved buffer has a copy in a
recovery store readable only by you, one per Kite instance, so a closed terminal loses at
most a second of typing, also while an older copy is still on offer
(`:recover`). A second Kite on the same file says so and never touches the
first one's copy. Details: [docs/files.md](docs/files.md).

## Plugins: shell commands

`:name args` runs a `[commands]` entry with `sh -c`. The command gets
`KITE_FILE KITE_DIR KITE_LINE KITE_COL KITE_SELECTION KITE_WORD KITE_ARGS`,
and the selection (or the whole buffer) on standard input. Its first output
line decides what happens: `pick` (the rest is a picker list of
`path[:line[:col]]`), `replace` (the rest replaces the selection or buffer), or
else lines of `open path[:line]` and `message text`. Details:
[docs/commands.md](docs/commands.md).

## Driving Kite over MCP

`kite mcp [--config FILE] [FILES...]` runs the same editor core headless and
speaks MCP on stdin and stdout, so an agent or a script can drive it and see
exactly what the terminal shows. Tools: `open`, `keys`, `type`, `paste`,
`state`, `buffer`, `screen`, `command`, `close`, `diagnostics`. To use it from an MCP
client, register the command `kite mcp` as a stdio server. From a script:

```sh
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"keys","arguments":{"keys":"xd:w<ret>"}}}' | kite mcp notes.txt
```

That deletes the first line of `notes.txt` and writes the file. Every tool,
its arguments and the state it returns: [docs/mcp.md](docs/mcp.md).

## Build and test

All tools are pinned in `flake.nix` (Sky, Go, fd, rg, sd, git, Python), so the
host's own versions do not matter.

```sh
nix develop -c ./scripts/run.sh README.md        # build if needed, then edit
nix develop -c ./scripts/build.sh                # build only: kite-out/kite
nix develop -c make test                          # every test
```

There is no `nix build` package yet: the Sky build fetches Go modules, which a
Nix sandbox does not allow. Build inside `nix develop` as above. `nix run .`
works round this: on its first run it copies the source to
`~/.cache/kite/<source hash>/`, builds there with the pinned tools, and runs
that binary with the pinned tools (fd, rg, sd, gopls) first on `PATH`.
`scripts/install.sh` builds and copies the binary to `~/.local/bin/kite`
(`$KITE_INSTALL_DIR` changes the directory).

`kite DIR` (and `kite .`, `:e DIR`) opens the file tree rooted at the
directory, as `hx .` and `nvim .` do. The file picker (SPC f) and grep
(SPC /) then search under that directory.

`kite --help` and `kite --version` print and exit, with or without a terminal.
Without a terminal (stdin a pipe or a file) `kite FILE` says to use
`kite mcp`.

`nix develop -c make test` runs every test, one after the other: Sky unit
tests, `kite mcp` end-to-end tests, language servers, the terminal UI in a
pty, and time and memory budgets. The list: [docs/testing.md](docs/testing.md).

CI (`.github/workflows/ci.yml`) runs every group of `make test` (unit, build,
e2e, pty, bench) on Linux and macOS for each push to `main` and each pull
request. A budget over its limit fails the run. It also runs `install.sh` in
clean Ubuntu and Alpine containers on amd64 and arm64, and the security checks
(`sky audit` with govulncheck and OSV, `sky audit --licences`, gitleaks,
actionlint; `scripts/ci/security.sh`). A `v*` tag runs
`.github/workflows/release.yml`: the same checks, one build with the pinned
tools, the emitted Go cross-compiled for darwin-arm64, darwin-amd64,
linux-amd64 and linux-arm64, `install.sh` tested on Linux and macOS, then the
release with the tarballs, `SHA256SUMS` (signed with keyless cosign),
`VERSION`, the SBOMs and their attestations.

To send a change, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Layout

| Path | What |
|---|---|
| `src/Kite/Editor.sky` | the core: model, messages, `update` (no IO; returns effects) |
| `src/Kite/Buffer.sky` | chunked line buffer |
| `src/Kite/Selection.sky`, `Motion.sky` | positions, ranges, motions, text objects |
| `src/Kite/Indent.sky` | indent rules by language (Enter, `o`, `O`, closing words, comments, lists) |
| `src/Kite/IndentStyle.sky` | the indent unit of a file: detection, language defaults, `.editorconfig` |
| `src/Kite/Render.sky` | the screen as a pure function of the model |
| `src/Kite/Config.sky`, `Toml.sky`, `Keymap.sky` | config, TOML subset, keys |
| `src/Kite/Picker.sky`, `Tree.sky` | picker and file tree |
| `src/Kite/Effects.sky` | performs effects (files: atomic writes, stamps, recovery files; shell, directory lists, project roots) |
| `src/Kite/Lsp/*.sky` | LSP: framing, the server table, messages, edits, spawning |
| `src/Kite/Mcp.sky`, `src/Main.sky` | the MCP front end and the terminal front end |
| `src/Kite/Upgrade.sky`, `src/Kite/Version.sky`, `install.sh` | `kite upgrade`, the version a release stamps, the install script |
| `src/Kite/Health.sky` | `kite --health` and `:health`: the tools, servers, config and keys Kite found |

## Known limits

- One selection (no multiple cursors), one window (no `:vs` / `:sp` splits;
  the command says so).
- Clusters are simplified: a base character with its combining marks
  (U+0300-036F, U+1AB0-1AFF, U+1DC0-1DFF, U+20D0-20FF, U+FE20-FE2F), variation
  selectors, skin tone modifiers and ZWJ emoji sequences are one cell; other
  grapheme rules (Hangul jamo, regional-indicator flags, Indic scripts) are not
  applied. Wide characters use the usual East Asian Wide ranges, not the full
  Unicode table.
- A file with more than one hard link is written in place, so that write is
  not atomic ([docs/files.md](docs/files.md#writes)). Every other write is
  atomic and flushed to disk.
- A scratch buffer (no file name) has no recovery file while you edit (a
  SIGHUP, SIGTERM or outside SIGINT still saves it to the store).
- The terminal loop waits 10 ms after Esc before it acts on it (the Sky
  runtime tells Esc from Alt sequences that way; `App.withEscapeTimeout`).
- A frame that changed is written whole: the Sky terminal painter writes only
  the changed rows, but ends each with an erase that would clear the cursor's
  line after the cursor placement, so Kite asks for a full repaint then. An
  unchanged frame writes nothing.
- LSP: whole documents are sent on a change (no incremental sync; a large
  document at most every 250 ms while you type); no inlay hints or workspace
  symbol search yet; snippet completions are inserted as plain text.
- Highlighting has no grammar files ([docs/highlighting.md](docs/highlighting.md)):
  semantic tokens from the language server, else a built-in colouring of
  each line on its own (comments, strings, numbers, brackets).

## Questions, bugs and versions

- Questions and bug reports: [GitHub issues](https://github.com/anzellai/kite/issues/new/choose).
  The bug form asks for `kite --version`, `kite --health`, the OS and the
  terminal.
- Security problems: report them privately ([SECURITY.md](SECURITY.md)).
- What a version number promises: [docs/versions.md](docs/versions.md).
  Before 1.0, a minor release can change keys and options, and the CHANGELOG
  says how.
- Terminals checked so far: [docs/terminal-checklist.md](docs/terminal-checklist.md).

## Licence

Apache License 2.0, the same as Sky. See [LICENSE](LICENSE).
