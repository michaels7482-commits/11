#!/usr/bin/env python3
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "org-config/theme-he.json"
HOME = ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java"
MAIN = ROOT / "app/src/main/java/app/lomehakim/pilot/MainActivity.java"


def die(message: str) -> None:
    raise SystemExit(f"theme-apply error: {message}")


def rgb(hex_value: str) -> str:
    value = str(hex_value).strip()
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        die(f"invalid color {value!r}")
    return f"Color.rgb({int(value[1:3],16)}, {int(value[3:5],16)}, {int(value[5:7],16)})"


def replace_once(text: str, pattern: str, replacement: str, label: str, flags: int = 0) -> str:
    out, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        die(f"expected exactly one {label} replacement, found {count}")
    return out


def replace_exact(text: str, pattern: str, replacement: str, expected: int, label: str) -> str:
    out, count = re.subn(pattern, replacement, text)
    if count != expected:
        die(f"expected exactly {expected} {label} replacements, found {count}")
    return out


data = json.loads(THEME.read_text(encoding="utf-8"))
palette = data["palette"]
traffic = data["trafficLight"]
beacon = data["sosBeacon"]

if traffic.get("visualStyle") != "physical-housing-round-lamps":
    die("trafficLight.visualStyle must remain physical-housing-round-lamps")
if beacon.get("flashing") is not False or beacon.get("animated") is not False:
    die("SOS beacon must remain static/non-flashing")

lamp_dp = int(traffic["lampDiameterDp"])
button_dp = int(traffic["buttonMinHeightDp"])
corner_dp = int(traffic["cornerRadiusDp"])
gap_dp = int(traffic["gapDp"])
if lamp_dp < 80 or button_dp < 96:
    die("managed theme may not reduce primary SOS touch/lamp sizes below safety minimums")
if gap_dp < 8 or gap_dp > 32:
    die("traffic-light gap must stay between 8dp and 32dp")

# Focused Home
home = HOME.read_text(encoding="utf-8")
home = replace_once(home, r'bg = dark \? Color\.rgb\([^;]+;', f'bg = dark ? {rgb(palette["darkSurface"])} : {rgb(palette["surface"])};', "Home background")
home = replace_once(home, r'text = dark \? Color\.rgb\([^;]+;', f'text = dark ? {rgb(palette["darkTextPrimary"])} : {rgb(palette["textPrimary"])};', "Home primary text")
home = replace_once(home, r'sub = dark \? Color\.rgb\([^;]+;', f'sub = dark ? {rgb(palette["darkTextSecondary"])} : {rgb(palette["textSecondary"])};', "Home secondary text")
home = replace_once(home, r'housing = dark \? Color\.rgb\([^;]+;', f'housing = dark ? {rgb(palette["darkSurfaceElevated"])} : {rgb(palette["trafficHousing"])};', "Home traffic housing")
home = replace_once(home, r'accent = dark \? Color\.rgb\([^;]+;', f'accent = dark ? {rgb(palette["darkFocus"])} : {rgb(palette["focus"])};', "Home accent")
home = replace_once(home, r'getWindow\(\)\.setStatusBarColor\(dark \? Color\.rgb\([^;]+;', f'getWindow().setStatusBarColor(dark ? {rgb(palette["darkSurface"])} : {rgb(palette["focus"])});', "Home status bar")
home = replace_once(home, r'shell\.setBackground\(roundRect\(housing, Color\.argb\(55, 255, 255, 255\), 1, \d+\)\);', f'shell.setBackground(roundRect(housing, Color.argb(55, 255, 255, 255), 1, {corner_dp}));', "Home housing radius")
home = replace_once(home, r'TextView red = beaconDot\(Color\.rgb\(\d+,\s*\d+,\s*\d+\)\);', f'TextView red = beaconDot({rgb(palette["beaconRed"])});', "beacon red")
home = replace_once(home, r'TextView blue = beaconDot\(Color\.rgb\(\d+,\s*\d+,\s*\d+\)\);', f'TextView blue = beaconDot({rgb(palette["beaconBlue"])});', "beacon blue")
home = replace_once(home, r'row\.setMinimumHeight\(dp\(\d+\)\);', f'row.setMinimumHeight(dp({button_dp}));', "Home row height")
home = replace_once(home, r'new LinearLayout\.LayoutParams\(dp\(\d+\), dp\(\d+\)\);\n        lightLp\.gravity', f'new LinearLayout.LayoutParams(dp({lamp_dp}), dp({lamp_dp}));\n        lightLp.gravity', "Home lamp size")
home = replace_exact(home, r'shell\.addView\(space\(\d+\)\);', f'shell.addView(space({gap_dp}));', 3, "traffic-light gap")
HOME.write_text(home, encoding="utf-8")

# Management/setup screen uses the same semantic traffic-light palette.
main = MAIN.read_text(encoding="utf-8")
for enum_name, key in (("GREEN", "green"), ("YELLOW", "yellow"), ("RED", "red")):
    main = replace_once(
        main,
        rf'{enum_name}\(("[^\n]+?",\s*"[^\n]+?",\s*)Color\.rgb\(\d+,\s*\d+,\s*\d+\)\)',
        rf'{enum_name}(\1{rgb(palette[key])})',
        f"MainActivity {key} semantic color",
    )
main = replace_once(main, r'bgColor = dark \? Color\.rgb\([^;]+;', f'bgColor = dark ? {rgb(palette["darkSurface"])} : {rgb(palette["surface"])};', "Main background")
main = replace_once(main, r'cardColor = dark \? (?:Color\.rgb\([^;]+|Color\.WHITE);', f'cardColor = dark ? {rgb(palette["darkSurfaceElevated"])} : {rgb(palette["surfaceElevated"])};', "Main cards")
main = replace_once(main, r'textColor = dark \? Color\.rgb\([^;]+;', f'textColor = dark ? {rgb(palette["darkTextPrimary"])} : {rgb(palette["textPrimary"])};', "Main primary text")
main = replace_once(main, r'subTextColor = dark \? Color\.rgb\([^;]+;', f'subTextColor = dark ? {rgb(palette["darkTextSecondary"])} : {rgb(palette["textSecondary"])};', "Main secondary text")
main = replace_once(main, r'titleColor = dark \? Color\.rgb\([^;]+;', f'titleColor = dark ? {rgb(palette["darkFocus"])} : {rgb(palette["focus"])};', "Main title")
main = replace_once(main, r'housingColor = dark \? Color\.rgb\([^;]+;', f'housingColor = dark ? {rgb(palette["darkSurfaceElevated"])} : {rgb(palette["trafficHousing"])};', "Main housing")
main = replace_once(main, r'getWindow\(\)\.setStatusBarColor\(dark \? Color\.rgb\([^;]+;', f'getWindow().setStatusBarColor(dark ? {rgb(palette["darkSurface"])} : {rgb(palette["focus"])});', "Main status bar")
MAIN.write_text(main, encoding="utf-8")

print(f"THEME APPLY PASS: Android Home/Main synced; lamp={lamp_dp}dp, touch={button_dp}dp, gap={gap_dp}dp, beacon=static-red-blue")
