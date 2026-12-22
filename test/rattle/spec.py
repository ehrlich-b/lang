#!/usr/bin/env python3
"""Check the reference's examples and the independent interpreter."""
from pathlib import Path
import re

from ref.eval import evaluate
from limits import cap


def main():
    cap()
    spec = Path("example/rattle/SPEC.md")
    lines = spec.read_text().splitlines()
    rules = 0
    examples = set()
    for number, line in enumerate(lines, 1):
        linked = []
        for link in re.findall(r"\]\(([^)#]+)(?:#[^)]+)?\)", line):
            target = spec.parent / link
            if not target.exists():
                raise ValueError(f"{spec}:{number}: broken link {link}")
            if target.suffix == ".rattle":
                if not target.with_suffix(".expected").is_file():
                    raise ValueError(f"no golden file for {link}")
                examples.add(target)
                linked.append(target.parent.name)
        if line.startswith("| ") and not line.startswith(("| Rule |", "| Token or", "| Production |")):
            if not {"accepted", "rejected"}.intersection(linked):
                raise ValueError(f"{spec}:{number}: missing rule example")
            rules += 1
    if not rules:
        raise ValueError("missing rule tables")
    print(f"{rules} illustrated rules, {len(examples)} linked fixtures")
    names = ("arith comments fizzbuzz int_bounds labels mutual nested_match shadow "
             "shapes text tree").split()
    for name in names:
        source = Path("test/rattle/accepted") / (name + ".rattle")
        if evaluate(source.read_text()) != source.with_suffix(".expected").read_bytes():
            raise ValueError(f"interpreter mismatch for {source}")
    print(f"interpreter matched {len(names)} independent golden outputs")


if __name__ == "__main__":
    main()
