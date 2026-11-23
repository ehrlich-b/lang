"""Regenerate the reader's HTML5 entity and Unicode character tables."""
from collections import defaultdict
from html.entities import html5
from itertools import groupby
from pathlib import Path
from unicodedata import category, unidata_version


HERE = Path(__file__).resolve().parent
CHUNK = 128


def entity_source():
    groups = defaultdict(list)
    for name, value in sorted(html5.items()):
        if name.endswith(";"):
            codes = ",".join(f"{ord(char):x}" for char in value)
            groups[name[0]].append(f"{name[:-1]}={codes}\\n")
    yield "// Semicolon-terminated WHATWG named references from Python html.entities.html5."
    yield "// Records are name=hex[,hex] and are grouped by the first ASCII byte."
    yield "func md_entity_records(initial i64) *u8 {"
    for initial, records in groups.items():
        yield f'    if initial == {ord(initial)} {{ return "{"".join(records)}"; }}'
    yield '    return "";'
    yield "}"


def table(name, records):
    yield f"var {name}_count i64 = {len(records)};"
    yield f"func {name}_record(index i64) *u8 {{"
    yield f"    var chunk i64 = index / {CHUNK};"
    yield '    var data *u8 = "";'
    for start in range(0, len(records), CHUNK):
        yield f'    if chunk == {start // CHUNK} {{ data = "{"".join(records[start:start + CHUNK])}"; }}'
    yield f"    return data + (index % {CHUNK}) * {len(records[0])};"
    yield "}"


def unicode_source():
    points = range(128, 0x110000)
    punctuation = (c for c in points if category(chr(c))[0] in "PS")
    ranges = []
    for _, group in groupby(enumerate(punctuation), lambda item: item[1] - item[0]):
        first, *rest = group
        last = rest[-1] if rest else first
        ranges.append(f"{first[1]:06x}{last[1]:06x}")
    folding = []
    for c in points:
        folded = chr(c).casefold()
        if folded != chr(c):
            mapped = [ord(char) for char in folded]
            assert len(mapped) <= 3
            codes = [c, *mapped, *([0] * (3 - len(mapped)))]
            folding.append("".join(f"{code:06x}" for code in codes))
    yield f"// Unicode {unidata_version} tables from Python unicodedata and str.casefold()."
    yield "// Records are fixed-width six-digit hexadecimal code points."
    yield from table("md_punctuation", ranges)
    yield ""
    yield from table("md_folding", folding)


if __name__ == "__main__":
    for name, source in (("entities", entity_source), ("unicode", unicode_source)):
        (HERE / f"{name}.lang").write_text("\n".join(source()) + "\n", encoding="utf-8")
