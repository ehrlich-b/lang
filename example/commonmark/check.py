"""Compile Markdown fixtures to native programs and check their stdout."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from difflib import unified_diff
import json
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
TIMEOUT = 10


def native_output(compiler, directory, index, markdown):
    source = directory / f"example-{index}.md"
    program = directory / f"example-{index}"
    source.write_bytes(markdown.encode("utf-8"))
    for phase, command in (
        ("compile", [compiler, source, "--emit=native", "-o", program]),
        ("run", [program]),
    ):
        try:
            result = subprocess.run(command, capture_output=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            return None, f"{phase} exceeded {TIMEOUT} s"
        except OSError as error:
            return None, f"{phase}: {error}"
        if result.returncode or b"broken module" in result.stderr.lower():
            stderr = result.stderr.decode("utf-8", errors="replace").strip()
            return None, f"{phase} exit {result.returncode}: {stderr}"
        if phase == "compile" and not program.is_file():
            return None, "compile did not produce a native executable"
    try:
        return result.stdout.decode("utf-8"), None
    except UnicodeDecodeError as error:
        return None, f"run produced invalid UTF-8: {error}"


def evaluate(compiler, tests, jobs, normalize, details):
    results = defaultdict(lambda: [0, 0])
    failures = 0
    crashes = 0
    with tempfile.TemporaryDirectory(prefix="commonmark-") as work:
        def run(test):
            return native_output(compiler, Path(work), test["example"], test["markdown"])

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for test, (actual, error) in zip(tests, pool.map(run, tests)):
                section = results[test["section"]]
                section[1] += 1
                name = test.get("name", test["example"])
                if error is not None:
                    crashes += 1
                    print(f"ERROR {name}: {error}")
                    continue
                expected = test["html"]
                if normalize(actual) == normalize(expected):
                    section[0] += 1
                    continue
                failures += 1
                if details:
                    print(f"MISMATCH {name} {test['section']}: {test['markdown']!r}")
                    sys.stdout.writelines(unified_diff(
                        expected.splitlines(keepends=True), actual.splitlines(keepends=True),
                        fromfile="expected", tofile="actual",
                    ))
                    print()
    return results, failures, crashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("--spec", type=Path, help="CommonMark 0.31.2 source directory")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if args.spec is not None:
        spec = args.spec.resolve()
        sys.path.insert(0, str(spec / "test"))
        from normalize import normalize_html
        from spec_tests import get_tests
        tests = get_tests(spec / "spec.txt")
        if len(tests) != 652:
            parser.error(f"expected 652 CommonMark 0.31.2 examples, got {len(tests)}")
        results, failures, crashes = evaluate(
            compiler, tests, args.jobs, normalize_html, args.details
        )
        print(f"Crashes: {crashes}   HTML mismatches: {failures}")
        print("Section | Passed")
        for name, (passed, count) in results.items():
            print(f"{name} | {passed}/{count}")
        passed = sum(section[0] for section in results.values())
        print(f"TOTAL {passed}/652")
        return int(crashes != 0 or passed * 4 < 652 * 3)

    cases = json.loads((HERE / "fixtures.json").read_text(encoding="utf-8"))
    tests = [dict(case, example=index, name=case["section"], section="Fixtures")
             for index, case in enumerate(cases, 1)]
    results, failures, crashes = evaluate(
        compiler, tests, args.jobs, lambda html: html, True
    )
    passed, count = results["Fixtures"]
    print(f"CommonMark fixtures: {passed}/{count}; crashes: {crashes}")
    return int(failures != 0 or crashes != 0 or count < 20)


if __name__ == "__main__":
    sys.exit(main())
