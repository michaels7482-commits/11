#!/usr/bin/env python3
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
READINESS = ROOT / "docs/SOS_API36_SAME_APK_READINESS.json"
UI_GATE = ROOT / "tools/check_android16_ui_readiness.py"
EXEC_GATE = ROOT / "tools/check_api36_execution_contract.py"


def fail(msg: str) -> None:
    print(f"API36_OFFICIAL_BEHAVIOR_CONTRACT_FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def require(cond: bool, msg: str) -> None:
    if not cond:
        fail(msg)


def main() -> None:
    readiness = json.loads(READINESS.read_text(encoding="utf-8"))
    ui = UI_GATE.read_text(encoding="utf-8")
    execution = EXEC_GATE.read_text(encoding="utf-8")

    a = readiness.get("acceptance", {})
    require(a.get("androidSdk") == 36, "Android SDK must be 36")
    require(a.get("targetSdk") == 36, "targetSdk must be 36")
    require(a.get("hardwareAccelerationRequired") is True, "hardware acceleration must remain mandatory")
    require(a.get("gestureNavigation") is True, "gesture navigation evidence required")
    require(a.get("threeButtonNavigation") is True, "three-button navigation evidence required")
    require(a.get("predictiveBackVideo") is True, "predictive-back video evidence required")
    require(a.get("edgeToEdgeVisualReview") is True, "edge-to-edge visual review required")
    require(a.get("fontScale200") is True, "200% font evidence required")
    require(a.get("darkMode") is True, "dark-mode evidence required")
    require(a.get("fatalCrashAbsent") is True and a.get("anrAbsent") is True,
            "crash/ANR absence must be required")
    require(a.get("sendSmsDenied") is True and a.get("realSmsSent") is False,
            "API36 must not send a real SMS")

    # Android 16 target-36 official behavior: edge-to-edge opt-out is disabled.
    require("windowOptOutEdgeToEdgeEnforcement" in ui,
            "UI gate must explicitly guard against the deprecated edge-to-edge opt-out")
    require("onBackPressed(" in ui and "KEYCODE_BACK" in ui,
            "UI gate must reject legacy back interception requiring predictive-back review")

    # Runtime execution must actually exercise both navigation modes and predictive back.
    for needle in (
        "com.android.internal.systemui.navbar.gestural",
        "com.android.internal.systemui.navbar.threebutton",
        "api36-predictive-back.mp4",
        "font_scale 2.0",
        "Night mode:[[:space:]]*yes",
    ):
        require(needle in execution, f"execution gate missing runtime requirement: {needle}")

    print("API36_OFFICIAL_BEHAVIOR_CONTRACT_PASS")


if __name__ == "__main__":
    main()
