# Launch roadmap

This is the list of what must work, and how each part is checked, before Kite
is announced in public (r/vim, r/neovim, r/HelixEditor, r/commandline, Hacker
News, Lobsters). Each status comes from the code, the tests and the CI runs
of pull request #11 (2026-12-26), not from a plan.

- **done**: implemented, and a test or a check proves it.
- **partial**: implemented, and the part that needs a person (a user session,
  a run in a named terminal or on WSL) is not done yet.
- **missing**: not there.

A test named here is in [testing.md](testing.md). "In CI" means
`.github/workflows/ci.yml` runs it on Linux and macOS for each pull request.
CI runs every group of `make test` (`scripts/test.sh`: `unit`, `build`, `e2e`,
`pty`, `bench`), and `tests/e2e/test_lists.py` fails when a test file is in no
group or CI skips a group. A budget over its limit fails the job. The time
budgets are multiplied by the measured speed of the machine against the
reference machine, between 1.0 and 2.0 (`tests/bench/budget_scale.py`). A machine more than twice as slow still gets 2.0: a budget it then misses is a cause to find in Kite, not a cap to raise. Each CI run writes the scale and every budgeted time against its scaled budget to the job summary.

## Milestone A: it works for a first-time user

| Item | What it means | How it is verified | Status |
|---|---|---|---|
| Install on macOS | `install.sh` installs a release on arm64 and amd64 and checks its SHA-256. | CI release dry run on `macos-latest`: cross-compile, package, `install.sh`, `kite --version`, `kite upgrade --check`. `tests/e2e/test_upgrade.py` in CI. | done |
| Install on Linux | The same on amd64 and arm64, glibc and musl. The binary is static (`CGO_ENABLED=0`). | CI job `install` (`scripts/ci/install-check.sh`): `install.sh` from the branch against the latest GitHub release, in clean `ubuntu:24.04` and `alpine:3.21` containers on `ubuntu-latest` (amd64) and `ubuntu-24.04-arm` (arm64), then `kite --version`, `kite --health` and an edit and `:w` through `kite mcp`. All four pass. | done |
| Install on WSL | `install.sh` and `kite` work inside WSL 2 on Windows. | WSL 2 runs the Linux build, and `install.sh` sees `Linux` there, so the CI job `install` above covers the install path. GitHub has no WSL runner, so no CI run is on WSL itself. Still to do by hand: one run on WSL 2 (Ubuntu) of `install.sh`, `kite .`, an edit, `:w`, `kite upgrade --check`, recorded with the Windows build number in [terminal-checklist.md](terminal-checklist.md) (Windows Terminal row). | partial |
| First run with no config | Every option has a default. No file is needed. | `tests/e2e/test_health.py` (in CI): `kite --health` with no config reports `none (defaults)` and the `hybrid` keys. Every `kite mcp` suite runs with an empty `XDG_CONFIG_HOME`. | done |
| `:tools` and health | One command shows what Kite found: tools, servers, config, keys. | `:tools` is another name for `:health` (both open the same report as `kite --health`). `tests/e2e/test_health.py` (in CI) checks `kite --health`, `:health` and `:tools`. Documented in the README and [keys.md](keys.md). | done |
| Crash-free editing of large files | No crash and no hang on a large file or a long line. | In CI on Linux and macOS: the nine `tests/bench/*_budget.py` budgets (open 200,000 lines, keys and `:w` on a 10 MB line, each `kite mcp` call on 1,000,000 lines within 100 ms, scans, joins, range operators, `type`, search and pair keys). Measured on `ubuntu-latest`: open 117 ms (budget 150), `:w` of the 10 MB line 146 ms, RSS 234 MB (budget 400). `tests/e2e/test_random_keys.py` (in CI): about 15,000 random keys of the hybrid table on 200,000 lines, seed 20261226 by default (`KITE_RANDOM_SEED`), no error, each call within 10 s, `:w` writes the buffer. Nine seeds ran clean locally (13 s to 86 s). It found a macro hang, now fixed (CHANGELOG). Two slow paths it found are fixed (#12, #13), with `tests/bench/search_pair_budget.py`: eight `N` with `[0-9]+` on a 10 MB line took 16.6 s and now 8 ms, `ma(` with no pair on 200,000 lines 0.74 s and now 0.14 s. | done |
| Undo safety | Every edit is undone exactly, in one step where the user expects one. | `tests/UndoPropertyTest.sky` (in CI): 20 seeded runs of 40 or 150 random edits on text and Go, then undo all gives the original exactly and redo all gives the edited text exactly. Also `tests/EditorTest.sky`, `test_paste.py` (a 3 MiB paste is one undo step), `type_budget.py`, `join_budget.py`. | done |
| No data loss on save | A write never leaves a half-written file, even after a power loss. | Sky v0.34.4 added `File.fsync`. A save now writes a temporary file in the same directory with the file's mode, fsyncs it, renames it over the file and fsyncs the directory ([files.md](files.md#writes)). `tests/e2e/test_save_crash.py` (in CI): 24 SIGKILLs during the save of a 33 MB file each leave the old or the new text whole, and on Linux `strace` shows fsync(temporary file), rename, fsync(directory) in that order (required in CI with `KITE_REQUIRE_STRACE=1`). `test_files.py` (in CI): modes, symlinks, hard links, `:w` refused when the file changed on disk. | done |
| No data loss on crash | Unsaved changes survive a closed terminal, a kill or a crash. | `test_files.py` (in CI): recovery files. `tests/tui/smoke.py` (in CI): SIGHUP, SIGTERM and an outside SIGINT write the recovery store, then `:recover`. The copy is kept 1 second after the last change, so a crash of Kite itself loses at most that second. | done |
| Terminal compatibility | Keys, colours, cursor shapes, paste, mouse and resize work in Ghostty, iTerm2, kitty, WezTerm, Alacritty, tmux and Windows Terminal (through WSL). | [terminal-checklist.md](terminal-checklist.md): 13 checks with the exact keys. Automatic: `tests/tui/smoke.py` and `idle.py` in a pty, and `tests/tui/tmux.py` (in CI) inside tmux 3.7b (colour, Esc, Alt-:, paste with `paste-buffer -p`, resize, `:q`). The six named terminal applications: manual, not yet checked. | partial |
| Key profiles: hybrid, helix, vim | `[editor] keys` picks the profile. Each profile does what its users expect. | In CI: `ProfileTest.sky`, `HelixKeysTest.sky`, `VimKeysTest.sky`, `test_profile_helix.py`, `test_profile_vim.py`. Pages for each: [from-helix.md](from-helix.md), [from-vim.md](from-vim.md). Still to do: one session each by a daily Helix user and a daily Vim user, with the keys they missed filed as issues. | partial |
| LSP for the common languages | The usual server starts when it is on `PATH`: diagnostics, `gd`, `K`, rename, completion, format, semantic tokens. | In CI: `tests/e2e/test_lsp.py` (gopls, `sky lsp`, pylsp: 21 cases) and `tests/e2e/test_lsp_servers.py` with one small project each and no config: rust-analyzer, typescript-language-server, clangd and pyright, each with a diagnostic, `gd` to another file, `K` and semantic tokens (pyright has no semantic tokens, so the test checks the built-in colouring stays). This found five Kite bugs, now fixed with unit tests in `tests/LspTest.sky`: no pull diagnostics (rust-analyzer gives its own only by pull), a "content modified" answer shown as an error, a push that ended the wait before the pull answered, no `workspace/semanticTokens/refresh` (tokens that failed while rust-analyzer loaded never came on a cold CI runner), and a push for an older document version that arrived after an undo and put the old diagnostic back. | done |

## Milestone B: it is credible

| Item | What it means | How it is verified | Status |
|---|---|---|---|
| Docs | A new user can learn Kite from the docs alone. | [tutorial.md](tutorial.md) (the first ten minutes), [from-helix.md](from-helix.md), [from-vim.md](from-vim.md), and the reference docs. The keys they name were checked against `src/Kite/Keymap.sky`. Still to do: a person who has not used Kite follows the tutorial and reports where they got stuck. | partial |
| Demo video | A short video shows what Kite does. | [media/show-and-tell.mp4](media/show-and-tell.mp4) (85 seconds, from the v0.1.0 release binary, no config), with the method in [media/show-and-tell.md](media/show-and-tell.md). Re-record it when the keys change. | done |
| Comparison page | A page that is fair to Helix, Neovim and Kakoune. | [comparison.md](comparison.md): what each does better than Kite (multiple cursors, splits, tree-sitter text objects, plugin ecosystems, Neovim's Lua API) and what Kite does differently, with a source for each claim. Still to do: one user of each editor reads it before posting, and the Neovim and Helix doc links are opened once to confirm them. | partial |
| Benchmarks with a published method | Numbers for start-up, key latency, memory and large files, with the machine, the files and the commands, so anyone can repeat them. | [benchmarks.md](benchmarks.md): `tests/bench/compare.sh` drives Kite, Helix 25.07.1, Neovim 0.12.4 and Kakoune 2026.04.12 in a pty on a small file, 200,000 lines and one 10 MB line, median of 5 runs, on an Apple M1. For example, on the 10 MB line: Kite start-up 91 ms, key 1.25 ms. The page says which numbers cannot be compared fairly. Before posting, run it again on an idle machine and on Linux. | done |
| Plugin examples | Shell-command plugins people can copy. | [recipes.md](recipes.md): `:blame` (git blame of the line), `:jq` (on the selection), `:fmt` (shfmt, jq), `:sortu`, `:test` (opens the failing line). `tests/e2e/test_recipes.py` (in CI) runs each one and its failure case, and checks the doc and the fixture are the same word for word. It found two bugs, now fixed: a command named as a built-in never ran with no warning, and a command's message was lost after `open`. | done |
| CONTRIBUTING guide | How to build, test, format and send a change. | [CONTRIBUTING.md](../CONTRIBUTING.md): nix shell, `make test` and its groups, `sky fmt`, one test per change, how CI decides, the release steps. | done |
| Issue templates | A bug report asks for `kite --version`, `kite --health`, the terminal and a reproduction. | `.github/ISSUE_TEMPLATE/bug_report.yml` (version, OS, terminal, `kite --health`, steps, kind), `feature_request.yml`, and `config.yml` (no blank issues, a link to private security reporting). `.github/pull_request_template.md`. | done |

## Milestone C: ready to launch

| Item | What it means | How it is verified | Status |
|---|---|---|---|
| Version number policy | What a patch, a minor and 1.0 promise about keys, options and `kite.toml`. | [versions.md](versions.md): semver from 1.0, before 1.0 a minor may break and the CHANGELOG says how, a patch never stops a `kite.toml` from loading. `tests/e2e/test_lists.py` (in CI): `src/Kite/Version.sky` is the newest CHANGELOG release with `-dev`, each heading is a version or `Unreleased`. `release.yml` refuses a tag with no `## vX.Y.Z` heading. | done |
| Security policy | How to report a vulnerability and what gets fixed. | [SECURITY.md](../SECURITY.md): private reporting, an answer within a week, the latest release supported. CI runs `sky audit`, licences, gitleaks and actionlint. | done |
| Signed releases | A user can check that a download is the one CI built. | Each release has `SHA256SUMS` signed with keyless cosign, a build-provenance attestation per tarball and SBOM, and SBOMs (CycloneDX and SPDX). `install.sh` checks the SHA-256 and, with `gh`, the attestation. The macOS binary is not code-signed or notarised. A download through `install.sh` (curl) gets no quarantine flag, so macOS runs it. | done |
| Feedback channel | One place where users ask questions and report bugs. | GitHub issues, with the forms above, linked from the README ("Questions, bugs and versions"). GitHub Discussions is off. Turning it on is a repository setting for the owner, and is not needed for this item. | done |
| Known-limitations list | The limits a user meets, stated before they meet them. | "Known limits" in the README: one selection, one window, simplified grapheme clusters, a hard-linked file written in place, whole-document LSP sync, no inlay hints, highlighting with no grammar files. Keep it current with each release. | done |

## Summary

| Milestone | Done | Partial | Missing |
|---|---|---|---|
| A: first-time user | 9 | 3 | 0 |
| B: credible | 5 | 2 | 0 |
| C: launch readiness | 5 | 0 | 0 |

Every partial item waits on a person: a run on WSL 2 and in the six named
terminals, a session by a daily Helix user and a daily Vim user, a new user
through the tutorial, and a reader of the comparison page from each editor.

## Exit criteria for posting

Kite is announced only when all of these are true:

1. Every item in milestone A is done.
2. CI runs every suite that `make test` runs, green on Linux and macOS for one
   week with no unexplained red run.
3. The terminal checklist is recorded in
   [terminal-checklist.md](terminal-checklist.md) for Ghostty, iTerm2, kitty,
   WezTerm, Alacritty, tmux and Windows Terminal through WSL, with no open
   failure.
4. Every item in milestone B is done, and the comparison page and the
   benchmarks were read by at least one user of Helix, Neovim and Kakoune.
5. Every item in milestone C is done.
6. The latest release was installed with `install.sh` on a clean macOS
   account, a clean Linux machine and WSL 2, and used for one day of real
   editing with no crash and no lost change.
7. No open issue is labelled as a crash, a data loss or a security bug.
