# leankernel

A standalone Lean 4 declaration checker in lang for the default safe NDJSON
3.2.0 stream. The executable reads the export itself. It links with libc
and uses no Lean kernel, proof oracle, big integer library or intermediate
translator. It stops at the first rejection, reporting the source line,
constant and rule. Axioms are assumptions and get a type check. A successful
run says nothing about whether those assumptions are appropriate.

## Pack one theorem for offline replay

From a Linux x86-64 checkout with the usual LLVM build tools, Python 3
with lzma, `sha256sum` and `cmp`, run

```sh
example/leankernel/pack input.ndjson Nat.add_comm /tmp/add.tar.xz
```

This runs `make build`, compiles the checker and decoder from the sources
it ships, replays the package and compares every restored byte before
writing the archive. Use a safe UTF-8 3.2.0 export with LF-terminated rows,
printable name components and a final theorem record. The usual kernel
limits apply. Each encoded column must fit a 32-bit length. Use the exact
name printed by `LEAN_TRACE` (numeric components start with `#` and literal
dots, number signs and backslashes are backslash-escaped).

In a fresh writable directory containing only the trusted archive, run

```sh
tar -xJf add.tar.xz && proof/replay
```

Replay needs Linux x86-64 with a compatible glibc and loader, tar, xz,
`/bin/sh`, `sha256sum`, `cmp` and a 64 MiB stack allowance. It restores
`proof/proof.ndjson`, checks SHA-256 and runs the entire checker from empty
state with `--expect NAME`. It reports the final checked theorem, all
declared axioms (including any unused ones), counts and digest. The name
and digest identify this export under the included checker. Neither
authenticates a sender or proves the implementation correct. Verify
provenance separately before extracting or running executables.

Run `test/leankernel/pack.sh` for the standalone regression tests.

## Reproduce on Linux x86-64

Install Lean `leanprover/lean4:v4.38.0-rc2` with elan and use the repository's
normal LLVM build prerequisites, Python 3 and Git. Run from the repository root.

```sh
export LEANKERNEL_WORK="$(mktemp -d)"
nice -n 10 test/leankernel/run.sh
```

The script prints the artifact directory. Use `modules` to run the five module
exports alone or `mutations` for the short tests alone. Each run compiles
the checker, builds the pinned exporter, and regenerates the selected files.
`EXPORT_REPO` may name a local Git mirror or bundle for offline builds.

