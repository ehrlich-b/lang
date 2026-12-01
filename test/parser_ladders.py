#!/usr/bin/env python3
"""Native Tariff parity, parser-only scale, and shipped-grammar compatibility."""
import argparse
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_BASE = '0d5b786'
INTEGRATION_BASE = 'e30a8e6570d342823ea1fed7b98e8b093d968350'
DSL = Path('examples/dsl-compare')
TABLE = DSL / 'lang/tariff.lang'
LADDER = DSL / 'ladder/tariff.lang'
TABLE_PARSER = TABLE.with_name('tariff_parser.lang')
COMMON = DSL / 'lang/common.lang'
FOCUSED = Path('test/suite/303_parser_left_recursion.lang')


def run(args, root=ROOT, *, check=True, backend='llvm', **env):
    (root / "out/parser-check-cache").mkdir(parents=True, exist_ok=True)
    result = subprocess.run([str(arg) for arg in args], cwd=root, capture_output=True,
                            env=dict(os.environ, LANG_ROOT=str(root), LANGBE=backend,
                                     LANG_CACHE=str(root / 'out/parser-check-cache'), **env))
    if check and result.returncode:
        raise AssertionError(f'{args} exited {result.returncode}\n'
                             + result.stderr.decode(errors='replace')
                             + result.stdout.decode(errors='replace'))
    return result


def archive(revision, target, *paths):
    target.mkdir()
    with subprocess.Popen(['git', 'archive', revision, *paths], cwd=ROOT,
                          stdout=subprocess.PIPE) as git:
        subprocess.run(['tar', '-x', '-C', target], stdin=git.stdout, check=True)
        assert git.wait() == 0


def native(root, compiler, source, target, *link):
    ir = target.with_suffix('.ll')
    run([compiler, source, '-o', ir], root)
    run(['clang', '-O2', ir, *link, '-o', target], root)


def focused(compiler, work):
    binary = work / 'focused'
    native(ROOT, compiler, FOCUSED, binary)
    run([binary])
    print(f'PASS {FOCUSED}', flush=True)

    indirect = Path('test/parser_indirect_left_recursion.lang')
    for case, grammar, expected in (
        ('indirect', indirect.read_text(), 'cycle: first_rule -> second_rule -> first_rule'),
        ('nullable prefix', "#parser{\n    thing = prefix? thing | number\n    prefix = '+'\n}",
         'cycle: thing -> thing'),
        ('nullable suffix', '#parser{\n    thing = thing number? | number\n}',
         'left-recursive suffix that consumes a token'),
        ('missing seed', "#parser{\n    thing = thing '+' | thing '-'\n}",
         'non-recursive seed alternative'),
    ):
        source = work / (case.replace(' ', '_') + '.lang')
        source.write_text('include "std/parser_reader.lang"\n\n' +
                          grammar[grammar.index('#parser{'):] + '\n')
        ir = source.with_suffix('.ll')
        row = run([compiler, source, '-o', ir], check=False)
        error = row.stderr.decode()
        assert row.returncode != 0 and not ir.exists(), row
        assert re.search(re.escape(source.name) + r':\d+:\d+: [^\n]*' +
                         re.escape(expected), error), error
        print(f'{case}: {error.strip()}')


