#!/usr/bin/env python3
"""Prepare or verify a portable offline Python package bundle."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "wheelhouse_manifest.json"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(directory: Path) -> int:
    manifest = json.loads((directory / MANIFEST).read_text(encoding="utf-8"))
    failures = []
    if manifest["requirements_lock_sha256"] != digest(ROOT / "requirements.lock"):
        failures.append("The bundle was built with a different requirements.lock")
    wheels = manifest.get("wheels", [])
    if not wheels:
        failures.append("No wheels were recorded")
    for wheel in wheels:
        name = wheel["name"]
        if Path(name).name != name or not name.endswith(".whl"):
            failures.append(f"Invalid wheel name in manifest: {name}")
            continue
        path = directory / name
        if not path.is_file() or path.is_symlink():
            failures.append(f"Missing or invalid wheel: {name}")
        elif digest(path) != wheel["sha256"] or path.stat().st_size != wheel["bytes"]:
            failures.append(f"Hash or size mismatch: {name}")
    listed = {wheel["name"] for wheel in wheels}
    extra = sorted(path.name for path in directory.glob("*.whl") if path.name not in listed)
    if extra:
        failures.append(f"Unrecorded wheels: {', '.join(extra)}")
    print(json.dumps({"status": "FAIL" if failures else "PASS", "wheels_checked": len(wheels), "failures": failures, "built_for": manifest.get("built_for"), "note": "Hash validation detects changes; it does not authenticate a bundle from an untrusted sender or prove target platform compatibility."}, indent=2))
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "wheelhouse", help="Destination of a new bundle")
    parser.add_argument("--allow-network", action="store_true", help="Explicitly authorize downloading the locked Python wheels")
    parser.add_argument("--verify", type=Path, help="Check an existing bundle offline, without downloading anything")
    args = parser.parse_args()
    if args.verify is not None:
        if args.allow_network:
            parser.error("--verify never downloads; omit --allow-network")
        return verify(args.verify.expanduser().resolve())
    if not args.allow_network:
        parser.error("Preparing a bundle requires --allow-network. To check a local bundle, use --verify PATH.")
    requested = args.output.expanduser()
    if requested.is_symlink():
        parser.error("Refusing a symbolic-link bundle directory")
    output = requested.resolve()
    command = [sys.executable, str(ROOT / "scripts" / "bootstrap.py"), "--allow-network", "--download-wheelhouse", str(output)]
    subprocess.run(command, cwd=ROOT, check=True)
    wheels = [{"name": path.name, "bytes": path.stat().st_size, "sha256": digest(path)} for path in sorted(output.glob("*.whl")) if path.is_file()]
    if not wheels:
        raise ValueError("No wheels were downloaded")
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "requirements_lock_sha256": digest(ROOT / "requirements.lock"),
        "built_for": {"system": platform.system(), "architecture": platform.machine(), "python": platform.python_version()},
        "scope": "Python runtime dependencies only. Python installer, models, Ollama and Chromium binaries are not bundled.",
        "wheels": wheels,
    }
    (output / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return verify(output)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"Bundle operation failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
