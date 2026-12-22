#!/usr/bin/env python3
"""Compile a file, locating encoding errors that precede reader dispatch."""
import os
from pathlib import Path
import sys


def check_source(path):
    data = path.read_bytes()
    nul = data.find(b"\0")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as error:
        if nul < 0 or error.start < nul:
            return diagnostic(path, data[:error.start], "invalid UTF-8")
    if nul >= 0:
        return diagnostic(path, data[:nul], "unexpected NUL byte")
    return None


def diagnostic(path, prefix, message):
    prefix = prefix.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    line = prefix.count(b"\n") + 1
    column = len(prefix) - prefix.rfind(b"\n")
    return f"{path}:{line}:{column}: {message}"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: compile.py SOURCE [compiler options]")
    try:
        problem = check_source(Path(sys.argv[1]))
        if problem:
            sys.exit(problem)
        compiler = os.environ.get("RATTLE", "./out/rattle")
        os.execvp(compiler, [compiler, *sys.argv[1:]])
    except OSError as error:
        sys.exit(str(error))
