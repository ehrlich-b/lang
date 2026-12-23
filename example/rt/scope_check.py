#!/usr/bin/env python3
"""Check that docs/ANTHROPIC-RATTLE.md assigns every example program of the snapshot exactly once.

usage: scope_check.py SNAPSHOT [PAGE]
"""
from collections import Counter
from pathlib import Path
import re
import sys

COMMIT = "3237c149"
PAGE = Path(__file__).resolve().parents[2] / "docs/ANTHROPIC-RATTLE.md"
# The page leaves this off the front of a program's folder.
SHORT = "tests/"
VERDICTS = ("In the subset", "Waits")


def snapshot_examples(snapshot):
    """Every folder with a program: name on the page -> the file its crate starts from.

    A program is a crate with a `main`. `by_hand` is the exception: the snapshot
    calls its libraries worked examples, though none of them has a `main`.
    """
    root = Path(snapshot) / "rattle"
    found = {}
    for top in ("examples", "tests/programs", "tests/first_programs"):
        for pattern in ("main.rt", "main.rs"):
            for source in sorted((root / top).rglob(f"src/{pattern}")):
                found[source.parent.parent.relative_to(root).as_posix().removeprefix(SHORT)] = source
    for source in sorted((root / "tests/programs/by_hand").rglob("src/lib.rt")):
        found[source.parent.parent.relative_to(root).as_posix().removeprefix(SHORT)] = source
    return found


def read_page(page):
    """The table's rows, as (verdict, programs, reason)."""
    rows = []
    for line in Path(page).read_text().splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 3 and cells[0] in VERDICTS:
            rows.append((cells[0], re.findall(r"`([^`]+)`", cells[1]), cells[2]))
    return rows


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    page = Path(sys.argv[2]) if len(sys.argv) == 3 else PAGE
    examples, rows = snapshot_examples(sys.argv[1]), read_page(page)
    listed = Counter(name for _, names, _ in rows for name in names)
    problems = [f"not on the page: {name}" for name in examples if name not in listed]
    problems += [f"not in the snapshot: {name}" for name in listed if name not in examples]
    problems += [f"listed {n} times: {name}" for name, n in listed.items() if n > 1]
    problems += [f"no reason given: {' '.join(names)}" for _, names, reason in rows if not reason]
    problems += [f"a row with no program: {reason}" for _, names, reason in rows if not names]
    if COMMIT not in page.read_text():
        problems.append(f"the page does not name the snapshot's commit, {COMMIT}")
    if not examples:
        problems.append(f"no example program under {sys.argv[1]}/rattle")
    for problem in problems:
        print(problem)
    counts = Counter()
    for verdict, names, _ in rows:
        counts[verdict] += len(names)
    print(f"{len(examples)} example programs in the snapshot, {sum(listed.values())} on the page: "
          f"{counts['In the subset']} in the subset, {counts['Waits']} wait, {len(problems)} problems")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
