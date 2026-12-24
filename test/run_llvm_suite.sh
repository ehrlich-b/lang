#!/bin/bash
# Test the LLVM backend on the test suite
# Use lazy ORC when available to avoid eagerly compiling unused library code.

set -o pipefail

REPO_ROOT=$(pwd)

# Cross-platform setup
case "$(uname -s)" in
    Darwin)
        # macOS - find Homebrew LLVM
        if [ -d "/opt/homebrew/opt/llvm/bin" ]; then
            export PATH="/opt/homebrew/opt/llvm/bin:$PATH"
        elif [ -d "/usr/local/opt/llvm/bin" ]; then
            export PATH="/usr/local/opt/llvm/bin:$PATH"
        fi
        export LANGOS=${LANGOS:-macos}
        # Generate OS layer for macOS
        echo 'include "std/os/libc_macos.lang"' > std/os.lang
        ;;
    *)
        export LANGOS=${LANGOS:-linux}
        # LLVM uses libc, including printf for std/core.lang's print_f64.
        echo 'include "std/os/libc.lang"' > std/os.lang
        ;;
esac

# Use COMPILER from environment, or default to ./out/lang
export COMPILER=${COMPILER:-./out/lang}

source "$(dirname "${BASH_SOURCE[0]}")/suite_workers.sh"

# Limit a program to SECS of its own CPU time, so a loaded host cannot fail a
# program that only waited for a turn. A program that blocks instead of running
# is still stopped, after SUITE_WALL_FACTOR times as long. Either way: status 124.
do_timeout() {
    local secs=$1 wall=() status; shift
    if command -v timeout &>/dev/null; then
        wall=(timeout "$((secs * ${SUITE_WALL_FACTOR:-12}))")
    elif command -v gtimeout &>/dev/null; then
        wall=(gtimeout "$((secs * ${SUITE_WALL_FACTOR:-12}))")
    fi
    (ulimit -S -t "$secs"; exec "${wall[@]}" "$@")
    status=$?
    # 128 + SIGXCPU, which is 24 on both Linux and macOS.
    if [ "$status" = 152 ]; then return 124; fi
    return "$status"
}
export -f do_timeout

# Drain help output before matching: grep -q can SIGPIPE lli under pipefail.
# Lazy ORC keeps JIT startup for large parser fixtures within the same timeout.
LLI_JIT_FLAG=""
LLI_HELP=$(lli --help 2>&1)
if [[ "$LLI_HELP" == *'=orc-lazy'* ]]; then
    LLI_JIT_FLAG="--jit-kind=orc-lazy"
elif [[ "$LLI_HELP" == *'--jit-kind='* ]]; then
    LLI_JIT_FLAG="--jit-kind=orc"
fi
unset LLI_HELP
export LLI_JIT_FLAG

# Run a single test - called by xargs
run_one_test() {
    local f=$1 markers=$2 expected=$3 diagnostic=$4
    export LANG_SUITE_WORKER=1 JOBS=1
    local name=$(basename "$f" .lang)
    local tmpdir=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")

    # Check for //ignore marker
    if [[ "$markers" == *i* ]]; then
        echo "SKIP $name (ignored)"
        rm -rf "$tmpdir"
        return 0
    fi

    # Check for platform-specific markers
    if [[ "$markers" == *l* ]]; then
        if [ "$LANGOS" != "linux" ]; then
            echo "SKIP $name (linux only)"
            rm -rf "$tmpdir"
            return 0
        fi
    fi
    if [[ "$markers" == *m* ]]; then
        if [ "$LANGOS" != "macos" ]; then
            echo "SKIP $name (macos only)"
            rm -rf "$tmpdir"
            return 0
        fi
    fi

    # Negative fixtures are passes only when compilation rejects with the
    # specified diagnostic; they do not increase the skip inventory.
    if [[ "$markers" == *r* ]]; then
        if LANGBE=llvm LANG_CACHE="$tmpdir/.lang-cache" $COMPILER "$f" -o "$tmpdir/rejected.ll" >"$tmpdir/rejected.out" 2>&1; then
            echo "FAIL $name (accepted invalid representation)"; rm -rf "$tmpdir"; return 1
        fi
        if grep -Fq "$diagnostic" "$tmpdir/rejected.out"; then
            echo "PASS $name (rejected unsupported representation)"; rm -rf "$tmpdir"; return 0
        fi
        cat "$tmpdir/rejected.out"
        echo "FAIL $name (wrong rejection)"; rm -rf "$tmpdir"; return 1
    fi

    local outll="$tmpdir/test.ll"
    local outbin="$tmpdir/test"

    # Compile to LLVM IR (use per-test cache dir to avoid parallel races)
    if LANG_CACHE="$tmpdir/.lang-cache" LANGBE=llvm $COMPILER "$f" -o "$outll" >/dev/null 2>&1; then
        # Use clang for tests marked //clang, lli for the rest.
        if [[ "$markers" == *c* ]]; then
            clang -O0 "$outll" -o "$outbin" 2>/dev/null
            "$outbin" >/dev/null 2>&1
            result=$?
        else
            do_timeout 10 lli $LLI_JIT_FLAG "$outll" >/dev/null 2>&1
            result=$?
        fi
        rm -rf "$tmpdir"
        if [ "$result" = "$expected" ]; then
            echo "PASS $name"
            return 0
        else
            echo "FAIL $name (expected $expected, got $result)"
            return 1
        fi
    else
        rm -rf "$tmpdir"
        echo "FAIL $name (compile error)"
        return 1
    fi
}
export -f run_one_test

# Check for sequential mode
if [ "$SEQUENTIAL" = "1" ]; then
    JOBS=1
fi

# Run tests
results_file=$(mktemp "${TMPDIR:-/tmp}/lang-results.XXXXXX")

# Paths select a suite fragment; the default still includes every e2e guard.
manifest_file=$(mktemp "${TMPDIR:-/tmp}/lang-manifest.XXXXXX")
trap 'rm -f "$manifest_file" "$results_file"' EXIT
if ! python3 test/suite_manifest.py "$@" > "$manifest_file"; then
    exit 1
fi
if [ "$JOBS" -gt 1 ]; then
    xargs -0 -n4 -P"$JOBS" bash -c 'run_one_test "$@"' _ < "$manifest_file" > "$results_file" 2>&1
    worker_status=$?
else
    worker_status=0
    while IFS= read -r -d '' f && IFS= read -r -d '' markers &&
          IFS= read -r -d '' expected && IFS= read -r -d '' diagnostic; do
        run_one_test "$f" "$markers" "$expected" "$diagnostic" || worker_status=1
    done < "$manifest_file" > "$results_file" 2>&1
fi

