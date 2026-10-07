#!/usr/bin/env python3
"""Run reproducible local release checks and save their actual output."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from danidin import __version__
EXCLUDED = {".git", ".venv", "data", "artifacts", "__pycache__", "dist", "build", ".pytest_cache", "wheelhouse"}


def project_files() -> list[Path]:
    return sorted(path for path in ROOT.rglob("*") if path.is_file() and not any(part in EXCLUDED for part in path.relative_to(ROOT).parts))


def syntax_check() -> dict:
    checked = 0
    failures = []
    for path in project_files():
        if path.suffix != ".py":
            continue
        checked += 1
        try:
            compile(path.read_bytes(), str(path), "exec")
        except (SyntaxError, OSError) as exc:
            failures.append({"file": str(path.relative_to(ROOT)), "error": str(exc)})
    return {"name": "python_syntax", "status": "PASS" if checked and not failures else "FAIL", "files_checked": checked, "failures": failures}


def command_check(name: str, argv: list[str], environment: dict[str, str], output: Path, timeout: int = 300) -> dict:
    started = time.monotonic()
    print(f"Checking {name}...", flush=True)
    try:
        result = subprocess.run(argv, cwd=ROOT, env=environment, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        transcript = result.stdout + result.stderr
        code = result.returncode
        status = "PASS" if code == 0 else "FAIL"
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else exc.stdout or ""
        stderr = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else exc.stderr or ""
        transcript, code, status = stdout + stderr + f"\nTimed out after {timeout}s\n", None, "FAIL"
    output.write_text(transcript, encoding="utf-8")
    check = {"name": name, "command": argv, "status": status, "exit_code": code, "seconds": round(time.monotonic() - started, 3), "output": str(output.relative_to(ROOT)) if output.is_relative_to(ROOT) else str(output)}
    if name == "unittest":
        ran = re.search(r"Ran (\d+) tests? in", transcript)
        skipped = re.search(r"skipped=(\d+)", transcript)
        check["tests_run"] = int(ran.group(1)) if ran else 0
        check["skipped"] = int(skipped.group(1)) if skipped else 0
        check["skip_details"] = [line for line in transcript.splitlines() if "... skipped " in line]
        if check["tests_run"] == 0:
            check["status"] = "FAIL"
            check["reason"] = "No tests were discovered; zero tests cannot verify a release."
    return check


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts")
    parser.add_argument("--audit-report", type=Path, help="Attach an actual dependency audit report to the inventory")
    parser.add_argument('--wheelhouse',type=Path,help='Execute a truly clean offline dependency installation')
    parser.add_argument('--verify-ui',action='store_true')
    parser.add_argument('--allow-test-no-sandbox',action='store_true',help='Isolated root-container UI test only')
    args = parser.parse_args()
    destination = args.output_dir.expanduser().resolve()
    if destination == ROOT or destination == ROOT / "danidin" or destination == ROOT / "tests":
        parser.error("Choose a separate report directory, such as artifacts")
    destination.mkdir(parents=True, exist_ok=True)
    environment = os.environ.copy()
    environment.update({"PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    checks = [syntax_check()]
    with tempfile.TemporaryDirectory(prefix="dani-din-release-") as temporary:
        environment["DANI_DATA_DIR"] = temporary
        environment["DANI_WORKSPACE_DIR"] = str(Path(temporary) / "workspace")
        checks.append(command_check("unittest", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], environment, destination / "tests.txt"))
        checks.append(command_check("v101_acceptance", [sys.executable,"scripts/acceptance_v101.py"],environment,destination/"acceptance_v101.txt"))
        checks.append(command_check("live_http_desktop", [sys.executable,"scripts/smoke_http.py"],environment,destination/"live_http.json",timeout=60))
        checks.append(command_check('v101_receipts_e2e',[sys.executable,'scripts/e2e_v101.py'],environment,destination/'e2e_v101.txt',timeout=60))
        if args.wheelhouse:
            checks.append(command_check('clean_install',[sys.executable,'scripts/verify_clean_install.py','--wheelhouse',str(args.wheelhouse.resolve())],environment,destination/'clean_install.txt',timeout=180))
        if args.verify_ui:
            ui=[sys.executable,'scripts/verify_ui.py']+(['--allow-test-no-sandbox'] if args.allow_test_no_sandbox else [])
            checks.append(command_check('actual_chromium_ui',ui,environment,destination/'ui.txt',timeout=90))
        checks.append(command_check("pip_check", [sys.executable, "-m", "pip", "--disable-pip-version-check", "check"], environment, destination / "pip_check.txt"))
        inventory = [sys.executable, "scripts/dependency_inventory.py", "--output", str(destination / "dependency_inventory.json")]
        if args.audit_report:
            inventory += ["--audit-report", str(args.audit_report.resolve())]
        checks.append(command_check("dependency_inventory", inventory, environment, destination / "dependency_inventory.txt"))
        initialization = command_check("isolated_init", [sys.executable, "-m", "danidin", "init"], environment, destination / "init.txt")
        checks.append(initialization)
        if initialization["status"] == "PASS":
            checks.append(command_check("offline_vertical_slice", [sys.executable, "-m", "danidin", "demo"], environment, destination / "demo.json"))
            checks.append(command_check("failure_lab", [sys.executable, "-m", "danidin", "lab"], environment, destination / "training.json"))
            checks.append(command_check("data_integrity", [sys.executable, "-m", "danidin", "verify"], environment, destination / "integrity.txt"))
        else:
            checks.append({"name": "data_integrity", "status": "SKIPPED", "reason": "Initialization failed"})
    tests = next(item for item in checks if item["name"] == "unittest")
    checks.append(command_check("sbom", [sys.executable,"scripts/generate_sbom.py","--inventory",str(destination/"dependency_inventory.json"),"--output",str(destination/"sbom.cdx.json")],environment,destination/"sbom.txt"))
    report = {
        "release": __version__,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "python": sys.version,
        "status": "PASS" if all(check["status"] == "PASS" for check in checks) else "FAIL",
        "checks": checks,
        "tests_run": tests["tests_run"],
        "tests_skipped": tests["skipped"],
        "verified_source_sha256": {path.relative_to(ROOT).as_posix():hashlib.sha256(path.read_bytes()).hexdigest() for path in project_files()},
        "scope": "Local checks on this machine. Skipped optional capabilities are not verified. No claim of exhaustive correctness or other OS validation.",
        "vulnerability_audit": "See dependency_inventory.json and any separately recorded actual audit report; inventory alone is not a CVE audit.",
    }
    report_path = destination / "release_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    paths = set(project_files())
    paths.update(path for path in destination.iterdir() if path.is_file() and path.name != "release_checksums.sha256")
    checksums = []
    for path in sorted(paths):
        if path.is_relative_to(ROOT):
            label = path.relative_to(ROOT).as_posix()
        else:
            label = str(path)
        checksums.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {label}")
    (destination / "release_checksums.sha256").write_text("\n".join(checksums) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "tests_run": report["tests_run"], "tests_skipped": report["tests_skipped"], "report": str(report_path)}, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
