#!/usr/bin/env python3
"""Read and validate a bootstrap seed set before any tool probe or receipt reuse."""
import argparse
from datetime import datetime
import hashlib
import io
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys


CURRENT = Path('bootstrap/current')
AST = 'lang_reader/source.ast'
TRIPLES = {
    'compiler_linux.ll': b'x86_64-unknown-linux-gnu',
    'compiler_macos.ll': b'arm64-apple-macosx',
}

# Independently retained 2a57efe inventory. Neither a new commit nor a rewritten
# PROVENANCE authorizes changing the roots used for normal builds.
RETAINED = {
    'COMMIT': {'bytes': 8, 'sha256': '19cc00021915a7e389199635b77e0912cfafc1cea060a61bbb212a7b61bf8d3a'},
    'PROVENANCE': {'bytes': 663, 'sha256': 'dded0b236e65670eaab84254c2ac4bbc2023898f967dad5b534a4c83d9e76db4'},
    'compiler_linux.ll': {'bytes': 3952017, 'sha256': '4f1a32a23c939fb1b946d69c89f26b9a5d80401a74ba51505394cbc160bdf95a'},
    'compiler_macos.ll': {'bytes': 3951959, 'sha256': 'd6d9351e91091e3707f00a1a7551d2a8d210042974f469634ca61f534e22cea9'},
    AST: {'bytes': 2272, 'sha256': 'd4094003f8b2a43ea8b66693f9ee84ea21d553ff2413e9ff4aaf52866afd03f6'},
}


