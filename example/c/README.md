# C reader

The standalone reader builds and runs C translation units on Linux x86-64
with the System V LP64 ABI. It scored **201/220** on the c-testsuite
single-exec corpus, up from **174/220** with all prior passes preserved.

## Build and run

From the Lang repository root, with Clang, Make and Python 3 available:

```sh
make c-reader
python3 example/c/driver.py build example/c/fixtures/layout_and_flow.c -o out/sample
./out/sample
```

The driver uses `clang -E` for preprocessing, with local declarations for a
subset of libc headers. It passes the expanded source to `out/c-reader`.
Generated Lang grammars recognize the translation unit. The reader resolves C
types and names, computes layout and lowers to Lang AST. The minted compiler
emits LLVM IR, which Clang links with the native adapter and system libc.
Preprocessor line markers map diagnostics back to the original file, including
local headers. Columns within macro expansions are approximate.

Use `example/c/c.lang` for the existing embedded `#c{…}` reader and its Lang
interop ABI. For standalone C, `example/c/translation_unit.lang` supplies the
`c` reader to the compiler-minting command.

## Score

```sh
make c-score C_TESTSUITE=/path/to/c-testsuite
env JOBS=2 make verify VERIFY_CASE=c-reader
```

Each score row requires native linking, zero exit status and byte-for-byte
stdout equality against the corresponding `.c.expected` file. Both the score
and fixture runners isolate execution in temporary directories and enforce time
limits. The default `make verify` runs the C fixtures on Linux x86-64.

## Language borders

The standalone reader covers LP64 integer types and promotions, pointers,
nested declarators, arrays, structs, unions, anonymous aggregate members,
enumerators, and file-scope typedefs. It supports fixed-signature indirect
calls, block-scope function prototypes, wide literals with UTF-8 source text,
compound literals, aggregate copies, and brace elision. The reader lowers goto
and switch labels to a local control-flow graph, then emits a dispatch loop
with explicit edges. Declarations keep their C scopes during lowering, and
initializers execute when control reaches their declaration.

Current borders include bitfields, floating point, variadic definitions,
indirect variadic calls, aggregate arguments and returns, chained designators,
block-scope typedefs, variable-length objects, GNU statement expressions, and
C11 generic selection. Qualifiers are parsed with limited semantic enforcement.
The libc declarations are under [include](include). The native adapter supports
integer and pointer arguments to `printf` and `sprintf` through arity 12.
One macro-heavy corpus input exceeds the toolkit's recognition budget.

[FRICTION.md](FRICTION.md) records the accommodations for the toolkit and core.
