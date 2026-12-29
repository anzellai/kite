#!/bin/sh
# Every test, one after the other (never in parallel), in groups:
#   nix develop -c ./scripts/test.sh            # all groups (or: make test)
#   nix develop -c ./scripts/test.sh e2e        # one group: unit, build, e2e, pty, bench
# CI runs each group on Linux and macOS (.github/workflows/ci.yml), so CI and
# `make test` run the same list. tests/e2e/test_lists.py fails when a test
# file is in no group.
#
# unit   Sky unit tests (every tests/*Test.sky)
# build  kite-out/kite
# e2e    end-to-end tests through `kite mcp`, files on disk, the language
#        servers from the dev shell, kite --health, kite upgrade, a kill
#        during a save
# pty    the real terminal UI in a pseudo-terminal, and inside tmux
# bench  the budgets: time and memory limits on large files. A budget over
#        its limit fails the run.
# Every step has its own hard timeouts (each kite mcp call, each pty wait, a
# watchdog on the pty run), so the run cannot hang.
set -eu
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/.."

run() {
  echo "== $1"
  shift
  "$@"
}

unit() {
  # shellcheck disable=SC2046
  run "sky unit tests" sky test $(ls tests/*Test.sky)
}

build() {
  run "build" ./scripts/build.sh
}

e2e() {
  run "end-to-end (kite mcp)" python3 -B -I tests/e2e/test_kite.py kite-out/kite
  run "files on disk end-to-end (kite mcp)" python3 -B -I tests/e2e/test_files.py kite-out/kite
  run "a kill during :w leaves the old or the new text; fsync before the rename" python3 -B -I tests/e2e/test_save_crash.py kite-out/kite
  run "more keys, commands, directories, long lines, highlighting (kite mcp)" python3 -B -I tests/e2e/test_more.py kite-out/kite
  run "built-in colouring: blocks over lines, keywords, Markdown (kite mcp)" python3 -B -I tests/e2e/test_highlight.py kite-out/kite
  run "editing: pick lines, counts, history, completion, operators, wrap, pairs, blocks (kite mcp)" python3 -B -I tests/e2e/test_editing.py kite-out/kite
  run "rules: waiting operator, explicit selections, pairs, blocks, shared history (kite mcp)" python3 -B -I tests/e2e/test_rules.py kite-out/kite
  run "Vim keys: dd / yy after a selection, case operators, S, >>, ==, numbered registers (kite mcp)" python3 -B -I tests/e2e/test_vim.py kite-out/kite
  run "key profile helix (kite mcp)" python3 -B -I tests/e2e/test_profile_helix.py kite-out/kite
  run "key profile vim (kite mcp)" python3 -B -I tests/e2e/test_profile_vim.py kite-out/kite
  run "typing code: nested closers, blank lines, indent rules, continuation (kite mcp)" python3 -B -I tests/e2e/test_indent.py kite-out/kite
  run "kite upgrade against a local fake release (no network)" python3 -B -I tests/e2e/test_upgrade.py kite-out/kite
  run "a paste over 1 MiB in 1 MiB pieces is one paste and one undo step (kite mcp)" python3 -B -I tests/e2e/test_paste.py kite-out/kite
  run "kite --health, :health and :tools" python3 -B -I tests/e2e/test_health.py kite-out/kite
  run "the plugin recipes of docs/recipes.md (kite mcp)" python3 -B -I tests/e2e/test_recipes.py kite-out/kite
  run "seeded random keys on 200,000 lines: no error, no hang, :w writes the buffer (kite mcp)" python3 -B -I tests/e2e/test_random_keys.py kite-out/kite
  run "language servers end-to-end (kite mcp + gopls, sky lsp, pylsp)" python3 -B -I tests/e2e/test_lsp.py kite-out/kite
  run "more language servers end-to-end (kite mcp + rust-analyzer, typescript-language-server, clangd, pyright)" python3 -B -I tests/e2e/test_lsp_servers.py kite-out/kite
  run "every test file is in a group, the CHANGELOG has the version" python3 -B -I tests/e2e/test_lists.py
}

pty() {
  run "terminal smoke test (pty)" python3 -B -I tests/tui/smoke.py kite-out/kite
  run "the one rule of d / c / y typed 0.25 s apart, then :wq (pty)" python3 -B -I tests/tui/one_rule.py kite-out/kite
  run "idle: no output with no input, a resize and a change on disk still show (pty)" python3 -B -I tests/tui/idle.py kite-out/kite
  run "inside tmux: type, Alt keys, paste, resize, save" python3 -B -I tests/tui/tmux.py kite-out/kite
  run "terminal UI idle after edits to a large Python file with pylsp (pty)" python3 -B -I tests/tui/lsp_idle.py kite-out/kite
  run "the file picker streams from a slow lister, Esc stops it (pty)" python3 -B -I tests/tui/picker_stream.py kite-out/kite
}

bench() {
  run "open-time budget: 200,000 lines (pty)" python3 -B -I tests/bench/open_budget.py kite-out/kite
  run "long-line budget: one 10 MB line (pty)" python3 -B -I tests/bench/long_line_budget.py kite-out/kite
  run "scroll budget: 200,000-line .c with block comments (pty)" python3 -B -I tests/bench/scroll_budget.py kite-out/kite
  run "kite mcp call budget: 1,000,000 lines" python3 -B -I tests/bench/mcp_budget.py kite-out/kite
  run "scan budget: a 5,000,000-character word, a 10 MB line, 1,000,000 lines (kite mcp)" python3 -B -I tests/bench/long_scan_budget.py kite-out/kite
  run "join budget: J over 500,000 lines (kite mcp)" python3 -B -I tests/bench/join_budget.py kite-out/kite
  run "range operator budget: gg=G, gg>G, gggUG over 1,000,000 lines (kite mcp)" python3 -B -I tests/bench/range_op_budget.py kite-out/kite
  run "search and pair budget: n / N with a dense pattern on a 10 MB line, pair keys with no pair on 200,000 lines (kite mcp)" python3 -B -I tests/bench/search_pair_budget.py kite-out/kite
  run "type and call budget: 40,000 lines and 1 MB through type, the call limit (kite mcp)" python3 -B -I tests/bench/type_budget.py kite-out/kite
  run "file picker budget: 300,000 files, the first frame and each key (pty)" python3 -B -I tests/bench/picker_budget.py kite-out/kite
}

if [ "$#" -eq 0 ]; then
  set -- unit build e2e pty bench
fi
for group in "$@"; do
  case "$group" in
    unit|build|e2e|pty|bench) "$group" ;;
    *) echo "scripts/test.sh: unknown group $group (unit, build, e2e, pty, bench)" >&2; exit 2 ;;
  esac
done
echo "== all tests passed"
