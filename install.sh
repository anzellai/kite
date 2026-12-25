#!/bin/sh
# Install the latest Kite release:
#   curl -fsSL https://raw.githubusercontent.com/anzellai/kite/main/install.sh | sh
# macOS and Linux on amd64 / arm64 (Windows: run it inside WSL).
# Installs to ~/.local/bin/kite, or $KITE_INSTALL_DIR/kite. $KITE_RELEASE_DIR
# (a directory with the release files) takes the place of the download.
# While the repository is private, this needs the GitHub CLI signed in
# (`gh auth login`); the script never reads or prints a token.
set -eu

repo="anzellai/kite"
base="https://github.com/$repo/releases/latest/download"
dest="${KITE_INSTALL_DIR:-$HOME/.local/bin}"

fail() { echo "kite install: $*" >&2; exit 1; }

case "$(uname -s)" in
  Darwin) os=darwin ;;
  Linux) os=linux ;;   # WSL says Linux too
  *) fail "no Kite release for $(uname -s) (macOS and Linux; on Windows use WSL)" ;;
esac
case "$(uname -m)" in
  x86_64|amd64) arch=amd64 ;;
  arm64|aarch64) arch=arm64 ;;
  *) fail "no Kite release for $(uname -m) (amd64 and arm64)" ;;
esac
asset="kite-$os-$arch.tar.gz"

tmp="$(mktemp -d)"
trap 'rm -f "$tmp"/* 2>/dev/null; rmdir "$tmp" 2>/dev/null || true' EXIT INT TERM

if [ -n "${KITE_RELEASE_DIR:-}" ]; then
  # A directory with the release files (a mirror, or the tests).
  cp -f "$KITE_RELEASE_DIR/$asset" "$KITE_RELEASE_DIR/SHA256SUMS" "$tmp/" || fail "no $asset in $KITE_RELEASE_DIR"
elif command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
  gh release download -R "$repo" --pattern "$asset" --pattern SHA256SUMS --dir "$tmp" \
    || fail "gh release download failed"
else
  command -v curl >/dev/null 2>&1 || fail "needs curl (or gh)"
  for f in "$asset" SHA256SUMS; do
    curl -fsSL -o "$tmp/$f" "$base/$f" || fail "could not download $base/$f.
The repository is private for now: install the GitHub CLI, run \`gh auth login\`, then run this again."
  done
fi

want="$(awk -v n="$asset" '$2 == n || $2 == "*" n { print $1 }' "$tmp/SHA256SUMS")"
[ -n "$want" ] || fail "SHA256SUMS has no line for $asset"
if command -v sha256sum >/dev/null 2>&1; then
  got="$(sha256sum "$tmp/$asset" | awk '{ print $1 }')"
else
  got="$(shasum -a 256 "$tmp/$asset" | awk '{ print $1 }')"
fi
[ "$got" = "$want" ] || fail "checksum mismatch for $asset (SHA256SUMS: $want, download: $got)"

tar -xzf "$tmp/$asset" -C "$tmp" kite || fail "could not unpack $asset"
mkdir -p "$dest"
# A new name, then a rename: macOS kills a binary overwritten in place.
cp -f "$tmp/kite" "$dest/kite.new"
chmod 755 "$dest/kite.new"
mv -f "$dest/kite.new" "$dest/kite"
echo "installed $("$dest/kite" --version) to $dest/kite"
case ":$PATH:" in
  *":$dest:"*) ;;
  *) echo "add it to PATH:  export PATH=\"$dest:\$PATH\"" ;;
esac