if [ "$#" -eq 0 ]; then
# Reader e2e guards (the crown jewel): build AND run readers whose bodies use
# #parser{}. This nested path (compile_reader_to_executable embedding #parser{}
# output) silently rotted once, and no test/suite/ test covers it -- the others
# build readers via lang()/ast_*, never #parser{} inside a reader.
reader_e2e() {
    local name=$1; local file=$2
    local expected=${3:-0}
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER "$file" -o "$tmp/r.ll" >/dev/null 2>&1; then
        do_timeout 30 lli $LLI_JIT_FLAG "$tmp/r.ll" >/dev/null 2>&1
        local result=$?
    else
        local result=compile_error
    fi
    if [ "$result" = "$expected" ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected $expected, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_e2e reader_tiny_e2e     example/tiny/test_tiny.lang 42
reader_e2e reader_calc_e2e     example/calc/test_calc.lang 20
reader_e2e reader_minilisp_e2e example/minilisp/test_defun.lang
reader_e2e reader_c_e2e         example/c/test_c.lang
reader_e2e reader_forth_e2e     example/forth/test_forth.lang
reader_e2e reader_minipy_e2e    example/minipy/test_minipy.lang

# The order regression also guards wrapper scope: later dependencies belong in
# the reader executable, unrelated host functions do not.
reader_order_wrapper_e2e() {
    local name=reader_order_wrapper_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local ok=1
    LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER \
        test/suite/276_reader_declaration_order.lang -o "$tmp/order.ll" \
        >/dev/null 2>&1 || ok=0
    local wrapper="$tmp/.lang-cache/readers/late_order.lang"
    test -f "$wrapper" || ok=0
    grep -Fq "func late_order_emit" "$wrapper" || ok=0
    if grep -Fq "func unrelated_host_helper" "$wrapper"; then ok=0; fi
    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_order_wrapper_e2e

# A build that reports an error must FAIL. It used not to: cg_had_error was set
# in fifteen places and read in none, so the compiler printed the diagnostic,
# wrote its output and exited 0. The reader path is the one that made this
# visible, so that is what this guards.
compile_must_fail() {
    local name=$1
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    cat > "$tmp/bad.lang" <<'BADEOF'
include "std/core.lang"
include "example/minipy/minipy.lang"
#minipy{
def missing_colon(n)
    return n
}
func main() i64 { return 0; }
BADEOF
    if LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER "$tmp/bad.lang" -o "$tmp/bad.ll" >/dev/null 2>&1; then
        echo "FAIL $name" >> "$results_file"
    else
        echo "PASS $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
compile_must_fail compile_error_is_fatal

# Syntax errors above already fail at the parser. These inputs parse, then each
# reader rejects its own unsupported form at an exact custom-source location.
reader_error_location_e2e() {
    local reader=$1
    local expected=$2
    local name=reader_${reader}_error_location_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local ok=1
    LANG_CACHE="$tmp/cache" LANGBE=llvm $COMPILER read \
        "example/$reader/$reader.lang" "test/reader_error_$reader.$reader" \
        >"$tmp/bad.ast" 2>"$tmp/bad.err" && ok=0
    test ! -s "$tmp/bad.ast" || ok=0
    grep -Fxq "$expected" "$tmp/bad.err" || ok=0
    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
        cat "$tmp/bad.err" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_error_location_e2e c "test/reader_error_c.c:3:10: '++' has no value here; use it as a statement of its own"
reader_error_location_e2e flow "test/reader_error_flow.flow:2:12: this expression is not in the flow subset"
reader_error_location_e2e forth "test/reader_error_forth.forth:2:5: stack underflow"
reader_error_location_e2e minilisp "test/reader_error_minilisp.minilisp:2:5: a call's head must be a symbol, an operator, or a list '2'"
reader_error_location_e2e minipy "test/reader_error_minipy.minipy:2:26: range's step must be an integer literal"

reader_unicode_locations_e2e() {
    local log=$(mktemp "${TMPDIR:-/tmp}/lang-results.XXXXXX")
    if node test/reader_locations.js >"$log" 2>&1; then
        echo "PASS reader_unicode_locations_e2e" >> "$results_file"
    else
        echo "FAIL reader_unicode_locations_e2e" >> "$results_file"
        cat "$log" >> "$results_file"
    fi
}
reader_unicode_locations_e2e

reader_diagnostic_bytes_e2e() {
    local log=$(mktemp "${TMPDIR:-/tmp}/lang-results.XXXXXX")
    if node test/reader_diagnostic_bytes.js >"$log" 2>&1; then
        echo "PASS reader_diagnostic_bytes_e2e" >> "$results_file"
    else
        echo "FAIL reader_diagnostic_bytes_e2e" >> "$results_file"
        cat "$log" >> "$results_file"
    fi
}
reader_diagnostic_bytes_e2e

# Reader authoring errors must be ordinary compiler failures: one diagnostic,
# a nonzero status, and no stale or partial output that looks usable.
reader_authoring_failures_e2e() {
    local name=reader_authoring_failures_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local ok=1

    cat > "$tmp/malformed.lang" <<'MALFORMED'
include "std/ast.lang"
reader malformed(text *u8) *u8 {
    var value *u8 = ast_number("42")
    return value;
}
MALFORMED
    LANG_CACHE="$tmp/cache-malformed" LANGBE=llvm $COMPILER \
        "$tmp/malformed.lang" -o "$tmp/malformed.ll" >"$tmp/malformed.out" 2>&1 && ok=0
    test ! -e "$tmp/malformed.ll" || ok=0
    grep -Fq "$tmp/malformed.lang:" "$tmp/malformed.out" || ok=0
    grep -Fq "expected ';'" "$tmp/malformed.out" || ok=0

    cat > "$tmp/unknown-builder.lang" <<'UNKNOWNBUILDER'
include "std/ast.lang"
reader unknown_builder(text *u8) *u8 {
    return ast_builder_that_does_not_exist(text);
}
UNKNOWNBUILDER
    LANG_CACHE="$tmp/cache-builder" LANGBE=llvm $COMPILER \
        "$tmp/unknown-builder.lang" -o "$tmp/unknown-builder.ll" \
        >"$tmp/unknown-builder.out" 2>&1 && ok=0
    test ! -e "$tmp/unknown-builder.ll" || ok=0
    grep -Fq "$tmp/unknown-builder.lang:" "$tmp/unknown-builder.out" || ok=0
    grep -Fq "undefined function 'ast_builder_that_does_not_exist'" \
        "$tmp/unknown-builder.out" || ok=0

    cat > "$tmp/bad-ast-reader.lang" <<'BADASTREADER'
include "std/ast.lang"
reader badast(text *u8) *u8 {
    var body *u8 = ast_block1(ast_return(ast_call0("missing_from_reader_ast")));
    return ast_program1(ast_func("main", ast_vec(), ast_type_i64(), body));
}
BADASTREADER
    printf 'anything\n' > "$tmp/program.badast"
    LANG_CACHE="$tmp/cache-bad-ast" LANGBE=llvm $COMPILER \
        "$tmp/bad-ast-reader.lang" "$tmp/program.badast" -o "$tmp/bad-ast.ll" \
        >"$tmp/bad-ast.out" 2>&1 && ok=0
    test ! -e "$tmp/bad-ast.ll" || ok=0
    grep -Fq "$tmp/program.badast:1:1: error: undefined function 'missing_from_reader_ast'" \
        "$tmp/bad-ast.out" || ok=0

    LANG_CACHE="$tmp/cache-compiler" LANGBE=llvm $COMPILER -c not_a_reader \
        example/tiny/tiny.lang -o "$tmp/not-a-reader.ll" \
        >"$tmp/not-a-reader.out" 2>&1 && ok=0
    test ! -e "$tmp/not-a-reader.ll" || ok=0
    grep -Fq "undefined function 'not_a_reader'" "$tmp/not-a-reader.out" || ok=0

    printf 'nope 42\n' > "$tmp/bad.tiny"
    LANG_CACHE="$tmp/cache-input" LANGBE=llvm $COMPILER \
        example/tiny/tiny.lang "$tmp/bad.tiny" -o "$tmp/bad-reader.ll" \
        >"$tmp/bad-reader.out" 2>&1 && ok=0
    test ! -e "$tmp/bad-reader.ll" || ok=0
    test "$(grep -Fc 'tiny:1:1: expected answer' "$tmp/bad-reader.out")" = 1 || ok=0

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_authoring_failures_e2e

# `.field` on an expression with no struct type used to emit an unchecked load
# and die at run time with no message and no location. It is one keystroke away
# in any reader - every one of them threads parse nodes through vectors - so it
# has to be a located compile error on every path that can spell it.
field_access_diagnostics_e2e() {
    local name=field_access_diagnostics_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local ok=1

    field_must_fail() {
        local case=$1
        local want=$2
        LANG_CACHE="$tmp/cache-$case" LANGBE=llvm $COMPILER \
            "$tmp/$case.lang" -o "$tmp/$case.ll" >"$tmp/$case.out" 2>&1 && ok=0
        test ! -e "$tmp/$case.ll" || ok=0
        grep -Fq "$want" "$tmp/$case.out" || ok=0
    }

    # Reading a field of a call result: the shape that crashed.
    cat > "$tmp/read.lang" <<'FIELDREAD'
include "std/core.lang"
struct Item { name *u8; }
func main() i64 {
    var v *u8 = vec_new(4);
    if streq(vec_get(v, 0).name, "x") { return 1; }
    return 0;
}
FIELDREAD
    field_must_fail read "read.lang:5:28: error: cannot access field 'name' of type i64"
    grep -Fq "note: only a struct, or a pointer to one, has fields" "$tmp/read.out" || ok=0
    grep -Fq "var it *Item = <expr>;  then  it.name" "$tmp/read.out" || ok=0

    # Assigning through one used to store nothing at all, just as silently.
    cat > "$tmp/write.lang" <<'FIELDWRITE'
include "std/core.lang"
struct Item { name *u8; }
func main() i64 {
    var v *u8 = vec_new(4);
    vec_get(v, 0).name = "x";
    return 0;
}
FIELDWRITE
    field_must_fail write "write.lang:5:19: error: cannot access field 'name' of type i64"

    # And taking its address produced no address.
    cat > "$tmp/addr.lang" <<'FIELDADDR'
include "std/core.lang"
struct Item { name *u8; }
func main() i64 {
    var v *u8 = vec_new(4);
    var slot **u8 = &vec_get(v, 0).name;
    return 0;
}
FIELDADDR
    field_must_fail addr "addr.lang:5:36: error: cannot access field 'name' of type i64"

    # A real struct with the field misspelled names the struct, not the type.
    cat > "$tmp/misspelled.lang" <<'FIELDMISSPELLED'
struct Item { name *u8; }
func head(it *Item) *u8 { return it.nmae; }
func main() i64 { return 0; }
FIELDMISSPELLED
    field_must_fail misspelled "struct 'Item' has no field 'nmae'"

    # The type is named even when it is a pointer to a non-struct.
    cat > "$tmp/pointer.lang" <<'FIELDPOINTER'
struct Item { name *u8; }
func main() i64 {
    var raw *u8 = 0;
    if raw.name != 0 { return 1; }
    return 0;
}
FIELDPOINTER
    field_must_fail pointer "cannot access field 'name' of type *u8"

    # The rejection must stay narrow: every legal shape still compiles and runs.
    LANG_CACHE="$tmp/cache-legal" LANGBE=llvm $COMPILER \
        test/suite/282_field_access_typed.lang -o "$tmp/legal.ll" \
        >"$tmp/legal.out" 2>&1 || ok=0
    if [ -e "$tmp/legal.ll" ]; then
        do_timeout 5 lli "$tmp/legal.ll" >/dev/null 2>&1 || ok=0
    else
        ok=0
    fi

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
field_access_diagnostics_e2e

# The argument count went unchecked on the native path: a missing argument read
# whatever the register held, an extra one was dropped. Direct wasm always
# refused, because a mismatched call will not validate - the same asymmetry that
# hid the reader-generated return-type bug.
call_arity_diagnostics_e2e() {
    local name=call_arity_diagnostics_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local ok=1

    arity_must_fail() {
        local case=$1
        local want=$2
        LANG_CACHE="$tmp/cache-$case" LANGBE=llvm $COMPILER \
            "$tmp/$case.lang" -o "$tmp/$case.ll" >"$tmp/$case.out" 2>&1 && ok=0
        test ! -e "$tmp/$case.ll" || ok=0
        grep -Fq "$want" "$tmp/$case.out" || ok=0
    }

    cat > "$tmp/few.lang" <<'ARITYFEW'
func two(a i64, b i64) i64 { return a + b; }
func main() i64 { return two(1); }
ARITYFEW
    arity_must_fail few "error: function 'two' takes 2 arguments, called with 1"

    cat > "$tmp/many.lang" <<'ARITYMANY'
func one(a i64) i64 { return a; }
func main() i64 { return one(1, 2, 3); }
ARITYMANY
    arity_must_fail many "error: function 'one' takes 1 argument, called with 3"

    cat > "$tmp/none.lang" <<'ARITYNONE'
func two(a i64, b i64) i64 { return a + b; }
func main() i64 { return two(); }
ARITYNONE
    arity_must_fail none "error: function 'two' takes 2 arguments, called with 0"

    # A stdlib call is a declaration like any other; this is the shape that cost
    # real time before the check existed.
    cat > "$tmp/stdlib.lang" <<'ARITYSTDLIB'
include "std/core.lang"
func main() i64 { var v *u8 = vec_new(); return 0; }
ARITYSTDLIB
    arity_must_fail stdlib "error: function 'vec_new' takes 1 argument, called with 0"

    # The direct wasm backend has always refused these; it must now say the same
    # thing rather than calling the function unknown.
    LANG_CACHE="$tmp/cache-wasm" LANGBE=wasm $COMPILER \
        "$tmp/few.lang" -o "$tmp/few.wasm" >"$tmp/few-wasm.out" 2>&1 && ok=0
    grep -Fq "error: function 'two' takes 2 arguments, called with 1" \
        "$tmp/few-wasm.out" || ok=0

    # And the legal shapes still compile and run.
    LANG_CACHE="$tmp/cache-legal" LANGBE=llvm $COMPILER \
        test/suite/283_call_arity.lang -o "$tmp/legal.ll" >"$tmp/legal.out" 2>&1 || ok=0
    if [ -e "$tmp/legal.ll" ]; then
        do_timeout 5 lli "$tmp/legal.ll" >/dev/null 2>&1 || ok=0
    else
        ok=0
    fi

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
call_arity_diagnostics_e2e

# The call boundary owns its diagnostic even inside another call or after a
# successful sibling. Exercise reader spans and saved/minted artifacts too.
call_locations_e2e() {
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if COMPILER="$COMPILER" ./test/call_locations_e2e.sh >"$tmp/result" 2>&1; then
        echo "PASS call_locations_e2e" >> "$results_file"
    else
        cat "$tmp/result" >&2
        echo "FAIL call_locations_e2e" >> "$results_file"
    fi
    rm -rf "$tmp"
}
call_locations_e2e

llvm_bindings_growth_e2e() {
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if COMPILER="$COMPILER" ./test/llvm_bindings_growth_e2e.sh >"$tmp/result" 2>&1; then
        echo "PASS llvm_bindings_growth_e2e" >> "$results_file"
    else
        cat "$tmp/result" >&2
        echo "FAIL llvm_bindings_growth_e2e" >> "$results_file"
    fi
    rm -rf "$tmp"
}
llvm_bindings_growth_e2e

# A reader that reports an error must not also produce a program. minipy has
# been guarded since it was the one that surfaced `cg_had_error`; forth and
# minilisp were still printing a complaint and building anyway.
reader_errors_are_fatal_e2e() {
    local name=reader_errors_are_fatal_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local ok=1

    reader_must_fail() {
        local case=$1
        local want=$2
        LANG_CACHE="$tmp/cache-$case" LANGBE=llvm $COMPILER \
            "$tmp/$case.lang" -o "$tmp/$case.ll" >"$tmp/$case.out" 2>&1 && ok=0
        test ! -e "$tmp/$case.ll" || ok=0
        grep -Fq "$want" "$tmp/$case.out" || ok=0
    }

    # `+` with nothing on the stack used to print four underflows and build.
    cat > "$tmp/forth.lang" <<'FORTHBAD'
include "example/forth/forth.lang"
#forth{
: bad ( -- n ) + ;
}
func main() i64 { return bad(); }
FORTHBAD
    reader_must_fail forth "$tmp/forth.lang:3:16: stack underflow"

    # A word that is never declared cannot be called.
    cat > "$tmp/forthword.lang" <<'FORTHWORD'
include "example/forth/forth.lang"
#forth{
: bad ( n -- n ) nosuchword ;
}
func main() i64 { return bad(1); }
FORTHWORD
    reader_must_fail forthword "$tmp/forthword.lang:3:18: undefined word"

    # A list headed by a number is not a call; it used to become nil silently.
    cat > "$tmp/lisp.lang" <<'LISPBAD'
include "example/minilisp/minilisp.lang"
include "example/minilisp/lisp_runtime.lang"
#minilisp{
(defun bad () (+ 1 (2 3)))
}
func main() i64 { return 0; }
LISPBAD
    reader_must_fail lisp "$tmp/lisp.lang:4:21: a call's head must be a symbol"

    # The readers still build what they always did.
    for good in example/forth/test_forth.lang example/minilisp/test_minilisp.lang; do
        LANG_CACHE="$tmp/cache-good" LANGBE=llvm $COMPILER "$good" \
            -o "$tmp/good.ll" >/dev/null 2>&1 || ok=0
        rm -f "$tmp/good.ll"
    done

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_errors_are_fatal_e2e

# Prefix and assignment operators live in the shared precedence table now, so
# the positions an operator may NOT appear in are the table's to refuse - one
# message, from one place, for every reader that declares the operator.
reader_operator_positions_e2e() {
    local name=reader_operator_positions_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local ok=1

    position_must_fail() {
        local case=$1
        local want=$2
        LANG_CACHE="$tmp/cache-$case" LANGBE=llvm $COMPILER \
            "$tmp/$case.lang" -o "$tmp/$case.ll" >"$tmp/$case.out" 2>&1 && ok=0
        test ! -e "$tmp/$case.ll" || ok=0
        grep -Fq "$want" "$tmp/$case.out" || ok=0
    }

    # `x = i++` used to compile as `x = i`: the ++ had no right operand, so the
    # flat walk dropped it and honoured the side effect nowhere.
    cat > "$tmp/cincdec.lang" <<'CINCDEC'
include "example/c/c.lang"
#c{
    int bad(int n) { int x; x = n++; return x; }
}
func main() i64 { return 0; }
CINCDEC
    position_must_fail cincdec "$tmp/cincdec.lang:3:34: '++' has no value here"

    # Assignment is a statement in the shared AST; there is no assignment
    # expression to lower `f(a = b)` to.
    cat > "$tmp/cassignexpr.lang" <<'CASSIGNEXPR'
include "example/c/c.lang"
#c{
    int id(int n) { return n; }
    int bad(int n) { int a; return id(a = n); }
}
func main() i64 { return 0; }
CASSIGNEXPR
    position_must_fail cassignexpr "assignment operator '=' is not an expression"

    # ... which is also what makes `a = b = c` an error rather than a tree the
    # backend cannot emit.
    cat > "$tmp/cchain.lang" <<'CCHAIN'
include "example/c/c.lang"
#c{
    int bad(int n) { int a; int b; a = b = n; return a; }
}
func main() i64 { return 0; }
CCHAIN
    position_must_fail cchain "assignment operator '=' is not an expression"

    # Python's `not` binds looser than a comparison, so it cannot be one's
    # right operand: `a == not b` is a mistake, not an expression.
    cat > "$tmp/pynot.lang" <<'PYNOT'
include "example/minipy/minipy.lang"
#minipy{
def bad(a, b):
    return a == not b
}
func main() i64 { return 0; }
PYNOT
    position_must_fail pynot "binds too loosely"

    # A chained comparison still means something else in Python than what a
    # left-folded climb would build.
    cat > "$tmp/pychain.lang" <<'PYCHAIN'
include "example/minipy/minipy.lang"
#minipy{
def bad(a, b, c):
    return a < b < c
}
func main() i64 { return 0; }
PYCHAIN
    position_must_fail pychain "chained comparison"

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_operator_positions_e2e

# A reader says how its language spells a comment; the shared scanner does the
# skipping. Before this, a reader had to rewrite its own source text first -
# which minipy could only do length-preservingly, because its byte offsets ARE
# its block structure.
reader_comment_syntax_e2e() {
    local name=reader_comment_syntax_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local ok=1

    # Python's `#`, with `//` still floor division and `#` inside a string still
    # a character.
    cat > "$tmp/py.lang" <<'PYCOMMENT'
include "std/core.lang"
include "example/minipy/minipy.lang"
#minipy{
# a whole-line comment
def half(n):        # and a trailing one
    return n // 2   # `//` is division here, not the start of a comment
}
func main() i64 { return half(85); }
PYCOMMENT
    LANG_CACHE="$tmp/cache-py" LANGBE=llvm $COMPILER "$tmp/py.lang" -o "$tmp/py.ll" \
        >/dev/null 2>&1 || ok=0
    lli "$tmp/py.ll" >/dev/null 2>&1
    test $? = 42 || ok=0

    # Lisp's `;`, which minilisp simply did not have.
    cat > "$tmp/lisp.lang" <<'LISPCOMMENT'
include "std/core.lang"
include "example/minilisp/lisp_runtime.lang"
include "example/minilisp/minilisp.lang"
func main() i64 {
    return lisp_to_int(#minilisp{
        ; a comment, at last
        (+ 40 2)   ; and a trailing one
    });
}
LISPCOMMENT
    LANG_CACHE="$tmp/cache-lisp" LANGBE=llvm $COMPILER "$tmp/lisp.lang" -o "$tmp/lisp.ll" \
        >/dev/null 2>&1 || ok=0
    lli "$tmp/lisp.ll" >/dev/null 2>&1
    test $? = 42 || ok=0

    # Forth's `\`. Its `( ... )` stays a pre-pass: there the parentheses are
    # grammar, because the stack effect wears the same ones.
    cat > "$tmp/forth.lang" <<'FORTHCOMMENT'
