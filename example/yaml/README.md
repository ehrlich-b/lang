# YAML reader

The YAML 1.2 reader compiles a stream to a native executable that prints one
JSON value per document, in source order. It resolves scalar types and expands
aliases at compile time. The target runtime writes the resulting JSON lines.

From the repository root, using the Linux x86-64 LLVM native toolchain with
Clang and Python 3:

```sh
make yaml
out/yamlc example/yaml/test/deployment.yaml --emit=native -o out/deployment
out/deployment
make verify VERIFY_CASE=yaml
make yaml-score YAML_TEST_SUITE="$YAML_TEST_SUITE"
```

Set `YAML_TEST_SUITE` to the root of the yaml-test-suite data release. The
scorer visits canonical case IDs and their numbered subcases, including cases
without a JSON or error oracle. It compares the parsed sequence of JSON values
and counts located compiler refusals separately. A case with both oracle files
contributes to both denominators.

The 2022-01-17 data release scored **279/282 JSON** and **94/94
error** cases, with 402 visits, 29 skips, zero crashes and zero unlocated
refusals. The three JSON misses also have error oracles and were refused.
Plain `make verify` includes the example's accepted and rejected fixtures.

Block and flow collections, comments, document streams, scalar escapes,
literal and folded block scalars, and YAML Core schema coercion are supported.
Anchors are document-local and cyclic references are rejected. JSON object
keys use their scalar spelling, with duplicate projected keys rejected.
Compound keys and non-finite numbers have no JSON projection in this reader.
Unknown tags retain the underlying string or collection, with no application
tag constructors or YAML 1.1 merge semantics.

Input is UTF-8 with optional byte-order marks at document prefixes. Diagnostics
handle LF and CRLF line endings. Version directives for 1.x use the 1.2 Core
schema. Source and expanded JSON are each limited to 256 KiB, with an
8,192-token limit and a 24-level recognition budget.
Octal and hexadecimal scalar conversion is capped at 4,096 bytes.

The lexer and layout pass retain source byte spans for the public token
stream. The generated grammar groups nodes and pairs. Checked captures drive
lowering to shared AST calls into the embedded print runtime. See the
[YAML 1.2.2 specification](https://yaml.org/spec/1.2.2/) for the language and
[FRICTION.md](FRICTION.md) for toolkit boundaries.
