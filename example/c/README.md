# C reader

Lang can turn a single C file into a program you can run on Linux x86-64.
It handles loops, structs, pointers, `float` and `double`. It still lacks
parts of C, including variable-length arrays and passing structs by value.

From the repository root with Make, Clang and Python 3, try this command.
The example prints `12 16`.

```sh
make c-reader && python3 example/c/driver.py build example/c/fixtures/layout_and_flow.c -o out/sample && ./out/sample
```

## How it works

The driver runs `clang -E` with a small set of local headers. It passes the
expanded source to `out/c-reader`. Lang parses the C, resolves names and types,
computes memory layout and produces LLVM IR. Clang links that with the native
adapter and system libraries. Preprocessor line markers map errors back to the
source, including local headers. Columns within macro expansions are approximate.

This standalone reader uses [translation_unit.lang](translation_unit.lang).
The embedded `#c{…}` reader in [c.lang](c.lang) has different rules for calling
Lang functions.

## Tests

With GCC also installed, run the fixtures and the score as follows.

```sh
make c-reader-test
make c-score C_TESTSUITE=/path/to/c-testsuite
```

The reader passed **210 of 220** [single-exec cases](https://github.com/c-testsuite/c-testsuite/tree/5c7275656d751de0e68b2d340a95b5681858ed07/tests/single-exec).
Each pass requires a linked program, exit status zero and output identical to
the expected file, byte for byte. These ten were refused.

| Case | Unsupported feature |
| --- | --- |
| 00140 | Passing a struct by value |
| 00198 | A `typedef` inside a block |
| 00204 | `long double` |
| 00207 | A variable-length array |
| 00210 | `__attribute__((packed))` on a union |
| 00213 | A GNU statement expression in a conditional |
| 00214 | A GNU statement expression in `bla` |
| 00216 | An empty struct |
| 00218 | An enum stored in a bit-field |
| 00219 | C11 `_Generic` selection |

[test/c-diff](../../test/c-diff/README.md) compares fixed and generated programs
with GCC and Clang. It also checks where each function reserves stack space.

## Limits

- The driver allows **10 seconds per step** for preprocessing, running the
  reader and linking. A large file may fail with `c-reader timed out`.
- The reader drops `volatile`. Avoid programs that rely on those reads or
  writes. Optimizing now could remove loops that must run.
- The driver builds the C program without optimization. In earlier loop tests
  these programs took about six times as long as unoptimized GCC builds.
  The ratio depends on the program and machine.
- The [headers](include) cover part of the C library. There is no `<errno.h>`,
  `<time.h>`, `<setjmp.h>` or `<inttypes.h>`. The local `<math.h>` lacks `nan`,
  `remquo`, `isgreater` and `isunordered`. The compiler-specific
  `__builtin_isnan` is also unavailable. `<float.h>` lacks the `LDBL_*` constants.
- Every block's variables get space at function entry. A loop reuses that
  space on every pass. Arrays in sibling blocks occupy space at the same
  time, so two 5 MB arrays can overflow an 8 MB stack.

The reader allows 4096 nested grammar rules and 256 steps per token (at least
1,000,000 per declaration). `LANG_PARSER_MAX_DEPTH` and `LANG_PARSER_MAX_WORK`
override them. The driver defaults `LANG_HOST_MAX_DEPTH` to 1024. Deeply
nested expressions can still fail with "program nests too deeply".

## Reaching the end of a function

C allows control to reach the end of a non-void function. Using a missing
result has undefined behaviour. The reader checks for this at run time.
When a caller uses a missing value the program prints the function's file,
line and source, then aborts. An ignored result produces no report.
The driver supplies the reporting functions named `__c_no_value_<offset>`.
Anyone linking the IR without the driver must supply them.

## Floating point

Operations round to their own type. Variadic and unprototyped calls promote
`float` to `double`. C leaves out-of-range conversions to integers undefined.
For `fmin` and `fmax` with opposite zeros the adapter keeps the first argument.
C permits either sign, so a program that prints it may differ from GCC.

The reader knows the floating-point signatures in its `<math.h>` as well as
`atof`, `strtod` and `strtof`. It rejects calls to unknown external functions
with floating parameters or results because they need different registers.
It supports formatted input and output and user-defined variadic functions
with `<stdarg.h>`.

## Language coverage

The standalone reader supports LP64 integer types and promotions, pointers,
nested declarators, arrays, structs, unions, anonymous aggregate members,
enumerators, file-scope typedefs, `offsetof`, indirect calls, block-scope
function prototypes, wide literals with UTF-8 source text, compound literals,
aggregate copies and brace elision. It lowers `goto` and `switch` labels to a
local control-flow graph. Initializers run when control reaches the declaration.

Other unsupported constructs include `_Bool` and `<stdbool.h>`, `_Complex`,
struct and union parameters, results and variadic arguments, chained designators,
definitions without parameter types and inline assembly. Only advisory attributes
are accepted (`noinline`, `noclone`, `noipa`, `unused`, `used`, `const`, `pure`,
`nothrow`, `cold`, `hot`, `always_inline`, `noreturn`, `format` and `malloc`).
An array parameter size may not contain a call, assignment, `++` or `--` because
the reader skips its evaluation. A parameter with a variable inner dimension
such as `double a[n][n]` is also unsupported.

The reader refuses definitions of `abs`, `labs`, `llabs` or `imaxabs`, `?:`
with `void`, struct or union arms, block-scope `extern` declarations and
`__func__`. Qualifiers have limited enforcement.

[FRICTION.md](FRICTION.md) records the accommodations for the toolkit and core.
