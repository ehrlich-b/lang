#!/usr/bin/env python3
"""Run the native reader against captured or live Zig outputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXPECTED = HERE / "oracle.json"
CORPUS = sorted((HERE / "corpus").glob("*.zig"))
TIME_LIMIT = 45
BUILD_LIMIT = 300
MIN_CASES = 60


def run(command, env, *, timeout=TIME_LIMIT):
    try:
        result = subprocess.run(
            command, cwd=ROOT, env=env, capture_output=True, timeout=timeout,
        )
        return {
            "status": result.returncode,
            "stdout": result.stdout.decode(errors="surrogateescape"),
            "stderr": result.stderr.decode(errors="surrogateescape"),
        }
    except subprocess.TimeoutExpired as error:
        stdout = (error.stdout or b"").decode(errors="surrogateescape")
        stderr = (error.stderr or b"").decode(errors="surrogateescape")
        return {"status": None, "stdout": stdout, "stderr": f"{stderr}\nTimed out after {timeout}s"}


def failed(result):
    status = result["status"]
    return status is None or status < 0 or (
        status in range(128, 192)
        and re.search(r"signal|abort|segmentation fault", result["stderr"], re.I)
        is not None
    )


def normalize(case, result, *, oracle=False):
    # Zig Debug adds implementation-specific stack frames to unhandled errors.
    # Check the diagnostic prefix as well as the exact stdout and exit status.
    if case.stem == "unhandled-error" and oracle:
        first = re.match(r"(cleanup\nerror: Missing\n)", result["stderr"])
        if first:
            return dict(result, stderr=first[1])
    return result


def parallel(items, fn):
    jobs = int(os.environ.get("JOBS", "2"))
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        return list(pool.map(fn, items))


def zig_environment(work, env):
    zig_env = dict(env)
    for scope in ("LOCAL", "GLOBAL"):
        path = work / ("zig-" + scope.lower())
        path.mkdir(exist_ok=True)
        zig_env["ZIG_" + scope + "_CACHE_DIR"] = str(path)
    return zig_env


def read_oracle(zig, env, version):
    def one(path):
        return path.stem, run([zig, "run", str(path)], env)

    raw = dict(parallel(CORPUS, one))
    expected = {}
    for path in CORPUS:
        result = raw[path.stem]
        observed = normalize(path, result, oracle=True)
        stderr = observed["stderr"]
        if failed(result) or path.name + ":" in stderr or re.search(r"^error: (?!Missing$)", stderr, re.M):
            raise SystemExit(f"oracle failed for {path.name}: {result}")
        expected[path.stem] = observed
    return {"version": version, "cases": expected}, raw


def build_reader(compiler, work, env):
    output = work / "zigc"
    command = [
        str(compiler), "compiler", "zig", "example/zig/reader.lang",
        "--runtime", "example/zig/runtime.lang", "-o", str(output),
    ]
    result = run(command, env, timeout=BUILD_LIMIT)
    if result["status"] != 0:
        raise SystemExit(f"reader build failed: {result}")
    return output


def positive(path, reader, work, env):
    output = work / (path.stem + ".elf")
    compiled = run([str(reader), str(path), "--emit=native", "-o", str(output)], env)
    if compiled["status"] != 0:
        return path.stem, {"compile": compiled}
    return path.stem, run([str(output)], env)


def negative(item, reader, env):
    name, expected = item
    path = HERE / "reject" / (name + ".zig")
    result = run([str(reader), str(path)], env)
    location = rf"(?m)^(?:zig|[^\n]*{re.escape(path.name)}):{expected[0]}:{expected[1]}:"
    passed = (
        result["status"] == 1
        and not result["stdout"]
        and re.search(location + r"[^\n]*" + re.escape(expected[2]), result["stderr"])
        is not None
        and re.search(r"(?m)^[ \t]*\^+", result["stderr"]) is not None
    )
    return name, (passed, result)


def main(args, work):
    if len(CORPUS) < MIN_CASES:
        raise SystemExit(f"corpus needs at least {MIN_CASES} cases")
    work.mkdir(parents=True, exist_ok=True)
    tmp = work / "tmp"
    tmp.mkdir(exist_ok=True)
    env = dict(os.environ, TMPDIR=str(tmp), LANG_CACHE=str(work / "lang-cache"),
               LANGBE="llvm")
    oracle_raw = None
    if args.oracle:
        zig = str(args.oracle.resolve())
        zig_env = zig_environment(work, env)
        version = subprocess.check_output([zig, "version"], env=zig_env, text=True).strip()
        expected, oracle_raw = read_oracle(zig, zig_env, version)
        print(f"Oracle Zig {version}: {len(expected['cases'])} executions", flush=True)
    if args.record_oracle:
        EXPECTED.write_text(json.dumps(expected, indent=2) + "\n")
        return 0

    snapshot = json.loads(EXPECTED.read_text())
    if oracle_raw is None:
        expected = snapshot
    elif expected != snapshot:
        raise SystemExit("live Zig results differ from the committed oracle snapshot")
    if set(expected["cases"]) != {path.stem for path in CORPUS}:
        raise SystemExit("oracle inventory differs from the Zig corpus")
    reader = build_reader(args.compiler.resolve(), work, env)
    actual = dict(parallel(CORPUS, lambda path: positive(path, reader, work, env)))
    rejects = json.loads((HERE / "reject" / "expected.json").read_text())
    if set(rejects) != {path.stem for path in (HERE / "reject").glob("*.zig")}:
        raise SystemExit("rejection inventory differs from the manifest")
    rejected = dict(parallel(sorted(rejects.items()), lambda item: negative(item, reader, env)))

    matches = 0
    crashes = 0
    for name, result in actual.items():
        if "compile" in result:
            crashes += int(failed(result["compile"]))
        else:
            crashes += int(failed(result))
        if "compile" not in result and result == expected["cases"][name] and not failed(result):
            matches += 1
            print(f"PASS {name} ({result['status']})")
        else:
            print(f"FAIL {name}: expected {expected['cases'][name]!r}, got {result!r}")
    refusals = 0
    for name, (passed, result) in rejected.items():
        crashes += int(failed(result))
        if passed:
            refusals += 1
            print(f"PASS refusal {name} ({rejects[name][0]}:{rejects[name][1]})")
        else:
            print(f"FAIL refusal {name}: {result!r}")
    print(f"Zig {expected['version']}: {matches}/{len(CORPUS)} stdout/status/stderr matches, "
          f"{refusals}/{len(rejects)} located refusals, {crashes} crashes", flush=True)

    if args.report:
        report = {
            "zig_version": expected["version"],
            "live_oracle": oracle_raw,
            "candidate": actual,
            "refusals": {name: result for name, (_, result) in rejected.items()},
            "matches": matches,
            "located_refusals": refusals,
            "crashes": crashes,
        }
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    return int(matches != len(CORPUS) or refusals != len(rejects) or crashes != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=Path("out/lang_next"))
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--oracle", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--record-oracle", action="store_true")
    args = parser.parse_args()
    if args.record_oracle and not args.oracle:
        parser.error("--record-oracle requires --oracle")
    if args.work_dir:
        raise SystemExit(main(args, args.work_dir.resolve()))
    with tempfile.TemporaryDirectory(prefix="lang-zig-") as work:
        raise SystemExit(main(args, Path(work)))
