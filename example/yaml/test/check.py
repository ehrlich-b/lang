#!/usr/bin/env python3
"""Compile YAML cases to native executables and check their output or refusal."""

import argparse
from bisect import bisect_right
from collections import Counter
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


CASE_ID = re.compile(r"[A-Z0-9]{4}")
CRASH = re.compile(
    rb"segmentation fault|sigsegv|sigabrt|core dumped|"
    rb"llvm error|broken (?:module|function)|verification failed|"
    rb"PLEASE submit a bug report|Assertion .* failed|\baborted\b",
    re.IGNORECASE,
)
# Use the renderer's pinned Unicode widths on every Python version.
WIDTH_TABLE = Path(__file__).resolve().parents[3] / "std/reader_diagnostic_width.lang"
WIDE_RANGES = tuple(
    (int(first), int(last or first))
    for first, last in re.findall(
        rb"if value (?:==|>=) (\d+)(?: && value <= (\d+))? \{ return 2; \}",
        WIDTH_TABLE.read_bytes(),
    )
)


def documents(data):
    """Read the suite's concatenated JSON values, including scalar documents."""

    def reject_constant(value):
        raise ValueError(f"non-JSON numeric constant {value}")

    decoder = json.JSONDecoder(
        parse_int=Decimal, parse_float=Decimal, parse_constant=reject_constant
    )
    text = data.decode("utf-8")
    values = []
    pos = 0
    while pos < len(text):
        next_value = re.match(r"[ \t\r\n]*", text[pos:]).end() + pos
        if next_value == len(text):
            return values
        value, pos = decoder.raw_decode(text, next_value)
        if pos < len(text) and text[pos] not in " \t\r\n":
            raise ValueError("JSON documents must be whitespace-separated")
        values.append(value)
    return values


def equivalent(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            equivalent(actual[key], value) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            equivalent(a, e) for a, e in zip(actual, expected)
        )
    return actual == expected


def execute(argv):
    try:
        return subprocess.run(argv, capture_output=True, timeout=15, check=False)
    except subprocess.TimeoutExpired as exc:
        return subprocess.CompletedProcess(argv, 124, exc.stdout or b"", exc.stderr or b"")


def crashed(result):
    return (
        result.returncode < 0
        or result.returncode in (124, 134, 139)
        or CRASH.search(result.stderr) is not None
    )


def display_column(prefix):
    column = 0
    for char in prefix.decode("utf-8", errors="surrogateescape"):
        if char == "\t":
            column += 8 - column % 8
        elif not "\udc80" <= char <= "\udcbf":
            value = ord(char)
            index = bisect_right(WIDE_RANGES, (value, 0x10FFFF)) - 1
            column += 2 if index >= 0 and value <= WIDE_RANGES[index][1] else 1
    return column


def located(source, result):
    diagnostic = re.compile(
        rb"^" + re.escape(os.fsencode(source)) + rb":([1-9]\d*):([1-9]\d*): \S"
    )
    lines = result.stderr.split(b"\n")
    source_lines = source.read_bytes().split(b"\n")
    for header, snippet, caret in zip(lines, lines[1:], lines[2:]):
        match = diagnostic.match(header)
        marker = re.fullmatch(rb"([ \t]*)\^+", caret)
        if not match or not marker:
            continue
        line, column = map(int, match.groups())
        if line > len(source_lines):
            continue
        source_line = source_lines[line - 1]
        offset = column - 1
        if offset > len(source_line) or snippet != source_line.removesuffix(b"\r"):
            continue
        if offset < len(source_line) and 0x80 <= source_line[offset] <= 0xBF:
            continue
        if len(marker[1].expandtabs(8)) == display_column(snippet[:offset]):
            return True
    return False


def suite_cases(root):
    # The data release also has name/ and tags/ indexes. The ID directories
    # are canonical and their numbered descendants are distinct inputs.
    for entry in sorted(root.iterdir()):
        if entry.is_dir() and CASE_ID.fullmatch(entry.name):
            yield from sorted(entry.rglob("in.yaml"))


def check(compiler, root, suite):
    counts = Counter()
    sources = list(suite_cases(root) if suite else sorted(root.glob("*.yaml")))
    with tempfile.TemporaryDirectory(prefix="yaml-check-") as tmp:
        for case_number, source in enumerate(sources):
            counts["visited"] += 1
            ident = source.parent.relative_to(root).as_posix() if suite else source.stem
            if suite:
                expected = source.with_name("in.json")
                error = source.with_name("error")
            else:
                expected = source.with_suffix(".json")
                error = source.with_suffix(".error")
            has_json = expected.is_file()
            has_error = error.is_file()
            if not has_json and not has_error:
                counts["skipped"] += 1
                print(f"SKIP {ident}")
                continue
            counts["json"] += has_json
            counts["error"] += has_error
            program = Path(tmp) / str(case_number)
            result = execute([compiler, source, "--emit=native", "-o", program])
            status = []
            compiler_crash = crashed(result)
            is_located = result.returncode != 0 and located(source, result)
            if compiler_crash:
                counts["crash"] += 1
                status.append("crash or timeout")
            elif result.returncode:
                if is_located:
                    counts["error_pass"] += has_error
                    status.append("error pass" if has_error else "rejected")
                else:
                    counts["unlocated"] += 1
                    status.append("unlocated rejection")
            elif has_error:
                status.append("error miss")

            if has_json and result.returncode == 0:
                run = execute([program])
                if crashed(run):
                    counts["crash"] += 1
                    status.append("native crash or timeout")
                elif run.returncode:
                    status.append(f"native exit {run.returncode}")
                else:
                    try:
                        matches = equivalent(documents(run.stdout), documents(expected.read_bytes()))
                    except (ValueError, ArithmeticError):
                        matches = False
                    counts["json_pass"] += matches
                    status.append("json pass" if matches else "json mismatch")
                    if not matches and not suite:
                        print(f"  expected {expected.read_bytes()!r}\n  received {run.stdout!r}")

            print(f"{ident}: {', '.join(status)}")
            if (compiler_crash or (result.returncode and not is_located)
                    or (not suite and result.returncode and has_json)):
                print(result.stderr.decode("utf-8", errors="backslashreplace"), end="")
    print(f"CASES visited {counts['visited']} skipped {counts['skipped']} "
          f"crashes {counts['crash']} unlocated {counts['unlocated']}")
    print(f"TOTAL json {counts['json_pass']}/{counts['json']} "
          f"error {counts['error_pass']}/{counts['error']}")
    threshold = 70 if suite else 100
    return not (
        counts["crash"] or counts["unlocated"] or
        not counts["json"] or not counts["error"] or
        counts["json_pass"] * 100 < threshold * counts["json"] or
        counts["error_pass"] * 100 < threshold * counts["error"] or
        (not suite and (counts["error"] < 5 or counts["skipped"]))
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("--suite", type=Path)
    args = parser.parse_args()
    root = args.suite or Path(__file__).resolve().parent
    if not root.is_dir():
        parser.error(f"input directory does not exist: {root}")
    return 0 if check(args.compiler.resolve(), root.resolve(), args.suite is not None) else 1


if __name__ == "__main__":
    raise SystemExit(main())
