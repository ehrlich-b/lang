#!/usr/bin/env python3
"""Audit storage calculators, closed profile admission and complete legacy IR."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from native_inventory import FIXTURES, digest, identity, kernel_inputs

ROOT = Path(__file__).resolve().parent.parent
BASELINE_REVISION = 'c60c7f2fb93345770b2cbf6beb8249910a11bfd2'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, help='artifact parent outside the checkout')
parser.add_argument('--baseline-compiler', type=Path, required=True,
                    help='verified pre-change compiler (required for legacy byte preservation)')
parser.add_argument('--baseline-receipt', type=Path, required=True,
                    help='trusted verify-receipt.json from the clean pre-change build')
args = parser.parse_args()
compiler = (ROOT / os.environ.get('COMPILER', 'out/bootstrap_verify/kernel2')).resolve()
baseline = args.baseline_compiler.resolve()
for label, path in [('candidate', compiler), ('pre-change baseline', baseline)]:
    if not path.is_file() or not os.access(path, os.X_OK):
        parser.error(f'{label} compiler is not executable: {path}')
compiler_hashes = dict(candidate=digest(compiler), baseline=digest(baseline))
if compiler_hashes['candidate'] == compiler_hashes['baseline']:
    parser.error('the pre-change baseline must be different from the candidate compiler')
try:
    receipt_bytes = args.baseline_receipt.read_bytes()
    verification = json.loads(receipt_bytes)
    source = verification['source']
    if source['revision'] != BASELINE_REVISION or source['dirty'] is not False:
        raise ValueError(f'expected a clean verification build at {BASELINE_REVISION}')
    artifact = verification['compiler']
    if (artifact['sha256'] != compiler_hashes['baseline'] or
            artifact['bytes'] != baseline.stat().st_size):
        raise ValueError('compiler does not match the baseline verification receipt')
    verified = identity(baseline, os.environ, verification)
    version = re.fullmatch(r'lang \S+ \(([0-9a-f]{7,40})\)', verified['version'].splitlines()[0])
    if not version or not BASELINE_REVISION.startswith(version[1]):
        raise ValueError('baseline compiler version does not identify the pre-change revision')
except (KeyError, IndexError, TypeError, ValueError, OSError, subprocess.SubprocessError) as error:
    parser.error(f'pre-change baseline provenance: {error}')
baseline_provenance = dict(revision=BASELINE_REVISION, compiler=verified,
                           receipt_sha256=hashlib.sha256(receipt_bytes).hexdigest())
if args.output:
    parent = args.output.resolve()
    if parent == ROOT or ROOT in parent.parents:
        parser.error('use an output directory outside the checkout')
    parent.mkdir(parents=True, exist_ok=True)
else:
    parent = None
out = Path(tempfile.mkdtemp(prefix='lang-layout-audit-', dir=parent)).resolve()
print(f'Layout audit artifacts: {out}', flush=True)
os.chdir(ROOT)
rows = []
comparisons = []


def receipt():
    (out / 'receipt.json').write_text(json.dumps(dict(
        compilers=compiler_hashes, baseline=baseline_provenance, rows=rows, comparisons=comparisons,
        pass_=all(r['pass_'] for r in rows)), indent=2) + '\n')


def require(name, good, **details):
    rows.append(dict(name=name, pass_=bool(good), **details))
    receipt()
    if not good:
        raise RuntimeError(name + ': unexpected result; inspect ' + str(out))


def check(name, command, env=None, expected=0, stdout=None, diagnostic=None):
    r = subprocess.run([str(c) for c in command], env=env, capture_output=True, timeout=180)
    (out / (name + '.stdout')).write_bytes(r.stdout)
    (out / (name + '.stderr')).write_bytes(r.stderr)
    good = r.returncode == expected and (stdout is None or r.stdout == stdout)
    if diagnostic is not None:
        good = good and diagnostic in r.stderr
    require(name, good, command=[str(c) for c in command], exit=r.returncode)
    return r


def emit(name, sources, env, tool=compiler):
    module = out / (name + '.ll')
    check(name, [tool, *sources, '-o', module], env)
    return module.read_bytes()


base = dict(os.environ, LANGBE='llvm',
            LANGOS='macos' if os.uname().sysname == 'Darwin' else 'linux',
            LANG_LAYOUT_PROFILE='bootstrap-internal-v1', LANG_CACHE=str(out / 'cache'))
base.pop('LANG_ROOT', None)
# The pinned compiler predates the opt-in; a forwarder to the candidate
# cannot supply this control even if it impersonates the baseline's version.
check('baseline-native-profile-unknown',
      [baseline, 'test/layout/profile/pair.lang', '-o', out / 'baseline-native.ll'],
      dict(base, LANG_LAYOUT_PROFILE='native-word-slots-v1'),
      expected=1, diagnostic=b'unknown layout profile')
check('emit', [compiler, 'test/layout_audit.lang', '-o', out / 'audit.ll'], base)
check('link', ['clang', '-O0', out / 'audit.ll', '-o', out / 'audit'])
check('calculators', [out / 'audit'], base, stdout=b'16 0 8 16 0 8\n8 0 8 2 0 1\n')
ref = out / 'reference.c'
ref.write_text('#include <stddef.h>\n#include <stdio.h>\n'
               'struct Pair { long long a,b; }; struct Bytes { unsigned char a,b; };\n'
               'int main(void) { printf("%zu %zu %zu\\n%zu %zu %zu\\n",'
               'sizeof(struct Pair),offsetof(struct Pair,a),offsetof(struct Pair,b),'
               'sizeof(struct Bytes),offsetof(struct Bytes,a),offsetof(struct Bytes,b)); }\n')
check('reference-link', ['clang', '-std=c11', ref, '-o', out / 'reference'])
check('reference', [out / 'reference'], stdout=b'16 0 8\n2 0 1\n')

# Preserve the earlier audited profile's independent behavior on every backend.
for backend, target in [('llvm', base['LANGOS']), ('llvm', 'wasm'), ('wasm', 'wasm'), ('x86', 'linux')]:
    if backend == 'x86' and os.uname().sysname != 'Linux':
        continue
    env = dict(base, LANGBE=backend, LANGOS=target, LANG_LAYOUT_PROFILE='audited-slots-v1')
    for name, field, accepted in [('pair', 'i64', True), ('bytes', 'u8', False),
                                  ('array', '[2]i64', False), ('unknown', 'Mystery', False)]:
        source = out / (name + '.lang')
        source.write_text('struct P { a ' + field + '; b ' + field + '; }\nfunc main() i64 { return 42; }\n')
        tag = backend + '-' + target + '-' + name
        check(tag, [compiler, source, '-o', out / (tag + '.output')], env,
              expected=0 if accepted else 1, diagnostic=None if accepted else b'unaudited field layout')

# Compare complete bytes, on both explicit native output targets. Include the
# eight SPEC-5 inputs and the same current compiler sources, in the gate order.
for target in ('linux', 'macos'):
    for i, sources in enumerate([*FIXTURES, kernel_inputs()]):
        tag = f'legacy-{target}-{i}'
        variants = {}
        tools = [('baseline', baseline), ('candidate', compiler)]
        for version, tool in tools:
            for profile in ('unset', 'bootstrap-internal-v1'):
                env = dict(base, LANGOS=target)
                if profile == 'unset':
                    env.pop('LANG_LAYOUT_PROFILE')
                else:
                    env['LANG_LAYOUT_PROFILE'] = profile
                variants[version + '-' + profile] = emit(tag + '-' + version + '-' + profile, sources, env, tool)
        canonical = variants['baseline-unset']
        for name, data in variants.items():
            require(tag + '-equal-' + name, data == canonical)
        comparisons.append(dict(name=tag, inputs=[str(s) for s in sources],
                                variants={name: dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                                          for name, data in variants.items()}))
        (out / (tag + '.ll.gz')).write_bytes(gzip.compress(canonical, mtime=0))

profile_dir = Path('test/layout/profile')
for target in ('linux', 'macos'):
    env = dict(base, LANGOS=target, LANG_LAYOUT_PROFILE='native-word-slots-v1')
    for fixture in ('pair', 'renamed', 'scalar'):
        sources = [profile_dir / (fixture + '.lang')]
        native = emit('native-' + target + '-' + fixture, sources, env)
        legacy = emit('control-' + target + '-' + fixture, sources, dict(base, LANGOS=target))
        require('unchanged-' + target + '-' + fixture, native == legacy)
    emit('legacy-interface-' + target, [profile_dir / 'legacy_interface.lang'], dict(base, LANGOS=target))
    for fixture in ('tag_only', 'foreign_argument'):
        emit('legacy-' + target + '-' + fixture, [profile_dir / (fixture + '.lang')], dict(base, LANGOS=target))
    for fixture, refused in [('empty', b'Empty'), ('wide', b'Wide'), ('array_literal', b'array literal'), ('bytes', b'Bytes'), ('nested', b'Nested'), ('spoof', b'Pair'),
                             ('box', b'__lang_generic_'), ('choice', b'Choice'), ('tag_only', b'Flag'), ('array', b'fixed array'),
                             ('foreign', b'Pair'), ('export', b'Pair'), ('callback', b'Pair'),
                             ('foreign_argument', b'Pair'), ('foreign_global', b'Pair'), ('import', b'Bytes')]:
        source = profile_dir / (fixture + '.lang')
        module = out / (target + '-' + fixture + '.ll')
        r = check('refuse-' + target + '-' + fixture,
                  [compiler, source, '-o', module], env,
                  expected=1, diagnostic=b'native-word-slots-v1 refused ' + refused)
        require('located-' + target + '-' + fixture, b'.lang:' in r.stderr and b': error:' in r.stderr)
        require('no-module-' + target + '-' + fixture, not module.exists())
        if fixture in ('foreign', 'export', 'callback', 'foreign_argument', 'foreign_global'):
            require('boundary-' + target + '-' + fixture, b'cross-profile aggregate interface' in r.stderr)

for opt in ('-O0', '-O2'):
    for fixture in ('pair', 'renamed'):
        module = out / ('native-' + base['LANGOS'] + '-' + fixture + '.ll')
        exe = out / (fixture + opt)
        check('link-' + fixture + opt, ['clang', opt, module, '-o', exe])
        check('run-' + fixture + opt, [exe], expected=42)

for backend, target in [('llvm', 'wasm'), ('llvm', 'unknown'), ('wasm', 'wasm'),
                         ('x86', 'linux'), ('c', 'linux')]:
    env = dict(base, LANGBE=backend, LANGOS=target, LANG_LAYOUT_PROFILE='native-word-slots-v1')
    check('target-' + backend + '-' + target,
          [compiler, profile_dir / 'scalar.lang', '-o', out / (backend + '-' + target + '.output')],
          env, expected=1, diagnostic=b'native-word-slots-v1 refused output target: ' + target.encode())
check('unknown-profile', [compiler, profile_dir / 'scalar.lang', '-o', out / 'unknown.ll'],
      dict(base, LANG_LAYOUT_PROFILE='unknown'), expected=1, diagnostic=b'unknown layout profile: unknown')

# The outer program has no aggregate. Only a cache miss compiles the reader's
# legacy runtime records, which must refuse under the changed profile. Test
# both ordinary workers and persistent copied-AST specializations.
for fixture in ('warm', 'warm_cached'):
    source = profile_dir / (fixture + '.lang')
    env = dict(base, LANG_CACHE=str(out / (fixture + '-cache')))
    first = emit(fixture + '-cold', [source], env)
    second = emit(fixture + '-warm', [source], env)
    require(fixture + '-legacy-equal', first == second)
    suffix = '*.ast' if fixture == 'warm_cached' else '*.identity'
    identities = list(Path(env['LANG_CACHE']).rglob(suffix))
    require(fixture + '-identity-exists', bool(identities))
    check(fixture + '-profile-change', [compiler, source, '-o', out / (fixture + '-native.ll')],
          dict(env, LANG_LAYOUT_PROFILE='native-word-slots-v1'), expected=1,
          diagnostic=b'native-word-slots-v1 refused ReaderScratchPage')
    recovered = emit(fixture + '-legacy-recovery', [source], env)
    require(fixture + '-recovery-equal', recovered == first)

receipt()
execution = 'Darwin execution checked' if base['LANGOS'] == 'macos' else 'Linux execution checked; Darwin emission checked'
print(f'PASS {len(rows)} layout audit checks; {len(comparisons)} complete-byte comparisons; '
      f'{execution}', flush=True)
