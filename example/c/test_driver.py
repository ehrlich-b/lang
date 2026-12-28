"""Regression tests for the standalone C reader's driver and operators."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIXTURE = HERE / "fixtures" / "layout_and_flow.c"


class BuildOutputTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=ROOT / "out")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.source = self.directory / "input.c"
        self.source.write_bytes(FIXTURE.read_bytes())
        self.output = self.directory / "program"

    def build(self, source, output):
        return subprocess.run(
            [sys.executable, "-B", HERE / "driver.py", "build", source, "-o", output],
            cwd=ROOT, capture_output=True, timeout=40,
        )

    def test_xor_assignment(self):
        cases = {t: f"{t} a = 5; a ^= 3;" for t in (
            "int", "long", "long long", "int8_t", "uint8_t", "int16_t",
            "uint16_t", "int32_t", "uint32_t", "int64_t", "uint64_t",
        )}
        cases["array"] = "int v[] = {5}; int i = 0; v[i++] ^= 3; int a = v[0] * i;"
        cases["pointer"] = "int a = 5; int *p = &a; *p ^= 3;"
        cases["binary"] = "int a = 5; a = a ^ 3; a += (a >= 7);"
        reference = self.directory / "reference"
        for name, body in cases.items():
            with self.subTest(case=name):
                self.source.write_text(
                    '#include <stdio.h>\n#include <stdint.h>\n'
                    'int main(void) { ' + body +
                    ' printf("%lld\\n", (long long)a); return 0; }\n'
                )
                subprocess.run(["gcc", self.source, "-o", reference], check=True, timeout=10)
                expected = subprocess.check_output([reference], timeout=3)
                self.assertEqual(expected, b"6\n")
                result = self.build(self.source, self.output)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(subprocess.check_output([self.output], timeout=3), expected)

    def test_unknown_operator(self):
        compiler = os.environ.get("C_LANG", "out/lang_next")
        reader = self.directory / "unknown_op"
        # Keep the reader name "c" so the host accepts C source diagnostics.
        definitions, marker, _ = (HERE / "translation_unit.lang").read_text().partition("reader c(")
        self.assertTrue(marker)
        probe = self.directory / "probe.lang"
        probe.write_text(definitions + (HERE / "test_unknown_op.lang").read_text())
        subprocess.run(
            [compiler, "compiler", "c", probe, "-o", reader],
            cwd=ROOT, env=dict(os.environ, LANGBE="llvm"), check=True, timeout=120,
        )
        self.source.write_text("**")
        result = subprocess.run(
            [reader, self.source, "--emit=llvm", "-o", self.output],
            capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(b"unknown C operator **", result.stderr)

    def test_replaces_output_links_without_writing_through(self):
        for link in (self.output.symlink_to, lambda path: os.link(path, self.output)):
            with self.subTest(link=link):
                link(self.source)
                result = self.build(self.source, self.output)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.source.read_bytes(), FIXTURE.read_bytes())
                self.assertFalse(self.output.samefile(self.source))
                self.assertFalse(self.output.is_symlink())
                run = subprocess.run([self.output], capture_output=True, check=True, timeout=3)
                self.assertEqual(run.stdout, FIXTURE.with_suffix(".expected").read_bytes())
                self.output.unlink()

    def test_rejects_input_as_output(self):
        self.output.symlink_to(self.source)
        for source, output in ((self.source, self.source), (self.output, self.source),
                               (self.output, self.output)):
            with self.subTest(source=source, output=output):
                result = self.build(source, output)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(b"output path is the input file", result.stderr)
                self.assertEqual(self.source.read_bytes(), FIXTURE.read_bytes())
                self.assertTrue(self.output.is_symlink())

    def run_program(self, text):
        self.source.write_text("#include <stdio.h>\n" + text)
        result = self.build(self.source, self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        return subprocess.run([self.output], capture_output=True, timeout=3)

    def assert_missing(self, result, name, where):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertTrue(result.stderr.decode().startswith(
            f"{where}: function '{name}' reached its end without returning a value, "
            "but the caller uses the value\n"), result.stderr)
        self.assertIn(b"^", result.stderr)

    def test_missing_value_is_reported_when_used(self):
        positive = "static int f(int n) { if (n > 0) return n; }\n"
        used = {
            "direct": "int main(void) { puts(\"before\"); printf(\"%d\\n\", f(-1)); return 0; }",
            "pointer": "int main(void) { int (*p)(int) = f; puts(\"before\"); return p(-1); }",
            "wrapper": "int g(void) { return f(-1); }\n"
                       "int main(void) { puts(\"before\"); int v = g(); return v; }",
            "comma": "int main(void) { int v = (puts(\"before\"), f(-1)); return v; }",
            "choice": "int main(void) { puts(\"before\"); int v = 1 ? f(-1) : 2; return v; }",
        }
        for name, caller in used.items():
            with self.subTest(case=name):
                result = self.run_program(positive + caller + "\n")
                # The function is on line 2, after the include.
                self.assert_missing(result, "f", f"{self.source}:2:12")
                self.assertEqual(result.stdout, b"before\n")

    def test_missing_value_names_the_definition(self):
        result = self.run_program(
            "static int f(int n);\nint main(void) { return f(0); }\n"
            "static int f(int n) { if (n) return 1; }\n")
        self.assert_missing(result, "f", f"{self.source}:4:12")
        header = self.directory / "local.h"
        header.write_text("static int in_header(int n) { if (n) return 1; }\n")
        result = self.run_program('#include "local.h"\nint main(void) { return in_header(0); }\n')
        self.assert_missing(result, "in_header", f"{header}:1:12")

    def test_missing_value_in_switch_and_goto(self):
        for body in ("switch (n) { case 1: return 1; }", "if (n) goto out; return 1; out: ;",
                     "while (1) { if (n) break; return 1; }"):
            with self.subTest(body=body):
                result = self.run_program(
                    f"static int f(int n) {{ {body} }}\nint main(void) {{ return f(2); }}\n")
                self.assert_missing(result, "f", f"{self.source}:2:12")

    def test_missing_value_of_a_function_with_no_return(self):
        result = self.run_program(
            "static int f(void) { puts(\"in\"); }\nint main(void) { int r = f(); return r; }\n")
        self.assert_missing(result, "f", f"{self.source}:2:12")
        self.assertEqual(result.stdout, b"in\n")

    def test_used_call_that_never_runs_is_silent(self):
        result = self.run_program(
            "static int f(void) { puts(\"in\"); }\n"
            "int main(void) { int x = 0, a = 0; if (x) x = f(); a && f(); return x; }\n")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

    def test_ignored_missing_value_is_silent(self):
        result = self.run_program(
            "static int f(int n) { if (n > 0) return n; }\n"
            "static int g(void) { return 0; }\n"
            "int main(void) { int (*p)(int) = f; int (*q)(void) = g; int x = 1;\n"
            "  f(-1); (void)f(-1); (f(-1), 0); x ? f(-1) : f(-2); p(-1);\n"
            "  for (f(-1); x < 2; f(-1)) x++;\n"
            "  return g() + q() + (int)sizeof f(-1) - 4; }\n")
        self.assertEqual((result.returncode, result.stderr), (0, b""))

    def test_parser_limit_from_the_environment_applies(self):
        self.source.write_text("int main(void) { return " + "(" * 40 + "0" + ")" * 40 + "; }\n")
        self.assertEqual(self.build(self.source, self.output).returncode, 0)
        for setting, message in (("LANG_PARSER_MAX_DEPTH", b"nesting exceeds the parser depth limit"),
                                 ("LANG_PARSER_MAX_WORK", b"parser recognition budget exceeded")):
            with self.subTest(setting=setting), mock.patch.dict(os.environ, {setting: "64"}):
                result = self.build(self.source, self.output)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(message, result.stderr)

    def test_very_deep_nesting_is_a_located_refusal(self):
        self.source.write_text("int main(void) { int a = 0; return " + "(int)" * 600 + "a; }\n")
        result = self.build(self.source, self.output)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f"{self.source}:1:1: program nests too deeply".encode(), result.stderr)

    def test_syntax_errors_name_no_grammar_rules(self):
        for text, expected in (("int main(void) { return (1 + ; }", b"(expected an expression)"),
                               ("int main(void) { return 0; ", b"(expected a statement or '}')")):
            with self.subTest(text=text):
                self.source.write_text(text + "\n")
                result = self.build(self.source, self.output)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(expected, result.stderr)

    def test_abort_is_not_reaching_the_end(self):
        result = self.run_program("void abort(void);\nstatic int die(void) { abort(); }\n"
                                  "int main(void) { int x = 0; if (x) return die(); return 0; }\n")
        self.assertEqual((result.returncode, result.stderr), (0, b""))

    def test_refusals_name_the_line(self):
        for source, expected in (
            ("static int f(int i, int a[i++]) { return i; }\nint main(void) { int a[1]; return f(0, a); }\n",
             ":1:27: array parameter size with side effects is unsupported"),
            ("long llabs(long x) { return x; }\nint main(void) { return 0; }\n",
             "redefining a C library integer function is unsupported"),
            ("int missing(int);\nint main(void) { return missing(0); }\n",
             "undefined function 'missing'"),
            ("int main(void) { double (*f)(double);\n    double g(int);\n    return g(1) != 0; }\n",
             "unsupported native function with floating values"),
            ("int main(void) { double x = 1.0; return x % 2; }\n", "integer operand required"),
            ("int main(void) { char *p = 0; p = p + 1.5; return 0; }\n",
             "floating operand with a non-arithmetic operand"),
            ("int main(void) { char *s = \"\xff\"; return 0; }\n".encode("latin-1"), "source is not UTF-8"),
        ):
            with self.subTest(expected=expected):
                self.source.write_bytes(source if isinstance(source, bytes) else source.encode())
                result = self.build(self.source, self.output)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(expected.encode(), result.stderr)
                self.assertIn(b"^", result.stderr)

    def test_failed_compile_leaves_output_link_in_place(self):
        self.output.symlink_to(self.source)
        result = self.build(HERE / "fixtures" / "reject_float.c", self.output)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue(self.output.is_symlink())
        self.assertEqual(self.source.read_bytes(), FIXTURE.read_bytes())


if __name__ == "__main__":
    unittest.main()
