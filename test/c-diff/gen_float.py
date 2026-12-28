"""Random C programs with float and double. gen_float.py SEED prints one.

Every floating object always holds a finite value with a bounded magnitude, so no
conversion to an integer is out of range and no result depends on undefined
behaviour. NaN and infinity appear only as operands of comparisons, and no NaN is
printed (its sign depends on constant folding). Integer arithmetic is unsigned or
on masked operands. Functions used inside expressions write nothing, so the order
of evaluation cannot change the output."""
import random
import sys

INTS = {"signed char": (-128, 127), "unsigned char": (0, 255), "short": (-32768, 32767),
        "unsigned short": (0, 65535), "int": (-2147483648, 2147483647), "unsigned": (0, 4294967295),
        "long": (-(1 << 63), (1 << 63) - 1), "unsigned long": (0, (1 << 64) - 1), "char": (-128, 127)}
FLOATS = {"float": 1e6, "double": 1e12}
TYPES = list(INTS) + ["float"] * 6 + ["double"] * 6
UNARY_EXACT = ["floor", "ceil", "trunc", "round", "rint", "nearbyint", "fabs"]
INEXACT = ["sin", "cos", "atan", "tanh"]


class E:
    def __init__(s, x, t, lo, hi):
        s.x, s.t, s.lo, s.hi = x, t, lo, hi


def common(a, b):
    if "double" in (a, b):
        return "double"
    if "float" in (a, b):
        return "float"
    rank = {"char": "int", "signed char": "int", "unsigned char": "int", "short": "int", "unsigned short": "int"}
    a, b = rank.get(a, a), rank.get(b, b)
    order = ["int", "unsigned", "long", "unsigned long"]
    return order[max(order.index(a), order.index(b))]


