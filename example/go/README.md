# Go reader

The Go reader compiles single-file `package main` programs to Linux x86-64
executables through Lang's LLVM backend. The generated grammar recognizes the
file, the reader lowers each function and closure to a native Lang function,
and the embedded runtime supplies Go values, cells, collections and formatting.
The standalone compiler and its executables use the host C library. The Go
toolchain is used by the differential scorer.

## Build, run and score

From the repository root, with Clang on PATH:

```sh
make go-reader
out/go-reader test/go/corpus/interface-1.go --emit=native -o out/go-example
out/go-example
```

`make go-reader` initializes and builds the current Lang compiler when needed.
Set `GO_LANG` to use an existing current-source Lang compiler. Omit
`--emit=native` to emit LLVM IR. Add `--diagnostics=json` to get source paths and
half-open byte offsets for reader refusals.

```sh
make go-score GOROOT_REF="$GOROOT_REF"
env JOBS=2 make verify
```

Supply an extracted, executable Go 1.27.4 distribution in `GOROOT_REF`.
`GO_WORK` selects scratch space for native output and for Go's `GOCACHE`,
`GOPATH` and telemetry configuration. The score runs `go run -p 2` with
`GOTOOLCHAIN=local` and compares stdout bytes and process status. The upstream
set is discovered from exact `// run` directives in top-level `test/*.go`.
A refusal needs a structured diagnostic at the guest file and no executable.
Reference failures, timeouts, native signals, status differences and stdout
differences fail the score. Plain `make verify` runs the native corpus against
its checked-in stdout and checks located refusals without a Go installation.

## Supported subset and borders

- One well-typed source file with a plain `func main()`, function declarations,
  local and package variables, source-ordered package initialization, block
  scoping, constants and grouped `iota` declarations with 64-bit arithmetic.
  Identifiers are ASCII and comments can be line or block comments.
- `int`, `uint` and `uintptr` are 64-bit. The reader supports all fixed signed
  and unsigned integer widths, `byte`, `rune`, `bool`, `float64` and basic
  `float32` conversion. Ordinary integer arithmetic wraps at the operand type.
  Floating-point negation preserves IEEE 754 signed zero for variable values.
  Constant numeric expressions have a single zero value. Negating a
  floating-point conversion of `len("")` yields `0.0`.
  Arbitrary-precision intermediate constants and complex numbers are outside
  the subset. Text supports raw and interpreted strings, integer-to-rune
  conversion, byte and rune slice conversion and UTF-8 string range.
  Slicing a defined string currently yields a built-in `string` in the reader.
  Go preserves the defined type, which matters when boxing a slice result into
  an interface or dispatching on its type.
- Slices, fixed arrays, maps with scalar or interface keys and structs with
  explicit fields. Slice operations include views, indexing, `make`, `append`,
  `len` and `cap`. Map iteration has an unspecified order and supports deleting
  entries during iteration. Struct assignment and value receivers copy fields.
  Literal array lengths are limited to a bounded numeric literal or inferred
  from a contiguous composite literal. Keyed array and slice literals, field
  embedding, struct tags and layout introspection are outside the subset.
- Named scalar and aggregate types, aliases, typed pointers, value and pointer
  receivers, method values, interface assignment and dispatch, and type
  switches and assertions for concrete types, including function signatures.
  Pointer receiver methods can handle nil receivers. Function values, lexical
  closures, shared mutable captures, variadic parameters and slice expansion,
  multiple and named returns, and identity comparisons and `Error()` calls on
  values from `errors.New` are supported. Inferred variables keep the declared
  `error` result type from `errors.New` and the printing functions, including
  when the result is nil. The reader assumes the ordinary Go type checker has
  validated interface satisfaction and call signatures. Method expressions,
  interface-to-interface assertions, generics and unsafe operations are
  outside the subset.
- Conditionals with initializer statements, expression switches and fallthrough,
  conditional and three-clause `for`, integer/slice/array/string/map range,
  `break`, `continue`, and LIFO `defer` on normal returns. Range assignment
  targets are limited to identifiers and the blank identifier. Deferred call targets
  and arguments are evaluated at registration. Goroutines, channels, labeled
  branches, `goto`, panic unwinding and `recover` are outside the subset. Panic
  statements are available as assertion failures.
- `fmt.Print`, `Println`, `Printf`, `Sprint` and `Sprintf` cover scalar and
  simple aggregate output. The format subset covers `%%`, `%v`, `%s`, `%q`,
  `%t`, `%c`, `%d`, `%b`, `%o`, `%x`, `%X`, `%f`, `%e` and `%g` on
  corresponding scalar types, basic width measured in Unicode code points,
  scalar float precision and zero padding. Quoted strings support the standard
  ASCII control escapes. Indexed arguments, custom formatters, map formatting
  and formatting errors are outside the subset. The other supported imports are
  `errors.New`, `os.Exit`, `os.Getenv`, and `unicode/utf8`'s rune decoding
  functions and constants. The latter does basic byte and string decoding.
- The runtime targets short-lived native programs. Its allocated values and
  environments live for the process lifetime. Multi-file packages, module
  resolution, package `init`, and Go's garbage collector are outside the subset.

