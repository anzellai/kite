# Language servers

Kite works like Helix here: there is nothing to set up. When a file opens,
Kite finds its language from the file name, finds the project root, and starts
the first server of that language that is on `PATH`. One server runs per
language per root, and every buffer of that language under the root shares
it. If no server is on `PATH`, the status line says `no LSP` and nothing else
happens.

## Built-in servers

| Language | Files | Servers, in order | Root markers |
|---|---|---|---|
| go | `.go` | `gopls` | `go.work`, `go.mod` |
| rust | `.rs` | `rust-analyzer` | `Cargo.toml`, `Cargo.lock` |
| python | `.py .pyi` | `pyright-langserver --stdio`, then `pylsp` | `pyproject.toml`, `setup.py`, `setup.cfg`, `requirements.txt`, `pyrightconfig.json` |
| typescript, tsx | `.ts .mts .cts`, `.tsx` | `typescript-language-server --stdio` | `tsconfig.json`, `package.json` |
| javascript, jsx | `.js .mjs .cjs`, `.jsx` | `typescript-language-server --stdio` | `jsconfig.json`, `package.json` |
| sky | `.sky .skyi` | `sky lsp` | `sky.toml` |
| c, cpp | `.c .h`, `.cc .cpp .cxx .hpp .hh .hxx` | `clangd` | `compile_commands.json`, `.clangd`, `CMakeLists.txt` (c also `Makefile`) |
| lua | `.lua` | `lua-language-server` | `.luarc.json`, `.luarc.jsonc` |
| bash | `.sh .bash`, `.bashrc` `.bash_profile` `.profile` | `bash-language-server start` | |
| yaml | `.yaml .yml` | `yaml-language-server --stdio` | |
| json | `.json .jsonc` | `vscode-json-language-server --stdio` | |
| html | `.html .htm` | `vscode-html-language-server --stdio` | `package.json` |
| css | `.css .scss .less` | `vscode-css-language-server --stdio` | `package.json` |
| markdown | `.md .markdown` | `marksman server` | `.marksman.toml` |
| nix | `.nix` | `nil` | `flake.nix` |
| toml | `.toml` | `taplo lsp stdio` | |
| elm | `.elm` | `elm-language-server` | `elm.json` |
| zig | `.zig` | `zls` | `build.zig`, `build.zig.zon` |

Seven servers have an end-to-end test through `kite mcp`, with the server
from the pinned dev shell: gopls, `sky lsp` and pylsp in
`tests/e2e/test_lsp.py`, and rust-analyzer, typescript-language-server,
clangd and pyright in `tests/e2e/test_lsp_servers.py` (a diagnostic, `gd`,
`K` and semantic tokens each). pyright sends no semantic tokens, so Python
files keep the built-in colouring with it. The other servers in the table
have no test.

The root is the nearest directory, going up from the file, that holds one of
the language's markers; else the nearest with `.git`; else the file's own
directory. The server runs in the root.

## Overrides

A `[lsp.<language>]` table in `kite.toml` changes one language:

```toml
[lsp.python]
command = "pylsp"          # replaces the built-in list
args = ["-v"]

[lsp.go]
args = ["-remote=auto"]    # args alone keep the built-in command

[lsp.rust]
enabled = false            # no server for this language
```

A server from an override that cannot start, or that exits, shows a message
(`lsp go: cannot start ...`). The editor keeps working. `:lsp-info` shows each
server's state and `:lsp-restart` starts it again.

## What it does

- Diagnostics: a sign in the gutter (`●` error, `▲` warning, `•` other), the
  range underlined in the severity's colour, counts in the status line
  (`E2 W1`), `]d` / `[d`, `SPC d` (this file), `SPC D` (every file).
- `gd` definition, `gy` type definition, `gi` implementation, `gr`
  references, `K` hover.
- `SPC r` rename. Open buffers get the edits and stay unsaved (so `u` undoes
  them); files that are not open are changed on disk.
- `SPC a` code actions: an edit is applied, a command is run by the server.
- `SPC s` document symbols.
- Completion in Insert mode and signature help (see [keys.md](keys.md)).
- Format: `SPC =` or `:format`, and before every write when the server can
  format and `[editor] format-on-save = true` (the default). If the server
  does not answer in 3 seconds, the file is written as it is.

Diagnostics come both ways: pushed by the server (`publishDiagnostics`) and,
from a server that offers it (`diagnosticProvider`, as rust-analyzer does),
pulled with `textDocument/diagnostic` after each change and open and on
`workspace/diagnostic/refresh`. A file shows both sets. rust-analyzer gives
its own diagnostics by pull and those of `cargo check` (after a write) by push.
For such a file the `diagnostics` wait ends only when the pull for the
current text has answered, not on a push. Kite also takes
`workspace/semanticTokens/refresh`: it asks for the tokens again, so tokens
that failed while a server loaded its workspace come once it is ready.

A server can drop a request because the project or the document changed
under it (ContentModified or ServerCancelled, which rust-analyzer sends while
it loads a workspace). Kite then sends the request again, up to three times in
all, and shows no error.

A push labelled with a version older than the diagnostics Kite already has
for the document (a newer push, or a pull answer) is dropped, and a pull
answer takes away the pushed list of an older version. A push that is older
than the server's copy but newer than anything shown is kept (pylsp labels a
lint with the version from when it was asked for), but only a push for the
current copy ends a `diagnostics` wait.

Kite follows `$/progress`: the work a server reports (rust-analyzer fetching
and indexing a workspace). The MCP state lists it per server (`busy`), and an
empty `gd` answer while the server still works says so ("no definition found
yet: the server is still working (Indexing)").

Kite asks servers for UTF-32 positions (code points, as Kite counts) and
converts when a server only offers UTF-16. Documents are sent in full on
every change.

## Over MCP

`kite mcp` runs the same client. The `state` answer has `language`, `lsp`
(status text, requests in flight, the servers) and the current file's
`diagnostics`, plus `popup` (hover or signature text) and `completion` (the
items shown). The `diagnostics` tool gives a file's diagnostics; with `wait`
(ms) it waits until the server has published diagnostics for the file since
its last change, with at least `min` of them.

Every tool call (`keys`, `type`, `open`, `command`, ...) waits until no request
it is waiting for is in flight, so its answer shows the result of `gd`, `K`, a
completion or a format-on-save. The wait is bounded by `$KITE_LSP_WAIT_MS`
(default 10000) and by the call's limit `$KITE_MCP_CALL_MS` (default 15000).
Semantic tokens and a completion after Insert mode ended are not waited for,
and a request still in flight from an earlier call is not waited for again,
so an edit or `u` answers at once with a slow server. A change goes to the
server on a task of its own: a server busy with a large document, which does
not read for a while, never holds a call. Timers (the completion pause, the format timeout) fire at
the end of the call, after the replies.
