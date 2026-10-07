#!/usr/bin/env python3
"""Inventory the current interpreter and verify exact locked versions, offline."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;#\\]+)")


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def read_lock(path: Path) -> dict[str, str]:
    pinned: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "--hash=")):
            continue
        match = PIN.match(stripped)
        if not match:
            raise ValueError(f"Lock must contain exact name==version pins: {stripped}")
        name, version = normalize(match.group(1)), match.group(2)
        if name in pinned:
            raise ValueError(f"Duplicate lock entry: {name}")
        pinned[name] = version
    if not pinned:
        raise ValueError("Lock contains no pinned dependencies")
    return pinned


def inventory(lock: Path, audit_report: Path | None = None) -> dict:
    pins = read_lock(lock)
    installed: dict[str, dict] = {}
    for distribution in importlib.metadata.distributions():
        metadata = distribution.metadata
        name = metadata.get("Name", "")
        if not name:
            continue
        key = normalize(name)
        installed[key] = {
            "name": name,
            "version": distribution.version,
            "locked": key in pins,
            "requires": list(distribution.requires or []),
            "license_expression": metadata.get("License-Expression"),
            "license": metadata.get("License"),
            "license_classifiers": [value for value in metadata.get_all("Classifier", []) if value.startswith("License ::")],
        }
    mismatches = []
    for name, expected in sorted(pins.items()):
        actual = installed.get(name, {}).get("version")
        if actual != expected:
            mismatches.append({"name": name, "expected": expected, "installed": actual})
    audit: dict = {
        "status": "NOT_RUN",
        "reason": "Offline inventory checks versions and metadata; it does not consult a vulnerability database.",
    }
    if audit_report is not None:
        data = audit_report.read_bytes()
        parsed = json.loads(data)
        audit = {"status": "IMPORTED_REPORT", "path": str(audit_report), "sha256": hashlib.sha256(data).hexdigest(), "report": parsed}
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "python": sys.version,
        "platform": platform.platform(),
        "executable": sys.executable,
        "lock": {"path": str(lock), "sha256": hashlib.sha256(lock.read_bytes()).hexdigest(), "entries": len(pins)},
        "lock_verification": {"status": "PASS" if not mismatches else "FAIL", "mismatches": mismatches},
        "installed_distributions": [installed[key] for key in sorted(installed)],
        "vulnerability_audit": audit,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=ROOT / "requirements.lock")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "dependency_inventory.json")
    parser.add_argument("--audit-report", type=Path, help="Attach an actual audit report, without claiming to have run it")
    args = parser.parse_args()
    try:
        result = inventory(args.lock.resolve(), args.audit_report.resolve() if args.audit_report else None)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Inventory failed: {exc}", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"report": str(args.output), "lock_verification": result["lock_verification"], "vulnerability_audit": result["vulnerability_audit"]["status"]}, indent=2))
    return 0 if result["lock_verification"]["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

