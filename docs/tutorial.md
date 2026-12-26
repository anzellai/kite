# Kite in ten minutes

This page takes you through a first session with Kite. It uses the default
keys (the `hybrid` profile). If you come from Helix or Vim, read
[from-helix.md](from-helix.md) or [from-vim.md](from-vim.md) after this page.
Every key is in [keys.md](keys.md).

`SPC` is the space bar. `C-d` is Ctrl-d. `<Enter>` is the Enter key.

## 1. Open a file

Make a file to practise on, then open it:

```sh
printf 'alpha beta gamma\nfoo(bar, baz)\nthe end\n' > practice.txt
kite practice.txt
```

Other ways to start:

- `kite` with no file opens an empty scratch buffer.
- `kite src/main.go:42` opens a file at line 42.
- `kite .` opens the file tree of the directory.

Kite needs no config file. The bottom line is the status line: the mode
(`NOR` in Normal mode), the file name and the cursor position. Messages show
below it.

If you are lost, press `SPC ?`. It lists every key and command in a picker.
Type to filter the list, and Enter runs the entry.

## 2. Move

You are in Normal mode. Keys move and select. They do not type text.

| Key | Moves |
|---|---|
| `h` `j` `k` `l` or the arrows | left, down, up, right |
| `w` `b` `e` | to the next word, the previous word, the word end |
| `0` `^` `$` | to the line start, the first non-blank, the line end |
| `gg` `G` | to the first line, the last line |
| `C-d` `C-u` | half a page down, up |
| `f` + char | to the next char on the line (`;` repeats it) |
| `mm` | to the matching bracket |
| `:12` + `<Enter>` | to line 12 |

A number before a key repeats it: `3j` moves down three lines.

## 3. Select

Kite selects first, then acts, as Helix does. Some moves also select:

- `w`, `b` and `e` select the word they move over.
- `x` selects the line. Press `x` again to add the next line.
- `%` selects the whole buffer.
- `v` turns on extend mode (the status line shows `SEL`). Then every move
  makes the selection larger. Press `v` again to stop.
- `mi(` selects inside the brackets around the cursor, `ma(` with the
  brackets. `miw` selects the word.
- Esc removes the selection. The cursor stays.

Try it: put the cursor on `alpha` and press `w`. The word and the space after
it are selected.

## 4. Edit

| Key | Does |
|---|---|
| `i` / `a` | Insert mode before / after the selection |
| `o` / `O` | a new line below / above, in Insert mode |
| Esc (or `C-c`) | back to Normal mode |
| `d` | delete the selection |
| `c` | delete the selection and go to Insert mode |
| `y` | copy (yank) the selection |
| `p` / `P` | paste after / before the selection |
| `r` + char | replace each selected character with char |
| `J` | join this line and the next |
| `.` | do the last change again |

Try it: press `x` on the first line, then `d`. The line goes.

With nothing selected, `d`, `c` and `y` wait for a Vim motion: `dd` deletes
the line, `dw` a word, `ciw` changes the word, `3yy` copies three lines. The
status line shows the operator while it waits. Esc cancels it. The full rule:
[keys.md](keys.md#the-one-rule-for-d-c-and-y).

## 5. Undo and redo

`u` undoes the last change. `U` (or `C-r`) does it again. All the text you
type in one visit to Insert mode is one undo step.

## 6. Save and quit

| Command | Does |
|---|---|
| `:w` + `<Enter>` (or `SPC w`) | write the file |
| `:w other.txt` | write to another file |
| `:wq` or `:x` | write and quit |
| `:q` | quit (refused while a buffer has unsaved changes) |
| `:q!` | quit and drop the changes |

`:` opens the command line. Up and Down go through the command history.
Tab completes command names and file names.

Ctrl-C never quits. Kite also keeps a recovery copy of each unsaved buffer
while you edit, so a closed terminal loses at most a second of typing (see
[files.md](files.md#recovery-files)).

## 7. Search

| Key | Does |
|---|---|
| `/` + text + `<Enter>` | search forward (the text is a regular expression) |
| `?` + text + `<Enter>` | search backward |
| `n` / `N` | the next / previous match |
| `*` | search for the word under the cursor |
| `:noh` | hide the match colours |

The match is selected, so `d` or `c` after a search acts on it.

To replace: `:%s/foo/bar/g` replaces every `foo` in the buffer.
`:s/foo/bar/` works on the cursor line, or on the selected lines.

## 8. Pickers

A picker is a list you filter by typing. Down, `C-n` or Tab go to the next
entry, Up or `C-p` to the previous one. Enter opens the entry, Esc closes the
picker.

| Key | Picker |
|---|---|
| `SPC f` | files under the working directory (with `fd`) |
| `SPC F` | files in the directory of the current file |
| `SPC /` | search the text of every file (with `rg`) |
| `SPC b` | open buffers (`gn` and `gp` also go to the next and previous buffer) |
| `SPC e` | the file tree (`j` `k` move, `l` or Enter opens, `h` goes up, `q` closes) |
| `SPC ?` | every key and command |

Kite uses `fd` and `rg` when they are on `PATH`. Without them it uses
`git ls-files` or `find`, and `grep`.

## 9. A language server

Kite starts the usual language server for a file when it is on `PATH`. There
is nothing to set up. For example, with `gopls` installed:

```sh
kite main.go
```

If no server is found, the status line shows `no LSP`. The list of servers
Kite looks for is in [lsp.md](lsp.md).

With a server running:

| Key | Does |
|---|---|
| `gd` | go to the definition |
| `gr` | the references, in a picker |
| `K` | hover: the type and the docs (the next key closes it) |
| `]d` / `[d` | the next / previous diagnostic |
| `SPC d` | the diagnostics of this file, in a picker |
| `SPC r` | rename the symbol in every file |
| `SPC a` | code actions |
| `SPC s` | the symbols of this file |
| `C-o` | jump back to where you were |

In Insert mode a completion list opens by itself. `C-n` and `C-p` move in
it, Tab accepts. The file is formatted when you write it
(`[editor] format-on-save`). `:lsp-info` shows each server and its state.

## 10. Check what Kite found: `:health`

`:health` (or `kite --health` in the shell) shows:

- the program Kite uses for each job (files, grep, replace), or that it found
  none,
- the language server for each language, and whether it is on `PATH`,
- the config file Kite read, and its warnings,
- the key profile and the indent defaults.

Run it when something does not work as you expect. `:messages` lists every
warning and the full text of errors.

## Next

- Change the keys to your habits: `keys = "helix"` or `keys = "vim"` under
  `[editor]` in `~/.config/kite/kite.toml`
  ([keys.md](keys.md#profiles-hybrid-helix-or-vim)).
- Add a plugin, which is one shell line in `[commands]`
  ([commands.md](commands.md)).
- Every option with its default: [kite.toml.example](../kite.toml.example).