## Go 1.27.4 differential results

The differential corpus matched stdout and exit status on **112/112** programs.
The Go test tree scored **38/145 passed**, with **107 located compile-time
refusals** and **zero crashes**.

| Go test file | Result |
| --- | --- |
| `235.go` | refused |
| `alias1.go` | pass |
| `align.go` | pass |
| `append.go` | refused |
| `armimm.go` | pass |
| `atomicload.go` | refused |
| `bigalg.go` | refused |
| `bigmap.go` | refused |
| `blank.go` | refused |
| `chancap.go` | refused |
| `chanlinear.go` | refused |
| `char_lit.go` | pass |
| `clear.go` | refused |
| `closedchan.go` | refused |
| `closure.go` | refused |
| `closure1.go` | pass |
| `closure2.go` | refused |
| `closure4.go` | refused |
| `closure7.go` | refused |
| `cmp.go` | refused |
| `complit.go` | refused |
| `complit2.go` | refused |
| `compos.go` | refused |
| `const.go` | refused |
| `const3.go` | pass |
| `const4.go` | refused |
| `const7.go` | refused |
| `const8.go` | pass |
| `convT2X.go` | refused |
| `convert.go` | refused |
| `convert4.go` | refused |
| `copy.go` | refused |
| `ddd.go` | refused |
| `decl.go` | pass |
| `defer.go` | pass |
| `deferfin.go` | refused |
| `defernil.go` | refused |
| `deferprint.go` | refused |
| `devirtualization_nil_panics.go` | refused |
| `divide.go` | pass |
| `divmod.go` | refused |
| `env.go` | refused |
| `escape.go` | refused |
| `escape3.go` | pass |
| `finprofiled.go` | refused |
| `float_lit.go` | pass |
| `float_lit2.go` | refused |
| `floatcmp.go` | refused |
| `for.go` | pass |
| `func.go` | pass |
| `func5.go` | refused |
| `func6.go` | pass |
| `func7.go` | pass |
| `func8.go` | pass |
| `gc.go` | refused |
| `gc1.go` | pass |
| `gc2.go` | refused |
| `gcgort.go` | refused |
| `gcstring.go` | refused |
| `genmeth.go` | refused |
| `genmeth1.go` | refused |
| `genmeth2.go` | refused |
| `goprint.go` | refused |
| `heapsampling.go` | refused |
| `helloworld.go` | pass |
| `if.go` | pass |
| `indirect.go` | pass |
| `init1.go` | refused |
| `initcomma.go` | pass |
| `initialize.go` | refused |
| `inline_literal.go` | refused |
| `int_lit.go` | pass |
| `intcvt.go` | pass |
| `iota.go` | pass |
| `linkmain_run.go` | refused |
| `linkobj.go` | refused |
| `linkx_run.go` | refused |
| `literal.go` | pass |
| `literal2.go` | refused |
| `makeslice.go` | refused |
| `mallocfin.go` | refused |
| `map.go` | refused |
| `mapclear.go` | pass |
| `maplinear.go` | refused |
| `method.go` | refused |
| `method3.go` | refused |
| `method5.go` | refused |
| `method7.go` | refused |
| `named.go` | refused |
| `newexpr.go` | pass |
| `nil.go` | refused |
| `nilptr.go` | refused |
| `nilptr2.go` | refused |
| `nilptr_aix.go` | refused |
| `noinit.go` | refused |
| `nosplit.go` | refused |
| `peano.go` | refused |
| `print.go` | refused |
| `printbig.go` | pass |
| `range.go` | refused |
| `range3.go` | pass |
| `range4.go` | refused |
| `recover.go` | refused |
| `recover1.go` | refused |
| `recover2.go` | refused |
| `recover3.go` | refused |
| `recover4.go` | refused |
| `reflectmethod1.go` | refused |
| `reflectmethod2.go` | refused |
| `reflectmethod3.go` | refused |
| `reflectmethod4.go` | refused |
| `reflectmethod5.go` | refused |
| `reflectmethod6.go` | refused |
| `reflectmethod7.go` | refused |
| `rename.go` | refused |
| `reorder.go` | refused |
| `reorder2.go` | refused |
| `shift3.go` | refused |
| `sigchld.go` | refused |
| `simassign.go` | pass |
| `sizeof.go` | refused |
| `slicecap.go` | refused |
| `stack.go` | refused |
| `stackobj.go` | refused |
| `stackobj2.go` | refused |
| `stackobj3.go` | refused |
| `strcopy.go` | refused |
| `string_lit.go` | pass |
| `stringrange.go` | pass |
| `struct0.go` | refused |
| `switch.go` | refused |
| `tinyfin.go` | refused |
| `turing.go` | pass |
| `typeswitch.go` | refused |
| `typeswitch1.go` | pass |
| `uintptrescapes3.go` | refused |
| `unsafe_slice_data.go` | refused |
| `unsafe_string.go` | refused |
| `unsafe_string_data.go` | refused |
| `unsafebuiltins.go` | refused |
| `utf.go` | pass |
| `varinit.go` | pass |
| `winbatch.go` | refused |
| `zerodivide.go` | refused |
| `zerosize.go` | pass |
