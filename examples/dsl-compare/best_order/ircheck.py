"""Compare the expanded price and branches in Lang's unoptimized LLVM."""
import re

from .tariff import require


def inline(t, env):
    if isinstance(t, str):
        return env[t]
    if isinstance(t, int):
        return t
    op, *rest = t
    if op == "return":
        return inline(rest[0], env)
    if op == "let":
        return inline(rest[2], {**env, rest[0]: inline(rest[1], env)})
    return (op, *(inline(x, env) for x in rest))


def check(text, tree):
    matches = re.findall(r"^define i64 @bill\(i64 (%[\w.]+)\) \{([^}]*)\}", text, re.M)
    require(len(matches) == 1, "need exactly one compiled bill")
    (arg, code), = matches
    blocks = {}
    for raw in code.strip().splitlines():
        s = raw.strip()
        if s.endswith(":"):
            require(s[:-1] not in blocks, "reused block")
            body = blocks[s[:-1]] = []
        elif s:
            body.append(s.replace(",", "").split())
    seen = set()

    def run(label, env, ptr):
        require(label not in seen, "not an IR tree")
        seen.add(label)

        def value(x):
            return env[x] if x.startswith("%") else int(x)

        def arm(k):
            return run(k[1:], env.copy(), ptr.copy())

        code = blocks[label]
        for i, ins in enumerate(code):
            match ins:
                case [x, "=", "alloca", "i64"]:
                    ptr[x] = None
                case ["store", "i64", y, "i64*", x]:
                    require(x in ptr, "store")
                    ptr[x] = value(y)
                case [x, "=", "load", "i64", "i64*", y]:
                    require(ptr[y] is not None, "uninitialized")
                    env[x] = ptr[y]
                case [x, "=", ("mul" | "add" | "sub") as op, "i64", l, r]:
                    env[x] = ({"mul": "*", "add": "+", "sub": "-"}[op], value(l), value(r))
                case [x, "=", "icmp", "sgt", "i64", l, r]:
                    env[x] = (">", value(l), value(r))
                case [x, "=", "zext", "i1", cond, "to", "i64"]:
                    env[x] = ("zext", env[cond])
                case [x, "=", "icmp", "ne", "i64", y, "0"]:
                    require(env[y][0] == "zext", "unsupported truth cast")
                    env[x] = env[y][1]
                case ["br", "i1", cond, "label", a, "label", b]:
                    op, l, r = env[cond]
                    require(op == ">" and i == len(code)-1, "IR guard")
                    return ("if", l, r, arm(a), arm(b))
                case ["ret", "i64", v]:
                    require(i == len(code)-1, "IR ret")
                    return value(v)
                case _:
                    raise ValueError(f"unsupported Lang lowering {ins}")
        raise ValueError("IR lacks a terminator")

    result = run(next(iter(blocks)), {arg: "q"}, {})
    require(seen == blocks.keys() and result == inline(tree[1], {tree[0]: "q"}),
            "IR/source mismatch")