class Gen:
    def __init__(g, seed):
        g.r = random.Random(seed)
        g.lines = []
        g.n = 0
        g.places = []          # (text, type, writable)
        g.funcs = []           # (name, result, parameter types)
        g.mutators = []
        g.tables = []
        g.indent = 0
        g.budget = 60

    def name(g, p):
        g.n += 1
        return f"{p}{g.n}"

    def put(g, s):
        g.lines.append("    " * g.indent + s)

    def typ(g):
        return g.r.choice(TYPES)

    def ftype(g):
        return g.r.choice(["float", "double"])

    # ---- expressions
    def bounded(g, x, t, lo, hi):
        """A floating expression of type t, clamped when its range leaves the invariant."""
        m = FLOATS[t]
        pad = 1e-6 * max(abs(lo), abs(hi)) + 1e-12
        lo, hi = lo - pad, hi + pad
        if -m <= lo and hi <= m:
            return E(x, t, lo, hi)
        f = "cld" if t == "double" else "clf"
        return E(f"{f}({x}, {m:.1f}{'f' if t == 'float' else ''})", t, -m, m)

    def fconst(g, t):
        r = g.r
        k = r.random()
        if k < .3:
            v = r.choice([0.0, 1.0, 0.5, 0.1, 2.0, 3.0, 10.0, 100.0, 0.25, 1.5, 7.0, 1000.0, 16777216.0, 16777217.0, 0.3, 1e-3])
        elif k < .5:
            v = r.randrange(-1000, 1000) / r.choice([1, 2, 4, 8, 10, 100])
        else:
            v = r.uniform(-1, 1) * 10 ** r.randint(-6, 5)
        if abs(v) > FLOATS[t]:
            v = r.uniform(-1000, 1000)
        neg = v < 0
        v = abs(v)
        form = r.random()
        if form < .25:
            s = float(v).hex()
        elif form < .4:
            s = f"{v:.{r.randint(0, 17)}e}"
        elif form < .5 and v == int(v):
            s = f"{int(v)}."
        else:
            s = repr(float(v))
            if s.startswith("0.") and r.random() < .3:
                s = s[1:]
        if t == "float":
            s += r.choice("fF")
        value = float.fromhex(s.rstrip("fF")) if "x" in s else float(s.rstrip("fF"))
        if neg:
            s, value = f"(-{s})", -value
        pad = 1e-6 * abs(value) + 1e-12
        return E(s, t, value - pad, value + pad)

    def iconst(g):
        r = g.r
        v = r.choice([0, 1, 2, 3, 7, 10, 100, 127, 255, 1000, 32767, 65535, 16777217, 2147483647,
                      r.getrandbits(8), r.getrandbits(31)])
        k = r.random()
        if k < .2:
            return E(f"(-{v})", "int", -v, -v)
        if k < .3:
            v = r.choice([(1 << 53) + 1, (1 << 62) + 12345, (1 << 63) - 1, r.getrandbits(62)])
            return E(f"{v}L", "long", v, v)
        if k < .36:
            v = r.choice([1 << 63, (1 << 64) - 1, (1 << 63) + 1025, (1 << 63) + (1 << 39) + 1, r.getrandbits(64)])
            return E(f"{v}UL", "unsigned long", v, v)
        if k < .4:
            v = r.getrandbits(32)
            return E(f"{v}u", "unsigned", v, v)
        return E(str(v), "int", v, v)

    def const(g, t):
        if t in FLOATS:
            return g.fconst(t)
        v = g.r.randrange(max(INTS[t][0], -100), min(INTS[t][1], 100) + 1)
        return E(f"({v})" if v < 0 else str(v), t, v, v)

    def read(g):
        if not g.places or g.r.random() < .15:
            return g.fconst(g.ftype()) if g.r.random() < .6 else g.iconst()
        x, t, _ = g.r.choice(g.places)
        lo, hi = (-FLOATS[t], FLOATS[t]) if t in FLOATS else INTS[t]
        return E(x, t, lo, hi)

    def expr(g, d=0):
        r = g.r
        k = r.random()
        if d > 2 or k < .25:
            return g.read()
        if k < .50:
            return g.arith(r.choice("++--*/"), g.expr(d + 1), g.expr(d + 1))
        if k < .56:                                                              # comparison of anything with anything
            a, b = g.expr(d + 1), g.expr(d + 1)
            if r.random() < .15:
                b = E(r.choice(["nan_value", "inf_value", "(-inf_value)", "negative_zero", "0.0", "nan_float"]), "double", 0, 0)
            op = r.choice(["<", ">", "<=", ">=", "==", "!="])
            return E(f"({a.x} {op} {b.x})", "int", 0, 1)
        if k < .61:
            a, b = g.expr(d + 1), g.expr(d + 1)
            return E(f"({a.x} {r.choice(['&&', '||'])} {b.x})", "int", 0, 1)
        if k < .64:
            a = g.expr(d + 1)
            return E(f"(!{a.x})", "int", 0, 1)
        if k < .70:
            a = g.expr(d + 1)
            if a.t in FLOATS:
                op = r.choice("-+")
                lo, hi = (-a.hi, -a.lo) if op == "-" else (a.lo, a.hi)
                return E(f"({op}({a.x}))", a.t, lo, hi)
            return E(f"(({a.x}) & {r.choice([15, 255, 65535])})", common(a.t, "int"), 0, 65535)
        if k < .80:
            return g.cast(g.typ(), g.expr(d + 1))
        if k < .84:
            c, a, b = g.expr(d + 1), g.expr(d + 1), g.expr(d + 1)
            t = common(a.t, b.t)
            a, b = g.cast(t, a), g.cast(t, b)
            return E(f"({c.x} ? {a.x} : {b.x})", t, min(a.lo, b.lo), max(a.hi, b.hi))
        if k < .93:
            return g.math(d)
        if k < .96:
            t = g.typ()
            return E(f"(int)sizeof({t})", "int", 1, 8)
        return g.call(d)

    def arith(g, op, a, b):
        t = common(a.t, b.t)
        if t not in FLOATS:
            if op == "/":
                return E(f"(({a.x}) / ((({b.x}) & 63) + 1))", t, -(1 << 63), (1 << 64) - 1)
            if op == "*":
                return E(f"((unsigned long)({a.x}) * (unsigned long)({b.x}))", "unsigned long", 0, (1 << 64) - 1)
            return E(f"((unsigned)({a.x}) {op} (unsigned)({b.x}))", "unsigned", 0, (1 << 32) - 1)
        # Operands of an integer type convert to t first, which is always defined.
        al, ah, bl, bh = float(a.lo), float(a.hi), float(b.lo), float(b.hi)
        if op == "/":
            d = f"(fabs{'f' if t == 'float' else ''}({g.cast(t, b).x}) + {'1.0f' if t == 'float' else '1.0'})"
            m = max(abs(al), abs(ah))
            return g.bounded(f"(({g.cast(t, a).x}) / {d})", t, -m, m)
        if op == "+":
            c = (al + bl, ah + bh)
        elif op == "-":
            c = (al - bh, ah - bl)
        else:
            p = (al * bl, al * bh, ah * bl, ah * bh)
            c = (min(p), max(p))
        return g.bounded(f"({a.x} {op} {b.x})", t, *c)

    def cast(g, t, a):
        """a converted to t, clamping first when the conversion would be undefined."""
        if t in FLOATS:
            if a.t in FLOATS and t == a.t:
                return a
            return g.bounded(f"(({t})({a.x}))", t, float(a.lo), float(a.hi))
        if a.t not in FLOATS:
            lo, hi = INTS[t]
            if lo <= a.lo and a.hi <= hi:
                return E(f"(({t})({a.x}))", t, a.lo, a.hi)
            return E(f"(({t})({a.x}))", t, lo, hi)
        lo, hi = INTS[t]
        if t == "unsigned long" and g.r.random() < .25:
            # Above 2^63 the conversion takes another path.
            return E(f"((unsigned long)(9.5e18 + cld({a.x}, 1e12)))", t, 0, hi)
        if t == "unsigned long":
            m = 1.8e19
        elif t == "long":
            m = 9.2e18
        else:
            m = float(min(hi, 2147483000 if t == "int" else 4294967000))
        f = "cld" if lo < 0 else "pos"
        return E(f"(({t}){f}({a.x}, {m!r}))", t, lo, hi)

    def math(g, d):
        r = g.r
        a = g.expr(d + 1)
        t = r.choice(["float", "double"])
        a = g.cast(t, a)
        s = "f" if t == "float" else ""
        m = max(abs(a.lo), abs(a.hi))
        k = r.random()
        if k < .4:
            f = r.choice(UNARY_EXACT)
            return g.bounded(f"{f}{s}({a.x})", t, -m - 1, m + 1)
        if k < .5:
            return g.bounded(f"sqrt{s}(fabs{s}({a.x}))", t, 0, max(1.0, m))
        if k < .75:
            b = g.cast(t, g.expr(d + 1))
            n = max(abs(b.lo), abs(b.hi))
            f = r.choice(["fmin", "fmax", "copysign"])
            if r.random() < .3:
                return g.bounded(f"fmod{s}({a.x}, fabs{s}({b.x}) + {'1.0f' if s else '1.0'})", t, -m, m)
            call = f"{f}{s}({a.x}, {b.x})"
            if f in ("fmin", "fmax"):
                # C permits either sign on a zero tie. Clear it before another
                # expression can observe it, keeping the call's original type.
                call = f"({call} + 0.0{s})"
            return g.bounded(call, t, -max(m, n), max(m, n))
        if k < .82:
            n = r.randint(-4, 4)
            return g.bounded(f"ldexp{s}({a.x}, {n})", t, -m * 2.0 ** n, m * 2.0 ** n)
        # Never a constant argument: gcc folds those with another library.
        v = [p for p in g.places if p[1] == t]
        if not v:
            return a
        x = r.choice(v)[0]
        if k < .92:
            return g.bounded(f"{r.choice(INEXACT)}{s}({x})", t, -2, 2)
        return g.bounded(f"exp{s}(cld({x}, 8.0))", t, 0, 3000)

    def call(g, d):
        if not g.funcs:
            return g.read()
        if g.tables and g.r.random() < .3:
            table, result, params = g.r.choice(g.tables)
            args = ", ".join(g.arg(p, d) for p in params)
            index = g.expr(d + 1)
            return g.result(f"{table}[(int)({g.cast('int', index).x}) & 1]({args})", result)
        name, result, params = g.r.choice(g.funcs)
        if params is None:                                                       # variadic
            count = g.r.randint(0, 5)
            args = [str(count)] + [g.cast(g.ftype(), g.expr(d + 2)).x for _ in range(count)]
            return g.result(f"{name}({', '.join(args)})", result)
        return g.result(f"{name}({', '.join(g.arg(p, d) for p in params)})", result)

    def result(g, x, t):
        lo, hi = (-FLOATS[t], FLOATS[t]) if t in FLOATS else INTS[t]
        return E(x, t, lo, hi)

    def arg(g, t, d):
        return g.cast(t, g.expr(d + 1)).x

    def stored(g, t, d=0):
        return g.cast(t, g.expr(d)).x

    # ---- statements
    def writable(g):
        c = [p for p in g.places if p[2]]
        return g.r.choice(c) if c else None

    def assign(g):
        p = g.writable()
        if not p:
            return
        x, t, _ = p
        r = g.r
        k = r.random()
        if t in FLOATS:
            clamp = f"{x} = {'cld' if t == 'double' else 'clf'}({x}, {FLOATS[t]:.1f}{'f' if t == 'float' else ''});"
            if k < .55:
                return g.put(f"{x} = {g.stored(t)};")
            if k < .85:
                op = r.choice(["+=", "-=", "*=", "/="])
                e = g.expr()
                if op == "/=":
                    g.put(f"{x} /= fabs({e.x}) + 1.0;")
                elif op == "*=":
                    g.put(f"{x} *= cld({e.x}, 100.0);")
                else:
                    g.put(f"{x} {op} {e.x};")
                return g.put(clamp)
            if k < .93:
                g.put(r.choice(["{}++;", "{}--;", "++{};", "--{};"]).format(x))
                return g.put(clamp)
            q = g.writable()
            if q and q[0] != x and q[1] in FLOATS:
                return g.put(f"{x} = {q[0]} = {g.stored('float')};") if t == "float" or q[1] == t else g.put(f"{x} = {g.stored(t)};")
            return g.put(f"{x} = {g.stored(t)};")
        if k < .5:
            return g.put(f"{x} = {g.stored(t)};")
        if k < .6:
            op = r.choice(["+=", "-="])
            return g.put(f"{x} = (unsigned){x} {op[0]} (unsigned)({g.stored('int')});")
        if t in ("unsigned long", "unsigned", "long"):
            if k < .7:
                g.put(f"{x} = {x} & 1023;")
                return g.put(f"{x} {r.choice(['+=', '*=', '/='])} pos({g.expr().x}, 50.0) + 1.0;")
            return g.put(f"{x} = {g.stored(t)};")
        # A floating right side: the result has to fit the integer type.
        g.put(f"{x} = {x} & 63;")
        op = r.choice(["+=", "*=", "-=", "/="])
        signed = INTS[t][0] < 0
        if op == "-=" and not signed:
            op = "+="
        if op == "*=":
            return g.put(f"{x} *= pos({g.expr().x}, 1.5);")
        if op == "/=":
            return g.put(f"{x} /= pos({g.expr().x}, 50.0) + 1.0;")
        return g.put(f"{x} {op} {'cld' if signed else 'pos'}({g.expr().x}, 50.0);")

    def show(g, x, t):
        r = g.r
        g.n += 1
        tag = f"{g.n}"
        if t not in FLOATS:
            return g.put(f'printf("{tag} %ld %lu\\n", (long)({x}), (unsigned long)({x}));')
        k = r.random()
        if k < .45:
            return g.put(f'printf("{tag} %a\\n", {x});')
        conv = r.choice("feg" + "FEGaA")
        flags = "".join(f for f in "-+ #0" if r.random() < .15)
        width = r.choice(["", "", str(r.randint(1, 24)), "*"])
        precision = r.choice(["", "", f".{r.randint(0, 17)}", ".*", "."])
        extra = []
        if width == "*":
            extra.append(str(r.randint(-24, 24)))
        if precision == ".*":
            extra.append(str(r.randint(-2, 17)))
        fmt = f"%{flags}{width}{precision}{conv}"
        return g.put(f'printf("{tag} [{fmt}]\\n", {", ".join(extra + [x])});')

    def statement(g, depth):
        g.budget -= 1
        r = g.r
        k = r.random()
        if depth > 1 or g.budget <= 0 or k < .45:
            return g.assign()
        if k < .60:
            e = g.expr()
            return g.show(e.x, e.t)
        if k < .70:
            g.put(f"if ({g.expr().x}) {{")
            g.block(r.randint(1, 3), depth + 1)
            if r.random() < .4:
                g.put("} else {")
                g.block(r.randint(1, 2), depth + 1)
            return g.put("}")
        if k < .76:
            i = g.name("i")
            g.put(f"for (int {i} = 0; {i} < {r.randint(1, 5)}; {i}++) {{")
            g.places.append((i, "int", False))
            g.block(r.randint(1, 3), depth + 1)
            g.places.pop()
            return g.put("}")
        if k < .81:
            v = g.name("w")
            t = g.ftype()
            g.put(f"{t} {v} = {r.randint(1, 6)}{'.0f' if t == 'float' else '.0'};")
            step = r.choice(["1.0", "0.75", "1.5f", "2"])
            g.put(r.choice([f"while ({v} > 0) {{", f"while ({v} >= 0.5) {{", "do {" ]))
            last = g.lines[-1].strip()
            g.indent += 1
            g.assign()
            g.put(f"{v} -= {step};")
            g.indent -= 1
            return g.put(f"}} while ({v} > 0.25f);" if last == "do {" else "}")
        if k < .85:
            e = g.cast("int", g.expr())
            g.put(f"switch (({e.x}) & 3) {{")
            for c in range(r.randint(1, 3)):
                g.put(f"case {c}:")
                g.indent += 1
                g.assign()
                if r.random() < .7:
                    g.put("break;")
                g.indent -= 1
            g.put("default:")
            g.indent += 1
            g.assign()
            g.indent -= 1
            return g.put("}")
        if k < .91 and g.mutators:
            f, t, params = r.choice(g.mutators)
            p = g.writable()
            if p:
                call = f"{f}({', '.join(g.arg(q, 1) for q in params)})"
                return g.put(f"{p[0]} = {g.cast(p[1], g.result(call, t)).x};")
        if k < .95:
            return g.put(f'snprintf(text, sizeof text, "%g|%.3f|%e", {g.cast("double", g.expr()).x}, '
                         f'{g.cast(g.ftype(), g.expr()).x}, {g.cast("double", g.expr()).x}); puts(text);')
        return g.assign()

    def block(g, n, depth):
        g.indent += 1
        for _ in range(n):
            g.statement(depth)
        g.indent -= 1

    # ---- objects
    def declare(g, storage, prefix):
        """One object with constant initial values, adding its scalar places."""
        r = g.r
        n = g.name(prefix)
        t = g.typ()
        k = r.random()
        if k < .55:
            g.put(f"{storage}{t} {n} = {g.const(t).x};")
            g.places.append((n, t, True))
        elif k < .75:
            size = r.choice([2, 4])
            values = ", ".join(g.const(t).x for _ in range(r.randint(1, size)))
            g.put(f"{storage}{t} {n}[{size}] = {{{values}}};")
            for i in range(size):
                g.places.append((f"{n}[{i}]", t, True))
            if not storage and r.random() < .7:
                p = g.name("p")
                offset = r.randrange(size)
                g.put(f"{t} *{p} = {f'&{n}[{offset}]' if offset else n};")
                g.places.append((f"(*{p})", t, True))
                if offset + 1 < size:
                    g.places.append((f"{p}[1]", t, True))
        elif k < .92 and g.struct:
            tag, fields = g.struct
            values = ", ".join(g.const(ft).x for _, ft in fields)
            g.put(f"{storage}struct {tag} {n} = {{{values}}};")
            for f, ft in fields:
                g.places.append((f"{n}.{f}", ft, True))
            if not storage and r.random() < .6:
                p = g.name("p")
                g.put(f"struct {tag} *{p} = &{n};")
                f, ft = r.choice(fields)
                g.places.append((f"{p}->{f}", ft, True))
        else:
            union, member, bits = r.choice([("FloatBits", "f", "unsigned"), ("DoubleBits", "d", "unsigned long")])
            ft = "float" if member == "f" else "double"
            g.put(f"{storage}union {union} {n} = {{{g.const(ft).x}}};")
            g.places.append((f"{n}.{member}", ft, True))
            g.places.append((f"{n}.bits", bits, False))

    def function(g, mutator):
        r = g.r
        n = g.name("m" if mutator else "f")
        result = g.ftype() if r.random() < .75 else r.choice(list(INTS))
        params = [(g.name("a"), g.typ()) for _ in range(r.randint(1, 4))]
        saved = list(g.places)
        g.places = [p for p in g.places] + [(a, t, True) for a, t in params]
        if not mutator:
            g.places = [(x, t, False) for x, t, _ in g.places] + []
        g.lines.append(f"static {result} {n}({', '.join(f'{t} {a}' for a, t in params)}) {{")
        g.indent = 1
        if mutator:
            s = g.name("s")
            t = g.typ()
            g.put(f"static {t} {s} = {g.const(t).x};")
            g.places.append((s, t, True))
            for _ in range(r.randint(1, 3)):
                g.assign()
        else:
            t = g.ftype()
            v = g.name("v")
            g.put(f"{t} {v} = {g.stored(t, 1)};")
            g.places.append((v, t, False))
        e = g.cast(result, g.expr(1))
        g.put(f"return {e.x};")
        g.lines.append("}")
        g.places = saved
        (g.mutators if mutator else g.funcs).append((n, result, [t for _, t in params]))

    def variadic(g):
        n = g.name("sum")
        g.lines += [f"static double {n}(int count, ...) {{",
                    "    va_list list;",
                    "    va_start(list, count);",
                    "    double total = 0;",
                    "    for (int i = 0; i < count; i++) total = cld(total + va_arg(list, double), 1e12);",
                    "    va_end(list);",
                    "    return total;",
                    "}"]
        g.funcs.append((n, "double", None))

    def program(g):
        r = g.r
        g.lines = ["#include <stdio.h>", "#include <math.h>", "#include <stdarg.h>",
                   "static double cld(double x, double m) { return x > m ? m : x < -m ? -m : x; }",
                   "static float clf(float x, float m) { return x > m ? m : x < -m ? -m : x; }",
                   "static double pos(double x, double m) { return cld(fabs(x), m); }",
                   "static double zero = 0.0;",
                   "static double nan_value, inf_value, negative_zero;",
                   "static float nan_float;",
                   "static char text[400];",
                   "union FloatBits { float f; unsigned bits; };",
                   "union DoubleBits { double d; unsigned long bits; };"]
        g.struct = None
        if r.random() < .7:
            tag = g.name("S")
            fields = [(g.name("m"), r.choice([g.ftype(), g.typ()])) for _ in range(r.randint(2, 5))]
            g.lines.append(f"struct {tag} {{ {' '.join(f'{t} {f};' for f, t in fields)} }};")
            g.struct = (tag, fields)
        for _ in range(r.randint(2, 5)):
            g.declare(r.choice(["", "static "]), "g")
        for _ in range(r.randint(1, 3)):
            g.function(False)
        if r.random() < .6:
            g.variadic()
        if r.random() < .6:
            usable = [f for f in g.funcs if f[2] is not None]
            f = r.choice(usable)
            same = [q for q in usable if q[1] == f[1] and q[2] == f[2]]
            n = g.name("table")
            g.lines.append(f"static {f[1]} (*{n}[2])({', '.join(f[2])}) = {{{r.choice(same)[0]}, {r.choice(same)[0]}}};")
            g.tables.append((n, f[1], f[2]))
        if r.random() < .5:
            g.function(True)
        g.lines.append("int main(void) {")
        g.indent = 1
        g.put("nan_value = zero / zero; inf_value = 1.0 / zero; negative_zero = -zero; nan_float = nan_value;")
        for _ in range(r.randint(2, 6)):
            g.declare("static " if r.random() < .15 else "", "v")
        for _ in range(r.randint(8, 18)):
            g.statement(0)
        for x, t, _ in list(g.places):
            g.show(x, t)
        g.put("return 0;")
        g.lines.append("}")
        return "\n".join(g.lines) + "\n"


def program(seed):
    return Gen(seed).program()


if __name__ == "__main__":
    sys.stdout.write(program(int(sys.argv[1])))
