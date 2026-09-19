#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "tools/ui_smoke.py"
HARNESS = ROOT / "ci/p5_emulator_from_p4.sh"
WINDOWS = ROOT / "tools/run_p5_from_p4_windows.ps1"

def fail(msg: str) -> None:
    print("P5 UI RESILIENCE GATE FAIL: " + msg, file=sys.stderr)
    raise SystemExit(1)

def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"{label}: missing {needle}")

def main() -> None:
    ui = UI.read_text(encoding="utf-8")
    harness = HARNESS.read_text(encoding="utf-8")
    windows = WINDOWS.read_text(encoding="utf-8")

    for needle in (
        'DEFAULT_TIMEOUT = float(os.environ.get("SOS_UI_SMOKE_TIMEOUT", "20"))',
        'DEBUG_DIR = os.environ.get("SOS_UI_SMOKE_DEBUG_DIR", "").strip()',
        'def capture_debug(reason: str)',
        '"uiautomator", "dump"',
        '"screencap", "-p"',
        '"dumpsys", "window", "windows"',
        "abort('text not found after wait: ' + value)",
        "abort('text not found for tap after wait: ' + value)",
    ):
        require(ui, needle, "ui_smoke diagnostics")

    require(harness, 'export SOS_UI_SMOKE_DEBUG_DIR="$OUT/ui-smoke-debug"', "harness debug evidence directory")
    require(harness, 'SOS_UI_SMOKE_TIMEOUT:=20', "harness default timeout")

    require(windows, "$UiSmokeTimeout=20", "Windows accelerated timeout")
    require(windows, "EMULATOR_ACCEL_CHECK.txt", "Windows acceleration evidence")
    require(windows, "Hardware virtualization is unavailable.", "Windows no-KVM fail-closed decision")
    require(windows, "Software-emulated Android is a rejected P5 lane", "known failed software lane rejection")
    require(windows, "export SOS_UI_SMOKE_TIMEOUT='$UiSmokeTimeout'", "Windows timeout injection")
    if "@('-accel','off')" in windows:
        fail("Windows controller must not start the rejected no-KVM software emulator lane")

    print("P5 UI RESILIENCE GATE PASS")

if __name__ == "__main__":
    main()
