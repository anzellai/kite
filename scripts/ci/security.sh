#!/usr/bin/env bash
# Security checks for CI (and a maintainer's Mac), every tool pinned by
# version and by the SHA-256 of its archive:
#   security.sh gitleaks-diff <base>   secrets in the commits <base>..HEAD
#   security.sh gitleaks-history       secrets in the whole history
#   security.sh actionlint             lint .github/workflows
#   security.sh audit                  sky audit (govulncheck + OSV) and
#                                      sky audit --licences over the app's Go
# Run inside the dev shell (nix develop -c ...) for `audit`.
set -euo pipefail
cd "$(dirname "$0")/../.."

TOOLS="${KITE_CI_TOOLS:-${RUNNER_TEMP:-${TMPDIR:-/tmp}}/kite-ci-tools}"
mkdir -p "$TOOLS"

# name version platform url sha256
PINS=$(cat <<'PINS'
gitleaks 8.30.1 linux-x64 https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz 551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
gitleaks 8.30.1 darwin-arm64 https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_darwin_arm64.tar.gz b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5
actionlint 1.7.12 linux-x64 https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz 8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8
actionlint 1.7.12 darwin-arm64 https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_darwin_arm64.tar.gz aba9ced2dee8d27fecca3dc7feb1a7f9a52caefa1eb46f3271ea66b6e0e6953f
PINS
)

die() { echo "security.sh: $*" >&2; exit 1; }

platform() {
  case "$(uname -s)-$(uname -m)" in
    Linux-x86_64) echo linux-x64 ;;
    Darwin-arm64) echo darwin-arm64 ;;
    *) die "no pinned tools for $(uname -s) $(uname -m)" ;;
  esac
}

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

tool() {
  local name="$1" plat line version url sum
  plat="$(platform)"
  line="$(printf '%s\n' "$PINS" | awk -v n="$name" -v p="$plat" '$1 == n && $3 == p')"
  [ -n "$line" ] || die "no pin for $name on $plat"
  read -r _ version _ url sum <<<"$line"
  local bin="$TOOLS/$name-$version"
  if [ ! -x "$bin" ]; then
    local dl="$TOOLS/$name-$version.tar.gz"
    curl -fsSL --retry 4 --retry-delay 3 -o "$dl" "$url" || die "download of $name $version failed"
    local got; got="$(sha256_of "$dl")"
    [ "$got" = "$sum" ] || die "$name $version: SHA-256 $got, pinned $sum (refusing it)"
    local x="$TOOLS/x-$name"; mkdir -p "$x"
    tar -xzf "$dl" -C "$x" "$name"
    mv -f "$x/$name" "$bin"
    chmod 755 "$bin"
  fi
  echo "$bin"
}

case "${1:-}" in
  gitleaks-diff)
    base="${2:?base commit}"
    "$(tool gitleaks)" git --redact --no-banner --log-opts="$base..HEAD" . ;;
  gitleaks-history)
    "$(tool gitleaks)" git --redact --no-banner . ;;
  actionlint)
    "$(tool actionlint)" -color ;;
  audit)
    sky audit
    sky audit --licences ;;
  *)
    sed -n '2,10p' "$0"; exit 2 ;;
esac
