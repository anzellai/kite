# Kite

Kite is a modal text editor for the terminal, written in Sky. It is private
for now.

- Keys: Helix-style select-then-act, with the Vim motions that read better.
  With nothing selected, `d` `c` `y` wait for a Vim motion (`dd`, `dw`,
  `ciw`, `3yy`); with a selection they act on it at once. Counts, macros
  (`3@a`), block select (`C-v`), soft wrap, auto-pairs, and a `:` and `/`
  history with Tab completion. The full table is in
  [docs/keys.md](docs/keys.md).
- No plugin runtime and no init script. Search, file finding and replace go to
  fast system tools (`fd`, `rg`, `sd`). A plugin is a shell line in
  `kite.toml` ([docs/commands.md](docs/commands.md)).
- One config file, only colours, a few editor options, keys and commands.
  Everything has a default, so no file is needed.
- An MCP driver (`kite mcp`) runs the same editor core headless, so an agent or
  a script can drive it and see exactly what the terminal shows.

- Language servers just work, as in Helix: Kite starts the usual server for
  the file's language when it is on `PATH` (gopls, rust-analyzer, pyright,
  `sky lsp`, clangd and more). Diagnostics, go to definition, references,
  hover, rename, code actions, symbols, completion, signature help and format
  on save. Details: [docs/lsp.md](docs/lsp.md).
- Highlighting with no grammar files: colours from the language server's
  semantic tokens, else a small built-in colouring
  ([docs/highlighting.md](docs/highlighting.md)).
