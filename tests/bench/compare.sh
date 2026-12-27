#!/bin/sh
# Run tests/bench/compare.py for Kite, Helix, Neovim and Kakoune on the three
# files of `compare.py --make`. The other editors come from the nixpkgs that
# flake.lock pins. Usage: tests/bench/compare.sh FILES_DIR [RUNS]
set -eu
dir=$1
runs=${2:-5}
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
np=$(nix eval --raw --impure --expr "(builtins.getFlake (toString $root)).inputs.nixpkgs.outPath")
# The unwrapped binaries: the nixpkgs wrappers of Neovim and Kakoune are bash
# scripts, and their start would count as the editor's start-up.
hx=$(nix build --no-link --print-out-paths "$np#helix")/bin/hx
nvim=$(nix build --no-link --print-out-paths "$np#neovim-unwrapped" | head -1)/bin/nvim
kak=$(nix build --no-link --print-out-paths "$np#kakoune-unwrapped" | head -1)/bin/kak
kite=$root/kite-out/kite
"$kite" --version
"$hx" --version
"$nvim" --version | head -1
"$kak" -version
for f in small.txt lines-200k.txt line-10mb.txt; do
  python3 -B -I "$here/compare.py" kite "$dir/$f" --runs "$runs" -- "$kite"
  python3 -B -I "$here/compare.py" helix "$dir/$f" --runs "$runs" -- "$hx"
  python3 -B -I "$here/compare.py" neovim "$dir/$f" --runs "$runs" -- "$nvim" --clean
  python3 -B -I "$here/compare.py" kakoune-n "$dir/$f" --runs "$runs" -- "$kak" -n
  python3 -B -I "$here/compare.py" kakoune "$dir/$f" --runs "$runs" -- "$kak"
done
