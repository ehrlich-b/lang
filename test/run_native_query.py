#!/usr/bin/env python3
"""Check the native layout API or inventory native records and compare LLVM IR."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile

from run_native_layout import READERS, check_readers, fields

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ("llvm-linux-x86_64", "llvm-darwin-aarch64")
COLUMNS = ("alignment", "extent", "stride", "offset", "storage_bytes", "value_bytes")


def equal(path, got, want):
    if got != want:
        raise ValueError(f"{path}: got {got!r}, expected {want!r}")


def check_row(path, got, want):
    equal(path + ".columns", len(got), len(COLUMNS))
    equal(path + ".expectations", len(want), len(COLUMNS))
    for key, actual, expected in zip(COLUMNS, got, want):
        equal(f"{path}.{key}", actual, expected)


def fixtures(spec, slots):
    """Parse source declarations in Lang. Keep expectations outside that process."""
    check_readers()
    sources = spec["declarations"]
    records = spec["records"]
    equal("reader set", set(READERS), set(slots["readers"]))
    paths = {"LangGenerics": Path("src/lang_generics.lang")}
    paths.update({name: Path("example") / path for name, path in READERS.items()})
    for name, path in paths.items():
        body = " ".join(fields(path, name))
        sources.append(f"struct {name} {{ {body} }}")
        if name == "LangGenerics":
            continue
        row = slots["readers"][name]
        reserved, call = spec["constructors"][name]
        if not re.search(rf"\*{name}\s*=\s*{re.escape(call)};", path.read_text()):
            raise ValueError(f"{name}: constructor changed, expected {call}")
        equal(name + ".reservation", row["stride"], reserved)
        equal(name + ".copy", row["copied"], reserved)
        members = {}
        parts = body.split(";")[:-1]
        equal(name + ".field count", len(parts), len(row["offsets"]))
        for part, offset in zip(parts, row["offsets"]):
            field, typ = part.strip().split(maxsplit=1)
            members[field] = [offset, 8, 1 if typ == "bool" else 8]
        records[name] = [reserved, members]

    source = "\n".join(sources)
    children = {"Box<u8>": {"value": "u8"}}
    for name, (_, members) in records.items():
        if name not in children:
            body = re.search(rf"\bstruct\s+{name}\s*\{{([^}}]*)\}}", source)[1]
            children[name] = dict(part.strip().split(maxsplit=1) for part in body.split(";")[:-1])
        equal(name + ".fields", list(children[name]), list(members))
        for typ in children[name].values():
            if typ.startswith(("*", "fn", "closure")):
                spec["widths"][typ] = 8

    # Query every intermediate element independently, including the depth boundary.
    for depth in range(1, 65):
        spec["arrays"]["[1]" * depth + "u8"] = [1, 1]
    deep = "[1]" * 65 + "u8"
    spec["refusals"].append([deep, "-1", 11, "depth-limit", deep + "[0]" * 65 + " -> u8"])
    objects = {k: [v, v] for k, v in spec["widths"].items()}
    objects.update(spec["arrays"])
    objects.update({k: [8, v[0]] for k, v in records.items()})
    cases = {}
    for name, (alignment, extent) in objects.items():
        cases[name] = (name, "-1", [alignment, extent, extent, 0, extent, extent])
        if name not in records:
            continue
        for index, (field, sizes) in enumerate(records[name][1].items()):
            cases[f"{name}.{field}"] = (name, str(index), [alignment, extent, extent, *sizes])
    return source, children, objects, cases


def check_access(rows, children, objects):
    # Python integers also represent the end of the second maximal object.
    def visit(name, base, limit, path):
        alignment, extent, stride, offset, storage, value = rows[name]
        if not (alignment > 0 and stride == extent > 0 and stride % alignment == 0
                and base % alignment == 0 and base + extent <= limit
                and offset == 0 and storage == value == extent):
            raise ValueError(f"{path}: invalid object at {base}, limit {limit}")
        if name.startswith("["):
            count, element = name[1:].split("]", 1)
            step = rows[element][2]
            equal(path + ".element stride", int(count) * step, extent)
            equal(path + ".element alignment", rows[element][0], alignment)
            # Uniform step proves containment between the first and last elements.
            for i in sorted({0, int(count) - 1}):
                start = base + i * step
                visit(element, start, start + step, f"{path}[{i}]")
        end = 0
        for field, typ in children.get(name, {}).items():
            child = f"{path}.{field}"
            row = rows[f"{name}.{field}"]
            equal(child + ".enclosing", row[:3], [alignment, extent, stride])
            off, size, width = row[3:]
            if not (0 < width <= size and end <= off <= extent - size
                    and off % 8 == size % 8 == 0):
                raise ValueError(f"{child}: invalid reservation {row}")
            end = off + size
            equal(child + ".value_bytes", width, rows[typ][1])
            visit(typ, base + off, base + off + width, child)

    for name in objects:
        step = rows[name][2]
        for i in range(2):
            visit(name, step * i, step * (i + 1), f"{name}[{i}]")


def check_traces(rows, expected):
    slots = expected["word-slot"]
    for name, trace in (("Bytes", slots["Bytes"]), ("Pair", expected["Pair"])):
        a, b = (rows[f"{name}.{field}"][3] for field in "ab")
        step = rows[name][2]
        equal(name + ".addresses", [a, b, step, step + a, step], trace["offsets"])
    inner = rows["Nested.inner"][3]
    b = rows["Bytes.b"][3]
    equal("Nested.addresses", [inner, inner + b, rows["Nested.tail"][3], rows["Nested"][2]],
          slots["values"]["nested"]["offsets"])
    step, row = rows["Bytes"][2], rows["[2]Bytes"][2]
    equal("Bytes array addresses", [step, row, step + b, row + rows["Bytes.a"][3]],
          slots["values"]["rows"]["offsets"])
    equal("Bytes copy extent", rows["Bytes"][1], slots["values"]["copied"])
    equal("Bytes stack extent", rows["Bytes"][1], slots["values"]["stack"]["extent"])
    equal("Bytes stack offsets", [rows["Bytes.a"][3], b], slots["values"]["stack"]["offsets"])
    for name, trace in slots["readers"].items():
        members = [v for k, v in rows.items() if k.startswith(name + ".")]
        equal(name + ".offsets", [v[3] for v in members], trace["offsets"])
        for flag in trace["flags"]:
            equal(f"{name} flag at {flag}", next(v[4:] for v in members if v[3] == flag), [8, 1])


def validate(text, spec, expected, children, objects, cases):
    lines = iter(text.splitlines())

    def read(path, status=0, reason="ok"):
        parts = next(lines, "").split()
        equal(path + ".status", parts[:2], [str(status), reason])
        equal(path + ".column count", len(parts), 8)
        return list(map(int, parts[2:]))

    results = {}
    for profile in PROFILES:
        equal("profile", next(lines, None), profile)
        rows = {}
        for path, (_, _, want) in cases.items():
            rows[path] = read(path)
            check_row(path, rows[path], want)
        check_access(rows, children, objects)
        check_traces(rows, expected)
        refusals = []
        for name, selector, status, reason, *detail in spec["refusals"]:
            case = f"{name}({selector})"
            cleared = read(case, status, reason)
            check_row(case, cleared, [0] * 6)
            path = next(lines, None)
            equal(case + ".path", path, detail[0] if detail else name)
            check_row(path + " recovery Bytes.b", read(path + " recovery"), rows["Bytes.b"])
            refusals.append([name, selector, path, status, reason, cleared])
        controls = [next(lines, "") for _ in spec["controls"]]
        equal("legacy controls", sorted(controls), sorted(spec["controls"]))
        results[profile] = dict(rows=rows, refusals=refusals, controls=controls)

    equal("unexpected output", list(lines), [])
    equal("native targets", results[PROFILES[0]], results[PROFILES[1]])
    # Run the same comparison on a bad expectation. A size-only test misses it.
    wrong = cases["Odd.end"][2].copy()
    wrong[3] = 9
    try:
        check_row("Odd.end", rows["Odd.end"], wrong)
    except ValueError as error:
        if "Odd.end.offset" not in str(error):
            raise
        print("Detected corrupted expectation:", error)
    else:
        raise ValueError("missed corrupt Odd.end offset")
    return results


def check_bad_path(text, spec, expected, children, objects, cases):
    # Only the oracle changes. The captured failure must still name the last field.
    refusals = [row.copy() for row in spec["refusals"]]
    late = next(row for row in refusals if row[0] == "Late")
    late[4] = "Late.first -> Bogus"
    try:
        validate(text, dict(spec, refusals=refusals), expected, children, objects, cases)
    except ValueError as error:
        if "Late(0).path" not in str(error) or "Late.last -> Missing" not in str(error):
            raise
        print("Detected corrupted expectation:", error)
    else:
        raise ValueError("missed corrupt Late failure path")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["api", "inventory"])
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--baseline-compiler", type=Path)
    parser.add_argument("--baseline-receipt", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    out = args.output.resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error("use an output directory outside the checkout")
    if args.mode == "inventory":
        if not args.baseline_compiler or not args.baseline_receipt:
            parser.error("inventory requires --baseline-compiler and --baseline-receipt")
        from native_inventory import inventory
        inventory(compiler, args.baseline_compiler.resolve(), args.baseline_receipt.resolve(), out)
        return
    out.mkdir(parents=True, exist_ok=True)
    os.chdir(ROOT)
    spec = json.loads(Path("test/layout/native_query.json").read_text())
    expected = json.loads(Path("test/layout/native/expected.json").read_text())
    source, children, objects, cases = fixtures(spec, expected["word-slot"])
    inputs = [source]
    for name, selector, *_ in [*cases.values(), *spec["refusals"]]:
        inputs.extend([name, selector])

    executor = f"{platform.system()} {platform.machine()}"
    print(f"Executor {executor}, arithmetic for {', '.join(PROFILES)}")
    env = dict(os.environ, LANGBE="llvm", LANGOS="macos" if platform.system() == "Darwin" else "linux")
    for key in ("LANG_LAYOUT_PROFILE", "LANG_ROOT"):
        env.pop(key, None)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        env["LANG_CACHE"] = str(Path(tmp) / "cache")
        module = Path(tmp) / "probe.ll"
        subprocess.run([compiler, "test/layout/native_query.lang", "-o", module],
                       check=True, env=env, timeout=120)
        previous = None
        for opt in ("-O0", "-O2"):
            exe = Path(tmp) / ("probe" + opt)
            subprocess.run(["clang", opt, module, "-o", exe], check=True, env=env, timeout=180)
            run = subprocess.run([exe, *inputs], env=env, capture_output=True, timeout=30)
            (out / f"{opt[1:]}.txt").write_bytes(run.stdout)
            if run.returncode or run.stderr:
                raise ValueError(f"{opt} probe exited {run.returncode}: {run.stderr!r}")
            text = run.stdout.decode()
            result = validate(text, spec, expected, children, objects, cases)
            if previous is not None:
                equal("optimization output", run.stdout, previous)
            else:
                check_bad_path(text, spec, expected, children, objects, cases)
            previous = run.stdout
            print(f"PASS {opt} per profile: {len(cases)} layouts, {len(spec['refusals'])} refusals and recoveries")
        report = dict(executor=executor, compiler_sha256=hashlib.sha256(compiler.read_bytes()).hexdigest(),
                      columns=COLUMNS, profiles=result)
        (out / "api.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
