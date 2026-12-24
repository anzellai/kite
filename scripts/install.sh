#!/bin/sh
# Build kite and copy it to ~/.local/bin/kite (or $KITE_INSTALL_DIR).
#   nix develop -c ./scripts/install.sh
# The binary is self-contained; it runs outside the dev shell. Language
# servers and fd / rg / sd are found on PATH when kite runs.
set -eu
root="$(cd "$(dirname "$0")/.." && pwd)"
dest="${KITE_INSTALL_DIR:-$HOME/.local/bin}"
"$root/scripts/build.sh"
mkdir -p "$dest"
# Copy to a new name, then rename: replacing a running binary in place can
# get it killed on macOS.
cp -f "$root/kite-out/kite" "$dest/kite.new"
mv -f "$dest/kite.new" "$dest/kite"
echo "installed $dest/kite"
case ":$PATH:" in
  *":$dest:"*) ;;
  *) echo "note: $dest is not on PATH" ;;
esac
