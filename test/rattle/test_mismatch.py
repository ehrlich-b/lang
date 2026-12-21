"""Check that Python optimization cannot hide a wrong expected answer."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def check(compiler, group, case, wrong, actual):
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="rattle-mismatch-") as folder:
        copy = Path(folder) / group
        copy.mkdir()
        if group == "accepted":
            shutil.copy(here / group / f"{case}.rattle", copy)
        (copy / f"{case}.expected").write_bytes(wrong)
        for optimize in (None, "1"):
            env = os.environ.copy()
            env.pop("PYTHONOPTIMIZE", None)
            if optimize:
                env["PYTHONOPTIMIZE"] = optimize
            result = subprocess.run(
                [sys.executable, here / "run.py", "--compiler", compiler, "--fixtures", folder, case],
                env=env, capture_output=True, text=True, timeout=60)
            mismatch = f"output mismatch, expected {wrong!r}, got {actual!r}"
            print(f"{case} PYTHONOPTIMIZE={optimize or 'unset'} exit {result.returncode}")
            print(result.stderr, end="")
            if result.returncode != 1 or mismatch not in result.stderr:
                sys.exit(f"{case} did not reject the wrong output as expected")


if __name__ == "__main__":
    compiler = sys.argv[1] if len(sys.argv) > 1 else "out/rattle"
    check(compiler, "readme", "readme_4", b"40\n", b"42\n")
    check(compiler, "accepted", "handler_match", b"44\n", b"43\n")
