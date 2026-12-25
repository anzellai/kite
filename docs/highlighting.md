# Highlighting

Kite colours text with no grammar files and no tree-sitter. There is nothing
to install or update.

## Where the colours come from

1. **The language server.** When the file's server has semantic tokens
   (`textDocument/semanticTokens`), Kite asks it for them: gopls (Kite turns
   its `semanticTokens` option on), `sky lsp`, rust-analyzer, pyright,
   clangd, typescript-language-server and others. Kite asks for the whole
   document (`full`). For a large document (a long line, or more than 100,000
   lines), or a server that only has `range`, it asks for the lines on screen
   and 40 lines each side. It asks again 150 ms after the last change or a
   scroll out of those lines.
2. **The built-in colouring**, for a file with no such server: comments (the
   language's comment token, the same table as `gc` uses, and `/* */` in the
   languages that use `//`), strings (`"..."`, `'...'`, and `` `...` `` in
   the `//` languages), numbers and brackets. Each line is read on its own, so
   a string or a block comment over several lines is coloured on its first
   line only. A file of no known language (and Markdown and plain text) has
   no colours. On a long line only the part on screen is read.

## Theme keys

Each token kind has a `syntax-<kind>` colour in `[theme]`. Every key has a
default, so no config is needed.

| Key | LSP token types | Default |
|---|---|---|
| `syntax-keyword` | keyword, modifier | `#cba6f7` |
| `syntax-string` | string, regexp (and built-in strings) | `#a6e3a1` |
| `syntax-comment` | comment (and built-in comments) | `#7f849c` |
| `syntax-number` | number (and built-in numbers) | `#fab387` |
| `syntax-type` | type, class, enum, interface, struct, typeParameter | `#f9e2af` |
| `syntax-function` | function, method | `#89b4fa` |
| `syntax-variable` | variable, event, label | `#cdd6f4` (the text colour) |
| `syntax-parameter` | parameter | `#eba0ac` |
| `syntax-property` | property | `#b4befe` |
| `syntax-namespace` | namespace | `#89dceb` |
| `syntax-constant` | enumMember, a `readonly` variable | `#fab387` |
| `syntax-operator` | operator | `#89dceb` |
| `syntax-macro` | macro | `#f38ba8` |
| `syntax-attribute` | decorator | `#f9e2af` |
| `syntax-bracket` | (built-in brackets) | `#9399b2` |

```toml
[theme]
syntax-keyword = "#ff79c6"
syntax-comment = "#6272a4"
```

The selection and diagnostic underlines are drawn over the colours.

## Over MCP

`state` has `highlightSource` (`lsp` or `builtin`) and `highlights`: the
tokens of the lines on screen, each `{line, col, endCol, kind}` (from 1,
`endCol` not included). `screen` has `styles`: for each row the coloured
spans, each `{col, width, style, text}` with `style` a theme key such as
`syntax-string`, or `selection`, or `underline-error`.
