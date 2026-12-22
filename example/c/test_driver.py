"""Regression tests for the standalone C reader's driver and operators."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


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

    def test_failed_compile_leaves_output_link_in_place(self):
        self.output.symlink_to(self.source)
        result = self.build(HERE / "fixtures" / "reject_float.c", self.output)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue(self.output.is_symlink())
        self.assertEqual(self.source.read_bytes(), FIXTURE.read_bytes())


if __name__ == "__main__":
    unittest.main()
