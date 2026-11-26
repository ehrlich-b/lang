# Zig reader friction

| Reader or runtime location | Toolkit or compiler boundary | Smallest change that removes the workaround |
| --- | --- | --- |
| `reader.lang:5` prefixes every grammar rule with `zz_`. | `std/rdgen.lang:851` emits global `parse_<rule>` functions. | Accept a grammar namespace and use it for generated rule declarations and references. |
| `reader.lang:105` coalesces contiguous `@identifier` and `=>`, preserving input byte ranges. | `std/tok.lang:533` recognizes `=` and `==` and `std/tok.lang:673` treats `@` as unknown. `std/rdgen.lang:216` matches each multi-byte grammar literal against one token. | Let each token profile register additional punctuation and prefixed identifiers with longest-match scanning. |
| `reader.lang:125` forwards lexical failures before making the public token stream, and `reader.lang:1315` promotes parser offsets to a reader diagnostic. | `std/tok.lang:241` creates fresh recognition state for streams, and `std/reader_diagnostics.lang:161` expects explicit byte ranges. | Preserve lexical failure records when adapting a stream and provide a diagnostic adapter for tokenizer errors. |
| `reader.lang:85` labels the signed switch alternatives directly and `reader.lang:40` uses a transparent expression alias. | `std/pnode.lang:242` stores one alternative label per node. An alias can overwrite the selected inner alternative, and `std/pnode.lang:169` unwraps outer captures when selecting a child. | Preserve named rule boundaries when a labeled alias would otherwise lose an alternative label or capture. |
| `reader.lang:264` computes the minimum signed integer during reader initialization. | `src/codegen_llvm.lang:6784` rejects a unary or arithmetic global initializer. | Fold signed integer constant expressions in global initializers. |
| `reader.lang:349` generates unique host names and `reader.lang:423` hoists local slots before assigning them inside branches and loops. | `std/ast.lang:830` names locals with strings, and `src/codegen_llvm.lang:5087` allocates their storage at the declaration site. | Add scoped binding identities and place fixed-size stack slots in the LLVM function entry block. |
| `reader.lang:803` re-emits deferred actions at exits, and `reader.lang:823` evaluates the return value before running them. | `std/ast.lang:702` builds a direct return and `std/ast.lang:802` builds blocks without cleanup regions. | Provide a generic cleanup region with explicit normal and early exits. |
| `reader.lang:947` lowers scalar switch dispatch to an if chain. | `std/ast.lang:533` through `std/ast.lang:565` supply wildcard and variant patterns for match. | Add a literal-pattern builder and corresponding constant dispatch for the existing match form. |
| `reader.lang:1145` emits a synthetic return after an exit call. | `src/codegen_llvm.lang:6248` stops a block after explicit terminators. The public statement builders in `std/ast.lang:702` through `std/ast.lang:830` have no unreachable terminator. | Expose an unreachable AST statement for code paths whose preceding call never returns. |
| `runtime.lang:58` prints the minimum signed integer directly. | `std/core.lang:534` negates negative integers before formatting them. The magnitude of the minimum is out of range. | Share the full-range integer formatter already implemented in `std/core.lang:615`. |

The runtime's immutable aggregate and error-union records are explicit choices
for the subset's value representation. The reader keeps those types, width
rules and error propagation entirely in the frontend.
