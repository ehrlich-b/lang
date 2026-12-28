#!/usr/bin/env python3
"""Judge Lang's C reader against gcc on generated C programs.

A seed counts only if gcc -O0 and clang -O1 accept the program, run it to exit 0
and print the same thing. The program lang builds has to print that too, and its
LLVM IR must not allocate stack outside a function's entry block.

Every verdict is written to a journal, so that a run that was stopped picks up
where it left off.
"""
import argparse
import collections
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

PROGRAM_TIME = 2
TOOL_TIME = 40
FAILURES = ("wrong", "crash", "internal error")
GENERATORS = {"": "gen", "float": "gen_float", "loops": "gen_loops"}
BUDGET = "parser recognition budget exceeded"
DEPTH = ("nesting exceeds the parser depth limit", "program nests too deeply")
LOCATED = re.compile(r"^.+?:\d+:\d+: (.*)$")
BROKEN = re.compile(
    r"Traceback|segmentation fault|stack dump|LLVM error|compiler error:|broken module|"
    r"invalid llvm ir|does not dominate|assertion .* failed|core dumped|linker command failed",
    re.IGNORECASE,
)


@dataclass
class Tools:
    reader: str
    runtime: str
    driver: str
    gcc: str = "gcc"
    clang: str = "clang"
    features: str = ""
    program_time: int = PROGRAM_TIME


@dataclass
class Known:
    """What an earlier run found for one program."""
    source: str                  # sha256 of the C text
    stdout: bytes = None         # what gcc and clang print, if the program counts
    verdict: "Verdict" = None    # reusable only by the same reader, driver and judge


@dataclass
class Verdict:
    status: str          # same, refused, wrong, crash, internal error, doesn't count
    reason: str = ""     # refusal message or why the seed does not count
    detail: str = ""
    timed_out: bool = False


def limit_program(seconds):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (seconds + 1, seconds + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 24, 1 << 24))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))


def call(command, directory, timeout=TOOL_TIME, program=False):
    """Returns (status, stdout, stderr); status is None on a timeout."""
    try:
        result = subprocess.run(
            [str(part) for part in command], cwd=directory, capture_output=True, timeout=timeout,
            preexec_fn=(lambda: limit_program(timeout)) if program else None,
            env=dict(os.environ, TMPDIR=str(directory), LANG_CACHE=str(Path(directory) / "cache")),
        )
    except subprocess.TimeoutExpired:
        return None, b"", ""
    return result.returncode, result.stdout, result.stderr.decode(errors="replace")


def reference(source, directory, tools):
    """What the program has to print, as (stdout, None), or (None, why it does not count)."""
    outputs, builds = [], []
    # Both builds also refuse a program whose side effects have no defined order:
    # the outputs of such a program could agree by luck.
    for name, command in (("gcc -O0", [tools.gcc, "-O0", "-Werror=sequence-point"]),
                          ("clang -O1", [tools.clang, "-O1", "-Werror=unsequenced"])):
        program = directory / name.replace(" ", "")
        status, _, stderr = call([*command, "-std=gnu11", source, "-o", program, "-lm"], directory)
        if status and ("sequence-point" in stderr or "unsequenced" in stderr):
            return None, Verdict("doesn't count", "undefined order")
        builds.append((name, program, status, stderr))
    for name, program, status, stderr in builds:
        if status is None:
            return None, Verdict("doesn't count", f"{name} build timed out", timed_out=True)
        if status:
            return None, Verdict("doesn't count", f"{name} does not build it", stderr[:300])
        status, stdout, _ = call([program], directory, tools.program_time, program=True)
        if status is None:
            return None, Verdict("doesn't count", f"{name} program timed out", timed_out=True)
        if status:
            return None, Verdict("doesn't count", f"{name} program exits {status}")
        outputs.append(stdout)
    if outputs[0] != outputs[1]:
        return None, Verdict("doesn't count", "compilers disagree")
    return outputs[0], None


def classify(status, stderr):
    """Verdict for a driver build that did not succeed."""
    text = stderr.strip()
    first = text.split("\n")[0] if text else ""
    detail = text[:900]
    if status is None:
        return Verdict("crash", "build timed out", detail, True)
    if status < 0 or BROKEN.search(text):
        return Verdict("crash", first[:200] or f"driver exit {status}", detail)
    located = LOCATED.match(first)
    message = located[1] if located else first
    if "timed out" in message:
        return Verdict("crash", message[:200], detail, True)
    # "error: " is the compiler core talking about code the reader emitted.
    if (not located or message.startswith("error: ") or "reader failed" in message
            or "host-error" in text):
        return Verdict("internal error", message[:200] or f"driver exit {status}", detail)
    if not any(line.strip() == "^" for line in text.splitlines()):
        return Verdict("internal error", "diagnostic without a caret: " + message[:160], detail)
    return Verdict("refused", message[:200], detail)


