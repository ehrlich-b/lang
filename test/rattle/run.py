#!/usr/bin/env python3
"""Build Rattle and compare native output and located diagnostics byte for byte."""
import argparse
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile

from limits import cap, compiler as build_compiler, run


def readme_examples(work):
    doc = Path("example/rattle/README.md").read_text()
    examples = re.findall(r"^```rattle\n(.*?)^```$", doc, re.M | re.S)
    if len(examples) != 5 or len(doc.split()) >= 300:
        raise ValueError("expected five Rattle examples in under 300 words")
    folder = work / "readme"
    folder.mkdir()
    for i, example in enumerate(examples, 1):
        (folder / f"readme_{i}.rattle").write_text(example)
    return folder


def check_failure(result, source, expected):
    status = 1
    wanted = os.fsencode(source) + b":" + expected
    if source.parent.name == "runtime" and expected == b"SIGFPE\n":
        status = -signal.SIGFPE
        wanted = b""
    if result.returncode != status or result.stdout or result.stderr != wanted:
        raise ValueError(f"expected status {status} and stderr {wanted!r}, got {result}")


def check(compiler, source, expected, work):
    binary = work / source.stem
    if source.parent.name == "rejected":
        # Stop before linking so the only message is the reader diagnostic.
        result = run([compiler, source, "--emit=llvm", "-o", binary.with_suffix(".ll")])
        check_failure(result, source, expected)
        return

    build = run([compiler, source, "--emit=native", "-o", binary])
    if build.returncode:
        raise ValueError(build.stderr.decode(errors="replace"))
    with binary.open("rb") as stream:
        if stream.read(4) != b"\x7fELF":
            raise ValueError("expected a native Linux executable")
    result = run([binary])
    if source.parent.name == "runtime":
        check_failure(result, source, expected)
        return
    if result.returncode or result.stderr:
        raise ValueError(f"program failed: {result}")
    if result.stdout != expected:
        raise ValueError(f"output mismatch, expected {expected!r}, got {result.stdout!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, help="use an existing Rattle compiler")
    parser.add_argument("--fixtures", type=Path, default=Path("test/rattle"))
    parser.add_argument("cases", nargs="*", help="only run these fixture names")
    args = parser.parse_args()
    cap()
    with tempfile.TemporaryDirectory(prefix="rattle-") as folder:
        work = Path(folder)
        compiler = build_compiler(args.compiler, work)
        passed = {}
        failed = 0
        seen = set()
        groups = {"accepted": 33, "rejected": 26, "runtime": 4, "readme": 5}
        suites = [(args.fixtures, group, n) for group, n in groups.items()]
        if args.fixtures == Path("test/rattle"):
            for group, minimum in (("accepted", 1), ("rejected", 2), ("runtime", 1)):
                suites.append((args.fixtures / "v1", group, minimum))
        for root, group, minimum in suites:
            passed.setdefault(group, 0)
            fixtures = root / group
            sources = fixtures
            if group == "readme":
                if args.cases and not any(case.startswith("readme_") for case in args.cases):
                    continue
                sources = readme_examples(work)
            paths = sorted(sources.glob("*.rattle"))
            if not args.cases and len(paths) < minimum:
                parser.error(f"expected at least {minimum} {group} programs")
            for path in paths:
                if args.cases and path.stem not in args.cases:
                    continue
                seen.add(path.stem)
                try:
                    expected = (fixtures / f"{path.stem}.expected").read_bytes()
                    check(compiler, path, expected, work)
                    # A header must preserve the output of the complete
                    # unversioned positive corpus, including the README.
                    if root == Path("test/rattle") and group in ("accepted", "readme"):
                        explicit = work / path.name
                        explicit.write_bytes(b"rattle 1\n" + path.read_bytes())
                        check(compiler, explicit, expected, work)
                except (OSError, ValueError, subprocess.TimeoutExpired) as error:
                    print(f"FAIL {path}\n{error}", file=sys.stderr)
                    failed += 1
                else:
                    print(f"PASS {path}")
                    passed[group] += 1
        if set(args.cases) - seen:
            parser.error(f"unknown cases: {sorted(set(args.cases) - seen)}")
        print(f"{passed['accepted']} native programs, {passed['rejected']} diagnostics, "
              f"{passed['runtime']} runtime errors, {passed['readme']} README examples, {failed} failed")
        return int(failed != 0)


if __name__ == "__main__":
    sys.exit(main())
