#!/usr/bin/env python3
"""Compare native LLVM stores with literal legacy and word-slot traces."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path("test/layout/native")
MODELS = ("legacy", "word-slot")


READERS = {
    "LoxRecovery": "lox/syntax.lang",
    "GoExpr": "go/reader.lang",
    "ZigBinding": "zig/reader.lang",
    "MdHtml": "commonmark/blocks.lang",
    "MdLine": "commonmark/lex.lang",
    "MdInline": "commonmark/inline.lang",
    "MdBracket": "commonmark/inline.lang",
}


class Result(NamedTuple):
    termination: str
    stdout: bytes
    stderr: bytes


def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def run_case(out, name, command, env, *, build=False):
    args = list(map(str, command))
    timeout = 120 if build else 10
    try:
        p = subprocess.run(args, env=env, capture_output=True, timeout=timeout)
        code = p.returncode
        status = f"exit {code}" if code >= 0 else f"signal {-code}"
        result = Result(status, p.stdout, p.stderr)
    except subprocess.TimeoutExpired as error:
        result = Result("timeout", error.stdout or b"", error.stderr or b"")
    except OSError as error:
        result = Result("launch error", b"", str(error).encode())
    (out / f"{name}.stdout").write_bytes(result.stdout)
    (out / f"{name}.stderr").write_bytes(result.stderr)
    save(out / f"{name}.json", dict(command=args, cwd=str(ROOT), timeout=timeout,
                                    termination=result.termination,
                                    environment={k: env[k] for k in (
                                        "LANGOS", "LANGBE", "LANG_LAYOUT_PROFILE",
                                        "LANG_CACHE", "NATIVE_LAYOUT_CONTROL") if k in env}))
    if build and result.termination != "exit 0":
        raise RuntimeError(f"{name}: {result.termination}, see {out}/{name}.stderr")
    return result


def emit(out, compiler, name, env):
    ir = out / f"{name}.ll"
    sources = [FIXTURES / f"{name}.lang"]
    if name == "access":
        sources.extend([FIXTURES / "values.lang", FIXTURES / "readers.lang"])
    run_case(out, f"emit-{name}", [compiler, *sources, "-o", ir],
             dict(env, LANG_CACHE=str(out / f"cache-{name}")), build=True)
    # Keep the full IR and an index of the address and memory instructions.
    lines = []
    probe = False
    for line in ir.read_text().splitlines():
        if line.startswith("define "):
            probe = "@probe_" in line or "@main(" in line
        if probe and any(op in line for op in ("define ", "getelementptr ", "add i",
                                               "load i", "store i")):
            lines.append(line)
        if line == "}":
            probe = False
    (out / f"{name}-operations.txt").write_text("\n".join(lines) + "\n")
    return ir


def stack_copy(ir, kind):
    """Recognize the straight-line K2 copy from entry through its first use.

    Consume every instruction in order. Even a branch to a later label, an
    intervening store or an unfamiliar lowering invalidates this proof.
    """
    local = kind == "local"
    name = "probe_bytes_" + kind
    param = "%p.arg" if local else "%value.arg"
    body = re.search(rf"^define \w+ @{name}\(i64 {re.escape(param)}\) \{{\n(.*?)^\}}",
                     ir, re.M | re.S)
    if not body:
        raise RuntimeError(f"missing {name}")
    lines = iter(line.strip() for line in body[1].splitlines() if line.strip())

    def take(pattern):
        line = next(lines, "")
        match = re.fullmatch(pattern, line)
        if not match:
            raise RuntimeError(f"{name}: unproved stack copy at {line!r}")
        return match

    def assign(expr):
        return re.escape(take(r"(%[\w.]+) = " + expr)[1])

    take("L.entry:")
    source = re.escape(param)
    if local:
        slot = assign("alloca i64")
        take(rf"store i64 {source}, i64\* {slot}")
    alloc = take(r"(%[\w.]+) = alloca \[(\d+) x i8\](?:, align (\d+))?")
    extent, alignment = int(alloc[2]), int(alloc[3] or 1)
    array = rf"\[{extent} x i8\]"
    if local:
        base = assign(rf"load i64, i64\* {slot}")
        ptr = assign(rf"inttoptr i64 {base} to {array}\*")
        first = assign(rf"getelementptr {array}, {array}\* {ptr}, i64 0")
        source = assign(rf"ptrtoint {array}\* {first} to i64")
    address = rf"ptrtoint {array}\* {re.escape(alloc[1])} to i64"
    dest = assign(address)

    def word(base, offset):
        addr = assign(rf"add i64 {base}, {offset}")
        return assign(rf"inttoptr i64 {addr} to i64\*")

    if extent not in (8, 16):
        raise RuntimeError(f"{name}: unexpected destination extent {extent}")
    offsets = list(range(0, extent, 8))
    for offset in offsets:
        src = word(source, offset)
        value = assign(rf"load i64, i64\* {src}")
        dst = word(dest, offset)
        take(rf"store i64 {value}, i64\* {dst}")
    if local:
        take(r"%[\w.]+ = alloca i64")
        arg = assign(address)
        assign(rf"call i64 @probe_bytes_arg\(i64 {arg}\)")
    else:
        obj = assign(address)
        field = assign(rf"inttoptr i64 {obj} to i(?:8|64)\*")
        take(rf"store i(8|64) 99, i\1\* {field}")
    return dict(extent=extent, offsets=offsets, alignment=alignment)


def inspect_stack(out, ir, controls):
    copies = {kind: stack_copy(ir, kind) for kind in ("local", "arg")}
    save(out / "stack.json", copies)
    for kind, copy in copies.items():
        print("Bytes", kind, copy)
        if controls:
            # Mutate only text given to the inspector. Never link altered IR.
            start = re.search(rf"^define \w+ @probe_bytes_{kind}\(", ir, re.M).start()
            store = re.search(r"    store i64 %t\d+, i64\* %t\d+", ir[start:])
            pos = start + store.start()
            for fault, replacement in (
                ("constant", re.sub(r"%t\d+", "0", store[0], count=1)),
                ("skipped", "    br label %after\ndead:\n" + store[0] +
                            "\n    br label %after\nafter:"),
            ):
                try:
                    stack_copy(ir[:pos] + replacement + ir[start + store.end():], kind)
                except RuntimeError:
                    print("Bytes", kind, fault, "store detected")
                else:
                    raise RuntimeError(f"{kind}: accepted {fault} store")
    return copies


def access_row(name, fill, case, guard):
    offsets = ",".join(map(str, case["offsets"]))
    row = f"{name} {fill} offsets={offsets} alias={case['alias']}"
    for reads, image in case[fill]:
        row += f" reads={reads} guard={guard} bytes={image}"
    return row


def image(guard, data):
    return f" guard={guard} bytes={data.hex()}"


def copy_row(name, guard, size, copied):
    source = bytes(range(1, size + 1))
    dest = source[:copied] + b"\xcc" * (size - copied)
    return (f"{name}.copy cc copied={copied}/{size} source" + image(guard, source)
            + " destination" + image(guard, dest))


def value_rows(spec, model):
    guard = spec["guard"]
    case = spec[model]["values"]
    for name, (value, failed, indexed, data) in zip(("direct", "indexed"), case["box"]):
        yield (f"Box.{name} cc observed={value} failed={failed} indexed={indexed}"
               f" guard={guard} bytes={data}")
    for name, trace in (("Nested.direct", case["nested"]), ("Nested.indirect", case["nested"]),
                        ("Bytes.rows", case["rows"]), ("Pair.rows", spec["word-slot"]["values"]["rows"])):
        row = name + " 00" + "".join(f" offset={n}" for n in trace["offsets"])
        for reads, data in trace["steps"]:
            row += f" reads={reads} guard={guard} bytes={data}"
        yield row
    yield copy_row("Bytes", guard, 16, case["copied"])
    yield copy_row("Pair", guard, 16, 16)
    first = bytes.fromhex(spec["copy"])
    yield "Pair.next 00" + image(guard, first * 2 + bytes(range(33, 49)))
    caller = " 00 " + spec["local"] + image(guard, bytes.fromhex("0a000000000000002000000000000000"))
    yield "Pair.local" + caller
    yield "Bytes.local" + (caller if model == "word-slot" else " disabled")


def fields(path, name):
    # Preserve token boundaries (e.g. "foo bar" versus "foob ar").
    text = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"', ' ', path.read_text(), flags=re.S)
    matches = re.findall(rf"\bstruct\s+{name}\s*\{{([^{{}}]*)\}}", text)
    if len(matches) != 1:
        raise RuntimeError(f"{path}: expected one declaration of {name}")
    return re.findall(r"\w+|[^\s\w]", matches[0])


def check_readers():
    for name, path in READERS.items():
        source = Path("example") / path
        if fields(FIXTURES / "readers.lang", name) != fields(source, name):
            raise RuntimeError(f"{name}: fields differ from {source}")
        print(name, "declaration MATCH", source)


def reader_rows(spec, model):
    guard = spec["guard"]
    for name in READERS:
        case = spec[model]["readers"][name]
        offsets = case["offsets"]
        size = offsets[-1] + 8
        row = name + " 00" + "".join(f" offset={n}" for n in offsets)
        a, b = case["flags"]
        data = bytearray(2 * size)
        for x, y in ((1, 0), (1, 1), (0, 1)):
            data[a], data[b] = x, y
            row += f" reads={x},{y}" + image(guard, data)
        data = bytearray(2 * size)
        stride = case["stride"]
        row += f" stride={stride} intact=1" + image(guard, data)
        data[offsets[-1]] = case["last"]
        row += f" stride={stride} intact={case['intact']}" + image(guard, data)
        yield row
        yield copy_row(name, guard, size, case["copied"])


def expected_rows(spec):
    expected = {"overlap": {}, "access": {}, "natural": {"C11": (0, spec["natural"])}}
    for model in MODELS:
        expected["overlap"][model] = (spec[model]["overlap_exit"], [])
        rows = [access_row(name, fill, case, spec["guard"])
                for name, case in (("Bytes", spec[model]["Bytes"]), ("Pair", spec["Pair"]))
                for fill in ("00", "cc")]
        rows.extend(value_rows(spec, model))
        rows.extend(reader_rows(spec, model))
        expected["access"][model] = (0, rows)
    return expected


def compare(result, code, rows):
    """Only exact stream equality passes. Tokenize mismatches for diagnostics."""
    if result.termination != f"exit {code}":
        return ["termination"]
    if result.stderr:
        return ["stderr"]
    wanted = b"".join(row.encode() + b"\n" for row in rows)
    if result.stdout == wanted:
        return []
    actual = result.stdout.split(b"\n")
    if len(actual) != len(rows) + 1 or actual[-1]:
        return ["rows"]
    differences = []
    for row, line in zip(rows, actual):
        fields = row.encode().split(b" ")
        values = line.split(b" ")
        if len(fields) != len(values):
            differences.append("fields")
            continue
        for field, value in zip(fields, values):
            if field != value:
                key = field.partition(b"=")[0].decode()
                if key in ("offsets", "offset"):
                    key = "stride"
                if key not in differences:
                    differences.append(key)
    return differences or ["stdout"]


def self_test(out, binary, env, spec):
    rows = [access_row("Pair", "00", spec["Pair"], spec["guard"]), "copy=" + spec["copy"]]
    clean = run_case(out, "control-clean", [binary], dict(env, NATIVE_LAYOUT_CONTROL="clean"))
    results = {"clean": compare(clean, 0, rows)}
    for fault in ("stride", "copy", "guard"):
        actual = run_case(out, f"control-{fault}", [binary], dict(env, NATIVE_LAYOUT_CONTROL=fault))
        results[fault] = compare(actual, 0, rows)
    signaled = clean._replace(termination=f"signal {signal.SIGTERM.value}")
    results["termination"] = compare(signaled, 0, rows)
    save(out / "control-signal.json", dict(source="control-clean", termination=signaled.termination))
    save(out / "controls.json", results)
    # A short step also aliases the fields and changes both reads and snapshots.
    wanted = {"clean": [], "stride": ["stride", "alias", "reads", "bytes"],
              "copy": ["copy"], "guard": ["guard"], "termination": ["termination"]}
    for name, issues in results.items():
        ok = issues == wanted[name]
        verdict = ("PASS" if name == "clean" else "detected") if ok else "FAIL"
        print(out.name, "self-test", name, verdict)
        if not ok:
            raise RuntimeError(f"unexpected control result for {name}: {issues}")


def check_modes(out, compiler, env, spec, expect, controls):
    check_readers()
    inputs = {"overlap": [emit(out, compiler, "overlap", env)],
              "access": [emit(out, compiler, "access", env), FIXTURES / "observe.c"],
              "natural": [FIXTURES / "natural.c"]}
    expected = expected_rows(spec)
    print("offsets: p[0], p[0].b, p[1], p[1].a, p+1   reads: b,next-a after each store")
    copies = inspect_stack(out, inputs["access"][0].read_text(), controls)
    safe = all(c["extent"] == 16 and c["offsets"] == [0, 8] and c["alignment"] >= 8
               for c in copies.values())
    passed = True
    for model in MODELS:
        wanted = spec[model]["values"]["stack"]
        match = all(all(c[k] == v for k, v in wanted.items()) for c in copies.values())
        match = match and (model == "legacy" or safe)
        print("Bytes stack", model, "MATCH" if match else "VIOLATION")
        if model == expect and not match:
            passed = False
    for mode in ("O0", "O2"):
        directory = out / mode
        directory.mkdir()
        comparisons = {}
        for name, sources in inputs.items():
            binary = directory / name
            flags = [] if name == "overlap" else ["-std=c11"]
            if name == "access":
                flags.append(f"-DSAFE_BYTES_STACK={int(safe)}")
            run_case(directory, f"link-{name}", ["clang", "-" + mode, *flags, *sources, "-o", binary],
                     env, build=True)
            result = run_case(directory, name, [binary], env)
            print(mode, name, result.termination)
            for line in result.stdout.decode(errors="backslashreplace").splitlines():
                print(mode, line)
            comparisons[name] = {}
            for model, (code, rows) in expected[name].items():
                issues = compare(result, code, rows)
                comparisons[name][model] = dict(exit=code, rows=rows, differences=issues)
                if issues:
                    print(mode, name, model, "VIOLATION", ",".join(issues), f"(expected exit {code})")
                    if name == "access":
                        mismatches = [row.split()[0] for row, actual in zip(rows, result.stdout.splitlines())
                                      if row.encode() != actual]
                        print(mode, model, "differing probes", *dict.fromkeys(mismatches))
                else:
                    print(mode, name, model, "MATCH")
                if model in (expect, "C11") and issues:
                    passed = False
            if name == "access" and not comparisons[name]["legacy"]["differences"]:
                print(mode, "Bytes violates word-slot layout: stride 8 vs 16,"
                      " both stores write [8,16) including seven high bytes")
        save(directory / "comparisons.json", comparisons)
        if controls:
            self_test(directory, directory / "access", env, spec)
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "out/bootstrap_verify/kernel2")
    parser.add_argument("--expect", choices=MODELS, required=True)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--output", type=Path, help="new evidence directory")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    if args.output:
        out = args.output.resolve()
        out.mkdir(parents=True)
    else:
        out = Path(tempfile.mkdtemp(prefix="native-layout-"))
        print(f"Evidence: {out}", file=sys.stderr)
    os.chdir(ROOT)
    env = dict(os.environ, LANGBE="llvm", LANGOS="macos" if sys.platform == "darwin" else "linux",
               LANG_LAYOUT_PROFILE="bootstrap-internal-v1")
    env.pop("NATIVE_LAYOUT_CONTROL", None)
    version = run_case(out, "clang", ["clang", "--version"], env, build=True)
    sources = out / "sources"
    sources.mkdir()
    files = [Path("test/run_native_layout.py"), *sorted(FIXTURES.glob("*.*"))]
    for path in files:
        shutil.copyfile(path, sources / path.name)
    examples = {Path("example") / path for path in READERS.values()}
    for path in sorted(examples):
        (sources / path.parent).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, sources / path)
    save(out / "host.json", dict(host=platform.platform(), python=sys.version,
                                 clang=version.stdout.decode(), compiler=str(compiler),
                                 sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                                         for p in [compiler, *files, *sorted(examples)]}))
    spec = json.loads((sources / "expected.json").read_text())
    ok = check_modes(out, compiler, env, spec, args.expect, args.self_test)
    print(f"{args.expect} trace: {'MATCH' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError) as error:
        sys.exit(f"native layout: {error}")
