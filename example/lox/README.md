# Lox reader

Lox lowers to native Lang functions through a generated grammar and the shared
AST builders. Lexical resolution gives each local a fixed environment distance.
The embedded runtime supplies boxed values, shared closure frames, fields, bound
methods and superclass lookup.

## Build and run

From the repository root, with Clang, LLVM `lli`, libc and Python 3 available:

```sh
make build
LANGBE=llvm ./out/lang_next compiler lox example/lox/lox.lang \
  --runtime example/lox/runtime.lang -o out/loxc
example/lox/run.sh example/lox/test/classes.lox
env JOBS=2 make verify VERIFY_CASE=lox
```

The runner reports source-located errors with a caret. Exit 65 means the source
failed to compile. Exit 70 means execution reached a Lox runtime error. Set
`LOXC` to use a different minted compiler.

## Score

In a writable Crafting Interpreters checkout at
`4a840f70f69c6ddd17cfef4f6964f8e1bcd8c3d4`, build the reference with `make clox`.
From this repository, run:

```sh
make lox-score LOX_SUITE=/path/to/craftinginterpreters
```

The scorer requires clox to pass all 246 cases, then scores the same cases
against the Lang runner. The measured Lang score is 246/246 with zero crashes and zero unlocated
errors.

## Borders

- The runner uses LLVM and system libc. The measured profile is Linux x86-64.
- Syntax and semantic diagnostics recover at declaration boundaries and retain
  the original guest spans.
- Native functions have a 64-frame call limit including the script. The reader
  checks clox's constant, local, capture and loop-jump limits while lowering to
  native code. The standalone parser scales its default work budget with the
  token count up to a fixed cap and honors explicit host limits.
- Boxed values and captured frames live for the process lifetime. Long-running
  allocation-heavy programs can grow memory.
