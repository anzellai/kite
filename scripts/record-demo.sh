#!/usr/bin/env bash
# Render the Kite show-and-tell video (docs/media/show-and-tell.md).
#
#   scripts/record-demo.sh [OUT_DIR]
#
# Writes OUT_DIR/show-and-tell.mp4 (1920x1080) and OUT_DIR/show-and-tell.gif.
# OUT_DIR defaults to a new temporary directory. The scenes are the VHS tapes
# in docs/media/tapes/. The captions are the "# caption:" line of each tape and
# the card texts below. VHS, ttyd, ffmpeg, the font and every tool the demo
# shows come from one pinned nixpkgs, so the host's versions do not matter.
# Only Kite itself comes from outside: $KITE_BIN, else `kite` on PATH.
set -euo pipefail

NIXPKGS="github:NixOS/nixpkgs/d2459b10f99a84d4807eb2be29a0bb2ff2330323"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if [ -z "${KITE_DEMO_IN_NIX:-}" ]; then
  KITE_BIN="${KITE_BIN:-$(command -v kite || true)}"
  if [ -z "$KITE_BIN" ] || [ ! -x "$KITE_BIN" ]; then
    echo "record-demo: no kite binary; set KITE_BIN or put kite on PATH" >&2
    exit 1
  fi
  FONT_DIR="$(nix build --no-link --print-out-paths "$NIXPKGS#dejavu_fonts")"
  export KITE_BIN FONT_DIR KITE_DEMO_IN_NIX=1
  pkgs=()
  for p in vhs ttyd ffmpeg jq ripgrep fd sd git go gopls bashInteractive coreutils; do
    pkgs+=("$NIXPKGS#$p")
  done
  exec nix shell "${pkgs[@]}" -c bash "$0" "$@"
fi

OUT="${1:-$(mktemp -d "${TMPDIR:-/tmp}/kite-demo.XXXXXX")}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
WORK="$OUT/work"
mkdir -p "$WORK/clips" "$WORK/bin"
FONT="$FONT_DIR/share/fonts/truetype/DejaVuSans.ttf"
FONT_BOLD="$FONT_DIR/share/fonts/truetype/DejaVuSans-Bold.ttf"
FONT_MONO="$FONT_DIR/share/fonts/truetype/DejaVuSansMono.ttf"

# A clean demo home and project: no kite.toml, no editor state.
DEMO_HOME="$WORK/home"
DEMO_DIR="$WORK/shop"
for d in "$DEMO_HOME" "$DEMO_DIR"; do
  if [ -e "$d" ]; then mv -f "$d" "$d.old.$$"; fi
done
mkdir -p "$DEMO_HOME" "$DEMO_DIR"
cat > "$DEMO_DIR/go.mod" <<'EOF'
module example.com/shop

go 1.24
EOF
cat > "$DEMO_DIR/main.go" <<'EOF'
package main

import "fmt"

func main() {
	items := []Item{
		{Name: "tea", Price: 350},
		{Name: "scone", Price: 275},
	}
	fmt.Println("total:", Total(items))
}
EOF
cat > "$DEMO_DIR/cart.go" <<'EOF'
package main

// Item is one line of a shopping cart, priced in pence.
type Item struct {
	Name  string
	Price int
}

// Total adds up the price of every item.
func Total(items []Item) int {
	sum := 0
	for _, it := range items {
		sum += it.Price
	}
	// TODO: apply the discount code
	return sum
}
EOF
printf '# shop\n\nA tiny cart. TODO: add a discount code.\n' > "$DEMO_DIR/README.md"
(cd "$DEMO_DIR" && git init -q . && git add . &&
  git -c user.name=demo -c user.email=demo@example.invalid commit -qm init)

# Files a scene copies in while hidden (VHS Type cannot carry nested quotes).
cat > "$WORK/kite.toml" <<'EOF'
[commands]
todo = 'echo pick; rg --vimgrep TODO .'
EOF
call() { printf '{"jsonrpc":"2.0","id":%s,"method":"tools/call","params":{"name":"keys","arguments":{"keys":"%s"}}}\n' "$1" "$2"; }
{ call 1 '/TODO<ret>'; call 2 'xd'; call 3 ':w<ret>'; } > "$WORK/agent.jsonl"
export KITE_DEMO_TOML="$WORK/kite.toml" KITE_DEMO_AGENT="$WORK/agent.jsonl"

