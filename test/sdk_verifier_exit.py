#!/usr/bin/env python3
"""Exercise check_sdk.py with a tiny archive and controlled comparison children."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parents[1]
BASE = 'f474ed99d884311e77e6958b5f96884ae9932481'
REFUSAL = 'check_sdk.py requires Python without optimization; unset PYTHONOPTIMIZE and omit -O.'


def git(cwd, *args):
    return subprocess.check_output(['git', *args], cwd=cwd).decode().strip()


def stage(work, revision):
    checkout = work / revision
    git(ROOT, 'clone', '--quiet', '--shared', '--no-checkout', str(ROOT), str(checkout))
    git(checkout, 'update-ref', '--no-deref', 'HEAD', revision)
    for name in ('scripts/check_sdk.py', 'scripts/sdk_isolation.py'):
        path = checkout / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(subprocess.check_output(['git', 'show', f'{revision}:{name}'], cwd=ROOT))

    comparison = checkout / 'examples/dsl-compare'
    comparison.mkdir(parents=True)
    (comparison / 'run.py').write_text(
        'import json, os, pathlib, sys\n'
        'sdk = pathlib.Path(sys.argv[sys.argv.index("--sdk") + 1])\n'
        'if (sdk / "payload").read_bytes() != b"tiny SDK\\n":\n'
        '    raise SystemExit("wrong extracted payload")\n'
        'print("comparison child reached with extracted payload", flush=True)\n'
        'exit_code = int(os.environ["SDK_FIXTURE_CHILD_EXIT"])\n'
        'if exit_code:\n'
        '    sys.exit(exit_code)\n'
        'report = pathlib.Path(sys.argv[sys.argv.index("--report") + 1])\n'
        'report.write_text(json.dumps({"arms": {"lang-sdk": {"clean_to_binary_seconds": 0}}}))\n'
    )
    (comparison / 'check.py').write_text('print("comparison validation reached")\n')
    return checkout


def archive_fixture(work, revision):
    payload = b'tiny SDK\n'
    sdk_json = json.dumps({'commit': revision, 'files': {
        'payload': {'sha256': hashlib.sha256(payload).hexdigest(), 'bytes': len(payload)},
    }}).encode()
    archive = work / f'{revision}.tar.xz'
    with tarfile.open(archive, 'w:xz') as tar:
        for name, contents in (('sdk.json', sdk_json), ('payload', payload)):
            member = tarfile.TarInfo(f'lang-tiny-x86_64-linux/{name}')
            member.size = len(contents)
            tar.addfile(member, io.BytesIO(contents))
    return archive


def run(work, checkout, archive, mode, case, *, exit_code, digest_passed, diagnostic=''):
    area = work / f'{checkout.name}-{mode}-{case}'
    receipt_dir = area / 'input'
    receipt_dir.mkdir(parents=True)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    claimed = digest
    if case == 'bad-digest':
        claimed = ('0' if digest[0] != '0' else '1') + digest[1:]
    receipt = receipt_dir / 'sdk-package.json'
    receipt_text = json.dumps({
        'head': checkout.name, 'archive': str(archive), 'sha256': claimed,
    })
    receipt.write_text(receipt_text)

    scratch = area / 'scratch'
    child_exit = '7' if case == 'bad-child' else '0'
    env = dict(os.environ, SDK_FIXTURE_CHILD_EXIT=child_exit)
    env.pop('PYTHONOPTIMIZE', None)
    flags = ['-O'] if mode == 'flag' else []
    if mode == 'env':
        env['PYTHONOPTIMIZE'] = '1'
    command = [sys.executable, *flags, '-B', 'scripts/check_sdk.py', 'compare',
               '--evidence', str(receipt_dir), '--scratch', str(scratch), '--tools', str(area / 'tools')]
    optimize_env = 'PYTHONOPTIMIZE=1' if mode == 'env' else '-u PYTHONOPTIMIZE'
    print(f'\n{checkout.name} {case}: env {optimize_env} '
          f'SDK_FIXTURE_CHILD_EXIT={child_exit} {shlex.join(command)} (cwd {checkout})')
    print(f'Archive SHA-256: {digest}; receipt SHA-256 claim: {claimed}')
    result = subprocess.run(command, cwd=checkout, env=env, capture_output=True, text=True, timeout=10)
    outputs = sorted(str(p.relative_to(area)) for p in area.rglob('*'))
    extracted = any(p.endswith('/lang-tiny-x86_64-linux/payload') for p in outputs)
    success_receipt = receipt_dir / 'sdk-comparison.json'
    print(f'Exit: {result.returncode}\nStdout:\n{result.stdout}Stderr:\n{result.stderr}'
          f'Digest check passed: {extracted}\nDirectory contents: {outputs}\n'
          f'Success receipt present: {success_receipt.exists()}')

    assert result.returncode == exit_code, result
    assert diagnostic in result.stderr, result.stderr
    assert extracted == digest_passed
    assert ('comparison child reached with extracted payload' in result.stdout) == digest_passed
    assert ('comparison validation reached' in result.stdout) == (exit_code == 0)
    assert success_receipt.exists() == (exit_code == 0)
    assert receipt.read_text() == receipt_text
    if diagnostic == REFUSAL:
        assert outputs == ['input', 'input/sdk-package.json']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('baseline', 'optimized', 'normal'))
    parser.add_argument('--scratch', type=Path, required=True)
    args = parser.parse_args()
    args.scratch.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='sdk-verifier-', dir=args.scratch.resolve()))
    head = git(ROOT, 'rev-parse', 'HEAD')
    revisions = {'baseline': [BASE], 'optimized': [BASE, head], 'normal': [head]}[args.mode]
    for revision in revisions:
        checkout = stage(work, revision)
        archive = archive_fixture(work, revision)
        if args.mode == 'normal':
            run(work, checkout, archive, 'normal', 'matching', exit_code=0, digest_passed=True)
            run(work, checkout, archive, 'normal', 'bad-digest', exit_code=1, digest_passed=False,
                diagnostic="assert sha(archive) == package['sha256']")
            run(work, checkout, archive, 'normal', 'bad-child', exit_code=1, digest_passed=True,
                diagnostic="'exit_code': 7")
        else:
            for mode in ('flag', 'env'):
                if revision == BASE:
                    run(work, checkout, archive, mode, 'bad-digest', exit_code=0, digest_passed=True)
                else:
                    run(work, checkout, archive, mode, 'bad-digest', exit_code=1, digest_passed=False,
                        diagnostic=REFUSAL)


if __name__ == '__main__':
    main()
