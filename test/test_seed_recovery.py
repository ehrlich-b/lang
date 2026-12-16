#!/usr/bin/env python3
"""Exercise bootstrap entry points with disposable roots and a recording clang."""
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'scripts'))
import seed_set

CURRENT = ROOT / seed_set.CURRENT
NATIVE = 'compiler_macos.ll' if platform.system() == 'Darwin' else 'compiler_linux.ll'
FOREIGN = next(name for name in seed_set.TRIPLES if name != NATIVE)


class SeedRecovery(unittest.TestCase):
    def fixture(self, *omit):
        tmp = tempfile.TemporaryDirectory(dir=os.environ.get('LANG_TEST_TMPDIR'))
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.seeds = self.work / seed_set.CURRENT
        shutil.copytree(CURRENT, self.seeds, ignore=shutil.ignore_patterns(*omit))
        shutil.copy(ROOT / 'Makefile', self.work)
        shutil.copytree(ROOT / 'scripts', self.work / 'scripts', ignore=shutil.ignore_patterns('__pycache__'))
        clang = self.work / 'clang'
        clang.write_text('#!/bin/sh\necho "$@" >> "$CLANG_CALLS"\nexit 97\n')
        clang.chmod(0o755)
        # Read the real committed blobs while keeping the fixture's index private.
        git_dir = subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True)
        self.env = dict(os.environ, GIT_DIR=git_dir.strip(), GIT_WORK_TREE=str(self.work),
                        GIT_INDEX_FILE=str(self.work / 'index'), PUBLISH_BOOTSTRAP='0',
                        LANG_VERIFY_CACHE=str(self.work / 'verify-cache'),
                        LANG_NATIVE_CACHE=str(self.work / 'native-cache'),
                        PATH=str(self.work) + os.pathsep + os.environ['PATH'],
                        CLANG_CALLS=str(self.work / 'calls'), PYTHONOPTIMIZE=str(sys.flags.optimize))
        for key in ('MAKEFLAGS', 'MAKEFILES', 'MFLAGS', 'GNUMAKEFLAGS', 'MAKEOVERRIDES', 'CLANG'):
            self.env.pop(key, None)

    def make(self, target, *args):
        result = subprocess.run(['make', '-j2', target, *args], cwd=self.work, env=self.env,
                                text=True, capture_output=True, timeout=15)
        for path in ('calls', 'out', 'native-cache', 'verify-cache', 'std/os.lang'):
            self.assertFalse((self.work / path).exists(), f'{target} created {path}: {result}')
        return result

    def refused(self, target, member, reason, *args):
        result = self.make(target, *args)
        self.assertNotEqual(result.returncode, 0, result)
        diagnostic = next((line for line in result.stderr.splitlines() if line.startswith('seed preflight:')), '')
        self.assertIn(member, diagnostic, result)
        self.assertIn(reason, diagnostic, result)
        print(target, *args, diagnostic)

    def test_retained(self):
        self.fixture()
        before = seed_set.verify(self.seeds, seed_set.RETAINED)
        result = self.make('seed-preflight')
        self.assertEqual(result.returncode, 0, result)
        self.assertEqual(before, seed_set.read_set(self.seeds))
        print(result.stdout.strip())

    def test_one_byte(self):
        for name in (NATIVE, FOREIGN, seed_set.AST):
            with self.subTest(name=name):
                self.fixture()
                data = (self.seeds / name).read_bytes()
                (self.seeds / name).write_bytes(b'!' + data[1:])
                self.refused('bootstrap-verify', name, 'SHA-256')

    def test_wrong_header(self):
        for name, triple in seed_set.TRIPLES.items():
            with self.subTest(name=name):
                self.fixture()
                path = self.seeds / name
                path.write_bytes(path.read_bytes().replace(triple, b'wrong-target', 1))
                self.refused('_verify-complete', name, 'target triple')

    def test_missing_foreign(self):
        self.fixture(FOREIGN)
        self.refused('init', FOREIGN, 'missing')

    def test_extra(self):
        self.fixture()
        (self.seeds / '.COMMIT.next').write_text('interrupted')
        self.refused('bootstrap', '.COMMIT.next', 'unexpected')

    def test_linked_reader(self):
        self.fixture('lang_reader')
        (self.seeds / 'lang_reader').symlink_to(CURRENT / 'lang_reader', target_is_directory=True)
        self.refused('bootstrap-verify', 'lang_reader', 'links forbidden')

    def test_linked_member(self):
        self.fixture(FOREIGN)
        (self.seeds / FOREIGN).symlink_to(CURRENT / FOREIGN)
        self.refused('init', FOREIGN, 'links forbidden')

    def test_non_regular_commit(self):
        self.fixture('COMMIT')
        os.mkfifo(self.seeds / 'COMMIT')
        self.refused('bootstrap-verify', 'COMMIT', 'regular file')

    def test_empty_member(self):
        self.fixture()
        (self.seeds / seed_set.AST).write_bytes(b'')
        self.refused('init', seed_set.AST, 'empty')

    def test_stale_commit(self):
        self.fixture()
        (self.seeds / 'COMMIT').write_text('123abcd\n')
        self.refused('bootstrap-verify', 'COMMIT', 'disagrees')

    def test_metadata(self):
        digest = (CURRENT / 'PROVENANCE').read_text().splitlines()[1]
        for old, new, reason in [
                (digest, digest + '\n' + digest, 'duplicate sha256'),
                ('bootstrap_from: f532c0d', 'bootstrap_from: unknown', 'bootstrap_from'),
                ('llvm_fixed_point: true', 'llvm_fixed_point: false', 'llvm_fixed_point'),
                ('ast_fixed_point: true', 'ast_fixed_point: false', 'ast_fixed_point'),
                ('cross_target_objects: true', 'cross_target_objects: false', 'cross_target_objects'),
                ('compiler_linux binary', 'compiler_macos binary', 'test_suite'),
                ('lines: 39', 'lines: 38', 'newline count'),
                ('09:54:26Z', '09:54:27Z', 'pinned inventory')]:
            with self.subTest(reason=reason):
                self.fixture()
                path = self.seeds / 'PROVENANCE'
                path.write_text(path.read_text().replace(old, new))
                self.refused('bootstrap-verify', 'PROVENANCE', reason)

    def test_external_inventory(self):
        self.fixture()
        path = self.seeds / 'PROVENANCE'
        padded = path.read_bytes().replace(b'lines: 39', b'lines:       39')
        expected = dict(seed_set.RETAINED, PROVENANCE={'bytes': len(padded),
                                                       'sha256': hashlib.sha256(padded).hexdigest()})
        path.write_bytes(padded)
        self.assertEqual(seed_set.verify(self.seeds, expected), expected)
        with self.assertRaisesRegex(ValueError, 'external'):
            seed_set.verify(self.seeds, None)
        self.refused('seed-preflight', 'PROVENANCE', 'pinned inventory')

    def test_rewritten_foreign_hash(self):
        self.fixture()
        path = self.seeds / FOREIGN
        replacement = path.read_bytes() + b'; other producer\n'
        path.write_bytes(replacement)
        provenance = self.seeds / 'PROVENANCE'
        digest = hashlib.sha256(replacement).hexdigest()
        provenance.write_text(provenance.read_text().replace(seed_set.RETAINED[FOREIGN]['sha256'], digest))
        self.assertEqual(seed_set.read_set(self.seeds)[FOREIGN]['sha256'], digest)
        self.refused('bootstrap-verify', FOREIGN, 'pinned inventory')

    def test_qualification_overrides(self):
        self.fixture()
        (self.work / 'seed.ll').write_bytes((self.seeds / NATIVE).read_bytes())
        for target in ('bootstrap', 'bootstrap-verify', '_verify-complete'):
            with self.subTest(target=target):
                self.refused(target, 'BOOTSTRAP_LL', 'native member', 'BOOTSTRAP_LL=seed.ll')
        self.refused('init', 'BOOTSTRAP_LL', 'native member', f'BOOTSTRAP_LL=bootstrap/current/{FOREIGN}')
        self.refused('bootstrap-verify', 'BOOTSTRAP_FROM', 'COMMIT', 'BOOTSTRAP_FROM=123abcd')
        self.refused('bootstrap-verify', 'BOOTSTRAP_LL', 'override', f'BOOTSTRAP_LL=bootstrap/current/{NATIVE}')
        self.refused('_verify-complete', 'BOOTSTRAP_FROM', 'override', 'BOOTSTRAP_FROM=2a57efe')


if __name__ == '__main__':
    unittest.main()
