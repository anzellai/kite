#!/bin/sh
# Build if needed, then run kite. Inside the dev shell:
#   nix develop -c ./scripts/run.sh file.txt
#   nix develop -c ./scripts/run.sh mcp file.txt
set -eu
root="$(cd "$(dirname "$0")/.." && pwd)"
if [ ! -x "$root/kite-out/kite" ] || [ -n "$(find "$root/src" -newer "$root/kite-out/kite" -name '*.sky' 2>/dev/null | head -1)" ]; then
  "$root/scripts/build.sh" >&2
fi
exec "$root/kite-out/kite" "$@"
