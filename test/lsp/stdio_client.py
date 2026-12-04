#!/usr/bin/env python3
"""Drive the shipping LSP entry point with a standard-library JSON-RPC client."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import queue
import statistics
import subprocess
import sys
import tempfile
import threading
import time


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
# Cold CLI calls and initialization may compile the native reader. Match the
# server's preparation allowance independently of the warmed edit latency.
PREPARE_TIMEOUT = 120
RESPONSE_TIMEOUT = 30
READERS = {
    "shipping": ("example/shipping/shipping.lang", "example/shipping/policy.shipping"),
    "shippinglib": ("example/shipping/shipping.lang", "example/shipping/policy.shipping"),
    "tariff": ("examples/dsl-compare/lang/tariff.lang", "examples/dsl-compare/fixtures/functions.tariff"),
    "lox": ("example/lox/lox.lang", "example/lox/test/variables.lox"),
}
NEGATIVES = {
    "shipping": [Path("example/shipping/syntax.shipping"), *sorted(Path("example/shipping/invalid").glob("*.shipping")),
                 Path("test/lsp/utf16.shipping")],
    "tariff": [*sorted(Path("examples/dsl-compare/fixtures/invalid").glob("*.tariff")),
               Path("test/lsp/utf16.tariff")],
    "lox": [p for p in sorted(Path("example/lox/test").glob("*.lox")) if not p.with_suffix(".out").exists()] +
           [Path("test/lsp/utf16.lox")],
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


class Client:
    def __init__(self, process):
        self.process = process
        self.messages = queue.Queue()
        self.number = 0
        threading.Thread(target=self.read, daemon=True).start()
        capabilities = self.request("initialize", {"processId": os.getpid(), "capabilities": {}},
                                    timeout=PREPARE_TIMEOUT + 5)["capabilities"]
        require(capabilities["positionEncoding"] == "utf-16", capabilities)
        require(capabilities["textDocumentSync"] == {"openClose": True, "change": 1}, capabilities)
        require(capabilities["documentSymbolProvider"] and capabilities["definitionProvider"], capabilities)
        require(capabilities["semanticTokensProvider"]["full"], capabilities)
        self.legend = capabilities["semanticTokensProvider"]["legend"]
        self.send("initialized", {})

    def read(self):
        try:
            stream = self.process.stdout
            while header := stream.readline():
                require(header.startswith(b"Content-Length: "), header)
                require(stream.readline() == b"\r\n", "invalid LSP header separator")
                payload = stream.read(int(header.split(b":")[1]))
                self.messages.put(json.loads(payload))
            self.messages.put(EOFError("language server closed stdout"))
        except Exception as error:
            self.messages.put(error)

    def send(self, method, params=None, **extra):
        payload = json.dumps({"jsonrpc": "2.0", "method": method, "params": params, **extra}).encode()
        self.process.stdin.write(b"Content-Length: %d\r\n\r\n" % len(payload) + payload)
        self.process.stdin.flush()

    def receive(self, timeout=RESPONSE_TIMEOUT):
        message = self.messages.get(timeout=timeout)
        if isinstance(message, Exception):
            raise message
        require(message["jsonrpc"] == "2.0", message)
        return message

    def request(self, method, params=None, *, timeout=RESPONSE_TIMEOUT):
        self.number += 1
        self.send(method, params, id=self.number)
        response = self.receive(timeout)
        require(response.get("id") == self.number and "result" in response, response)
        return response["result"]

    def diagnostics(self, uri, version):
        message = self.receive()
        require(message.get("method") == "textDocument/publishDiagnostics", message)
        params = message["params"]
        require(params["uri"] == uri and params.get("version") == version, params)
        return params["diagnostics"]

    def open(self, uri, name, source):
        self.send("textDocument/didOpen", {"textDocument": {
            "uri": uri, "languageId": name, "text": source.decode(), "version": 1,
        }})
        return self.diagnostics(uri, 1)

    def change(self, uri, source, version):
        self.send("textDocument/didChange", {"textDocument": {"uri": uri, "version": version},
                                            "contentChanges": [{"text": source.decode()}]})
        return self.diagnostics(uri, version)

    def close(self, uri):
        self.send("textDocument/didClose", {"textDocument": {"uri": uri}})
        require(self.diagnostics(uri, None) == [], "closing must clear diagnostics")


@contextmanager
def client(compiler, reader, *, name=None):
    command = [str(compiler), "lsp", "--reader", reader]
    if name is not None:
        command.extend(("--name", name))
    with subprocess.Popen(command, cwd=ROOT,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        try:
            connection = Client(process)
            yield connection
            require(connection.request("shutdown") is None, "shutdown must return null")
            connection.send("exit")
            require(process.wait(timeout=5) == 0, "unclean LSP shutdown")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def line_prefix(source, offset):
    before = source[:offset]
    if before.endswith(b"\r") and source[offset:offset + 1] == b"\n":
        before = before[:-1]
    return before.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def position(source, offset):
    before = line_prefix(source, offset)
    line_bytes = before.rsplit(b"\n", 1)[-1]
    return {"line": before.count(b"\n"),
            "character": len(line_bytes.decode().encode("utf-16-le")) // 2}


def span(source, start, end):
    return {"start": position(source, start), "end": position(source, end)}


def cli_diagnostics(compiler, reader, path, env):
    base = [compiler, "read", reader, str(path)]
    result = subprocess.run([*base, "--diagnostics=json"], env=env, capture_output=True, timeout=PREPARE_TIMEOUT)
    require(result.returncode > 0, f"{path}: CLI accepted a rejected fixture\n{result.stdout!r}\n{result.stderr!r}")
    records = [json.loads(line) for line in result.stderr.splitlines() if line.startswith(b"{")]
    records = [record for record in records if record.get("path") == str(path) and record.get("span") is not None]
    if path == Path("example/lox/test/nesting_budget.lox"):
        require(not records and b"parser-depth-budget" in result.stderr, result.stderr)
        return None, "parser-depth-budget"
    require(records, f"{path}: no located CLI error {result.stderr!r}")
    plain = subprocess.run(base, env=env, capture_output=True, timeout=PREPARE_TIMEOUT)
    require(plain.returncode > 0, f"{path}: text and JSON CLI disagree")
    source = path.read_bytes()
    expected = []
    coordinates = []
    for record in records:
        start, end = record["span"]["start"], record["span"]["end"]
        require(0 <= start <= end <= len(source), record)
        before = line_prefix(source, start)
        line = before.count(b"\n") + 1
        column = len(before.rsplit(b"\n", 1)[-1]) + 1
        coordinate = f"{path}:{line}:{column}:"
        require(coordinate.encode() in plain.stderr, (coordinate, plain.stderr))
        coordinates.append(f"{line}:{column} [{start},{end})")
        expected.append({"range": span(source, start, end), "severity": 1,
                         "code": record["code"], "message": record["message"]})
    return expected, ", ".join(coordinates)


def diagnostics(compiler):
    total = 0
    with tempfile.TemporaryDirectory(prefix="lsp-cli-") as cache:
        env = {**os.environ, "LANG_CACHE": cache, "LANGBE": "llvm"}
        bare_cr = Path(cache) / "bare-cr.tariff"
        bare_cr.write_bytes(b"fn x() {\r    return +;\r}")
        mixed = Path(cache) / "mixed-eol.tariff"
        mixed.write_bytes(b"fn x() {\r\n    let a = 1;\r    return +;\n}")
        for name, (reader, good) in READERS.items():
            good = Path(good).read_bytes()
            selected = name if name == "shippinglib" else None
            paths = NEGATIVES["shipping" if selected else name]
            if selected is not None:
                copies = []
                for fixture in paths:
                    path = Path(cache) / fixture.with_suffix(".shippinglib").name
                    path.write_bytes(fixture.read_bytes())
                    copies.append(path)
                paths = copies
            if name == "tariff":
                paths = [*paths, bare_cr, mixed]
            with client(compiler, reader, name=selected) as connection:
                for path in paths:
                    uri = path.resolve().as_uri()
                    actual = connection.open(uri, name, path.read_bytes())
                    if name == "lox" and path.with_suffix(".err").is_file():
                        require(actual == [], (path, actual))
                        print(f"PASS {path}: runtime-only failure, reader stays available")
                    else:
                        expected, coordinates = cli_diagnostics(compiler, reader, path, env)
                        require(all(row.get("source") == name for row in actual), actual)
                        actual = [{key: value for key, value in row.items() if key != "source"} for row in actual]
                        if expected is None:
                            require(len(actual) == 1 and actual[0]["code"] == "reader-worker" and
                                    coordinates in actual[0]["message"] and
                                    actual[0]["range"] == span(b"", 0, 0), actual)
                            print(f"PASS {path}: unlocated parser budget diagnostic")
                        else:
                            require(actual == expected, (path, actual, expected))
                            print(f"PASS {path}: CLI {coordinates}, LSP {actual[0]['range']}")
                            total += 1
                    require(connection.change(uri, good, 2) == [], (path, "valid correction produced diagnostics"))
                    connection.close(uri)
    print(f"PASS {total} rejected fixtures with CLI/LSP range parity and correction")


def definition(connection, uri, source, usage, target):
    start, end = usage
    require(end > start and source[start:end] == source[target[0]:target[1]], (usage, target))
    actual = connection.request("textDocument/definition", {
        "textDocument": {"uri": uri}, "position": position(source, start),
    })
    require(actual == {"uri": uri, "range": span(source, *target)}, actual)


def offsets(source, snippet, length, after=0):
    begin = source.index(snippet, after)
    return begin, begin + length


def discovery(compiler):
    reader = "test/lsp/parser_tiny_wrapper.lang"
    source = Path("test/compiler_parser_reader.ptiny").read_bytes()
    with tempfile.TemporaryDirectory(prefix="lsp-discovery-") as temporary:
        fixture = Path(temporary) / "answer.parser_tiny"
        fixture.write_bytes(source)
        env = {**os.environ, "LANG_CACHE": str(Path(temporary) / "cache"), "LANGBE": "llvm"}
        result = subprocess.run([compiler, "read", reader, fixture], cwd=ROOT, env=env,
                                capture_output=True, check=True, timeout=PREPARE_TIMEOUT)
        require(b"(number 42)" in result.stdout, result.stdout)
        for name in ("parser_tiny", None):
            with client(compiler, reader, name=name) as connection:
                require(connection.open(fixture.as_uri(), "parser_tiny", source) == [], name)
                errors = connection.change(fixture.as_uri(), b"wrong source", 2)
                require(errors and errors[0]["source"] == "parser_tiny", errors)
                require(connection.change(fixture.as_uri(), source, 3) == [], name)
        rejected = subprocess.run([compiler, "lsp", "--reader", reader, "--name", "missing"],
                                  cwd=ROOT, input=b"", capture_output=True, timeout=PREPARE_TIMEOUT + 5)
        require(rejected.returncode == 1 and not rejected.stdout and
                b"parser_tiny" in rejected.stderr, rejected)
    print("PASS include-only wrapper via lang read, explicit and automatic LSP selection, and unknown name rejection")


def lox_redeclaration(compiler):
    reader, _ = READERS["lox"]
    fixture = Path("example/lox/test/global_redeclaration.lox").resolve()
    source = fixture.read_bytes()
    uri = fixture.as_uri()
    with client(compiler, reader) as connection:
        require(connection.open(uri, "lox", source) == [], fixture)
        definition(connection, uri, source, offsets(source, b"a;", 1),
                   offsets(source, b'a = "previous"', 1))
        definition(connection, uri, source, offsets(source, b"a;", 1, source.index(b"print")),
                   offsets(source, b"a = a", 1))
    print("PASS Lox global initializer resolves to the previous declaration and later reads resolve to the new one")


def navigation(compiler):
    for name, (reader, fixture) in READERS.items():
        path = Path(fixture).resolve()
        uri = path.as_uri()
        source = path.read_bytes()
        selected = name if name == "shippinglib" else None
        with client(compiler, reader, name=selected) as connection:
            require(connection.open(uri, name, source) == [], fixture)
            params = {"textDocument": {"uri": uri}}
            actual = {
                "legend": connection.legend,
                "symbols": connection.request("textDocument/documentSymbol", params),
                "tokens": connection.request("textDocument/semanticTokens/full", params),
            }
            golden = "shipping" if selected else name
            expected = json.loads((HERE / f"{golden}.editor.json").read_text())
            require(actual == expected, (name, actual, expected))
            if name == "tariff":
                for fn in (b"add", b"zero"):
                    definition(connection, uri, source, offsets(source, fn + b"(", len(fn)),
                               offsets(source, fn + b"(", len(fn), source.index(b"\nfn ")))
                definition(connection, uri, source, offsets(source, b"x, zero", 1), offsets(source, b"x = n", 1))
            if name == "lox":
                definition(connection, uri, source, offsets(source, b"a; a = ", 1), offsets(source, b'a = "local"', 1))
                definition(connection, uri, source, offsets(source, b"a;\nvar b", 1), offsets(source, b'a = "global"', 1))
                source = b'fun show() { print later; later = "new"; }\nvar later = "value";\nshow();\n'
                require(connection.change(uri, source, 2) == [], "forward Lox global")
                target = offsets(source, b'later = "value"', 5)
                definition(connection, uri, source, offsets(source, b"later;", 5), target)
                definition(connection, uri, source, offsets(source, b'later = "new"', 5), target)
                print("PASS Lox read and assignment resolve to a later global declaration")
                source = Path("example/lox/test/classes.lox").read_bytes()
                require(connection.change(uri, source, 3) == [], "Lox class declarations")
                symbols = connection.request("textDocument/documentSymbol", params)
                require([(symbol["name"], symbol["kind"]) for symbol in symbols[:6]] == [
                    ("Ticket", 5), ("init", 6), ("label", 6), ("DayPass", 5),
                    ("label", 6), ("delayed", 12),
                ], symbols)
                definition(connection, uri, source, offsets(source, b"Ticket {", 6, source.index(b"DayPass")),
                           offsets(source, b"Ticket {", 6))
                definition(connection, uri, source, offsets(source, b"id;", 2), offsets(source, b"id)", 2))
                print("PASS Lox class and method outlines, base class and parameter targets")
            print(f"PASS {name}: document symbols, semantic tokens and binding positions")

    reader = "test/lsp/grammar_editor.lang"
    name = "reader_name_long_enough_to_cross_the_scaffolder_limit_by_one_byte"
    require(len(name) == 65, name)
    uri = (HERE / f"unsaved.{name}").as_uri()
    source = b"let scratch = sample;"
    with client(compiler, reader) as connection:
        require(connection.open(uri, name, source) == [], "long declared reader name")
        params = {"textDocument": {"uri": uri}}
        symbols = connection.request("textDocument/documentSymbol", params)
        start, end = offsets(source, b"sample", 6)
        require(symbols == [{"name": "sample", "kind": 13, "range": span(source, 0, len(source)),
                             "selectionRange": span(source, start, end)}], symbols)
        require(connection.request("textDocument/semanticTokens/full", params)["data"], "missing grammar tokens")
        source = b"(let scratch = sample;)"
        require(connection.change(uri, source, 2) == [], "recursive alternative fallback")
        symbols = connection.request("textDocument/documentSymbol", params)
        start, end = offsets(source, b"scratch", 7)
        require(symbols == [{"name": "scratch", "kind": 13, "range": span(source, 0, len(source)),
                             "selectionRange": span(source, start, end)}], symbols)
    print("PASS 65-character reader name and generated definition capture from the accepted alternative")

    # This reader has a different name from its file and supplies plain AST.
    fixture = Path("test/compiler_parser_reader.ptiny").resolve()
    uri = fixture.as_uri()
    with client(compiler, "test/compiler_parser_reader.lang") as connection:
        require(connection.open(uri, "parser_tiny", fixture.read_bytes()) == [], fixture)
        params = {"textDocument": {"uri": uri}}
        require(connection.request("textDocument/documentSymbol", params) == [], fixture)
        require(connection.request("textDocument/semanticTokens/full", params) == {"data": []}, fixture)
        require(connection.change(uri, b"wrong source", 2), "legacy reader failure was lost")
        require(connection.change(uri, fixture.read_bytes(), 3) == [], "legacy diagnostics did not clear")
    print("PASS legacy reader diagnostics and empty editor facts")



def latency(compiler):
    reader, _ = READERS["tariff"]
    lines = []
    for index in range(250):
        lines.extend((f"fn rate{index}(total) {{", "    let discount = 0;",
                      "    if (total > 200) {", "        discount = 15;", "    }",
                      "    let net = total - discount;", "    return net;", "}"))
    require(len(lines) == 2000, "expected 2,000 lines")
    uri = (ROOT / "test/lsp/unsaved-2000.tariff").as_uri()
    with client(compiler, reader) as connection:
        require(connection.open(uri, "tariff", ("\n".join(lines) + "\n").encode()) == [], "large valid input")
        samples = []
        for i in range(20):
            valid = i % 2 == 0
            lines[-2] = f"    return net + {i};" if valid else "    return net + ;"
            source = ("\n".join(lines) + "\n").encode()
            start = time.perf_counter()
            result = connection.change(uri, source, i + 2)
            samples.append((time.perf_counter() - start) * 1000)
            require((result == []) == valid, (i, result))
            if not valid:
                error = source.rindex(b";")
                require([item["range"] for item in result] == [span(source, error, error + 1)], result)
    median = statistics.median(samples)
    print(f"Tariff 2,000 lines, 20 edits: median {median:.1f} ms")
    print("Samples (ms):", " ".join(f"{sample:.1f}" for sample in samples))
    require(median <= 200, "diagnostic median exceeds 200 ms")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=Path("out/lang_next"))
    cases = (discovery, diagnostics, navigation, lox_redeclaration, latency)
    parser.add_argument("--case", choices=[*(case.__name__ for case in cases), "all"], default="all")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    for case in cases:
        if args.case in (case.__name__, "all"):
            case(compiler)


if __name__ == "__main__":
    main()
