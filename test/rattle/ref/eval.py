#!/usr/bin/env python3
"""Independent interpreter for well-typed Rattle 1 without effects or closures."""
import ast
from collections import ChainMap
import operator
from pathlib import Path
import re
import sys

TOKEN = re.compile(r'''[ \t]+|#[^\n]*|\n|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|'''
                   r'''[a-zA-Z_]\w*|\d+|->|\|\||&&|==|!=|<=|>=|.''')
LEVEL = {op: rank for rank, group in enumerate(
    ("||", "&&", "== !=", "< > <= >=", "+ -", "* / %"), 1) for op in group.split()}
OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul,
       "<": operator.lt, ">": operator.gt, ">=": operator.ge, "<=": operator.le,
       "==": operator.eq, "!=": operator.ne}


def signed(value):
    return (value + 2**63) % 2**64 - 2**63


class Parser:
    """Parse source, independent of the generator. Annotations are trusted."""
    def __init__(self, source):
        self.tokens = []
        for t in TOKEN.findall(source.replace("\r\n", "\n").replace("\r", "\n")):
            if t[0] in " \t#" or (t == "\n" and self.tokens[-1:] == ["\n"]):
                continue
            self.tokens.append(t)
        self.tokens += ["", ""]
        self.pos = 0
        self.functions = {}
        self.variants = set()
        if self.tokens[:2] == ["rattle", "1"]:
            self.pos = 2
        self.program = self.block("")

    def peek(self):
        return self.tokens[self.pos]

    def take(self, token):
        if self.peek() != token:
            return False
        self.pos += 1
        return True

    def pop(self, token=None):
        value = self.peek()
        if not value or (token and value != token):
            raise SyntaxError(f"expected {token}, got {value!r} at token {self.pos}")
        self.pos += 1
        return value

    def before(self, token):
        if self.peek() == "\n" and self.tokens[self.pos+1] == token:
            self.pop()
        return self.take(token)

    def group(self, item):
        result = []
        if self.take("(") and not self.take(")"):
            while True:
                result.append(item())
                if not self.take(","):
                    break
            self.pop(")")
        return result

    def parameter(self):
        name = self.pop()
        self.pop(":")
        self.pop()
        return name

    def block(self, stop):
        items = []
        self.take("\n")
        while self.peek() != stop:
            if self.take("kind"):
                self.pop()
                self.pop("=")
                while True:
                    self.take("\n")
                    self.variants.add(self.pop())
                    self.group(self.parameter)
                    if not self.before("|"):
                        break
            elif self.take("fn"):
                name = self.pop()
                args = self.group(self.parameter)
                self.pop("->")
                self.pop()
                self.take("=")
                self.functions[name] = args, self.expr()
            else:
                items.append(self.statement())
            if self.peek() != stop:
                self.pop("\n")
        self.take(stop)
        return "block", items

    def statement(self):
        if self.peek() in ("let", "set"):
            op, name = self.pop(), self.pop()
            self.pop("=")
            return op, name, self.expr()
        if self.take("say"):
            return "say", self.expr()
        if self.take("while"):
            cond = self.expr()
            self.pop("do")
            return "while", cond, self.block("end")
        return self.expr()

    def atom(self):
        t = self.pop()
        if t == "(":
            inner = self.expr()
            self.pop(")")
            return inner
        if t == "do":
            return self.block("end")
        if t in ("!", "-"):
            return "prefix", t, self.expr(7)
        if t == "if":
            cond = self.expr()
            self.pop("then")
            self.take("\n")
            yes = self.statement()
            self.take("\n")
            self.pop("else")
            self.take("\n")
            return "if", cond, yes, self.statement()
        if t == "match":
            subject = self.expr()
            self.pop("with")
            arms = {}
            self.take("\n")
            self.take("|")
            while True:
                self.take("\n")
                name = self.pop()
                params = self.group(self.pop)
                self.pop("->")
                self.take("\n")
                arms[name] = params, self.statement()
                if not self.before("|"):
                    break
            self.take("\n")
            self.pop("end")
            return "match", subject, arms
        if t[0] in "\"'":
            return "literal", ast.literal_eval(t)
        if t.isdigit():
            return "literal", int(t)
        if t in ("true", "false"):
            return "literal", t == "true"
        if self.peek() == "(":
            return "call", t, self.group(self.expr)
        return "name", t

    def expr(self, level=1):
        expr = self.atom()
        while LEVEL.get(self.peek(), 0) >= level:
            op = self.pop()
            expr = "binary", op, expr, self.expr(LEVEL[op]+1)
        return expr


def evaluate(source):
    parser = Parser(source)
    output = []

    def visit(node, env):
        op, *args = node
        if op == "literal":
            return args[0]
        if op == "name":
            return env[args[0]] if args[0] in env else (args[0], ())
        if op == "block":
            scope = env.new_child()
            result = None
            for stmt in args[0]:
                result = visit(stmt, scope)
            return result
        if op in ("let", "set"):
            name, expr = args
            value = visit(expr, env)
            target = env if op == "let" else next(d for d in env.maps if name in d)
            target[name] = value
        elif op == "say":
            value = visit(args[0], env)
            output.append(str(value).lower() if isinstance(value, bool) else str(value))
        elif op == "while":
            while visit(args[0], env):
                visit(args[1], env)
        elif op == "if":
            return visit(args[1] if visit(args[0], env) else args[2], env.new_child())
        elif op == "match":
            name, fields = visit(args[0], env)
            params, arm = args[1][name]
            return visit(arm, env.new_child(dict(zip(params, fields, strict=True))))
        elif op == "call":
            name, actuals = args
            values = [visit(a, env) for a in actuals]
            if name in parser.variants:
                return name, values
            params, body = parser.functions[name]
            return visit(body, ChainMap(dict(zip(params, values, strict=True))))
        elif op == "prefix":
            value = visit(args[1], env)
            return not value if args[0] == "!" else signed(-value)
        elif op == "binary":
            symbol, left, right = args
            a = visit(left, env)
            if symbol == "&&":
                return a and visit(right, env)
            if symbol == "||":
                return a or visit(right, env)
            b = visit(right, env)
            if symbol in ("/", "%"):
                q = abs(a) // abs(b)
                if (a < 0) != (b < 0):
                    q = -q
                return signed(q if symbol == "/" else a - b*q)
            value = OPS[symbol](a, b)
            return signed(value) if type(value) is int else value
        else:
            raise ValueError(op)
    visit(parser.program, ChainMap())
    return "".join(s + "\n" for s in output).encode()


if __name__ == "__main__":
    sys.stdout.buffer.write(evaluate(Path(sys.argv[1]).read_text()))
