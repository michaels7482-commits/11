#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
WRAPPER=ROOT/"tools/run_p6_from_p5_windows.ps1"

def fail(msg):
    print(f"P6_WINDOWS_WRAPPER_GATE_FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)

def main():
    if not WRAPPER.is_file():
        fail("wrapper missing")
    t=WRAPPER.read_text(encoding="utf-8")

    handoff_required=(
        "$h.sameApkRequired -ne $true",
        "$h.physicalAndroidRequired -ne $true",
        "$h.simCarrierRequired -ne $true",
        "$h.carrierSmsAcceptanceVerified -ne $false",
    )
    for needle in handoff_required:
        if needle not in t:
            fail(f"missing fail-closed handoff requirement: {needle}")

    required=(
        "result=PARTIAL_PASS",
        "physical_installed_exact_apk_verified=1",
        "installer_identity_verified=1",
        "send_sms_grantability_verified=1",
        "send_sms_held_verified=1",
        "carrier_sms_acceptance_verified=0",
        "P6 is NOT complete yet: real carrier/SMS cases still require evidence.",
    )
    for needle in required:
        if needle not in t:
            fail(f"missing required status guard: {needle}")

    exact_lines=(
        "if($raw -notmatch '(?m)^result=PARTIAL_PASS\\s*$'){ Fail 'physical pre-carrier gate did not reach PARTIAL_PASS.' 17 }",
        "if($raw -notmatch '(?m)^physical_installed_exact_apk_verified=1\\s*    )
    for line in exact_lines:
        if line not in t:
            fail(f"malformed or missing exact guard: {line}")

    # Regression signature from the 2026-09-19 defect: user-visible Write-Host
    # text must never be embedded inside the regex literal.
    if "\\s*\nWrite-Host" in t:
        fail("Write-Host text leaked inside a status regex")

    print("P6_WINDOWS_WRAPPER_GATE_PASS")

if __name__=="__main__":
    main()
){ Fail 'physical installed exact-APK proof missing.' 18 }",
        "if($raw -notmatch '(?m)^installer_identity_verified=1\\s*    )
    for line in exact_lines:
        if line not in t:
            fail(f"malformed or missing exact guard: {line}")

    # Regression signature from the 2026-09-19 defect: user-visible Write-Host
    # text must never be embedded inside the regex literal.
    if "\\s*\nWrite-Host" in t:
        fail("Write-Host text leaked inside a status regex")

    print("P6_WINDOWS_WRAPPER_GATE_PASS")

if __name__=="__main__":
    main()
){ Fail 'installer identity proof missing.' 19 }",
        "if($raw -notmatch '(?m)^send_sms_grantability_verified=1\\s*    )
    for line in exact_lines:
        if line not in t:
            fail(f"malformed or missing exact guard: {line}")

    # Regression signature from the 2026-09-19 defect: user-visible Write-Host
    # text must never be embedded inside the regex literal.
    if "\\s*\nWrite-Host" in t:
        fail("Write-Host text leaked inside a status regex")

    print("P6_WINDOWS_WRAPPER_GATE_PASS")

if __name__=="__main__":
    main()
){ Fail 'SEND_SMS hard-restricted grantability proof missing.' 20 }",
        "if($raw -notmatch '(?m)^send_sms_held_verified=1\\s*    )
    for line in exact_lines:
        if line not in t:
            fail(f"malformed or missing exact guard: {line}")

    # Regression signature from the 2026-09-19 defect: user-visible Write-Host
    # text must never be embedded inside the regex literal.
    if "\\s*\nWrite-Host" in t:
        fail("Write-Host text leaked inside a status regex")

    print("P6_WINDOWS_WRAPPER_GATE_PASS")

if __name__=="__main__":
    main()
){ Fail 'SEND_SMS held-state proof missing.' 21 }",
        "if($raw -notmatch '(?m)^carrier_sms_acceptance_verified=0\\s*    )
    for line in exact_lines:
        if line not in t:
            fail(f"malformed or missing exact guard: {line}")

    # Regression signature from the 2026-09-19 defect: user-visible Write-Host
    # text must never be embedded inside the regex literal.
    if "\\s*\nWrite-Host" in t:
        fail("Write-Host text leaked inside a status regex")

    print("P6_WINDOWS_WRAPPER_GATE_PASS")

if __name__=="__main__":
    main()
){ Fail 'carrier acceptance truth boundary missing.' 22 }",
    )
    for line in exact_lines:
        if line not in t:
            fail(f"malformed or missing exact guard: {line}")

    # Regression signature from the 2026-09-19 defect: user-visible Write-Host
    # text must never be embedded inside the regex literal.
    if "\\s*\nWrite-Host" in t:
        fail("Write-Host text leaked inside a status regex")

    print("P6_WINDOWS_WRAPPER_GATE_PASS")

if __name__=="__main__":
    main()
