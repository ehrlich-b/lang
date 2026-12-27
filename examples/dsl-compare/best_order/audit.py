"""Match the actual kernel terms, independently of Lean's pretty printer.

terms.json uses de Bruijn indices and flattened applications. The static
patterns describe Basket.lean and the goal signatures. Reconstruct the
input-dependent bodies below, including signed intermediate checks.
"""
import json
from pathlib import Path

from .tariff import require, parse


def targets(data):
    names = ["basketBound", "Bill.domain", "Bill.cheapest", "Bill.zero"]
    if data["solution"]["mode"] == "period":
        names.append("Bill.strip")
    return names + ["Bill.step", "Bill.attain", "Bill.optimal"]


def load(path):
    names = {0: ()}
    terms, decls = {}, {}
    records = 0
    with path.open("rb") as file:
        header = json.loads(next(file))["meta"]
        require(header["format"]["version"] == "3.2.0", "unsupported export format")
        for line, raw in enumerate(file, 2):
            row = json.loads(raw)
            if "in" in row:
                v = row.get("str", row.get("num"))
                names[row["in"]] = names[v["pre"]] + (v.get("str", v.get("i")),)
            elif "ie" in row:
                i = row.pop("ie")
                (terms[i],) = row.items()
            elif "il" not in row:
                ((kind, d),) = row.items()
                records += 1
                ds = d["types"] + d["ctors"] + d["recs"] if kind == "inductive" else [d]
                for item in ds:
                    key = names[item["name"]]
                    require(key not in decls, "duplicate declaration")
                    decls[key] = kind, item, line

    def render(i, bindings=None):
        kind, v = terms[i]
        if bindings is not None:  # Lean may share long table tails via local lets.
            require(kind not in ("lam", "forallE"), "unexpected binder in table")
            if kind == "letE":
                return render(v["body"], [render(v["value"], bindings), *bindings])
            if kind == "bvar":
                return bindings[v]
        if kind == "const":
            parts = names[v["name"]]
            require(all(isinstance(p, str) and "." not in p for p in parts),
                    "ambiguous constant name")
            return ".".join(parts)
        if kind == "app":
            args = []
            while kind == "app":
                args.append(render(v["arg"], bindings))
                i = v["fn"]
                kind, v = terms[i]
            return "(" + " ".join([render(i, bindings), *reversed(args)]) + ")"
        if kind in ("lam", "forallE"):
            return f"({kind} {render(v['type'])} {render(v['body'])})"
        if kind == "bvar":
            return "#" + str(v)
        if kind == "natVal":
            return str(v)
        return str((kind, v))

    return decls, render, records, line


def nat(n):
    return f"(OfNat.ofNat Nat {n} (instOfNatNat {n}))"


def table(rows):
    def spine(t, xs):
        v = f"(List.nil {t})"
        for x in reversed(xs):
            v = f"(List.cons {t} {x} {v})"
        return v

    def cart(cost, bag):
        pairs = [f"(Prod.mk Nat Nat {nat(q)} {nat(k)})" for q, k in bag]
        return f"(Prod.mk Nat Cart {nat(cost)} {spine('(Prod Nat Nat)', pairs)})"

    return spine("(Prod Nat Cart)", [cart(*r) for r in rows])


def binop(t, op, l, r):
    o = {"*": "Mul", "+": "Add", "-": "Sub"}[op]
    inst = f"Int.inst{o}" if t == "Int" else f"inst{o}Nat"
    return f"(H{o}.h{o} {t} {t} {t} (instH{o} {t} {inst}) {l} {r})"


def source_terms(tree):
    ident, ast = tree
    q = "(Nat.cast Int instNatCastInt #0)"

    def visit(ast, env):
        checks = []

        def expr(e):
            if isinstance(e, int):
                s = f"(OfNat.ofNat Int {e} (instOfNat {e}))"
            elif isinstance(e, str):
                s = env[e]
            else:
                s = binop("Int", e[0], expr(e[1]), expr(e[2]))
            ok = f"(Bill.in64 {s})"
            if ok not in checks:
                checks.append(ok)
            return s

        match ast:
            case "return", e:
                v = expr(e)
                ok = checks.pop()
            case "let", k, e, rest:
                v, ok = visit(rest, {**env, k: expr(e)})
            case "if", x, y, a, b:
                l, r = expr(x), expr(y)
                av, ao = visit(a, env)
                bv, bo = visit(b, env)
                test = f"(GT.gt Int Int.instLTInt {l} {r}) (Int.decLt {r} {l})"
                v = f"(ite Int {test} {av} {bv})"
                ok = f"(ite ('sort', 0) {test} {ao} {bo})"
        for z in reversed(checks):
            ok = f"(And {z} {ok})"
        return v, ok

    raw, safe = visit(ast, {ident: q})
    return f"(lam Nat {raw})", f"(lam Nat (And (Bill.in64 {q}) {safe}))"


