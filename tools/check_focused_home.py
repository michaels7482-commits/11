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

    # Large accessible traffic-light rows with actual colored lamps and non-color status marks.
    require(home, "row.setMinimumHeight(dp(96))", "96dp traffic-light touch target")
    require(home, "light.setBackground(oval(level.color))", "real colored traffic-light lamp")
    require(home, 'level == MainActivity.Level.GREEN ? "✓"', "green non-color status mark")
    require(home, 'level == MainActivity.Level.YELLOW ? "!"', "yellow non-color status mark")
    require(home, ': "SOS"', "red non-color status mark")
    require(home, "row.setContentDescription(title + \". \" + detail)", "TalkBack label")
    require(home, "View.LAYOUT_DIRECTION_RTL", "RTL layout")
    require(home, "Configuration.UI_MODE_NIGHT_MASK", "dark mode support")

    # Trauma-informed motion contract: no auto pulse/flash/animation on the emergency lamps.
    for forbidden in ("ObjectAnimator", "ValueAnimator", "AnimationUtils", "setAlpha(", "postDelayed(() ->"):
        forbid(home, forbidden, "automatic emergency-surface animation")
    require(theme, '"noPulseOnRed": true', "theme no-pulse rule")
    require(theme, '"noAutoAnimation": true', "theme no-auto-animation rule")

    # Public-benefit / peer-support framing is visible without leaking unverified contacts.
    require(home, "מיועד לטובת כולם", "public-benefit label")
    require(home, "אנשים שמבינים / עזרת עמיתים", "peer-support lane")
    require(content, '"contactMode": "deployment-configurable"', "deployment-configurable access contact")

    print("FOCUSED HOME PASS: traffic-light-first, 96dp, RTL/dark/TalkBack, one secondary action, no blocking/auto animation")


if __name__ == "__main__":
    main()
