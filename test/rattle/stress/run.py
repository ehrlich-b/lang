#!/usr/bin/env python3
"""Generate, compile and verify native Rattle programs under resource limits."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import limits


def programs():
    for size in (1000, 2000, 5000, 10000):
        yield f"lines-{size}", "let x = 0\n" + "set x = x+1\n" * (size-2) + "say x\n", f"{size-2}\n"
    functions = "".join(f"fn f{i}(x: Int) -> Int = x + {i}\n" for i in range(2000))
    yield "functions-2000", functions + "say f1999(f0(1))\n", "2000\n"
    yield "expr-1000", "say " + "(1+" * 1000 + "2" + ")" * 1000 + "\n", "1002\n"
    cases = " | ".join(f"C{i}(x: Int)" for i in range(200))
    match = " | ".join(f"C{i}(x) -> x + {i}" for i in range(200))
    yield "kind-200", f"kind K = {cases}\nsay match C199(2) with {match} end\n", "201\n"
    closures = "let x = 42\nlet f = " + "\\ -> " * 1000 + "x\nsay f" + "()" * 1000
    yield "closures-1000", closures, "42\n"
    handlers = "".join(f"catch E{i}(x) -> resume x+1 in\n" for i in range(500))
    requests = "".join(f"shake E{i}(" for i in range(500))
    yield "handlers-500", "say " + handlers + requests + "0" + ")" * 500 + "\nend" * 500, "500\n"
    yield "loop-1M", "let n = 0\nwhile n < 1000000 do set n = n+1 end\nsay n", "1000000\n"
    yield "roundtrips-1M", """say catch Next(x) -> resume x+1 in
  let n = 0
  while n < 1000000 do
    set n = shake Next(n)
  end
  n
end
""", "1000000\n"
    yield "recursion", "fn loop(n: Int) -> Int = 1 + loop(n+1)\nsay loop(0)\n", None
    yield "overflow", """say 9223372036854775807 + 1
say -9223372036854775808 - 1
say 4611686018427387904 * 4
say -(-9223372036854775808)
""", "-9223372036854775808\n9223372036854775807\n0\n-9223372036854775808\n"
    yield "div-min", "say -9223372036854775808 / -1\nsay -9223372036854775808 % -1\n", "-9223372036854775808\n0\n"
    literal = "a" * (1 << 20)
    yield "literal-1MiB", f'say "{literal}"\n', literal + "\n"
    yield "unicode", 'say "🌿 Δοκιμή 世界" # ñ\nsay "é" == "é"\n', "🌿 Δοκιμή 世界\nfalse\n"
    yield "crlf", 'let x = 7 # first\r\nwhile x > 5 do\r\nsay x\r\nset x = x-1\r\nend\r\n', "7\n6\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    limits.cap()
    with tempfile.TemporaryDirectory(prefix="rattle-stress-") as folder:
        work = Path(folder)
        compiler = limits.compiler(args.compiler, work)
        binary = work / "program"
        times = {}
        seen = set()
        failed = 0
        print("case             build_s build_MiB   run_s run_MiB outcome", flush=True)
        for name, text, output in programs():
            seen.add(name)
            if args.cases and name not in args.cases:
                continue
            source = work / f"{name}.rattle"
            source.write_bytes(text.encode())
            print(f"{name:16}", end=" ", flush=True)
            try:
                build = limits.run([compiler, source, "--emit=native", "-o", binary], 300)
                print(f"{build.seconds:7.3f} {build.mib:9.1f}", end=" ", flush=True)
                build.check_returncode()
                if name.startswith("lines-"):
                    times[int(name.split("-")[1])] = build.seconds
                result = limits.run([binary], 300)
                print(f"{result.seconds:7.3f} {result.mib:7.1f}", end=" ")
                if output is None:
                    expected = (1, b"", f"{source}:1:4: stack limit exceeded\n".encode())
                else:
                    expected = (0, output.encode(), b"")
                if (result.returncode, result.stdout, result.stderr) != expected:
                    raise ValueError(f"exit {result.returncode}, stdout {result.stdout[:100]!r}, stderr {result.stderr[:200]!r}")
            except subprocess.CalledProcessError as error:
                print(f"FAIL compile exit {error.returncode} {error.stderr[:500]!r}", flush=True)
                failed += 1
            except (ValueError, subprocess.TimeoutExpired) as error:
                print(f"FAIL {error}", flush=True)
                failed += 1
            else:
                print("PASS" if output is not None else "PASS located stack limit", flush=True)
        if set(args.cases) - seen:
            parser.error(f"unknown cases {set(args.cases) - seen}")
        if len(times) >= 2:
            base = min(times)
            for size, seconds in times.items():
                print(f"{size/base:g}x lines: {seconds/times[base]:.2f}x build time ({seconds*1e6/size:.1f} us/line)")
        return int(failed != 0)


if __name__ == "__main__":
    sys.exit(main())