def parity(compiler, work):
    readers = [work / 'table', work / 'ladder']
    minted = [work / 'tablec', work / 'ladderc']
    for source, binary in zip([TABLE, LADDER], readers):
        native(ROOT, compiler, source, binary)
    for source, binary in zip([TABLE, LADDER], minted):
        run([compiler, 'compiler', 'tariff', source.with_name('reader.lang'), '-o', binary])

    for fixture in sorted((ROOT / DSL / 'fixtures').rglob('*.tariff')):
        outcomes = [run([reader, fixture], check=False) for reader in readers]
        direct = [run([reader, '--trusted-reader', fixture, '--emit=llvm', '-o',
                       reader.with_suffix('.program.ll')], check=False) for reader in minted]
        if fixture.parent.name == 'invalid':
            assert all(row.returncode == 1 and row.stderr and not row.stdout
                       for row in outcomes + direct), (fixture, outcomes, direct)
            print(f'{fixture.relative_to(ROOT)}: both readers rejected on both paths')
            continue
        results = []
        for reader, row in zip(readers, outcomes):
            assert row.returncode == 0, (fixture, row.stderr)
            ast = reader.with_suffix('.ast')
            ast.write_bytes(row.stdout)
            ir = reader.with_suffix('.program.ll')
            binary = reader.with_suffix('.program')
            run([compiler, '--from-ast', ast, '--ast-source', fixture, '-o', ir])
            run(['clang', '-O2', ir, DSL / 'harness.c', '-o', binary])
            results.append([run([binary, n]).stdout for n in (0, 1, 4, 200)])
        for reader, row in zip(minted, direct):
            assert row.returncode == 0, (fixture, row.stderr)
            binary = reader.with_suffix('.program')
            run(['clang', '-O2', reader.with_suffix('.program.ll'), DSL / 'harness.c', '-o', binary])
            results.append([run([binary, n]).stdout for n in (0, 1, 4, 200)])
        assert all(result == results[0] for result in results), (fixture, results)
        if fixture.stem == 'precedence':
            assert results[0][0] == b'7\n'
        if fixture.stem == 'associativity':
            assert results[0][0] == b'4\n'
        print(f'{fixture.relative_to(ROOT)}: ' + ', '.join(value.decode().strip() for value in results[0]))

    fixture = DSL / 'fixtures/associativity.tariff'
    for reader in minted:
        ir = reader.with_suffix('.limited.ll')
        row = run([reader, '--trusted-reader', fixture, '--emit=llvm', '-o', ir],
                  check=False, LANG_PARSER_MAX_WORK='10')
        assert row.returncode == 1 and b'parser-work-budget' in row.stderr and not ir.exists(), row
        print(f'{reader.name}: {row.stderr.decode().strip()}')


def replace(path, old, new):
    text = path.read_text()
    assert text.count(old) == 1, (path, old)
    path.write_text(text.replace(old, new))


def benchmark(compiler, work):
    print(run(['clang', '--version']).stdout.decode().splitlines()[0], flush=True)
    big = work / 'large.tariff'
    big.write_text('fn compute(n) {\nlet x = n;\n' + 'x = x + 1;\n' * 99996 + 'return x;\n}\n')
    assert len(big.read_bytes().splitlines()) == 100000
    clock = work / 'clock.c'
    clock.write_text('''#include <stdint.h>
#include <time.h>
int64_t parser_clock(void) {
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (int64_t) now.tv_sec * 1000000000 + now.tv_nsec;
}
''')
    arms = [('base table', TABLE), ('final table with !first', TABLE), ('final ladder with !first', LADDER)]
    binaries = []
    for index, (label, source) in enumerate(arms):
        root = work / f'arm-{index}'
        if index == 0:
            archive(BENCHMARK_BASE, root, 'std', 'src', str(DSL))
        else:
            shutil.copytree(ROOT / 'std', root / 'std')
            shutil.copytree(ROOT / 'src', root / 'src')
            shutil.copytree(ROOT / DSL, root / DSL)
        shutil.copyfile(ROOT / 'std/os.lang', root / 'std/os.lang')
        if index == 1:
            replace(root / TABLE_PARSER, '#parser{\n', '#parser{\n    !first;\n')

        driver = root / (TABLE if index == 0 else COMMON)
        driver.write_text('extern func parser_clock() i64;\n' + driver.read_text())
        replace(driver, '    var tree *PNode = parse_tariff(t);',
                '    var tick i64 = parser_clock();\n'
                '    var tree *PNode = parse_tariff(t);\n'
                '    var elapsed i64 = parser_clock() - tick;\n'
                '    if tree == nil || !tok_expect_end(t) { tok_print_error(t, "tariff"); exit(1); }\n'
                '    print_int(elapsed);\n'
                '    exit(0);')
        timed = root / 'timed'
        native(root, compiler, source, timed, clock)

        tokenizer = root / 'std/tok.lang'
        replace(tokenizer, 'func tok_stream_load(t *Tokenizer, index i64) void {',
                'var benchmark_loads i64 = 0;\n'
                'func tok_stream_load(t *Tokenizer, index i64) void {\n'
                '    benchmark_loads = benchmark_loads + 1;')
        replace(driver, '    var tick i64 = parser_clock();', '    benchmark_loads = 0;\n    var tick i64 = parser_clock();')
        replace(driver, '    print_int(elapsed);', '    print_int(benchmark_loads - t.stream_count);')
        counted = root / 'counted'
        native(root, compiler, source, counted, clock)
        binaries.append((label, root, timed, counted))

    values = [[] for _ in binaries]
    limits = dict(LANG_PARSER_MAX_WORK='1000000000')
    for trial in range(5):
        for step in range(len(binaries)):
            index = (trial + step) % len(binaries)
            _, root, timed, _ = binaries[index]
            values[index].append(int(run([timed, big], root, **limits).stdout) / 1e6)

    medians = []
    loads = []
    for (label, root, _, counted), samples in zip(binaries, values):
        rereads = int(run([counted, big], root, **limits).stdout)
        loads.append(rereads)
        medians.append(statistics.median(samples))
        print(f'{label}: {rereads:,} token re-reads, {medians[-1]:.3f} ms median, '
              f'samples {[round(sample, 3) for sample in samples]}', flush=True)
    assert medians[1] <= medians[0] and medians[2] <= medians[0], medians
    assert 0 <= loads[1] < loads[0] and 0 <= loads[2] < loads[0], loads


