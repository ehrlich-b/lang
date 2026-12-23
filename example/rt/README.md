# Anthropic's Rattle, read by lang

A lang reader for the executable subset of [Anthropic's Rattle](https://github.com/anthropics/rattle), a Rust-like language with proofs. [The scope page](../../docs/ANTHROPIC-RATTLE.md) says what the subset holds and what waits. This is not our own Rattle, which is in [`example/rattle/`](../rattle/README.md).

**It checks no contract and proves nothing.** Clauses and proofs are read and skipped.

```bash
make build
LANGBE=llvm ./out/lang_next compiler rt example/rt/rt.lang --runtime example/rt/runtime.lang -o out/rt
./out/rt hello.rt --emit=native -o hello && ./hello
```

| File | Holds |
|---|---|
| `lex.lang`, `syntax.lang` | Tokens, the parser, `macro_rules!`, `derive`, format strings |
| `types.lang`, `check.lang` | Names, traits, inference; each function is checked again for each set of types |
| `lower.lang` | Code for one instance of a function, as lang AST |
| `prelude.lang` | The part of `std` that it has, written in the language itself |
| `runtime.lang` | Memory, arithmetic checks, number formatting, output |

Every value is one word, a struct is the address of a block, and memory is never freed.

```bash
python3 -B example/rt/scope_check.py SNAPSHOT      # the page lists every example once
python3 -B example/rt/run.py --examples SNAPSHOT   # lang's builds against Anthropic's
python3 -B example/rt/cases.py                     # our own programs against rustc's output
```

`SNAPSHOT` is a checkout of Anthropic's repository at the page's commit. `run.py` uses `rattle/build/rattle` there if the file `BUILT` marks it as finished. Otherwise it compares with the results that the snapshot records. With `--waiting` it also checks that each program that waits is refused by name.
