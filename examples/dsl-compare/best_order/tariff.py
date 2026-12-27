"""The single-usage fragment of the Lang Tariff reader's S-expressions."""
import re

I64_MAX = (1 << 63) - 1


def read_plan(text):
    """Strip reader spans and check the entire tree, including unreachable arms."""
    tokens = re.findall(r"[()]|[^()\s]+", text)
    stack = [[]]
    for token in tokens:
        if token == "(":
            stack.append([])
        elif token == ")":
            if len(stack) == 1:
                raise ValueError("unmatched ')' in Lang AST")
            node = stack.pop()
            if node and node[0] == "span":
                if len(node) != 4 or not all(re.fullmatch("[0-9]+", str(i)) for i in node[1:3]):
                    raise ValueError("invalid Lang AST span")
                node = node[3]
            stack[-1].append(node)
        else:
            stack[-1].append(token)

    def identifier(s):
        if not isinstance(s, str) or not re.fullmatch("[a-zA-Z_][a-zA-Z_0-9]*", s):
            raise ValueError("invalid Tariff identifier")
        return s

    def expr(n, scope):
        match n:
            case ["number", str(s)] if re.fullmatch("[0-9]+", s) and int(s) <= I64_MAX:
                return int(s)
            case ["ident", str(name)] if name in scope:
                return name
            case ["binop", ("+" | "-" | "*") as op, x, y]:
                return op, expr(x, scope), expr(y, scope)
            case _:
                raise ValueError("expected nonnegative i64, bound name, +, - or *")

    def block(n, scope):
        match n:
            case ["block", ["return", value]]:
                return "return", expr(value, scope)
            case ["block", ["if", ["binop", ">", x, y], yes, no]]:
                return "if", expr(x, scope), expr(y, scope), block(yes, scope), block(no, scope)
            case ["block", ["var", name, ["type_base", "i64"], rhs], *rest]:
                if identifier(name) in declared:
                    raise ValueError(f"duplicate name {name}")
                declared.add(name)
                return "let", name, expr(rhs, scope), block(["block", *rest], scope | {name})
            case _:
                raise ValueError("expected let bindings followed by return or if (a > b) with else")

    match stack:
        case [[["program", ["func", "bill", [["param", name, ["type_base", "i64"]]],
                            ["type_base", "i64"], body]]]]:
            declared = {identifier(name)}
            return name, block(body, declared)
        case _:
            raise ValueError("expected one fn bill with one usage parameter")


def split(lo, hi, slope, offset):
    """Partition by slope*u + offset > 0, using floor division even at a tie."""
    if slope > 0:
        cut = (-offset) // slope
    elif slope < 0:
        cut = (offset - 1) // -slope
    else:
        yield lo, hi, offset > 0
        return
    if lo <= cut:
        yield lo, min(hi, cut), slope < 0
    if cut < hi:
        yield max(lo, cut + 1), hi, slope > 0


def pieces(plan, env, lo, hi):
    """On each reachable path, bound every intermediate at both endpoints."""
    def line(e):
        if isinstance(e, str):
            return env[e]
        if isinstance(e, int):
            return 0, e
        op, left, right = e
        a, b = line(left)
        c, d = line(right)
        if op == "*":
            if a and c:
                raise ValueError("nonlinear usage product")
            m, k = a*d + b*c, b*d
        elif op == "+":
            m, k = a+c, b+d
        else:
            m, k = a-c, b-d
        if not all(-2**63 <= m*u + k <= I64_MAX for u in (lo, hi)):
            raise ValueError(f"i64 overflow within {lo} through {hi}")
        return m, k

    match plan:
        case "return", e:
            yield lo, hi, *line(e)
        case "let", name, rhs, rest:
            yield from pieces(rest, {**env, name: line(rhs)}, lo, hi)
        case "if", x, y, yes, no:
            a, b = line(x)
            c, d = line(y)
            for start, end, greater in split(lo, hi, a-c, b-d):
                yield from pieces(yes if greater else no, env, start, end)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse(source):
    """Independent ASCII grammar. Compare names, precedence and both arms."""
    tokens = iter(re.findall(r"[A-Za-z_]\w*|[0-9]+|\S", source.decode("ascii")))
    token = next(tokens, None)

    def take(expected=None):
        nonlocal token
        require(token is not None and (expected is None or token == expected),
                f"expected {expected or 'token'}, got {token}")
        old, token = token, next(tokens, None)
        return old

    def expr(level=1):
        a = take()
        if a == "(":
            a = expr()
            take(")")
        elif a.isdecimal():
            require(a == str(int(a)) and int(a) <= I64_MAX, "invalid i64 literal")
            a = int(a)
        prec = {"+": 1, "-": 1, "*": 2}
        while prec.get(token, 0) >= level:
            op = take()
            a = (op, a, expr(prec[op]+1))
        return a

    def block():
        take("{")
        bindings = []
        while token == "let":
            take()
            name = take()
            take("=")
            bindings.append((name, expr()))
            take(";")
        if token == "return":
            take()
            body = ("return", expr())
            take(";")
        else:
            take("if")
            take("(")
            x = expr()
            take(">")
            y = expr()
            take(")")
            yes = block()
            take("else")
            body = ("if", x, y, yes, block())
        take("}")
        for name, value in reversed(bindings):
            body = ("let", name, value, body)
        return body

    take("fn")
    take("bill")
    take("(")
    name = take()
    take(")")
    root = block()
    require(token is None, "trailing input")
    return name, root


def eval_at(tree, q):
    name, t = tree
    env = {name: q}

    def ev(e):
        if isinstance(e, int):
            return e
        if isinstance(e, str):
            return env[e]
        op, x, y = e
        a, b = ev(x), ev(y)
        v = {"+": a+b, "-": a-b, "*": a*b}[op]
        require(-2**63 <= v <= I64_MAX, "intermediate out of bounds")
        return v

    while t[0] != "return":
        if t[0] == "let":
            env[t[1]] = ev(t[2])
            t = t[3]
        else:
            t = t[3] if ev(t[1]) > ev(t[2]) else t[4]
    return ev(t[1])


def price(rows, q):
    for l, h, a, b in rows:
        if l <= q <= h:
            return a*q+b
    raise ValueError("order out of domain")


def analyze(tree, U):
    """Check arithmetic before compiling any user input, even for a warm query."""
    name, t = tree
    # Bound inlining and reject variable products even in unreachable arms.
    budget = 512

    def visit(node, env):
        def variable(x):
            nonlocal budget
            budget -= 1
            require(budget >= 0, "expanded expression outside proof budget")
            if isinstance(x, str):
                return x == name or variable(env[x])
            if isinstance(x, int):
                return False
            op, l, r = x
            a, b = variable(l), variable(r)
            require(op != "*" or not (a and b), "nonlinear usage product")
            return a or b

        if node[0] == "return":
            variable(node[1])
        elif node[0] == "let":
            variable(node[2])
            visit(node[3], {**env, node[1]: node[2]})
        else:
            variable(node[1])
            variable(node[2])
            visit(node[3], env)
            visit(node[4], env)

    visit(t, {})
    rows = list(pieces(t, {name: (1, 0)}, 1, U))
    end = 0
    for l, h, a, b in rows:
        require(end+1 == l <= h <= U, "bad partition")
        for q in (l, h):
            require(0 <= a*q+b <= I64_MAX, "negative charge or overflow")
            require(a*q+b == eval_at(tree, q), "wrong affine endpoint")
        end = h
    require(end == U, "gap in price schedule")
    return rows
