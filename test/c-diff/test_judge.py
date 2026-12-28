"""The judge has to be able to fail. Stub drivers stand in for the C reader."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cases
import run

# A driver whose "compiled program" is a shell script with the given body.
BUILDS = """import pathlib, sys
out = pathlib.Path(sys.argv[sys.argv.index('-o') + 1])
out.write_text('#!/bin/sh\\n' + {body!r} + '\\n')
out.chmod(0o755)
pathlib.Path(sys.argv[sys.argv.index('--save-ir') + 1]).write_text({ir!r})
"""
FAILS = """import sys
sys.stderr.write({text!r})
sys.exit(1)
"""


class JudgeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.folder = self.directory / "cases"
        self.folder.mkdir()
        (self.folder / "seven.c").write_text(
            '#include <stdio.h>\nint main(void) { puts("7"); return 0; }\n')
        for name in ("reader", "runtime"):
            (self.directory / name).write_bytes(b"stub")

    def arguments(self, driver_text):
        driver = self.directory / "driver.py"
        driver.write_text(driver_text)
        return ["--driver", str(driver), "--reader", str(self.directory / "reader"),
                "--runtime", str(self.directory / "runtime")]

    def builds(self, body, ir="define i64 @main() {\nL.entry:\n  ret i64 0\n}\n"):
        return BUILDS.format(body=body, ir=ir)

    def quiet(self, function, arguments):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            status = function(arguments)
        return status, output.getvalue()

    def check(self, driver_text, status, expected):
        got, output = self.quiet(cases.main, [str(self.folder), *self.arguments(driver_text)])
        self.assertEqual(got, status, output)
        self.assertIn(expected, output)

    def test_same(self):
        self.check(self.builds("echo 7"), 0, "1 of 1 same")

    def test_wrong_output_exit_status_and_hang(self):
        for body in ("echo 8", "echo 7; exit 3", "exec sleep 30"):
            with self.subTest(body=body):
                self.check(self.builds(body), 1, "wrong")

    def test_build_failures(self):
        caret = "p.c:1:1: {}\nint x;\n^\n"
        for text, status in (
            (caret.format("unsupported thing"), "refused"),
            (caret.format("error: non-void function"), "internal error"),
            (caret.format("reader failed"), "internal error"),
            ("something went wrong\n", "internal error"),
            ("Traceback (most recent call last):\n", "crash"),
            (caret.format("linker command failed with exit code 1"), "crash"),
        ):
            with self.subTest(text=text):
                self.check(FAILS.format(text=text), 1, status)

    def test_empty_folder_fails(self):
        (self.folder / "seven.c").unlink()
        status, _ = self.quiet(cases.main, [str(self.folder), *self.arguments(self.builds(":"))])
        self.assertEqual(status, 1)

    def test_random_run_fails_on_wrong_output(self):
        out = self.directory / "result.json"
        status, output = self.quiet(run.main, [
            "--seeds", "10000:10003", "--jobs", "2", "--out", str(out), *self.journal(),
            *self.arguments(self.builds("echo wrong"))])
        self.assertEqual(status, 1, output)
        data = json.loads(out.read_text())
        self.assertEqual(data["counts"]["wrong"], data["counted"])
        self.assertGreater(data["counted"], 0)

    def test_random_run_with_nothing_counted_fails(self):
        status, output = self.quiet(run.main, [
            "--seeds", "10000:10002", "--gcc", "false", *self.journal(), *self.arguments(self.builds(":"))])
        self.assertEqual(status, 1, output)
        self.assertIn("no program counted", output)

    def journal(self):
        return ["--journal", str(self.directory / "journal")]

    def test_stack_allocated_in_a_loop_is_wrong(self):
        ir = ("define i64 @main() {\nL.entry:\n  br label %L1\nL1:\n"
              "  %x.1 = alloca i64\n  br label %L1\n}\n")
        self.check(self.builds("echo 7", ir), 1, "stack allocated outside")

    def test_driver_that_keeps_no_ir_fails(self):
        driver = self.builds("echo 7").rsplit("pathlib.Path(sys.argv", 1)[0]
        self.check(driver, 1, "kept no LLVM IR")

    def test_random_run_fails_when_programs_are_refused(self):
        refuses = FAILS.format(text="p.c:1:1: unsupported thing\nint x;\n^\n")
        arguments = ["--seeds", "10000:10003", *self.journal(), *self.arguments(refuses)]
        status, output = self.quiet(run.main, arguments)
        self.assertEqual(status, 1, output)
        self.assertIn("more than 0", output)
        status, output = self.quiet(run.main, [*arguments, "--max-refused", "3"])
        self.assertEqual(status, 0, output)

    def test_journal_is_reused_only_by_the_same_judge(self):
        def run_with(driver, *extra):
            return self.quiet(run.main, ["--seeds", "10000:10003", *self.journal(),
                                         *self.arguments(driver), *extra])
        counted = "from the journal: 0 verdicts, 0 references"
        status, output = run_with(self.builds("echo 7"))
        self.assertIn(counted, output)
        status, output = run_with(self.builds("echo 7"))
        self.assertNotIn(counted, output)
        # Another driver reuses what gcc said but judges lang again.
        status, output = run_with(self.builds("echo 8"))
        self.assertRegex(output, "from the journal: \\d verdicts, [1-9]")
        self.assertRegex(output, "wrong: [1-9]")
        status, output = run_with(self.builds("echo 8"), "--fresh")
        self.assertIn(counted, output)

    def test_missing_reader_fails(self):
        arguments = self.arguments(self.builds(":"))
        (self.directory / "reader").unlink()
        with self.assertRaises(SystemExit) as stop:
            self.quiet(cases.main, [str(self.folder), *arguments])
        self.assertNotIn(stop.exception.code, (0, None))


if __name__ == "__main__":
    unittest.main()
