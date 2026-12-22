#!/usr/bin/env python3
"""Seeded front-end fuzzing. Each input gets a fresh, bounded reader process."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import time

import limits

HERE = Path(__file__).resolve().parent
READER = HERE.parents[1] / "example/rattle"
TOKENS = (r'fn kind let set do end say while if then else true false match with '
          r'shake catch in resume rattle 1 0 2 Int Bool Str Unit x Ask x1 _ + - * / '
          r'% ( ) = == != < > >= <= && || ! | : -> , \ # ; " \'').split()
TOKENS += ["🌿", "ñ", "世", "\t", "\r", "\n", "\r\n", " ", "   ", "0" * 40,
           "9223372036854775808", '"text"', '"a\\n"', "/*", "*/", "\\"]


def generate(rng, corpus, index):
    token = lambda: rng.choice(TOKENS)
    if index % 4 == 0:
        return "random", "".join(token() + rng.choice(("", " ", "\n"))
                                 for _ in range(rng.randrange(1, 100)))
    if index % 4 == 1:
        # Exercise the checker and lowering as well as early lexer exits.
        value = str(rng.randint(-999, 999))
        for _ in range(rng.randrange(1, 8)):
            value = rng.choice([f"({value} + {rng.randrange(50)})", f"do {value} end",
                                f"if {token()} then 1 else {value}", f"(\\x -> x)({value})",
                                f"catch A(x) -> resume x in shake A({value}) end",
                                f"({value} {token()} 0)", f"!({value})"])
        return "structured", rng.choice(("", "rattle 1\r\n")) + "say " + value
    text = rng.choice(corpus)
    for _ in range(rng.randint(1, 5)):
        i = rng.randrange(len(text) + 1)
        j = i + rng.randrange(min(16, len(text) - i) + 1)
        other = rng.choice(corpus)
        k = rng.randrange(len(other))
        piece = rng.choice(["", token(), text[i:j] * rng.randrange(2, 8),
                            other[k:k+rng.randrange(1, 48)], chr(rng.randrange(1, 128))])
        text = text[:i] + piece + text[j:]
    return "mutated", text


def identity(files):
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def check(compiler, path, ir, text):
    data = text.encode()
    path.write_bytes(data)
    result = limits.run([compiler, path, "--emit=llvm", "-o", ir], timeout=5)
    if result.returncode == 0:
        if result.stderr or b"define i64 @main(" not in ir.read_bytes():
            raise ValueError(f"incomplete emission: {result.stderr[:300]!r}")
        return "compiled"
    match = re.fullmatch(re.escape(os.fsencode(path)) + rb":([1-9][0-9]*):([1-9][0-9]*): [^\n]+\n",
                         result.stderr)
    if result.returncode != 1 or result.stdout or not match:
        raise ValueError(f"exit {result.returncode}, {result.stderr[:300]!r}")
    line, column = map(int, match.groups())
    lines = re.split(rb"\r\n?|\n", data)
    if line > len(lines) or column > len(lines[line-1]) + 1:
        raise ValueError(f"diagnostic outside input: {result.stderr[:300]!r}")
    return "located"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--seed", type=int, default=1221)
    parser.add_argument("--seconds", type=int, default=1800)
    parser.add_argument("--cases", type=int, help="fixed count instead of duration")
    parser.add_argument("--verify-log", type=Path, help="also verify a full campaign for these sources")
    args = parser.parse_args()
    if args.seconds <= 0 or (args.cases is not None and args.cases <= 0):
        parser.error("choose a positive duration or count")
    limits.cap()
    inputs = sorted(HERE.glob("*/*.rattle"))
    corpus = [p.read_text() for p in inputs]
    fingerprint = identity([*READER.glob("*.lang"), *inputs, HERE / "limits.py", Path(__file__)])
    if args.verify_log:
        records = [json.loads(line) for line in args.verify_log.read_text().splitlines()]
        last = records[-1]
        if (len(records) < 30 or last["seconds"] < 1800 or last["seed"] != args.seed
                or last["sources"] != fingerprint or not last["finished"]
                or min(last[k] for k in ("compiled", "located", "mutated", "random", "structured")) < 1
                or last["compiled"] + last["located"] != last["cases"]):
            sys.exit("missing, incomplete or stale campaign")
        print("Verified full campaign", last)
    rng = random.Random(args.seed)
    with tempfile.TemporaryDirectory(prefix="rattle-fuzz-") as folder:
        work = Path(folder)
        compiler = limits.compiler(args.compiler, work)
        path, ir = work / "input.rattle", work / "output.ll"
        counts = Counter()
        start = time.monotonic()
        checkpoint = 60
        digest = hashlib.sha256()
        while True:
            i = counts["cases"]
            category, text = generate(rng, corpus, i)
            try:
                outcome = check(compiler, path, ir, text)
            except (OSError, ValueError, subprocess.TimeoutExpired) as error:
                sys.exit(f"seed {args.seed}, index {i}, {text!r}: {error}")
            counts.update([category, outcome, "cases"])
            digest.update(text.encode() + b"\0" + outcome.encode())
            elapsed = time.monotonic() - start
            done = counts["cases"] >= args.cases if args.cases else elapsed >= args.seconds
            if elapsed >= checkpoint or done:
                print(json.dumps(dict(counts, seconds=round(elapsed, 3), seed=args.seed,
                                      sources=fingerprint, trace=digest.hexdigest(),
                                      finished=done)), flush=True)
                checkpoint += 60
            if done:
                break


if __name__ == "__main__":
    main()
