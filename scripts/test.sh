#!/bin/sh
# Every test, one after the other (never in parallel):
#   nix develop -c ./scripts/test.sh            # or: make test
# 1. Sky unit tests  2. build  3. end-to-end tests through `kite mcp`
# 4. LSP end-to-end tests with real servers  5. pty smoke test of the terminal UI
set -eu
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/.."
echo "== sky unit tests"
sky test tests/BufferTest.sky tests/ConfigTest.sky tests/MotionTest.sky tests/EditorTest.sky tests/LspTest.sky tests/EndOfFileTest.sky
echo "== build"
./scripts/build.sh
echo "== end-to-end (kite mcp)"
python3 -B -I tests/e2e/test_kite.py kite-out/kite
echo "== language servers end-to-end (kite mcp + gopls, sky lsp)"
python3 -B -I tests/e2e/test_lsp.py kite-out/kite
echo "== terminal smoke test (pty)"
python3 -B -I tests/tui/smoke.py kite-out/kite
echo "== all tests passed"
