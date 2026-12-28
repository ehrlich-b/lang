"""Random C programs inside what lang's C reader supports. Every value carries its range, so nothing overflows, divides by zero or reads out of bounds.
gen.py SEED prints one program. AVOID lists features with a known lang bug, so one bug doesn't hide the rest."""
import os, random, re, sys

AVOID = set()                                                                    # a feature with a known lang bug goes here, for example "^=" until lang c3eb64ec
B = {"signed char": (8, 1), "unsigned char": (8, 0), "short": (16, 1), "unsigned short": (16, 0), "int": (32, 1), "unsigned": (32, 0), "long": (64, 1), "unsigned long": (64, 0),
     "int8_t": (8, 1), "uint8_t": (8, 0), "int16_t": (16, 1), "uint16_t": (16, 0), "int32_t": (32, 1), "uint32_t": (32, 0), "int64_t": (64, 1), "uint64_t": (64, 0), "char": (8, 1), "long long": (64, 1), "unsigned long long": (64, 0)}
T = list(B); FEATURES = "struct union ptr fptr switch goto dowhile static recur strings ternary comma incexpr aggcopy literal2d enum mutate chain narrowret logic sizeof".split()


def rng_of(t): w, s = B[t]; return (-(1 << w - 1), (1 << w - 1) - 1) if s else (0, (1 << w) - 1)
def promote(t): return t if B[t][0] >= 32 else "int"
def common(a, b):
    a, b = promote(a), promote(b); (wa, sa), (wb, sb) = B[a], B[b]
    if wa != wb: return a if wa > wb else b
    return a if not sa else b
def conv(t, lo, hi): a, b = rng_of(t); return (lo, hi) if a <= lo and hi <= b else (a, b)


class E:                                                                          # an expression: its text, C type and range
    def __init__(s, x, t, lo=None, hi=None): s.x, s.t = x, t; a, b = rng_of(t); s.lo, s.hi = (a if lo is None else lo), (b if hi is None else hi)


