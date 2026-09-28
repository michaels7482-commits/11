#!/usr/bin/env python3
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java"
THEME = ROOT / "org-config/theme-he.json"
CONTENT = ROOT / "org-config/content-he.json"


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"FOCUSED HOME FAIL: missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"FOCUSED HOME FAIL: forbidden {label}: {needle}")


def java_rgb(hex_value: str) -> str:
    value = str(hex_value)
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        raise SystemExit(f"FOCUSED HOME FAIL: invalid theme color {value!r}")
    return f"Color.rgb({int(value[1:3], 16)}, {int(value[3:5], 16)}, {int(value[5:7], 16)})"


def java_string(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def main() -> None:
    home = HOME.read_text(encoding="utf-8")
    theme_raw = THEME.read_text(encoding="utf-8")
    theme = json.loads(theme_raw)
    content_cfg = json.loads(CONTENT.read_text(encoding="utf-8"))
    traffic = theme["trafficLight"]
    palette = theme["palette"]
    beacon = theme["sosBeacon"]
    product = content_cfg["product"]
    access = content_cfg["accessAndDistribution"]
    community = content_cfg["communitySupport"]

    lamp_dp = int(traffic["lampDiameterDp"])
    button_dp = int(traffic["buttonMinHeightDp"])
    gap_dp = int(traffic["gapDp"])
    corner_dp = int(traffic["cornerRadiusDp"])

    # Distress surface: one central traffic light, one secondary action, no blocking setup popup.
    # Product/public-benefit/peer copy comes from content-he.json; the gate must not freeze
    # editable branding into a literal string.
    require(home, f"TextView eyebrow = label({java_string(product['name'])}", "managed product identity")
    require(home, f"TextView title = label({java_string(product['reassurance'])}", "managed focused-Home reassurance")
    require(home, f"TextView subtitle = label({java_string(product['subtitle'])}", "managed focused-Home subtitle")
    require(home, 'Button more = secondaryButton("🤝 עוד עזרה והגדרות")', "single secondary action")
    forbid(home, "postDelayed(this::maybeOfferCalmSetup", "automatic setup dialog over distress Home")
    forbid(home, "private void maybeOfferCalmSetup", "blocking calm-setup method on distress Home")

    # Physical traffic-light contract, derived from the managed theme rather than hard-coded values.
    require(home, "shell.setBackground(trafficHousing3d())", "single 3D traffic-light housing")
    require(home, "private GradientDrawable trafficHousing3d()", "3D housing builder")
    require(home, f"g.setCornerRadius(dp({corner_dp}))", "managed 3D housing radius")
    require(home, f"row.setMinimumHeight(dp(largeText ? 88 : {button_dp}))", "managed adaptive traffic-light touch target")
    require(home, f"dp(largeText ? 64 : {lamp_dp})", "managed adaptive round lamp size")
    require(home, f"shell.addView(space(largeText ? 8 : {gap_dp}))", "managed adaptive traffic-light gap")
    if home.count(f"shell.addView(space(largeText ? 8 : {gap_dp}))") != 3:
        raise SystemExit("FOCUSED HOME FAIL: traffic-light must have exactly three managed adaptive gaps")
    require(home, "light.setBackground(signalLens3d(level.color))", "real 3D colored traffic-light lamp")
    require(home, "private GradientDrawable signalLens3d(int base)", "3D signal lens builder")
    require(home, 'level == MainActivity.Level.GREEN ? "✓"', "green non-color status mark")
    require(home, 'level == MainActivity.Level.YELLOW ? "!"', "yellow non-color status mark")
    require(home, ': "SOS"', "red non-color status mark")
    require(home, "row.setContentDescription(title + \". \" + detail)", "single actionable TalkBack label")
    require(home, "View.LAYOUT_DIRECTION_RTL", "RTL layout")
    require(home, "Configuration.UI_MODE_NIGHT_MASK", "dark mode support")
    require(theme_raw, '"visualStyle": "physical-housing-round-lamps"', "physical traffic-light theme contract")

    # TalkBack focus contract: decoration must never compete with the three emergency actions.
    require(home, "shell.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO)", "decorative housing excluded from TalkBack")
    require(home, "beacon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO)", "decorative SOS beacon excluded from TalkBack")
    require(home, "h.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO)", "row title merged into single action node")
    require(home, "d.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO)", "row detail merged into single action node")
    forbid(home, "shell.setContentDescription(", "duplicate traffic-light container TalkBack stop")
    forbid(home, "beacon.setContentDescription(", "duplicate beacon TalkBack stop")

    # Static red/blue SOS beacon, with colors controlled by theme and no flashing/animation.
    require(home, "private View buildStaticBeacon()", "static SOS beacon builder")
    forbid(home, "if (!largeText) {\n            shell.addView(buildStaticBeacon());", "checklaka hidden at large text")
    require(home, f"TextView red = beaconDot({java_rgb(palette['beaconRed'])})", "managed beacon red lamp")
    require(home, f"TextView blue = beaconDot({java_rgb(palette['beaconBlue'])})", "managed beacon blue lamp")
    if beacon.get("style") != "static-red-blue" or beacon.get("flashing") is not False or beacon.get("animated") is not False:
        raise SystemExit("FOCUSED HOME FAIL: managed SOS beacon must remain static red/blue")

    # Trauma-informed motion contract: no auto pulse/flash/animation on emergency surface.
    for forbidden in ("ObjectAnimator", "ValueAnimator", "AnimationUtils", "setAlpha(", "postDelayed(() ->"):
        forbid(home, forbidden, "automatic emergency-surface animation")
    require(theme_raw, '"noPulseOnRed": true', "theme no-pulse rule")
    require(theme_raw, '"noAutoAnimation": true', "theme no-auto-animation rule")

    # Public-benefit / peer-support framing is visible without freezing editable copy.
    require(home, access["publicBenefitLabel"], "managed public-benefit label")
    require(home, community["title"], "managed peer-support lane")
    if access.get("contactMode") != "deployment-configurable":
        raise SystemExit("FOCUSED HOME FAIL: distribution contact mode must remain deployment-configurable")
    require(home, "DISTRIBUTION_CONTACT_TYPE", "distribution contact type slot")
    require(home, "DISTRIBUTION_CONTACT_VALUE", "distribution contact value slot")

    print(f"FOCUSED HOME PASS: managed branding + physical traffic-light, lamp={lamp_dp}dp, touch={button_dp}dp, gap={gap_dp}dp, static beacon, focused TalkBack actions")


if __name__ == "__main__":
    main()
