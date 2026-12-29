# Tests

`nix develop -c make test` runs `scripts/test.sh`: the groups `unit`,
`build`, `e2e`, `pty` and `bench`, one after the other. `./scripts/test.sh
e2e` runs one group. CI runs every group on Linux and macOS
(`.github/workflows/ci.yml`), and a budget over its limit fails the run.

The time budgets in `tests/bench` are set on the reference machine (Apple M1,
idle). `tests/bench/budget_scale.py` measures how much slower the machine
that runs them is, on a fixed single-thread workload, and multiplies each time
budget by that number, between 1.0 and 2.0 (each run prints `budget scale`).
A memory budget is not scaled. A run over its scaled budget still fails.
`KITE_BUDGET_SCALE=1` checks the budgets as they are written.

The tests, by what they check:

1. Sky unit tests: `tests/BufferTest.sky` (chunked buffer, split and merge,
   undo sharing), `tests/ConfigTest.sky` (TOML subset, key parser, config),
   `tests/MotionTest.sky` (motions, text objects), `tests/EditorTest.sky`
   (the pure core, also macros that stop: at an error, when a play changes
   nothing, at 100,000 keys; a `[commands]` name that a built-in has; `open`
   then `message` from a command), `tests/LspTest.sky` (message framing, the server table
   and overrides, text and workspace edits, the completion filter, the sync
   timer of a large document, the bound of the MCP settle loop),
   `tests/RulesTest.sky` (auto-pairs on real Python, Go, JS, shell, Rust and
   Markdown snippets typed key by key, Enter indent, the explicit-selection
   rule of `d` `c` `y` (reproductions of earlier bugs: `wcclass`, `wdiprint`), every block operator and `.` on a block),
   `tests/IndentStyleTest.sky` (the indent unit: detection from indent
   increases, the language default, `.editorconfig`, kite.toml),
   `tests/ProfileTest.sky` (every key of the hybrid, helix and vim profiles
   names an existing command, none is bound twice, hybrid is the default and
   the table Kite always had, an unknown profile warns and falls back,
   `[keys.normal]` and `[keys.select]` on top of a profile),
   `tests/HelixKeysTest.sky` and `tests/VimKeysTest.sky` (each profile typed
   key by key: select then act for helix; motions, operators, counts,
   registers, `.`, Visual, Visual Line and Visual Block for vim),
   `tests/UndoPropertyTest.sky` (undo safety as a seeded property: random
   edits (inserts, deletes, operators, pastes, joins, case changes, indents,
   blocks, `:s`) on a text file and a Go file, then undo all gives the
   original exactly and redo all gives the edited text exactly, in 20 seeded
   runs; a failure shows the keys),
   `tests/UpgradeTest.sky` (the release asset for each OS and CPU, the
   `SHA256SUMS` check). `tests/e2e/test_upgrade.py`: `kite upgrade`,
   `kite update`, `--check` and `install.sh` against a local release directory
   (`$KITE_RELEASE_DIR`, no network), a wrong checksum refused: a copy of
   kite run from a temporary folder (and one through a symlink) is the file
   replaced, `~/.local/bin/kite` and `$KITE_INSTALL_DIR` are not touched, a
   folder Kite cannot write is an error naming it, and no temporary folder
   is left after a success or a failure. `tests/e2e/test_paste.py`: a 3 MiB
   and an exact 2 MiB paste in Normal mode, sent in 1 MiB pieces as a
   terminal does, is one paste and one undo step. `tests/e2e/test_health.py`:
   `kite --health`, `:health` and `:tools` (the tool jobs, servers, config, warnings,
   key profile and indent, the same layout every run).
   `tests/e2e/test_recipes.py`: each plugin recipe of
   [recipes.md](recipes.md) run from `tests/e2e/recipe-fixtures/kite.toml`
   (git blame of the line, jq on the selection and the buffer, shfmt and jq
   as formatters, `sort -u`, a unittest runner that opens the failing line,
   and each failure leaves the text as it was), and every block of
   recipes.md is in that file word for word.
   `tests/e2e/test_random_keys.py`: seeded random keys from the hybrid
   profile's own table (`defaultNormal` in `src/Kite/Keymap.sky`, less the
   pickers, the clipboard, LSP jumps and quit) with counts, chars, text
   objects, patterns, Insert text and a few `:` commands, 5,000 actions in
   calls of 8 (about 15,000 keys) on a 200,000-line file: no error, each call
   within 10 s (`KITE_RANDOM_CALL_S`), the whole run within 150 s
   (`KITE_RANDOM_BUDGET_S`), and then `:w` writes exactly the buffer. The seed
   is `KITE_RANDOM_SEED` (default 20261226) and the number of actions
   `KITE_RANDOM_KEYS`. A failure prints the seed and the keys of the last
   calls.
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
   `tests/e2e/test_lsp_servers.py`: one small project each for rust-analyzer
   (a Cargo crate), typescript-language-server, clangd and pyright, with no
   `kite.toml`, so the built-in server table picks the server. Each test
   checks a diagnostic (an error appears on a typed line and goes with `u`),
   `gd` to a definition in another file, `K` and semantic tokens. pyright
   sends no semantic tokens, so its test checks that the built-in colouring
   stays. The servers, cargo, rustc and the typescript package come from the
   dev shell.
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
   0600, never written through a link). `tests/e2e/test_profile_helix.py`
   and `tests/e2e/test_profile_vim.py`: the helix and vim key profiles
   through `kite mcp` (edits checked in the buffer and on disk after `:w`,
   the cursor and selection after a motion, the waiting operator, the space
   menus and leader keys, `:keys`), an unknown profile, `[keys.normal]` on
   top of a profile. `tests/e2e/test_vim.py`: `dd` `yy`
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
7. `tests/tui/one_rule.py`: reproductions of the one rule typed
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
   100 ms, the recovery copy written while the session waits, and `j` sent
   every 5 ms right through a copy, each answered within the budget.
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

