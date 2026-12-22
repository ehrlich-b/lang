# Testing Rattle 1

Run from the repository root on Linux x86-64 with Clang, Make and Python
3.10 or later. Each driver builds its own compiler in a temporary directory
unless given `--compiler PATH`. The drivers cap virtual memory per process
at 4 GiB (or a stricter inherited bound), disable core dumps and enforce
wall-clock deadlines. The compiler, linker and programs inherit the limits.

```sh
./test/rattle/run.py
python3 test/rattle/spec.py
python3 test/rattle/stress/regressions.py
python3 test/rattle/stress/run.py
python3 test/rattle/fuzz.py --seconds 1800
python3 test/rattle/ref/run.py --count 10000
```

The original groups remain the unversioned compatibility corpus.
`run.py` also prefixes every original accepted and README program with
`rattle 1` and checks the same golden output. [v1](v1/) contains additional
positive programs, compile-time errors and runtime errors. Give `run.py`
fixture stems to narrow the run. `spec.py` checks reference links and tests
the Python interpreter against independent golden answers.

The stress driver prints wall times and Linux `wait4` peak RSS in MiB,
including child high-water marks. A per-process maximum can include memory
inherited at fork and is not a sum across the process tree. Each build and
execution has 300 seconds. For one case run
`python3 test/rattle/stress/run.py handlers-500`.
The line series reports observed ratios for one run, including compiler
startup and linking. The smaller generated regressions and the golden
tests have 30-second deadlines.

The fuzzer consumes UTF-8 source text, generating tokens, building expressions
and mutating the original corpus. Each independent `--emit=llvm` invocation
has five seconds. A successful compile must emit a main function. A rejection
must identify the input with a valid line and byte column. A failure prints
the seed, index and exact source. `--cases 500` runs a short reproducible
prefix. Keep stdout from the full run as JSON Lines with the seed, input
fingerprint, cumulative counts, elapsed times and rolling digest. Add
`--verify-log PATH` to a short run to check a completed 30-minute campaign
against current sources. Malformed bytes at the file boundary have separate
tests in `stress/regressions.py`.

The differential driver generates standalone well-typed scripts with
bounded loops, functions, kinds, matches, mutation and scalar operations.
It runs each through [the Python interpreter](ref/eval.py) and compares
native stdout byte for byte, requiring successful exit and empty stderr.
Each compile and execution has 30 seconds. The default is one native build
per script. `--batch 50` gives a faster replay of the same generated scripts.
Each has unique global names and its own local scope. Pass the original
trace to `--expect-trace` to check every source/output pair. A failure prints the
script range and source. Reproduce script `i` on its own with
`--seed` set to the original seed plus `i` and `--count 1`, allowing for
the changed suffix on global names and the optional header.
