"""Run the existing Tariff comparison fixtures through their native Lang arm."""
import os
from pathlib import Path
import subprocess
import tempfile


EXAMPLE = Path("examples/dsl-compare")
FIXTURES = EXAMPLE / "fixtures"


def run(command, **kwargs):
    return subprocess.run(command, check=True, timeout=60, **kwargs)


def main():
    with tempfile.TemporaryDirectory(prefix="lang-tariff-") as directory:
        work = Path(directory)
        env = {**os.environ, "LANGBE": "llvm", "LANG_CACHE": str(work / "cache")}
        ir = work / "reader.ll"
        frontend = work / "tariff"
        run(["out/lang_next", EXAMPLE / "lang/tariff.lang", "-o", ir], env=env)
        run(["clang", "-O2", ir, "-o", frontend])
        cases = {
            "precedence": (0, 7), "operators": (1, 7), "baseline": (4, 14),
            "functions": (4, 5), "decimal": (0, -23),
            **{f"comments/{name}": (0, 10) for name in ("lf", "crlf", "cr", "mixed")},
        }
        for name, (argument, expected) in cases.items():
            source = FIXTURES / (name + ".tariff")
            ast = work / "guest.ast"
            ast.write_bytes(run([frontend, source], capture_output=True).stdout)
            program = work / "program"
            run(["out/lang_next", "--from-ast", ast, "--ast-source", source, "-o", ir], env=env)
            run(["clang", "-O2", ir, EXAMPLE / "harness.c", "-o", program])
            actual = run([program, str(argument)], capture_output=True).stdout
            if actual != f"{expected}\n".encode():
                raise AssertionError((source, actual, expected))
            print(f"PASS Tariff {source.name}: {expected}")
        for path in sorted((FIXTURES / "invalid").glob("*.tariff")):
            result = subprocess.run([frontend, path], capture_output=True, timeout=30)
            if result.returncode != 1 or result.stdout or not result.stderr:
                raise AssertionError((path, result))
            print(f"PASS Tariff {path.name}: rejected")


if __name__ == "__main__":
    main()
