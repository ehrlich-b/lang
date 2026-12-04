# Language server for readers

Build with `make build` and run the server from the reader's workspace.

```sh
./out/lang_next lsp --reader examples/dsl-compare/lang/tariff.lang
```

The command needs Python 3, Clang, and Lang's standard library. It runs over
stdio using LSP's Content-Length framing. Use `--name` to select any reader
registered through the file or its includes. Automatic selection considers the
nearest declarations in the include graph, starting with the file itself. It
uses a name matching the filename, or the sole reader at that depth.
For example, `--reader example/shipping/shipping.lang --name shippinglib`
selects Shipping's library reader.
Restart the server after changing the reader's code. Its native workers run as
local compiler plugins with the launching user's permissions.

The client sends full document versions. The server analyzes the unsaved text,
publishes diagnostics for that version, and clears them on successful
correction or close. It reports zero-based UTF-16 positions from the same
half-open byte spans as `lang read --diagnostics=json`, with LF, CRLF and
bare CR line endings. A legacy reader can report an unlocated error and serve
diagnostics without supplying editor facts.

The [VS Code client example](../example/vscode-lsp/README.md) wires up shipping,
Tariff and Lox. The server also accepts any LSP client that supports stdio and
full document sync.

## Provide editor facts

A generated parser opts into editor facts by adding `!editor root_rule;` in
its `#parser{}` block. That rule reads token kinds from the reader's real
tokenizer, including a custom stream, and recognizes word literals from the
grammar as keywords. The parser keeps its own cursor. A `definition:symbol`
capture in the accepted tree supplies a variable symbol with the enclosing
construct's span and the captured identifier as its selection.

Use `std/reader_editor.lang` to supply additional facts from the reader. All
offsets refer to the current input and use half-open UTF-8 byte ranges.

- Call `reader_editor_symbol(kind, start, end, name_start, name_end)` to add
  a declaration or refine a generated symbol with the same selection span.
  Tariff uses the name capture in each function signature. Shipping uses each
  setting's name capture as a property.
- Call `reader_editor_reference(start, end, decl_start, decl_end)` after
  resolving a use in the reader's scope. Tariff predeclares file-scope
  functions. Lox uses the lowerer's local bindings and resolves global names in
  function bodies against later declarations when needed. References with no
  reader-resolved declaration yield no target.
- In a custom tokenizer, call `reader_editor_token(kind, start, end)` when
  emitting a token. Lox highlights the same token stream its parser consumes.
- Return `reader_editor_result(ast)` from the reader entry. In compiler mode
  this returns the AST. In editor mode it publishes the versioned editor
  projection after a successful read. The native host still validates reader
  diagnostics and the LSP adapter checks fact spans against the document.

The server supports document symbols, full semantic tokens and same-document
definitions. An errored revision has diagnostics and an empty symbol/token
view. The Q0 [compiler tooling contract](TOOLING_CONTRACT.md) covers the
separate, core-linked tooling envelope.

## Verify

Run `env JOBS=2 make test-lsp-stdio` for the scripted client, including three
outline and token goldens, include-only reader discovery, Shipping library
mode, and CLI/LSP diagnostic range comparisons. The client enforces a 200 ms
median ceiling across 20 edits on 2,000 lines of Tariff.
