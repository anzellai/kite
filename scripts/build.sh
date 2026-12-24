#!/bin/sh
# Build kite into kite-out/kite. Run inside the dev shell:
#   nix develop -c ./scripts/build.sh
set -eu
cd "$(dirname "$0")/.."
sky build src/Main.sky
mkdir -p kite-out
cp -f .skyapp/terminal-tui/sky-out/app kite-out/kite.new
mv -f kite-out/kite.new kite-out/kite
echo "built kite-out/kite"
