# Zig subset reader

This reader compiles a defined Zig subset to a native Linux x86-64 executable
through Lang. The public tokenizer scans the source and a `#parser{}` grammar
recognizes it. The reader checks Zig types and control flow before emitting
Lang AST, with source ranges on diagnostics and emitted calls. The target
runtime owns aggregate storage, error payloads, integer checks and printing.

## Build and run

Run these commands from the repository root.

```sh
env JOBS=2 make build
out/lang_next compiler zig example/zig/reader.lang \
  --runtime example/zig/runtime.lang -o out/zigc
out/zigc example/zig/corpus/defer-try-unwind.zig --emit=native -o out/zig-demo
out/zig-demo
```

To inspect the AST, use `out/lang_next read example/zig/reader.lang INPUT.zig`.
The compiled example above writes `inner`, `outer` and `caught Cold` to stderr,
one per line, and exits with status 0.

## Supported syntax

- Top-level named functions, decimal integer constants, named structs and enums,
  and `const std = @import("std");`. The entry is `pub fn main() void` or
  `pub fn main() !void`. Functions can call forward declarations and recurse.
- Initialized local `const` and `var`, scoped blocks, return, plain and
  compound local assignment, and `_ = expression;` for discarding a value.
- `i8`, `i16`, `i32`, `i64`, `u8`, `u16`, `u32`, `bool` and
  `usize` through the signed 64-bit maximum. Decimal constants, widening that
  preserves the full source range, `@as` for these types, arithmetic, comparisons,
  and short-circuit `and` and `or` are supported. Runtime division and remainder
  use unsigned operands. Compile-time integer intermediates fit signed 64 bits.
- Block-form `if` and `else`, `while` with an optional assignment step, and
  `for (slice) |value|`. Use an explicit type for `&.{...}` slice literals.
  Read integer and bool slices through subscripts, `.len`, or iteration.
- Structs hold integer, bool and enum fields. Construct them with named initializers
  and read fields with dot access. Enums have implicit, consecutive tags.
  Expression-form `switch` accepts an integer or enum, single-value arms, and
  `else` where needed. Use a concrete type for integer results.
- Inferred error unions `!T`, `error.Name`, `try`, and expression-form `catch`
  with an optional error binding. Use `@errorName` for the bound error's text.
  `defer` runs in reverse order on scope exit, including returns and `try`
  propagation. Deferred code supports ordinary statements and blocks.
- `std.debug.print` writes to stderr. Formats support `{}` for integers and bools,
  `{d}` for integers, `{s}` for error names, and doubled literal braces.
  Strings support `\n`, `\r`, `\t`, `\"` and `\\`. Use
  `std.process.exit(u8)` for an explicit exit status.

The reader accepts ASCII identifiers, ordinary line comments and UTF-8 string
text. Other forms such as pointers, mutable slices, array declarations,
field assignment, user-defined error sets, loop jumps, arbitrary widths,
floating point, general builtins and comptime blocks receive a compile-time
diagnostic. The supported runtime domain uses in-range arithmetic and
subscripts. The runtime terminates with an error on invalid arithmetic or indexing.

## Score

On Zig 0.17.1, all 69 corpus programs match stdout and exit status, and all 69
match stderr after removing Zig's implementation-specific stack trace from the
unhandled-error case. The suite checks 34 located compile-time refusals and
records zero crashes. The corpus includes exits 1, 7 and 19.

```sh
env JOBS=2 make verify VERIFY_CASE=zig
env JOBS=2 python3 -B example/zig/score.py --oracle /path/to/zig \
  --work-dir out/zig-score --report out/zig-score.json
env JOBS=2 make verify
```

The first and third commands use the committed captures in `oracle.json`. The
middle command runs the supplied Zig executable with `zig run` for every fixture
and checks the capture as well as the candidate. Its local and global Zig
caches stay in the selected work directory. To refresh the capture for a new
oracle version, supply `--record-oracle` with `--oracle` and review the diff.
