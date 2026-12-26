# Kite for Vim and Neovim users

Put this in `~/.config/kite/kite.toml`:

```toml
[editor]
keys = "vim"
```

Kite then uses Vim's Normal mode: motions move the cursor, and `d` `c` `y`
wait for a motion or a text object. This page says what stays the same, what
is different and what is missing. It was checked against these Kite files:

- the key tables: `vimNormal` and `vimVisual` in
  [`src/Kite/Keymap.sky`](../src/Kite/Keymap.sky), printed in
  [keys.md](keys.md#the-vim-table),
- the tests of the profile: [`tests/VimKeysTest.sky`](../tests/VimKeysTest.sky)
  and [`tests/ProfileTest.sky`](../tests/ProfileTest.sky).

The Vim side is from Vim's `:help` (<https://vimhelp.org/>) and Neovim's
default mappings (<https://neovim.io/doc/user/vim_diff.html#default-mappings>
and <https://neovim.io/doc/user/lsp.html#lsp-defaults>).

`:keys` (or `SPC ?`) lists every key of the profile in use. If you want
Helix's select-then-act with the Vim operators kept, leave `keys` unset
(`hybrid`, [keys.md](keys.md)).

## The same as in Vim

- Motions: `h` `j` `k` `l`, `w` `b` `e` `W` `B` `E`, `0` `^` `$`, `gg`
  `G`, `f` `t` `F` `T` with `;` and `,`, `{` `}`, `%`, `C-d` `C-u` `C-f`
  `C-b`, `gj` `gk`, `C-o` `C-i`, `/` `?` `n` `N` `*`.
- Operators wait for a motion or a text object: `d` `c` `y` `>` `<` `=`
  `gU` `gu` `g~`. `dd` `cc` `yy` `>>` `==` `gUU` work on lines. Counts go
  before the operator, before the motion or both (`2d3w` is six words).
- Text objects: `iw` `aw` `iW` `aW` `ip` `ap`, and `i` / `a` with `(` `)`
  `[` `]` `{` `}` `<` `>` `"` `'` `` ` ``.
- `x` `X` `s` `S` `r` `R` `D` `C` `J` `~`, `p` `P`, `u` and `C-r`, `.`,
  `C-a` `C-x`, `&`.
- Insert: `i` `a` `I` `A` `o` `O`. Esc or `C-c` goes back to Normal mode.
- Visual (`v`), Visual Line (`V`) and Visual Block (`C-v`). In Visual mode
  `d` `x` `c` `s` `y` `>` `<` `u` `U` `~` `J` `r` act on the selection,
  `iw` and the other text objects grow it, `o` goes to the other end. A
  block takes `I` and `A`.
- Registers: `"a`-`"z`, `"A`-`"Z` (append), `"0`-`"9`, `"-`, `"_`, `"+`
  (the system clipboard). The numbered registers move as in Vim.
- Macros: `q` + register, `q`, `@` + register, `@@`, `3@a`.
- `zz` `zt` `zb`, `ZZ` `ZQ`, `gf`, `C-z`.
- Commands: `:w` `:q` `:q!` `:wq` `:x` `:qa` `:wa` `:wqa` `:xa` `:cq`,
  `:e` `:e!`, `:bn` `:bp` `:bd` `:ls`, `:noh`, `:N` (go to line N),
  `:s/pat/rep/gi` with `:%s` and `:N,Ms`.
- `:set` with Vim's names: `sw` `ts` `so` `nu` `rnu` `et` `noet`, `wrap`
  `nowrap`.
- Neovim's language server keys: `K`, `grr`, `gri`, `grn`, `gra`, `gO`,
  `[d` `]d`.
- Neovim's comment keys: `gcc`, and `gc` in Visual mode.
- "jk to escape": `[keys.insert]` with `"j k" = "normal_mode"`.

## Different from Vim

| Vim or Neovim | Kite (vim profile) |
|---|---|
| `gd` finds the local declaration with a text search | `gd` asks the language server for the definition |
| `gD` finds the global declaration | `gD` goes to the type definition (language server) |
| `C-p` is "line up" | `C-p` opens the file picker |
| the leader is `\` and has no default mappings | Kite's own keys are on `SPC`: `SPC f f` files, `SPC f g` grep, `SPC f b` buffers, `SPC e` file tree, `SPC x x` diagnostics, `SPC c f` format ([keys.md](keys.md#leader-keys-of-the-vim-profile)) |
| Vim regular expressions (`\v`, `\<`, `\(`) | RE2 regular expressions, in `/` and in `:s`. In the replacement `$1` or `\1` is a group, `&` the whole match |
| `Y` yanks the line in Vim, to the line end in Neovim | `Y` yanks the line (Vim) |
| `~` toggles a character and moves right | `~` toggles the character and does not move |
| `p` leaves the cursor at the end of the pasted text | `p` leaves the cursor at its start |
| Visual `p` replaces the selection | Visual `p` pastes after the selection |
| Insert `C-a` inserts the last text, `C-e` copies the character below | Insert `C-a` goes to the line start, `C-e` to the line end |
| Insert `C-n` / `C-p` complete a word from the buffers | the language server's completion opens by itself; `C-n` / `C-p` move in it, Tab or `C-y` accepts |
| `3ix<Esc>` inserts `xxx` | `i` `a` `o` `O` take no count |
| `:set` takes every option | a small set ([keys.md](keys.md#commands-)) |
| `vimrc` or `init.lua` | one `kite.toml` with no script; a key runs a Kite command or a `:` line |
| colours from syntax files (and tree-sitter in Neovim) | colours from the language server's semantic tokens, else a small built-in colouring ([highlighting.md](highlighting.md)) |

## Missing in Kite

From [keys.md](keys.md#what-each-profile-lacks), and from the key tables:

- Marks: `m`, `'`, `` ` ``. The jump list (`C-o` `C-i`) works.
- `H` `M` `L`, `C-e` `C-y`, `#`, `g*`, `ge` `gE`, `gJ`, `gv`, `gi`, `U`
  (line undo), `+` `-` `_`, `C-]`, `gx`.
- Windows and tabs: `C-w`, `:split`, `:vsplit`, `:tabnew`. Kite has one
  window. `:vs` and `:sp` say so. Use `SPC f b`, `:bn` and `:bp`.
- Surround keys `ys` `cs` `ds`. Kite has the commands (`surround_add`,
  `surround_replace`, `surround_delete`): bind them in `[keys.normal]`.
- Ex ranges with marks (`:'<,'>`), `:g`, `:normal`, `:!` and the `!`
  filter. For a filter, write a `[commands]` entry
  ([commands.md](commands.md)): it gets the selection on standard input, and
  `replace` as its first output line puts its output in place of the
  selection.
- Text objects `is` `as` (sentence), `it` `at` (tag), and the aliases `ib`
  `iB`.
- Registers `"*`, `".`, `":`, `"/`, `"%`, `"=`.
- Insert keys `C-r` (insert a register), `C-o`, `C-t` `C-d` (indent),
  `C-v` (insert a character as it is).
- Folds, the undo tree (`g-` `g+`), spelling, the quickfix list (`:make`),
  the command-line window (`q:`).
- Vimscript and Lua. Kite has no scripting language. A plugin is a shell
  line in `[commands]`.

## What Kite adds

These work in the vim profile too:

- Pickers for files (`fd`), grep (`rg`), buffers, symbols and diagnostics,
  and a file tree, with no plugin.
- Language servers start from `PATH` with no config ([lsp.md](lsp.md)).
  `:health` shows what Kite found.
- `:sd find replace` runs `sd` on the selection or the buffer.
- Recovery copies of unsaved buffers, kept while you edit, and `:recover`
  ([files.md](files.md#recovery-files)).
- `kite mcp`, so an agent can drive the editor ([mcp.md](mcp.md)).
