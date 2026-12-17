"""Measure the ordinary LLVM registry and independently parsed native records."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

from run_native_layout import check_readers, save

ROOT = Path(__file__).resolve().parents[1]
NATIVE = Path("test/layout/native")
ACCESS = [NATIVE / f"{s}.lang" for s in ("access", "values", "readers")]
GENERIC = Path("test/suite/304_generic_structs.lang")
FIXTURES = [[Path("test/layout") / f"{s}.lang"] for s in ("equivalence", "f32_literal")]
FIXTURES += [[Path("test/suite") / f"{s}.lang"] for s in (
    "289_pointer_index_structs", "300_aggregate_values", "302_local_aggregate_array")]
FIXTURES += [[GENERIC], [NATIVE / "overlap.lang"], ACCESS]
COLUMNS = ("alignment", "extent", "stride", "offset", "storage_bytes", "value_bytes")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def host():
    targets = {("Linux", "x86_64"): ("linux", "x86_64", "llvm-linux-x86_64"),
               ("Darwin", "arm64"): ("macos", "arm64", "llvm-darwin-aarch64")}
    executor = platform.system(), platform.machine()
    require(executor in targets, f"unsupported native host: {executor}")
    return targets[executor]


def identity(binary, env, receipt=None):
    sha = digest(binary)
    if receipt is not None:
        require(receipt["schema"] == 1 and receipt["mode"] == "verify" and
                receipt["compiler"]["sha256"] == sha, "baseline verification receipt mismatch")
    version = subprocess.check_output([binary, "version"], env=env, text=True, timeout=10)
    os_name, arch, _ = host()
    require(f"built: llvm, {os_name}-{arch}, libc" in version.splitlines(),
            f"{binary}: expected native LLVM compiler, got {version!r}")
    if receipt is not None:
        require(receipt["compiler"]["version"] == version, "baseline version mismatch")
    return dict(sha256=sha, version=version)


def kernel_inputs():
    # Keep the verification order, including generated version constants.
    makefile = Path("Makefile").read_text()
    sources, = re.findall(r"/kernel2 (std/core.lang .*?) -o \$\(BOOTSTRAP_VERIFY_DIR\)/kernel3.ll",
                          makefile[makefile.index("_verify-complete: seed-preflight"):])
    readers, = re.findall(r"^COMPILER_READERS := (.+)$", makefile, re.M)
    return sources.replace("$(COMPILER_READERS)", readers).split()


def build_helpers(compiler, kernel, tmp, env):
    backend = Path("src/codegen_llvm.lang")
    source = backend.read_text()
    anchor = "    llvm_init_output(output_file);"
    registration = "    llvm_register_all_decls(prog);"
    require(source.count(registration) == source.count(anchor) == 1 and
            'eprintln("error: compilation failed");' in source[source.index(registration):source.index(anchor)],
            "expected one post-registration insertion site")
    private = tmp / backend.name
    private.write_text(source.replace(anchor, "    native_inventory(0, nil);\n" + anchor))
    require(kernel.count(str(backend)) == 1 and kernel[-1] == "src/main.lang", "kernel input order")
    helper = "test/layout/native_inventory.lang"
    for name, inputs in (
            ("diagnostic", [private if s == str(backend) else s for s in kernel] + [helper]),
            ("sources", kernel[:-1] + [helper, "test/layout/native_sources.lang"])):
        ir = tmp / (name + ".ll")
        subprocess.run([compiler, *inputs, "-o", ir], check=True, timeout=120,
                       env=dict(env, LANG_CACHE=str(tmp / ("cache-" + name))))
        subprocess.run(["clang", "-O0", ir, "-o", tmp / name], env=env, check=True, timeout=180)


def result(values):
    status, *numbers = values
    require(len(numbers) == 6, f"invalid native result {values}")
    native = dict(zip(COLUMNS, map(int, numbers)))
    require(status == "ok" or not any(native.values()), f"partial result for {status}")
    return dict(status=status, native=native)


def number(s):
    return s if s == "unknown" else int(s)


def decode(output):
    """Decode one complete registry. A partial diagnostic is never a row."""
    lines = iter(line.split("\t") for line in output.splitlines() if not line.startswith("Wrote "))
    names = []
    fields = next(lines)
    while fields[0] == "N":
        _, path, line, kind, name = fields
        names.append((path, name, kind, int(line)))
        fields = next(lines)
    tag, profile, count = fields
    require(tag == "I" and profile == host()[2], f"wrong inventory header {fields}")
    rows = []
    for _ in range(int(count)):
        parts = next(lines)
        tag, path, line, kind, name, n = parts[:6]
        require(tag == "D" and path and int(line) > 0, f"unlocated declaration {parts}")
        size, step, *payload, failure = parts[13:]
        row = dict(path=path, line=int(line), kind=kind, name=name, fields=[],
                   legacy=dict(size=number(size), stride=number(step)), **result(parts[6:13]))
        if kind == "enum" and size != "unknown":
            row["legacy"]["max_payload"], = map(int, payload)
        if row["status"] != "ok":
            row["failure"] = failure
        for _ in range(int(n)):
            tag, field, typ, offset, width, *values = next(lines)
            require(tag == "F", f"{name}: expected field")
            legacy = dict(offset=number(offset), get_type_size=number(width))
            if typ in ("f32", "f64"):
                legacy["fallback"] = True
            row["fields"].append(dict(name=field, type=typ, legacy=legacy,
                                      observed_bytes="unknown", **result(values)))
        rows.append(row)
    arrays = {}
    for tag, typ, *values in lines:
        require(tag == "A", f"unexpected output {tag}")
        arrays[typ] = dict(get_type_size=number(values[-1]), **result(values[:-1]))
        if re.sub(r"^(\[\d+\])+", "", typ) in ("f32", "f64"):
            arrays[typ]["fallback"] = True
    return names, rows, arrays


def key(row):
    return row["path"], row["name"], row["kind"], row["line"]


def coverage(expected, actual):
    wanted, got = Counter(expected), Counter(map(key, actual))
    for path, name, kind, line in wanted - got:
        raise ValueError(f"missing-row: {path}:{line} {kind} {name}")
    for k, count in got.items():
        require(count == 1 and wanted[k] == 1, f"duplicate or unexpected row {k}")


def compare(rows, registered):
    coverage(map(key, rows), registered)
    lookup = {key(row): row for row in registered}
    for row in rows:
        require(row == lookup[key(row)], f"registry/source mismatch: {key(row)}")


def source_inventory(exe, env, kernel, registry):
    files = sorted(str(p) for root in ("src", "std") for p in Path(root).rglob("*.lang")
                   if p != Path("std/os.lang"))
    # Keep the competing OS implementations in their own processes. The
    # historical raw Darwin file contains hex literals K2 cannot parse.
    expected, rows, errors = [], [], []
    groups = [[p for p in files if not p.startswith("std/os/")]]
    groups.extend([p] for p in files if p.startswith("std/os/"))
    for group in groups:
        run = subprocess.run([exe, *group], env=env, capture_output=True, text=True, timeout=60)
        if run.returncode:
            reason = run.stderr.partition("\n")[0]
            require(group == ["std/os/macos_arm64.lang"] and run.returncode == 1 and
                    not run.stdout and reason.startswith(group[0] + ":63:21: error:"),
                    f"source pass failed: {run.stderr}")
            errors.append(dict(path=group[0], reason=reason, declarations=0))
            continue
        names, records, _ = decode(run.stdout)
        expected.extend(names)
        rows.extend(records)
    coverage(expected, rows)

    # Independently follow the kernel's literal includes so a registration
    # omission cannot silently become an unregistered, source-only record.
    pending, included = kernel.copy(), set()
    while pending:
        path = pending.pop()
        if path not in included:
            included.add(path)
            pending.extend(re.findall(r'^include "([^"]+)"', Path(path).read_text(), re.M))
    compare([row for row in rows if row["path"] in included], registry)
    for row in rows:
        row["registered"] = row["path"] in included
    print(f"PASS {len(files)} source files, {len(rows)} declarations, {len(registry)} registered")
    for error in errors:
        print("No declarations (lexer checked to EOF):", error["reason"])
    return rows, dict(files=files, parse_errors=errors, registered=len(registry),
                      declarations=len(rows), by_tree=dict(Counter(r["path"].split("/")[0] for r in rows)))


def compare_ir(compilers, kernel, tmp, env, revision):
    emissions, modules, registered = {}, {}, {}
    for inputs in [*FIXTURES, kernel]:
        name = "kernel" if inputs == kernel else inputs[0].stem
        if name != "kernel":
            for path in inputs:
                original = subprocess.check_output(["git", "show", f"{revision}:{path}"])
                require(path.read_bytes() == original, f"{path} changed since baseline")
        runs = {}
        path = tmp / f"{name}.ll"
        for label, compiler in compilers.items():
            if name == "kernel" and label == "saved":
                continue
            for profile in ("default", "bootstrap-internal-v1"):
                run_id = f"{label}/{profile}"
                cold = dict(env, LANG_CACHE=tempfile.mkdtemp(dir=tmp))
                if profile != "default":
                    cold["LANG_LAYOUT_PROFILE"] = profile
                log = subprocess.check_output([compiler, *inputs, "-o", path],
                                              env=cold, text=True, timeout=120)
                require(f"Wrote {path}" in log.splitlines(), f"{name}: missing emission {run_id}")
                data = path.read_bytes()
                require(data and b"target triple =" in data, f"{name}: empty IR")
                original = modules.setdefault(name, data)
                if original != data:
                    pos = next((i for i, (a, b) in enumerate(zip(original, data)) if a != b),
                               min(len(original), len(data)))
                    start = original.rfind(b"\n", 0, pos) + 1
                    raise ValueError(f"{name} {run_id} byte {pos}: "
                                     f"{original[start:start+160]!r} != {data[start:start+160]!r}")
                runs[run_id] = hashlib.sha256(data).hexdigest()
                if label == "diagnostic":
                    _, records, _ = decode(log)
                    compare(registered.setdefault(name, records), records)
        emissions[name] = dict(inputs=list(map(str, inputs)), bytes=len(data), sha256=runs)
        print(f"PASS {name}: {len(runs)} byte-identical emissions, {len(data)} bytes")
    return emissions, {name: data.decode() for name, data in modules.items()}, registered


def fixture_inventory(exe, env, registered):
    check_readers()

    def measure(*args):
        return decode(subprocess.check_output([exe, *args], env=env, text=True, timeout=30))

    _, boxes, _ = measure(GENERIC)
    compare(boxes, registered[GENERIC.stem])
    _, access, _ = measure(*ACCESS)
    compare(access, registered["access"])
    _, controls, arrays = measure(ACCESS[0], NATIVE / "inventory.lang", "[2][2]Bytes",
                                  "[3]f32", "[1024]*u8", "[256]*u8", "[65]*u8", "[9]u8")
    overlap = [r for r in registered["overlap"] if r["path"] == str(NATIVE / "overlap.lang")]
    require(len(overlap) == 1 and overlap[0]["name"] == "Bytes", "missing overlap declaration")
    for group, expected in ((boxes, {"Box<u8>", "Box<i64>", "Box<Box<i64>>", "Box<*Box<i64>>"}),
                            (access, {"Box<u8>"})):
        aliases = {}
        for row in group:
            if row["name"].startswith("__lang_generic_"):
                field, = row["fields"]
                typ = field["type"]
                base = typ.lstrip("*")
                alias = "Box<" + typ.replace(base, aliases.get(base, base)) + ">"
                aliases[row["name"]] = row["specialization"] = alias
        require(len(aliases) == len(expected) and set(aliases.values()) == expected,
                f"unexpected materializations {aliases}")
    extra = [r for r in controls if r["path"] == str(NATIVE / "inventory.lang")]
    return [access, boxes, overlap, extra], arrays


def observe_loads(compiler, tmp, env, groups):
    """Emit, never run, one direct load per scalar/handle in each source context.

    Measure the generated instruction independently of get_type_size. Synthetic
    loads have their own evidence column, separate from real fixture operations.
    """
    for index, group in enumerate(groups):
        source = tmp / f"loads-{index}.lang"
        declarations, loads = [], {}
        for i, row in enumerate(group):
            if row["status"] != "ok" or row["legacy"]["size"] == "unknown":
                continue
            fields = " ".join(f"{f['name']} {f['type']};" for f in row["fields"])
            declarations.append(f"struct {row['name']} {{ {fields} }}")
            for j, field in enumerate(row["fields"]):
                typ = field["type"]
                if not (typ.startswith(("*", "fn(", "closure(")) or
                        re.fullmatch(r"bool|[iu](8|16|32|64)", typ)):
                    continue
                name = f"read_{i}_{j}"
                loads[name] = field
                declarations.append(f"func {name}(p *{row['name']}) i64 {{ return p.{field['name']}; }}")
        if not loads:
            continue
        source.write_text("\n".join(declarations) + "\n")
        ir = source.with_suffix(".ll")
        subprocess.run([compiler, source, "-o", ir], env=env, check=True, timeout=60)
        for name, body in re.findall(r"^define i64 @(read_\d+_\d+)(\(.*?^})", ir.read_text(), re.M | re.S):
            field = loads.pop(name)
            bits, = re.findall(r"= load i(\d+), i\d+\* %t\d+", body)
            offsets = re.findall(r"= add i64 %t\d+, (\d+)", body)
            require(offsets == ([str(field["legacy"]["offset"])] if field["legacy"]["offset"] else []),
                    f"{name}: field address changed")
            field["observed_bytes"] = int(bits) // 8
        require(not loads, f"missing accessors in {source}")


def inventory(compiler, baseline, receipt_path, out):
    from native_sites import reconcile
    os.chdir(ROOT)
    env = dict(os.environ, LANGBE="llvm", LANGOS=host()[0], LANGLIBC="libc")
    for k in ("LANG_LAYOUT_PROFILE", "LANG_CACHE", "LANG_ROOT", "COMPILER"):
        env.pop(k, None)
    receipt = json.loads(receipt_path.read_text())
    identities = {"saved": identity(baseline, env, receipt), "current": identity(compiler, env)}
    revision = receipt["source"]["revision"]
    print("Verified saved K2", revision, identities["saved"]["sha256"], host()[2])
    out.mkdir(parents=True, exist_ok=True)
    kernel = kernel_inputs()
    with tempfile.TemporaryDirectory(dir=out) as directory:
        tmp = Path(directory)
        env.update(TMPDIR=directory, LANG_CACHE=str(tmp / "cache"))
        build_helpers(compiler, kernel, tmp, env)
        diagnostic = tmp / "diagnostic"
        identities["diagnostic"] = identity(diagnostic, env)
        emissions, modules, registered = compare_ir(
            dict(saved=baseline, current=compiler, diagnostic=diagnostic), kernel, tmp, env, revision)
        rows, summary = source_inventory(tmp / "sources", env, kernel, registered["kernel"])
        groups, arrays = fixture_inventory(tmp / "sources", env, registered)
        observe_loads(compiler, tmp, env, [rows, *groups])
        fixtures = [row for group in groups for row in group]
        report = reconcile(rows, fixtures, arrays, modules, compare)
        audit = tmp / "audit"
        subprocess.run([sys.executable, "-B", "test/run_layout_audit.py",
                        "--baseline-compiler", baseline, "--baseline-receipt", receipt_path,
                        "--output", audit],
                       check=True, env=dict(env, COMPILER=str(compiler)))
        audit_receipt, = audit.glob("lang-layout-audit-*/receipt.json")
        save(out / "audit.json", json.loads(audit_receipt.read_text()))
        save(out / "inventory.json", dict(profile=host()[2], compilers=identities,
            baseline_revision=revision, baseline_receipt_sha256=digest(receipt_path),
            observed_bytes="LLVM load width in an isolated direct field accessor. Unknown for aggregates and refusals.",
            coverage=summary, ir=emissions, records=rows, fixtures=fixtures, arrays=arrays, **report))
