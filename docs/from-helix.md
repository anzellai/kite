# Kite for Helix users

Put this in `~/.config/kite/kite.toml`:

```toml
[editor]
keys = "helix"
```

Kite then uses Helix's default keymap for the keys it has a command for. This
page says what stays the same, what is different and what is missing. It was
checked against Helix 25.07.1 and these Kite files:

- the key table: `helixNormal` in [`src/Kite/Keymap.sky`](../src/Kite/Keymap.sky),
  printed in [keys.md](keys.md#the-helix-table),
- the tests of the profile: [`tests/HelixKeysTest.sky`](../tests/HelixKeysTest.sky)
  and [`tests/ProfileTest.sky`](../tests/ProfileTest.sky).

The Helix side is from <https://docs.helix-editor.com/keymap.html> and
<https://docs.helix-editor.com/commands.html>.

`:keys` (or `SPC ?`) lists every key of the profile in use. If you prefer
Kite's own keys, which are Helix's select-then-act plus Vim operators on a
plain cursor, leave `keys` unset (`hybrid`).

## The same as in Helix

- The model: select, then act. `w` `b` `e` `W` `B` `E` select. `d` `c` `y`
  act on the selection at once. With no selection they act on the one
  character under the cursor, so `dd` deletes two characters, as in Helix.
- `x` selects the line, and `x` again adds the next one. `%` selects the
  buffer. `;` collapses the selection, `A-;` flips it. `v` is select mode.
- Moves: `h` `j` `k` `l`, `f` `t` `F` `T`, `G`, `C-u` `C-d` `C-f` `C-b`,
  `C-o` `C-i`, Home, End.
- The `g` menu: `gg` `ge` `gh` `gl` `gs`, `gd` `gy` `gr` `gi`, `gn` `gp`,
  `gf`, `gj` `gk`.
- The `m` menu: `mm`, `mi` and `ma` with an object, `ms` `mr` `md`.
- The `z` menu: `zz` `zc` `zm` `zt` `zb`, and `z` with `C-f` `C-b` `C-u`
  `C-d`.
- Edits: `i` `a` `I` `A` `o` `O`, `r`, `~`, `` ` `` and `` A-` ``, `>` `<`,
  `J`, `p` `P`, `"` + register, `.`, `u` `U`, `C-a` `C-x`, `C-c` (comment).
- Search: `/` `?` `n` `N` `*`. `s` selects a regex match inside the
  selection.
- The space menu: `f` `F` `b` `k` (hover) `s` `d` `D` `r` `a` `c` `/` `?`
  `y` `p`.
- `]d` `[d` (diagnostics), `]p` `[p` (paragraphs).
- `C-z` suspends to the shell.
- Language servers start from `PATH` with no config, as in Helix
  ([lsp.md](lsp.md)). `kite --health` is like `hx --health`.

## Different from Helix

| Helix | Kite (helix profile) |
|---|---|
| `s` makes one selection for each match | Kite has one selection: `s` selects the first match, `n` goes to the next |
| `=` formats the selections | `=` formats the whole buffer (language server) |
| `Q` records into the selected register (`"aQ`), `q` plays it | `Q` reads the register name next: `Qa` records into `a`, `Q` stops, `qa` plays |
| `space P` / `space Y` paste before / yank the main selection | the same as `space p` / `space y` |
| `[keys.normal.space]` nested tables in `config.toml` | one line per key sequence: `"space u" = ":upper"` under `[keys.normal]` |
| command names such as `move_char_left` | Kite's own names (`move_left`); `SPC ?` lists them |
| `:set auto-pairs false` | `:set noauto-pairs` (Vim style: `:set sw=2`, `:set wrap`) |
| `line-number = "relative"` | `line-numbers = "relative"` under `[editor]` |
| `[editor.soft-wrap] enable = true` | `wrap = true` under `[editor]` |
| a theme by name | colours under `[theme]` ([kite.toml.example](../kite.toml.example)) |
| colours from tree-sitter grammars | colours from the language server's semantic tokens, else a small built-in colouring ([highlighting.md](highlighting.md)) |
| Insert mode: `C-r` (insert a register), `C-k`, `C-d`, `C-h`, `A-d`, `C-x` (completion), `C-s` | not bound. Kite has `C-w`, `C-u`, `C-a` (line start), `C-e` (line end), and completion opens by itself |

## Missing in Kite

From [keys.md](keys.md#what-each-profile-lacks). Kite has one selection and
no tree-sitter, so these Helix keys have no command:

- Multiple selections: `C`, `A-C`, `,`, `A-,`, `(`, `)`, `K`, `A-K`, `S`,
  `A-s`, `&`, `_`, `A-minus`.
- Tree-sitter: `A-o` `A-i` `A-p` `A-n` `A-a` `A-e` `A-b`, and `]f` `]t`
  `]a` `]c` `]T` with their `[` keys.
- Shell: `|` `A-|` `!` `A-!` `$`. Use a `[commands]` entry instead
  ([commands.md](commands.md)): it gets the selection on standard input,
  and `replace` as its first output line puts its output in place of the
  selection.
- `X` and `A-x`, `R` (replace with yank), `A-d` `A-c` (no yank), `A-u`
  `A-U`, `A-.`, `A-*`, `C-s` (save selection).
- `gt` `gc` `gb` `ga` `gm` `g.` `gw` `g|`, `zj` `zk`, `]D` `[D` `]g` `[g`
  `]G` `[G`, `]space` `[space`.
- Space keys `j` `g` `S` `h` `'` `w` `C` `A-c` `R`.
- Windows: `C-w` and `space w`. Kite has one window. `:vs` and `:sp` say so.
  Use the buffer picker (`SPC b`) and `gn` `gp`.
- Typable commands such as `:sh`, `:pipe`, `:insert-output`, `:sort`,
  `:reflow`, `:theme`, `:vsplit`, `:hsplit`, `:cd` and `:config-open`. The
  commands Kite has are in [keys.md](keys.md#commands-).

## What Kite adds

These work in the helix profile too, because they are commands, not keys:

- Plugins as shell lines in `[commands]`, run with `:name`
  ([commands.md](commands.md)).
- `:s/pat/rep/g`, `:%s`, `:N,Ms` and `:sd find replace`.
- Recovery copies of unsaved buffers, kept while you edit, and `:recover`
  ([files.md](files.md#recovery-files)).
- `kite mcp`, so an agent can drive the editor ([mcp.md](mcp.md)).
- Any Kite command on a key of your own, for example block select:
  `"C-v" = "block_select"` under `[keys.normal]`.
