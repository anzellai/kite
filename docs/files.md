# Files

How Kite reads and writes files. The same rules hold in the terminal and in
`kite mcp`.

## Final newline

A file that ends in a line break is written with one; a file that does not
end in one is written without it, so a save never adds or drops the last line
break. An empty file (0 bytes) opens as one empty line and is written as one
line break (`\n`, or `\r\n` in a CRLF buffer). A new file is written with a
final line break.

## Line endings

On open, Kite counts the line breaks: CRLF (`\r\n`) or LF (`\n`). The buffer
uses the ending of most of them (LF when they tie or there is none). The
lines in the buffer never hold the `\r` of a break, so every edit (`A`, `$a`,
`D`, `C`, Enter, `o`, `J`, a paste) works on CRLF files as on LF files, and a
write puts the buffer's ending after every line.

- A file with both endings opens with a warning that names the counts
  (`mixed line endings (3 CRLF, 1 LF): a write uses CRLF for every line`). The
  next write uses the majority for every line.
- The status line shows `CRLF` for a CRLF buffer (nothing for LF). The MCP
  state has `lineEnding` (`"lf"` or `"crlf"`).
- `:line-ending lf` or `:line-ending crlf` (also `:set-line-ending`) changes
  the ending the next write uses. It is one undo step. With no argument it says
  the current ending.
- A `\r` that is not before a `\n` is text, and stays (shown as `·`).

What each part of Kite sees:

| Where | Text |
|---|---|
| a write | the buffer's ending |
| the MCP `buffer` tool | the text as a write would put it in the file (CRLF breaks in a CRLF buffer) |
| a `[commands]` entry's standard input, `:sd`, `KITE_SELECTION` | the text as in the file (CRLF breaks in a CRLF buffer) |
| a command's `replace` output, a paste, the clipboard, an LSP edit | CRLF breaks become line breaks |
| the language server | lines without `\r` (positions are unchanged: a server counts `\r\n` as one break) |
| the system clipboard (`SPC y`) | LF |

A binary file keeps its bytes as they are, `\r` included.

## Indent style

Each buffer has an indent unit: a tab or a number of spaces. Kite takes the
first of these that gives one:

1. kite.toml: `[languages.<name>] indent = 4` (or `"tab"`), where `<name>` is a
   language name (`sky`, `python`, `go`) or a bare extension (`txt`).
2. `.editorconfig`: the files from the file's directory up to the one with
   `root = true` or the repository root (the directory with `.git`). Kite
   reads `indent_style` (`tab` / `space`), `indent_size` (a number or `tab`)
   and `tab_width`; a nearer file and a later section win. Section globs:
   `*`, `**`, `?`, `[abc]`, `[!abc]`, `{a,b}` (`[*]`, `[*.go]`,
   `[*.{js,ts}]`, `[Makefile]`, `[lib/**.c]`).
3. Detection, as Helix and vim-sleuth do it: in the first 1000 lines Kite
   counts the indent increases from one code line to the next. More tab
   increases than space increases give a tab; else the most common space
   increase (2 to 8) is the unit, and a tie goes to the smaller one. Blank
   lines, line comments and the lines inside block comments and multi-line
   strings (`{- -}` and `"""` in Sky, Elm and Haskell, `/* */` in C, Python
   docstrings) give no evidence, so the indented bullet lines of a doc
   comment do not change the unit.
4. The usual indent of the language, when the file gives no evidence: a tab
   for Go (`.go`) and Makefiles (`Makefile`, `makefile`, `GNUmakefile`,
   `.mk`), 2 spaces for YAML, Ruby, JavaScript, TypeScript, JSON, Nix, Lua, CSS
   (SCSS, Less) and HTML (XML, SVG, Vue), 4 spaces for Python, Rust, Sky, Elm
   and Haskell (each language's usual indent, as Helix and Neovim and the
   languages' formatters use).
5. `tab-width` spaces.

`:set` shows the unit and where it came from (`indent=4 (detected)`,
`indent=2 (editorconfig)`, `indent=tab (kite.toml)`, `(default)`).
`:set shiftwidth=N` (`sw`), `:set expandtab` and `:set noexpandtab` change it
for the buffer (`(:set)`). The MCP state has `indent` (`"tab"` or
`"4 spaces"`) and `indentSource` (`"kite.toml"`, `"editorconfig"`,
`"detected"`, `"default"` or `":set"`).

- `>` (`>>` on the cursor line) keeps each line's own style: a line that starts with a tab gets one more
  tab, a line that starts with spaces gets the space unit, a line with no
  indent gets the buffer's unit. `<` takes off one tab or up to one space unit.
- Tab in Insert mode inserts the buffer's unit (a tab in a Go file or a
  Makefile).
