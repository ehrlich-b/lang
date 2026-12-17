"""Join measured layout changes to checked source sites, including raw buffers."""
from functools import lru_cache
import json
from pathlib import Path
import re

from run_native_layout import READERS, stack_copy

SITES = Path("test/layout/native_sites.json")


def differences(row):
    if row["status"] != "ok":
        return {"refusal": row["status"]}
    changes = {}

    def compare(label, old, new):
        if old != new:
            changes[label] = [old, new]

    compare("size", row["legacy"]["size"], row["native"]["extent"])
    compare("stride", row["legacy"]["stride"], row["native"]["stride"])
    for field in row["fields"]:
        name = field["name"]
        if field["status"] != "ok":
            changes[name + ".refusal"] = field["status"]
            continue
        compare(name + ".offset", field["legacy"]["offset"], field["native"]["offset"])
        compare(name + ".helper", field["legacy"]["get_type_size"], field["native"]["value_bytes"])
        if field["observed_bytes"] != "unknown":
            compare(name + ".load", field["observed_bytes"], field["native"]["value_bytes"])
    return changes


@lru_cache(None)
def locations(path):
    """Resolve anchors against the current source, including their enclosing function."""
    result = {}
    function = "global"
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        m = re.match(r"(?:pub )?func (\w+)\(|(?:static )?(?:void|int64_t) (\w+)\(", line)
        if m:
            function = m[1] or m[2]
        result[n] = (function, line.strip())
        if line.startswith("}") or (m and line.endswith("}")):
            function = "global"
    return result


def check_traces(name, record):
    """Resolve each measured change to its own reviewed set of source locations."""
    callers = {(site["path"], site["line"]) for site in record["callers"]}
    traces = record.get("traces", {})
    linked, missing = set(), []
    for change in record["changes"]:
        paths = traces.get(change)
        if not isinstance(paths, dict) or not paths or any(
                not isinstance(lines, list) or not lines for lines in paths.values()):
            raise ValueError(f"missing-disposition: {name}.{change}")
        required = {(path, line) for path, lines in paths.items() for line in lines}
        absent = required - callers
        if absent:
            path, line = min(absent)
            missing.append(f"{name}.{change} at {path}:{line}")
        linked.update(required)
    if missing:
        raise ValueError("missing-disposition: " + ", ".join(missing))
    extra = traces.keys() - record["changes"].keys()
    if extra or callers - linked:
        raise ValueError(f"stale traces for {name}: changes {extra}, unlinked callers {callers - linked}")


def check_callers(name, record):
    if not record.get("disposition") or not record.get("callers"):
        raise ValueError(f"missing-disposition: {name}")
    for field in ("request", "charge", "allocation", "step", "offset", "copy", "required", "absent"):
        if field not in record or record[field] in (None, ""):
            raise ValueError(f"missing-disposition: {name}.{field}")
    for site in record["callers"]:
        path, line = site["path"], site["line"]
        if not site["use"] or not site["source"] or locations(path).get(line) != (site["function"], site["source"]):
            raise ValueError(f"stale caller for {name}: {path}:{line}")
    if "changes" in record:
        check_traces(name, record)
    if record["request"].startswith(("alloc(", "calloc(", "malloc(")):
        if not any(record["request"] in site["source"] for site in record["callers"]):
            raise ValueError(f"missing-disposition: {name} allocation")


def disposition(name, changes, records):
    if name not in records:
        raise ValueError(f"missing-disposition: {name}")
    entry = records[name]
    if entry["changes"] != changes:
        for field, move in changes.items():
            if field.endswith(".offset") and entry["changes"].get(field) != move:
                raise ValueError(f"offset-delta: {name}.{field} {move}")
        raise ValueError(f"unexpected delta: {name}: {changes}")
    check_callers(name, entry)
    return entry


def function(ir, name):
    m = re.search(rf"^define [^\n]* @{name}\([^\n]*\) \{{\n(.*?)^}}", ir, re.M | re.S)
    if not m:
        raise ValueError(f"missing LLVM function {name}")
    return m[1]


