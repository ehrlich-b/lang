#!/usr/bin/env python3
"""Judge every C file in a folder: cases.py FOLDER. Exit 0 only if all are the same as gcc."""
import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    run.tool_arguments(parser)
    args = parser.parse_args(argv)
    sources = sorted(args.folder.resolve().glob("*.c"))
    if not sources:
        print(f"no C files in {args.folder}", file=sys.stderr)
        return 1
    same = 0
    with tempfile.TemporaryDirectory(prefix="c-diff-tools-") as directory:
        tools = run.snapshot(args, directory)
        for source in sources:
            with tempfile.TemporaryDirectory(prefix="c-diff-") as temporary:
                verdict = run.judge(source, Path(temporary), tools)
            same += verdict.status == "same"
            print(f"{verdict.status:14} {source.name} {verdict.reason} "
                  f"{verdict.detail.split(chr(10))[0][:200]}".rstrip())
    print(f"{same} of {len(sources)} same")
    return int(same != len(sources))


if __name__ == "__main__":
    sys.exit(main())
