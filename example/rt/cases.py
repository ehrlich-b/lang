#!/usr/bin/env python3
"""Run the reader's own programs in cases/ against their expected output.

rustc wrote each NAME.expected: the program's standard output, then its exit status.
Each program in cases/refused/ says in its first comment what the reader has to refuse.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import sys
import tempfile

from run import REFUSED_AT_RUN, REFUSAL, build_lang, lang_compiler, run

CASES = Path(__file__).resolve().parent / "cases"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--compiler", type=Path, help="use this build of the reader")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rt-cases-") as folder:
        work = Path(folder)
        compiler = lang_compiler(args.compiler, work)

        def check(source):
            binary = work / source.stem
            problem = build_lang(compiler, source, binary)
            status, out, err = (None, b"", problem[1]) if problem else run([binary], 60)
            if source.parent.name == "refused":
                wanted = re.search(r"^// refused: (.*)$", source.read_text(), re.M).group(1)
                if not problem and status != REFUSED_AT_RUN:
                    return f"it ran, with status {status}"
                named = REFUSAL.search(err)
                return None if named and named.group().endswith(wanted) else f"wanted {wanted!r}, got {err!r}"
            if problem:
                return problem[1]
            got = out + f"[status {status}]\n".encode()
            return None if got == source.with_suffix(".expected").read_bytes() else f"got {got!r}"

        sources = sorted(CASES.rglob("*.rt"))
        with ThreadPoolExecutor(4) as pool:
            failures = [(source, why) for source, why in zip(sources, pool.map(check, sources)) if why]
    for source, why in failures:
        print(f"FAIL {source.relative_to(CASES)}: {why}")
    print(f"{len(sources)} cases, {len(failures)} failed")
    return int(bool(failures) or not sources)


if __name__ == "__main__":
    sys.exit(main())