def first_difference(want, got):
    a = want.decode(errors="replace").splitlines()
    b = got.decode(errors="replace").splitlines()
    k = next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), min(len(a), len(b)))
    return (f"line {k + 1}: expected {(a + ['nothing'])[k]!r}, "
            f"lang printed {(b + ['nothing'])[k]!r}")


def run_driver(arguments, directory, driver):
    """Run the driver in a fork of this process, which saves starting Python again.

    Returns (status, stderr); status is None on a timeout.
    """
    log = directory / "driver.stderr"
    sys.stdout.flush()
    sys.stderr.flush()
    child = os.fork()
    if child == 0:
        code = 1
        try:
            descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            os.dup2(descriptor, 1)
            os.dup2(descriptor, 2)
            sys.stdout = sys.stderr = open(2, "w", errors="backslashreplace", closefd=False)
            signal.signal(signal.SIGALRM, signal.SIG_DFL)
            signal.alarm(TOOL_TIME)
            os.chdir(directory)
            os.environ.update(TMPDIR=str(directory), LANG_CACHE=str(directory / "cache"))
            sys.argv = [str(part) for part in (driver, *arguments)]
            tempfile.tempdir = None
            try:
                runpy.run_path(str(driver), run_name="__main__")
                code = 0
            except SystemExit as stop:
                code = stop.code if isinstance(stop.code, int) else int(stop.code is not None)
            except BaseException:
                traceback.print_exc()
            sys.stderr.flush()
        finally:
            os._exit(code)
    status = os.waitstatus_to_exitcode(os.waitpid(child, 0)[1])
    stderr = log.read_bytes().decode(errors="replace")
    return (None if status == -signal.SIGALRM else status), stderr


def stack_leaks(ir):
    """Allocas outside a function's entry block, which grow the stack on every pass."""
    leaks, entry = [], True
    for line in ir.splitlines():
        if line.startswith("define "):
            entry = True
        elif re.match(r"^[\w.$-]+:", line):
            entry = line.startswith("L.entry:")
        elif not entry and " = alloca " in line:
            leaks.append(line.strip())
    return leaks


def judge(source, directory, tools):
    """Verdict for the C file `source`, using `directory` for everything it builds."""
    want, verdict = reference(source, directory, tools)
    return verdict if verdict is not None else judge_lang(source, directory, tools, want)


def judge_lang(source, directory, tools, want):
    """Verdict for lang's build of a program that has to print `want`."""
    program, ir = directory / "lang", directory / "reader.ll"
    status, stderr = run_driver(
        ["--clang", tools.clang, "--reader", tools.reader, "--runtime", tools.runtime,
         "--work", directory / "work", "build", source, "-o", program, "--save-ir", ir],
        directory, tools.driver)
    if status != 0:
        return classify(status, stderr)
    if not ir.is_file():
        return Verdict("internal error", "the driver kept no LLVM IR")
    leaks = stack_leaks(ir.read_text(errors="replace"))
    if leaks:
        return Verdict("wrong", "", "stack allocated outside a function's entry block: " + leaks[0])
    status, got, stderr = call([program], directory, tools.program_time, program=True)
    if status is None:
        return Verdict("wrong", "", "the program lang built hangs", True)
    if status:
        return Verdict("wrong", "", f"the program lang built exits {status}: {stderr[:300]}")
    if got != want:
        return Verdict("wrong", "", first_difference(want, got))
    return Verdict("same")


def judge_seed(job):
    """Returns (seed, verdict, what to journal or None, what was reused)."""
    seed, tools, known = job
    sys.path.insert(0, str(HERE))
    gen = __import__(GENERATORS[tools.features])
    text = gen.program(seed)
    key = hashlib.sha256(text.encode()).hexdigest()
    if known is not None and known.source != key:
        known = None
    if known is not None and known.verdict is not None:
        return seed, known.verdict, None, "verdict"
    with tempfile.TemporaryDirectory(prefix="c-diff-") as temporary:
        directory = Path(temporary)
        source = directory / "p.c"
        source.write_text(text)
        reused = ""
        if known is not None and known.stdout is not None:
            want, verdict, reused = known.stdout, None, "reference"
        else:
            want, verdict = reference(source, directory, tools)
        if verdict is None:
            verdict = judge_lang(source, directory, tools, want)
        verdict.detail = verdict.detail.replace(temporary + "/", "")
    record = None
    if not verdict.timed_out:
        record = {"seed": seed, "features": tools.features, "source": key,
                  "stdout": None if want is None else want.decode("latin-1"),
                  "status": verdict.status, "reason": verdict.reason, "detail": verdict.detail[:900]}
    return seed, verdict, record, reused


