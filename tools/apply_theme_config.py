#!/usr/bin/env python3
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "org-config" / "theme-he.json"
MAIN = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "MainActivity.java"


def die(msg: str) -> None:
    raise SystemExit(f"theme-apply error: {msg}")


def rgb(hex_value: str) -> tuple[int, int, int]:
    value = hex_value.lstrip("#")
    if len(value) != 6:
        die(f"invalid color {hex_value}")
    return tuple(int(value[i:i+2], 16) for i in (0, 2, 4))


def color_expr(hex_value: str) -> str:
    r, g, b = rgb(hex_value)
    return f"Color.rgb({r}, {g}, {b})"


def replace_once(text: str, pattern: str, replacement: str, label: str, flags: int = 0) -> str:
    out, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        die(f"expected one {label} replacement, got {count}")
    return out


data = json.loads(THEME.read_text(encoding="utf-8"))
if data.get("themeId") != "calm-trauma-informed-v1":
    die("unexpected themeId")

palette = data["palette"]
traffic = data["trafficLight"]
if int(traffic.get("buttonMinHeightDp", 0)) < 96:
    die("approved theme requires >=96dp primary traffic controls")
if int(traffic.get("cornerRadiusDp", 0)) < 24:
    die("approved theme corner radius unexpectedly small")

main = MAIN.read_text(encoding="utf-8")

main = replace_once(
    main,
    r'GREEN\("🟢", "משהו מתחיל לעלות", Color\.rgb\([^\)]*\)\),',
    f'GREEN("🟢", "משהו מתחיל לעלות", {color_expr(palette["green"])}),',
    "green runtime color",
)
main = replace_once(
    main,
    r'YELLOW\("🟡", "קשה לי עכשיו", Color\.rgb\([^\)]*\)\),',
    f'YELLOW("🟡", "קשה לי עכשיו", {color_expr(palette["yellow"])}),',
    "yellow runtime color",
)
main = replace_once(
    main,
    r'RED\("🔴", "צריך עזרה עכשיו", Color\.rgb\([^\)]*\)\);',
    f'RED("🔴", "צריך עזרה עכשיו", {color_expr(palette["red"])});',
    "red runtime color",
)

configure = f'''    private void configureColors() {{
        // THEME_APPLIED: calm-trauma-informed-v1
        boolean dark = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        bgColor = dark ? {color_expr(palette["darkSurface"])} : {color_expr(palette["surface"])};
        cardColor = dark ? {color_expr(palette["darkSurfaceElevated"])} : {color_expr(palette["surfaceElevated"])};
        textColor = dark ? {color_expr(palette["darkTextPrimary"])} : {color_expr(palette["textPrimary"])};
        subTextColor = dark ? {color_expr(palette["darkTextSecondary"])} : {color_expr(palette["textSecondary"])};
        titleColor = dark ? {color_expr(palette["darkFocus"])} : {color_expr(palette["focus"])};
        housingColor = cardColor;
        getWindow().setStatusBarColor(dark ? {color_expr(palette["darkSurface"])} : {color_expr(palette["focus"])});
    }}'''
main = replace_once(main, r'    private void configureColors\(\) \{.*?\n    \}', configure, "configureColors", flags=re.S)

panel = f'''    private View trafficLightPanel() {{
        LinearLayout housing = new LinearLayout(this);
        housing.setOrientation(LinearLayout.VERTICAL);
        housing.setGravity(Gravity.CENTER);
        housing.setPadding(dp(12), dp(14), dp(12), dp(14));
        int outline = ((getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES) ? {color_expr(palette["darkOutline"])} : {color_expr(palette["outline"])};
        housing.setBackground(roundRect(housingColor, outline, 1, 34));
        housing.setElevation(dp(4));

        TextView beacon = text("✦  SOS  ✦", 12, {color_expr(palette["red"])}, Typeface.BOLD);
        beacon.setGravity(Gravity.CENTER);
        beacon.setContentDescription("חיווי SOS קבוע ללא הבהוב");
        beacon.setPadding(dp(14), dp(8), dp(14), dp(8));
        beacon.setBackground(roundRect(cardColor, outline, 1, 24));
        housing.addView(beacon, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        addHousingSpace(housing, 12);

        housing.addView(trafficCircle(Level.GREEN, "מתחיל לעלות"));
        addHousingSpace(housing, {int(traffic.get("gapDp", 14))});
        housing.addView(trafficCircle(Level.YELLOW, "קשה לי עכשיו"));
        addHousingSpace(housing, {int(traffic.get("gapDp", 14))});
        housing.addView(trafficCircle(Level.RED, "צריך עזרה עכשיו"));
        return housing;
    }}'''
main = replace_once(main, r'    private View trafficLightPanel\(\) \{.*?\n    \}', panel, "trafficLightPanel", flags=re.S)

card = f'''    private View trafficCircle(Level level, String shortLabel) {{
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.HORIZONTAL);
        card.setGravity(Gravity.CENTER_VERTICAL);
        card.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        card.setPadding(dp(18), dp(13), dp(18), dp(13));
        card.setMinimumHeight(dp({int(traffic.get("buttonMinHeightDp", 96))}));
        int labelColor = level == Level.YELLOW ? {color_expr(palette["yellowText"])} : Color.WHITE;
        card.setBackground(roundRect(level.color, Color.argb(58, 255, 255, 255), 1, {int(traffic.get("cornerRadiusDp", 28))}));
        card.setElevation(dp(3));
        card.setClickable(true);
        card.setFocusable(true);
        card.setContentDescription(level.title + ". " + detailFor(level) + ". " + countLabel(level));
        card.setOnClickListener(v -> handleLevel(level));

        TextView status = text(level.symbol, 28, labelColor, Typeface.BOLD);
        status.setGravity(Gravity.CENTER);
        status.setContentDescription(level.title);
        LinearLayout.LayoutParams statusLp = new LinearLayout.LayoutParams(dp(54), dp(54));
        statusLp.setMarginStart(dp(10));
        card.addView(status, statusLp);

        LinearLayout copy = new LinearLayout(this);
        copy.setOrientation(LinearLayout.VERTICAL);
        copy.setGravity(Gravity.CENTER_VERTICAL | Gravity.END);

        TextView title = text(level.title, 20, labelColor, Typeface.BOLD);
        title.setGravity(Gravity.END);
        copy.addView(title);

        TextView detail = text(detailFor(level), 13, labelColor, Typeface.NORMAL);
        detail.setGravity(Gravity.END);
        detail.setAlpha(0.92f);
        detail.setPadding(0, dp(2), 0, dp(2));
        copy.addView(detail);

        TextView count = text(config.personalDataLoadFailed() ? "המעגל הפרטי נעול זמנית" : countLabel(level), 12, labelColor, Typeface.BOLD);
        count.setGravity(Gravity.END);
        count.setAlpha(0.88f);
        copy.addView(count);

        card.addView(copy, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        return card;
    }}'''
main = replace_once(main, r'    private View trafficCircle\(Level level, String shortLabel\) \{.*?\n    \}', card, "trafficCircle", flags=re.S)

MAIN.write_text(main, encoding="utf-8")
print("THEME APPLY PASS: approved calm-trauma-informed-v1 wired into Android runtime")
