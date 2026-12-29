# Kite keys

Kite is select-then-act, like Helix: a motion makes a selection, and an action
works on it. A collapsed selection is the cursor (one cell). Some motions come
from Vim where they read better (`0`, `^`, `$`, `G`, `C-d`, `{ }`, `;`).

These are the keys of the `hybrid` profile, the default. To keep your Helix or
Vim habits, set `[editor] keys = "helix"` or `"vim"`: see
[Profiles](#profiles-hybrid-helix-or-vim), with the three tables.

## The one rule for `d`, `c` and `y`

Every selection carries a flag: it is **explicit** when a selecting command
made it, and **plain** when it is only the cursor after a cursor move.

- Explicit (made by a selecting command): `w` `b` `e` `W` `B` `E`, `x`, `%`,
  `*`, `n` `N`, a search (`/` `?`), `f` `t` `F` `T`, `mi` `ma`, `s`, a paste
  (`p` `P` select what they put in), extend mode `v`, line select `V`, a
  block `C-v`, and a selection that `u` or an edit kept.
- Plain (only the cursor): `h` `j` `k` `l`, the arrows, `gg` `G`, `0` `^`
  `$`, `{` `}`, `C-d` `C-u` and the page keys, `mm`, `;` (collapse), Esc,
  a mouse click, a jump (`gd`, `C-o`, a picker pick: they place the cursor,
  they do not select), and the cursor after an edit or after Insert mode.

The rule:

- **Plain cursor**: `d` `c` `y` `>` `<` `gU` `gu` `g~` `=` wait for a Vim
  motion or text object: `dd` `cc` `yy` (whole lines, `3dd`), `dw` `d$` `dj`
  `dG` `dfx` `dt)` `d/foo<Enter>`, `ciw` `ca(` `cw` (as `ce`), `>>`, `gUiw`,
  `2dw`, `d2w`. The status line (and the MCP `pending` field) shows the
  waiting operator (`d`, `2c`). Esc, or a key that is not a motion, ends it
  and changes nothing.
- **Explicit selection**: the operator acts on the selection at once, as in
  Helix, even when it is one cell wide (`wd` on `a,b c` deletes the `,`,
  `/x<Enter>d` deletes the match). The keys after it are never read back as
  part of a Vim operator. After `c` Kite is in Insert mode and every key is
  text: `wcclass<Esc>` on `foo bar` gives `class bar`. After `d` or `y`, `i`
  and `a` are Helix insert and append, never a text object: `wdiprint <Esc>`
  on `foo bar` gives `print bar`.
- **The one exception**: `dd` or `yy` straight after `d` or `y` on an
  explicit selection that lay on one line (a line break at its end counts)
  and that `x`, `X` or `%` did not make. Kite undoes the selection action and
  does the Vim line action on the line of Vim's cursor. A count before the
  first key or between the two keys counts lines (`w2dd`, `wd2d`,
  `/foo<Enter>2dd`, `w2d3d` is six lines), and the register named before it
  holds the lines (`w"ayy`, `w"Ayy` adds, `w"_dd` keeps nothing). So
  `/foo<Enter>dd`, `*dd`, `yypdd` and `wdd` delete the line. There is no
  `cc` exception and no text-object exception. After `x`, `X`, `%`, a
  selection over several lines, `v`, `V` or a block, the second `d` is a
  fresh operator that waits for a motion (`xxdd` deletes two lines and waits).

The same rule holds for the other operators: `>` and `<` (indent, unindent),
`=` (re-indent), `gU` `gu` `g~` (upper case, lower case, toggle case). With an
explicit selection they act on it at once (`x>`, `wgU`, `xx=`); after a plain
cursor move they wait for a motion or a text object, and the key again (or
`U` `u` `~` after `gU` `gu` `g~`) works on whole lines: `>>` and `<<` move
the line one level, `3>>` three lines, `>j`, `>ip`, `==`, `=G`, `gUiw`,
`gUU`, `guu`, `g~~`, `g~w`. `u` after one puts the cursor back where it
started, and `.` repeats it from Vim's cursor (also after a selecting motion:
`gUiw` then `w` then `.` upper-cases the next word).
`dd` deletes the line, `cc` keeps its indent. `j` `k` `gg` `G` and the page
keys make the operator work on whole lines; `h` `l` `b` `0` `^` `F` `T` `{`
`}` and searches stop before their far end (Vim's exclusive motions); `dw` on
the last word of a line keeps the line break, and `dw` / `cw` from a blank
take only the blanks (Vim). `u` after an operator puts the cursor back where
it started. `.` repeats the whole operator and motion.

## Block select (`C-v`)

The block is the rectangle of lines and **screen cells** between the anchor
and the head, so it covers what the screen shows: a tab takes the cells to
its tab stop and a wide character two cells. A corner on a tab or a wide
character counts all of its cells. A tab that the block's edge cuts is split
into spaces (the part inside goes with the block); a wide character the edge
cuts is inside the block whole. `$` makes the block go to each line's end
(Vim's `$` block), until a key moves the head sideways.

| Key | On a block |
|---|---|
| `d` / `c` / `y` | delete / change / yank the rectangle; the register holds it as a block |
| `x` | delete the rectangle, as `d` (not whole lines) |
| `o` / `O` | move the head to the opposite corner / to the other corner of its own line (Vim) |
| `r` + char | every character inside becomes the char |
| `~` | toggle the case inside |
| `>` / `<` | indent / unindent the text from the block's left edge |
| `C-c`, `gc` | toggle the comment of the block's lines |
| `I` / `i` | insert before the block on every line (lines that end before it are left alone) |
| `A` / `a` | append after the block on every line (short lines get spaces); after `$`, at each line's end with no padding |
| `p` / `P` (after a block yank or delete) | paste the block as columns: one line of the block per line from the cursor's line, after (`p`) or at (`P`) the cursor's cell; short lines get spaces, lines past the end are added |
| any other key that changes text | refused with a message; the block stays |

`.` repeats a block change on a block of the same height and width, from the
cursor: `<C-v>jd` then `jj.` deletes the next two lines' first column, and a
block `r`, `~`, `>`, `I…Esc` or `c…Esc` repeat the same way.

`SPC` is the space bar. `C-x` is Ctrl-x. In `kite.toml` every key here can be
rebound (see `kite.toml.example`). `SPC ?` lists every binding in a picker.

## Counts

A number before a key repeats it or gives it a line, as in Vim. The status
line shows the count while you type it; Esc clears it. `0` is a digit only
inside a count (`10j`); alone it is "line start".

| Count + key | Meaning |
|---|---|
| `3j` `3k` `3h` `3l`, arrows | move 3 times |
| `2w` `2b` `2e` `2W` `2B` `2E` | select 2 words (from the first word's start to the last word's end) |
| `3f` `3t` `3F` `3T` + char | the 3rd match on the line (`3t` stops before the 3rd) |
| `2;` `2,` | repeat the find 2 times |
| `5G`, `5gg` | go to line 5 |
| `2}` `2{`, `2C-d` `2C-u` `2C-f` `2C-b` | 2 paragraphs, half pages, pages |
| `3n` `3N` | the 3rd next / previous match |
| `2]d` `2[d`, `2gn` `2gp`, `2C-o` `2C-i` | 2 diagnostics, buffers, jumps |
| `3x`, `3X` | select 3 lines (down / up); `3xd` deletes them |
| `3>>` `3<<`, `3==`, `2gUU` | indent / unindent / re-indent / upper-case 3 lines; on a selection, `2>` `2<` indent / unindent it 2 levels |
| `2diw`, `3daw` | a word object counts words and the runs of blanks between them (Vim): `2diw` is the word and the blanks after it, `2daw` two words with their blanks, on the cursor's line |
| `3S` | change 3 lines (as `3cc`) |
| `3@a`, `2@@` | play a macro 3 times (also a macro with a search in it) |
| `3rx` | replace 3 characters with `x` |
| `3gcc` | toggle the comment of 3 lines |
| `2mi(`, `2ma{` | the 2nd bracket pair out from the cursor (a word object with a count: see `2diw` above) |
| `2"ayy`, `"a2yy` | a count before or after the register |
| `3dd`, `2yy`, `2cc`, `2dw`, `d3w` | an operator over lines or motions (the counts multiply: `2d3w` is six words) |
| `3J` | join 3 lines into one |
| `3p` `3P` | paste 3 copies (one undo step) |
| `3u` `3U` | undo / redo 3 steps |
| `3.` | repeat the last change 3 times |

A count goes up to 10,000,000; a digit that would make it larger drops the
count and says `count too large`, so a count is never cut to a smaller
number. A motion with a count stops at the end of the buffer (`9999999j` is
the last line), and a repeated key stops as soon as a repeat changes nothing
(`1000000u` stops at the oldest change), so a large count never hangs.

A digit in Normal mode is always a count (a binding on a digit has no
effect). Every other key ignores a count. With a selection, `d`, `c`, `y` act
on it, so the count goes on the motion that makes it: `3xd`, `2wd`, `2wc`.
With no selection the count goes on the operator or its motion: `3dd`, `d2w`
(see the rule above). A key that waits for another key keeps the count for
it: `3fx`, `3@a`, `3rx`. `o`, `O`, `i`, `a` take no count.

Large counts on `h`, `l` and the word motions cost one step: `1500000l` moves
there at once.

## Normal mode

### Move

| Key | Action |
|---|---|
| `h j k l`, arrows | move; a run of vertical moves keeps the screen column of where it started (Vim's goal column: tabs and wide characters count by their cells, and a short line between does not lose it); with soft wrap `j` `k` move by screen line |
| `gj` / `gk` | down / up one buffer line (with soft wrap off, the same as `j` / `k`) |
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
| `C-a` / `C-e` | line start / line end (as in the Helix and Neovim configs this mirrors; Insert mode too) |
| `zz` / `zt` / `zb` | scroll the cursor line to the middle / top / bottom |
| `gf` | open the file named under the cursor (`path`, `path:line`, `path:line:col`), beside the current file first, then in the working directory |
| mouse | the wheel scrolls three lines; a click moves the cursor (or picks a tree row) |

### Select

| Key | Action |
|---|---|
| `v` | toggle extend mode: motions move the head and keep the anchor (status shows `SEL`) |
| `V` | select whole lines (Vim's `V`): `j` `k` and the other motions add lines; `V` or Esc ends it |
| `C-v` | block (column) select: motions move one corner, the block is the rectangle of lines and screen cells between the corners (see "Block select" below). `C-v` or Esc ends it; status `BLK`, MCP mode `block` |
| `s` + regex + Enter | select the first match of the regex inside the selection (Helix `s`; Kite has one selection, so `n` goes to the next match) |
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
| `d` | delete the selection (and yank it); with no selection, wait for a motion (`dd`, `dw`: see the rule at the top) |
| `c` | change: delete the selection and insert (a whole-line selection keeps its line break, on the last line too: `Gxc` changes the last line); with no selection, wait for a motion (`cc`, `ciw`) |
| `y` | yank the selection; with no selection, wait for a motion (`yy`, `yw`) |
| `p` / `P` | paste after / before the selection (a yank that ends in a line break pastes as lines below / above) |
| `r` + char | replace every selected character |
| `D` / `C` | delete / change to the line end |
| `S` | change the whole line, keeping its indent (Vim's `S`, as `cc`); on a selection, its lines |
| `Y` | yank the whole line(s) |
| `J` | join the selected lines (or this line and the next) |
| `~` | toggle the case of the selection (or of the character under the cursor) |
| `gU` / `gu` / `g~` | upper case / lower case / toggle case: the selection, else wait for a motion (`gUiw`, `gUU`, `guu`, `g~~`) |
| `>` / `<` | indent / unindent by one level of the file's indent style: a tab line gets a tab, a space line the space unit ([files.md](files.md#indent-style)). The selected lines, else wait for a motion: `>>` `<<` the line, `>j`, `>ip` |
| `=` | re-indent by the language's rules (the indent Enter would give, a closer back to its block, a Go `case` at its `switch`; in Python a line only moves in under a `:` line): the selected lines, else wait for a motion (`==`, `=G`, `=ip`). One undo step |
| `u` / `U`, `C-r` | undo / redo (an Insert session is one step) |
| `+` / `-`, `C-x` | add / take the count (1 by default) to the number at or after the cursor on its line (a `-` before the digits is its sign; leading zeros stay). `C-a` is line start, not increment: see Move |
| `R` | Replace mode: typing goes over the text (Backspace puts it back); status `REP` |
| `&` | repeat the last `:s` on the cursor line |
| `q` + reg, `q` | record a macro into a register (`a`-`z`, `0`-`9`), `q` again stops |
| `@` + reg, `@@` | play a macro (a count plays it that many times), `@@` the last one |
| `"` + reg | the register of the next yank, delete or paste: `a`-`z` (`A`-`Z` adds to it), `0`-`9`, `-`, `_` (keeps nothing), `+` (the system clipboard) |

The numbered registers work as in Vim: `"0` holds the last yank made with no
register named; a delete or change of text with a line break in it moves
`"1`-`"8` to `"2`-`"9` and goes to `"1` (also when a register was named); a
smaller delete with no register named goes to `"-`. `"_` writes none of
them.

A macro stops as Vim's does: a key in it that fails (a search with no match,
`u` at the oldest change) stops the whole play, also the plays of a count and
of the macros it plays. A macro that plays itself stops at the 10th level
with an error. A count stops early when a play changes nothing (no edit, no
move, no mode change), so `9999999@a` stops at the end of the buffer. One
`@` plays at most 100,000 keys, nested plays included, then stops with
`macro: stopped after 100000 keys`.

| Key | Action |
|---|---|
| `ZZ` / `ZQ` | write if changed and quit (`:x`) / quit and drop changes (`:q!`) |
| `C-z` | suspend Kite to the shell. `fg` brings it back, and a file changed meanwhile is read again |
| `.` | repeat the last change; when the change acted on a selection made just before it (`wd`, `xd`, `miwc`), the selection keys repeat too |
| `C-c` | toggle the line comment of the selected lines (or the cursor line) |
| `gcc` | toggle the comment of the cursor line (Vim style) |
| `gc` | with a selection: toggle the comment of its lines (`xxgc`, `3xgc`) |
| `ms` + char | surround the selection with a pair: `(` `[` `{` `<` or the same char on both sides |
| `md` + char | delete the pair around the cursor |
| `mr` + from + to | replace the pair around the cursor |

### Insert

| Key | Action |
|---|---|
| `i` / `a` | insert before / after the selection |
| `I` / `A` | insert at the first non-blank / at the line end |
| `o` / `O` | open a line below / above, indented as Enter would: `o` after a line that opens a block (`func f() {`, `if x:`) is one level deeper, `O` above a line that closes one (`}`, `end`) is one level deeper than it. On a comment line both go on with the comment (`// `, `# `), and `o` on a Markdown list item or quote goes on with it (`O` too, except a numbered item); an empty comment or item does not go on |

In Insert mode: text, Backspace (in indentation made of spaces it goes back
to the previous indent stop, as Vim's softtabstop), Delete, Enter (keeps the
indent, see below), Tab
(one level of the file's indent style: a tab in a Go file or a Makefile, else
spaces), arrows, Home, End, `C-w` (delete a word back), `C-u`
(delete to the line start), `Esc` or `C-c` (back to Normal, the cursor steps
back one).

Auto-pairs (`[editor] auto-pairs = true`, the default, as in Helix; `:set
noauto-pairs` for this session):

- `(` `[` `{` put in their closer too when the next character is blank, the
  line end, a closer, `,` or `;`. Typing a closer that is under the cursor
  steps over it.
- A quote (`"` `'` `` ` ``) reads the line before the cursor to see whether
  it is inside a string. A quote that closes an open string of its kind steps
  over the quote under the cursor (or is typed alone): it never pairs, so
  `print(f"{name}")` typed key by key is exactly that. Inside a string of
  another kind, or after a backslash, a quote is a plain character.
- A quote that opens a string pairs when the next character is free and it
  does not follow a letter or a digit (`don't`, `it's` stay one quote). A
  string prefix may stand before it: Python `f` `b` `r` `u` `rb` `fr`
  (`f"…"`, `b'…'`). In Rust a `'` never pairs (lifetimes `<'a>`, `&'a str`).
  The third quote of `"""` or of a code fence ```` ``` ```` is typed alone.
- Backspace in an empty pair (`(|)`) removes both. Pastes and the MCP `type`
  tool put text in as it is.
- Enter keeps the line's indent. After `{` `[` `(` at the end of the text
  before the cursor (and `:` in Python) the new line is one indent level
  deeper; between a pair (`{|}`) the closer goes on its own line at the
  outer indent and the cursor is on the indented line between (Helix,
  Neovim). A closer typed at the start of a line (only blanks before it)
  moves back one level.
- After Enter split such a pair, typing the same closer on the line above it
  steps over the closer Kite put there (the cursor goes after it, and a line
  holding only blanks goes away), also with a `;` `,` `)` after it (`});`).
  Kite remembers every closer it put in (nested blocks each have theirs, the
  nearest below the cursor is the one), also after Esc and back in Insert
  mode (`o}`, `i}`), so `func f() {`, `if a {`, `b()`, `}`, `}` ends with two
  closers, not four. A closer that was in the file before is never stepped
  over: Kite forgets its records of a buffer when a change it does not follow
  (a delete, a paste, `u`, `U`) changes the number of lines.

Indent rules (Enter, `o`, `O`, Esc), by the file's language:

- The next line is one level deeper after a line that opens a block: `{`
  `[` `(` everywhere, `:` in Python (a `# comment` after it does not count:
  `if x:  # note`) and YAML (also `key: |` and `key: >`), `case …:` and
  `default:` in Go, `then` `do` `else` `{`, `case … in` and a `case`
  pattern (`a)`, `*)`) in shell, `then` `do` `else` `repeat` and
  `function (…)` in Lua, `do` (`do |x|`) and a line that starts with `def`
  `class` `module` `if` `unless` `while` `case` `begin` `else` `elsif`
  `when` in Ruby, an open tag not closed on the line in HTML and XML
  (`<div>`, `<p class="a">`; not `<br>`, `<img />`, a comment or the
  doctype), and in Sky, Elm and Haskell a line that ends in `=` (`f x =`;
  not `==` `/=` `<=` `>=`), `->` (a `case` branch), `let`, `of`, `then`,
  `else`, `where`, `do`, or `in` (not in Elm, where elm-format puts the body
  at the `in`). After a YAML list item `- key: x` the next line lines up
  under `key`. In C-like languages (Go, Rust, C, JavaScript, TypeScript,
  Java, …) a line that ends in `,` with a bracket still open (`foo(a,`) goes
  on one level deeper (gofmt); in JavaScript, TypeScript, C and Java a
  brace-less `if (x)`, `for (…)`, `while (…)` or `else` indents the next
  line only, and the line after it goes back.
- The next line is one level less after `return` `pass` `break` `continue`
  `raise` in Python, and after `;;` in shell.
- A line that closes a block goes back to the indent of the line that opened
  it, when you leave it with Enter or Esc: `fi` `done` `esac` `else` `elif`
  in shell, `end` `else` `elseif` `until` in Lua, `end` `else` `elsif` `when`
  `rescue` `ensure` in Ruby (nested blocks are counted; `esac` goes past the
  `case` patterns), a closing tag (`</div>`) in HTML and XML, and in Sky,
  Elm and Haskell `in` to its `let` and `else` (also `else if … then`) to its
  `if … then`. Enter between an open tag and its closing tag
  (`<div>|</div>`) puts the closing tag on its own line. In Python, `else:` `elif …:` `except …:` `finally:` go
  back as you type the `:`, and in Go `case …:` and `default:` go to the
  level of their `switch` (gofmt).
- A line comment (`//`, `#`, `--`, `;`, by the language) goes on to the new
  line; Enter on an empty comment line ends the comment (the marker goes).
  In C-like languages `/*` or `/**` goes on with ` * `, and a ` * ` line
  with `* `. A Markdown list item (`-` `*` `+`, `1.` with the next number,
  `- [ ]`) and a quote (`>`, also `> - item`) go on the same way, and Enter
  on an empty one ends it. A thematic break (`---`, `***`, `* * *`, `___`)
  is not an item. Tab right after a fresh list marker (`- ` with nothing
  after it) moves the whole item one level in; S-Tab moves the line one
  level out (in any file).
- A line that holds only the indent Kite put there (after Enter, `o`, `O`)
  is emptied when you leave it (Esc, Enter, up or down), as in Vim and
  Helix. Only that indent: a Tab or spaces you typed on the line, and a
  blank line that was in the file before (also Enter on it), are left
  alone, with tabs and with spaces.
- With no indent increase in the file to learn from (and no kite.toml or
  `.editorconfig` setting), the indent is the language's usual one: 2 spaces
  for YAML, Ruby, JavaScript, TypeScript, JSON, Nix, Lua, CSS (also SCSS,
  Less) and HTML (also XML, SVG, Vue), 4 for Python, Rust, Sky, Elm and
  Haskell, a tab for Go and Makefiles, else `tab-width` spaces ([files.md](files.md#indent-style)).

An Esc and the next key in one read of the terminal (`<Esc>:w<Enter>` typed
fast) can reach Kite as Alt and the key. When that Alt key has no binding,
Kite takes it as Esc and then the key, in Insert and Normal mode, so the
command line opens as expected.

`[keys.insert]` takes single keys and sequences. With `"j k" = "normal_mode"`
(Vim's "jk to escape"), `j` waits: `k` next leaves Insert mode and types
nothing. Any other key next, or no key for `[editor] key-timeout` ms (default
300), types the `j` as usual (then the other key). The status line shows the
waiting key.

Edits that replace a selection (`c`, `r`, `~`, `ms`, `:sd`, a `replace`
command) keep the text outside it and add no blank line, also on the last
line and in a file with no final newline. A whole-line selection ends in the
line's break; a replacement keeps it, so the lines stay lines. `d` of whole
lines takes their break with them; deleting every line leaves one empty line.

### Search

| Key | Action |
|---|---|
| `/` / `?` | search forward / backward; the match is selected. The pattern is a regex (RE2), and one that does not compile is plain text |
| `n` / `N` | next / previous match (wraps round, with a message) |
| `*` | search the word under the cursor |

### Space menu

| Key | Action |
|---|---|
| `SPC f` | pick a file (`fd`, respects `.gitignore`); the picker opens at once and fills while `fd` runs (`files (shown/total…)`), Esc stops it |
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
| `gr` | references in a picker; each entry shows its line, read from disk for a file that is not open |
| `K` | hover: type and docs in a box; the next key closes it (Esc only closes) |
| `]d` / `[d` | next / previous diagnostic in the file (wraps round); the message shows it |

In Insert mode, completion opens by itself after you type part of a name
(after a short pause) or a trigger such as `.`. `C-n` / Down and `C-p` / Up
move (no item is chosen until you move, as in Helix), Tab or `C-y` accepts
(the first item when none is chosen), Enter accepts only an item you moved
to and else breaks the line, Esc closes the list and leaves Insert mode (one
press, as in Helix and Vim),
and typing more narrows the list. After `(` or `,` a box shows the signature
of the call; `)` or Esc closes it.

## Soft wrap

`:set wrap` (or `[editor] wrap = true`) wraps a line longer than the window
on to the next screen rows; `:set nowrap` (the default) scrolls sideways.
With wrap on, `j` `k` and the arrows move by screen row and `gj` `gk` by
buffer line (the other way round from Vim, so the keys you press most follow
what you see). An operator with `j` or `k` (`dj`) still takes whole buffer
lines.

## Command line and search prompt

| Key | Action |
|---|---|
| Up / `C-p` | the previous entry of the history that starts with the text typed (Vim's prefix rule) |
| Down / `C-n` | the next entry; past the newest, the text typed |
| Tab / S-Tab | complete: the first Tab puts in the first candidate and lists all of them in the status line, the next Tab (S-Tab) goes to the next (previous) one |
| Backspace, `C-w`, `C-u` | delete a character, a word, the whole line |
| Esc, `C-c` | cancel |

`:` and `/` (with `?`) keep separate histories of the last 200 entries each.
Both are kept across restarts in `~/.cache/kite/history`
(`$XDG_CACHE_HOME/kite/history`), mode 0600.

Tab completes command names (the built-in ones and your `[commands]`), file
names after `:e`, `:o`, `:w`, `:wq` and the arguments of `[commands]` entries
(a directory gets a trailing `/`, a name with a space is quoted: `:w "my
notes.txt"`), and `:set` options.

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
| `:w [path]` | write (to `path`, which renames the buffer); refused when the file changed on disk since Kite read it |
| `:w! [path]`, `:wq! [path]` | write even when the file changed on disk |
| `:wq [path]`, `:x` | write and quit |
| `:reload`, `:reload!` | read the file from disk again (`!` drops unsaved changes); `u` undoes it |
| `:recover [n]`, `:recover-discard` | load a recovery copy of a Kite that no longer runs (a picker when there are several; `n` picks one, newest is 1), or delete the offered copies |
| `:line-ending [lf\|crlf]` | the line ending the next write uses (`:set-line-ending` too) |
| `:q`, `:qa` | quit Kite; refuses while any buffer has unsaved changes |
| `:wa` | write every buffer with unsaved changes |
| `:wqa`, `:xa` | write every buffer with unsaved changes, then quit |
| `:ls` | the buffers, numbered, `[+]` for unsaved changes |
| `:q!`, `:qa!` | quit, dropping changes |
| `:cq` | quit with exit status 1, writing nothing (to stop a `git commit` or a script) |
| `:s/pat/rep/[gi]`, `:%s/…`, `:N,Ms/…` | replace on the cursor line (or the selected lines), every line, or lines N to M. `pat` is a regex (as `/` and `:sd`); `rep` names groups as `$1` or `\1`, `&` is the whole match; `g` every match on a line (else the first), `i` ignore case; any punctuation can stand for `/`. One undo step. `&` repeats it |
| `:noh` | hide the search matches until the next search |
| `:set [option…]` | show or change an option for this session (with no option it also shows the buffer's indent and its source, [files.md](files.md#indent-style)): `shiftwidth=N` (`sw`, the buffer's indent in spaces), `tabstop=N` (`ts`), `scrolloff=N` (`so`), `number` (`nu`), `relativenumber` (`rnu`), `nonumber` (`nonu`), `norelativenumber`, `expandtab` (`et`) / `noexpandtab` (the buffer's indent), `format-on-save` / `noformat-on-save`, `key-timeout=N`, `wrap` / `nowrap`, `auto-pairs` / `noauto-pairs` |
| `:e!` | read the file from disk again, dropping unsaved changes (as `:reload!`) |
| `:vs`, `:sp`, `:new`, `:tabnew` | not supported yet: one window (buffers: `SPC b`, `gn`, `gp`); the message says so |
| `:e path[:line[:col]]`, `:o path` | open a file (a missing file opens as a new buffer; a directory opens the file tree there). The colon rule: [files.md](files.md#names-with-a-colon) |
| `:messages` | every kite.toml warning, and the full text of errors the status line only names, in a picker (`:config-warnings` too) |
| `:bn` / `:bp` | next / previous buffer |
| `:bc` / `:bc!` | close the buffer (`:bd` works too) |
| `:buffers`, `:help` | the buffer picker, the key list |
| `:keys` | the key list of the profile in use (`[editor] keys`), Visual-mode keys marked `(select)` |
| `:lsp-info` | the language servers: language, command, state, root |
| `:health`, `:tools` | what Kite found (as `kite --health`): the program of each tool job, the language server of each language, the config file and its warnings, the key profile, the indent defaults |
| `:lsp-restart` | stop the current buffer's server (or all) and start it again |
| `:format` | format the buffer (LSP), as `SPC =` |
| `:sd find replace` | run `sd` on the selection, or on the whole buffer with no selection; quote words with spaces; flags such as `-F` pass through |
| `:<number>` | go to a line |
| `:<name> [args]` | run a `[commands]` entry from `kite.toml` (see `commands.md`) |

A path with spaces is quoted, `:w "my notes.txt"` or `:e 'dir with space/a.txt'`,
or each space is escaped, `:w my\ notes.txt`. An unquoted `:w new name.txt` is
refused ("too many file names"), so it never writes a file called `new`.

## Comments

`C-c`, `gc` and `gcc` use the comment token of the file's language, found from
its extension: `//` (Go, Rust, C, C++, JavaScript, TypeScript, Java, Kotlin,
Swift, Zig, …), `#` (Python, shell, Ruby, YAML, TOML, Nix, Makefile, …), `--`
(Sky, Elm, Haskell, Lua, SQL), `;` (Lisp, Scheme, assembly), `;;` (Clojure),
`%` (TeX, Erlang), `"` (Vim), `<!-- -->` (HTML, XML, Markdown) and `/* */`
(CSS). An unknown file gets `#`. When every selected line is commented, the
toggle takes the comment off; else each non-blank line gets one at the
smallest indent of the lines. `[languages.<name>] comment = "..."` in
kite.toml changes the token for a language name or a bare extension
(`[languages.ini] comment = ";"`).

## Ctrl-C and quitting

Ctrl-C never quits. In the command line, a search, a picker or after `f`
`t` `r` `m`, it cancels like Esc. Quit with `:q` (refuses unsaved changes), `:q!`, `:qa`,
`:qa!`, `:wq` or `:x` (in `kite mcp` these do not end the session: the
message points at the `close` tool). Ctrl-C is a key in every terminal; a
key in the kitty keyboard protocol (a terminal set to send it) reads the same.

`C-z` suspends Kite to the shell (`fg` brings it back; a file changed
meanwhile is read again). In `kite mcp` it only says there is no terminal.

When the terminal tab closes (SIGHUP), on a `kill` (SIGTERM) or a SIGINT from
outside, Kite saves every unsaved buffer to its copy in the recovery store
(`~/.cache/kite/recover/`), prints the paths and exits (129, 143, 130). It
also keeps that copy while you edit (1 second after the last change). The
next `kite` on the file offers `:recover`. See
[files.md](files.md#recovery-files).

## Profiles: hybrid, helix or vim

One setting picks the key table:

```toml
[editor]
keys = "hybrid"   # hybrid (the default), helix or vim
```

The editor core is the same in all three: the commands, selections,
registers, counts, undo, `.`, macros, the pickers, the file tree and the
language server. A profile changes only which key runs which command, and,
for `vim`, the operator rule and Visual mode. `[keys.normal]`,
`[keys.insert]` and `[keys.select]` apply on top of the chosen profile. Any
other value is a warning at start-up (`:messages` shows it), and Kite uses
`hybrid`. `:keys` (or the help key, `SPC ?`) lists the keys of the profile in
use; its title names the profile (`keys and commands (vim)`).

For a guide to each profile, with what is the same, what differs and what is
missing, see [from-helix.md](from-helix.md) and [from-vim.md](from-vim.md).
New to Kite: [tutorial.md](tutorial.md).

- **hybrid** is Kite's own keys, described in the rest of this page: Helix's
  select-then-act, with Vim operators on a plain cursor (the one rule above).
- **helix** is Helix's select-then-act and nothing else. `d` `c` `y` act on
  the selection at once (on a plain cursor, the one character under it), and
  there is no Vim operator grammar: `dd` deletes two characters, `dw` deletes
  one character and then selects a word. `x` selects the line (again: the
  next), `w` `b` `e` select, `v` is select mode, `;` collapses, `A-;` flips.
  The `g`, `m`, `z`, `[`, `]` and space menus follow Helix's default keymap
  (docs.helix-editor.com/keymap.html).
- **vim** is Vim's cursor-first Normal mode. `w` `b` `e`, a search, `n`, `*`,
  a paste and `u` move the cursor and leave no selection. `d` `c` `y` `>` `<`
  `=` `gU` `gu` `g~` always wait for a motion or a text object (`dw`, `d2w`,
  `ciw`, `da(`, `dd`, `3yy`, `gUU`), with counts, registers (`"ayiw`) and `.`.
  `x` `X` `s` `S` `D` `C` `Y` work as in Vim. `v`, `V` and `C-v` are Visual,
  Visual Line and Visual Block mode: motions extend, and `d` `x` `c` `s` `y`
  `>` `<` `u` `U` `~` `J` `r` act on the selection, `i` / `a` take a text
  object (`viw`), `o` goes to the other end. Kite's own features are on the
  space leader, as with the usual Neovim plugins, and the language server keys
  are Neovim's defaults.

### Leader keys of the vim profile

| Key | Command |
|---|---|
| `SPC f f`, `C-p` | file picker (`fd`) |
| `SPC f d` | file picker in the current file's directory |
| `SPC f g` | search the project (`rg`) |
| `SPC f b` | buffer picker |
| `SPC f s`, `gO` | symbols of this file (LSP) |
| `SPC e` | file tree |
| `SPC x x` / `SPC x X` | diagnostics of this file / of every file |
| `SPC r n`, `grn` | rename (LSP) |
| `SPC c a`, `gra` | code action (LSP) |
| `SPC c f` | format (LSP) |
| `gd`, `gD`, `grr`, `gri`, `K` | definition, type definition, references, implementation, hover |
| `[d` / `]d` | previous / next diagnostic |
| `SPC y` / `SPC p` | system clipboard yank / paste |
| `SPC w` | write |
| `SPC ?` | this list (also `:keys`) |

### What each profile lacks

Kite has one selection (no multiple cursors) and no tree-sitter, so these
keys are not bound.

- **helix**: multiple-selection keys (`C`, `A-C`, `,`, `A-,`, `(` `)`, `K`,
  `A-K`, `S`, `A-s`, `&`, `_`, `A-minus`), tree-sitter keys (`A-o` `A-i`
  `A-p` `A-n` `A-a` `A-e` `A-b`, `]f` `]t` `]a` `]c` `]T` and their `[`
  keys), shell keys (`|` `A-|` `!` `A-!` `$`), `X` and `A-x` (line bounds),
  `R` (replace with yank), `A-d` `A-c` (no yank), `A-u` `A-U` (history),
  `A-.` (repeat motion), `A-*`, `C-s` (save selection), `gt` `gc` `gb` `ga`
  `gm` `g.` `gw` `g|`, `zj` `zk`, `]D` `[D` `]g` `[g` `]G` `[G`,
  `]space` `[space`, and the space keys `j` `g` `S` `h` `'` `w` `C` `A-c`
  `R`. `=` formats the whole buffer (Helix formats the selection). `Q` and
  `q` take a register name (`Qa` ... `Q`, then `qa`). `space P` and
  `space Y` do the same as `space p` and `space y`.
- **vim**: marks (`m`, `'`, `` ` ``), `H` `M` `L`, `C-e` `C-y`, `#`, `g*`,
  `gJ`, `gv`, `gi`, `U` (line undo), `+` `-` `_`, `C-w` windows, `ys` `cs`
  `ds` (surround; use `:` or `[keys.normal]` with `surround_add`), `C-]`,
  `gx`, ex ranges such as `:'<,'>`, and Visual `p` (it pastes after the
  selection; Vim replaces it). `~` toggles one character and does not move.
  `p` leaves the cursor at the start of the pasted text.

### The hybrid table

| Key | Command |
|---|---|
| `h` | `move_left` |
| `j` | `move_down` |
| `k` | `move_up` |
| `l` | `move_right` |
| `left` | `move_left` |
| `down` | `move_down` |
| `up` | `move_up` |
| `right` | `move_right` |
| `w` | `word_next` |
| `b` | `word_prev` |
| `e` | `word_end` |
| `W` | `long_word_next` |
| `B` | `long_word_prev` |
| `E` | `long_word_end` |
| `0` | `line_start` |
| `^` | `line_first_non_blank` |
| `$` | `line_end` |
| `home` | `line_start` |
| `end` | `line_end` |
| `g h` | `line_start` |
| `g l` | `line_end` |
| `g s` | `line_first_non_blank` |
| `g g` | `goto_top` |
| `g j` | `move_line_down` |
| `g k` | `move_line_up` |
| `G` | `goto_bottom` |
| `g e` | `goto_bottom` |
| `g n` | `buffer_next` |
| `g p` | `buffer_prev` |
| `C-d` | `half_page_down` |
| `C-u` | `half_page_up` |
| `C-f` | `page_down` |
| `C-b` | `page_up` |
| `pagedown` | `page_down` |
| `pageup` | `page_up` |
| `f` | `find_next_char` |
| `t` | `till_next_char` |
| `F` | `find_prev_char` |
| `T` | `till_prev_char` |
| `;` | `repeat_find_or_collapse` |
| `,` | `repeat_find_reverse` |
| `}` | `paragraph_next` |
| `{` | `paragraph_prev` |
| `m m` | `match_bracket` |
| `C-o` | `jump_back` |
| `C-i` | `jump_forward` |
| `tab` | `jump_forward` |
| `v` | `extend_mode` |
| `C-v` | `block_select` |
| `x` | `select_line` |
| `X` | `extend_line_up` |
| `%` | `select_all` |
| `esc` | `normal_escape` |
| `m i` | `select_inside` |
| `m a` | `select_around` |
| `d` | `delete` |
| `c` | `change` |
| `y` | `yank` |
| `p` | `paste_after` |
| `P` | `paste_before` |
| `r` | `replace_char` |
| `D` | `delete_to_line_end` |
| `C` | `change_to_line_end` |
| `Y` | `yank_line` |
| `J` | `join_lines` |
| `~` | `toggle_case` |
| `g ~` | `swap_case` |
| `g u` | `lowercase` |
| `g U` | `uppercase` |
| `>` | `indent` |
| `<` | `unindent` |
| `=` | `reindent` |
| `S` | `change_lines` |
| `u` | `undo` |
| `U` | `redo` |
| `.` | `repeat_change` |
| `C-c` | `toggle_comment` |
| `g c` | `comment` |
| `m s` | `surround_add` |
| `m d` | `surround_delete` |
| `m r` | `surround_replace` |
| `i` | `insert` |
| `a` | `append` |
| `I` | `insert_line_start` |
| `A` | `append_line_end` |
| `o` | `open_below` |
| `O` | `open_above` |
| `/` | `search_forward` |
| `?` | `search_backward` |
| `n` | `search_next` |
| `N` | `search_prev` |
| `*` | `search_word` |
| `:` | `command_mode` |
| `space f` | `file_picker` |
| `space F` | `file_picker_dir` |
| `space /` | `grep` |
| `space b` | `buffer_picker` |
| `space e` | `file_tree` |
| `space y` | `clipboard_yank` |
| `space p` | `clipboard_paste` |
| `space ?` | `help` |
| `space w` | `save` |
| `g d` | `goto_definition` |
| `g y` | `goto_type_definition` |
| `g i` | `goto_implementation` |
| `g r` | `goto_references` |
| `K` | `hover` |
| `] d` | `next_diagnostic` |
| `[ d` | `prev_diagnostic` |
| `space d` | `diagnostics_picker` |
| `space D` | `workspace_diagnostics` |
| `space r` | `rename_symbol` |
| `space a` | `code_action` |
| `space s` | `document_symbols` |
| `space =` | `format` |
| `V` | `select_line_mode` |
| `C-r` | `redo` |
| `z z` | `center_cursor` |
| `z t` | `cursor_top` |
| `z b` | `cursor_bottom` |
| `Z Z` | `write_quit` |
| `Z Q` | `quit_force` |
| `g f` | `goto_file` |
| `C-a` | `line_start` |
| `C-e` | `line_end` |
| `+` | `increment` |
| `-` | `decrement` |
| `C-x` | `decrement` |
| `R` | `replace_mode` |
| `&` | `repeat_substitute` |
| `s` | `select_regex` |
| `q` | `macro_record` |
| `@` | `macro_play` |
| `"` | `select_register` |
| `C-z` | `suspend` |
### The helix table

| Key | Command |
|---|---|
| `h` | `move_left` |
| `j` | `move_down` |
| `k` | `move_up` |
| `l` | `move_right` |
| `left` | `move_left` |
| `down` | `move_down` |
| `up` | `move_up` |
| `right` | `move_right` |
| `w` | `word_next` |
| `b` | `word_prev` |
| `e` | `word_end` |
| `W` | `long_word_next` |
| `B` | `long_word_prev` |
| `E` | `long_word_end` |
| `t` | `till_next_char` |
| `f` | `find_next_char` |
| `T` | `till_prev_char` |
| `F` | `find_prev_char` |
| `G` | `goto_bottom` |
| `home` | `line_start` |
| `end` | `line_end` |
| `C-b` | `page_up` |
| `pageup` | `page_up` |
| `C-f` | `page_down` |
| `pagedown` | `page_down` |
| `C-u` | `half_page_up` |
| `C-d` | `half_page_down` |
| `C-i` | `jump_forward` |
| `tab` | `jump_forward` |
| `C-o` | `jump_back` |
| `r` | `replace_char` |
| `~` | `toggle_case` |
| `` ` `` | `lowercase` |
| `` A-` `` | `uppercase` |
| `i` | `insert` |
| `a` | `append` |
| `I` | `insert_line_start` |
| `A` | `append_line_end` |
| `o` | `open_below` |
| `O` | `open_above` |
| `.` | `repeat_change` |
| `u` | `undo` |
| `U` | `redo` |
| `y` | `yank` |
| `p` | `paste_after` |
| `P` | `paste_before` |
| `"` | `select_register` |
| `>` | `indent` |
| `<` | `unindent` |
| `=` | `format` |
| `d` | `delete` |
| `c` | `change` |
| `C-a` | `increment` |
| `C-x` | `decrement` |
| `Q` | `macro_record` |
| `q` | `macro_play` |
| `s` | `select_regex` |
| `;` | `collapse_selection` |
| `A-;` | `flip_selection` |
| `%` | `select_all` |
| `x` | `select_line` |
| `J` | `join_lines` |
| `C-c` | `toggle_comment` |
| `/` | `search_forward` |
| `?` | `search_backward` |
| `n` | `search_next` |
| `N` | `search_prev` |
| `*` | `search_word` |
| `v` | `extend_mode` |
| `esc` | `normal_escape` |
| `:` | `command_mode` |
| `C-z` | `suspend` |
| `z z` | `center_cursor` |
| `z c` | `center_cursor` |
| `z m` | `center_cursor` |
| `z t` | `cursor_top` |
| `z b` | `cursor_bottom` |
| `z C-f` | `page_down` |
| `z pagedown` | `page_down` |
| `z C-b` | `page_up` |
| `z pageup` | `page_up` |
| `z C-u` | `half_page_up` |
| `z C-d` | `half_page_down` |
| `g g` | `goto_top` |
| `g e` | `goto_bottom` |
| `g f` | `goto_file` |
| `g h` | `line_start` |
| `g l` | `line_end` |
| `g s` | `line_first_non_blank` |
| `g d` | `goto_definition` |
| `g y` | `goto_type_definition` |
| `g r` | `goto_references` |
| `g i` | `goto_implementation` |
| `g n` | `buffer_next` |
| `g p` | `buffer_prev` |
| `g j` | `move_line_down` |
| `g k` | `move_line_up` |
| `m m` | `match_bracket` |
| `m s` | `surround_add` |
| `m r` | `surround_replace` |
| `m d` | `surround_delete` |
| `m a` | `select_around` |
| `m i` | `select_inside` |
| `space f` | `file_picker` |
| `space F` | `file_picker_dir` |
| `space b` | `buffer_picker` |
| `space e` | `file_tree` |
| `space k` | `hover` |
| `space s` | `document_symbols` |
| `space d` | `diagnostics_picker` |
| `space D` | `workspace_diagnostics` |
| `space r` | `rename_symbol` |
| `space a` | `code_action` |
| `space c` | `toggle_comment` |
| `space p` | `clipboard_paste` |
| `space P` | `clipboard_paste` |
| `space y` | `clipboard_yank` |
| `space Y` | `clipboard_yank` |
| `space /` | `grep` |
| `space ?` | `help` |
| `] d` | `next_diagnostic` |
| `[ d` | `prev_diagnostic` |
| `] p` | `paragraph_next` |
| `[ p` | `paragraph_prev` |
### The vim table

Normal mode:

| Key | Command |
|---|---|
| `h` | `move_left` |
| `j` | `move_down` |
| `k` | `move_up` |
| `l` | `move_right` |
| `left` | `move_left` |
| `down` | `move_down` |
| `up` | `move_up` |
| `right` | `move_right` |
| `bs` | `move_left` |
| `w` | `word_next` |
| `b` | `word_prev` |
| `e` | `word_end` |
| `W` | `long_word_next` |
| `B` | `long_word_prev` |
| `E` | `long_word_end` |
| `0` | `line_start` |
| `^` | `line_first_non_blank` |
| `$` | `line_end` |
| `home` | `line_start` |
| `end` | `line_end` |
| `g g` | `goto_top` |
| `G` | `goto_bottom` |
| `g j` | `move_line_down` |
| `g k` | `move_line_up` |
| `C-d` | `half_page_down` |
| `C-u` | `half_page_up` |
| `C-f` | `page_down` |
| `C-b` | `page_up` |
| `pagedown` | `page_down` |
| `pageup` | `page_up` |
| `f` | `find_next_char` |
| `t` | `till_next_char` |
| `F` | `find_prev_char` |
| `T` | `till_prev_char` |
| `;` | `repeat_find_or_collapse` |
| `,` | `repeat_find_reverse` |
| `}` | `paragraph_next` |
| `{` | `paragraph_prev` |
| `%` | `match_bracket` |
| `C-o` | `jump_back` |
| `C-i` | `jump_forward` |
| `tab` | `jump_forward` |
| `v` | `extend_mode` |
| `V` | `select_line_mode` |
| `C-v` | `block_select` |
| `esc` | `normal_escape` |
| `C-c` | `normal_escape` |
| `d` | `delete` |
| `c` | `change` |
| `y` | `yank` |
| `p` | `paste_after` |
| `P` | `paste_before` |
| `x` | `delete_char` |
| `del` | `delete_char` |
| `X` | `delete_char_before` |
| `s` | `substitute_char` |
| `S` | `change_lines` |
| `r` | `replace_char` |
| `R` | `replace_mode` |
| `D` | `delete_to_line_end` |
| `C` | `change_to_line_end` |
| `Y` | `yank_line` |
| `J` | `join_lines` |
| `~` | `toggle_case` |
| `g ~` | `swap_case` |
| `g u` | `lowercase` |
| `g U` | `uppercase` |
| `>` | `indent` |
| `<` | `unindent` |
| `=` | `reindent` |
| `u` | `undo` |
| `C-r` | `redo` |
| `.` | `repeat_change` |
| `g c` | `comment` |
| `i` | `insert` |
| `a` | `append` |
| `I` | `insert_line_start` |
| `A` | `append_line_end` |
| `o` | `open_below` |
| `O` | `open_above` |
| `/` | `search_forward` |
| `?` | `search_backward` |
| `n` | `search_next` |
| `N` | `search_prev` |
| `*` | `search_word` |
| `:` | `command_mode` |
| `C-a` | `increment` |
| `C-x` | `decrement` |
| `&` | `repeat_substitute` |
| `q` | `macro_record` |
| `@` | `macro_play` |
| `"` | `select_register` |
| `z z` | `center_cursor` |
| `z t` | `cursor_top` |
| `z b` | `cursor_bottom` |
| `Z Z` | `write_quit` |
| `Z Q` | `quit_force` |
| `g f` | `goto_file` |
| `C-z` | `suspend` |
| `g d` | `goto_definition` |
| `g D` | `goto_type_definition` |
| `K` | `hover` |
| `g r r` | `goto_references` |
| `g r i` | `goto_implementation` |
| `g r n` | `rename_symbol` |
| `g r a` | `code_action` |
| `g O` | `document_symbols` |
| `] d` | `next_diagnostic` |
| `[ d` | `prev_diagnostic` |
| `C-p` | `file_picker` |
| `space f f` | `file_picker` |
| `space f d` | `file_picker_dir` |
| `space f g` | `grep` |
| `space f b` | `buffer_picker` |
| `space f s` | `document_symbols` |
| `space e` | `file_tree` |
| `space x x` | `diagnostics_picker` |
| `space x X` | `workspace_diagnostics` |
| `space r n` | `rename_symbol` |
| `space c a` | `code_action` |
| `space c f` | `format` |
| `space y` | `clipboard_yank` |
| `space p` | `clipboard_paste` |
| `space w` | `save` |
| `space ?` | `help` |
Visual mode (`v`, `V`, `C-v`): these keys differ, every other key is as in Normal mode (motions extend the selection).

| Key | Command |
|---|---|
| `x` | `delete` |
| `del` | `delete` |
| `s` | `change` |
| `i` | `select_inside` |
| `a` | `select_around` |
| `o` | `flip_selection` |
| `u` | `lowercase` |
| `U` | `uppercase` |
| `~` | `toggle_case` |
| `g c` | `toggle_comment` |
| `v` | `normal_escape` |