def inspect_ir(modules, arrays, rows):
    """Keep these observations independent of the helper-size columns."""
    kernel, access = modules["kernel"], modules["access"]
    pointers = {}
    for name, count in (("embedded_reader_names", 1024), ("embedded_reader_funcs", 1024),
                        ("kernel_modules", 256), ("kernel_builtin_modules", 256), ("kernel_builtin_asts", 256)):
        decl = re.search(rf"^@{name} = global \[(\d+) x i8\*\]", kernel, re.M)
        typ = arrays[f"[{count}]*u8"]
        if not decl or int(decl[1]) != count or typ["get_type_size"] != count * 8 or typ["native"]["stride"] != count * 8:
            raise ValueError(f"{name}: pointer array extent")
        pointers[name] = dict(instruction=decl[0], bytes=count * 8)
    floats = modules["f32_literal"]
    if ("alloca [3 x float]" not in floats or floats.count("store float ") != 3
            or floats.count("load float, float*") != 3 or arrays["f32"]["get_type_size"] != 8):
        raise ValueError("f32: missing float storage or legacy fallback")
    if ("store i64 258," not in modules["304_generic_structs"]
            or "store i64 258," not in function(access, "probe_box")
            or "store i8 " not in function(access, "probe_box")):
        raise ValueError("Box<u8>: direct/indexed stores changed")
    if "getelementptr [2 x [8 x i8]]" not in function(access, "probe_rows_bytes"):
        raise ValueError("Bytes: row stride changed")
    constructor = function(kernel, "parse_generic_begin")
    for offset in (48, 56, 64, 72):
        pattern = (rf"(%t\d+) = add i64 %t\d+, {offset}\n +(%t\d+) = inttoptr i64 \1 to i64\*\n"
                   r" +store i64 0, i64\* \2\b")
        if not re.search(pattern, constructor):
            raise ValueError(f"LangGenerics: missing word store at {offset}")
    copies = {}
    for name in ("Bytes", *READERS):
        short = "bytes" if name == "Bytes" else name
        body = function(access, "probe_" + short)
        store = "17" if name == "Bytes" else "1"
        step = rows[name]["legacy"]["stride"]
        if f"getelementptr [{step} x i8]" not in body or f"store i64 {store}," not in body:
            raise ValueError(f"{name}: access stride or word store changed")
        copy = function(access, "probe_copy_" + short)
        copied = copy.count("store i8 ")
        if copied != step or copy.count("load i8,") != copied:
            raise ValueError(f"{name}: indexed copy {copied}, expected {step}")
        copies[name] = dict(step=step, store_bytes=8, copy_bytes=copied)
    return dict(pointer_arrays=pointers, f32_literal=dict(element="float", element_bytes=4, extent=12),
                indexed=copies, box_store_bytes=dict(direct=8, indexed=1),
                stack={kind: stack_copy(access, kind) for kind in ("local", "arg")},
                generic_word_stores=[48, 56, 64, 72])


def controls(fixtures, records, compare):
    def reject(expected, action):
        try:
            action()
        except ValueError as error:
            if expected not in str(error):
                raise
            print("Detected", error)
            return str(error)
        raise ValueError(f"missed {expected}")

    # Equal counts, even the same name in a different file, cannot cover a hole.
    first, second = [r for r in fixtures if r["name"] == "Bytes"]
    dropped = reject("missing-row", lambda: compare([first, second], [first, first]))
    name = "src/lang_generics.lang:LangGenerics"
    # Leave the allocation, depth accesses and closing flag intact.
    entry = records[name]
    kept = [site for site in entry["callers"] if ".validating" not in site["source"]]
    omitted = reject(f"missing-disposition: {name}.validating.load",
                     lambda: disposition(name, entry["changes"], {name: dict(entry, callers=kept)}))
    odd, = [r for r in fixtures if r["name"] == "Odd"]
    delta = differences(odd)
    if delta != {"end.offset": [9, 16]} or odd["legacy"]["size"] != 24:
        raise ValueError(f"missed same-size move: {delta}")
    name = "test/layout/native/inventory.lang:Odd"
    moved = reject("offset-delta", lambda: disposition(name, delta, {name: dict(records[name], changes={})}))
    return [dropped, omitted, moved]


def reconcile(rows, fixtures, arrays, modules, compare):
    manifest = json.loads(SITES.read_text())
    records = manifest["records"]
    for name in ("LLVM field access", "LLVM aggregate storage", "Token", "raw registries", "pointer arrays"):
        check_callers(name, manifest["shared"][name])
    changed = {}
    for row in rows + fixtures:
        name = row["path"] + ":" + row.get("specialization", row["name"])
        delta = differences(row)
        if delta:
            changed[name] = delta
            row["changes"] = delta

    for typ, row in arrays.items():
        if row["status"] != "ok":
            changed[typ] = {"refusal": row["status"]}
        elif row["get_type_size"] != row["native"]["stride"]:
            changed[typ] = {"helper_stride": [row["get_type_size"], row["native"]["stride"]]}
    for name, delta in changed.items():
        disposition(name, delta, records)
        print(name, delta)
    if set(records) != set(changed):
        raise ValueError(f"stale dispositions: {set(records) - set(changed)}")

    # Access and overlap each declare Bytes. Only access owns the nested and copy probes.
    by_name = {r["name"]: r for r in fixtures if r["path"] != "test/layout/native/overlap.lang"}
    observed = inspect_ir(modules, arrays, by_name)
    for name in READERS:
        row = by_name[name]
        site = records[row["path"] + ":" + name]
        if site["allocation"] != row["native"]["extent"] or site["copy"] != observed["indexed"][name]["copy_bytes"]:
            raise ValueError(f"{name}: reader reservation or copy mismatch")
    choice = by_name["Choice"]
    maximum = choice["legacy"]["max_payload"]
    last = 8 + (maximum + 7) // 8 * 8 - 1
    if (choice["legacy"]["size"], maximum, last, choice["status"]) != (17, 9, 23, "tagged-payload"):
        raise ValueError("Choice: changed payload bound or refusal")
    nested = by_name["Nested"]["fields"]
    b = by_name["Bytes"]["fields"][1]
    paths = {layout: {"Nested.inner.b": nested[1][layout]["offset"] + b[layout]["offset"],
                      "Nested.tail": nested[2][layout]["offset"]} for layout in ("legacy", "native")}
    return dict(changes=changed, observations=observed, nested_paths=paths,
                choice=dict(tag_offset=0, payload_offset=8, max_payload=maximum,
                            copy_step=8, last_byte=last, executed=False),
                controls=controls(fixtures, records, compare),
                caller_file=str(SITES), sites=manifest)