12a. `tests/bench/search_pair_budget.py`: eight `n` and eight `N` with
   `[0-9]+` on a 10 MB line (a match every 6 characters), `N` over a run of
   10,000 characters with no match, a 10,000-character match found whole,
   `^` searched in the whole line, each within 300 ms; `ma(`, `mr([` and
   `md{` with no pair on 200,000 lines within 300 ms, and `mi(` round
   200,000 lines within 800 ms (issues #12 and #13).
13. `tests/e2e/test_save_crash.py`: a SIGKILL at 24 points during the save of
   a 33 MB file leaves the old text or the new, whole, each time; on Linux
   (`strace`, required in CI with `KITE_REQUIRE_STRACE=1`) the system calls of
   a save are fsync of the temporary file, rename, fsync of the directory.
13a. `tests/tui/picker_stream.py`: a fake slow `fd` (`tests/e2e/fakelister.py`)
   writes in pieces and waits in a child: the picker shows before it ends,
   names arrive while it runs (one split inside a UTF-8 character), a filter
   typed meanwhile keeps only matching new names, and Esc (also at once),
   Enter or a SIGTERM to Kite leave no process of it.
   `tests/bench/picker_budget.py`: 300,000 empty files in a temporary
   directory; the picker's first frame within 100 ms of `SPC f`, a key and a
   backspace within 60 ms once every file is listed, RSS within 250 MB.
14. `tests/tui/tmux.py`: Kite inside a private tmux server: colour on a
   Python file, Insert, Esc and `:w`, Alt-: from Insert mode, a paste through
   `tmux paste-buffer -p` (once, indent kept), a resize redraws at the new
   size, `:q` ends the pane.
15. `tests/e2e/test_lists.py`: every test file is in a group of
   `scripts/test.sh`, CI runs every group on Linux and macOS, and
   `src/Kite/Version.sky` names the newest CHANGELOG release with `-dev`.
16. CI job `install` (`scripts/ci/install-check.sh`): `install.sh` from the
   branch against the latest GitHub release in clean `ubuntu:24.04` and
   `alpine:3.21` containers on amd64 and arm64, then `kite --version`,
   `kite --health` and one edit and save through `kite mcp`.

`tests/bench/compare.sh DIR` measures Kite, Helix, Neovim and Kakoune the
same way in a pty (start-up, RSS, key latency) on the files that
`tests/bench/compare.py --make DIR` writes. It is not part of `make test`.
The method and the results: [benchmarks.md](benchmarks.md).

`make bench FILE=big.txt` measures key latency and memory in a pty
(`python3 -B -I tests/bench/bench.py --make big.txt 200000` makes a 10 MB file).
