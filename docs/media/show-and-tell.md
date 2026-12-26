# Show-and-tell video

A video of about 85 seconds: what Kite is, and why to try it. Captions on
screen, no voice needed. Every comparison it makes has a source in
[claims.md](claims.md).

Files:

- [show-and-tell.mp4](show-and-tell.mp4) (1920x1080) and
  [show-and-tell.gif](show-and-tell.gif) (800 px wide, for the README).
- [tapes/](tapes/): one [VHS](https://github.com/charmbracelet/vhs) tape for
  each terminal scene. The first line of a tape is its caption.
- [../../scripts/record-demo.sh](../../scripts/record-demo.sh): renders the
  whole video with one command.

## Render it again

```sh
KITE_BIN=$(command -v kite) scripts/record-demo.sh /tmp/kite-video
```

The script takes VHS, ttyd, ffmpeg, the font and every tool the demo uses
(`gopls`, `rg`, `fd`, `sd`, `jq`, `git`) from one pinned nixpkgs, so only Nix
and a `kite` binary are needed. It builds a small Go project in a new
temporary home with no `kite.toml`, records each tape, adds the caption band,
makes the title cards, and joins them. Change a caption or a key in a tape,
then run the script again. Check a few frames before you use a new render
(`ffmpeg -ss 5 -i show-and-tell.mp4 -frames:v 1 frame.png`).

## Script

| Time | Scene | On screen | Caption |
|---|---|---|---|
| 0-7 s | Hook | Card: "Your editor should not be a second job" | Neovim: power, and an init.lua and plugin manager to keep up. Helix: no plugin system yet, last release July 2025. VS Code: a desktop app of up to 500 MB on disk, outside the terminal. |
| 7-11 s | What | Card: "Kite" | A modal terminal editor. Zero config. Plugins are shell lines. Your Vim and Helix habits keep working. |
| 11-18 s | Zero config | `kite .` opens the tree, `SPC f`, type `cart`, Enter | No config file. Open a project with "kite ." and find a file with SPC f. |
| 18-29 s | LSP | `kite main.go:10`, `fT`, `gd` to `cart.go`, `K` shows the docs | gopls is on PATH, so Kite uses it. gd goes to the definition, K shows the docs. |
| 29-43 s | Plugin | `cat kite.toml` (two lines), `:todo`, the `rg` picker, Enter | A plugin is one shell line in kite.toml. Here rg feeds a picker. |
| 43-59 s | Habits | `dd`, `u`, `x` then `d`, `u`, `/discount`, `c`, `coupon` | Vim habits (dd, /search) and Helix habits (x then d, select then c) both work. |
| 59-76 s | MCP | three key calls in `agent.jsonl`, `kite mcp cart.go <agent.jsonl`, `git diff --stat` | kite mcp runs the same editor headless. An agent sends keys and sees the result. |
| 76-82 s | Install | Card: the `curl ... install.sh \| sh` line | macOS and Linux. Checks SHA-256 and build provenance. |
| 82-86 s | Call to action | Card: "Try it on your own project", github.com/anzellai/kite | v0.1.0, Apache-2.0 |

## Optional voice-over

> Your editor should not be a second job. Neovim is powerful, but you keep a
> config and a plugin manager alive. Helix is lovely, but it has no plugins
> yet. VS Code is a whole desktop app.
>
> Kite is a modal editor for the terminal, with nothing to set up.
>
> Open a project. There is no config file. Find a file with space f.
>
> Go to a definition. Kite found gopls on your PATH and started it. No setup.
>
> Want a plugin? It is one shell line. Here, rg lists every TODO in a picker.
>
> Your habits keep working: Vim's dd and search, Helix's select then act.
>
> And an agent can drive the same editor over MCP. It sends keys, and it sees
> what you would see.
>
> One line installs it, and checks what it downloads. Try Kite on your own
> project.
