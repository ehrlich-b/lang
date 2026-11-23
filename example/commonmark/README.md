# CommonMark

The CommonMark reader compiles Markdown to a native executable that writes the
document's HTML to stdout. The Lang reader recognizes block openings with a
generated grammar, resolves block containers and reference definitions, then
parses inlines and emits shared AST. The native executable embeds one HTML
fragment per top-level block and a Lang output routine. It can run after the
Markdown file and compiler are gone.

## Build and run

From the Lang checkout on Linux x86-64 with Clang and Python 3:

```sh
make commonmark-compiler
out/commonmarkc document.md --emit=native -o out/document
out/document
```

Use `make verify VERIFY_CASE=commonmark` for the 30 original fixtures, which
compare stdout byte for byte. The default `make verify` also runs them.

## Score CommonMark 0.31.2

Set `COMMONMARK_SPEC` to an unpacked upstream 0.31.2 source tree containing
`spec.txt`, `test/spec_tests.py`, and `test/normalize.py`.

```sh
make commonmark-score COMMONMARK_SPEC="$COMMONMARK_SPEC"
```

Measured on the CommonMark 0.31.2 corpus: **652/652** normalized HTML matches,
**0 crashes**. The scorer uses the upstream extractor and normalizer, compiles
each example separately, and runs the resulting native program. Compilation
and execution each have a 10-second timeout. `JOBS` controls parallelism.
To inspect HTML differences directly, run
`python3 -B example/commonmark/check.py out/commonmarkc --spec "$COMMONMARK_SPEC" --details`.

## Boundaries

Raw HTML and link destinations follow CommonMark rendering and can contain
active content. Use a separate sanitizer when serving untrusted documents.
Extensions such as tables, task lists and footnotes are outside CommonMark.
The reader accepts UTF-8. The compiler host rejects an embedded NUL before
the reader runs. Invalid UTF-8 behavior is unspecified. At 128 nested containers, the reader
falls back to paragraph text. The renderer handles normal lazy continuations
but can misclassify them in compound containers that contain an open HTML or
fenced code block. The checked build route is the native LLVM driver on Linux
x86-64.

The named entity and Unicode fold and category tables are checked in. To
regenerate them with Python's HTML5 and Unicode data, run
`python3 -B example/commonmark/gen_tables.py`.
