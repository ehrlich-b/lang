#!/usr/bin/env python3
"""Prove the audit rejects a missing baseline and a shared legacy IR mutation."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--compiler', type=Path, required=True)
parser.add_argument('--baseline-compiler', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
parent = args.output.resolve()
if parent == ROOT or ROOT in parent.parents:
    parser.error('use an output directory outside the checkout')
parent.mkdir(parents=True, exist_ok=True)
out = Path(tempfile.mkdtemp(prefix='baseline-regression-', dir=parent))
compiler = args.compiler.resolve()
baseline = args.baseline_compiler.resolve()
os.chdir(ROOT)


def run(name, command, env=None):
    result = subprocess.run(list(map(str, command)), env=env, capture_output=True, timeout=180)
    (out / (name + '.stdout')).write_bytes(result.stdout)
    (out / (name + '.stderr')).write_bytes(result.stderr)
    return result


# Parsing must fail before the compiler can run or audit artifacts are created.
missing = run('missing', [sys.executable, 'test/run_layout_audit.py', '--output', out / 'missing'],
              dict(os.environ, COMPILER=str(out / 'nonexistent-compiler')))
assert missing.returncode == 2 and b'--baseline-compiler' in missing.stderr
assert not (out / 'missing').exists()
duplicate = out / 'candidate-copy'
shutil.copy2(compiler, duplicate)
same = run('same-baseline', [sys.executable, 'test/run_layout_audit.py', '--output', out / 'same',
                           '--baseline-compiler', duplicate], dict(os.environ, COMPILER=str(compiler)))
assert same.returncode == 2 and b'baseline must be different from the candidate' in same.stderr
assert not (out / 'same').exists()
staging_env = dict(os.environ)
staging_env.pop('BASELINE_COMPILER', None)
staging = run('staging-missing', ['sh', 'test/run_staging.sh', 'P0'], staging_env)
assert staging.returncode != 0 and b'verified pre-change compiler' in staging.stderr

# Reproduce a compiler regression that affects unset and explicit legacy alike.
wrapper = out / 'mutating-compiler'
wrapper.write_text(f'#!{sys.executable}\n'
                   'from pathlib import Path\nimport subprocess\nimport sys\n'
                   f'r = subprocess.run([{str(compiler)!r}, *sys.argv[1:]])\n'
                   'if r.returncode == 0 and "-o" in sys.argv:\n'
                   '    p = Path(sys.argv[sys.argv.index("-o") + 1])\n'
                   '    if p.suffix == ".ll":\n'
                   '        with p.open("ab") as f: f.write(b"\\n; shared legacy mutation\\n")\n'
                   'sys.exit(r.returncode)\n')
wrapper.chmod(0o755)
env = dict(os.environ, LANGBE='llvm', LANGOS='linux' if sys.platform == 'linux' else 'macos',
           LANG_CACHE=str(out / 'cache'))
env.pop('LANG_ROOT', None)
env.pop('LANG_LAYOUT_PROFILE', None)
variants = []
for profile in ('unset', 'bootstrap-internal-v1'):
    selected = dict(env)
    if profile != 'unset':
        selected['LANG_LAYOUT_PROFILE'] = profile
    ir = out / (profile + '.ll')
    r = run(profile, [wrapper, 'test/layout/equivalence.lang', '-o', ir], selected)
    assert r.returncode == 0
    variants.append(ir.read_bytes())
assert variants[0] == variants[1]
r = run('baseline', [baseline, 'test/layout/equivalence.lang', '-o', out / 'baseline.ll'], env)
assert r.returncode == 0 and variants[0] != (out / 'baseline.ll').read_bytes()

failed = run('shared-mutation', [sys.executable, 'test/run_layout_audit.py',
             '--baseline-compiler', baseline, '--output', out / 'audit'],
             dict(env, COMPILER=str(wrapper)))
assert failed.returncode != 0 and b'legacy-linux-0-equal-candidate-unset' in failed.stderr
receipt_path, = (out / 'audit').glob('lang-layout-audit-*/receipt.json')
receipt = json.loads(receipt_path.read_text())
assert not receipt['pass_']
assert [r['name'] for r in receipt['rows'] if not r['pass_']] == ['legacy-linux-0-equal-candidate-unset']
print(f'PASS missing baseline, candidate copy and identical mutated legacy variants rejected; artifacts: {out}')
