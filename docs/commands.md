# Shell commands (plugins)

Kite has no plugin runtime. A plugin is a shell line in the `[commands]` table
of `kite.toml`. `:name args` runs it with `sh -c`, and a key can run it too
(`"space u" = ":upper"` in `[keys.normal]`).

```toml
[commands]
upper = 'echo replace; tr a-z A-Z'
todo  = 'echo pick; rg --vimgrep TODO .'
lines = 'echo "message $(wc -l < "$KITE_FILE") lines on disk"'
```

## Input

Environment:

| Variable | Value |
|---|---|
| `KITE_FILE` | the buffer's path (empty for the scratch buffer) |
| `KITE_DIR` | the directory of that path (`.` when it has none) |
| `KITE_LINE`, `KITE_COL` | the cursor, from 1 |
| `KITE_SELECTION` | the selected text (empty when the selection is only the cursor; at most 32 KiB) |
| `KITE_WORD` | the word under the cursor |
| `KITE_ARGS` | the text after the command name |

Standard input: the selected text, or the whole buffer when the selection is
only the cursor.

## Output

Kite reads standard output:

- First line `pick`: the other lines are items in a picker. Choosing one opens
  it as `path`, `path:line` or `path:line:col`. Text after that is ignored, so
  the output of `rg --vimgrep`, `rg -n`, `grep -n` and `fd` works as it is,
  also for a file name or a match text with colons in it (the rule:
  [files.md](files.md#names-with-a-colon)).
- First line `replace`: the rest of the output replaces the selection, or the
  whole buffer when the selection is only the cursor. The change is one undo
  step. If the buffer changed while the command ran, the result is dropped.
- Otherwise each line is one of:
  - `open path[:line[:col]]`: open that file there,
  - `message text`: show the text on the message line,
  - any other text: shown on the message line.

A command that writes nothing and exits non-zero shows its exit code and the
first line of its standard error as an error.

## Built-ins that use the same tools

| Feature | Tool |
|---|---|
| `SPC f`, `SPC F` | `fd --type f --hidden --exclude .git --print0` (else `git ls-files -z`, else `find -print0`): names end at a NUL byte, so any name works |
| `SPC /` | `rg --vimgrep --null --smart-case` (else `grep -rnI --null`): the path ends at a NUL byte, so a name with a colon is read whole |
| `:sd` | `sd` |
| file tree | `fd --max-depth 1` (else the directory itself) |
| `SPC y` / `SPC p` | `$KITE_CLIPBOARD_COPY` / `$KITE_CLIPBOARD_PASTE` if set, else `pbcopy`/`pbpaste`, `wl-copy`/`wl-paste`, `xclip` |
