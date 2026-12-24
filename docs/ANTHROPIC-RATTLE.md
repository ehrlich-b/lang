# Anthropic's Rattle in lang: the scope

Anthropic's Rattle is a Rust-like, dependently typed language: programs in `.rt`, proofs in `.antt` (AnTT), and theorems about the machine code that comes out. It is not our own language of 12/20, which is also called Rattle and lives in `example/rattle/`.
This page covers [github.com/anthropics/rattle](https://github.com/anthropics/rattle) at commit `3237c149` (main, 12/17/2026, Apache-2.0), and no example of it is copied here.

The reader in [`example/rt/`](../example/rt/README.md) compiles an executable subset of `.rt` to native programs. **It checks no contract and proves nothing.** A program that it builds has only its run-time checks: overflow, bounds, `unwrap` and division. It also doesn't check borrows, moves or visibility, so it accepts some programs that Anthropic's compiler rejects.

## What lang compiles first

- **Crate:** one source file, in either dialect, with inline modules, `use`, constants and statics with a value.
- **Types:** integers of up to 64 bits, `f32`, `f64`, `bool`, `char`, tuples, arrays, slices, `str`, references, function pointers, structs, enums, type aliases, const generics.
- **Functions and traits:** generics compiled once per use, bounds and `where`, default methods, associated types and constants, supertraits, operator traits, `derive`, `dyn Trait`, `impl Trait`, closures.
- **Code:** `let … else`, `if let` chains, `match` with guards, bindings, ranges and slice patterns, labeled loops and blocks, `?`, checked arithmetic, casts, `macro_rules!`.
- **Library:** the common parts of `Option`, `Result`, `Box`, `Rc`, `Cell`, `String`, `Vec`, `VecDeque`, `BTreeMap`, `BTreeSet`, iterators, sorting, parsing, `format!` and the `print!` family, `process::exit`.
- **Read and skipped:** `requires`, `ensures`, `io` and other clauses, `prove!`, `spec`, `ghost` blocks and the marks `#[total]`, `#[never_panics]`, `#[unconfined]`.

A panic prints its message to standard error and dies of `SIGILL`, as in Anthropic's builds. Anything else is refused at its line: every program below that waits by the construct's name, and other code sometimes only with a parse or type error. A few library cases are found only as the program runs; that stops it with status 120 and the same kind of message.

## What waits

- **AnTT:** the `.antt` files, contracts, theorems and verdicts, and whatever has meaning only through a proof: `asm fn`, ghost and level parameters, named impls.
- **More than one file:** other crates, and `mod name;`.
- **Memory by hand:** `unsafe`, raw pointers, foreign functions, allocators, destructors. A type with `impl Drop` is refused. Memory is never freed, and structs and tuples take some too, so a long loop that makes one each pass keeps growing.
- **More of the library:** `RefCell`, `Weak` and the counts of an `Rc`, which need destructors, `f64`'s logarithms and trigonometry, and `HashMap`, `HashSet` and `BinaryHeap`.
- **The system:** threads, atomics, `async`, files, standard input, arguments, raw Linux calls.

## Every example program

These are the 170 programs under the snapshot's `rattle/examples`, `rattle/tests/programs` and `rattle/tests/first_programs`; 39 are in the subset. Names leave out `rattle/` and `tests/`. A reason names what stops the reader first, and a program may need more than that.

| Verdict | Programs | Reason |
|---|---|---|
| In the subset | `first_programs/bank` `first_programs/bowling_night` `first_programs/dungeon_crawl` `first_programs/fraction_arithmetic` `first_programs/game_of_life` `first_programs/generic_search_tree` `first_programs/grades` `first_programs/grocery_receipt` `first_programs/library_loans` `first_programs/life` `first_programs/lunar_lander` `first_programs/matrix_product` `first_programs/maze` `first_programs/maze_solver` `first_programs/meter_ring_buffer` `first_programs/prime_explorer` `first_programs/rpn` `first_programs/search_tree` `first_programs/sequences` `first_programs/settings_parser` `first_programs/shape_report` `first_programs/shapes` `first_programs/tic_tac_toe` `first_programs/todo` `first_programs/weekly_timesheet` `first_programs/word_frequency` | One file of ordinary Rust-dialect code over `std`'s strings, collections, formatting and closures |
| In the subset | `programs/hello` `programs/importing` `programs/macros` `programs/reports` `programs/reports/never` `programs/allowing/frugal` `programs/allowing/jumping` `programs/allowing/marked` `programs/steps/gauges` `programs/steps/payloads` `programs/triples` `programs/triples/closure_specs` `programs/triples/reports` | One file whose contracts and `prove!` blocks can be left out without changing what it does |
| Waits | `examples/chunks/tests` `examples/exprc/cli` `examples/ray_tracer/claim` `examples/ray_tracer/demo` `examples/ray_tracer/tests` `examples/ray_tracer/tests/flaws` `examples/rounding/tests` `examples/zlib/benchmark/drivers/rattle` `examples/zlib/compress` `examples/zlib/decompress` `examples/zlib/reference` `examples/zlib/round_trip` `examples/zlib/sized` | Spread over other crates or files, which the reader does not load; the ray tracer and zlib also use `asm fn` |
| Waits | `programs/allocator/app` `programs/allocator/dyn_app` `programs/cells` `programs/counter` `programs/families/app` `programs/feeding/app` `programs/impl_trait/game` `programs/impl_trait/plumber` `programs/keyed/app` `programs/keyed/counting` `programs/keyed/in_order` `programs/keyed/oneshot` `programs/later/app` `programs/lending/reader` `programs/levels/app` `programs/levels/instances` `programs/levels/linked` `programs/orders/app` `programs/owner/app` `programs/quadratic` `programs/quadratic/solve` `programs/queue/app` `programs/separate/c` `programs/set/app` `programs/shapes/app` `programs/triples/marks` `programs/vec/app` `programs/writers` | Needs a second crate or a module in another file |
| Waits | `programs/allowing/machine_code` `programs/asm_identity` `programs/assembly` `programs/assembly/avx512` `programs/assembly/avx512_copies` `programs/assembly/avx512_instructions` `programs/assembly/floats` `programs/assembly/fma` `programs/assembly/instructions` `programs/assembly/structs` `programs/levels/assembly` | `asm fn`: x86 bytes that only a proof justifies |
| Waits | `programs/assuming` `programs/boxes` `programs/dekker` `programs/linear` `programs/linux/exists` `programs/local` `programs/operations` | `unsafe` code, foreign functions, raw borrows or a static without a value |
| Waits | `programs/allowing/fallible` `programs/allowing/growing` `programs/bare` `programs/chosen` `programs/noting` | Chooses its global allocator, or handles a failed allocation |
| Waits | `programs/endless` `programs/forks` `programs/mutex` `programs/steps/natives` `programs/tied` | Threads, `Mutex` or `Arc` |
| Waits | `programs/blocks` `programs/cancel` `programs/migrating` | `async`, pinning and cancellation |
| Waits | `programs/allowing/library` `programs/allowing/logs` `programs/allowing/system` `programs/cat` `programs/cat/vectored` `programs/cp` `programs/ended` `programs/head` `programs/inputs/echo` `programs/inputs/variable` `programs/linux/options` `programs/linux/others` `programs/linux/signals` `programs/linux/sockets` `programs/linux/tcp` `programs/linux/unclaimed` `programs/printers` `programs/reopen` `programs/replace` `programs/replace/durable` `programs/save` `programs/showing` | Files, standard input, sessions on a stream, arguments, environment or raw Linux calls |
| Waits | `programs/allowing` `programs/keyed/bank` `programs/steps` `programs/destructors/branch` `programs/destructors/cache` `programs/destructors/chain` `programs/destructors/counted` `programs/destructors/detached` `programs/destructors/diamond/top` `programs/destructors/initial` `programs/destructors/late` `programs/destructors/layers/app` `programs/destructors/layouts` `programs/destructors/merging` `programs/destructors/nested` `programs/destructors/uses/buffer` | Destructors (`impl Drop`) and thread locals |
| Waits | `programs/allowing/listed` `programs/allowing/reading` `programs/linear/emptied` | Types of Anthropic's own library: `Unconditional`, `Slots`, `LinkedList` with linear items |
| Waits | `programs/orders/rivals` `programs/orders/scalars` `programs/steps/twins` `programs/text` | Named impls, or a `dyn` call that moves the hidden value |
| Waits | `programs/cp/named` `programs/levels/claim` `programs/levels/printing` `programs/levels/specs` `programs/triples/marks/conditions` | Ghost or level parameters, which exist for the proof |
| Waits | `programs/by_hand/atomic` `programs/by_hand/block` `programs/by_hand/borrows` `programs/by_hand/clauses` `programs/by_hand/held` `programs/by_hand/lifetime` `programs/by_hand/scan` `programs/by_hand/slice` `programs/by_hand/slots` | Worked examples of proofs by hand: libraries over raw pointers, with no `main` to run |

[`scope_check.py`](../example/rt/scope_check.py) checks this table against the snapshot. [`run.py`](../example/rt/run.py) builds each program in the subset with lang and with Anthropic's compiler, and compares output and exit status. [`cases.py`](../example/rt/cases.py) runs programs of our own that use each construct above, against `rustc`'s results.
