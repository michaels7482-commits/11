#!/usr/bin/env python3
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/diagnose_and_repair_windows_virtualization.ps1"
text = SCRIPT.read_text(encoding="utf-8")

required = [
    "$accelExitCode=$LASTEXITCODE",
    "not\\s+installed",
    "installed\\s+and\\s+usable",
    "ACCELERATION_READY",
]
for needle in required:
    if needle not in text:
        raise SystemExit(f"WINDOWS ACCEL GATE TEST FAIL: missing {needle}")

if "ACCELERATION_READY_OR_PRESENT" in text:
    raise SystemExit("WINDOWS ACCEL GATE TEST FAIL: ambiguous READY marker returned")

negative_re = re.compile(
    r"(?i)(not\s+installed|not\s+usable|not\s+available|not\s+supported|failed|failure|error|disabled|requires|missing)"
)
positive_re = re.compile(
    r"(?i)((WHPX|AEHD|GVM).*installed\s+and\s+usable|accel(eration)?.*(OK|usable|ready)|hypervisor.*usable)"
)

def ready(exit_code: int, output: str) -> bool:
    negative = bool(negative_re.search(output))
    positive = exit_code == 0 and not negative and bool(positive_re.search(output))
    return positive

cases = [
    (1, "Android Emulator hypervisor driver is not installed on this machine.", False),
    (0, "Android Emulator hypervisor driver is not installed on this machine.", False),
    (1, "WHPX(10.0.26100) is installed and usable.", False),
    (0, "WHPX(10.0.26100) is installed and usable.", True),
    (0, "AEHD is installed and usable.", True),
    (0, "WHPX is installed but not usable.", False),
    (0, "hypervisor missing", False),
]

for code, output, expected in cases:
    got = ready(code, output)
    if got != expected:
        raise SystemExit(
            f"WINDOWS ACCEL GATE TEST FAIL: exit={code} output={output!r} got={got} expected={expected}"
        )

print("WINDOWS ACCEL GATE TEST PASS")
