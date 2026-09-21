#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PYTHON_ROOTS = (ROOT / "tools", ROOT / "ci")

def main() -> None:
    failures = []
    files = sorted(
        path
        for base in PYTHON_ROOTS
        if base.is_dir()
        for path in base.rglob("*.py")
    )
    if not files:
        raise SystemExit("PYTHON SYNTAX GATE FAIL: no Python tools/CI scripts found")

    for path in files:
        try:
            source = path.read_text(encoding="utf-8")
            compile(source, str(path), "exec")
        except Exception as exc:
            failures.append(f"{path.relative_to(ROOT)}: {exc}")

    if failures:
        print("PYTHON SYNTAX GATE FAIL", file=sys.stderr)
        for item in failures:
            print(f" - {item}", file=sys.stderr)
        raise SystemExit(1)

    print(f"PYTHON SYNTAX GATE PASS: {len(files)} tools/CI scripts compiled")

if __name__ == "__main__":
    main()
