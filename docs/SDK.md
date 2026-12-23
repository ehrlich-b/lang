# Linux x86-64 SDK

The [public reader guide](https://lang.ehrlich.dev/readers.html) includes a
prebuilt SDK. With it you can turn a reader into a native compiler without Git,
make, Python or a Lang checkout.

## Download and verify the SDK

Use Linux x86-64 with glibc 2.41 or newer, `/bin/sh`, `curl`, `sha256sum`,
XZ-capable `tar`, Clang and the system C development toolchain (headers, libc,
startup objects and `ld`). This build uses Clang 19.1.7. On Debian or Ubuntu,
install `clang-19 build-essential binutils xz-utils curl` and put Clang 19 on
PATH as `clang`. Leave `LANG_ROOT` unset so the SDK uses its own resources.

Start in an empty directory. Check the SHA-256 before extracting the archive
and keep the extracted directory intact.

```sh
set -eu
curl --fail --location --output lang-0.1.0+10f1a4dd46ae-x86_64-linux.tar.xz \
  'https://lang.ehrlich.dev/releases/lang-0.1.0+10f1a4dd46ae-x86_64-linux.tar.xz'
printf '%s  %s\n' 'd6bf842b212f6f72a14d97ff19d370c8640f4449d4abfc16bbcf7855fbf7280d' \
  'lang-0.1.0+10f1a4dd46ae-x86_64-linux.tar.xz' | sha256sum --check -
tar -xJf lang-0.1.0+10f1a4dd46ae-x86_64-linux.tar.xz
export SDK="$PWD/lang-0.1.0+10f1a4dd46ae-x86_64-linux"
mkdir 'my first reader'
cd 'my first reader'
```

## Write the reader

Save this as `tiny.lang` in `my first reader`. The reader accepts the word
`answer` followed by a number and rejects extra tokens.

```lang
include "std/tok.lang"
include "std/ast.lang"

reader tiny(text *u8) *u8 {
    var tokens *Tokenizer = tok_new(text);
    if tok_kind(tokens) != TOK_IDENT || !streq(tok_text(tokens), "answer") {
        tok_note_expected(tokens, "answer");
        tok_print_error(tokens, "tiny");
        return nil;
    }
    tok_next(tokens);
    if tok_kind(tokens) != TOK_NUMBER {
        tok_note_expected(tokens, "number");
        tok_print_error(tokens, "tiny");
        return nil;
    }

    var value *u8 = tok_text(tokens);
    tok_next(tokens);
    if !tok_expect_end(tokens) {
        tok_print_error(tokens, "tiny");
        return nil;
    }

    return ast_main_i64(ast_number(value));
}
```

## Build and run the compiler

In the same shell, compile the reader into `tinyc`. It emits LLVM IR for the
sample program, which Clang links into an executable.

```sh
printf 'answer 42\n' > answer.tiny
"$SDK/bin/lang" compiler tiny tiny.lang -o tinyc
./tinyc answer.tiny -o answer.ll
clang -O2 answer.ll -o answer
status=0
./answer || status=$?
printf 'answer returned %s\n' "$status"
test "$status" -eq 42
```

Expect `answer returned 42`. The program returns the number as its exit status.
Clang may also print a target-triple warning.

## Try a syntax error

The next command should fail with `malformed.tiny:1:8: expected number`.
With `set -e` this ends the script, so run it last.

```sh
printf 'answer nope\n' > malformed.tiny
./tinyc malformed.tiny -o malformed.ll
```

## Further examples

To start a new reader in another empty directory, run
`"$SDK/bin/lang" new reader tiny`. For the commands below, add the compiler
to PATH with `export PATH="$SDK/bin:$PATH"`. To select a different Clang
executable for SDK builds, set `LANG_CLANG` to its absolute path.

The SDK checks for Clang and `ld` before expanding readers. If either is
missing, it prints installation advice. The `new`, `help`, `version` and
`doctor` commands need no Clang. Use `ldd "$SDK/libexec/lang"` to inspect
the compiler's shared library dependencies.

For the larger Tariff DSL, copy `examples/dsl-compare/lang/tariff.lang` and the
fixtures from the SDK, compile the frontend with `lang tariff.lang -o tariff.ll`,
then `clang -O2 tariff.ll -o tariff`. That frontend emits shared AST. Lower it with
`lang --from-ast program.ast --ast-source program.tariff -o program.ll`.
Link `program.ll` with the supplied `harness.c` using `clang -O2`.
The comparison runner's `--sdk` arm measures this same pipeline and excludes
archive building and extraction as tool provisioning, just like parser installs.
The [comparison](compare-yacc-antlr.md) retains the source-build arm alongside it.

## Package the SDK from source

To build a local archive, run this command in a clean, committed Linux x86-64
checkout.

```sh
nice -n 10 python3 scripts/package_sdk.py --output ../sdk-build
```

Packaging requires Python 3.11+, Git, GNU make, Clang and the system C development
toolchain (headers, libc, startup objects, assembler and linker). It builds the
current compiler once from the preserved seed at `-O2`. The archive contains the
native compiler, standard library, compiler-builder resources, embedded reader
starter generator, Tariff sources, documentation and license. It contains no Git
checkout, bootstrap seed, reader cache or dependency downloads. The packaged
`src/` files are compiler-builder resources; creating a reader does not rebuild
the Lang compiler.

The packager prints the paths to the SDK archive and its SHA-256 receipt.
To share the SDK, copy those two files into a separate release directory.
Leave the build log and the `sdk-build-*/` source checkout in `../sdk-build`.
Packaging does not upload, tag or publish anything.

The default version is `0.1.0+<12-digit commit>`. Use `--version` to assign a
release version. The `.receipt.json` records the full commit, tool versions,
file sizes and SHA-256 hashes, including the archive size and hash. Inside the
archive, `sdk.json` describes the inputs. Two runs with the same commit and
toolchain produce byte-identical archives. Use a fresh output directory for
each run.

## Archive-only verification

`lang test --project project.lang-project` needs `python3` on PATH, in addition
to Clang and the system C toolchain. The SDK includes the fixture runner. Run the
command from your project directory to check the fixtures in `tests.json`. Use
`--fixture NAME` to run a single named fixture.

`scripts/check_sdk.py project --tools /usr --scratch ../sdk-work --evidence ../sdk-evidence`
packages the committed SDK and runs the shipping project's fixtures from a fresh
directory with the source checkout inaccessible. The check uses Landlock ABI 2
or newer so native builds can publish executables within that directory. It also
checks that a changed stdout expectation fails by name and passes after
restoration. Use `--baseline COMMIT` to compare against a revision that lacks the
fixture runner.

`scripts/check_sdk.py package` checks two independent builds for identical bytes
and records both receipts. For the archive journey, copy only the SDK archive
into a fresh empty working directory outside the checkout, create an empty HOME,
and extract it with `env -i HOME="$PWD/home" PATH=/usr/bin:/bin tar -xJf ARCHIVE`
after creating `home` in that directory.
Run the consumer commands from that directory with `env -i`, the empty HOME,
and PATH set to `/usr/bin:/bin` plus the unpacked SDK's `bin`. System Clang and
the C toolchain remain available through that PATH.

Use the SDK's Tariff sources to build the reader, generate a 100,000-line Tariff
program, compile it to a native executable, and run it. Scan every produced file
for the checkout path and fail if it appears. Record each command, its exit code,
and output hashes in `evidence/sdk-journey.json`, alongside the archive hash and
scan result. This checks an archive-only working directory and a clean environment;
it does not isolate the process from the host filesystem or prove VM isolation.
The separate `check_sdk.py missing` check uses Landlock as a supplemental
dependency probe. SDK packaging and comparison accept `--tools` for the pinned
comparison toolchain.
