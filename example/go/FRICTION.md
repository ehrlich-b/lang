# Go reader friction

| Workaround in the reader | Toolkit or core boundary | Smallest change that removes the workaround |
| --- | --- | --- |
| `lex.lang:28` and `lex.lang:60` rescan numbers, raw strings and multi-byte operators, distinguish names from reserved words, and insert zero-width semicolons after eligible tokens. The profile still supplies trivia scanning. | `std/tok.lang:192`, `std/tok.lang:578` and `std/tok.lang:611` offer a fixed number/operator policy and skip newlines with the other trivia. | Add profile callbacks for token matching and a token-boundary trivia callback with previous kind and source range. |
| `lex.lang:110` and `grammar.lang:53` give single-byte XOR a user token. | `std/rdgen.lang:178` through `std/rdgen.lang:202` maps known punctuation to token constants and falls back to the byte value for caret, while `std/tok.lang:524` emits `TOK_CARET`. | Map caret to `TOK_CARET` or match single-byte literals by exact token text. |
| `grammar.lang:32` and `grammar.lang:55` use a distinct control expression where an unparenthesized named literal would consume the opening brace of the body. | The generated literal and capture operations in `std/rdgen.lang:171` and `std/rdgen.lang:357` operate without rule parameters or contextual predicates. | Allow a rule parameter to gate an alternative, so a named literal can be disabled at the outer control-expression position. |
| `reader.lang:26` walks anonymous sequence nodes and stops at named boundaries to find captures under repeated separators and optionals. | `std/pnode.lang:189` searches only the node and its direct children in legacy capture mode. | Expose a traversal that crosses anonymous grammar groups while preserving captured rule boundaries. |
| `reader.lang:1223` maps the rejected token and expected terminal text to a Go construct for located syntax diagnostics. | `std/tok.lang:759` and `std/tok.lang:810` record and expose terminal expectations as text. | Let a grammar label a production failure with a diagnostic message and the matched input span. |
| `reader.lang:506` and `runtime.lang:1194` carry guest strings as hex bytes so embedded zeroes survive the AST interchange. | `std/ast.lang:101` terminates an AST string at the first NUL. | Add a length-aware string builder and a binary-safe byte-string AST node. |
| `reader.lang:95`, `reader.lang:420` and `runtime.lang:81` allocate records using explicit eight-byte slot counts. | `src/codegen.lang:2653` computes aggregate sizes internally. `src/codegen_llvm.lang:3221` and `src/codegen_llvm.lang:3222` select scalar widths for casts. | Expose a constant target size query for a type through the public language and AST. |
| `runtime.lang:86` copies the fields of a boxed value explicitly. | `src/codegen_llvm.lang:5452` and `src/codegen_llvm.lang:5542` lower aggregate dereference assignment to a scalar store at this head. | Use the existing aggregate-copy lowering for a dereferenced aggregate destination. |
| `runtime.lang:109` stores float payloads as integer bits and restores them at arithmetic and library boundaries. | `src/codegen_llvm.lang:5929` emits an integer store in the legacy pointer-to-struct field assignment path. | Emit an appropriately typed store for a float field on that path. |
| `reader.lang:613` and `runtime.lang:121` send fractional literals as text for `strtod`. | `src/sexpr_reader.lang:95` and `src/sexpr_reader.lang:1351` read default integer tokens through the runtime AST interchange. | Let the AST lexer round-trip decimal and exponent tokens. |
| `runtime.lang:486` flips the sign bit of the float payload to preserve signed zero for variable expressions. | `src/codegen_llvm.lang:3584` emits integer negation for the legacy unary operator. | Select floating negation for f64 operands. |
| `reader.lang:604`, `runtime.lang:468`, `runtime.lang:476` and `runtime.lang:732` use explicit typed numeric operations for unsigned division, remainder and shift. | `src/codegen_llvm.lang:3133` emits signed division, remainder and right shift for the legacy operators. `std/ast.lang:985` exposes exact numeric operations. | Have legacy lowering select the unsigned operation from the operand type. |
| `runtime.lang:30` and `runtime.lang:745` use libc's fixed-signature `strfromd` and generate numeric formatting syntax independently of guest format strings. | `src/codegen_llvm.lang:2678` and `src/codegen_llvm.lang:6298` special-case variadic `printf`. | Expose variadic foreign signatures and call-site ABI handling so the runtime can use bounded `snprintf` directly. |
| `reader.lang:87` and `reader.lang:105` hoist temporary declarations to the entry of each emitted function. | `src/codegen_llvm.lang:4998` and `src/codegen_llvm.lang:5059` emit local allocations where declarations occur. Inside a repeated block these allocations accumulate at the native driver's `-O0`. | Reserve fixed-size locals in the function entry block and emit their initializers at the declaration point. |
| `reader.lang:226` sorts ASCII interface method names with a reader-local comparison. | `src/stage_legacy.lang:195` serializes reader helper declarations through `src/codegen.lang:6821`, which drops the `extern` modifier and emits a bodyless function as a definition. | Preserve foreign declarations when serializing a reader wrapper so the reader can call libc `strcmp`. |

The reader carries comma-ok context through otherwise transparent parentheses and
keeps untyped string constants distinct until defaulting or conversion. These
are Go frontend semantics and need no additional core operation. Range
assignment currently refuses non-identifier targets with a source location.

## Non-blank, non-comment lines

- Lexical profile (`lex.lang`) — 116
- Grammar (`grammar.lang`) — 72
- Lowering (`reader.lang`) — 1308
- Runtime (`runtime.lang`) — 1245