- Long lines stay fast: a line of megabytes (a minified file, a one-line JSON
  dump) is held in pieces, so a key reads and copies only the part it needs
  ([docs/files.md](docs/files.md#long-lines)).

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/anzellai/kite/main/install.sh | sh
```

macOS and Linux on amd64 and arm64 (on Windows, run it inside WSL). It
downloads the latest release, checks its SHA-256 against the release's
`SHA256SUMS`, and installs `~/.local/bin/kite` (or `$KITE_INSTALL_DIR/kite`).
While the repository is private, the download needs the GitHub CLI signed in
(`gh auth login`); the script uses `gh release download` then, and never reads
a token.

`kite upgrade` (or `kite update`) installs the latest release the same way and
prints the old and the new version; `kite upgrade --check` only reports.
`kite --version` prints the version the release was built as (`0.1.0-dev` for
a build from a checkout).

Releases: a `v*` tag runs `.github/workflows/release.yml`, which builds once
with the pinned tools, cross-compiles the emitted Go for darwin-arm64,
darwin-amd64, linux-amd64 and linux-arm64, tests `install.sh` and the binary on
Linux and macOS, and publishes `kite-<os>-<arch>.tar.gz`, `SHA256SUMS` and
`VERSION`. `.github/workflows/ci.yml` runs the build, the unit tests and the
`kite mcp` end-to-end tests on Linux and macOS for each push to `main` and each
pull request.

## Try it

```sh
nix run . -- README.md                  # first run builds into ~/.cache/kite
nix develop -c ./scripts/run.sh src/Main.sky
nix develop -c ./scripts/install.sh     # then: kite file.go (~/.local/bin/kite)
```

`SPC ?` lists every key. `:q` quits (it refuses while a buffer has unsaved
changes; `:q!` drops them). Ctrl-C never drops changes: see below.

## Build and run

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

## Ctrl-C

Ctrl-C never quits and never drops changes. In Insert mode it leaves Insert,
like Esc (the Vim habit). In Normal mode it toggles the line comment of the
selected lines (the Helix habit; `gcc` and `gc` do the same, Vim style).
Quitting is `:q`, `:q!`, `:qa`, `:qa!`, `:wq`, `:x`, or `:wqa` / `:xa`
(write every buffer, then quit). `:wa` writes every buffer and `:ls` lists
them.

Ctrl-C is a key in every terminal (no terminal protocol is needed). Ctrl-Z
suspends Kite to the shell; `fg` brings it back, and a file changed meanwhile
is read again at once.

When the terminal tab closes (SIGHUP), on a `kill` (SIGTERM) or a SIGINT from
outside the terminal (`kill -INT`), Kite first writes every buffer with
unsaved changes to its copy in the recovery store (`~/.cache/kite/recover/`,
private to you, never beside the file), prints where (when the terminal is
still there), and exits with status 129, 143 or 130. Kite also keeps that
copy while you edit (1 second after the last change). The next `kite` on the
file offers `:recover` ([docs/files.md](docs/files.md#recovery-files)).
Nothing is lost.

## Config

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
indent style comes from the file (tabs in Go and Makefiles), writes are atomic
(temporary file and rename, keeping the mode, symlinks and hard links), `:w`
refuses a file another program changed (`:w!`, `:reload`; a buffer with no
unsaved changes reloads by itself), and every unsaved buffer has a copy in a
private recovery store, one per Kite instance, so a closed terminal loses at
most a second of typing, also while an older copy is still on offer
(`:recover`). A second Kite on the same file says so and never touches the
first one's copy. Details: [docs/files.md](docs/files.md).

## Shell command protocol

`:name args` runs a `[commands]` entry with `sh -c`. The command gets
`KITE_FILE KITE_DIR KITE_LINE KITE_COL KITE_SELECTION KITE_WORD KITE_ARGS`,
and the selection (or the whole buffer) on standard input. Its first output
line decides what happens: `pick` (the rest is a picker list of
`path[:line[:col]]`), `replace` (the rest replaces the selection or buffer), or
else lines of `open path[:line]` and `message text`. Details:
[docs/commands.md](docs/commands.md).

## Driving Kite over MCP

`kite mcp [--config FILE] [FILES...]` speaks MCP (JSON-RPC 2.0, one JSON
message per line on stdin/stdout, protocol version `2025-06-18`). Tools:

| Tool | Arguments | Result |
|---|---|---|
| `open` | `path` (`path:line[:col]` works; spaces and quotes are part of the path; a file of the whole name, colon and all, wins: [files.md](docs/files.md#names-with-a-colon); a directory opens the tree) | state |
| `keys` | `keys`, e.g. `"ggxd"` or `"<esc>:w<ret>"` | state |
| `type` | `text` (inserted exactly, as one paste: a newline is a line break with no auto-indent, a tab is a tab, no auto-pairs, one undo step, in time linear in the text); optional `keys: true` types each character as a key instead (completion and signature help open; still no auto-indent) | state |
| `state` | | mode, file, cursor, selection, dirty, message, pending keys, count, warnings, picker, tree, buffers |
| `buffer` | optional `start`, `end` (lines from 1) | text, as a write would put it in the file (CRLF breaks in a CRLF buffer) |
| `screen` | optional `rows`, `cols` (the size stays set) | the rendered rows, cursor row/col/shape, and `styles`: the coloured spans of each row ([docs/highlighting.md](docs/highlighting.md#over-mcp)) |
| `command` | `command`, e.g. `"sd foo bar"` | state |
| `close` | optional `force` | state (closes the current buffer) |
| `diagnostics` | optional `path`, `wait` (ms), `min`, `all` | the file's LSP diagnostics; `wait` waits for fresh ones; a `path` that is not open is an error (open it first) |

An unknown tool name is the JSON-RPC error -32602 (invalid params), naming the
tool.
A `:w` refused because the file changed on disk is an error result (the text
names `:w!` and `:reload`); every call first checks the open files on disk.

The state also has `lineEnding` (`lf` or `crlf`), `indent` (`tab` or
`N spaces`), `readOnly` (binary), `writable` (the file's permission),
`diskChanged`, `recovery` and `recoveries` (copies waiting for `:recover`), `language`,
`lsp` (status, requests in flight, servers),
the current file's `diagnostics`, `popup` (hover or signature help),
`completion` (`index` is -1 until `C-n` / `C-p` chooses an item), `highlights` and `highlightSource` (the colours of the lines on
screen, from the language server or built in), `recording` (the register of a
macro being recorded), `register` (the text of the unnamed register) and
`registerName` (a register named with `"` for the next yank, delete or
paste). A call waits until no request it made to a language server is in
flight (at most `$KITE_LSP_WAIT_MS`, default 10000 ms), so `gd`, `K`, a
completion or a format-on-save show their result in the same answer. It does
not wait for semantic tokens (the tokens it has are moved with each edit at
once, so they stay on their text, and the server's new answer colours a later
call) or for a completion
after Insert mode ended, so an edit or `u` never waits on a slow server, and a
change goes to a server on a task of its own (a busy server that does not read
never holds a call).

Every call has a time limit, `$KITE_MCP_CALL_MS` (default 15000 ms). The keys
of a `keys` or `type` call stop at it, and the answer is an error that says
how many ran (the state is after them); a shell command the call runs (a
`[commands]` entry, `:sd`, `fd` or `rg` for a picker) stops at it, and the
answer is an error with the editor as it was before the call; every wait for a
server stops at it too. So no call answers later than the limit plus the time of the one key
that runs when it passes.

Key notation for `keys`: each character is a key; `<esc> <ret> <tab> <bs>
<del> <space> <left> <right> <up> <down> <home> <end> <pageup> <pagedown>`,
`<C-x>` for Ctrl, `<A-x>` for Alt, `<S-tab>`, `<C-[>` (Esc), `<lt>` for `<`.
An unknown `<name>` is an error and no key of the call runs (type text with
the `type` tool). `screen` takes at most 1000 rows and 1000 columns. Lines and
columns in answers count from 1. Each call performs every effect it starts (file IO,
shell commands) before it answers.

The cost of a call follows the lines on screen and the size of the change,
not the size of the file. The `text` of the state's `selection` is its first
2000 characters (the `buffer` tool gives all of it). The recovery copy of a
large buffer (a line over 16 KiB, or more than 100,000 lines) is not written
before a call answers. As in the terminal, it is written 1 second after the
last change, while `kite mcp` waits for the next request. It is also written
before a request when it is 2 seconds late, and at end of input. For a
smaller buffer, the copy is on disk when the call answers.

`:q`, `:q!`, `:qa`, `:wq` and `:x` do not end `kite mcp` (`:wq` and `:x`
still write): the state says `quit`, and the message says to close a buffer
with the `close` tool and to end the session from the client. An Insert-mode
sequence (`"j k"`) that is still waiting at the end of a call is typed then,
so `keys "ij"` types a `j`; the `type` tool never starts a sequence.

To use it from an MCP client, register the command `kite mcp` (with the full
path to `kite-out/kite`) as a stdio server.

From a script, in one line (no handshake needed):

```sh
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"keys","arguments":{"keys":"xd:w<ret>"}}}' | kite-out/kite mcp notes.txt
```

That deletes the first line of `notes.txt` and writes the file.

## Tests

`nix develop -c make test` runs, one after the other:

1. Sky unit tests: `tests/BufferTest.sky` (chunked buffer, split and merge,
   undo sharing), `tests/ConfigTest.sky` (TOML subset, key parser, config),
   `tests/MotionTest.sky` (motions, text objects), `tests/EditorTest.sky`
   (the pure core), `tests/LspTest.sky` (message framing, the server table
   and overrides, text and workspace edits, the completion filter, the sync
   timer of a large document, the bound of the MCP settle loop),
   `tests/RulesTest.sky` (auto-pairs on real Python, Go, JS, shell, Rust and
   Markdown snippets typed key by key, Enter indent, the explicit-selection
   rule of `d` `c` `y` (the Judge reproductions: `wcclass`, `wdiprint`), every block operator and `.` on a block),
   `tests/UpgradeTest.sky` (the release asset for each OS and CPU, the
   `SHA256SUMS` check). `tests/e2e/test_upgrade.py`: `kite upgrade`,
   `kite update`, `--check` and `install.sh` against a local release directory
   (`$KITE_RELEASE_DIR`, no network), a wrong checksum refused.
2. `tests/e2e/test_kite.py`: end-to-end through `kite mcp`, every key in
   docs/keys.md, the pickers, grep, the tree, `:sd`, user commands, save and
   reopen, the screen.
3. `tests/e2e/test_lsp.py`: the LSP client with real servers from the dev
   shell: gopls on a small Go module (diagnostics, `gd` `gy` `gr` `K`, rename
   across two files, completion, signature help, format on save, symbols,
   code actions, restart) and `sky lsp` on a small Sky project (a type error,
   `gd`, `K`), pylsp on a Python file with a 16 KB line and on one of
   120,000 lines (each call within its time budget, the edit reaches the
   server, no CPU when idle), a server that never answers (each call within
   its wait), a slow server on 40,000 lines (an edit, `u` and `type` wait for
   nothing, `:w` waits at most the wait); a missing server, a broken override.
4. `tests/e2e/test_files.py`: files on disk through `kite mcp`: CRLF line
   endings, recovery files, changes on disk (`:w!`, `:reload`), large
   counts, the indent style, read-only buffers, atomic writes with links
   and modes, clusters (combining marks, ZWJ emoji).
5. `tests/e2e/test_more.py`: directories (`kite .`, `:e DIR`), highlighting
   (built in, long lines), `V`, `C-r`, `zz`, `ZZ`, `gf`, `+`/`-`, `R`, `:s`,
   `&`, `s`, macros, registers, `:noh`, `:set`, `:e!`, `:cq`, names with a
   colon, the recovery marker at end of input.
6. `tests/e2e/test_editing.py`: pick lines from `rg --vimgrep`, `rg -n`,
   `grep -n` and `fd` (also names and match text with colons), counts on
   keys that wait (`3@a`, `2@@`, `3rx`, `3gcc`, `2"ayy`), the `:` and `/`
   history (kept across restarts, mode 0600, bounded) and Tab completion,
   Vim operators (`dd` `yy` `cc`, `dw` `d$` `dj` `ciw` `cw`, counts, `.`),
   soft wrap, auto-pairs, block select (`C-v`), large counts on `l` `h` `w`,
   and Alt-`:` from Insert mode. `tests/e2e/test_rules.py`: the waiting
   operator in the MCP `pending` field, one-cell explicit selections, `dd`
   `yy` right after an explicit selection (`/foo<ret>dd`, `yypdd`), the one
   rule (`wcclass`, `wdiprint`, the file on disk after `:w`),
   auto-pairs, the indent rules (`o` `O`, stepping over a closer Kite put on
   its own line, auto-indent left empty, Backspace to the indent stop,
   Python, YAML, shell, Lua, Ruby, comments, Markdown lists), the screen
   column of vertical moves, block operators (`o` `O` `x` on a block), and
   the history of two Kites running at once (merged,
   0600, never written through a link). `tests/e2e/test_vim.py`: `dd` `yy`
   after an explicit selection keeps the register (`w"ayy`, `"A`, `"_`) and the count
   (`w2dd`, `w2d3d`), when it applies (one line, not `x` `X` `%`), counted
   word objects (`2diw`), the numbered registers (`"0`, `"1`-`"9`, `"-`),
   `gU` `gu` `g~`, `S`, `>>` `<<` and `==`. `tests/e2e/test_indent.py`: every
   closer Kite put on its own line in nested blocks (Go, TypeScript, Rust),
   which blank lines Kite empties, the indent rules (Python after `return`
   and with a comment after `:`, Go `case` and continuation lines, JS `/**`
   and brace-less `if`, shell `case`, YAML `|` and `>`), each language's
   usual indent (CSS and HTML 2 spaces), HTML and XML tags, Sky, Elm and
   Haskell layout (`f x =`, `let` / `in`, `case … of`, `->`, `if` /
   `else`), and comment, quote and list continuation (`o` `O`, Tab and
   S-Tab on a list item). `tests/e2e/test_highlight.py` and
   `tests/HighlightTest.sky`: the built-in colouring (blocks over lines,
   keywords, Markdown).
7. `tests/tui/one_rule.py`: the Judge reproductions of the one rule typed
   0.25 s apart in a pty, then `:wq` and the file on disk.
   `tests/tui/idle.py`: no output at all in 5 s with no input (with
   `KITE_SIZE` and with the size read from the terminal), and a resize and a
   change on disk still reach the screen. `tests/tui/smoke.py`: the real terminal UI in a pty (start, type, save,
   cursor shapes, resize, Ctrl-C as the plain byte and as a kitty-protocol
   key (never a quit), Ctrl-Z then `fg` from bash, an outside SIGINT with the
   recovery file, SIGHUP and SIGTERM (also at once after an edit) then `:recover`, no
   terminal, a gopls diagnostic and `gd`, quit). Every pty helper has a hard
   timeout and the run has a watchdog, and a test proves that a child that
   ignores signals and floods the pty cannot hang it.
   It also sends SGR mouse reports (wheel, click), a paste with no
   bracketed-paste marks (its indent must not double), and Esc
   `:w` Enter in one write.
8. `tests/bench/open_budget.py` and `tests/bench/long_line_budget.py`: the
   time to open 200,000 lines, and keys, `:w` and memory on one 10 MB line.
   `tests/bench/scroll_budget.py`: scrolling a 200,000-line `.c` file with
   the built-in colouring.
9. `tests/bench/mcp_budget.py`: each `kite mcp` call (`xd`, an insert, `j`,
   `state`, `screen`, `G`, `u`, `%`) on a file of 1,000,000 lines, within
   100 ms, and the recovery copy written while the session waits.
10. `tests/bench/long_scan_budget.py`: every key that scans a line (`w` `b`
   `e` `W` `B` `E` `f` `t` `F` `mm` `%` `*` `n` `N` `miw` `mi(` `mi'`, a
   search, `s`, `mip` `{` `}`, a large counted `j` with soft wrap) on a word
   of 5,000,000 characters, a 10 MB line and a 1,000,000-line paragraph: each
   within its time budget, at a constant stack.
11. `tests/bench/join_budget.py`: `ggVGJ` on 500,000 lines within its budget
   (linear), and `u`. `tests/bench/range_op_budget.py`: `gg=G` (3 s),
   `gg>G` and `gggUG` (1.5 s each) on 1,000,000 lines of C and of text. `tests/bench/type_budget.py`: the MCP `type` tool puts
   40,000 lines and a 1 MB Python file in within 5 s each, exactly as given,
   and one `u` takes it out; with `KITE_MCP_CALL_MS=2000`, a `keys` call of
   300,000 keys and a `type` call with `keys: true` stop at the limit with an
   error.
12. `tests/tui/lsp_idle.py`: the terminal UI with pylsp on a large Python
   file: a typed edit reaches the server, then the editor is idle, and no
   unchanged frame is written again for the server's messages; a small file
   writes nothing for 10 s after its diagnostics.

`make bench FILE=big.txt` measures key latency and memory in a pty
(`python3 -B -I tests/bench/bench.py --make big.txt 200000` makes a 10 MB file).

## Layout

| Path | What |
|---|---|
| `src/Kite/Editor.sky` | the core: model, messages, `update` (no IO; returns effects) |
| `src/Kite/Buffer.sky` | chunked line buffer |
| `src/Kite/Selection.sky`, `Motion.sky` | positions, ranges, motions, text objects |
| `src/Kite/Indent.sky` | indent rules by language (Enter, `o`, `O`, closing words, comments, lists) |
| `src/Kite/Render.sky` | the screen as a pure function of the model |
| `src/Kite/Config.sky`, `Toml.sky`, `Keymap.sky` | config, TOML subset, keys |
| `src/Kite/Picker.sky`, `Tree.sky` | picker and file tree |
| `src/Kite/Effects.sky` | performs effects (files: atomic writes, stamps, recovery files; shell, directory lists, project roots) |
| `src/Kite/Lsp/*.sky` | LSP: framing, the server table, messages, edits, spawning |
| `src/Kite/Mcp.sky`, `src/Main.sky` | the MCP front end and the terminal front end |
| `src/Kite/Upgrade.sky`, `src/Kite/Version.sky`, `install.sh` | `kite upgrade`, the version a release stamps, the install script |

## Known limits

- One selection (no multiple cursors), one window (no `:vs` / `:sp` splits;
  the command says so).
- Clusters are simplified: a base character with its combining marks
  (U+0300-036F, U+1AB0-1AFF, U+1DC0-1DFF, U+20D0-20FF, U+FE20-FE2F), variation
  selectors, skin tone modifiers and ZWJ emoji sequences are one cell; other
  grapheme rules (Hangul jamo, regional-indicator flags, Indic scripts) are not
  applied. Wide characters use the usual East Asian Wide ranges, not the full
  Unicode table.
- No fsync: the Sky runtime has none, so a write is atomic (rename) but not
  forced to disk ([docs/files.md](docs/files.md#writes)).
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
