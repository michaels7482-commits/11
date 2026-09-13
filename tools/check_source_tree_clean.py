#!/usr/bin/env python3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Exact-SHA artifact evidence is valid only when every non-ignored file in the
# checkout is represented by HEAD. Untracked Java/resources/scripts can otherwise
# enter Gradle or release tooling while git rev-parse HEAD still reports the same SHA.
result = subprocess.run(
    ["git", "status", "--porcelain=v1", "--untracked-files=all"],
    cwd=ROOT,
    text=True,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
if result.returncode != 0:
    print("SOURCE_TREE_CLEAN FAIL: git status could not verify the checkout.")
    if result.stderr:
        print(result.stderr)
    raise SystemExit(result.returncode)

status = result.stdout.strip()
if status:
    print("SOURCE_TREE_CLEAN FAIL: checkout contains tracked changes or untracked non-ignored files.")
    print("Exact-SHA APK/AAB provenance is invalid until the tree is clean.")
    print(status)
    raise SystemExit(1)

print("SOURCE_TREE_CLEAN PASS: all build-relevant non-ignored files are represented by exact HEAD")