include "std/core.lang"
include "example/forth/forth.lang"
#forth{
    \ a line comment: this one is skipped by the scanner
    : answer ( -- n ) 6 7 * ;   \ and this one
}
func main() i64 { return answer(); }
FORTHCOMMENT
    LANG_CACHE="$tmp/cache-forth" LANGBE=llvm $COMPILER "$tmp/forth.lang" -o "$tmp/forth.ll" \
        >/dev/null 2>&1 || ok=0
    lli "$tmp/forth.ll" >/dev/null 2>&1
    test $? = 42 || ok=0

    # Nothing rewrites the source any more, so a location past two comment lines
    # is the location a reader of the file would point at.
    cat > "$tmp/span.lang" <<'SPANCOMMENT'
include "example/minipy/minipy.lang"
#minipy{
# a comment line that used to be blanked out to keep byte offsets valid
# and another
def bad(a, b, c):
    return a < b < c
}
func main() i64 { return 0; }
SPANCOMMENT
    LANG_CACHE="$tmp/cache-span" LANGBE=llvm $COMPILER "$tmp/span.lang" \
        -o "$tmp/span.ll" >"$tmp/span.out" 2>&1 && ok=0
    grep -Fq "$tmp/span.lang:6:18: chained comparison" "$tmp/span.out" || ok=0

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_comment_syntax_e2e

