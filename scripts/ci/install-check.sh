#!/bin/sh
# Run inside a clean Linux container (CI job `install`, also the WSL 2 path):
#   docker run --rm -v "$PWD:/src:ro" ubuntu:24.04 sh /src/scripts/ci/install-check.sh
# Installs curl, runs this checkout's install.sh against the latest GitHub
# release, then checks kite --version, kite --health and one edit and save
# through `kite mcp`.
set -eu
if command -v apk >/dev/null 2>&1; then
  apk add --no-cache curl >/dev/null
elif command -v apt-get >/dev/null 2>&1; then
  apt-get update -qq >/dev/null
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl ca-certificates >/dev/null
fi
echo "== $(uname -s) $(uname -m), $(head -1 /etc/os-release 2>/dev/null || true)"
sh /src/install.sh
kite="$HOME/.local/bin/kite"
"$kite" --version | grep -E '^kite [0-9]+\.[0-9]+\.[0-9]+$'
"$kite" --health > /tmp/health.txt
head -3 /tmp/health.txt
grep -q "keys" /tmp/health.txt
work="$(mktemp -d)"
cd "$work"
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"ci","version":"0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"keys","arguments":{"keys":"ihello from a container<esc>:w<ret>"}}}' \
  | "$kite" mcp note.txt > /tmp/mcp.out
grep -qx "hello from a container" note.txt || { echo "the save did not reach note.txt"; cat /tmp/mcp.out; exit 1; }
echo "install, --version, --health and a save: ok"
