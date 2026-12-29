# Driving Kite over MCP

`kite mcp [--config FILE] [FILES...]` speaks MCP (JSON-RPC 2.0, one JSON
message per line on stdin/stdout, protocol version `2025-06-18`). Tools:

| Tool | Arguments | Result |
|---|---|---|
| `open` | `path` (`path:line[:col]` works; spaces and quotes are part of the path; a file of the whole name, colon and all, wins: [files.md](docs/files.md#names-with-a-colon); a directory opens the tree) | state |
| `keys` | `keys`, e.g. `"ggxd"` or `"<esc>:w<ret>"` | state |
| `type` | `text` (inserted exactly, as one paste: a newline is a line break with no auto-indent, a tab is a tab, no auto-pairs, one undo step, in time linear in the text); optional `keys: true` types each character as a key instead (completion and signature help open; still no auto-indent) | state |
| `paste` | `text`, pasted as a terminal (bracketed) paste: in Normal mode after the selection as `p` does (line-wise when the text ends with a newline), in Insert mode at the cursor; text over 1 MiB goes in as 1 MiB pieces, as a terminal delivers it, and is still one paste and one undo step | state |
| `state` | | mode, file, cursor, selection, dirty, message, pending keys, count, warnings, picker, tree, buffers |
| `buffer` | optional `start`, `end` (lines from 1) | text, as a write would put it in the file (CRLF breaks in a CRLF buffer) |
| `screen` | optional `rows`, `cols` (the size stays set) | the rendered rows, cursor row/col/shape, and `styles`: the coloured spans of each row ([docs/highlighting.md](docs/highlighting.md#over-mcp)) |
| `command` | `command`, e.g. `"sd foo bar"` | state |
| `close` | optional `force` | state (closes the current buffer) |
| `diagnostics` | optional `path`, `wait` (ms), `min`, `all` | the file's LSP diagnostics; `wait` waits for fresh ones; a `path` that is not open is an error (open it first) |

An unknown tool name is the JSON-RPC error -32602 (invalid params), naming the
tool.
A `:w` refused because the file changed on disk is an error result (the text
names `:w!` and `:reload`); every call first checks the open files on disk.

The state also has `lineEnding` (`lf` or `crlf`), `indent` (`tab` or
`N spaces`), `readOnly` (binary), `writable` (the file's permission),
`diskChanged`, `recovery` and `recoveries` (copies waiting for `:recover`), `language`,
`lsp` (status, requests in flight, servers),
the current file's `diagnostics`, `popup` (hover or signature help),
`completion` (`index` is -1 until `C-n` / `C-p` chooses an item), `highlights` and `highlightSource` (the colours of the lines on
screen, from the language server or built in), `recording` (the register of a
macro being recorded), `register` (the text of the unnamed register) and
`registerName` (a register named with `"` for the next yank, delete or
paste). A call waits until no request it made to a language server is in
flight (at most `$KITE_LSP_WAIT_MS`, default 10000 ms), so `gd`, `K`, a
completion or a format-on-save show their result in the same answer. It does
not wait for semantic tokens (the tokens it has are moved with each edit at
once, so they stay on their text, and the server's new answer colours a later
call) or for a completion
after Insert mode ended, so an edit or `u` never waits on a slow server, and a
change goes to a server on a task of its own (a busy server that does not read
never holds a call).

Every call has a time limit, `$KITE_MCP_CALL_MS` (default 15000 ms). The keys
of a `keys` or `type` call stop at it, and the answer is an error that says
how many ran (the state is after them); a shell command the call runs (a
`[commands]` entry or `:sd`) stops at it, and the answer is an error with the
editor as it was before the call; every wait for a server stops at it too. A
picker's lister (`fd` / `git ls-files` / `find`, `rg` / `grep`) runs inside the
call that opens the picker: its output fills the picker as it comes, and the
call answers once the lister has ended, so the answer has every item. At the
limit the lister is stopped (with its children), the picker keeps what
arrived, and the message says the time limit stopped it. The terminal opens
the picker at once instead and fills it while the lister runs. So no call answers later than the limit plus the time of the one key
that runs when it passes.

Key notation for `keys`: each character is a key; `<esc> <ret> <tab> <bs>
<del> <space> <left> <right> <up> <down> <home> <end> <pageup> <pagedown>`,
`<C-x>` for Ctrl, `<A-x>` for Alt, `<S-tab>`, `<C-[>` (Esc), `<lt>` for `<`.
An unknown `<name>` is an error and no key of the call runs (type text with
the `type` tool). `screen` takes at most 1000 rows and 1000 columns. Lines and
columns in answers count from 1. Each call performs every effect it starts (file IO,
shell commands) before it answers.

The cost of a call follows the lines on screen and the size of the change,
not the size of the file. The `text` of the state's `selection` is its first
2000 characters (the `buffer` tool gives all of it). The recovery copy of a
large buffer (a line over 16 KiB, or more than 100,000 lines) is not written
before a call answers. As in the terminal, it is written 1 second after the
last change, while `kite mcp` waits for the next request, on a task of its
own: a request that comes while it is written is answered at once. It is
also written before a request when it is 2 seconds late, and at end of input
(which waits for it). For a smaller buffer, the copy is on disk when the call
answers.

`:q`, `:q!`, `:qa`, `:wq` and `:x` do not end `kite mcp` (`:wq` and `:x`
still write): the state says `quit`, and the message says to close a buffer
with the `close` tool and to end the session from the client. An Insert-mode
sequence (`"j k"`) that is still waiting at the end of a call is typed then,
so `keys "ij"` types a `j`; the `type` tool never starts a sequence.

To use it from an MCP client, register the command `kite mcp` (with the full
path to `kite-out/kite`) as a stdio server.

From a script, in one line (no handshake needed):

```sh
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"keys","arguments":{"keys":"xd:w<ret>"}}}' | kite-out/kite mcp notes.txt
```

That deletes the first line of `notes.txt` and writes the file.
