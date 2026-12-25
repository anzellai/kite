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
2. **The built-in colouring**, for a file with no such server. See below.

## The built-in colouring

It reads only the lines on screen, and some lines above them. It colours:

- Comments: the language's comment token (the same table as `gc` uses) and
  the block comments of the language.
- Strings: `"..."` and `'...'`, and the strings over several lines of the
  language.
- Numbers and brackets.
- Keywords of common languages (kind `keyword`).
- Markdown (see below).

Block comments and strings can cover several lines:

| Languages | Blocks |
|---|---|
| The `//` languages (Go, Rust, C, C++, JavaScript, TypeScript, Java, Kotlin and others), CSS, SQL, Nix | `/* */` comments |
| HTML, Markdown | `<!-- -->` comments |
| Lua | `--[[ ]]` comments, `[[ ]]` strings |
| Sky, Elm, Haskell | `{- -}` comments |
| Python, Sky, Elm, Kotlin, Java, Swift, Scala, Dart, TOML | `"""` strings (and `'''` in Python, Dart and TOML) |
| Go, JavaScript, TypeScript | `` `...` `` strings |
| Nix | `''...''` strings |

To find a block that opens above the window, Kite reads from 300 lines above
the top of the window, with no block open there. A block that opens more
than 300 lines above the window is not seen. Most of these lines are not
read in full: a line that holds no opener (or, inside a block, no closer) is
skipped with a substring check. A block opener inside a string or a line
comment opens nothing (`"/*"` is a string).

Keywords:

| Language | Keywords |
|---|---|
| bash | `if then else elif fi case esac for while until do done in function` and others |
| toml | `true false`. A `[table]` header is kind `type`, a key before `=` is kind `property`. |
| yaml | `true false null yes no` (any case). A key before `:` is kind `property`. |
| make | `ifeq ifneq ifdef ifndef else endif include define endef export override` |
| docker | `FROM RUN CMD COPY ADD ENV ARG WORKDIR EXPOSE ENTRYPOINT USER VOLUME LABEL HEALTHCHECK SHELL STOPSIGNAL ONBUILD`, the first word of a line, and `AS` (any case) |
| nix | `let in with rec inherit if then else assert import true false null or` |
| sql | the common SQL words (any case) |
| lua | the Lua keywords |
| python, javascript, typescript, go, rust, c, cpp, sky, elm, haskell | the language's keywords. In C and C++ a `#include` line start is kind `macro`. |

Markdown parts:

| Part | Kind |
|---|---|
| A heading line (`#` to `######`) | `keyword` |
| A code span (`` `x` ``) | `string` |
| A fenced code block (```` ``` ```` or `~~~`), fences included | `string` |
| Emphasis (`*x*`, `_x_`, `**x**`, `__x__`) | `constant` |
| The text of a link (`[text]`) | `function` |
| The target of a link (`(url)`) | `property` |
| A comment (`<!-- -->`) | `comment` |

A file of no known language, and plain text, has no colours. On a long line
only the part on screen is read, and a block does not open or close on it.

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
