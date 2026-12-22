#!/usr/bin/env python3
"""Check failures that would make large or non-text golden files."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import limits
from run import check


def cases():
    yield "accepted", "unary", "say " + "!" * 1000 + "true", "true"
    yield "accepted", "shared_type", (
        "let f0 = \\a -> a\n" +
        "".join(f"let f{i} = \\x -> if true then f{i-1} else x\n" for i in range(1, 36))
        + "say 42"), "42"
    yield "rejected", "nested_if", "say " + "if true then " * 500 + "1" + " else 0" * 500, (
        "1:1565: branches nested too deeply")
    yield "rejected", "nested_and", "say " + "true && (" * 500 + "true" + ")" * 500, (
        "1:1090: branches nested too deeply")
    yield "rejected", "parentheses", "say " + "(" * 60000 + "0" + ")" * 60000, (
        "1:3077: syntax nested too deeply")
    yield "rejected", "left_spine", "say " + "1+" * 12000 + "2", (
        "1:4102: expression tree too deep")
    yield "rejected", "long_name", "say " + "x" * 1048576, "1:5: name longer than 1024 bytes"
    yield "rejected", "token_limit", "say 1\n" * 60001, "60001:1: too many tokens"
    yield "rejected", "crlf", "rattle 1\r\nsay 2+\r\n", "2:7: expected an expression after '+' on this line"
    yield "runtime", "request", 'rattle 1\r\n# café\rlet f = \\ -> shake A("é")\r\nf()', (
        "3:20: expected a catch for A")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    limits.cap()
    with tempfile.TemporaryDirectory(prefix="rattle-limits-") as folder:
        work = Path(folder)
        compiler = limits.compiler(args.compiler, work)
        for group, name, text, expected in cases():
            path = work / group / f"{name}.rattle"
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(text.encode())
            check(compiler, path, (expected + "\n").encode(), work)
            print("PASS", name, flush=True)

        for byte, error in ((b"\x00", "unexpected NUL byte"), (b"\xff", "invalid UTF-8")):
            path = work / "malformed.rattle"
            path.write_bytes('rattle 1\r\nsay "é'.encode() + byte + b'"')
            result = limits.run([sys.executable, "example/rattle/compile.py", path, "--emit=llvm",
                                 "-o", work / "malformed.ll"], env=dict(os.environ, RATTLE=str(compiler)))
            wanted = f"{path}:2:8: {error}\n".encode()
            if (result.returncode, result.stdout, result.stderr) != (1, b"", wanted):
                sys.exit(f"{error}: {result!r}")
            print("PASS", error)


if __name__ == "__main__":
    main()
