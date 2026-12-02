#!/usr/bin/env python3
"""Compile native Go-subset programs and compare against the stock Go tool."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
TOP = HERE.parent.parent
RUN_DIRECTIVE = re.compile(rb"^// run[ \t\r]*$", re.MULTILINE)
EXPECTED = re.compile(r"^// Output: (.+)$", re.MULTILINE)
CORPUS_TOTAL = 112
REJECTION_TOTAL = 9
UPSTREAM_TOTAL = 145
UPSTREAM_MINIMUM = 38


def command(args, env, seconds=35):
    return subprocess.run(args, env=env, capture_output=True, timeout=seconds, check=False)


def diagnostic(stderr, source):
    size = source.stat().st_size
    for line in stderr.decode(errors="replace").splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        code = record.get("code", "")
        span = record.get("span")
        path = record.get("path")
        if not isinstance(span, dict):
            continue
        start, end = span.get("start"), span.get("end")
        if type(start) is not int or type(end) is not int or not (0 <= start <= end <= size):
            continue
        message = record.get("message", "")
        if (code in {"reader-error", "go-syntax", "go-lexical"} and span and path
                and Path(path).resolve() == source and isinstance(message, str) and message):
            return message
    return None


def compile_and_run(compiler, source, work, env, oracle):
    with tempfile.TemporaryDirectory(prefix="program-", dir=work) as temp:
        native = Path(temp) / "native"
        try:
            compiled = command([compiler, source, "--diagnostics=json", "--emit=native", "-o", native], env)
            if compiled.returncode < 0:
                return "crash", f"compiler signal {-compiled.returncode}"
            if compiled.returncode:
                refusal = diagnostic(compiled.stderr, source)
                if refusal and not native.exists():
                    return "refused", refusal
                return "failure", compiled.stderr.decode(errors="replace").strip()
            ran = command([native], env)
            if ran.returncode < 0:
                return "crash", f"native signal {-ran.returncode}"
            if oracle is None:
                expected = EXPECTED.search(source.read_text(encoding="utf-8"))
                if expected is None:
                    return "failure", "fixture lacks a golden output"
                ref_out = json.loads(expected[1]).encode()
            else:
                ref = command([oracle, "run", "-p", "2", source], env, seconds=120)
                if ref.returncode < 0:
                    return "crash", f"Go oracle signal {-ref.returncode}"
                if ref.returncode:
                    return "failure", f"Go oracle exited {ref.returncode}: {ref.stderr!r}"
                ref_out = ref.stdout
            if ran.returncode != 0 or ran.stdout != ref_out:
                return "mismatch", (f"native {ran.returncode}, {ran.stdout!r}; "
                                    f"expected 0, {ref_out!r}; stderr {ran.stderr!r}")
            return "pass", ""
        except subprocess.TimeoutExpired as exc:
            return "timeout", str(exc)


def check_group(title, sources, compiler, work, env, oracle, minimum, total, allow_refusal):
    counts = {}
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        args = ((compiler, source, work, env, oracle) for source in sources)
        for source, (verdict, message) in zip(
                sources, pool.map(lambda row: compile_and_run(*row), args), strict=True):
            counts[verdict] = counts.get(verdict, 0) + 1
            results.append((source.name, verdict, message))
            detail = " " + message if message else ""
            print(f"{title} {source.name} {verdict}{detail}", flush=True)

    print(f"{title} {counts.get('pass', 0)}/{len(sources)} pass, "
          f"{counts.get('refused', 0)} refused, {counts.get('crash', 0)} crashes", flush=True)
    good = counts.get("pass", 0) >= minimum and len(sources) == total
    if allow_refusal:
        good &= counts.get("pass", 0) + counts.get("refused", 0) == total
    else:
        good &= counts.get("pass", 0) == len(sources)
    return good, results


def check_refusals(compiler, work, env):
    sources = sorted((HERE / "reject").glob("*.go"))
    if len(sources) != REJECTION_TOTAL:
        raise SystemExit(f"expected {REJECTION_TOTAL} rejection fixtures, found {len(sources)}")
    for source in sources:
        expected = re.search(r"^// Refuse: (.+)$", source.read_text(), re.MULTILINE)
        verdict, message = compile_and_run(compiler, source, work, env, None)
        if verdict != "refused" or not expected or expected[1] not in message:
            raise SystemExit(f"{source.name}: expected located refusal, got {verdict}: {message}")
        print(f"reject {source.name} {verdict} {message}", flush=True)


def check_readme(results):
    expected = [f"| `{name}` | {verdict} |" for name, verdict, _ in results]
    actual = [line for line in (TOP / "example/go/README.md").read_text().splitlines()
              if re.fullmatch(r"\| `[^/]+` \| (?:pass|refused) \|", line)]
    if actual != expected:
        print("README upstream results differ from this run")
        return False
    return True


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--compiler", type=Path, required=True)
    cli.add_argument("--work", type=Path, required=True)
    cli.add_argument("--goroot", type=Path)
    cli.add_argument("--group", choices=("all", "corpus", "upstream", "verify"), default="all")
    cli.add_argument("--check-readme", action="store_true")
    args = cli.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    compiler = args.compiler.resolve()
    env = dict(os.environ, GOTOOLCHAIN="local", GOWORK="off", GOENV="off",
               GOFLAGS="", GO111MODULE="off", GOPROXY="off", GOSUMDB="off", GOMAXPROCS="2",
               LANGBE="llvm", LANGOS="linux", LC_ALL="C")
    for key, loc in {"TMPDIR": "tmp", "GOTMPDIR": "tmp", "GOCACHE": "gocache",
                     "GOPATH": "gopath", "XDG_CONFIG_HOME": "config",
                     "LANG_CACHE": "lang-cache"}.items():
        env[key] = str(work / loc)
        Path(env[key]).mkdir(exist_ok=True)
    oracle = None
    if args.group != "verify":
        if not args.goroot:
            cli.error("--goroot is required for a differential score")
        env["GOROOT"] = str(args.goroot.resolve())
        oracle = args.goroot.resolve() / "bin/go"
        version = command([oracle, "version"], env)
        if version.returncode != 0:
            raise SystemExit(version.stderr.decode(errors="replace"))
        print(version.stdout.decode().strip(), flush=True)
    good = True
    if args.group in {"all", "corpus", "verify"}:
        corpus = sorted((HERE / "corpus").glob("*.go"))
        good, _ = check_group("corpus", corpus, compiler, work, env, oracle,
                              CORPUS_TOTAL, CORPUS_TOTAL, False)
    if args.group == "verify":
        check_refusals(compiler, work, env)
    if args.group in {"all", "upstream"}:
        suite = sorted(path for path in (args.goroot.resolve() / "test").glob("*.go")
                       if RUN_DIRECTIVE.search(path.read_bytes()))
        upstream, results = check_group("upstream", suite, compiler, work, env, oracle,
                                        UPSTREAM_MINIMUM, UPSTREAM_TOTAL, True)
        good &= upstream
        if args.check_readme:
            good &= check_readme(results)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
