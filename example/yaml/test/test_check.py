from pathlib import Path
import subprocess
import tempfile
import unittest

from check import located


class LocatedTest(unittest.TestCase):
    def test_caret_must_match_display_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bad.yaml"
            snippet = "\t界: [".encode()
            source.write_bytes(snippet + b"\n")
            header = f"{source}:1:7: malformed flow sequence\n".encode()
            result = subprocess.CompletedProcess([], 1, b"", header + snippet + b"\n\t    ^\n")

            self.assertTrue(located(source, result))
            result.stderr = header + snippet + b"\n      ^\n"
            self.assertFalse(located(source, result))


if __name__ == "__main__":
    unittest.main()