def cases(rows, single=False, zero=False):
    def line(r):
        if single:
            return nat(r[4]) if r[4] else "#0"
        a, b = r[2:4]

        def side(x, y):
            return binop("Nat", "+", binop("Nat", "*", nat(max(x, 0)), "#0"), nat(max(y, 0)))

        v = side(a, b)
        return binop("Nat", "-", v, side(-a, -b)) if min(a, b) < 0 else v

    v = line(rows[-1])
    for r in [*reversed(rows[:-1]), *([None] if zero else [])]:
        end = nat(r[1] if r else 0)
        v = (f"(ite Nat (LE.le Nat instLENat #0 {end}) (Nat.decLe #0 {end}) "
             f"{line(r) if r else nat(0)} {v})")
    return f"(lam Nat {v})"


def check(path, report, source, data):
    decls, render, records, lines = load(path)
    require(report == f"checked {len(decls)} declarations in {records} records\n",
            "Lang count mismatch")
    axioms = {k for k, (kind, _, _) in decls.items() if kind == "axiom"}
    require(axioms <= {("propext",), ("Quot", "sound"), ("Classical", "choice")},
            f"unexpected axioms {axioms}")
    patterns = json.loads(Path(__file__).with_name("terms.json").read_text())
    d = data["solution"]

    def pattern(name):
        text = patterns[name]
        for key in ("U", "H", "m"):
            if f"@{key}@" in text:
                text = text.replace(f"@{key}@", str(data["U"] if key == "U" else d[key]))
        return text

    def get(name, kind):
        record = decls.get(tuple(name.split(".")))
        require(record and record[0] == kind, f"missing {kind} {name}")
        _, item, line = record
        require(item["levelParams"] == [] and "value" in item and
                item.get("safety", "safe") == "safe", f"incomplete declaration {name}")
        return item, line

    def body(name, expected):
        item, _ = get(name, "def")
        actual = render(item["value"], [] if name == "Bill.table" else None)
        require(actual == expected, f"unexpected definition {name}")

    for key in ("decode", "Hits", "Bill.in64"):
        body(key, pattern(key))
    raw, safe = source_terms(parse(source))
    body("Bill.raw", raw)
    body("Bill.safe", safe)
    body("Bill.P", cases(data["pieces"]))
    body("Bill.single", cases(data["singles"], single=True))
    if d["mode"] == "period":
        for key in ("Bill.f", "Bill.w", "periodCost", "periodCart", "indexAt"):
            body(key, pattern(key))
        body("Bill.table", table(d["table"]))
        s, m = nat(d["s"]), nat(d["m"])
        body("Bill.F", f"(periodCost {s} {m} (Bill.P {m}) Bill.f)")
        body("Bill.W", f"(periodCart {s} {m} Bill.w)")
    else:
        body("Bill.F", cases(data["singles"], zero=True))
        body("Bill.W", f"(lam Nat (ite Cart (Eq Nat #0 {nat(0)}) "
             f"(instDecidableEqNat #0 {nat(0)}) (List.nil (Prod Nat Nat)) "
             f"(List.cons (Prod Nat Nat) (Prod.mk Nat Nat (Bill.single #0) {nat(1)}) "
             "(List.nil (Prod Nat Nat)))))")

    for name in targets(data):
        item, line = get(name, "thm")
        require(render(item["type"]) == pattern(name), f"unexpected statement {name}")
        if name == "Bill.optimal":
            require(render(item["value"]) == pattern("optimalBody"), "wrong optimality proof")
            require(line == lines, "unexpected export tail")
    return dict(declarations=len(decls), records=records, axioms=sorted(".".join(a) for a in axioms))