class Gen:
    def __init__(g, seed):
        g.r = random.Random(seed); g.out = []; g.on = {f for f in FEATURES if g.r.random() < .6}; g.n = 0; g.structs = {}; g.anon = set(); g.glob = []; g.funcs = []; g.muts = []; g.tables = []; g.enums = []; g.vars = []; g.locked = set(); g.mult = 1; g.cost = 0; g.pure = True; g.loops = 0
    def name(g, p): g.n += 1; return f"{p}{g.n}"
    def typ(g): return g.r.choice(T)

    # ---- constants
    def const(g, t=None):
        r = g.r; k = r.random()
        if k < .08 and g.enums: n, v = r.choice(g.enums); return E(n, "int", v, v)
        if k < .15: v = r.choice([48, 65, 97, 122, 10, 0, 92, 39]); return E({10: "'\\n'", 0: "'\\0'", 92: "'\\\\'", 39: "'\\''"}.get(v, f"'{chr(v)}'"), "int", v, v)
        v = r.choice([0, 1, 2, 3, 5, 7, 8, 15, 16, 31, 63, 100, 127, 128, 255, 256, 1000, 32767, 32768, 65535, 65536, 2147483647, 2147483648, 4294967295, 4294967296, (1 << 63) - 1, r.getrandbits(8), r.getrandbits(16), r.getrandbits(32), r.getrandbits(62)])
        if k < .3 and v < 1 << 63: return E(f"(-{v}{'L' if v > 2147483647 else ''})", "long" if v > 2147483647 else "int", -v, -v)
        f = r.random()
        if f < .25: x = hex(v) if r.random() < .7 else "0" + oct(v)[2:]; return E(x, "int" if v < 1 << 31 else "unsigned" if v < 1 << 32 else "long", v, v)
        if f < .45: return E(f"{v}{r.choice(['u', 'U'])}", "unsigned" if v < 1 << 32 else "unsigned long", v, v)
        if f < .6: return E(f"{v}{r.choice(['L', 'l' if v % 2 else 'L'])}", "long", v, v)
        if f < .7: return E(f"{v}{r.choice(['UL', 'ull'])}", "unsigned long", v, v)
        return E(str(v), "int" if v < 1 << 31 else "long", v, v)

    # ---- places that hold a scalar
    def paths(g, x, t, d=0):
        """A random scalar inside an object of type t reached by text x."""
        r = g.r
        if isinstance(t, str) and t in B: return x, t
        if isinstance(t, tuple): i = g.index(t[1], d); return g.paths(f"{x}[{i}]", t[0], d)
        f, ft = r.choice(g.structs[t]); return g.paths(f"{x}.{f}", ft, d)
    def index(g, n, d):
        if g.r.random() < .4 or d > 2: return str(g.r.randrange(n))
        e = g.expr(d + 2); return f"({e.x}) & {n - 1}" if g.r.random() < .7 else f"({g.unsigned(e).x}) % {n}{g.r.choice(['', 'u'])}"
    def pick(g, d=0, write=False):
        c = [v for v in g.vars + g.glob if not (write and (v[0] in g.locked or v[2] == "const" or (g.pure and v[2] == "global")))]
        if g.pure and write: c = [v for v in c if v[2] != "ptr"]
        if not c: return None
        x, t, k = g.r.choice(c)
        if k == "ptr":                                                            # a pointer to the first of n elements
            b, n = t; q = g.r.random(); i = g.index(n, d)
            return g.paths(f"{x}[{i}]" if q < .4 else f"(*({x} + ({i})))" if q < .7 or n > 1 and q < .8 else f"(*{x})", b, d)
        return g.paths(x, t, d)

    # ---- expressions without side effects
    def unsigned(g, e): return e if not B[promote(e.t)][1] else E(f"({'unsigned' if B[promote(e.t)][0] == 32 else g.r.choice(['unsigned long', 'uint64_t'])}){g.par(e.x)}", "unsigned" if B[promote(e.t)][0] == 32 else "unsigned long", *(conv("unsigned" if B[promote(e.t)][0] == 32 else "unsigned long", e.lo, e.hi)))
    def par(g, x): return x if re.fullmatch(r"\w+|\([^()]*\)", x) else f"({x})"
    def small(g, e):
        k = g.r.choice([3, 7, 15, 31, 255, 1023]); f = g.r.random(); t = promote(e.t)
        if f < .6: return E(f"({g.par(e.x)} & {k})", t, 0, k)
        lo = 0 if e.lo >= 0 else -k + 1; return E(f"({g.par(e.x)} % {k})", t, lo, k - 1)
    def fit(g, op, a, b, right_only=False):
        """a op b for + - *, without signed overflow."""
        for go in range(3):
            t = common(a.t, b.t); lo, hi = rng_of(t); (al, ah), (bl, bh) = conv(t, a.lo, a.hi), conv(t, b.lo, b.hi)
            c = [al + bl, ah + bh] if op == "+" else [al - bh, ah - bl] if op == "-" else [al * bl, al * bh, ah * bl, ah * bh]; l, h = min(c), max(c)
            if not B[t][1]: return a, b, t, *((l, h) if lo <= l and h <= hi else (lo, hi))
            if lo <= l and h <= hi: return a, b, t, l, h
            if right_only or g.r.random() < .4:
                u = "unsigned" if B[t][0] == 32 else "unsigned long"; b = E(f"({u}){g.par(b.x)}", u, *conv(u, b.lo, b.hi))
            elif go: a, b = g.small(a), g.small(b)
            else: b = g.small(b); a = g.small(a) if g.r.random() < .6 else a
        a, b = g.unsigned(a), g.unsigned(b); t = common(a.t, b.t); return a, b, t, *rng_of(t)
    def divisor(g, b): return g.r.choice([E(f"(({b.x}) & 63) + 1", promote(b.t), 1, 64), *(E(str(k), "int", k, k) for k in (2, 3, 7, 10, 255)), E("(-3)", "int", -3, -3)])
    def expr(g, d=0):
        r = g.r; k = r.random()
        if d > 3 or k < .12: return g.const()
        if k < .38:
            p = g.pick(d); return E(*p) if p else g.const()
        if k < .56:
            op = r.choice("++-*"); a, b, t, l, h = g.fit(op, g.expr(d + 1), g.expr(d + 1)); return E(f"({g.par(a.x)} {op} {g.par(b.x)})", t, l, h)
        if k < .62:
            op = r.choice("/%"); a, b = g.expr(d + 1), g.divisor(g.expr(d + 2)); t = common(a.t, b.t); s = B[t][1]
            return E(f"({g.par(a.x)} {op} {g.par(b.x)})", t, *((-max(abs(a.lo), abs(a.hi)), max(abs(a.lo), abs(a.hi))) if s and op == "/" and max(abs(a.lo), abs(a.hi)) <= rng_of(t)[1] else (None, None)))
        if k < .70:
            op = r.choice("&|^"); a, b = g.expr(d + 1), g.expr(d + 1); t = common(a.t, b.t); (al, ah), (bl, bh) = conv(t, a.lo, a.hi), conv(t, b.lo, b.hi)
            rg = (None, None) if al < 0 or bl < 0 else (0, min(ah, bh)) if op == "&" else (0, (1 << max(ah, bh).bit_length()) - 1); return E(f"({g.par(a.x)} {op} {g.par(b.x)})", t, *rg)
        if k < .77:
            a = g.expr(d + 1)
            if r.random() < .5: a = g.unsigned(a)
            w = B[promote(a.t)][0]; n = r.randrange(w) if r.random() < .5 else None; s = str(n) if n is not None else f"({g.expr(d + 2).x} & {w - 1})"
            if r.random() < .5: return E(f"({g.par(a.x)} >> {s})", promote(a.t), min(a.lo, 0), max(a.hi, 0))
            a = g.unsigned(a); return E(f"({g.par(a.x)} << {s})", promote(a.t))
        if k < .83 and "logic" in g.on:
            a, b = g.expr(d + 1), g.expr(d + 1); return E(f"({g.par(a.x)} {r.choice(['<', '>', '<=', '>=', '==', '!=', '&&', '||'])} {g.par(b.x)})", "int", 0, 1)
        if k < .87:
            a = g.expr(d + 1); f = r.random(); t = promote(a.t)
            if f < .35: return E(f"(!{g.par(a.x)})", "int", 0, 1)
            if f < .7: return E(f"(~{g.par(a.x)})", t, *((-a.hi - 1, -a.lo - 1) if B[t][1] else (None, None)))
            if B[t][1] and a.lo <= rng_of(t)[0]: a = g.unsigned(a); t = promote(a.t)
            return E(f"(-{g.par(a.x)})", t, *((-a.hi, -a.lo) if B[t][1] else (None, None)))
        if k < .92: a = g.expr(d + 1); t = g.typ(); return E(f"(({t}){g.par(a.x)})", t, *conv(t, a.lo, a.hi))
        if k < .94 and "ternary" in g.on:
            c, a, b = g.expr(d + 1), g.expr(d + 1), g.expr(d + 1); t = common(a.t, b.t); (al, ah), (bl, bh) = conv(t, a.lo, a.hi), conv(t, b.lo, b.hi); return E(f"({g.par(c.x)} ? {g.par(a.x)} : {g.par(b.x)})", t, min(al, bl), max(ah, bh))
        if k < .95 and "comma" in g.on: a, b = g.expr(d + 2), g.expr(d + 1); return E(f"({a.x}, {b.x})", b.t, b.lo, b.hi)
        if k < .96 and "sizeof" in g.on: t = g.typ(); return E(f"sizeof({t})", "unsigned long", B[t][0] // 8, B[t][0] // 8)
        if k < .97 and "strings" in g.on: return E(f"\"{r.choice(['abcd', 'x\\ty', '0\\1277', 'q\\0z'])}\"[{g.index(4 if 0 else 2, d)}]", "char", 0, 127)
        return g.call(d)
    def call(g, d):
        c = [f for f in g.funcs if f[3] * g.mult < 4000]
        if not c: return g.const()
        f, t, a, cost = g.r.choice(c); g.cost += cost * g.mult; x = ", ".join(g.expr(d + 2).x for _ in a)
        tb = [q for q in g.tables if q[1] == t and len(q[2]) == len(a)]
        if tb and g.r.random() < .5: n, _, _, k = g.r.choice(tb); return E(f"{n}[{g.index(k, d)}]({x})", t)
        return E(f"{f}({x})", t)

    # ---- statements, one per line so that the shrinker can take lines away
    def put(g, s): g.out.append("    " * g.ind + s); g.cost += g.mult
    def store(g):
        r = g.r; p = g.pick(write=True)
        if not p: return
        x, t = p; a = E(x, t); e = g.expr(); k = r.random(); w, s = B[promote(t)]
        if k < .4: return g.put(f"{x} = {e.x};")
        if k < .65: op = r.choice("+-*"); _, b, *_ = g.fit(op, a, e, True); return g.put(f"{x} {op}= {b.x};")
        if k < .73: return g.put(f"{x} {r.choice('/%')}= {g.divisor(e).x};")
        if k < .85: op = r.choice([o for o in ("&=", "|=", "^=") if o not in AVOID]); return g.put(f"{x} {op} {e.x};")
        if k < .92: return g.put(f"{x} {'>>=' if s or r.random() < .5 else '<<='} {r.randrange(min(w, B[t][0]))};")
        if not s or B[t][0] < 32: return g.put(r.choice(["{}++;", "{}--;", "++{};", "--{};"]).format(x))
        g.put(f"{x} = {e.x};")
    def local(g, k="var"):
        r = g.r; n = g.name("v"); f = r.random()
        if f < .55 or not g.structs: t = g.typ(); e = g.expr(1); g.put(f"{'const ' if r.random() < .1 else ''}{t} {n} = {e.x};"); g.vars.append((n, t, "const" if "const " in g.out[-1] else "local"))
        elif f < .8: t = g.typ(); m = r.choice([2, 4, 8]); g.put(f"{t} {n}[{m}] = {{{', '.join(g.expr(2).x for _ in range(r.randint(1, m)))}}};"); g.vars.append((n, (t, m), "local"))
        else: s = r.choice(list(g.structs)); g.put(f"{s} {n};"); g.put(f"memset(&{n}, {r.choice([0, 0, 1, 255])}, sizeof {n});"); g.vars.append((n, s, "local"))
    def ptr(g):
        c = [v for v in g.vars + g.glob if isinstance(v[1], tuple) and v[2] in ("local", "global")]
        if not c: return
        x, (t, m), _ = g.r.choice(c); n = g.name("p"); off = g.r.randrange(m) if g.r.random() < .4 else 0; dec = f"*{n}" if not isinstance(t, tuple) else f"(*{n})[{t[1]}]"; base = t if not isinstance(t, tuple) else t[0]
        if isinstance(base, tuple): return
        k = 1
        while k * 2 <= m - off: k *= 2
        g.put(f"{base} {dec} = {f'&{x}[{off}]' if off or g.r.random() < .5 else x};"); g.vars.append((n, (t, k), "ptr"))
    def block(g, n, depth):
        keep = len(g.vars); g.ind += 1
        for _ in range(n): g.stmt(depth)
        g.ind -= 1; del g.vars[keep:]
    def loop(g, depth, body):
        r = g.r; n = r.choice([1, 2, 3, 5, 8]); i = g.name("i"); k = r.random(); m = g.mult; keep = len(g.vars); t = r.choice(["int", "unsigned", "long", "uint8_t", "short"])
        if k < .5: g.put(f"for ({t} {i} = 0; {i} < {n}; {i}{r.choice(['++', ' += 1'])}) {{"); hi, end = n, "}"
        elif k < .65: g.put(f"for (unsigned {i} = {n}; {i}-- > 0;) {{"); hi, end, t = n, "}", "unsigned"
        elif k < .8 or "dowhile" not in g.on: g.put(f"{t} {i} = {n};"); g.put(f"while ({i}-- > 0) {{"); hi, end = n, "}"
        else: g.put(f"{t} {i} = 0;"); g.put("do {"); hi, end = n, f"}} while (++{i} < {n});"
        g.vars.append((i, t, "local")); g.locked.add(i); g.mult *= n; g.loops += 1; body(); g.loops -= 1; g.mult = m; g.put(end); del g.vars[keep:]
    def stmt(g, depth):
        r = g.r; k = r.random()
        if depth > 2 or g.cost > 30000 or k < .42: return g.store()
        if k < .52: return g.local()
        if k < .57 and "ptr" in g.on: return g.ptr()
        if k < .66:
            g.put(f"if ({g.expr().x}) {{"); g.block(r.randint(1, 3), depth + 1)
            if r.random() < .5: g.put("} else {"); g.block(r.randint(1, 2), depth + 1)
            return g.put("}")
        if k < .76 and g.mult < 200: return g.loop(depth, lambda: g.block(r.randint(1, 4), depth + 1))
        if k < .81 and "switch" in g.on:
            n = r.choice([2, 4, 8]); g.put(f"switch ({f'(int)' if r.random() < .3 else ''}(({g.expr().x}) & {n - 1})) {{"); cs = r.sample(range(n), r.randint(1, n)); de = r.choice([None, *range(len(cs))])
            for j, c in enumerate(cs):
                if j == de: g.put("default:")
                g.put(f"case {c}:" if r.random() < .8 else f"case {hex(c)}:"); g.put("{"); g.block(r.randint(1, 2), depth + 1); g.put("}")
                if r.random() < .7: g.put("break;")
            return g.put("}")
        if k < .84 and g.loops: return g.put(f"if ({g.expr().x}) {r.choice(['break', 'continue'])};")
        if k < .87 and "goto" in g.on and g.mult < 100:
            l = g.name("L"); f = r.random()
            if f < .5: g.put("{"); g.loop(depth, lambda: (g.block(1, depth + 1), g.put(f"if ({g.expr().x}) goto {l};"), g.block(1, depth + 1))); g.put("}"); return g.put(f"{l}: ;")
            c = g.name("k"); m = g.mult; g.put("{"); g.put(f"int {c} = 0;"); g.put(f"{l}: ;"); g.mult *= 3; g.block(2, depth + 1); g.mult = m; g.put(f"if (++{c} < 3) goto {l};"); return g.put("}")
        if k < .91 and "incexpr" in g.on:                                         # one side effect, on a local that nothing else in the statement names
            c = [v for v in g.vars if v[2] == "local" and v[1] in B and (not B[v[1]][1] or B[v[1]][0] < 32) and v[0] not in g.locked]; p = g.pick(write=True); e = g.expr(1)
            if c and p:
                v = r.choice(c)[0]
                if not re.search(rf"\b{v}\b", e.x + p[0]): a = E(r.choice(["{}++", "++{}", "{}--", "--{}"]).format(v), next(q[1] for q in c if q[0] == v)); a, b, *_ = g.fit(r.choice("+-*"), a, e, True); return g.put(f"{p[0]} = ({a.x}) + (unsigned long)({b.x});")
            return g.store()
        if k < .94 and "chain" in g.on:
            c = [v for v in g.vars if v[2] == "local" and v[1] in B and v[0] not in g.locked]; p = g.pick(write=True); e = g.expr()
            if c and p:
                v = r.choice(c)[0]
                if not re.search(rf"\b{v}\b", e.x + p[0]): return g.put(f"{p[0]} = {v} = {e.x};")
            return g.store()
        if k < .97 and "aggcopy" in g.on and g.structs:
            c = [v for v in g.vars + ([] if g.pure else g.glob) if v[1] in g.structs and v[2] != "ptr"]
            if c:
                a = r.choice(c); b = [v for v in g.vars + g.glob if v[1] == a[1] and v[0] != a[0]]; fl = [(f, t) for f, t in g.structs[a[1]] if t in B and f not in g.anon]
                if b and r.random() < .6: return g.put(f"{a[0]} = {r.choice(b)[0]};")
                if fl and "union" not in a[1]: f = r.sample(fl, r.randint(1, len(fl))); return g.put(f"{a[0]} = ({a[1]}){{{', '.join(f'.{n} = {g.expr(2).x}' for n, _ in f)}}};")
            return g.store()
        if g.muts and not g.pure and "mutate" in g.on:
            c = [m for m in g.muts if m[3] * g.mult < 4000]; p = g.pick(write=True)
            if c and p:
                f, t, a, cost = r.choice(c); g.cost += cost * g.mult; x = ", ".join(g.expr(2).x for _ in a); v = g.name("v"); g.put(f"{t} {v} = {f}({x});"); g.vars.append((v, t, "local")); return
        g.store()

    # ---- the program
    def struct(g):
        n = g.name("S"); u = "union" in g.on and g.r.random() < .3; kind = "union" if u else "struct"; f = []; body = []
        for _ in range(g.r.randint(2, 5)):
            m = g.name("m"); k = g.r.random(); t = g.r.choice([q for q in T if not u or not B[q][1]])
            if k < .6: f.append((m, t)); body.append(f"{t} {m};")
            elif k < .8: z = g.r.choice([2, 4]); f.append((m, (t, z))); body.append(f"{t} {m}[{z}];")
            elif k < .9 and g.structs and not u: s = g.r.choice(list(g.structs)); f.append((m, s)); body.append(f"{s} {m};")
            elif not u and "union" in g.on: a, b = g.name("m"), g.name("m"); f += [(a, "unsigned"), (b, ("unsigned short", 2))]; g.anon.add(a); body.append(f"union {{ unsigned {a}; unsigned short {b}[2]; }};")
            else: f.append((m, t)); body.append(f"{t} {m};")
        s = f"{kind} {n}"; g.structs[s] = f; g.out += [s + " {"] + ["    " + b for b in body] + ["};"]
    def init(g, t):                                                               # a constant initializer
        if t in B: e = g.const(); return e.x
        if isinstance(t, tuple): return "{" + ", ".join((f"[{i}] = " if g.r.random() < .15 else "") + g.init(t[0]) for i in range(g.r.randint(1, t[1]))) + "}"
        return "{" + ", ".join(g.init(ft) for f, ft in g.structs[t][:1 if t.startswith("union") else 1]) + "}"
    def decl(g, x, t):
        s = x
        while isinstance(t, tuple): s += f"[{t[1]}]"; t = t[0]
        return f"{t} {s}"
    def func(g, kind):
        r = g.r; n = g.name({"pure": "f", "mut": "m", "main": "main"}[kind]) if kind != "main" else "main"; t = g.typ() if "narrowret" in g.on else r.choice(["int", "long", "unsigned"]); a = [(g.name("a"), g.typ()) for _ in range(r.randint(1, 4))] if kind != "main" else []
        if kind == "main": t = "int"
        g.vars = [(x, q, "local") for x, q in a]; g.pure = kind == "pure"; g.cost = 1; g.mult = 1; g.ind = 1; g.loops = 0; g.locked = set(); g.out.append(f"{'static ' if kind != 'main' else ''}{t} {n}({', '.join(f'{q} {x}' for x, q in a) or 'void'}) {{")
        if kind == "mut" and "static" in g.on: s = g.name("s"); q = g.typ(); g.put(f"static {q} {s} = {g.const().x};"); g.vars.append((s, q, "local"))
        if kind == "pure" and "recur" in g.on and r.random() < .3: g.put(f"if ((({a[0][0]}) & 7) == 0) return {g.expr(1).x};"); e = g.unsigned(g.expr(1)); g.vars = []; g.out.append(f"    return (unsigned long){n}({', '.join([f'({a[0][0]} & 7) - 1'] + [g.const().x for _ in a[1:]])}) * 3u + ({e.x});"); g.out.append("}"); g.funcs.append((n, t, a, 40)); return
        for _ in range(r.randint(1, 2)): g.local()
        for _ in range(r.randint(2, 6) if kind != "main" else r.randint(5, 12)):
            g.stmt(0)
            if kind == "main" and r.random() < .5: g.put(f"printf(\"{len(g.out)} %ld\\n\", (long)({g.expr(1).x}));")
        if kind == "main":
            for x, q, k in g.glob + [v for v in g.vars if v[2] == "local"]:
                for _ in range(1 if q in B else 3): p, pt = g.paths(x, q, 3); g.put(f"printf(\"{p.replace('%', '%%')} %ld\\n\", (long){p});")
            g.put("return 0;")
        else: g.put(f"return {g.expr().x};"); (g.funcs if kind == "pure" else g.muts).append((n, t, a, g.cost))
        g.out.append("}")
    def program(g):
        r = g.r; g.out = ["#include <stdio.h>", "#include <stdint.h>", "#include <string.h>"]; g.ind = 0
        if "enum" in g.on:
            v, b = r.randint(-5, 50), []
            for _ in range(r.randint(2, 5)): n = g.name("K"); v = r.randint(-300, 70000) if r.random() < .3 else v + 1; g.enums.append((n, v)); b.append(f"{n} = {v}")
            g.out.append("enum { " + ", ".join(b) + " };")
        if "struct" in g.on:
            for _ in range(r.randint(1, 3)): g.struct()
        for _ in range(r.randint(2, 7)):
            t = g.typ(); k = r.random()
            if k > .8 and g.structs: t = r.choice(list(g.structs)); t = (t, 2) if r.random() < .4 else t
            elif k > .55: t = (t, r.choice([2, 4, 8])); t = (t, 2) if "literal2d" in g.on and r.random() < .4 else t
            n = g.name("g"); g.out.append(f"{'static ' if r.random() < .5 else ''}{g.decl(n, t)}{' = ' + g.init(t) if r.random() < .8 else ''};"); g.glob.append((n, t, "global"))
        for _ in range(r.randint(1, 4)): g.func("pure")
        if "fptr" in g.on:
            f = r.choice(g.funcs); same = [q for q in g.funcs if q[1] == f[1] and [z for _, z in q[2]] == [z for _, z in f[2]]]; n = g.name("tb"); g.out.append(f"static {f[1]} (*{n}[2])({', '.join(z for _, z in f[2])}) = {{{r.choice(same)[0]}, {r.choice(same)[0]}}};"); g.tables.append((n, f[1], f[2], 2))
        if "mutate" in g.on:
            for _ in range(r.randint(1, 2)): g.func("mut")
        g.func("main"); return "\n".join(g.out) + "\n"


def program(seed): return Gen(seed).program()
if __name__ == "__main__": sys.stdout.write(program(int(sys.argv[1])))
