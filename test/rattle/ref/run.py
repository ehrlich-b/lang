#!/usr/bin/env python3
"""Differential testing against the independent source interpreter."""
import argparse
import hashlib
from pathlib import Path
import random
import sys
import tempfile
import time

from eval import evaluate

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import limits


def program(rng, index):
    # Every script is standalone. Distinct global names and a lexical block
    # also allow compilation in batches without changing name resolution.
    pick = rng.choice
    kinds = ("Int", "Bool", "Str")
    number = lambda: str(pick([rng.randint(-1000000, 1000000), 0, 1, -1,
                               2**63 - 1, -(2**63), rng.getrandbits(63)]))
    leaf = {"Int": lambda: pick([number(), "x", "y", "i"]),
            "Bool": lambda: pick(["true", "false", "flag"]),
            "Str": lambda: pick(['"🌿"', '"a\\tb"', '"#"', "'a'", '""', "s"])}

    def expr(kind, depth):
        if depth <= 0 or rng.randrange(5) == 0:
            return leaf[kind]()
        sub = lambda t: expr(t, depth - 1)
        form = rng.randrange(8)
        if form == 0:
            return f"(if {sub('Bool')} then {sub(kind)} else {sub(kind)})"
        if form == 1:
            return f"(do let x = x + {number()}\n{sub(kind)} end)"
        if form == 2:
            return f"(do set x = x + {number()}\n{sub(kind)} end)"
        if kind == "Str":
            return f"(if {sub('Int')} < y then {sub(kind)} else {sub(kind)})"
        if kind == "Int":
            if form == 3:
                return f"bend{index}({sub(kind)}, {sub(kind)})"
            if form == 4:
                return f"(-{sub(kind)})"
            if form == 5:
                divisor = pick([-1, 1, -7, 31, 2**63 - 1, -(2**63)])
                return f"({sub(kind)} {pick(['/', '%'])} {divisor})"
            return f"({sub(kind)} {pick('+-*')} {sub(kind)})"
        if form == 3:
            return f"(!{sub(kind)})"
        if form == 4:
            return f"({sub('Int')} {pick(['<', '>', '<=', '>='])} {sub('Int')})"
        if form == 5:
            return f"({sub(kind)} {pick(['&&', '||'])} {sub(kind)})"
        operand = pick(kinds)
        return f"({sub(operand)} {pick(['==', '!='])} {sub(operand)})"

    lines = [f"fn bend{index}(a: Int, b: Int) -> Int = a {pick('+-')} b * {number()}",
             "do", f"let x = {number()}", f"let y = {number()}", "let i = 0",
             "let s = \"🌿\"", f"let flag = {pick(['true', 'false'])}"]
    if rng.randrange(2):
        lines += [f"while i < {rng.randint(1, 4)} do", f"set y = {expr('Int', 2)}",
                  "set i = i + 1", "end"]
    if rng.randrange(3) == 0:
        lines.insert(0, f"kind K{index} = V{index}(n: Int, ok: Bool) | E{index}")
        variant = pick([f"V{index}({expr('Int', 2)}, flag)", f"E{index}"])
        lines += [f"say match {variant} with V{index}(n, ok) -> if ok then n else -n | E{index} -> y end"]
    lines += ["say " + expr(pick(kinds), rng.randrange(2, 5)),
              "say " + expr("Int", 3), "say x + y * i", "end"]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=1221)
    parser.add_argument("--count", type=int, default=10000)
    parser.add_argument("--batch", type=int, default=1, help="standalone scripts per native build")
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--expect-trace", help="require the same transcript as a previous run")
    args = parser.parse_args()
    if args.batch <= 0 or args.count <= 0:
        parser.error("positive count and batch size required")
    limits.cap()
    digest = hashlib.sha256()
    start = time.monotonic()
    print(f"seed={args.seed} count={args.count} batch={args.batch}", flush=True)
    with tempfile.TemporaryDirectory(prefix="rattle-ref-") as folder:
        work = Path(folder)
        compiler = limits.compiler(args.compiler, work)
        source, binary = work / "cases.rattle", work / "cases"
        for low in range(0, args.count, args.batch):
            high = min(low + args.batch, args.count)
            programs = [program(random.Random(args.seed + i), i) for i in range(low, high)]
            outputs = [evaluate(p) for p in programs]
            expected = b"".join(outputs)
            module = ("rattle 1\n" if (low // args.batch) % 2 else "") + "".join(programs)
            source.write_text(module)
            build = limits.run([compiler, source, "--emit=native", "-o", binary])
            if build.returncode:
                sys.exit(f"build failed at {low}:{high}\n{module}\n{build.stderr!r}")
            result = limits.run([binary])
            if result.returncode or result.stderr or result.stdout != expected:
                sys.exit(f"mismatch at {low}:{high}\n{module}\nexpected {expected!r}\ngot {result!r}")
            # Hash the individual source/output pairs, independent of batching.
            for text, output in zip(programs, outputs, strict=True):
                digest.update(text.encode() + b"\0" + output)
            if high % 500 == 0 or high == args.count:
                print(f"{high} passed in {time.monotonic() - start:.1f}s", flush=True)
    if args.expect_trace and digest.hexdigest() != args.expect_trace:
        sys.exit(f"transcript changed: {digest.hexdigest()}")
    print(f"{args.count} programs, {(args.count + args.batch - 1)//args.batch} native builds, "
          f"0 mismatches, trace {digest.hexdigest()}")


if __name__ == "__main__":
    main()