- Enter and `o` / `O` copy the current line's indent as it is.

## Writes

A write is atomic and durable. Kite writes the text to a temporary file in
the same directory (`.<name>.kite-save-<time>`), created with the file's mode,
flushes it to disk (`fsync`), renames it over the file, and then flushes the
directory, so the rename is on disk too. A crash, a kill, a full disk or a
power loss during a write leaves the old text or the new, never half a file.
A kill at the wrong moment can leave the temporary file beside the file. It
is safe to delete.

- A symlink stays a symlink: the write goes to the file it points to.
- A file with more than one hard link is written in place (and flushed), so
  every link sees the new text. Such a write is not atomic.
- A file in a directory Kite cannot write (but with write permission itself)
  is written in place (and flushed).
- A file without owner write permission is not replaced: the write fails with
  "permission denied". Such a file opens with the note `read-only file` and
  `[RO]` in the status line; you can still edit it and write it to another
  path.

`tests/e2e/test_save_crash.py` checks this: it kills Kite at 24 points during
the save of a 33 MB file and checks that the file is the old text or the new
each time, and (on Linux, with `strace`) that the order of the system calls is
fsync of the temporary file, rename, fsync of the directory.

A binary file (a NUL byte in its first 8 KB) opens read-only, with `[RO]` in
the status line. Every edit key says `read-only buffer`; `:w` still writes it
byte for byte.

## Changes on disk

Kite keeps the modification time, size and SHA-256 of a file as it read or
last wrote it. Opening a file does not hash it: the buffer as read is kept
(it shares its memory with the buffer), and the SHA-256 is computed from it
the first time it is needed (a write, a recovery copy, a change of time or
size on disk). A file with mixed line endings is hashed just after the first
screen instead, because its buffer does not give its bytes back.

- Every 2 seconds (and before each `kite mcp` call) Kite reads the time and
  size of each open file. When they changed and the bytes did too, the status
  line shows `[changed on disk]` and a message names `:reload` and `:w!`.
- `:w` checks the bytes on disk first. When another program changed them
  since Kite read the file, the write is refused with a message that names
  `:w!` and `:reload` (in `kite mcp` it is an error result). A new buffer is
  not written over a file that appeared after it was opened.
- `:w!` writes anyway. `:reload` reads the file again (refused with unsaved
  changes); `:reload!` drops the changes. A reload is one undo step, so `u`
  brings the old text back.
- A file deleted on disk can be written again with `:w`.

## Recovery files

Kite keeps one recovery store, as Vim keeps swap files:
`$XDG_CACHE_HOME/kite/recover/` (`~/.cache/kite/recover/` without
`XDG_CACHE_HOME`), a directory with mode 0700. Nothing is ever written beside
your file (a copy there could be committed to git).

- Each Kite instance has its own file for each file it has open:
  `<key>-<id>.kite-recover`, mode 0600, where the key is the first 32 hex
  digits of the SHA-256 of the absolute path and the id is a random id of the
  instance (its pid is in the header). Two instances on one file never write
  or delete each other's files.
- The header: the absolute path, the instance (pid, host, start time), the
  time, size and SHA-256 of the file on disk, the line ending and the state,
  then a line `--`. State `open` means "this instance has the file open, the
  buffer is clean" and holds no text. State `copy` is followed by the
  buffer's text as a write would put it in the file.
