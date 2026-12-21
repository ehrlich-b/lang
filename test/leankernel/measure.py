"""Count export declarations independently and measure a single child."""
import hashlib
import json
import re
import resource
import subprocess
import sys
import time
from pathlib import Path

binary, path = sys.argv[1:]
digest = hashlib.sha256()
count = records = 0
with open(path, "rb") as src:
    for i, line in enumerate(src):
        digest.update(line)
        if i == 0:
            meta = json.loads(line)["meta"]
            if (meta["format"]["version"] != "3.2.0" or
                    meta["lean"]["githash"] != "f0762daa887268d43a6198ba4c4eed7f8e3ad59b"):
                raise SystemExit(f"unexpected toolchain {meta}")
            continue
        # Only declaration objects can start with one of these keys. All
        # ordinary records are sorted by lean4export's JSON serializer.
        if not line.startswith((b'{"axiom":', b'{"def":', b'{"thm":',
                                b'{"quot":', b'{"opaque":', b'{"inductive":')):
            continue
        row = json.loads(line)
        records += 1
        if "inductive" in row:
            count += sum(len(row["inductive"][k]) for k in ("types", "ctors", "recs"))
        else:
            count += 1
if count == 0:
    raise SystemExit("no exported declarations")
start = time.perf_counter()
child = subprocess.run([binary, path], check=True, stdout=subprocess.PIPE, text=True, timeout=240)
elapsed = time.perf_counter() - start
rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
match = re.fullmatch(r"checked (\d+) declarations in (\d+) records\n", child.stdout)
if not match or tuple(map(int, match.groups())) != (count, records):
    raise SystemExit(f"exported {count} declarations in {records} records, got {child.stdout!r}")
print(f"{Path(path).stem} exported={count} checked={match[1]} records={records} "
      f"wall={elapsed:.3f}s peak={rss}KiB sha256={digest.hexdigest()}")
