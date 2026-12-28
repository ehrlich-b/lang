"""Random C programs with what the lane's generators never make: variables, small arrays, structs and strings declared inside loops that run up to 3,000,000 passes. A reader that takes new stack for them on every pass runs out of it.
Every program is defined C: sums are unsigned, signed values stay small, every object is set before it's read, every index is taken modulo the length. A seed always means the same program."""
import random, sys

WHOLE = {"unsigned char": 255, "short": 30000, "int": 1000000, "unsigned": 4294967295, "long long": 1000000000000, "unsigned long long": None}


class G:
    def __init__(s, seed): s.r = random.Random(f"loops-{seed}"); s.n = 0; s.fun = []; s.floats = s.r.random() < .5
    def new(s, k): s.n += 1; return f"{k}{s.n}"
    def e(s, env, d=2):
        """An unsigned long long, from what is in scope."""
        r = s.r; k = r.random()
        if d == 0 or k < .3:
            v = [x for x in env if x[1] == "int"]; a = [x for x in env if x[1] == "arr"]; c = r.random()
            if v and c < .5: return f"(unsigned long long){r.choice(v)[0]}"
            if a and c < .75: n, _, k = r.choice(a); return f"(unsigned long long){n}[{s.e([], 0)} % {k}]"
            return r.choice(["h", "i", f"{r.randrange(1, 1 << 30)}ull"])
        if k < .7: return f"({s.e(env, d - 1)} {r.choice('+*^-|&')} {s.e(env, d - 1)})"
        if k < .8: return f"({s.e(env, d - 1)} {r.choice(['<<', '>>'])} {r.randrange(1, 31)})"
        if k < .92: return f"({s.e(env, d - 1)} & {1 << r.randrange(8)} ? {s.e(env, d - 1)} : {s.e(env, d - 1)})"
        return f"(unsigned long long)({s.e(env, d - 1)} % {r.randrange(3, 99)} > {r.randrange(1, 40)} {r.choice(['&&', '||'])} {s.e(env, d - 1)} % 7 < {r.randrange(1, 7)})"
    def small(s, t, x): m = WHOLE[t]; return x if m is None else f"({t})({x} % {m + 1})"
    def decl(s, env, pad):
        r = s.r; k = r.random(); t = r.choice(list(WHOLE)); o = []
        if k < .3:
            v = s.new("v"); o.append(f"{t} {v} = {s.small(t, s.e(env))};")
            if r.random() < .5: p = s.new("p"); o.append(f"{t} *{p} = &{v}; *{p} = {s.small(t, s.e(env + [(v, 'int')], 1))};")
            env.append((v, "int"))
        elif k < .6:
            a = s.new("a"); n = r.choice([2, 3, 4, 5, 8, 16])
            if r.random() < .5: o.append(f"{t} {a}[{n}] = {{ {', '.join(s.small(t, s.e(env, 1)) for _ in range(r.randrange(1, min(n, 4) + 1)))} }};")
            else: j = s.new("j"); o.append(f"{t} {a}[{n}]; for (int {j} = 0; {j} < {n}; {j}++) {a}[{j}] = {s.small(t, f'({s.e(env, 1)} + (unsigned long long){j})')};")
            o.append(f"{a}[{s.e(env, 1)} % {n}] = {s.small(t, s.e(env, 1))};"); env.append((a, "arr", n))
        elif k < .75:
            p = s.new("s"); o.append(f"struct P {p} = {{ {s.small('int', s.e(env, 1))}, {s.small('short', s.e(env, 1))}, {{ {s.small('unsigned char', s.e(env, 1))} }}, {s.e(env, 1)} }};"); q = s.new("p")
            o.append(f"struct P *{q} = &{p}; {q}->d ^= (unsigned long long){q}->a + {q}->c[{s.e(env, 0)} % 6]; {q}->c[{r.randrange(6)}] = {s.small('unsigned char', s.e(env, 1))};"); env += [(f"{p}.d", "int"), (f"{p}.b", "int"), (f"{p}.c", "arr", 6)]
        elif k < .87 or not s.floats:
            b = s.new("b"); w = r.choice(["loop", "stack", "a", "three million", "x\\ty"]); n = len(w.encode().decode("unicode_escape")) + 1; o.append(f"char {b}[] = \"{w}\"; {b}[{s.e(env, 0)} % {n}] = (char)({s.e(env, 0)} % 100 + 20);"); env.append((b, "arr", n))
        else:
            d = s.new("d"); f = r.choice(["double", "float"]); o.append(f"{f} {d}[2] = {{ ({f})({s.e(env, 1)} % 1024) * 0.5{'f' if f == 'float' else ''}, 0.25{'f' if f == 'float' else ''} }}; {d}[1] = {d}[0] + {d}[1]; h += (unsigned long long)({d}[1] * 4.0{'f' if f == 'float' else ''});")
        return [pad + x for x in o]
    def block(s, env, pad, depth, inner):
        r = s.r; env = list(env); o = []
        for _ in range(r.randrange(1, 4 if depth else 5)):
            o += s.decl(env, pad); k = r.random()
            if depth < 2 and k < .16: o += [f"{pad}if ({s.e(env, 1)} & {1 << r.randrange(4)}) {{", *s.block(env, pad + "  ", depth + 1, inner), f"{pad}}} else {{", *s.block(env, pad + "  ", depth + 1, inner), pad + "}"]
            elif depth < 2 and k < .28: o += [pad + "{", *s.block(env, pad + "  ", depth + 1, inner), pad + "}"]
            elif depth < 2 and k < .42 and not inner:
                j = s.new("j"); n = r.randrange(2, 4); w = r.randrange(3); body = s.block(env, pad + "  ", depth + 1, True); jump = [f"{pad}  if (h % {r.randrange(3, 50)} == 0) {r.choice(['break', 'continue'])};"] if w == 0 and r.random() < .5 else []
                o += {0: [f"{pad}for (int {j} = 0; {j} < {n}; {j}++) {{", *jump, *body, pad + "}"], 1: [f"{pad}int {j} = {n};", f"{pad}while ({j}-- > 0) {{", *body, pad + "}"], 2: [f"{pad}int {j} = 0;", f"{pad}do {{", *body, f"{pad}}} while (++{j} < {n});"]}[w]
            elif depth < 2 and k < .52: o += [f"{pad}switch ({s.e(env, 1)} % 3) {{", f"{pad}case 0: {{", *s.block(env, pad + "  ", depth + 1, inner), f"{pad}  break; }}", f"{pad}case 1: {{", *s.block(env, pad + "  ", depth + 1, inner), pad + "}", f"{pad}default: h += 3;", pad + "}"]
            elif k < .6 and s.fun: o.append(f"{pad}h += {r.choice(s.fun)}({s.e(env, 1)}, {s.e(env, 1)});")
            o.append(f"{pad}h = h * {r.randrange(3, 99, 2)} + {s.e(env)};")
        return o


