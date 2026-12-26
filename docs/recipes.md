# Plugin recipes

Kite has no plugin runtime. A plugin is a shell line in `[commands]`
([commands.md](commands.md) gives the protocol). These recipes are ready to
copy into your `kite.toml`. Each one is in
[tests/e2e/recipe-fixtures/kite.toml](../tests/e2e/recipe-fixtures/kite.toml),
and `tests/e2e/test_recipes.py` runs it through `kite mcp`. That test also
checks that every block on this page is in that file word for word, so this
page shows the code that the test runs.

The tools come from the nix dev shell (`git`, `jq`, `shfmt`, `python3`). On
your own machine, install the ones you use.

## git blame of the cursor line

`:blame` shows the short hash, the author, the date and the summary of the
commit that last changed the cursor line, on the message line. A line that
is not committed says so. A file that git does not track is an error with
git's message.

```toml
blame = '''
cd "$KITE_DIR" || exit 1
out=$(git blame --porcelain -L "$KITE_LINE,+1" -- "${KITE_FILE##*/}") || exit 1
hash=${out%% *}
case $hash in 0000000*) echo "message not committed yet"; exit 0 ;; esac
echo "message $(git log -1 --date=short --format='%h %an %ad: %s' "$hash")"
'''
```

git blame reads the file on disk, so write the buffer (`:w`) first.

## jq on the selection

`:jq` pretty-prints the selection, or the whole buffer when nothing is
selected. `:jq .items` keeps a part, and `:jq -c .` puts it on one line.
The arguments are read as a shell reads them, so quote a filter with blanks:
`:jq '.items | length'`. A bad filter or text that is not JSON changes
nothing, and the message line shows jq's error. One `u` undoes the change.

```toml
jq = '''
out=$(eval "jq ${KITE_ARGS:-.}") || exit 1
echo replace
printf '%s\n' "$out"
'''
```

The output goes into a variable first. If the recipe wrote `replace` before
jq ran, a failure would replace the selection with nothing.

## A formatter for a language with no server

When a language server formats the file, `[editor] format-on-save` and
`SPC =` use it. For a language with no server, a command does the job.
`:fmt` runs shfmt on a shell script and jq on a JSON file, and changes
nothing when the formatter fails (for example on a syntax error). The name
is `fmt` because `:format` is the built-in LSP format.

```toml
fmt = '''
case "$KITE_FILE" in
  *.sh|*.bash) out=$(shfmt -i 2 -ci -) || exit 1 ;;
  *.json) out=$(jq .) || exit 1 ;;
  *) echo "message no formatter for ${KITE_FILE##*/}"; exit 0 ;;
esac
echo replace
printf '%s\n' "$out"
'''
```

Add a line to the `case` for each formatter you have. It must read the text
on standard input and write the result on standard output. With a
selection, only the selected lines go to the formatter.

## Sort lines

`:sortu` sorts the selected lines (`x` then more `x`, or `V` and a motion)
and drops repeats.

```toml
sortu = 'echo replace; LC_ALL=C sort -u'
```

## Run the tests and open the failing line

`:test` runs the project's tests. When one fails, Kite opens the test file
at the line that failed, and the message line names the test. When all
pass, the message line says `tests passed` and the buffer stays. This one
uses Python's `unittest`: the first `File "...", line N, in test...` line of
the output is the place.

```toml
test = '''
out=$(python3 -m unittest 2>&1) && { echo "message tests passed"; exit 0; }
loc=$(printf '%s\n' "$out" | sed -n 's/^  File "\(.*\)", line \([0-9]*\), in test.*/\1:\2/p' | head -n 1)
[ -n "$loc" ] && echo "open $loc"
echo "message $(printf '%s\n' "$out" | grep -E '^(FAIL|ERROR):' | head -n 1)"
'''
```

For another test runner, change the command and the pattern that finds
`path:line` in its output. A relative path is read from the directory where
Kite runs.

## Keys for the recipes

A key can run a command. These go in `[keys.normal]`:

```toml
"space B" = ":blame"
"space T" = ":test"
```