def record(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def check_names(where, names, expected):
    missing = set(expected) - set(names)
    extra = set(names) - set(expected)
    if missing:
        raise ValueError(f'{where}/{min(missing)}: missing member')
    if extra:
        raise ValueError(f'{where}/{min(extra)}: unexpected member')


def check_directory(path, names):
    if not stat.S_ISDIR(path.lstat().st_mode):
        raise ValueError(f'{path}: expected directory, links forbidden')
    check_names(path, [child.name for child in path.iterdir()], names)


def check_metadata(commit, provenance, inventory, lines):
    # Parse exactly the Makefile writer's ordered records, including BSD wc padding.
    revision = r'[0-9a-f]{7,40}(?:-dirty)?'
    if not re.fullmatch(revision + r'\n', commit):
        raise ValueError('COMMIT: malformed revision')
    fields = iter(provenance.split('\n'))

    def field(label, pattern):
        line = next(fields, '')
        if line.startswith('  sha256:') and not label.endswith(' sha256'):
            raise ValueError('PROVENANCE: duplicate sha256 record')
        match = re.fullmatch(pattern, line)
        if not match:
            raise ValueError(f'PROVENANCE: missing, duplicate or malformed {label}')
        return match.group(1) if match.groups() else None

    def literal(text):
        field(text.strip(), re.escape(text))

    def payload(name):
        literal(name + ':')
        digest = field(name + ' sha256', r'  sha256: ([0-9a-f]{64})')
        if digest != inventory[name]['sha256']:
            raise ValueError(f'{name}: SHA-256 differs from PROVENANCE')

    for name in TRIPLES:
        payload(name)
    built = field('built_by', f'built_by: ({revision})')
    field('bootstrap_from', f'bootstrap_from: ({revision})')
    timestamp = field('built_at', r'built_at: (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)')
    try:
        datetime.strptime(timestamp, '%Y-%m-%dT%H:%M:%SZ')
    except ValueError as error:
        raise ValueError('PROVENANCE: invalid built_at') from error
    source = field('source_commit', f'source_commit: ({revision})')
    if commit[:-1] != built or built != source:
        raise ValueError('COMMIT: disagrees with PROVENANCE built_by or source_commit')
    literal('verification:')
    literal('  llvm_fixed_point: true (kernel2.ll === kernel3.ll)')
    literal('  ast_fixed_point: true (reader_ast1 === reader_ast2)')
    literal('  cross_target_objects: true (linux x86_64 and macos arm64)')
    producer = field('native_link', r'  native_link: true \(compiler_(linux|macos)\)')
    literal(f'  test_suite: true (ran on compiler_{producer} binary)')
    payload(AST)
    count = field('lines', r'  lines:[ \t]+([0-9]+)')
    if count != str(lines):
        raise ValueError(f'{AST}: newline count differs from PROVENANCE')
    if list(fields) != ['']:
        raise ValueError('PROVENANCE: trailing records or missing final newline')


def read_set(directory):
    """Validate structure and internal consistency, returning a relative inventory."""
    root = Path(directory)
    check_directory(root, ['COMMIT', 'PROVENANCE', *TRIPLES, 'lang_reader'])
    check_directory(root / 'lang_reader', ['source.ast'])
    inventory = {}
    metadata = {}
    for name in ('COMMIT', 'PROVENANCE', *TRIPLES, AST):
        path = root / name
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError(f'{name}: expected regular file, links forbidden')
        if not info.st_size:
            raise ValueError(f'{name}: empty file')
        if name in ('COMMIT', 'PROVENANCE') and info.st_size > 4096:
            raise ValueError(f'{name}: oversized metadata')
        data = path.read_bytes()
        inventory[name] = record(data)
        if name in TRIPLES:
            module = io.BytesIO(data)
            module.readline()
            if module.readline() != b'target triple = "' + TRIPLES[name] + b'"\n':
                raise ValueError(f'{name}: incorrect target triple on line 2')
        elif name == AST:
            lines = data.count(b'\n')
        else:
            try:
                metadata[name] = data.decode('ascii')
            except UnicodeError as error:
                raise ValueError(f'{name}: non-ASCII metadata') from error
    check_metadata(metadata['COMMIT'], metadata['PROVENANCE'], inventory, lines)
    return inventory


def compare(inventory, expected, where):
    if not isinstance(expected, dict):
        raise ValueError(f'{where}: expected external five-file inventory')
    check_names(where, expected, inventory)
    # Report a substituted payload before the metadata rewritten to describe it.
    for name in (*TRIPLES, AST, 'COMMIT', 'PROVENANCE'):
        if inventory[name] != expected[name]:
            raise ValueError(f'{where}/{name}: size or SHA-256 differs from pinned inventory')


def verify(directory, expected):
    """Compare with an independent inventory supplied by the caller (e.g. a producer manifest)."""
    inventory = read_set(directory)
    compare(inventory, expected, directory)
    return inventory


def committed_inventory():
    tree = 'HEAD:bootstrap/current'
    entries = subprocess.check_output(['git', 'ls-tree', '-rtz', tree])
    objects = {}
    for entry in entries.rstrip(b'\0').split(b'\0'):
        description, name = entry.split(b'\t', 1)
        mode, kind, oid = description.split()
        if name == b'lang_reader' and kind == b'tree':
            continue
        if kind != b'blob' or mode not in (b'100644', b'100755'):
            raise ValueError(f'{tree}/{name!r}: expected regular file')
        objects[name.decode()] = oid
    check_names(tree, objects, RETAINED)
    return {name: record(subprocess.check_output(['git', 'cat-file', 'blob', oid]))
            for name, oid in objects.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['current'])
    parser.add_argument('--member', required=True)
    parser.add_argument('--parent', required=True)
    parser.add_argument('--external-init', action='store_true')
    parser.add_argument('--member-override', action='store_true')
    parser.add_argument('--parent-override', action='store_true')
    args = parser.parse_args()
    member = Path(args.member)
    if args.external_init and CURRENT.absolute() not in member.absolute().parents and (
            CURRENT.resolve() not in member.resolve().parents):
        return
    if CURRENT.parent.is_symlink():
        raise ValueError('bootstrap: linked directory forbidden')
    inventory = verify(CURRENT, RETAINED)
    compare(committed_inventory(), RETAINED, 'HEAD:bootstrap/current')
    host = {('Linux', 'x86_64'): 'compiler_linux.ll',
            ('Darwin', 'arm64'): 'compiler_macos.ll'}.get((platform.system(), platform.machine()))
    if not host or args.member != str(CURRENT / host):
        raise ValueError(f'BOOTSTRAP_LL: expected native member {host}, got {args.member!r}')
    if args.member_override:
        raise ValueError('BOOTSTRAP_LL: seed override forbidden for current set')
    if record((args.parent + '\n').encode()) != inventory['COMMIT']:
        raise ValueError('BOOTSTRAP_FROM: rebuild parent differs from COMMIT')
    if args.parent_override:
        raise ValueError('BOOTSTRAP_FROM: parent override forbidden for current COMMIT')
    print(f'Verified five bootstrap seeds at {args.parent} ({host})')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'seed preflight: {error}')
