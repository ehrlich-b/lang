# CommonMark reader friction

| Reader workaround | Toolkit or compiler boundary | Smallest change that removes the workaround |
| --- | --- | --- |
| `lex.lang:170`, `grammar.lang:27` supply a manual token stream for physical block prefixes, including tab columns and separate ordered-marker and thematic-tail tokens. | `std/tok.lang:192` exposes numeric, identifier and comment policies. `std/tok.lang:362` skips significant whitespace before scanning. | Let a profile provide a scanner callback returning a token and byte range from the source cursor. |
| `lex.lang:157`, `lex.lang:164`, and `blocks.lang:427` pass records through integer vector slots using implicit pointer conversion. An explicit pointer-to-integer cast produced invalid LLVM IR. | `std/core.lang:48`, `std/core.lang:62` expose integer slots. The equal-width cast path at `src/codegen_llvm.lang:3283` emits an integer add with a pointer operand. | Normalize pointer expressions to their emitted integer representation when lowering these casts, or provide typed pointer slots. |
| `lex.lang:42`, `inline.lang:23`, and `blocks.lang:44` explicitly size heap records for the compiler's legacy field layout. | The field-offset calculation uses a minimum slot width in `src/codegen.lang:2508`. The compiler calculates aggregate size internally at `src/codegen_llvm.lang:972`. | Expose a heap allocation primitive taking a struct type and querying the same layout used by field access. |
| `runtime.lang:1` explicitly adds the core print implementation to the embedded target runtime. | The standalone merge at `src/standalone.lang:155` resolves reachable runtime functions from the supplied runtime AST. | Add an opt-in standard output primitive or a runtime-packaging option that includes just that core primitive. |

The compiler's text loader rejects embedded NUL at `std/buffer.lang:121`
before the reader runs. The scanner at `lex.lang:146` accepts a NUL-terminated
string. A length-aware reader input and a corresponding file loader would
let the reader apply CommonMark's replacement-character rule.

Non-blank, non-comment Lang lines include the checked-in character tables.

| Part | Files | Lines |
| --- | --- | ---: |
| Lexical profile | lex.lang | 207 |
| Grammar | grammar.lang, blocks.lang, inline.lang, links.lang, text.lang, entities.lang, unicode.lang | 1303 |
| Lowering | commonmark.lang | 90 |
| Runtime | runtime.lang | 4 |
