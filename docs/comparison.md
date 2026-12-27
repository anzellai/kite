# Kite, Helix, Neovim and Kakoune

Helix, Neovim and Kakoune are mature editors with many users. Kite is young
(before 1.0). This page says what each of them does better than Kite today,
and where Kite makes a different choice. Each claim has a source: a page of
the other editor's docs, or a Kite file. The versions are Helix 25.07.1,
Neovim 0.12 and Kakoune 2026.04.12, unless a line says otherwise. Checked on
2026-12-26. For the start-up time, key latency and memory of all four, see
[benchmarks.md](benchmarks.md).

If you find a claim here that is wrong, or unfair, please open an issue.

## What the others do better

### Helix

- **Multiple selections.** `C` adds a cursor on the next line and `S` splits
  a selection into one selection per regex match, and every edit then acts
  on all of them. Kite has one selection.
  Source: <https://docs.helix-editor.com/keymap.html>, and Kite
  [keys.md](keys.md#what-each-profile-lacks).
- **Tree-sitter.** Highlighting, indentation and motions use tree-sitter
  grammars: `A-o` grows the selection to the parent syntax node, `]f` goes
  to the next function, `mif` selects inside a function. This works with no
  language server. Kite has no grammar files: its colours come from the
  language server, else from a small built-in colouring, and it has no
  syntax-aware motions.
  Sources: <https://docs.helix-editor.com/keymap.html>,
  <https://docs.helix-editor.com/guides/textobject.html>, and Kite
  [highlighting.md](highlighting.md).
- **Splits.** `C-w v` and `C-w s` split the window. Kite has one window
  (`:vs` and `:sp` say so).
  Source: <https://docs.helix-editor.com/keymap.html#window-mode>, and Kite
  [keys.md](keys.md#commands-).
- **Formatting a selection.** `=` formats the selections. Kite formats the
  whole buffer. Source: <https://docs.helix-editor.com/keymap.html>, and Kite
  [from-helix.md](from-helix.md).
- **More users and a longer history.** More languages are set up in
  `languages.toml`, and more people have found the bugs.
  Source: <https://docs.helix-editor.com/lang-support.html>.

Helix has no plugin system in a release yet. The work is the open pull
request <https://github.com/helix-editor/helix/pull/8675> (Steel, a Scheme).
Kite has no plugin runtime either: a plugin is a shell command.

### Neovim

- **A full scripting API.** Lua runs inside the editor and can reach every
  part of it: buffers, windows, key maps, autocommands, the language server
  client, tree-sitter. Kite has no scripting language.
  Sources: <https://neovim.io/doc/user/lua.html>,
  <https://neovim.io/doc/user/api.html>.
- **A large plugin ecosystem.** Many plugins exist for almost any need:
  pickers, file trees, Git, debuggers, test runners, completion. Since 0.12 a
  plugin manager is built in (`vim.pack`). Kite's "plugins" are shell lines
  in `[commands]`, which can open a picker, replace text or open a file, and
  nothing more.
  Sources: <https://neovim.io/doc/user/pack.html>, and Kite
  [commands.md](commands.md).
- **Vim compatibility.** Neovim keeps almost all of Vim: marks, the full ex
  command line (`:g`, `:normal`, ranges such as `:'<,'>`), registers, folds,
  the undo tree, the quickfix list, spelling. Kite's vim profile covers the
  Normal and Visual mode keys most people use, and lists what is missing.
  Sources: <https://neovim.io/doc/user/vim_diff.html>, and Kite
  [from-vim.md](from-vim.md).
- **Windows, tabs and a terminal.** Splits, tab pages and `:terminal`.
  Kite has one window and no terminal buffer.
  Sources: <https://neovim.io/doc/user/windows.html>,
  <https://neovim.io/doc/user/terminal.html>.
- **Tree-sitter and a language server client**, both built in. Tree-sitter
  text objects come from a plugin (nvim-treesitter-textobjects).
  Sources: <https://neovim.io/doc/user/treesitter.html>,
  <https://neovim.io/doc/user/lsp.html>.
- **Other front ends.** A GUI can drive Neovim over its msgpack-RPC API
  (`nvim --embed`). Kite has one front end for people (the terminal) and one
  for programs (`kite mcp`).
  Source: <https://neovim.io/doc/user/ui.html>, and Kite [mcp.md](mcp.md).

### Kakoune

- **Multiple selections at the centre.** Kakoune has no global replace
  command: you select the buffer, select the regex matches inside it, and
  edit them all at once. Kite has one selection, and uses `:s` and `:sd`
  for a replace.
  Source: <https://kakoune.org/why-kakoune/why-kakoune.html>.
- **Client and server.** One editing session runs in a server process, and
  several clients (in tmux panes or terminal windows) can show different
  buffers of it. Kite is one process with one window.
  Source: <https://kakoune.org/why-kakoune/why-kakoune.html>.
- **Shell integration everywhere.** `%sh{...}` runs a shell command inside
  any Kakoune command, with the editor state in `kak_*` variables, and
  `kak -p <session>` takes commands from a shell script. Kite took this idea
  for its plugins, with less reach: a Kite command runs only when you call
  it, and it cannot change options or key maps.
  Sources: <https://github.com/mawww/kakoune/blob/master/doc/pages/expansions.asciidoc>,
  and Kite [commands.md](commands.md).
- **Small and fast.** In [benchmarks.md](benchmarks.md) Kakoune uses the
  least memory of the four on every file, starts first with `-n`, and has
  the lowest key latency on the small file and the 200,000-line file.

Kakoune has no language server client of its own. Most users add
kakoune-lsp, a separate program
(<https://github.com/kakoune-lsp/kakoune-lsp>).

## What Kite does differently

These are choices, each with a cost. They are not claims that Kite is
better.

| Kite | The cost |
|---|---|
| No config is needed. One `kite.toml` with no script holds colours, options, keys and shell commands ([kite.toml.example](../kite.toml.example)). | Less control than a Lua config (Neovim) or kakscript (Kakoune). |
| Language servers start from `PATH` with no config, as in Helix (gopls, rust-analyzer, pyright, clangd and the others in [lsp.md](lsp.md)). | Fewer languages set up than Helix's `languages.toml`. |
| Colours come from the language server's semantic tokens, with no grammar files to install ([highlighting.md](highlighting.md)). | A language with no server gets only a basic colouring, and there are no syntax-aware motions. |
| Three key profiles: `hybrid` (Helix's select-then-act plus Vim operators on a plain cursor), `helix` and `vim` ([keys.md](keys.md#profiles-hybrid-helix-or-vim)). | Each profile is a subset of the editor it copies ([from-helix.md](from-helix.md), [from-vim.md](from-vim.md)). |
| A plugin is a shell line, as in Kakoune, with the file, the cursor and the selection in `KITE_*` variables ([commands.md](commands.md)). | No events, no hooks, no new UI from a plugin. |
| `kite mcp` runs the same editor core headless, so an agent sends keys and reads the screen, the buffer and the diagnostics ([mcp.md](mcp.md)). | It is one more surface to keep stable. |
| Every unsaved buffer has a copy in a private recovery store, written a second after the last change and on SIGHUP or SIGTERM ([files.md](files.md#recovery-files)). | Vim and Neovim have swap files that do a similar job. |
| One binary (about 50 MB for macOS arm64) with no runtime files. Search and file finding use `fd` and `rg` when they are on `PATH` ([commands.md](commands.md#built-ins-that-use-the-same-tools)). | A large binary: the Go and Sky runtimes are in it. Kakoune's `kak` is about 3 MB and Neovim's `nvim` about 5 MB (the nixpkgs builds for macOS arm64, without their runtime files). |
| Written in Sky, a language that compiles to Go and aims for "if it compiles, it works" (no nulls, exhaustive `case`, typed effects). Source: <https://github.com/anzellai/sky#readme>. | A young language and a young editor: fewer users have tested them. |

## Limits of Kite today

From the README ([Known limits](../README.md#known-limits)):

- One selection (no multiple cursors) and one window (no splits).
- No tree-sitter, so no syntax-aware motions or text objects.
- No scripting language and no plugin manager.
- The language server gets the whole document on each change (no
  incremental sync). No inlay hints, no workspace symbol search.
- Grapheme clusters are simplified (no Hangul jamo, flags or Indic rules).
