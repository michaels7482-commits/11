#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "tools/run_p6_from_p5_windows.ps1"


def fail(msg: str) -> None:
    print(f"P6_WINDOWS_WRAPPER_GATE_FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def main() -> None:
    if not WRAPPER.is_file():
        fail("wrapper missing")

    text = WRAPPER.read_text(encoding="utf-8")

    handoff_required = (
        "$h.sameApkRequired -ne $true",
        "$h.physicalAndroidRequired -ne $true",
        "$h.simCarrierRequired -ne $true",
        "$h.carrierSmsAcceptanceVerified -ne $false",
        "$h.p5InstalledApkRehashVerified -ne $true",
        "independently rehashed P5 installed APK evidence missing",
        "P5 installed APK handoff re-hash mismatch",
    )
    for needle in handoff_required:
        if needle not in text:
            fail(f"missing fail-closed handoff requirement: {needle}")

    exact_lines = (
        r"if($raw -notmatch '(?m)^result=PARTIAL_PASS\s*$'){ Fail 'physical pre-carrier gate did not reach PARTIAL_PASS.' 17 }",
        r"if($raw -notmatch '(?m)^physical_installed_exact_apk_verified=1\s*$'){ Fail 'physical installed exact-APK proof missing.' 18 }",
        r"if($raw -notmatch '(?m)^installer_identity_verified=1\s*$'){ Fail 'installer identity proof missing.' 19 }",
        r"if($raw -notmatch '(?m)^send_sms_grantability_verified=1\s*$'){ Fail 'SEND_SMS hard-restricted grantability proof missing.' 20 }",
        r"if($raw -notmatch '(?m)^send_sms_held_verified=1\s*$'){ Fail 'SEND_SMS held-state proof missing.' 21 }",
        r"if($raw -notmatch '(?m)^carrier_sms_acceptance_verified=0\s*$'){ Fail 'carrier acceptance truth boundary missing.' 22 }",
    )
    for line in exact_lines:
        if line not in text:
            fail(f"malformed or missing exact guard: {line}")

    # Historical corruption signature: executable PowerShell was accidentally
    # swallowed into an unterminated/multiline regex literal.
    if "\\s*\nWrite-Host" in text:
        fail("Write-Host text leaked inside a status regex")

    if text.count("P6 PHYSICAL PRE-CARRIER PASS.") != 1:
        fail("duplicate or missing terminal PASS block")

    if text.count("exit 0") != 1:
        fail("unexpected duplicate/missing successful exit")

    terminal = (
        "Write-Host 'P6 PHYSICAL PRE-CARRIER PASS.' -ForegroundColor Green\n"
        "Write-Host 'Same APK installed/launched on physical Android with SIM READY; "
        "installer identity and SEND_SMS grantability/held-state are proven.' -ForegroundColor Green\n"
        "Write-Host 'P6 is NOT complete yet: real carrier/SMS cases still require evidence.' -ForegroundColor Yellow\n"
        "exit 0\n"
    )
    if not text.endswith(terminal):
        fail("terminal PASS block is not the final wrapper block")

    print("P6_WINDOWS_WRAPPER_GATE_PASS")


if __name__ == "__main__":
    main()