def read_journal(folder, features, compilers, judge_identity):
    """What earlier runs found, by seed."""
    found = {}
    for path in sorted(folder.glob("*.jsonl")):
        for line in path.read_text().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue  # cut off when a run was stopped
            if row["features"] != features or row["compilers"] != compilers:
                continue
            known = found.get(row["seed"])
            if known is None or known.source != row["source"]:
                known = found[row["seed"]] = Known(row["source"])
            if row["stdout"] is not None:
                known.stdout = row["stdout"].encode("latin-1")
            # A failure is always judged again; a program that does not count
            # does so whatever the reader is.
            if row["status"] == "doesn't count" or (
                    row["judge"] == judge_identity and row["status"] not in FAILURES):
                known.verdict = Verdict(row["status"], row["reason"], row["detail"])
    return found


def summarize(rows):
    counts = collections.Counter({s: 0 for s in ("same", "refused", *FAILURES, "doesn't count")})
    refused, skipped = collections.Counter(), collections.Counter()
    for _, verdict in rows:
        counts[verdict.status] += 1
        if verdict.status == "refused":
            refused[re.sub(r"'[^']*'", "'_'", verdict.reason)] += 1
        elif verdict.status == "doesn't count":
            skipped[verdict.reason] += 1
    return counts, refused, skipped


def report(rows, out=None):
    out = out or sys.stdout
    counts, refused, skipped = summarize(rows)
    counted = len(rows) - counts["doesn't count"]
    print(f"programs {len(rows)}, counted {counted}", file=out)
    for status, number in counts.items():
        print(f"{status}: {number}", file=out)
        breakdown = refused if status == "refused" else skipped if status == "doesn't count" else {}
        for reason, how_many in sorted(breakdown.items(), key=lambda row: (-row[1], row[0])):
            print(f"    {how_many}  {reason}", file=out)
    print(f"budget refusals ({BUDGET!r}): "
          f"{sum(n for r, n in refused.items() if BUDGET in r)}", file=out)
    print(f"depth refusals: {sum(n for r, n in refused.items() if any(d in r for d in DEPTH))}",
          file=out)
    for seed, verdict in rows:
        if verdict.status in FAILURES:
            print(f"seed {seed}: {verdict.status}: {verdict.reason} {verdict.detail[:300]}", file=out)
    return counted, sum(counts[s] for s in FAILURES)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def version(command):
    return subprocess.run([command, "--version"], capture_output=True, text=True,
                          timeout=TOOL_TIME).stdout.split("\n")[0]


def stripped_digest(path, directory):
    """Digest without symbol names and build id, which differ between identical builds."""
    copy = Path(directory) / "stripped"
    shutil.copy2(path, copy)
    subprocess.run(["strip", "-s", "-R", ".note.gnu.build-id", str(copy)],
                   capture_output=True, timeout=TOOL_TIME)
    return digest(copy)


def folder_digest(folder):
    total = hashlib.sha256()
    for path in sorted(Path(folder).rglob("*")):
        if path.is_file():
            total.update(f"{path.relative_to(folder)} {digest(path)}\n".encode())
    return total.hexdigest()


def commit(directory):
    def git(*arguments):
        return subprocess.run(["git", "-C", str(directory), *arguments], capture_output=True,
                              text=True, timeout=TOOL_TIME).stdout.strip()
    head = git("rev-parse", "HEAD")
    return head + ("-dirty" if git("status", "--porcelain", "--untracked-files=no") else "")


def tool_arguments(parser):
    parser.add_argument("--reader", type=Path, default=ROOT / "out/c-reader")
    parser.add_argument("--runtime", type=Path, default=ROOT / "out/c-runtime.o")
    parser.add_argument("--driver", type=Path, default=ROOT / "example/c/driver.py")
    parser.add_argument("--gcc", default=os.environ.get("GCC", "gcc"))
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))


def snapshot(args, directory):
    """Copy the reader so that a rebuild cannot change it in the middle of a run."""
    for path in (args.reader, args.runtime, args.driver):
        if not path.is_file():
            sys.exit(f"missing {path} (build it with: make c-reader)")
    reader, runtime = Path(directory) / "c-reader", Path(directory) / "c-runtime.o"
    shutil.copy2(args.reader, reader)
    shutil.copy2(args.runtime, runtime)
    return Tools(str(reader), str(runtime), str(args.driver.resolve()), args.gcc, args.clang)


