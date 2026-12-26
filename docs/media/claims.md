# Claims in the show-and-tell video

Every comparison the video makes, with its source and the date it was
checked. Each claim states a fact about another project, not a judgement of
it. All of these editors are good work by their authors; the video only says
where Kite makes a different choice. Check the sources again before the video
is used after the date below, because each one can change.

Checked on 2026-12-25.

## Helix

- **The last release is 25.07.1, of 18 July 2025.** No release since then
  (17 months). The `master` branch is still active (last commit
  2026-11-30), so "no release" is the fair wording, not "no activity".
  Source: <https://github.com/helix-editor/helix/releases> (GitHub API,
  `repos/helix-editor/helix/releases`, newest `25.07.1`,
  `published_at` 2025-07-18).
- **Helix has no plugin system in a release yet.** The plugin work (Steel,
  a Scheme) is the open pull request #8675, "Add Steel as an optional plugin
  system", opened 2023-10-31, not merged, 338 comments, last updated
  2026-12-19. Source: <https://github.com/helix-editor/helix/pull/8675>.

## Neovim

- **A Neovim set-up is usually a Lua config plus a plugin manager that the
  user keeps up.** The reference starter config, kickstart.nvim, is one
  `init.lua` of 1,039 lines (commit `33f589f611`, 2026-12-21). Source:
  <https://github.com/nvim-lua/kickstart.nvim/blob/master/init.lua>.
- **Plugin managers change.** packer.nvim says it "is currently unmaintained"
  since August 2023 and points users to lazy.nvim. Source:
  <https://github.com/wbthomason/packer.nvim#readme>. Neovim 0.12 then added
  a built-in plugin manager, `vim.pack` ("Built-in plugin manager:
  |vim.pack|", `runtime/doc/news-0.12.txt`). Source:
  <https://github.com/neovim/neovim/blob/v0.13.0/runtime/doc/pack.txt>. The
  newest release is v0.13.0, of 2026-12-09
  (<https://github.com/neovim/neovim/releases/tag/v0.13.0>).
- Fair note: Neovim is very active and `vim.pack` makes a plugin manager
  optional. The video says only that there is a config to keep up.

## Kakoune

- **Kakoune's extension model is the shell.** A `%sh{...}` block runs a
  shell command and uses its output ("the command `echo %sh{date}` will echo
  the output of the `date` command"), and values reach the shell as `kak_*`
  environment variables. Source:
  <https://github.com/mawww/kakoune/blob/master/doc/pages/expansions.asciidoc>.
  Newest release: v2026.05.21 (<https://github.com/mawww/kakoune/releases>).
- Kite takes the same idea: a plugin is a shell line, with the editor state in
  `KITE_*` variables ([docs/commands.md](../commands.md)). The difference is
  the keys: Kakoune has its own key set, and Kite keeps the Vim motions and the
  Helix select-then-act model. The video does not show Kakoune on screen; this
  note is the credit.

## VS Code

- **VS Code is a desktop app: "a small download (< 200 MB) and has a disk
  footprint of < 500 MB"**, with 1 GB of RAM recommended. Source:
  <https://code.visualstudio.com/docs/supporting/requirements>. The video says
  "a desktop app of up to 500 MB on disk, outside the terminal".
- For comparison, the Kite 0.1.0 binary for macOS arm64 is about 50 MB and
  runs in the terminal, also over SSH.

## Kite (what the demos show)

Each of these is shown on screen in the recording, from the v0.1.0 release
binary, in a clean home directory with no `kite.toml`:

- no config file is needed (`kite .`, then `SPC f`);
- `gopls` is found on `PATH` (`gd`, `K`), [docs/lsp.md](../lsp.md);
- a plugin is one shell line in `[commands]`, [docs/commands.md](../commands.md);
- `dd` and `/search` (Vim), `x` then `d` and select then `c` (Helix) work, [docs/keys.md](../keys.md);
- `kite mcp` takes keys from an agent and writes the file, [docs/mcp.md](../mcp.md).

## Sky (what Kite is written in)

- **Sky's stated goal is "If it compiles, it works": "No nulls, no
  exceptions, exhaustive `case`, and every effect is a typed `Task`."**
  Source: <https://github.com/anzellai/sky#readme>. The README says this as
  Sky's aim and its effect on Kite ("whole classes of crashes are ruled out
  when Kite compiles"), not as a promise that Kite has no bugs.