def program(seed):
    g = G(seed); r = g.r; o = ["#include <stdio.h>", "", "struct P { int a; short b; unsigned char c[6]; unsigned long long d; };", ""]
    for _ in range(r.randrange(3)):
        f = f"f{len(g.fun) + 1}"; body = g.block([], "    ", 1, True); o += [f"static unsigned long long {f}(unsigned long long h, unsigned long long i) {{", f"  for (int k = 0; k < {r.randrange(1, 4)}; k++) {{", *body, "  }", "  return h;", "}", ""]; g.fun.append(f)
    body = g.block([], "    ", 0, False); size = sum(len(x) for x in body); n = 3000000 if size < 700 else 1000000 if size < 2200 else 300000
    loop = r.choice([f"for (unsigned long long i = 0; i < {n}; i++) {{", f"unsigned long long i = 0;\n  while (i++ < {n}) {{"])
    skip = [f"    if (h % {r.randrange(5, 90)} == 1) {{ h += i; continue; }}"] if r.random() < .3 else []
    return "\n".join([*o, "int main(void) {", f"  unsigned long long h = {r.randrange(1 << 40)}ull;", "  " + loop, *skip, *body, "  }", '  printf("%llu\\n", h);', "  return 0;", "}"]) + "\n"


if __name__ == "__main__": print(program(int(sys.argv[1])), end="")