negative_compile_e2e() {
    local name=$1; local file=$2
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER "$file" \
           -o "$tmp/bad.ll" >/dev/null 2>&1; then
        echo "FAIL $name (compiler accepted invalid source)" >> "$results_file"
    else
        echo "PASS $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
negative_compile_e2e negative_undefined_identifier test/negative/undefined_identifier.lang
negative_compile_e2e negative_missing_return       test/negative/missing_return.lang
negative_compile_e2e negative_capturing_lambda_fn test/negative/capturing_lambda_as_fn.lang
negative_compile_e2e negative_break_outside_loop  test/negative/break_outside_loop.lang
negative_compile_e2e negative_continue_outside_loop test/negative/continue_outside_loop.lang

# Exercise native linking and execution for readers that generate effects.
reader_e2e_clang() {
    local name=$1; local file=$2
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER "$file" -o "$tmp/r.ll" >/dev/null 2>&1 \
       && clang -O0 "$tmp/r.ll" -o "$tmp/r" 2>/dev/null \
       && do_timeout 10 "$tmp/r" >/dev/null 2>&1; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_e2e_clang reader_flow_e2e     example/flow/test_flow.lang
reader_e2e_clang reader_polyglot_e2e example/polyglot.lang

# A new reader should begin with one discoverable, safe command. Prove that its
# two files compile and run, and that every refusal preserves the old files
# without leaving the other half of a scaffold behind.
reader_scaffold_e2e() {
    local name=reader_scaffold_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local compiler_path=$COMPILER
    case "$compiler_path" in
        /*) ;;
        ./*) compiler_path="$REPO_ROOT/${compiler_path#./}" ;;
        *) compiler_path="$REPO_ROOT/$compiler_path" ;;
    esac
    local ok=1

    (cd "$tmp" && LANG_ROOT="$REPO_ROOT" \
        "$compiler_path" new reader demo >created.out 2>&1) || ok=0
    test -f "$tmp/demo.lang" && test -f "$tmp/answer.demo" || ok=0
    grep -Fq 'Run: lang run demo.lang answer.demo' "$tmp/created.out" || ok=0
    cp "$tmp/demo.lang" "$tmp/demo.before"
    cp "$tmp/answer.demo" "$tmp/answer.before"

    (cd "$tmp" && ! LANG_ROOT="$REPO_ROOT" \
        "$compiler_path" new reader demo >again.out 2>&1) || ok=0
    grep -Fq 'refusing to overwrite demo.lang' "$tmp/again.out" || ok=0
    cmp -s "$tmp/demo.before" "$tmp/demo.lang" || ok=0
    cmp -s "$tmp/answer.before" "$tmp/answer.demo" || ok=0

    printf 'keep me\n' >"$tmp/answer.blocked"
    (cd "$tmp" && ! LANG_ROOT="$REPO_ROOT" \
        "$compiler_path" new reader blocked >blocked.out 2>&1) || ok=0
    test ! -e "$tmp/blocked.lang" || ok=0
    grep -Fxq 'keep me' "$tmp/answer.blocked" || ok=0

    printf 'keep me too\n' >"$tmp/taken.lang"
    (cd "$tmp" && ! LANG_ROOT="$REPO_ROOT" \
        "$compiler_path" new reader taken >taken.out 2>&1) || ok=0
    test ! -e "$tmp/answer.taken" || ok=0
    grep -Fxq 'keep me too' "$tmp/taken.lang" || ok=0

    (cd "$tmp" && ! LANG_ROOT="$REPO_ROOT" \
        "$compiler_path" new reader bad-name >invalid.out 2>&1) || ok=0
    (cd "$tmp" && ! LANG_ROOT="$REPO_ROOT" \
        "$compiler_path" new reader reader >keyword.out 2>&1) || ok=0
    test ! -e "$tmp/bad-name.lang" && test ! -e "$tmp/reader.lang" || ok=0
    (cd "$tmp" && ! LANG_ROOT="$tmp/missing" \
        "$compiler_path" new reader orphan >toolkit.out 2>&1) || ok=0
    grep -Fq 'reader toolkit not found' "$tmp/toolkit.out" || ok=0
    test ! -e "$tmp/orphan.lang" && test ! -e "$tmp/answer.orphan" || ok=0
    "$compiler_path" help new >"$tmp/help.out" 2>&1 || ok=0
    grep -Fq 'lang new reader <name>' "$tmp/help.out" || ok=0

    if [ "$ok" = 1 ]; then
        (cd "$tmp" && LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
            "$compiler_path" run demo.lang answer.demo >/dev/null 2>&1)
        local result=$?
    else
        local result=compile_error
    fi
    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_scaffold_e2e

# Exercise the shipped reader, copyable guides, browser bundle, and CLI starter
# against the same full-input contract, including AST output on failure.
if python3 test/reader_tutorial_contract.py; then
    echo "PASS reader_tutorial_contract" >> "$results_file"
else
    echo "FAIL reader_tutorial_contract" >> "$results_file"
fi

# Native authors can stop at the reader boundary, inspect/save its AST, and
# feed that exact artifact back into the kernel without changing semantics.
reader_read_e2e() {
    local name=reader_read_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local compiler_path=$COMPILER
    case "$compiler_path" in
        /*) ;;
        ./*) compiler_path="$REPO_ROOT/${compiler_path#./}" ;;
        *) compiler_path="$REPO_ROOT/$compiler_path" ;;
    esac
    local ok=1

    (cd "$tmp" && LANG_ROOT="$REPO_ROOT" \
        "$compiler_path" new reader demo >/dev/null 2>&1) || ok=0
    (cd "$tmp" && LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read demo.lang answer.demo -o answer.ast >read.out 2>read.err) || ok=0
    grep -Fq 'Wrote answer.ast' "$tmp/read.out" || ok=0
    grep -Fq '(span 7 9 (number 42))' "$tmp/answer.ast" || ok=0
    (cd "$tmp" && LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read demo.lang answer.demo >answer.stdout.ast 2>stdout.err) || ok=0
    cmp -s "$tmp/answer.ast" "$tmp/answer.stdout.ast" || ok=0
    grep -Fq $'(program\n  (func ' "$tmp/answer.ast" || ok=0

    (cd "$tmp" && LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read demo.lang answer.demo --compact \
        -o answer.compact.ast >compact.out 2>compact.err) || ok=0
    grep -Fq '(program (func main ' "$tmp/answer.compact.ast" || ok=0
    [ "$(wc -l < "$tmp/answer.compact.ast")" -eq 0 ] || ok=0
    node "$REPO_ROOT/test/format_ast_e2e.js" "$tmp/answer.compact.ast" \
        >"$tmp/answer.browser.ast" 2>"$tmp/browser.err" || ok=0
    cmp -s "$tmp/answer.ast" "$tmp/answer.browser.ast" || ok=0

    cat >"$tmp/passthrough.lang" <<'PASSTHROUGH'
reader passthrough(text *u8) *u8 { return text; }
PASSTHROUGH
    cat >"$tmp/quoted.passthrough" <<'QUOTED_AST'
/* formatting trivia */
( program (func main () (type_base i64) (block
  (expr_stmt (string "paren ) quote: \" slash: \\ newline: \n snowman: ☃"))
  (return (span 0 2 (number 42))))))
QUOTED_AST
    (cd "$tmp" && LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read passthrough.lang quoted.passthrough --compact \
        -o quoted.compact.ast >/dev/null 2>quoted-compact.err) || ok=0
    cmp -s "$tmp/quoted.passthrough" "$tmp/quoted.compact.ast" || ok=0
    (cd "$tmp" && LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read passthrough.lang quoted.passthrough \
        -o quoted.ast >/dev/null 2>quoted.err) || ok=0
    grep -Fq '(string "paren ) quote: \" slash: \\ newline: \n snowman: ☃")' \
        "$tmp/quoted.ast" || ok=0
    grep -Fq '(span 0 2 (number 42))' "$tmp/quoted.ast" || ok=0
    node "$REPO_ROOT/test/format_ast_e2e.js" "$tmp/quoted.compact.ast" \
        >"$tmp/quoted.browser.ast" 2>"$tmp/quoted-browser.err" || ok=0
    cmp -s "$tmp/quoted.ast" "$tmp/quoted.browser.ast" || ok=0
    (cd "$tmp" && LANG_ROOT="$REPO_ROOT" LANGBE=llvm \
        "$compiler_path" --from-ast quoted.ast --ast-source quoted.passthrough \
        -o quoted.ll >/dev/null 2>quoted-roundtrip.err) || ok=0
    if [ "$ok" = 1 ]; then
        do_timeout 10 lli $LLI_JIT_FLAG "$tmp/quoted.ll" >/dev/null 2>&1
        [ "$?" = 42 ] || ok=0
    fi

    printf 'keep me\n' >"$tmp/bad.ast"
    printf 'answer nope\n' >"$tmp/bad.demo"
    (cd "$tmp" && ! LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read demo.lang bad.demo -o bad.ast >bad.out 2>bad.err) || ok=0
    grep -Fxq 'bad.demo:1:8: expected number, found nope @7:11' "$tmp/bad.err" || ok=0
    ! grep -Fq 'invalid reader diagnostic' "$tmp/bad.err" || ok=0
    ! grep -Fq 'compilation failed' "$tmp/bad.err" || ok=0
    grep -Fxq 'keep me' "$tmp/bad.ast" || ok=0
    "$compiler_path" help read >"$tmp/help.out" 2>&1 || ok=0
    grep -Fq 'lang read <reader.lang...> <source.ext>' "$tmp/help.out" || ok=0
    grep -Fq -- '--compact preserves' "$tmp/help.out" || ok=0

    if [ "$ok" = 1 ] \
       && (cd "$tmp" && LANG_ROOT="$REPO_ROOT" LANGBE=llvm \
           "$compiler_path" --from-ast answer.ast --ast-source answer.demo \
           -o answer.ll >/dev/null 2>&1); then
        do_timeout 10 lli $LLI_JIT_FLAG "$tmp/answer.ll" >/dev/null 2>&1
        local result=$?
    else
        local result=compile_error
    fi
    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_read_e2e

# Required captures fail at the lowering boundary with the misspelled label,
# instead of becoming a nil dereference or a later codegen error.
reader_named_capture_diagnostic_e2e() {
    local name=reader_named_capture_diagnostic_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local compiler_path=$COMPILER
    case "$compiler_path" in
        /*) ;;
        ./*) compiler_path="$REPO_ROOT/${compiler_path#./}" ;;
        *) compiler_path="$REPO_ROOT/$compiler_path" ;;
    esac
    local ok=1

    cat >"$tmp/missing.lang" <<'MISSING_READER'
include "std/parser_reader.lang"
#parser{
    missing_program = 'answer' value:number
}
reader missing(text *u8) *u8 {
    var tokens *Tokenizer = tok_new(text);
    var tree *PNode = parse_missing_program(tokens);
    if tree == nil || !tok_eof(tokens) { return nil; }
    var typo *PNode = pnode_require(tree, "typo");
    if typo == nil { return nil; }
    return "(program)";
}
MISSING_READER
    printf 'answer 42\n' >"$tmp/answer.missing"
    (cd "$tmp" && ! LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read missing.lang answer.missing \
        >missing.out 2>missing.err) || ok=0
    grep -Fq "reader lowering error: required grammar capture 'typo' is absent" \
        "$tmp/missing.err" || ok=0
    grep -Fxq "answer.missing: error: reader 'missing' exited with status 1" \
        "$tmp/missing.err" || ok=0
    ! grep -Fq 'compilation failed' "$tmp/missing.err" || ok=0

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_named_capture_diagnostic_e2e

# A successful generated parse can be inspected without contaminating the AST
# stream consumed by snapshots, pipes, or --from-ast.
reader_pnode_dump_e2e() {
    local name=reader_pnode_dump_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local compiler_path=$COMPILER
    case "$compiler_path" in
        /*) ;;
        ./*) compiler_path="$REPO_ROOT/${compiler_path#./}" ;;
        *) compiler_path="$REPO_ROOT/$compiler_path" ;;
    esac
    local ok=1

    LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read test/pnode_dump_reader.lang \
        test/pnode_dump_source.pdebug >"$tmp/tree.ast" 2>"$tmp/tree.err" || ok=0
    cmp -s test/pnode_dump.expected "$tmp/tree.err" || ok=0
    grep -Fq '(number 32)' "$tmp/tree.ast" || ok=0
    ! grep -Fq 'capture "left"' "$tmp/tree.ast" || ok=0

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_pnode_dump_e2e

# Capture labels may surface through rule references. A singular lookup must
# reject two matches rather than silently lowering the first one.
reader_capture_ambiguity_e2e() {
    local name=reader_capture_ambiguity_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local compiler_path=$COMPILER
    case "$compiler_path" in
        /*) ;;
        ./*) compiler_path="$REPO_ROOT/${compiler_path#./}" ;;
        *) compiler_path="$REPO_ROOT/$compiler_path" ;;
    esac
    local ok=1

    LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read test/pnode_ambiguity_reader.lang \
        test/pnode_ambiguity_source.pambiguity \
        >"$tmp/ambiguous.ast" 2>"$tmp/ambiguous.err" && ok=0
    grep -Fxqf test/pnode_ambiguity.expected "$tmp/ambiguous.err" || ok=0
    ! grep -Fq "capture 'value' is absent" "$tmp/ambiguous.err" || ok=0
    ! grep -Fq 'compilation failed' "$tmp/ambiguous.err" || ok=0
    test ! -s "$tmp/ambiguous.ast" || ok=0

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_capture_ambiguity_e2e

# A shared precedence table is only reusable if it refuses to guess. An
# operator the reader never declared must stop the read, not lower to some
# arbitrary binding power.
reader_prec_ladder_e2e() {
    local name=reader_prec_ladder_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local compiler_path=$COMPILER
    case "$compiler_path" in
        /*) ;;
        ./*) compiler_path="$REPO_ROOT/${compiler_path#./}" ;;
        *) compiler_path="$REPO_ROOT/$compiler_path" ;;
    esac
    local ok=1

    LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read test/prec_unlisted_reader.lang \
        test/prec_unlisted_source.punlisted \
        >"$tmp/unlisted.ast" 2>"$tmp/unlisted.err" && ok=0
    grep -Fxqf test/prec_unlisted.expected "$tmp/unlisted.err" || ok=0
    test ! -s "$tmp/unlisted.ast" || ok=0

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_prec_ladder_e2e

# A labeled choice tells lowering which alternative matched. A branch the
# converter does not handle must name itself and stop, not emit a placeholder
# node that turns a reader gap into a mystery in the generated program.
reader_choice_branch_e2e() {
    local name=reader_choice_branch_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local compiler_path=$COMPILER
    case "$compiler_path" in
        /*) ;;
        ./*) compiler_path="$REPO_ROOT/${compiler_path#./}" ;;
        *) compiler_path="$REPO_ROOT/$compiler_path" ;;
    esac
    local ok=1

    LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read test/branch_unhandled_reader.lang \
        test/branch_unhandled_source.bunhandled \
        >"$tmp/unhandled.ast" 2>"$tmp/unhandled.err" && ok=0
    grep -Fxqf test/branch_unhandled.expected "$tmp/unhandled.err" || ok=0
    test ! -s "$tmp/unhandled.ast" || ok=0

    # The handled branch of the same grammar still reads.
    printf '7\n' >"$tmp/handled.bunhandled"
    LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache" LANGBE=llvm \
        "$compiler_path" read test/branch_unhandled_reader.lang \
        "$tmp/handled.bunhandled" >"$tmp/handled.ast" 2>/dev/null || ok=0
    grep -Fq '(number 7)' "$tmp/handled.ast" || ok=0

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_choice_branch_e2e

# Grammar author errors belong at the token in #parser{}, not at a later
# undefined generated function or reader-wrapper link step.
parser_grammar_diagnostics_e2e() {
    local name=parser_grammar_diagnostics_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local compiler_path=$COMPILER
    case "$compiler_path" in
        /*) ;;
        ./*) compiler_path="$REPO_ROOT/${compiler_path#./}" ;;
        *) compiler_path="$REPO_ROOT/$compiler_path" ;;
    esac
    local ok=1

    cat >"$tmp/missing_equals.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing number
}
BAD_GRAMMAR
    cat >"$tmp/missing_group.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = (number | symbol
}
BAD_GRAMMAR
    cat >"$tmp/unknown_rule.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = missing
}
BAD_GRAMMAR
    cat >"$tmp/duplicate_rule.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = number
    thing = symbol
}
BAD_GRAMMAR
    cat >"$tmp/dangling_capture.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = value:
}
BAD_GRAMMAR
    cat >"$tmp/duplicate_capture.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = value:number value:symbol
}
BAD_GRAMMAR
    cat >"$tmp/branch_duplicate_capture.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = (value:number | symbol) value:number
}
BAD_GRAMMAR
    cat >"$tmp/empty_left_recursion.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = thing number? | number
}
BAD_GRAMMAR
    cat >"$tmp/indirect_left_recursion.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = other
    other = thing
}
BAD_GRAMMAR
    cat >"$tmp/nullable_left_recursion.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    prefix = number?
    thing = prefix thing | number
}
BAD_GRAMMAR
    cat >"$tmp/unnamed_token.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = <
}
BAD_GRAMMAR
    cat >"$tmp/unclosed_token.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    thing = <indent number
}
BAD_GRAMMAR
    cat >"$tmp/nested_branch_label.lang" <<'BAD_GRAMMAR'
include "std/parser_reader.lang"
#parser{
    outer = a:inner | b:number
    inner = p:symbol | q:string
}
BAD_GRAMMAR

    local cases=(
        "missing_equals|expected '=', found number"
        "missing_group|expected ')', found end of input"
        "unknown_rule|expected defined rule, found missing"
        "duplicate_rule|expected unique rule name, found thing"
        "dangling_capture|expected grammar element after capture, found end of input"
        "duplicate_capture|expected capture name used once per branch, found value"
        "branch_duplicate_capture|expected capture name used once per branch, found value"
        "empty_left_recursion|expected left-recursive suffix that consumes a token"
        "indirect_left_recursion|cycle: thing -> other -> thing"
        "nullable_left_recursion|cycle: thing -> thing"
        "unnamed_token|expected token name, found end of input"
        "unclosed_token|expected '>', found number"
        "nested_branch_label|expected branch label on a rule that does not label its own alternatives, found a"
    )
    local spec case_name expected
    for spec in "${cases[@]}"; do
        case_name=${spec%%|*}
        expected=${spec#*|}
        LANG_ROOT="$REPO_ROOT" LANG_CACHE="$tmp/cache-$case_name" LANGBE=llvm \
            "$compiler_path" "$tmp/$case_name.lang" -o "$tmp/$case_name.ll" \
            >"$tmp/$case_name.out" 2>"$tmp/$case_name.err" && ok=0
        grep -F "$tmp/$case_name.lang:" "$tmp/$case_name.err" | grep -Eq ':[0-9]+:[0-9]+:' || ok=0
        grep -Fq "$expected" "$tmp/$case_name.err" || ok=0
        test ! -e "$tmp/$case_name.ll" || ok=0
    done

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
parser_grammar_diagnostics_e2e

# Prove the product claim, not just the macro path: lang turns a reader into a
# compiler, that compiler consumes its own file extension, and its output runs.
compiler_compiler_e2e() {
    local name=compiler_compiler_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER -c tiny \
           example/tiny/tiny.lang -o "$tmp/tinyc.ll" >/dev/null 2>&1 \
       && clang -O2 "$tmp/tinyc.ll" -o "$tmp/tinyc" >/dev/null 2>&1 \
       && LANGBE=llvm "$tmp/tinyc" example/tiny/answer.tiny \
           -o "$tmp/answer.ll" >/dev/null 2>&1; then
        do_timeout 10 lli $LLI_JIT_FLAG "$tmp/answer.ll" >/dev/null 2>&1
        local result=$?
    else
        local result=compile_error
    fi
    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
compiler_compiler_e2e

compiler_command_e2e() {
    local name=compiler_command_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if LANG_CACHE="$tmp/cache-build" LANGBE=llvm $COMPILER compiler tiny \
           example/tiny/tiny.lang -o "$tmp/tinyc" >/dev/null 2>&1 \
       && LANG_CACHE="$tmp/cache-use" "$tmp/tinyc" example/tiny/answer.tiny \
           -o "$tmp/answer.ll" >/dev/null 2>&1; then
        do_timeout 10 lli $LLI_JIT_FLAG "$tmp/answer.ll" >/dev/null 2>&1
        local result=$?
    else
        local result=compile_error
    fi
    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
compiler_command_e2e

# The hand-written tiny reader is not representative of the advertised path.
# Guard the smallest reader that uses the built-in parser generator: its
# compile-time grammar machinery must not leak into the compiler it produces.
compiler_parser_reader_e2e() {
    local name=compiler_parser_reader_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if LANG_CACHE="$tmp/cache-build" LANGBE=llvm $COMPILER compiler parser_tiny \
           test/compiler_parser_reader.lang -o "$tmp/parser-tinyc" >/dev/null 2>&1 \
       && nm "$tmp/parser-tinyc" >"$tmp/symbols" 2>/dev/null \
       && ! grep -q 'grammar_parse\|rdgen_generate' "$tmp/symbols" \
       && "$tmp/parser-tinyc" --help >"$tmp/help" 2>&1 \
       && grep -q 'parser_tiny - compiler generated by lang' "$tmp/help" \
       && ! "$tmp/parser-tinyc" --bogus >"$tmp/bogus" 2>&1 \
       && grep -q 'unknown option: --bogus' "$tmp/bogus" \
       && ! "$tmp/parser-tinyc" "$REPO_ROOT/test/compiler_parser_reader_bad.ptiny" \
           -o "$tmp/bad.ll" >"$tmp/bad.out" 2>"$tmp/bad.err" \
       && grep -Fq "$REPO_ROOT/test/compiler_parser_reader_bad.ptiny:2:1: error: undefined identifier 'missing'" \
           "$tmp/bad.err" \
       && (cd "$tmp" && LANG_CACHE="$tmp/cache-use" "$tmp/parser-tinyc" \
           "$REPO_ROOT/test/compiler_parser_reader.ptiny" >/dev/null 2>&1); then
        do_timeout 10 lli $LLI_JIT_FLAG "$tmp/a.ll" >/dev/null 2>&1
        local result=$?
    else
        local result=compile_error
    fi
    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
compiler_parser_reader_e2e

# Prove the shipped generated reader, not only the reduced grammar above.
compiler_c_reader_e2e() {
    local name=compiler_c_reader_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if LANG_CACHE="$tmp/cache-build" LANGBE=llvm $COMPILER compiler c \
           example/c/c.lang -o "$tmp/cc" >/dev/null 2>&1 \
       && LANG_CACHE="$tmp/cache-use" "$tmp/cc" test/compiler_c.c \
           -o "$tmp/program.ll" >/dev/null 2>&1; then
        do_timeout 10 lli $LLI_JIT_FLAG "$tmp/program.ll" >/dev/null 2>&1
        local result=$?
    else
        local result=compile_error
    fi
    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
compiler_c_reader_e2e

# A reader runtime is Lang code, not custom-language input. It must be expanded
# and embedded when the compiler is minted, then available without being named
# again when that compiler consumes a source file.
compiler_minilisp_runtime_e2e() {
    local name=compiler_minilisp_runtime_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    if LANG_CACHE="$tmp/cache-build" LANGBE=llvm $COMPILER compiler minilisp \
           example/minilisp/minilisp.lang \
           --runtime example/minilisp/lisp_runtime.lang \
           -o "$tmp/minilispc" >/dev/null 2>&1 \
       && (cd "$tmp" && LANG_CACHE="$tmp/cache-use" "$tmp/minilispc" \
           "$REPO_ROOT/test/compiler_minilisp.minilisp" \
           -o "$tmp/program.ll" >/dev/null 2>&1); then
        do_timeout 10 lli $LLI_JIT_FLAG "$tmp/program.ll" >/dev/null 2>&1
        local result=$?
    else
        local result=compile_error
    fi
    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
compiler_minilisp_runtime_e2e

# --from-ast is the browser reader handoff. Runtime helpers must be parsed as
# Lang and prepended to reader-emitted AST before either backend sees it.
from_ast_runtime_e2e() {
    local name=from_ast_runtime_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local result=compile_error
    if LANGBE=llvm $COMPILER test/from_ast_runtime.ast --from-ast \
           --runtime example/minilisp/lisp_runtime.lang \
           -o "$tmp/program.ll" >/dev/null 2>&1; then
        do_timeout 10 lli $LLI_JIT_FLAG "$tmp/program.ll" >/dev/null 2>&1
        result=$?
    fi
    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
from_ast_runtime_e2e

# Reusing a LANG_CACHE must never mean reusing yesterday's reader body. This
# rewrites and recompiles within one timestamp tick to guard content freshness,
# not merely mtime freshness.
reader_cache_refresh_e2e() {
    local name=reader_cache_refresh_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    cat > "$tmp/probe.lang" <<'PROBE1'
include "std/ast.lang"
reader cache_probe(text *u8) *u8 { return ast_number("41"); }
func main() i64 { return #cache_probe{ignored}; }
PROBE1
    if ! LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER "$tmp/probe.lang" \
            -o "$tmp/first.ll" >/dev/null 2>&1; then
        echo "FAIL $name (first compile error)" >> "$results_file"
        rm -rf "$tmp"
        return
    fi
    do_timeout 10 lli $LLI_JIT_FLAG "$tmp/first.ll" >/dev/null 2>&1
    local first=$?

    cat > "$tmp/probe.lang" <<'PROBE2'
include "std/ast.lang"
reader cache_probe(text *u8) *u8 { return ast_number("42"); }
func main() i64 { return #cache_probe{ignored}; }
PROBE2
    if ! LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER "$tmp/probe.lang" \
            -o "$tmp/second.ll" >/dev/null 2>&1; then
        echo "FAIL $name (second compile error)" >> "$results_file"
        rm -rf "$tmp"
        return
    fi
    do_timeout 10 lli $LLI_JIT_FLAG "$tmp/second.ll" >/dev/null 2>&1
    local second=$?

    if [ "$first" = 41 ] && [ "$second" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 41 then 42, got $first then $second)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_cache_refresh_e2e

# Reader stdin used to truncate silently at 64 KiB. Real source files and their
# generated AST routinely exceed that once a language grows past a toy.
reader_large_input_e2e() {
    local name=reader_large_input_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    cat > "$tmp/largeio.lang" <<'LARGEIO'
include "std/ast.lang"
reader largeio(text *u8) *u8 {
    if strlen(text) < 70000 {
        eprintln("largeio: input was truncated");
        return nil;
    }
    var body *u8 = ast_block1(ast_return(ast_number("42")));
    return ast_program1(ast_func("main", ast_vec(), ast_type_i64(), body));
}
LARGEIO
    printf '%070000d\n' 0 > "$tmp/program.largeio"

    if LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER \
           "$tmp/largeio.lang" "$tmp/program.largeio" -o "$tmp/out.ll" \
           >/dev/null 2>&1; then
        do_timeout 10 lli $LLI_JIT_FLAG "$tmp/out.ll" >/dev/null 2>&1
        local result=$?
    else
        local result=compile_error
    fi

    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
reader_large_input_e2e

cli_run_e2e() {
    local name=cli_run_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    LANG_CACHE="$tmp/.lang-cache" LANGBE=llvm $COMPILER run \
        example/tiny/tiny.lang example/tiny/answer.tiny >/dev/null 2>&1
    local result=$?
    if [ "$result" = 42 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name (expected 42, got $result)" >> "$results_file"
    fi
    rm -rf "$tmp"
}
cli_run_e2e

token_dump_e2e() {
    local name=token_dump_e2e
    local output
    if output=$($COMPILER --dump-tokens test/suite/260_float_basic.lang 2>/dev/null) \
       && printf '%s\n' "$output" | grep -Fq "[4:1] func 'func'" \
       && printf '%s\n' "$output" | grep -Fq "FLOAT '1.5'" \
       && printf '%s\n' "$output" | grep -Fq "EOF ''"; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
}
token_dump_e2e

cli_errors_e2e() {
    local name=cli_errors_e2e
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local ok=1

    $COMPILER --not-a-real-option test/suite/002_return_42.lang \
        >"$tmp/unknown.out" 2>&1 && ok=0
    grep -Fq "unknown option: --not-a-real-option" "$tmp/unknown.out" || ok=0

    $COMPILER test/suite/002_return_42.lang -o >"$tmp/output.out" 2>&1 && ok=0
    grep -Fq -- "-o needs an output path" "$tmp/output.out" || ok=0

    $COMPILER -c >"$tmp/compiler.out" 2>&1 && ok=0
    grep -Fq -- "-c needs a reader function name" "$tmp/compiler.out" || ok=0

    $COMPILER compiler >"$tmp/compiler-command.out" 2>&1 && ok=0
    grep -Fq "compiler needs a reader name" "$tmp/compiler-command.out" || ok=0

    $COMPILER -r tiny >"$tmp/reader.out" 2>&1 && ok=0
    grep -Fq -- "-r needs a reader name and file" "$tmp/reader.out" || ok=0

    $COMPILER --ast-source >"$tmp/ast-source-missing.out" 2>&1 && ok=0
    grep -Fq -- "--ast-source needs a source file" "$tmp/ast-source-missing.out" || ok=0

    $COMPILER --ast-source source.read >"$tmp/ast-source-mode.out" 2>&1 && ok=0
    grep -Fq -- "--ast-source requires --from-ast" "$tmp/ast-source-mode.out" || ok=0

    $COMPILER --runtime runtime.lang >"$tmp/runtime-mode.out" 2>&1 && ok=0
    grep -Fq -- "--runtime requires compiler generation or --from-ast" "$tmp/runtime-mode.out" || ok=0

    if [ "$ok" = 1 ]; then
        echo "PASS $name" >> "$results_file"
    else
        echo "FAIL $name" >> "$results_file"
    fi
    rm -rf "$tmp"
}
cli_errors_e2e

# Exercise every effects fixture at O0, O1 and O2, including live-state probes.
if python3 test/run_effects_safety.py; then
    echo "PASS effects_optimization_safety" >> "$results_file"
else
    echo "FAIL effects_optimization_safety" >> "$results_file"
fi

# Check actual C memory layouts as well as Lang-created arrays. Optimization
# must preserve the typed pointer boundary and full struct stride/copy.
pointer_index_ffi_e2e() {
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local opt result
    if ! LANGBE=llvm $COMPILER test/pointer_index_ffi.lang -o "$tmp/index.ll" \
            >"$tmp/compile.log" 2>&1; then
        echo "FAIL pointer_index_ffi (compile error)" >> "$results_file"
        cat "$tmp/compile.log" >&2
        rm -rf "$tmp"
        return
    fi
    for opt in 0 2; do
        if clang -O"$opt" "$tmp/index.ll" test/pointer_index_ffi.c \
                -o "$tmp/index" >"$tmp/clang.log" 2>&1; then
            do_timeout 10 "$tmp/index"
            result=$?
        else
            result=link_error
            cat "$tmp/clang.log" >&2
        fi
        if [ "$result" = 42 ]; then
            echo "PASS pointer_index_ffi_O$opt" >> "$results_file"
        else
            echo "FAIL pointer_index_ffi_O$opt (expected 42, got $result)" >> "$results_file"
        fi
    done
    rm -rf "$tmp"
}
pointer_index_ffi_e2e

# Check integer formatting bytes and return values under optimized native code.
int_format_e2e() {
    local tmp=$(mktemp -d "${TMPDIR:-/tmp}/lang-test.XXXXXX")
    local opt
    if ! LANGBE=llvm $COMPILER test/suite/291_int_format.lang -o "$tmp/format.ll" >"$tmp/compile.log" 2>&1; then
        echo "FAIL int_format (compile error)" >> "$results_file"
        cat "$tmp/compile.log" >&2
        rm -rf "$tmp"
        return
    fi
    for opt in 0 2; do
        if clang -O"$opt" "$tmp/format.ll" -o "$tmp/format" >"$tmp/clang.log" 2>&1 &&
           do_timeout 10 "$tmp/format" >"$tmp/stdout" &&
           cmp -s test/int_format.expected "$tmp/stdout"; then
            echo "PASS int_format_O$opt" >> "$results_file"
        else
            echo "FAIL int_format_O$opt" >> "$results_file"
            cat "$tmp/clang.log" >&2
        fi
    done
    rm -rf "$tmp"
}
int_format_e2e
# Compile and exercise the standalone Lox reader and its target runtime.
if bash example/lox/test/run.sh; then
    echo "PASS reader_lox_e2e" >> "$results_file"
else
    echo "FAIL reader_lox_e2e" >> "$results_file"
fi

# Structural limits and indexed reader locations use generated compact inputs.
if python3 test/run_node_limits.py; then
    echo "PASS node_limits_e2e" >> "$results_file"
else
    echo "FAIL node_limits_e2e" >> "$results_file"
fi
fi # default suite e2e guards

# Count results (grep -c returns 1 if no matches, so handle that)
passed=$(grep -c '^PASS' "$results_file" 2>/dev/null) || passed=0
failed=$(grep -c '^FAIL' "$results_file" 2>/dev/null) || failed=0
skipped=$(grep -c '^SKIP' "$results_file" 2>/dev/null) || skipped=0

# Show results
cat "$results_file"
rm -f "$results_file"

echo ""
echo "Passed: $passed / $((passed + failed))"
if [ "$skipped" -gt 0 ]; then
    echo "Skipped: $skipped"
fi
if [ $failed -eq 0 ] && [ "$worker_status" -eq 0 ]; then
    echo "All tests passed!"
    exit 0
else
    echo "FAILED: $failed tests failed"
    exit 1
fi
