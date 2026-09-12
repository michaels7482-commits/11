#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "app/src/main/res/layout/widget_quick_help.xml"
PROVIDER = ROOT / "app/src/main/java/app/lomehakim/pilot/QuickHelpWidgetProvider.java"
BG = ROOT / "app/src/main/res/drawable/widget_sos_background.xml"
BUTTON = ROOT / "app/src/main/res/drawable/widget_sos_button.xml"
RED = ROOT / "app/src/main/res/drawable/widget_beacon_red.xml"
BLUE = ROOT / "app/src/main/res/drawable/widget_beacon_blue.xml"


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"WIDGET CONTRACT FAIL: missing {label}: {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        raise SystemExit(f"WIDGET CONTRACT FAIL: forbidden {label}: {needle}")


def main() -> None:
    for path in (LAYOUT, PROVIDER, BG, BUTTON, RED, BLUE):
        if not path.is_file():
            raise SystemExit(f"WIDGET CONTRACT FAIL: missing {path.relative_to(ROOT)}")

    layout = LAYOUT.read_text(encoding="utf-8")
    provider = PROVIDER.read_text(encoding="utf-8")
    background = BG.read_text(encoding="utf-8")
    button = BUTTON.read_text(encoding="utf-8")
    red = RED.read_text(encoding="utf-8")
    blue = BLUE.read_text(encoding="utf-8")

    require(layout, 'android:id="@+id/widget_root"', "full widget root id")
    require(layout, 'android:background="@drawable/widget_sos_background"', "dark traffic-light housing")
    require(layout, 'android:background="@drawable/widget_beacon_red"', "static red beacon dot")
    require(layout, 'android:background="@drawable/widget_beacon_blue"', "static blue beacon dot")
    require(layout, 'android:background="@drawable/widget_sos_button"', "single red SOS action surface")
    require(layout, 'android:contentDescription="@string/widget_sos_description"', "TalkBack description")

    require(provider, "new Intent(context, QuickHelpActivity.class)", "direct QuickHelp route")
    require(provider, "views.setOnClickPendingIntent(R.id.widget_root, pendingIntent)", "whole-widget click target")
    require(provider, "views.setOnClickPendingIntent(R.id.widget_help_button, pendingIntent)", "SOS-surface click target")

    require(background, "#22282D", "approved dark widget housing")
    require(button, "#C84C4C", "approved SOS red")
    require(red, "#C53F3F", "static beacon red")
    require(blue, "#3477B6", "static beacon blue")

    combined = layout + provider
    for animation_token in ("animation", "Animation", "ObjectAnimator", "ValueAnimator", "alpha"):
        forbid(combined, animation_token, "widget flashing/animation")

    print("WIDGET CONTRACT PASS: entire widget is one-press; physical dark housing + static red/blue beacon + red SOS surface")


if __name__ == "__main__":
    main()