ln -sf "$KITE_BIN" "$WORK/bin/kite"
export HOME="$DEMO_HOME" KITE_DEMO_DIR="$DEMO_DIR"
export PATH="$WORK/bin:$PATH"
unset KITE_CONFIG XDG_CONFIG_HOME
export GOFLAGS=-mod=mod GOTOOLCHAIN=local GIT_PAGER=cat PAGER=cat
# Warm gopls so the first scene that needs it does not wait on a cold cache.
(cd "$DEMO_DIR" && go vet ./... && gopls check main.go >/dev/null 2>&1 || true)

W=1920
H=1080
CAP_H=140   # the caption band under each terminal scene
BG=0x1e1e2e
FG=0xcdd6f4
ACCENT=0x89b4fa

# card NAME SECONDS TITLE LINE...: a full-screen text card.
card() {
  local name="$1" secs="$2" title="$3"
  shift 3
  printf '%s' "$title" > "$WORK/$name.title"
  printf '%s\n' "$@" > "$WORK/$name.body"
  ffmpeg -loglevel error -y -f lavfi -i "color=c=$BG:s=${W}x${H}:d=$secs:r=30" \
    -vf "drawtext=fontfile=$FONT_BOLD:textfile=$WORK/$name.title:fontcolor=$ACCENT:fontsize=80:x=(w-tw)/2:y=h*0.25,\
drawtext=fontfile=${CARD_FONT:-$FONT}:textfile=$WORK/$name.body:fontcolor=$FG:fontsize=${CARD_SIZE:-50}:line_spacing=28:text_align=C:x=(w-tw)/2:y=h*0.45" \
    -pix_fmt yuv420p -c:v libx264 -preset medium -crf 20 "$WORK/clips/$name.mp4"
}

# scene TAPE: record a tape, then add its caption band.
scene() {
  local tape="$1" name
  name="$(basename "$tape" .tape)"
  sed -n 's/^# caption: //p' "$tape" > "$WORK/$name.caption"
  {
    cat "$ROOT/docs/media/tapes/settings.tape"
    printf 'Output "%s"\n' "$WORK/$name.raw.mp4"
    grep -v '^# caption:' "$tape"
  } > "$WORK/$name.tape"
  (cd "$DEMO_DIR" && vhs "$WORK/$name.tape")
  ffmpeg -loglevel error -y -i "$WORK/$name.raw.mp4" \
    -vf "scale=$W:$((H - CAP_H)):force_original_aspect_ratio=decrease,pad=$W:$H:(ow-iw)/2:0:color=$BG,\
drawtext=fontfile=$FONT:textfile=$WORK/$name.caption:fontcolor=$FG:fontsize=44:x=(w-tw)/2:y=h-$CAP_H+($CAP_H-th)/2,fps=30" \
    -pix_fmt yuv420p -c:v libx264 -preset medium -crf 20 -an "$WORK/clips/$name.mp4"
}

card 00-hook 7 "Your editor should not be a second job" \
  "Neovim: power, and an init.lua and plugin manager to keep up." \
  "Helix: no plugin system yet, last release July 2025." \
  "VS Code: a desktop app of up to 500 MB on disk, outside the terminal."
card 00-what 4 "Kite" \
  "A modal terminal editor. Zero config." \
  "Plugins are shell lines. Your Vim and Helix habits keep working."
for t in "$ROOT"/docs/media/tapes/0[1-9]-*.tape; do scene "$t"; done
CARD_FONT="$FONT_MONO" CARD_SIZE=34 card 98-install 6 "Install" \
  "curl -fsSL https://raw.githubusercontent.com/anzellai/kite/main/install.sh | sh" \
  "" "macOS and Linux. Checks SHA-256 and build provenance."
card 99-cta 4 "Try it on your own project" \
  "github.com/anzellai/kite" "v0.1.0  ·  Apache-2.0"

: > "$WORK/list.txt"
for c in "$WORK"/clips/*.mp4; do printf "file '%s'\n" "$c" >> "$WORK/list.txt"; done
ffmpeg -loglevel error -y -f concat -safe 0 -i "$WORK/list.txt" \
  -c:v libx264 -preset slow -crf 24 -pix_fmt yuv420p -movflags +faststart \
  "$OUT/show-and-tell.mp4"
ffmpeg -loglevel error -y -i "$OUT/show-and-tell.mp4" \
  -vf "fps=6,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none" \
  "$OUT/show-and-tell.gif"
ls -l "$OUT/show-and-tell.mp4" "$OUT/show-and-tell.gif"
