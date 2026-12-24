# Kite keys

Kite is select-then-act, like Helix: a motion makes a selection, and an action
works on it. A collapsed selection is the cursor (one cell). Some motions come
from Vim where they read better (`0`, `^`, `$`, `G`, `C-d`, `{ }`, `;`).

`SPC` is the space bar. `C-x` is Ctrl-x. In `kite.toml` every key here can be
rebound (see `kite.toml.example`). `SPC ?` lists every binding in a picker.

## Normal mode

### Move

| Key | Action |
|---|---|
| `h j k l`, arrows | move (a vertical move keeps the column) |
| `w` `b` `e` | select to the next word start / previous word start / word end |
| `W` `B` `E` | the same for WORDs (anything between blanks) |
| `0`, `gh`, Home | line start |
| `^`, `gs` | first non-blank character |
| `$`, `gl`, End | line end |
| `gg` | first line |
| `G`, `ge` | last line |
| `C-d` / `C-u` | half a page down / up |
| `C-f` / `C-b`, PageDown / PageUp | a page down / up |
| `f` `t` `F` `T` + char | select to (`f`) or till (`t`) the next char on the line; `F` `T` go back |
| `;` | right after a find: repeat it; otherwise: collapse the selection |
| `,` | repeat the last find the other way |
| `}` / `{` | next / previous paragraph (blank line) |
| `mm` | matching bracket (from the bracket under the cursor, or the first one after it on the line) |
| `C-o` / `C-i` (Tab) | jump list back / forward (`gg`, `G`, search, `mm`, `:N` and file jumps are recorded) |
| `gn` / `gp` | next / previous buffer |

### Select

| Key | Action |
|---|---|
| `v` | toggle extend mode: motions move the head and keep the anchor (status shows `SEL`) |
| `x` | select the line; again extends down |
| `X` | select the line; again extends up |
| `%` | select the whole buffer |
| `;` | collapse the selection (see the find rule above) |
| `Esc` | collapse the selection and leave extend mode |
| `mi` + object | select inside: `w` word, `W` WORD, `p` paragraph, `(` `[` `{` `<` brackets, `"` `'` `` ` `` quotes |
| `ma` + object | select around (with the delimiters, or the space after a word) |

### Act

| Key | Action |
|---|---|
| `d` | delete the selection (and yank it) |
| `c` | change: delete the selection and insert (a whole-line selection keeps its line break) |
| `y` | yank the selection |
| `p` / `P` | paste after / before the selection (a yank that ends in a line break pastes as lines below / above) |
| `r` + char | replace every selected character |
| `D` / `C` | delete / change to the line end |
| `Y` | yank the whole line(s) |
| `J` | join the selected lines (or this line and the next) |
| `~` | toggle case |
| `>` / `<` | indent / unindent the selected lines by `tab-width` spaces |
| `u` / `U` | undo / redo (an Insert session is one step) |
| `.` | repeat the last change; when the change acted on a selection made just before it (`wd`, `xd`, `miwc`), the selection keys repeat too |
| `ms` + char | surround the selection with a pair: `(` `[` `{` `<` or the same char on both sides |
| `md` + char | delete the pair around the cursor |
| `mr` + from + to | replace the pair around the cursor |

### Insert

| Key | Action |
|---|---|
| `i` / `a` | insert before / after the selection |
| `I` / `A` | insert at the first non-blank / at the line end |
| `o` / `O` | open a line below / above (with the current line's indent) |

In Insert mode: text, Backspace, Delete, Enter (keeps the indent), Tab
(`tab-width` spaces), arrows, Home, End, `C-w` (delete a word back), `C-u`
(delete to the line start), `Esc` (back to Normal, the cursor steps back one).

### Search

| Key | Action |
|---|---|
| `/` / `?` | search forward / backward; the match is selected. The pattern is a regex (RE2), and one that does not compile is plain text |
| `n` / `N` | next / previous match (wraps round, with a message) |
| `*` | search the word under the cursor |

### Space menu

| Key | Action |
|---|---|
| `SPC f` | pick a file (`fd`, respects `.gitignore`) |
| `SPC F` | pick a file in the current file's directory |
| `SPC /` | grep (`rg`) into a picker; Enter goes to the match |
| `SPC b` | pick an open buffer |
| `SPC e` | file tree: open, focus, or (when focused) close |
| `SPC y` / `SPC p` | copy the selection to / paste from the system clipboard |
| `SPC ?` | every key and command in a picker; Enter runs the entry |
| `SPC w` | write the buffer |
| `SPC d` / `SPC D` | pick a diagnostic of this file / of every file (LSP) |
| `SPC r` | rename the symbol under the cursor in every file (LSP) |
| `SPC a` | pick a code action for the selection or the cursor line (LSP) |
| `SPC s` | pick a symbol of this file (LSP) |
| `SPC =` | format the buffer (LSP) |

### Language server

These need a language server (see [lsp.md](lsp.md)); without one they say so.

| Key | Action |
|---|---|
| `gd` | go to the definition (several: a picker) |
| `gy` | go to the type definition |
| `gi` | go to the implementation |
| `gr` | references in a picker |
| `K` | hover: type and docs in a box; the next key closes it (Esc only closes) |
| `]d` / `[d` | next / previous diagnostic in the file (wraps round); the message shows it |

In Insert mode, completion opens by itself after you type part of a name
(after a short pause) or a trigger such as `.`. `C-n` / Down and `C-p` / Up
move, Tab or Enter accepts, Esc closes the list (and stays in Insert mode),
and typing more narrows the list. After `(` or `,` a box shows the signature
of the call; `)` or Esc closes it.

## Pickers

Type to filter (each word must appear, case does not matter). Down, `C-n` or
Tab: next. Up or `C-p`: previous. Enter: open. Esc: close. Backspace and `C-w`
edit the filter.

## File tree

`j` `k` (or arrows) move, `l` or Enter opens a file or expands a directory
(Enter on an open directory collapses it), `h` collapses or goes to the parent,
Tab gives the focus back to the editor, `q` or Esc closes the tree. `SPC` and
`:` still work.

## Commands (`:`)

| Command | Action |
|---|---|
| `:w [path]` | write (to `path`, which renames the buffer) |
| `:wq [path]`, `:x` | write and quit |
| `:q` | quit; refuses while a buffer has unsaved changes |
| `:q!` | quit, dropping changes |
| `:e path[:line[:col]]` | open a file (a missing file opens as a new buffer) |
| `:bn` / `:bp` | next / previous buffer |
| `:bc` / `:bc!` | close the buffer (`:bd` works too) |
| `:buffers`, `:help` | the buffer picker, the key list |
| `:lsp-info` | the language servers: language, command, state, root |
| `:lsp-restart` | stop the current buffer's server (or all) and start it again |
| `:format` | format the buffer (LSP), as `SPC =` |
| `:sd find replace` | run `sd` on the selection, or on the whole buffer with no selection; quote words with spaces; flags such as `-F` pass through |
| `:<number>` | go to a line |
| `:<name> [args]` | run a `[commands]` entry from `kite.toml` (see `commands.md`) |
