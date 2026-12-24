#!/usr/bin/env python3
"""Build the in-subset programs of Anthropic's Rattle with lang and with Anthropic's compiler, and compare them.

Each pair has to print the same bytes and end with the same exit status (128 + N for
signal N, as a shell reports it). Standard error is not compared.
Without Anthropic's compiler, or with --reference snapshot, the expected output is what
the snapshot itself records: expected.txt, and the status and output of each program_test.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import tempfile

from scope_check import read_page, snapshot_examples

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = {"core": (), "os": ("core",), "access": ("core", "os"), "heap": ("core", "access", "os"),
           "global": ("core",), "alloc": ("core", "global"),
           "std": ("core", "access", "alloc", "global", "heap", "os")}
# The reader's own exit status when a library case that it leaves out comes up as the program runs.
REFUSED_AT_RUN = 120
SIGILL = 128 + signal.SIGILL
REFUSAL = re.compile(r"[^\n]*unsupported construct: [^\n]*")


def cap():
    # Lang's compiler and the programs need far less; a runaway one must not take the host's memory.
    resource.setrlimit(resource.RLIMIT_AS, (8 << 30, 8 << 30))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run(command, timeout, limited=True, **kwargs):
    command = [str(word) for word in command]
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          start_new_session=True, preexec_fn=cap if limited else None, **kwargs) as process:
        try:
            out, err = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            return "timeout", b"", b""
    status = process.returncode
    return 128 - status if status < 0 else status, out, err.decode(errors="replace")


def lang_compiler(given, work):
    """The compiler that `lang` and the reader in this folder make together."""
    if given:
        return given.resolve()
    lang = os.environ.get("COMPILER")
    if not lang:
        lang = ROOT / "out/lang_next"
        if not (ROOT / "out/lang").exists():
            subprocess.run(["make", "init"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["make", "build"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    made = work / "rt"
    subprocess.run([lang, "compiler", "rt", "example/rt/rt.lang", "--runtime", "example/rt/runtime.lang", "-o", made],
                   cwd=ROOT, env=dict(os.environ, LANGBE="llvm"), check=True)
    return made


def build_lang(compiler, source, output):
    """None, or why there is no program: ("refused" or "broken", message)."""
    status, out, err = run([compiler, source, "--emit=native", "-o", output], 300, cwd=ROOT)
    if status == 0:
        return None
    text = out.decode(errors="replace") + err
    named = REFUSAL.search(text)
    return ("refused", named.group().strip()) if named else ("broken", f"status {status}: {text.strip()[-300:]}")


class Anthropic:
    """Anthropic's compiler, driven by the steps of its bazel/rules.bzl. It writes only under `work`."""

    def __init__(self, snapshot, work, jobs):
        self.root, self.work = snapshot / "rattle", work
        self.compiler = self.root / "build/rattle"
        self.threads = str(jobs)
        work.mkdir(parents=True, exist_ok=True)

    def step(self, name, crate, output, *words):
        status, out, err = run([self.compiler, name, "--library-crates", ",".join(LIBRARY), "--crate-name", crate,
                                "--threads", self.threads, "--output", output, *words], 3600, limited=False,
                               cwd=self.root)
        if status:
            raise RuntimeError(f"`rattle {name}` of {crate}: status {status}: {(out.decode(errors='replace') + err)[-600:]}")

    def library(self):
        """Build the standard library once, as a dev build, for every program to link."""
        for crate, below in LIBRARY.items():
            at, root = self.work / crate, self.root / f"library/{crate}/src/lib.rt"
            done = Path(f"{at}.done")
            if done.exists():
                continue
            uses = [word for dep in below for word in
                    ("--interface", self.work / f"{dep}.rti", "--codegen-interface", self.work / f"{dep}.rtc")]
            self.step("interface", crate, f"{at}.rti", *uses, "--codegen-output", f"{at}.rtc", root)
            self.step("bodies", crate, f"{at}.rtb", *uses, "--export-output", f"{at}.rtg", root)
            self.step("object", crate, f"{at}.rts", f"{at}.rtb", *(self.work / f"{dep}.rtg" for dep in below))
            done.touch()

    def build(self, name, source, output):
        crate = re.sub(r"\W", "_", name.rsplit("/", 1)[-1])
        self.step("build", crate, output, "--unproved", *(f"{c}={self.work / c}.rti" for c in LIBRARY),
                  f"{crate}={source},core,std")


def recorded(snapshot, name, source):
    """What the snapshot says a program prints and how it ends."""
    folder = source.parent.parent
    if name.startswith("first_programs/"):
        readme = (folder.parent / "README.md").read_text()
        panics = re.search(r"do end in a panic: ([^\n]*)", readme).group(1)
        return SIGILL if f"`{folder.name}`" in panics else 0, (folder / "expected.txt").read_bytes()
    rules = (folder / "BUILD.bazel").read_text()
    rule = re.search(r"^program_test\((.*?)\)$", rules, re.M | re.S)
    if not rule and (folder / "check.sh").exists():
        # `reports` has a script that wants this status and nothing on standard output.
        status = re.search(r"\$\? = (\d+) \]", (folder / "check.sh").read_text())
        if status:
            return int(status.group(1)), b""
    if not rule:
        raise RuntimeError("the snapshot records no result for this program")
    status = re.search(r"\bstatus = (\w+)", rule.group(1))
    output = re.search(r'\boutput = "([^"]+)"', rule.group(1))
    status = {"PANICKED": SIGILL}.get(status.group(1)) or int(status.group(1)) if status else 0
    return status, (folder / output.group(1)).read_bytes() if output else b""


