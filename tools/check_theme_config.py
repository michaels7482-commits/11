#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path

THEME = Path("org-config/theme-he.json")
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
REQUIRED_LEVELS = {"green", "yellow", "red"}


def fail(message: str) -> None:
    print(f"THEME GATE FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def main() -> None:
    require(THEME.is_file(), f"missing {THEME}")
    try:
        data = json.loads(THEME.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"invalid JSON: {exc}")

    require(data.get("schemaVersion") == 1, "unsupported schemaVersion")
    require(data.get("direction") == "rtl", "Hebrew product must remain RTL")

    principles = data.get("principles", {})
    for key in (
        "calmBeforeDecoration",
        "statusNeverByColorAlone",
        "reducedMotionSupported",
        "largeTouchTargets",
        "themeCannotChangeRoutingLogic",
        "themeCannotChangeEmergencyDestinations",
    ):
        require(principles.get(key) is True, f"safety principle must stay true: {key}")

    palette = data.get("palette", {})
    for key, value in palette.items():
        require(isinstance(value, str) and HEX.fullmatch(value), f"palette {key} must be #RRGGBB")
    for key in ("surface", "textPrimary", "green", "yellow", "red", "beaconRed", "beaconBlue", "trafficHousing"):
        require(key in palette, f"missing palette token: {key}")

    traffic = data.get("trafficLight", {})
    require(traffic.get("layout") == "vertical-centered", "traffic light layout must remain clear and centered")
    require(traffic.get("visualStyle") == "physical-housing-round-lamps", "traffic light must keep the approved physical-housing style")
    require(traffic.get("showTextLabel") is True, "status cannot rely on color alone")
    require(traffic.get("showStatusIcon") is True, "status icon required")
    require(traffic.get("allowMultiplePeoplePerLevel") is True, "multiple private people per level must remain supported")
    require(int(traffic.get("buttonMinHeightDp", 0)) >= 96, "primary traffic controls are too small")
    require(int(traffic.get("lampDiameterDp", 0)) >= 80, "traffic-light lamps are too small")

    levels = traffic.get("levels", {})
    require(set(levels) == REQUIRED_LEVELS, "theme must define exactly green/yellow/red semantic levels")
    for level in REQUIRED_LEVELS:
        require(levels[level].get("semanticId") == level, f"theme may not remap semantic meaning for {level}")
        require(bool(levels[level].get("icon")), f"missing icon for {level}")

    beacon = data.get("sosBeacon", {})
    require(beacon.get("style") in {"soft-rescue-red", "static-red-blue"}, "SOS beacon must use an approved non-flashing rescue style")
    if beacon.get("style") == "soft-rescue-red":
        require(beacon.get("rescueVisual") is True, "soft rescue beacon must remain recognizable as a rescue cue")
        require(isinstance(beacon.get("defaultColor"), str) and HEX.fullmatch(beacon.get("defaultColor")), "rescue beacon defaultColor must be #RRGGBB")
        require(beacon.get("intensity") == "subtle", "rescue beacon must remain visually subtle")
    else:
        require(beacon.get("redBlueVisible") is True, "red/blue beacon cue must remain visible")
    require(beacon.get("flashing") is False, "SOS beacon must never flash")
    require(beacon.get("animated") is False, "SOS beacon must never auto-animate")
    require(beacon.get("decorativeOnly") is True, "SOS beacon must not become a routing control")
    require(beacon.get("mustNotChangeRouting") is True, "SOS beacon must not alter SOS routing")

    icons = data.get("traumaInformedIcons", {})
    require(icons.get("violentImagery") is False, "violent imagery is forbidden")
    require(icons.get("flashing") is False, "flashing imagery is forbidden")
    require(icons.get("medicalized") is False, "medicalized distress imagery is forbidden")

    motion = data.get("motion", {})
    require(motion.get("noPulseOnRed") is True, "red state must not pulse automatically")
    require(motion.get("noAutoAnimation") is True, "automatic animation is forbidden")
    require(motion.get("reducedMotionMode") in {"instant-or-fade", "instant"}, "reduced-motion fallback required")

    accessibility = data.get("accessibility", {})
    require(int(accessibility.get("minimumTouchTargetDp", 0)) >= 48, "touch targets must be >=48dp")
    require(accessibility.get("requiresTextPlusIconForStatus") is True, "text + icon status cue required")
    require(accessibility.get("requiresContentDescriptions") is True, "content descriptions required")

    boundaries = data.get("hardSafetyBoundaries", {})
    blocked = set(boundaries.get("notEditableByTheme", []))
    must_block = {
        "privateContactIds",
        "oneTapContactId",
        "smsPermissionBehavior",
        "trafficLightRoutingRules",
        "officialEmergencyNumbers",
        "fallbackBehavior",
        "encryption",
        "storage",
    }
    require(must_block.issubset(blocked), "theme boundary is missing safety-critical fields")

    print("THEME GATE PASS: physical traffic-light + non-flashing rescue beacon remain editable only within hard SOS safety boundaries")


if __name__ == "__main__":
    main()
