# gcc as the judge of lang's C reader

```sh
make c-reader
python3 -B test/c-diff/run.py --seeds 10000:30000 --jobs 4 --out evidence/cdiff.json
python3 -B test/c-diff/cases.py test/c-diff/cases/end-without-return
python3 -B test/c-diff/test_judge.py
```

`gen.py SEED` prints one random C program inside what the reader supports. Every
value carries its range, so nothing overflows, divides by zero or reads out of
bounds. A seed always means the same program, so don't change the order in which
`gen.py` draws random numbers.

`run.py --features float` takes its programs from `gen_float.py` instead. Every
floating object there holds a finite value with a bounded magnitude, so no
conversion to an integer is out of range, and NaN and infinity appear only in
comparisons. For `fmin` and `fmax` the generator adds positive zero of the
same type immediately after the call. In the default rounding mode this clears
the sign of a zero result before another expression can use it. C allows either
sign for a tie between opposite zeros.

`make c-reader-test` runs loop seeds 578–581 from `gen_loops.py`. These put a
scalar, a string, a struct with a nested loop, and an array inside long loops.
Each executable gets two seconds. For larger samples, some loops take much
longer without optimization. All loop seeds must count. For example, run

```sh
python3 -B test/c-diff/run.py --features loops --seeds 20300:20600 --program-time 60 --jobs 4 --fresh
```

A program counts only if gcc and clang find no unsequenced side effect in it,
and the `gcc -O0` and `clang -O1` builds (linked with `-lm`) both exit 0 with the same output. The
program that `example/c/driver.py` builds must then print that and exit 0.

| Status | Meaning |
| --- | --- |
| same | lang's program printed what gcc's did |
| refused | a diagnostic with a caret says what is unsupported |
| wrong | the built program printed something else, failed or hung |
| crash | the reader or linker broke, or timed out |
| internal error | the compiler core rejected the reader's output, or the message points nowhere |
| doesn't count | gcc and clang gave no single answer |

`run.py` exits 1 on any `wrong`, `crash` or `internal error`, and also when no
program counted, or when more than `--max-refused` programs (default 0) were
refused. A built program is also `wrong` if the reader's LLVM IR has an `alloca`
outside a function's entry block, since a loop would then grow the stack until
it overflows. `cases/long-loops` holds programs that did. The judge copies the
reader before it starts. The options `--reader`,
`--runtime` and `--driver` judge another build. A seed that hits a time limit is
tried once more, alone, after the others.

Every verdict is added to a journal (`--journal`, default `out/c-diff-journal`),
so a stopped run continues where it was. What gcc and clang said is reused while
the program text and both compiler versions are the same. The verdict on lang is
reused only if the reader and runtime (compared without symbol names), the
driver, the headers, the program time limit and `run.py` are also the same, and a failure is always
judged again. `--fresh` ignores the journal. The counts of reused verdicts and
references are printed and stored in `--out`.

## Earlier comparisons

These are the original reports at `91ec6bf` before the zero-sign test fix.
The last seed is excluded. Each SHA-256 covers the named file under
`evidence/` in that commit. No run reported a crash or internal error.

| File | Tested commit | Seeds | Same | Refused | Excluded | Wrong | SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| cdiff-a1-base.json | 695643c | 10000:30000 | 16121 | 109 | 3770 | 0 | 2c1421c9b17d82f8ea3c634ba726223d4566873e90d709a4d5d44be8265fd235 |
| cdiff-a1.json | 3767d6d | 10000:30000 | 16230 | 0 | 3770 | 0 | 62342fbc4fb3d639eb71936feaabe306904825a19911edf85f24ab441ca9561a |
| cdiff-a2-int.json | 91899bd | 10000:30000 | 16230 | 0 | 3770 | 0 | 7c936e9efc8236eb2c5f3b7acbe1c5e64b90f4849f6b14dedecd7f2d45a806bd |
| cdiff-float.json | 3632330 | 100000:120000 | 19984 | 0 | 14 | 2 | 6b89adaec5a63879da9a7c19ce96ad0ea33ee55d178a27336198ccf10e41440f |

The baseline refused 109 programs at the parser budget. The last two integer
reports have the same counts. The old float test flagged seeds 108330 and
119524 because it compared the sign of a zero tie.