* [lean4export](https://github.com/leanprover/lean4export/tree/cd26dd8cde59abdaac66874e05bbfd4131d8452b)
  at `cd26dd8cde59abdaac66874e05bbfd4131d8452b`, built with `lake build`.
* [Lean](https://github.com/leanprover/lean4/tree/f0762daa887268d43a6198ba4c4eed7f8e3ad59b/src/Init)
  at `f0762daa887268d43a6198ba4c4eed7f8e3ad59b`. In the exporter checkout
  run `lake env .lake/build/bin/lean4export Init.Prelude > prelude.ndjson`.
  The script repeats this for Init.Notation, Init.Core, Init.Data.Nat.Basic
  and the whole Init import, each including its transitive dependencies.
  Counts overlap. It also compiles `test/leankernel/Fixtures.lean` and exports
  the declarations selected by `constants.txt` with their dependencies.
* `measure.py` checks the export version, counts declaration records
  independently and counts every type, constructor and recursor in a block.
  It reports the file digest and measures wall time and peak RSS for the
  checker process alone. Modules have a 240 second checker timeout, mutants
  10 seconds each. The address-space limits are 4 GiB for checks and 16 GiB
  for builds and exports.

For a local edit, rebuild or trace just one file.

```sh
ulimit -v 4194304
ulimit -s 65536
timeout 240 env JOBS=2 make build
timeout 60 env LANGBE=llvm out/lang_next example/leankernel/main.lang -o "$LEANKERNEL_WORK/leankernel.ll"
timeout 60 clang -O2 "$LEANKERNEL_WORK/leankernel.ll" -o "$LEANKERNEL_WORK/leankernel"
timeout 30 env LEAN_TRACE=1 "$LEANKERNEL_WORK/leankernel" "$LEANKERNEL_WORK/Init.Prelude.ndjson"
timeout 30 python3 test/leankernel/mutate.py "$LEANKERNEL_WORK/Fixtures.ndjson" "$LEANKERNEL_WORK/bad" --only negative
```

## How it checks a declaration

1. `json.lang` parses into a reusable one-line arena. `export.lang` resolves
   earlier indices and keeps name components distinct, including numbers.
   `terms.lang` interns a DAG without binder names or implicitness hints.
   Declared level parameters and loose indices are checked even in dead code.
2. `levels.lang` normalizes maxima and splits a stuck imax parameter into
   zero and successor cases on both sides. The remaining comparison is
   between maxima of atoms plus offsets. `infer.lang` opens a binder with
   a fresh typed local and abstracts it back to a de Bruijn index. Checking
   and inferring previously checked terms use separate memo entries.
3. `reduce.lang` keeps an argument spine, reduces projections, quotients and
   recursors, and unfolds definitions on demand. `equal.lang` uses reduction
   hints, congruence, function and structure eta, proof irrelevance and
   unit-like types. `literals.lang` uses canonical base-2³⁰ limbs and exposes
   the bytes of a string through its projection.
4. `check.lang` checks declaration types, bodies, primitive signatures and
   quotient types. `inductive.lang` checks mutually defined type formers,
   then constructors with those formers visible only as axioms. It checks
   parameter uniformity, indices, strict positivity, field universes and
   elimination flags. Each nested container specialization joins a queue of
   families. `recursor.lang` builds motives, minor premises, types and iota
   rules from this queue. It compares the reconstructed terms by exact
   interned identity before enabling the recursors. A stack of hash bucket
   links discards temporary terms and a generation counter expires memo
   entries after each declaration or mutual block.

## Scope and further work

This is an experimental second checker. It has no formal soundness proof.
It targets this exporter and version. Unsafe and partial declarations are
outside the default export. A valid prefix is itself an export, so check
file provenance, expected counts and axioms separately.

Before relying on it for the rest of Lean core, extend differential tests
to Std and Lean and complete primitive validation. The checker validates
types and bodies before enabling built-ins, checks open recurrences for
elementary arithmetic and shifts, and checks the bitwise truth tables.
Division, remainder and gcd have selected equation checks only. It does
not independently derive all well-founded recurrences or the byte
primitives. The fixed bounds can reject otherwise valid inputs. They
include 16,777,216 term slots, 2,097,152 names, 1,048,576 level slots,
a 16 MiB record arena and a 65,536 bound for nontrivial exponents and
left shifts. For Mathlib, first audit the axiom and primitive dependencies,
then replace the fixed tables with segmented storage, bound recursive
stack use, and measure larger imports incrementally.

## Sources consulted

* [Nanoda's conversion engine](https://github.com/ammkrn/nanoda_lib/blob/7aa17cf6d5aca6a298db935f5a317076db2d1e25/src/tc.rs)
  and [inductive checker](https://github.com/ammkrn/nanoda_lib/blob/7aa17cf6d5aca6a298db935f5a317076db2d1e25/src/inductive.rs)
  informed the separation of checking from inference, lazy unfolding and
  recursor comparisons. This checker streams a single environment and
  rolls back temporary nodes in its hash table.
* [Lean4Lean's recursor construction](https://github.com/digama0/lean4lean/blob/d0d21c1f65677ea6b6cbf302e3c5f4b5d55c1436/Lean4Lean/Inductive/Add.lean)
  and [primitive checks](https://github.com/digama0/lean4lean/blob/d0d21c1f65677ea6b6cbf302e3c5f4b5d55c1436/Lean4Lean/Primitive.lean)
  informed the telescope design and equation tests. Here nested families
  use applied type prefixes directly without generating private names.
* The pinned [inductive rules](https://github.com/leanprover/lean4/blob/f0762daa887268d43a6198ba4c4eed7f8e3ad59b/src/kernel/inductive.cpp)
  and [type checker](https://github.com/leanprover/lean4/blob/f0762daa887268d43a6198ba4c4eed7f8e3ad59b/src/kernel/type_checker.cpp)
  specify the 4.38 elimination flags and byte projections.
