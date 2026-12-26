# Launch roadmap

This is the list of what must work, and how each part is checked, before Kite
is announced in public (r/vim, r/neovim, r/HelixEditor, r/commandline, Hacker
News, Lobsters). Each status comes from the code and the tests at v0.1.2, not
from a plan.

- **done**: implemented, and a test or a check proves it.
- **partial**: implemented in part, or implemented with no check that runs.
- **missing**: not there.

A test named here is in [testing.md](testing.md). "In CI" means
`.github/workflows/ci.yml` runs it on Linux and macOS for each pull request.
Today CI runs the unit tests and these `kite mcp` suites: `test_kite`,
`test_files`, `test_more`, `test_highlight`, `test_editing`, `test_rules`,
`test_vim`, `test_indent`, `test_upgrade`, `test_paste`, `test_health`. It
does not run `test_lsp`, `test_profile_helix`, `test_profile_vim`, the
`tests/tui` pty tests or the `tests/bench` budgets. `make test` runs them on a
developer's machine.

## Milestone A: it works for a first-time user

| Item | What it means | How it is verified | Status |
|---|---|---|---|
| Install on macOS | `install.sh` installs a release on arm64 and amd64 and checks its SHA-256. | CI release dry run on `macos-latest`: cross-compile, package, `install.sh`, `kite --version`, `kite upgrade --check`. `tests/e2e/test_upgrade.py` in CI. | done |
| Install on Linux | The same on amd64 and arm64. The binary is static (`CGO_ENABLED=0`). | The same dry run on `ubuntu-latest`. Still to check by hand: one musl distribution (Alpine) and one arm64 host. | done |
| Install on WSL | `install.sh` and `kite` work inside WSL 2 on Windows. | No check yet. Needed: a manual run on WSL 2 (Ubuntu) of `install.sh`, `kite .`, edit, `:w`, `kite upgrade --check`, written down with the Windows build number. | missing |
| First run with no config | Every option has a default. No file is needed. | `tests/e2e/test_health.py` (in CI): `kite --health` with no config reports `none (defaults)` and the `hybrid` keys. Every `kite mcp` suite runs with an empty `XDG_CONFIG_HOME`. | done |
| `:tools` and health | One command shows what Kite found: tools, servers, config, keys. | `kite --health` and `:health` exist and `test_health.py` checks them in CI. There is no `:tools` command. Decide: add `:tools` as a name for `:health`, or say `:health` in every doc. | partial |
| Crash-free editing of large files | No crash and no hang on a large file or a long line. | `tests/bench/*_budget.py`: open 200,000 lines, keys and `:w` on a 10 MB line (15 ms a key, 400 MB RSS), each `kite mcp` call on 1,000,000 lines within 100 ms. Not in CI. No randomised key test. Needed: the budgets in CI (or a nightly job), and a seeded random-key test that edits a large file and checks no error and no hang. | partial |
| Undo safety | Every edit is undone exactly, in one step where the user expects one. | Undo is checked feature by feature: `tests/EditorTest.sky`, `test_paste.py` (a 3 MiB paste is one undo step), `type_budget.py`, `join_budget.py`. Needed: a seeded property test that applies random edits, undoes them all and compares the buffer with the original, and redoes them and compares again. | partial |
| No data loss on save | A write never leaves a half-written file. | `tests/e2e/test_files.py` (in CI): atomic writes (temporary file and rename), modes, symlinks, hard links, `:w` refused when the file changed on disk. Open: the Sky runtime has no fsync, so a machine crash just after a save can lose the save ([files.md](files.md#writes)). Needed: fsync in the Sky runtime, then a test that the temporary file is synced before the rename. | partial |
| No data loss on crash | Unsaved changes survive a closed terminal, a kill or a crash. | `test_files.py` (in CI): recovery files. `tests/tui/smoke.py` (not in CI): SIGHUP, SIGTERM and an outside SIGINT write the recovery store, then `:recover`. The copy is kept 1 second after the last change, so a crash of Kite itself loses at most that second. | done |
| Terminal compatibility | Keys, colours, cursor shapes, paste, mouse and resize work in Ghostty, iTerm2, kitty, WezTerm, Alacritty, tmux and Windows Terminal (through WSL). | `tests/tui/smoke.py` and `idle.py` check a pty (cursor shapes, resize, kitty-protocol Ctrl-C, bracketed and plain paste, SGR mouse), not a named terminal. Needed: a checklist run by hand in each of the seven terminals (true colour, Esc and Alt keys, Ctrl-C, Ctrl-Z, paste of 1 MiB, mouse wheel, resize, cursor shape in each mode, Unicode width), with the terminal version and the result in `docs/terminals.md`. | missing |
| Key profiles: hybrid, helix, vim | `[editor] keys` picks the profile. Each profile does what its users expect. | Unit tests in CI: `ProfileTest.sky`, `HelixKeysTest.sky`, `VimKeysTest.sky`. The end-to-end `test_profile_helix.py` and `test_profile_vim.py` are not in CI. Needed: add them to CI, and one session each by a daily Helix user and a daily Vim user, with the keys they missed filed as issues. | partial |
| LSP for the common languages | The usual server starts when it is on `PATH`: diagnostics, `gd`, `K`, rename, completion, format, semantic tokens. | `tests/e2e/test_lsp.py` (not in CI) uses gopls, `sky lsp` and pylsp. The other 15 servers in [lsp.md](lsp.md) (rust-analyzer, pyright, typescript-language-server, clangd and others) have no test. Needed: `test_lsp.py` in CI, and one small project per server for rust-analyzer, pyright, typescript-language-server and clangd with diagnostics, `gd`, `K` and semantic tokens checked. | partial |

## Milestone B: it is credible

| Item | What it means | How it is verified | Status |
|---|---|---|---|
| Docs | A new user can learn Kite from the docs alone. | Reference docs exist: [keys.md](keys.md), [commands.md](commands.md), [files.md](files.md), [lsp.md](lsp.md), [highlighting.md](highlighting.md), [mcp.md](mcp.md). Missing: a short tutorial for the first ten minutes, and a page for each profile's users ("from Helix", "from Vim"). Check: a person who has not used Kite follows the tutorial and reports where they got stuck. | partial |
| Demo video | A short video shows what Kite does. | [media/show-and-tell.mp4](media/show-and-tell.mp4) (85 seconds, from the v0.1.0 release binary, no config), with the method in [media/show-and-tell.md](media/show-and-tell.md). Re-record it when the keys change. | done |
| Comparison page | A page that is fair to Helix, Neovim and Kakoune: what each does better than Kite as well as what Kite does differently. | [media/claims.md](media/claims.md) gives a dated source for each pain in the README, but it lists only the pains. Needed: `docs/comparison.md` with what Kite lacks (multiple cursors, splits, tree-sitter text objects, a plugin ecosystem, Neovim's Lua API), checked by one user of each editor before posting. | partial |
| Benchmarks with a published method | Numbers for start-up, key latency, memory and large files, with the machine, the files and the commands, so anyone can repeat them. | `tests/bench/` has budgets and `make bench` measures key latency and memory in a pty. No measured numbers are published, and there are no numbers for other editors. Needed: `docs/benchmarks.md` with the method, the machine, the Kite version and the results, and the same runs for Helix, Neovim and Kakoune on the same files. | partial |
| Plugin examples | Shell-command plugins people can copy. | [commands.md](commands.md) and [kite.toml.example](../kite.toml.example) have a few one-line examples (`upper`, `todo`, `lines`). Needed: a set of tested recipes (git blame of the line, `jq` on the selection, a formatter for a language with no server, a test runner that opens the failing line), each run by an e2e test. | partial |
| CONTRIBUTING guide | How to build, test, format and send a change. | No `CONTRIBUTING.md`. The build and test steps are in the README. Needed: `CONTRIBUTING.md` (nix shell, `make test`, `sky fmt`, one test per change, how CI decides). | missing |
| Issue templates | A bug report asks for `kite --version`, `kite --health`, the terminal and a reproduction. | No `.github/ISSUE_TEMPLATE/`. Needed: a bug form and a feature form, and a link to the security policy in the template chooser. | missing |

## Milestone C: ready to launch

| Item | What it means | How it is verified | Status |
|---|---|---|---|
| Version number policy | What a patch, a minor and 1.0 promise about keys, options and `kite.toml`. | The README says "before 1.0, keys and options can still change". [CHANGELOG.md](../CHANGELOG.md) lists each release. Needed: a written policy (a patch never breaks a `kite.toml`, a change of a key is in the CHANGELOG with the old key), and a CHANGELOG check in CI that the version in `src/Kite/Version.sky` has a heading. | partial |
| Security policy | How to report a vulnerability and what gets fixed. | [SECURITY.md](../SECURITY.md): private reporting, an answer within a week, the latest release supported. CI runs `sky audit`, licences, gitleaks and actionlint. | done |
| Signed releases | A user can check that a download is the one CI built. | Each release has `SHA256SUMS` signed with keyless cosign, a build-provenance attestation per tarball and SBOM, and SBOMs (CycloneDX and SPDX). `install.sh` checks the SHA-256 and, with `gh`, the attestation. The macOS binary is not code-signed or notarised. A download through `install.sh` (curl) gets no quarantine flag, so macOS runs it. | done |
| Feedback channel | One place where users ask questions and report bugs. | Issues are open. GitHub Discussions is off, and there are no issue templates. Needed: turn on Discussions (or name one other channel) and link it from the README. | partial |
| Known-limitations list | The limits a user meets, stated before they meet them. | "Known limits" in the README: one selection, one window, simplified grapheme clusters, no fsync, whole-document LSP sync, no inlay hints, highlighting with no grammar files. Keep it current with each release. | done |

## Summary

| Milestone | Done | Partial | Missing |
|---|---|---|---|
| A: first-time user | 4 | 6 | 2 |
| B: credible | 1 | 4 | 2 |
| C: launch readiness | 3 | 2 | 0 |

## Exit criteria for posting

Kite is announced only when all of these are true:

1. Every item in milestone A is done.
2. CI runs every suite that `make test` runs (`test_lsp`, the profile
   suites, the `tests/tui` pty tests), and the `tests/bench` budgets run in
   CI or in a nightly job, green on Linux and macOS for one week with no
   unexplained red run.
3. The terminal checklist is recorded in `docs/terminals.md` for Ghostty,
   iTerm2, kitty, WezTerm, Alacritty, tmux and Windows Terminal through WSL,
   with no open failure.
4. Every item in milestone B is done, and the comparison page and the
   benchmarks were read by at least one user of Helix, Neovim and Kakoune.
5. Every item in milestone C is done.
6. The latest release was installed with `install.sh` on a clean macOS
   account, a clean Linux machine and WSL 2, and used for one day of real
   editing with no crash and no lost change.
7. No open issue is labelled as a crash, a data loss or a security bug.