def dump_after(root, source, call):
    path = root / source
    text = path.read_text()
    match = re.search(r'^( +)var (\w+) \*PNode = ' + re.escape(call) + r';$', text, re.M)
    assert match, (source, call)
    replace(path, match[0], f'{match[0]}\n{match[1]}pnode_dump({match[2]});')


def reader_blocks(text):
    # Preserve the exact input between braces, including indentation and
    # newlines. These examples also put reader invocations inside functions.
    tokens = r'"(?:\\.|[^"\\])*"|\x27(?:\\.|[^\x27\\\n])*\x27|//[^\n]*|/\*.*?\*/|#(c|flow|forth|minilisp|minipy)\{|[{}]'
    depth = 0
    for match in re.finditer(tokens, text, re.S):
        if depth == 0:
            if match[1]:
                key, start, depth = match[1], match.end(), 1
        elif match[0] == '{' or match[1]:
            depth += 1
        elif match[0] == '}':
            depth -= 1
            if depth == 0:
                yield key, text[start:match.start()]
    assert depth == 0


def shipped(compiler, work):
    roots = [work / 'base', work / 'current']
    archive(INTEGRATION_BASE, roots[0])
    archive('HEAD', roots[1])
    reader_roots = {
        'example/c/c.lang': 'parse_c_program(t)',
        'example/c/translation_unit.lang': 'parse_cx_external(tokens)',
        'example/flow/flow.lang': 'parse_flow_program(t)',
        'example/forth/forth.lang': 'parse_fo_program(t)',
        'example/lox/lox.lang': 'parse_lx_file(tokens)',
        'example/minilisp/minilisp.lang': 'parse_sexp(t)',
        'example/minipy/minipy.lang': 'parse_py_program(t)',
        'example/shipping/shipping.lang': 'parse_shipping_policy(tokens)',
        'example/zig/reader.lang': 'parse_zz_file(tokens)',
    }
    tariff_sources = [TABLE, DSL / 'baseline/lang/tariff.lang']
    tree = 'example/tree/tree.lang'
    pattern = r'^#parser\{.*?^\}'
    for source in (*reader_roots, tree, TABLE_PARSER, tariff_sources[1]):
        grammars = [re.findall(pattern, (root / source).read_text(), re.M | re.S) for root in roots]
        assert grammars[0] and grammars[0] == grammars[1], source

    for index, root in enumerate(roots):
        shutil.copyfile(ROOT / 'std/os.lang', root / 'std/os.lang')
        for source, call in reader_roots.items():
            dump_after(root, source, call)
        dump_after(root, TABLE_PARSER if index == 0 else COMMON, 'parse_tariff(t)')
        dump_after(root, tariff_sources[1], 'parse_tariff(t)')

    def compare(label, args, *, required=True, dump=True):
        base, final = [run(args(compiler, root), root, check=required) for root in roots]
        assert (base.returncode, base.stdout, base.stderr) == (final.returncode, final.stdout, final.stderr), label
        if dump:
            assert re.search(rb'^(?:list(?: <[^>]+>)? @|capture "|nil$)', base.stderr, re.M), (label, base.stderr)
            print(f'{label}: identical status, output and tree ({len(base.stderr)} stderr bytes)', flush=True)
        else:
            print(f'{label}: built in both checkouts', flush=True)
        return base

    inline = ('example/c/algorithms.lang', 'example/flow/test_flow.lang', 'example/forth/test_forth.lang',
              'example/minilisp/test_defun.lang', 'example/minipy/test_minipy.lang')
    for fixture in inline:
        compare(fixture, lambda tool, root: [tool, fixture, '--emit-expanded-ast', '-o', 'sample.ast'], dump=False)
        blocks = list(reader_blocks((roots[0] / fixture).read_text()))
        assert blocks, fixture
        for index, (key, text) in enumerate(blocks[:1]):
            reader = f'example/{key}/{key}.lang'
            guest = f'sample.{key}'
            for root in roots:
                (root / guest).write_text(text)
            result = compare(f'{fixture} #{key} block {index + 1}',
                             lambda tool, root: [tool, 'read', reader, guest], required=False)
            # Standalone read expects a program. Expression blocks return an
            # expression after dumping their tree, and build in context above.
            if result.returncode:
                assert result.returncode == 1 and b'did not return valid program AST' in result.stderr, result.stderr

    for fixture in sorted((roots[0] / 'example/shipping').rglob('*.shipping')):
        rel = fixture.relative_to(roots[0])
        compare(str(rel), lambda tool, root: [tool, 'read', 'example/shipping/shipping.lang', rel],
                required=fixture.name in ('policy.shipping', 'reordered.shipping'))

    for root in roots:
        (root / 'tree.pdebug').write_text('10:32')
        (root / 'sample.c').write_text('int main(void) { return 2 + 3; }\n')
    compare(tree, lambda tool, root: [tool, 'read', tree, 'tree.pdebug'])
    compare('test/pnode_dump.expected',
            lambda tool, root: [tool, 'read', 'test/pnode_dump_reader.lang', 'test/pnode_dump_source.pdebug'])

    for reader, guest in (
        ('example/c/translation_unit.lang', 'sample.c'),
        ('example/lox/lox.lang', 'example/lox/test/variables.lox'),
        ('example/zig/reader.lang', 'example/zig/corpus/widen-unsigned.zig'),
    ):
        compare(guest, lambda tool, root: [tool, 'read', reader, guest])

    for source in tariff_sources:
        for root in roots:
            native(root, compiler, source, root / 'tariff')
        for fixture in sorted((roots[0] / DSL / 'fixtures').rglob('*.tariff')):
            rel = fixture.relative_to(roots[0])
            compare(f'{source} / {rel}', lambda tool, root: [root / 'tariff', rel], required=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cases = {'focused': focused, 'parity': parity, 'benchmark': benchmark, 'shipped': shipped}
    parser.add_argument('case', choices=cases)
    parser.add_argument('--compiler', type=Path)
    args = parser.parse_args()
    if args.compiler:
        compiler = args.compiler.resolve()
    else:
        run(['make', 'build'])
        compiler = ROOT / 'out/lang_next'
    with tempfile.TemporaryDirectory(prefix='parser-ladders-', dir=ROOT.parent) as directory:
        work = Path(directory)
        cases[args.case](compiler, work)


if __name__ == '__main__':
    main()
