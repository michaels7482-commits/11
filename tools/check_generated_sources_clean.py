#!/usr/bin/env python3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# The config apply steps are intentionally run before this gate. They may only be
# idempotent generators. If they modify a tracked file, the candidate HEAD did not
# actually contain the source that would be built, so exact-SHA evidence is invalid.
result = subprocess.run(
    ["git", "diff", "--exit-code", "--", "."],
    cwd=ROOT,
    text=True,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
if result.returncode != 0:
    print("GENERATED_SOURCE_SYNC FAIL: applying org/home/theme config changed tracked files.")
    print("The generated changes must be reviewed and committed before building this SHA.")
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)
    raise SystemExit(1)

print("GENERATED_SOURCE_SYNC PASS: config apply is idempotent; tracked sources already match exact HEAD")
