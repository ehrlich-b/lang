#!/usr/bin/env bash
# Run from the repository root with MODE, SCRATCH_DIR, and EVIDENCE_FILE.
status=0
env -u PYTHONOPTIMIZE python3 -B test/sdk_verifier_exit.py "$1" --scratch "$2" >"$3" 2>&1 || status=$?
cat -- "$3" || exit "$?"
exit "$status"
