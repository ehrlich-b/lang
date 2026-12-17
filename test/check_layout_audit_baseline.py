#!/usr/bin/env python3
"""Prove the audit rejects unverified baselines and a shared legacy IR mutation."""
import argparse
import hashlib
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
parser.add_argument('--baseline-receipt', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
parent = args.output.resolve()
if parent == ROOT or ROOT in parent.parents:
    parser.error('use an output directory outside the checkout')
parent.mkdir(parents=True, exist_ok=True)
out = Path(tempfile.mkdtemp(prefix='baseline-regression-', dir=parent))
compiler = args.compiler.resolve()
baseline = args.baseline_compiler.resolve()
verification = args.baseline_receipt.resolve()
os.chdir(ROOT)


def run(name, command, env=None):
    result = subprocess.run(list(map(str, command)), env=env, capture_output=True, timeout=180)
    (out / (name + '.stdout')).write_bytes(result.stdout)
    (out / (name + '.stderr')).write_bytes(result.stderr)
    return result


audit = [sys.executable, 'test/run_layout_audit.py']
candidate_env = dict(os.environ, COMPILER=str(compiler))


def reject(name, diagnostic, *options):
    dest = out / name
    result = run(name, [*audit, '--output', dest, *options], candidate_env)
    assert result.returncode == 2 and diagnostic in result.stderr, result.stderr
    assert not dest.exists()


# Parsing and receipt validation must fail before audit artifacts are created.
reject('missing-compiler', b'--baseline-compiler', '--baseline-receipt', verification)
reject('missing-receipt', b'--baseline-receipt', '--baseline-compiler', baseline)
duplicate = out / 'candidate-copy'
shutil.copy2(compiler, duplicate)
reject('same-baseline', b'baseline must be different from the candidate',
       '--baseline-compiler', duplicate, '--baseline-receipt', verification)
forwarder = out / 'baseline-forwarder'
invoked = out / 'forwarder-invoked'
forwarder.write_text(f'#!{sys.executable}\n'
                     'import os\nfrom pathlib import Path\nimport sys\n'
                     f'Path({str(invoked)!r}).touch()\n'
                     f'os.execv({str(compiler)!r}, [{str(compiler)!r}, *sys.argv[1:]])\n')
forwarder.chmod(0o755)
reject('forwarding-baseline', b'compiler does not match the baseline verification receipt',
       '--baseline-compiler', forwarder, '--baseline-receipt', verification)
assert not invoked.exists()

untrusted = json.loads(verification.read_bytes())
wrong_revision = out / 'wrong-revision.json'
wrong_revision.write_text(json.dumps(dict(untrusted, source=dict(untrusted['source'], revision='0' * 40))))
reject('wrong-revision', b'expected a clean verification build',
       '--baseline-compiler', baseline, '--baseline-receipt', wrong_revision)

# Rehashing the wrapper and replaying the old version string still fails the
# behavioral control that distinguishes the pre-change compiler from the candidate.
spoof = out / 'spoofing-baseline'
spoof.write_text(f'#!{sys.executable}\n'
                 'import os\nimport sys\n'
                 'if sys.argv[1:] == ["version"]:\n'
                 f'    sys.stdout.write({untrusted["compiler"]["version"]!r})\n'
                 '    sys.exit(0)\n'
                 f'os.execv({str(compiler)!r}, [{str(compiler)!r}, *sys.argv[1:]])\n')
spoof.chmod(0o755)
spoof_receipt = out / 'spoofing-baseline.json'
untrusted['compiler'].update(bytes=spoof.stat().st_size, sha256=hashlib.sha256(spoof.read_bytes()).hexdigest())
spoof_receipt.write_text(json.dumps(untrusted))
spoofed = run('spoofing-baseline', [*audit, '--baseline-compiler', spoof, '--baseline-receipt', spoof_receipt,
                                    '--output', out / 'spoofing-audit'], candidate_env)
assert spoofed.returncode != 0 and b'baseline-native-profile-unknown: unexpected result' in spoofed.stderr

staging_env = dict(os.environ)
staging_env.pop('BASELINE_COMPILER', None)
staging_env.pop('BASELINE_RECEIPT', None)
staging = run('staging-missing', ['sh', 'test/run_staging.sh', 'P0'], staging_env)
assert staging.returncode != 0 and b'verified pre-change compiler' in staging.stderr
staging = run('staging-missing-receipt', ['sh', 'test/run_staging.sh', 'P0'],
              dict(staging_env, BASELINE_COMPILER=str(baseline)))
assert staging.returncode != 0 and b'trusted pre-change verification receipt' in staging.stderr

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

failed = run('shared-mutation', [*audit, '--baseline-compiler', baseline,
             '--baseline-receipt', verification, '--output', out / 'audit'],
             dict(env, COMPILER=str(wrapper)))
assert failed.returncode != 0 and b'legacy-linux-0-equal-candidate-unset' in failed.stderr
receipt_path, = (out / 'audit').glob('lang-layout-audit-*/receipt.json')
receipt = json.loads(receipt_path.read_text())
assert not receipt['pass_']
assert [r['name'] for r in receipt['rows'] if not r['pass_']] == ['legacy-linux-0-equal-candidate-unset']
print(f'PASS missing or mismatched provenance, forwarding wrappers and shared legacy mutations rejected; artifacts: {out}')