- The copy is written 1 second after the last change, and at once before a
  shell command runs. (In `kite mcp`, the copy of a small buffer is written
  before the call answers. See the MCP section of the README for a large
  buffer.) Saving the buffer, or undoing to the saved text, makes
  it an `open` file again. Closing the buffer and a clean quit delete the
  instance's own file. Kite only ever deletes its own files, and the copies
  of instances that no longer run when you recover or discard them.

When the terminal closes (SIGHUP), the process is killed (SIGTERM) or gets an
outside SIGINT, Kite writes every unsaved buffer to the store at once before
it exits, so nothing is lost. When the machine stops (or on SIGKILL), at most
the last second of typing is lost.

On open, Kite reads the other files for the path in the store:

- A file of a Kite that still runs (its pid is alive on this host) is never
  touched. The message says `<file> is also open in Kite pid N`.
- Every copy of a Kite that no longer runs whose text differs from the file
  is offered, newest first. The message names `:recover` and
  `:recover-discard`, the status line shows `[recover?]`, and the MCP state
  has `recovery` (the newest: `file`, `stale`, `pid`, `mtime`, `lineCount`)
  and `recoveries` (all of them). `stale` (and "the file changed on disk
  since") means the file changed after the copy was written.
- `:recover` loads the copy into the buffer (then unsaved; `u` undoes it).
  With several copies it opens a picker; `:recover <n>` loads the n-th. The
  copy's file stays until the buffer is saved. `:recover-discard` deletes the
  offered copies and keeps the buffer.
- While an offer waits, new typing is protected as usual: this instance
  writes its own copy, so ignoring the offer loses nothing.
- Other files of a Kite that no longer runs (an `open` file, a copy with the
  same text as the file) are deleted quietly.

A scratch buffer (no file name) has no recovery file while you edit. A
SIGHUP, SIGTERM or outside SIGINT writes every unsaved
buffer to the instance's copy in the store (a scratch buffer to
`scratch-<id>-<n>.kite-recover` there), prints the paths and exits with
status 129, 143 or 130; the next Kite on the file offers the copy (see the README).

## Long lines

A line of more than 16 KB (a minified file, a one-line JSON dump) is held as a
rope: pieces of about 1,000 characters, in blocks of about 64 pieces. A key
reads and copies only the pieces at the cursor, and the screen reads only the
part of the line it shows, so a key costs about the same at any column of a
10 MB line. An undo step shares every piece it did not change. A write joins
the pieces once (linear in the size of the file).

For a large document (a long line, or more than 100,000 lines) the language
server gets the text at most every 250 ms while you type, and always before a
request and a save.

Limits: on a long line that holds a tab, the screen measures the line from its
start to the cursor (tabs depend on their column); `mi"` and the other quote
objects read the whole line; `f`, `t` and the word objects look at most 64 Ki
and 4 Ki characters each side of the cursor.


## Names with a colon

`kite FILE`, `:e`, the MCP `open` tool, `gf`, the `pick` protocol of user
commands and the pickers all take `path`, `path:LINE`, `path:LINE:COL`, and
the match lines of search tools: `path:LINE:COL:text` (`rg --vimgrep`) and
`path:LINE:text` (`rg -n`, `grep -n`). A colon can be part of a file name,
so the rule is:

1. When a file of the whole name exists (`a:2`), that file opens.
2. Else Kite looks for the longest part before a `:LINE` (a number) that is a
   file on disk, and opens it at that line (and at `COL` when a second number
   follows). The text after that is ignored, colons included. So
   `a.txt:2:3:x: y` opens `a.txt` at line 2, column 3, and
   `w:1:x.txt:2:1:NOTE` opens the file `w:1:x.txt` at line 2.
3. Else, when nothing of that is on disk: a name that ends in `:LINE` or
   `:LINE:COL` opens the path before them at that place (`b:2` is `b` at line
   2, a new buffer); a name with a `:LINE` and text after it opens the part
   before the first `:LINE`; any other name is the file (`notes:draft` is one
   name).

The grep picker never parses a path from its text: `rg --null` ends the path
with a NUL byte, so `w:1:x.txt:3:1:text` opens `w:1:x.txt` at line 3.
