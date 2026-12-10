#!/usr/bin/env python3
"""Exercise versioned SDK acceptance using real archives and native programs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

from sdk_isolation import isolate

ROOT = Path(__file__).resolve().parents[1]
BASE = 'dc228a8a74f9c1fa63cf82915afc5d2a0d4d3d5c'
PREVIOUS = '40ee449957b87cc32054fd9fa9b07014c9eaf8d6'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


class Check:
    def __init__(self, args):
        self.evidence = args.evidence.resolve()
        self.scratch = args.scratch.resolve()
        self.tools = args.tools.resolve()
        assert not self.evidence.is_relative_to(ROOT) and not self.scratch.is_relative_to(ROOT)
        self.evidence.mkdir(parents=True, exist_ok=True)
        self.scratch.mkdir(parents=True, exist_ok=True)
        self.work = Path(tempfile.mkdtemp(prefix='sdk-proof-', dir=self.scratch))
        self.head = git('rev-parse', 'HEAD')
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('LANG') and k != 'VERIFY_CASE'}
        self.env.update(PATH=str(self.tools / 'llvm/bin') + ':/usr/bin:/bin',
                        LANGBE='llvm', LANGOS='linux', TMPDIR=str(self.work),
                        PYTHONDONTWRITEBYTECODE='1', HOME=str(self.work))
        self.rows = []

    def call(self, args, *, cwd=None, expected=0, isolated=False, env=None, output=None):
        args = [str(a) for a in args]
        cwd = cwd or self.work
        start = time.perf_counter()
        preexec = None
        if isolated:
            preexec = lambda: isolate([self.work, '/dev'],
                                     ['/usr', '/bin', '/lib', '/lib64', '/etc', '/proc', self.tools])
        result = subprocess.run(args, cwd=cwd, env=env or self.env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                preexec_fn=preexec, timeout=180)
        row = dict(command=args, cwd=str(cwd), exit_code=result.returncode,
                   seconds=time.perf_counter() - start, isolated=isolated,
                   stdout=result.stdout.decode(errors='replace'), stderr=result.stderr.decode(errors='replace'))
        self.rows.append(row)
        if output:
            output.write_bytes(result.stdout)
            row.update(output=str(output), output_sha256=sha(output))
        print(json.dumps(row), flush=True)
        assert result.returncode == expected, row
        return result

    def write(self, name, **extra):
        path = self.evidence / name
        path.write_text(json.dumps(dict(version=1, head=self.head, host=platform.node(),
                                        commands=self.rows, **extra), indent=2) + '\n')
        print(path)

    def package(self):
        outputs = []
        for name in ('one', 'two'):
            out = self.work / name
            self.call([sys.executable, ROOT / 'scripts/package_sdk.py', '--output', out])
            archive, = out.glob('*.tar.xz')
            receipt, = out.glob('*.receipt.json')
            data = json.loads(receipt.read_text())
            assert data['commit'] == self.head and data['tools']['clang'].startswith('clang version 23.1.5')
            assert data['archive']['sha256'] == sha(archive)
            assert data['archive']['bytes'] == archive.stat().st_size
            outputs.append((archive, receipt))
        assert outputs[0][0].read_bytes() == outputs[1][0].read_bytes(), 'archives differ'
        target = self.evidence / 'sdk-artifacts' / self.head
        target.mkdir(parents=True, exist_ok=True)
        # Retain one release archive and both receipts, never the source snapshots.
        saved = target / outputs[0][0].name
        if saved.exists():
            assert saved.read_bytes() == outputs[0][0].read_bytes()
        else:
            shutil.copyfile(outputs[0][0], saved)
        for i, (archive, receipt) in enumerate(outputs, 1):
            shutil.copyfile(receipt, target / f'build-{i}.receipt.json')
            log, = receipt.parent.glob('*.build.log')
            shutil.copyfile(log, target / f'build-{i}.log')
        self.write('sdk-package.json', archive=str(saved), sha256=sha(saved),
                   byte_identical=True, receipt_directory=str(target))

    def extract(self, archive=None):
        if archive is None:
            package = json.loads((self.evidence / 'sdk-package.json').read_text())
            assert package['head'] == self.head
            archive = Path(package['archive'])
            assert sha(archive) == package['sha256']
        self.call(['/usr/bin/tar', '-xJf', archive, '-C', self.work])
        sdk, = self.work.glob('lang-*-x86_64-linux')
        with tarfile.open(archive) as tar:
            assert not any('/bootstrap/' in m.name or '/.git/' in m.name for m in tar)
        data = json.loads((sdk / 'sdk.json').read_text())
        assert data['commit'] == self.head
        for p, meta in data['files'].items():
            assert sha(sdk / p) == meta['sha256'], p
            assert (sdk / p).stat().st_size == meta['bytes']
        self.env['PATH'] = str(sdk / 'bin') + ':' + self.env['PATH']
        return sdk

    def scaffold(self, archive):
        sdk = self.extract(archive)
        consumer = self.work / 'consumer'
        consumer.mkdir()
        probe = self.call([sys.executable, '-c', 'import sys; open(sys.argv[1]).close()',
                           ROOT / 'src/project_scaffold.lang'],
                          cwd=consumer, expected=1, isolated=True)
        assert b'PermissionError' in probe.stderr
        assert 'LANG_ROOT' not in self.env
        launcher = sdk / 'bin/lang'
        create = [launcher, 'new', 'language', 'parcel']
        self.call(create, cwd=consumer, isolated=True)
        project = consumer / 'parcel'
        expected = {'reader.lang', 'runtime.lang', 'project.lang-project', 'policy.parcel',
                    'syntax.parcel', 'semantic.parcel', 'tests.json', 'cases.json', 'check.py', 'README.md'}
        assert {path.name for path in project.iterdir()} == expected
        original = {name: sha(project / name) for name in sorted(expected)}
        self.call([launcher, 'project', 'check', 'parcel/project.lang-project'],
                  cwd=consumer, isolated=True)
        before_retry = {name: sha(project / name) for name in original}
        assert before_retry == original, 'project check modified the scaffold'
        refusal = self.call(create, cwd=consumer, expected=1, isolated=True)
        assert b'destination may exist' in refusal.stderr
        after_retry = {name: sha(project / name) for name in original}
        assert after_retry == before_retry, 'repeat creation modified the scaffold'
        self.write('scaffold.txt', status='PASS', archive_sha256=sha(archive), lang_root_unset=True,
                   generated_sha256=original, after_retry_sha256=after_retry)

    def missing(self):
        sdk = self.extract()
        consumer = self.work / 'stranger'
        consumer.mkdir()
        # The checkout is invisible to all consumer subprocesses. Prove the
        # boundary with actual failed opens, including the preserved seed.
        for forbidden in (ROOT / 'README.md', ROOT / 'bootstrap/current/compiler_linux.ll'):
            self.call([sys.executable, '-c',
                       'import sys; open(sys.argv[1]).read()', forbidden],
                      cwd=consumer, expected=1, isolated=True)
            assert 'PermissionError' in self.rows[-1]['stderr']
        self.call(['lang', 'new', 'reader', 'tiny'], cwd=consumer, isolated=True)
        clang_only = self.work / 'clang-only'
        clang_only.mkdir()
        (clang_only / 'clang').symlink_to(shutil.which('clang', path=self.env['PATH']))
        for tool, path in (('clang', str(sdk / 'bin')),
                           ('ld', str(sdk / 'bin') + ':' + str(clang_only))):
            no_tool = dict(self.env, PATH=path)
            assert shutil.which(tool, path=path) is None
            if tool == 'ld':
                assert shutil.which('clang', path=path)
            for command in (['lang', 'compiler', 'tiny', 'tiny.lang', '-o', 'tinyc'],
                            ['lang', 'run', 'tiny.lang', 'answer.tiny']):
                result = self.call(command, cwd=consumer, isolated=True, env=no_tool, expected=127)
                message = result.stderr.decode()
                assert len(message.splitlines()) == 1 and message.startswith(f'Error: {tool} is required;')
                assert 'apt install' in message and not result.stdout
        assert not (consumer / 'tinyc').exists()
        self.write('sdk-missing-tools.json', status='PASS')

    def project(self, baseline):
        # Keep build snapshots outside the directory allowed to consumer commands.
        builds = Path(tempfile.mkdtemp(prefix='sdk-project-builds-', dir=self.scratch))
        revisions = []
        if baseline:
            source = builds / 'baseline'
            self.call(['git', 'clone', '--quiet', ROOT, source])
            self.call(['git', 'checkout', '--quiet', '--detach', baseline], cwd=source)
            revisions.append(('base', source, git('rev-parse', baseline), False))
        revisions.append(('candidate', ROOT, self.head, True))

        def author_project(label):
            directory = self.work / label
            shutil.copytree(ROOT / 'example/shipping', directory / 'example/shipping')
            for name in ('home', 'tmp'):
                (directory / name).mkdir()
            env = dict(PATH=self.env['PATH'], HOME=str(directory / 'home'),
                       TMPDIR=str(directory / 'tmp'), LC_ALL='C')
            return directory, env

        archives = []
        for label, source, commit, has_runner in revisions:
            out = builds / label / 'package'
            self.call([sys.executable, source / 'scripts/package_sdk.py', '--output', out], cwd=source)
            archive, = out.glob('*.tar.xz')
            receipt, = out.glob('*.receipt.json')
            metadata = json.loads(receipt.read_text())
            assert metadata['commit'] == commit
            checksum = sha(archive)
            assert metadata['archive']['sha256'] == checksum
            with tarfile.open(archive) as tar:
                members = [name for name in tar.getnames() if name.endswith('/std/project_tests.py')]
            saved = self.evidence / 'sdk-project-artifacts' / label
            saved.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(archive, saved / archive.name)
            shutil.copyfile(receipt, saved / receipt.name)
            record = dict(label=label, commit=commit, archive=str(saved / archive.name),
                          sha256=checksum, helper_members=members)
            archives.append(record)
            print(json.dumps(record), flush=True)
            directory, env = author_project(label)
            self.call(['tar', '-xJf', archive, '-C', directory])
            sdk = directory / archive.name.removesuffix('.tar.xz')
            helper = sdk / 'std/project_tests.py'
            assert bool(members) == helper.is_file() == has_runner, record
            if has_runner:
                assert sha(helper) == metadata['files']['std/project_tests.py']['sha256']
            for checkout in {ROOT, source}:
                denied = self.call(['python3', '-c', 'import sys; open(sys.argv[1]).read()',
                                    checkout / 'README.md'], cwd=directory, env=env,
                                   isolated=True, expected=1)
                assert b'PermissionError' in denied.stderr
            command = [sdk / 'bin/lang', 'test', '--project', 'example/shipping/project.lang-project']
            result = self.call(command, cwd=directory, env=env, isolated=True,
                               expected=0 if has_runner else 2)
            if has_runner:
                assert {line for line in result.stdout.splitlines() if line.startswith(b'PASS ')} == {
                    b'PASS policy', b'PASS reordered', b'PASS syntax', b'PASS semantic'}
            else:
                assert b"can't open file" in result.stderr and b'/std/project_tests.py' in result.stderr

        (self.evidence / 'installed-tests.txt').write_text(
            json.dumps(dict(archives=archives, commands=self.rows), indent=2) + '\n')

        start = len(self.rows)
        directory, env = author_project('changed-expectation')
        fixtures = directory / 'example/shipping/tests.json'
        original = fixtures.read_bytes()
        suite = json.loads(original)
        policy = next(fixture for fixture in suite['fixtures'] if fixture['name'] == 'policy')
        policy['runs'][0]['stdout'] += 'unexpected\n'
        command += ['--fixture', 'policy']
        try:
            fixtures.write_text(json.dumps(suite))
            failed = self.call(command, cwd=directory, env=env, isolated=True, expected=1)
            assert b'FAIL policy:' in failed.stderr and b'unexpected' in failed.stderr
        finally:
            fixtures.write_bytes(original)
        passed = self.call(command, cwd=directory, env=env, isolated=True)
        assert b'PASS policy' in passed.stdout.splitlines()
        (self.evidence / 'changed-expectation.txt').write_text(
            json.dumps(self.rows[start:], indent=2) + '\n')


    def compare(self):
        sdk = self.extract()
        self.call([sys.executable, ROOT / 'examples/dsl-compare/run.py', '--tools', self.tools,
                   '--sdk', sdk, '--report', self.evidence / 'compare.json'])
        self.call([sys.executable, ROOT / 'examples/dsl-compare/check.py', 'report', '--relocate',
                   '--report', self.evidence / 'compare.json'])
        report = json.loads((self.evidence / 'compare.json').read_text())
        print(json.dumps({arm: row['clean_to_binary_seconds'] for arm, row in report['arms'].items()}))
        self.write('sdk-comparison.json', status='PASS', target_seconds=2,
                   target_met=report['arms']['lang-sdk']['clean_to_binary_seconds'] < 2)

    def policy(self):
        self.call(['git', 'merge-base', '--is-ancestor', BASE, 'HEAD'], cwd=ROOT)
        self.call(['git', 'merge-base', '--is-ancestor', PREVIOUS, 'HEAD'], cwd=ROOT)
        assert os.geteuid() != 0, 'run without root'
        commits = git('log', '--format=%an <%ae>|%cn <%ce>|%s', BASE + '..HEAD').splitlines()
        identity = 'Bryan Ehrlich <ehrlich.bryan@gmail.com>'
        assert commits
        for line in commits:
            author, committer, subject = line.split('|', 2)
            assert author == committer == identity and subject.endswith('.'), line
        assert not git('status', '--porcelain')
        self.write('sdk-policy.json', status='PASS', base=BASE, previous=PREVIOUS, commits=commits,
                   decisions='Native Linux SDK; use existing resource discovery; no kernel or limits changes; no publication; archive journey runs in a separate diskless VM as uid 1000.')

    def docs(self):
        readme = (ROOT / 'README.md').read_text()
        sdk = (ROOT / 'docs/SDK.md').read_text()
        comparison = (ROOT / 'docs/compare-yacc-antlr.md').read_text()
        assert readme.index('tar -xJf') < readme.index('git clone')
        for phrase in ('no public download', 'Clang', 'system C development toolchain', 'Second path'):
            assert phrase in readme, phrase
        for phrase in ('glibc', '23.1.5', 'SHA-256', 'PATH', 'bootstrap seed'):
            assert phrase in sdk, phrase
        assert 'Lang SDK' in comparison and '9.596' in comparison
        self.write('sdk-docs.json', status='PASS', files={p: sha(ROOT / p) for p in
                   ('README.md', 'docs/SDK.md', 'docs/compare-yacc-antlr.md')})


def main():
    # The verification assertions must remain active in every case.
    if sys.flags.optimize:
        sys.exit('check_sdk.py requires Python without optimization; unset PYTHONOPTIMIZE and omit -O.')

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=('package', 'missing', 'scaffold', 'project', 'compare', 'policy', 'docs'))
    parser.add_argument('--archive', type=Path, help='SDK archive for the scaffold case')
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--scratch', type=Path, required=True)
    parser.add_argument('--tools', type=Path, required=True)
    parser.add_argument('--baseline', help='compare the project check with a commit missing the fixture runner')
    args = parser.parse_args()
    if args.baseline and args.case != 'project':
        parser.error('--baseline is only supported by the project check')
    if args.case == 'scaffold':
        if args.archive is None:
            parser.error('scaffold requires --archive')
        Check(args).scaffold(args.archive.resolve())
        return
    if args.archive is not None:
        parser.error('--archive is only used by scaffold')
    check = Check(args)
    if args.case == 'project':
        check.project(args.baseline)
    else:
        getattr(check, args.case)()


if __name__ == '__main__':
    main()