def show(result):
    status, out = result
    return f"status {status}, {len(out)} bytes ending {out[-60:]!r}"


def compare(got, wanted, against):
    if got == wanted:
        return "identical", f"status {got[0]}, {len(got[1])} bytes, as {against}"
    return "WRONG", f"lang: {show(got)}; {against}: {show(wanted)}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--examples", type=Path, required=True, help="the snapshot of github.com/anthropics/rattle")
    parser.add_argument("--subset", type=Path, default=ROOT / "docs/ANTHROPIC-RATTLE.md", help="the scope page")
    parser.add_argument("--compiler", type=Path, help="use this build of the reader")
    parser.add_argument("--reference", choices=("auto", "anthropic", "snapshot"), default="auto")
    parser.add_argument("--work", type=Path, help="keep what is built here; Anthropic's library is then built once")
    parser.add_argument("--waiting", action="store_true",
                        help="also build the programs that wait, and check that each is refused by name")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("programs", nargs="*", help="only these programs of the page")
    args = parser.parse_args()
    jobs = max(1, min(args.jobs, 4))
    snapshot = args.examples.resolve()
    sources = snapshot_examples(snapshot)
    rows = read_page(args.subset)
    subset = [name for verdict, names, _ in rows if verdict == "In the subset" for name in names]
    waiting = [name for verdict, names, _ in rows if verdict == "Waits" for name in names]
    if args.programs:
        if unknown := set(args.programs) - set(subset) - set(waiting):
            parser.error(f"not on the page: {sorted(unknown)}")
        subset = [name for name in subset if name in args.programs]
        waiting = [name for name in waiting if name in args.programs]

    # BUILT is written last, so the compiler beside it is whole.
    built = (snapshot / "BUILT").exists() and (snapshot / "rattle/build/rattle").exists()
    if args.reference == "anthropic" and not built:
        parser.error(f"no finished compiler in {snapshot}")
    use_anthropic = built and args.reference != "snapshot"

    with tempfile.TemporaryDirectory(prefix="rt-") as scratch:
        work = args.work.resolve() if args.work else Path(scratch)
        work.mkdir(parents=True, exist_ok=True)
        compiler = lang_compiler(args.compiler, work)
        anthropic = None
        if use_anthropic:
            anthropic = Anthropic(snapshot, work / "anthropic", jobs)
            try:
                anthropic.library()
                print("reference: programs built by Anthropic's compiler, with their proofs skipped (`rattle build --unproved`)")
            except RuntimeError as error:
                if args.reference == "anthropic":
                    raise
                anthropic = None
                print(f"reference: the results that the snapshot records, as Anthropic's compiler failed on its library: {error}")
        else:
            print("reference: the results that the snapshot records, as Anthropic's compiler is "
                  + ("not asked for" if built else "not built"))

        def execute(program, name):
            # The snapshot's tests give a program one argument, a folder to write in.
            with tempfile.TemporaryDirectory(dir=scratch) as folder:
                status, out, err = run([program, folder], 60)
            if status == REFUSED_AT_RUN and (named := REFUSAL.search(err)):
                raise NotImplementedError(named.group().strip())
            return status, out

        def check(name):
            source, stem = sources[name], name.replace("/", ".")
            ours = work / f"{stem}.lang"
            if problem := build_lang(compiler, source, ours):
                return name, *problem
            try:
                got = execute(ours, name)
            except NotImplementedError as refusal:
                return name, "refused", str(refusal)
            try:
                wanted = recorded(snapshot, name, source)
                if anthropic:
                    theirs = work / f"{stem}.anthropic"
                    anthropic.build(name, source, theirs)
                    outcome = compare(got, execute(theirs, name), "Anthropic's build")
                    if outcome[0] == "identical" and got != wanted:
                        outcome = "identical", outcome[1] + f"; the snapshot records {show(wanted)}"
                    return name, *outcome
                return name, *compare(got, wanted, "the snapshot's record")
            except (RuntimeError, OSError) as error:
                return name, "no reference", str(error)

        def check_waiting(name):
            problem = build_lang(compiler, sources[name], work / "waiting" / name.replace("/", "."))
            return name, *(problem or ("builds", "the page says that it waits"))

        def report(function, names):
            counts = {}
            with ThreadPoolExecutor(jobs) as pool:
                for name, outcome, detail in pool.map(function, names):
                    counts[outcome] = counts.get(outcome, 0) + 1
                    print(f"{outcome:9} {name}: {detail.replace(str(snapshot) + '/rattle/', '')}", flush=True)
            return counts

        counts = report(check, subset)
        print(f"{len(subset)} in the subset: " + (", ".join(f"{n} {what}" for what, n in sorted(counts.items())) or "none run"))
        # A refusal is honest, but the page says that lang compiles these.
        ok = set(counts) <= {"identical"} and (args.programs or counts.get("identical", 0) >= 5)
        if args.waiting:
            (work / "waiting").mkdir(exist_ok=True)
            counts = report(check_waiting, waiting)
            print(f"{len(waiting)} wait: " + ", ".join(f"{n} {what}" for what, n in sorted(counts.items())))
            ok = ok and set(counts) <= {"refused"}
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
