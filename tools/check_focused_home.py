#!/usr/bin/env python3
from pathlib import Path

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


def main() -> None:
    home = HOME.read_text(encoding="utf-8")
    theme = THEME.read_text(encoding="utf-8")
    content = CONTENT.read_text(encoding="utf-8")

    # Distress surface: one central traffic light, one secondary action, no blocking setup popup.
    require(home, 'TextView title = label("לא מחכים לקצה"', "product identity")
    require(home, 'Button more = secondaryButton("🤝 עוד עזרה והגדרות")', "single secondary action")
    forbid(home, "postDelayed(this::maybeOfferCalmSetup", "automatic setup dialog over distress Home")
    forbid(home, "private void maybeOfferCalmSetup", "blocking calm-setup method on distress Home")

    # Physical traffic-light contract: round 84dp lamps inside one dark housing.
    require(home, "shell.setBackground(roundRect(housing", "single traffic-light housing")
    require(home, "row.setMinimumHeight(dp(104))", "104dp traffic-light touch target")
    require(home, "new LinearLayout.LayoutParams(dp(84), dp(84))", "84dp round lamps")
    require(home, "light.setBackground(oval(level.color))", "real colored traffic-light lamp")
    require(home, 'level == MainActivity.Level.GREEN ? "✓"', "green non-color status mark")
    require(home, 'level == MainActivity.Level.YELLOW ? "!"', "yellow non-color status mark")
    require(home, ': "SOS"', "red non-color status mark")
    require(home, "row.setContentDescription(title + \". \" + detail)", "TalkBack label")
    require(home, "View.LAYOUT_DIRECTION_RTL", "RTL layout")
    require(home, "Configuration.UI_MODE_NIGHT_MASK", "dark mode support")
    require(theme, '"visualStyle": "physical-housing-round-lamps"', "physical traffic-light theme contract")
    require(theme, '"lampDiameterDp": 84', "84dp theme lamp size")

    # Static red/blue SOS beacon (the requested 'checkalka'): visible, never flashing or animated.
    require(home, "private View buildStaticBeacon()", "static SOS beacon builder")
    require(home, "beaconDot(Color.rgb(197, 63, 63))", "beacon red lamp")
    require(home, "beaconDot(Color.rgb(52, 119, 182))", "beacon blue lamp")
    require(home, "ללא הבהוב וללא אנימציה", "beacon trauma-informed accessibility label")
    require(theme, '"style": "static-red-blue"', "static beacon theme style")
    require(theme, '"flashing": false', "beacon flashing disabled")
    require(theme, '"animated": false', "beacon animation disabled")

    # Trauma-informed motion contract: no auto pulse/flash/animation on emergency surface.
    for forbidden in ("ObjectAnimator", "ValueAnimator", "AnimationUtils", "setAlpha(", "postDelayed(() ->"):
        forbid(home, forbidden, "automatic emergency-surface animation")
    require(theme, '"noPulseOnRed": true', "theme no-pulse rule")
    require(theme, '"noAutoAnimation": true', "theme no-auto-animation rule")

    # Public-benefit / peer-support framing is visible without leaking unverified contacts.
    require(home, "מיועד לטובת כולם", "public-benefit label")
    require(home, "אנשים שמבינים / עזרת עמיתים", "peer-support lane")
    require(content, '"contactMode": "deployment-configurable"', "deployment-configurable access contact")

    print("FOCUSED HOME PASS: physical traffic-light, 84dp lamps, static beacon, RTL/dark/TalkBack, one secondary action")


if __name__ == "__main__":
    main()
