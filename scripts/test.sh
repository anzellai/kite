#!/bin/sh
# Every test, one after the other (never in parallel):
#   nix develop -c ./scripts/test.sh            # or: make test
# 1. Sky unit tests  2. build  3. end-to-end tests through `kite mcp`
# 4. files on disk end-to-end  5. LSP end-to-end tests with real servers
# 6. pty smoke test of the terminal UI, and the one rule of d / c / y in a pty  7. open-time budget on a 200,000-line file
# 8. key, write and memory budget on one 10 MB line
# 9. scroll budget of the built-in colouring on a 200,000-line .c file
# (the built-in colouring has its own end-to-end step after step 3, and the
#  plugin recipes and seeded random keys on 200,000 lines run with the other
#  kite mcp suites)
# 10. kite mcp call budget on a 1,000,000-line file
# 11. scan budget: every line-scanning key on a 5,000,000-character word, a
#     10 MB line and a 1,000,000-line paragraph (constant stack, bounded time)
# 12. join budget: J over 500,000 lines, the range operators (= > gU) over
#     1,000,000 lines, and the MCP type tool and call limit
# 13. the terminal UI with pylsp on a large Python file: the edit reaches the
#     server and the editor is then idle
# Every step has its own hard timeouts (each kite mcp call, each pty wait, a
# watchdog on the pty run), so the run cannot hang.
set -eu
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/.."
echo "== sky unit tests"
sky test tests/BufferTest.sky tests/ConfigTest.sky tests/MotionTest.sky tests/EditorTest.sky tests/LspTest.sky tests/EndOfFileTest.sky tests/HighlightTest.sky tests/RulesTest.sky tests/IndentStyleTest.sky tests/UpgradeTest.sky tests/ProfileTest.sky tests/HelixKeysTest.sky tests/VimKeysTest.sky tests/UndoPropertyTest.sky
echo "== build"
./scripts/build.sh
echo "== end-to-end (kite mcp)"
python3 -B -I tests/e2e/test_kite.py kite-out/kite
echo "== files on disk end-to-end (kite mcp)"
python3 -B -I tests/e2e/test_files.py kite-out/kite
echo "== more keys, commands, directories, long lines, highlighting (kite mcp)"
python3 -B -I tests/e2e/test_more.py kite-out/kite
echo "== built-in colouring: blocks over lines, keywords, Markdown (kite mcp)"
python3 -B -I tests/e2e/test_highlight.py kite-out/kite
echo "== editing: pick lines, counts, history, completion, operators, wrap, pairs, blocks (kite mcp)"
python3 -B -I tests/e2e/test_editing.py kite-out/kite
echo "== rules: waiting operator, explicit selections, pairs, blocks, shared history (kite mcp)"
python3 -B -I tests/e2e/test_rules.py kite-out/kite
echo "== Vim keys: dd / yy after a selection keep the register and count, case operators, S, >>, ==, numbered registers (kite mcp)"
python3 -B -I tests/e2e/test_vim.py kite-out/kite
echo "== key profile helix: select then act, Helix menus, an unknown profile (kite mcp)"
python3 -B -I tests/e2e/test_profile_helix.py kite-out/kite
echo "== key profile vim: operators, counts, registers, Visual modes, leader keys (kite mcp)"
python3 -B -I tests/e2e/test_profile_vim.py kite-out/kite
echo "== typing code: nested closers, blank lines, indent rules, continuation (kite mcp)"
python3 -B -I tests/e2e/test_indent.py kite-out/kite
echo "== kite upgrade against a local fake release (no network): the running copy is replaced, nothing else"
python3 -B -I tests/e2e/test_upgrade.py kite-out/kite
echo "== a paste over 1 MiB in 1 MiB pieces is one paste and one undo step (kite mcp)"
python3 -B -I tests/e2e/test_paste.py kite-out/kite
echo "== kite --health and :health"
python3 -B -I tests/e2e/test_health.py kite-out/kite
echo "== plugin recipes of docs/recipes.md: blame, jq, fmt, sort, test runner (kite mcp)"
python3 -B -I tests/e2e/test_recipes.py kite-out/kite
echo "== seeded random keys of the hybrid profile on 200,000 lines: no error, no hang (kite mcp)"
python3 -B -I tests/e2e/test_random_keys.py kite-out/kite
echo "== language servers end-to-end (kite mcp + gopls, sky lsp, pylsp)"
python3 -B -I tests/e2e/test_lsp.py kite-out/kite
echo "== terminal smoke test (pty)"
python3 -B -I tests/tui/smoke.py kite-out/kite
echo "== the one rule of d / c / y typed 0.25 s apart, then :wq (pty)"
python3 -B -I tests/tui/one_rule.py kite-out/kite
echo "== idle: no output with no input, a resize and a change on disk still show (pty)"
python3 -B -I tests/tui/idle.py kite-out/kite
echo "== open-time budget: 200,000 lines (pty)"
python3 -B -I tests/bench/open_budget.py kite-out/kite
echo "== long-line budget: one 10 MB line (pty)"
python3 -B -I tests/bench/long_line_budget.py kite-out/kite
echo "== scroll budget: 200,000-line .c with block comments (pty)"
python3 -B -I tests/bench/scroll_budget.py kite-out/kite
echo "== kite mcp call budget: 1,000,000 lines"
python3 -B -I tests/bench/mcp_budget.py kite-out/kite
echo "== scan budget: a 5,000,000-character word, a 10 MB line, 1,000,000 lines (kite mcp)"
python3 -B -I tests/bench/long_scan_budget.py kite-out/kite
echo "== join budget: J over 500,000 lines (kite mcp)"
python3 -B -I tests/bench/join_budget.py kite-out/kite
echo "== range operator budget: gg=G, gg>G, gggUG over 1,000,000 lines (kite mcp)"
python3 -B -I tests/bench/range_op_budget.py kite-out/kite
echo "== type and call budget: 40,000 lines and 1 MB through type, the call limit (kite mcp)"
python3 -B -I tests/bench/type_budget.py kite-out/kite
echo "== terminal UI idle after edits to a large Python file with pylsp (pty)"
python3 -B -I tests/tui/lsp_idle.py kite-out/kite
echo "== all tests passed"