def main(argv=None):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", required=True, help="half-open range LO:HI")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, help="write the counts and every seed not 'same' as JSON")
    parser.add_argument("--features", choices=sorted(GENERATORS), default="",
                        help="select gen_float.py or gen_loops.py instead of gen.py")
    parser.add_argument("--program-time", type=int, default=PROGRAM_TIME,
                        help="seconds per executable (default 2, allow more for long loops)")
    parser.add_argument("--journal", type=Path, default=ROOT / "out/c-diff-journal",
                        help="folder of verdicts from this and earlier runs")
    parser.add_argument("--fresh", action="store_true", help="judge every seed again")
    parser.add_argument("--max-refused", type=int, default=0,
                        help="fail if more programs than this are refused")
    tool_arguments(parser)
    args = parser.parse_args(argv)
    low, high = map(int, args.seeds.split(":"))
    seeds = range(low, high)
    if not seeds or args.jobs < 1:
        parser.error("need at least one seed and one job")
    if args.program_time < 1:
        parser.error("program time must be positive")

    started = time.time()
    with tempfile.TemporaryDirectory(prefix="c-diff-tools-") as directory:
        tools = snapshot(args, directory)
        tools.features = args.features
        tools.program_time = args.program_time
        identity = {
            "features": args.features,
            "program_time": tools.program_time,
            "reader_sha256": digest(tools.reader), "driver_sha256": digest(tools.driver),
            "reader_stripped_sha256": stripped_digest(tools.reader, directory),
            "runtime_stripped_sha256": stripped_digest(tools.runtime, directory),
            "include_sha256": folder_digest(Path(tools.driver).parent / "include"),
            "judge_sha256": digest(__file__),
            "commit": commit(Path(tools.driver).parent),
            "gcc": version(tools.gcc), "clang": version(tools.clang),
        }
        compilers = f"{identity['gcc']} | {identity['clang']}"
        judge_identity = " ".join(identity[name] for name in (
            "reader_stripped_sha256", "runtime_stripped_sha256", "driver_sha256",
            "include_sha256", "judge_sha256")) + f" {tools.program_time}"
        args.journal.mkdir(parents=True, exist_ok=True)
        known = {} if args.fresh else read_journal(
            args.journal, args.features, compilers, judge_identity)
        results, reused = {}, collections.Counter()
        name = f"{int(started)}-{os.getpid()}.jsonl"
        with open(args.journal / name, "a") as journal:
            def keep(result):
                seed, verdict, record, how = result
                results[seed] = verdict
                reused[how] += 1
                if record is not None:
                    journal.write(json.dumps(
                        {**record, "compilers": compilers, "judge": judge_identity}) + "\n")
                    journal.flush()

            # Imported before the workers fork, so that no forked driver has to.
            import ast, difflib  # noqa: F401
            with ProcessPoolExecutor(args.jobs) as pool:
                jobs = ((s, tools, known.get(s)) for s in seeds)
                for result in pool.map(judge_seed, jobs, chunksize=4):
                    keep(result)
                    if len(results) % 1000 == 0:
                        bad = sum(v.status in FAILURES for v in results.values())
                        print(f"{len(results)}/{len(seeds)} judged, {bad} failures, "
                              f"{time.time() - started:.0f}s", file=sys.stderr, flush=True)
            # A time limit can be the shared host's fault: try those again, one at a time.
            retried = [seed for seed, verdict in results.items() if verdict.timed_out]
            for seed in retried:
                keep(judge_seed((seed, tools, known.get(seed))))
                reused.subtract([""])

    rows = sorted(results.items())
    counted, failures = report(rows)
    print(f"retried after a timeout: {len(retried)}, wall {time.time() - started:.0f}s")
    print(f"from the journal: {reused['verdict']} verdicts, {reused['reference']} references")
    if args.out:
        counts, refused, skipped = summarize(rows)
        data = {
            "seeds": args.seeds, "jobs": args.jobs, "programs": len(rows), "counted": counted,
            "counts": dict(counts), "refused_by_reason": dict(refused),
            "doesnt_count_by_reason": dict(skipped), "retried_after_timeout": retried,
            **identity,
            "reused_verdicts": reused["verdict"], "reused_references": reused["reference"],
            "max_refused": args.max_refused,
            "not_same": [{"seed": s, "status": v.status, "reason": v.reason,
                          "detail": v.detail[:400]} for s, v in rows if v.status != "same"],
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(data, indent=1) + "\n")
    if not counted:
        print("no program counted", file=sys.stderr)
    refused_count = sum(v.status == "refused" for _, v in rows)
    if refused_count > args.max_refused:
        print(f"{refused_count} programs refused, more than {args.max_refused}", file=sys.stderr)
    if args.features == "loops" and counted != len(rows):
        print("every loop program must count", file=sys.stderr)
        return 1
    return int(failures != 0 or not counted or refused_count > args.max_refused)


if __name__ == "__main__":
    sys.exit(main())
