# YAML reader friction

| Reader location | Toolkit or core boundary | Smallest change that removes the workaround |
| --- | --- | --- |
| `lex.lang:85`, `layout.lang:335` | `std/tok.lang:61` profiles configure comments, identifiers and number mode. `std/tok.lang:362` discards physical indentation and breaks. The reader uses a profiled tokenizer for directive heads and publishes context-sensitive YAML tokens with original spans. | Let a profile supply a scanner callback over spans in the original buffer. YAML would still own its scalar and indentation rules, and the separate token-stream pass could be replaced by a callback-backed stream. |
| `layout.lang:282` | `std/tok.lang:611` emits the integral prefix of a dotted version as a number. The directive reader extracts the full version from the original line and validates its trailing separation. | Add an opt-in dotted-version token mode with the same source-boundary checks as the decimal profile. |
| `lex.lang:103` | The byte-oriented UTF-8 validator at `std/diagnostics.lang:35` is private to compiler diagnostics. The scanner validates the input before using it as string payload. | Export a standard byte-range UTF-8 scalar-width helper. |
| `lex.lang:128`, `yaml.lang:14` | `std/tok.lang:708` and `std/pnode.lang:12` expose token text as a NUL-terminated pointer. An escaped NUL uses a reserved byte in validated UTF-8 payloads until JSON quoting. | Carry byte lengths for overridden token payloads through atom nodes and expose a length-aware accessor. |
| `lex.lang:85`, `layout.lang:167`, `layout.lang:251` | The generated parser's work and depth exits use `phase_error_at` at `std/tok.lang:949`. YAML bounds ordinary recognition before entry so limit failures can carry the guest's source line and caret. | Return a parser-limit failure through the tokenizer's diagnostic state and let the reader emit its standard structured error. |
| `yaml.lang:131`, `yaml.lang:166` | Checked captures preserve rule wrappers at `std/capture_contract.lang:123`. Scalar and anchor text comes from the unwrapped atom, while collection captures use the wrapped rule. | Add a public atom-text accessor that unwraps checked rule and capture nodes. |
| `yaml.lang:306` | `std/reader_diagnostics.lang:33` requires a UTF-8 boundary even for malformed input. The reader advances past stray continuation bytes to a renderable position. | Let diagnostic span validation accept boundaries around malformed byte runs. |

Line counts exclude blank and comment-only lines.

| Part | Files | Lines |
| --- | --- | ---: |
| Lexical profile | `lex.lang`, `layout.lang` | 761 |
| Grammar | `grammar.lang` | 13 |
| Lowering | `yaml.lang` | 356 |
| Runtime | `runtime.lang` | 4 |
