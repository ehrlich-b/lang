"""Generate single-edit counterexamples from the real Fixtures export."""
import argparse
import json
from pathlib import Path
import subprocess


class Export:
    def __init__(self, source):
        self.lines = source.read_bytes().splitlines(keepends=True)
        self.names = [""]
        self.decls = {}
        self.expr = []
        self.location = {}
        for i, line in enumerate(self.lines):
            row = json.loads(line)
            if "in" in row:
                piece = row.get("num", row.get("str"))
                parent = self.names[piece["pre"]]
                label = str(piece.get("str", piece.get("i")))
                self.names.append(f"{parent}.{label}" if parent else label)
            elif "ie" in row:
                self.expr.append(row)
            elif "inductive" in row:
                for group in ("types", "ctors", "recs"):
                    for decl in row["inductive"][group]:
                        self.decls[self.names[decl["name"]]] = decl
            elif "il" not in row and "meta" not in row:
                decl, = row.values()
                self.decls[self.names[decl["name"]]] = decl
            self.index(row, row, i)

    def index(self, value, row, i):
        if isinstance(value, dict):
            self.location[id(value)] = (row, i)
            for child in value.values():
                self.index(child, row, i)
        elif isinstance(value, list):
            for child in value:
                self.index(child, row, i)

    def change(self, obj, field, value):
        """Keep every other byte and line position from the source file."""
        row, i = self.location[id(obj)]
        before = obj[field]
        assert value != before
        obj[field] = value
        line = json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
        obj[field] = before
        return i, line

    def body(self, name):
        e = self.expr[self.decls[name]["value"]]
        while "lam" in e:
            e = self.expr[e["lam"]["body"]]
        return e

    def cases(self):
        d, e, edit = self.decls, self.expr, self.change
        nat = d["Nat.zero"]["type"]
        sort1 = d["Nat"]["type"]
        ident, one = d["Probe.ident"], d["Probe.one"]
        poly = d["Probe.polymorphic"]
        u, v = poly["levelParams"]
        yield "definition", "definition body", edit(ident, "value", d["Probe.n"]["value"])
        yield "proof", "theorem proof", edit(d["Probe.sameProof"], "value", d["Probe.plus"]["value"])
        yield "non-proposition", "theorem must be a proposition", edit(d["Probe.plus"], "type", nat)
        yield "opaque", "opaque value", edit(d["Probe.hidden"], "value", ident["value"])
        yield "axiom", "expected sort", edit(d["Probe.token"], "type", one["value"])
        yield "unsafe", "unsafe definition", edit(ident, "safety", "unsafe")
        yield "scope", "unbound universe parameter", edit(poly, "levelParams", [u])
        yield "shadow", "duplicate universe parameter", edit(poly, "levelParams", [v, v])
        ref = next(x["const"] for x in e if x.get("const", {}).get("name") == d["Probe.n"]["name"])
        yield "level-arity", "universe arity", edit(ref, "us", [0])
        yield "loose", "loose de Bruijn index", edit(ident, "value", self.body("Probe.ident")["ie"])
        yield "undeclared", "undeclared constant", edit(ref, "name", self.names.index("Probe"))
        _, pos = self.location[id(d["Probe.token"])]
        yield "duplicate", "duplicate declaration", (pos, self.lines[pos] * 2)
        yield "argument", "application argument", edit(e[one["value"]]["app"], "arg", nat)
        yield "non-function", "expected function", edit(e[one["value"]]["app"], "fn", nat)
        yield "let", "let value", edit(self.body("Probe.zeta")["letE"], "value", nat)
        yield "projection-index", "projection index", edit(self.body("Prod.fst")["proj"], "idx", 2)
        yield "projection-type", "projection structure", edit(
            self.body("Prod.snd")["proj"], "typeName", d["Nat"]["name"])
        yield "quotient-lift", "quotient signature", edit(d["Quot.lift"], "type", d["Quot.mk"]["type"])
        yield "quotient-kind", "quotient kind", edit(d["Quot.ind"], "kind", "lift")
        # Both sides still have type Nat. Only computation can refute this proof.
        total = next(x for x in e if x.get("natVal") == "123456790111111111111111110")
        yield "Nat.add-literal", "theorem proof", edit(total, "natVal", str(int(total["natVal"]) + 1))
        yield "primitive-body", "primitive equation", edit(d["Nat.sub"], "value", d["Nat.add"]["value"])
        string = next(x for x in e if x.get("strVal") == "π🍋")
        yield "string-bytes", "theorem proof", edit(string, "strVal", "πx")

        w, ctor, rec = d["Probe.W"], d["Probe.W.node"], d["Probe.W.rec"]
        outer = e[ctor["type"]]["forallE"]
        inner = e[outer["type"]]["forallE"]
        # (Nat -> W) -> W becomes (W -> W) -> W. It is still a type.
        yield "negative", "strict positivity", edit(inner, "type", outer["body"])
        yield "universe", "constructor field universe", edit(outer, "type", sort1)
        yield "return", "constructor result", edit(outer, "body", nat)
        yield "constructors", "constructor count", edit(w, "ctors", [])
        yield "constructor-index", "constructor index", edit(ctor, "cidx", 1)
        yield "parent", "constructor parent", edit(ctor, "induct", d["Nat"]["name"])
        yield "fields", "constructor field count", edit(ctor, "numFields", 2)
        yield "recursion", "recursion flag", edit(w, "isRec", False)
        yield "eta", "structure eta eligibility", edit(w, "hasEta", True)
        yield "impredicative", "impredicative universe", edit(w, "isImpredicative", True)
        yield "K", "K eligibility", edit(w, "isK", True)
        yield "iota", "recursor rule", edit(rec["rules"][0], "rhs", ctor["type"])
        yield "rule-arity", "recursor rule fields", edit(rec["rules"][0], "nfields", 0)
        yield "eliminator", "recursor type", edit(rec, "type", ctor["type"])
        yield "minors", "recursor minor count", edit(rec, "numMinors", 0)
        yield "motives", "recursor motive count", edit(rec, "numMotives", 2)
        yield "indices", "inductive index count", edit(d["Probe.Chain"], "numIndices", 0)
        yield "indexed-proj", "projection eligibility", edit(d["Probe.Chain"], "hasProjections", True)
        yield "mutual", "mutual family", edit(d["Probe.Tree"], "all", [d["Probe.Tree"]["name"]])
        yield "nested", "nested count", edit(d["Probe.Rose"], "numNested", 0)
        aux = d["Probe.Rose.rec_1"]["rules"]
        yield "nested-rule", "recursor rule constructor", edit(aux[1], "ctor", aux[0]["ctor"])
        yield "prop-elimination", "large elimination", edit(d["Or"], "hasLargeElim", True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("directory", type=Path)
    ap.add_argument("--only", help="write just the named mutation")
    ap.add_argument("--check", type=Path, help="also run this leankernel binary")
    args = ap.parse_args()
    source = Export(args.source)
    args.directory.mkdir(exist_ok=True, parents=True)
    count = 0
    rules = set()
    for label, rule, (pos, line) in source.cases():
        if args.only and args.only != label:
            continue
        target = args.directory / (label + ".ndjson")
        with target.open("wb") as out:
            out.writelines(source.lines[:pos])
            out.write(line)
            out.writelines(source.lines[pos + 1:])
        count += 1
        rules.add(rule)
        if args.check:
            result = subprocess.run([args.check.resolve(), target], timeout=10,
                                    text=True, capture_output=True)
            reason = result.stderr.strip().splitlines()[-1:] or [""]
            if (result.returncode != 1 or not reason[0].startswith("reject line ")
                    or not reason[0].endswith(" - " + rule)):
                raise SystemExit(f"{label} expected {rule!r}, got {result}")
            print(f"{label} edit={pos + 1} {reason[0]}")
    if not args.only and len(rules) < 20:
        raise SystemExit("expected at least 20 different kernel rules")
    if not count:
        ap.error("unknown mutation")
    if args.check:
        print(f"Rejected {count} mutated exports with {len(rules)} distinct expected rules")


if __name__ == "__main__":
    main()
