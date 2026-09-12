#!/usr/bin/env python3
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "org-config" / "content-he.json"
HOME = ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java"


def die(message: str) -> None:
    raise SystemExit(f"home-config error: {message}")


def jstr(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def replace_once(text: str, pattern: str, replacement: str, label: str, flags: int = 0) -> str:
    out, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        die(f"expected exactly one {label} replacement, found {count}")
    return out


cfg = json.loads(CFG.read_text(encoding="utf-8"))
product = cfg["product"]
levels = cfg["levels"]
access = cfg["accessAndDistribution"]
community = cfg["communitySupport"]

for key in ("green", "yellow", "red"):
    if not str(levels[key].get("homeAction", "")).strip():
        die(f"levels.{key}.homeAction is required for low-cognitive-load Home")

home = HOME.read_text(encoding="utf-8")

home = replace_once(
    home,
    r'TextView eyebrow = label\(".*?", 13, sub, Typeface\.BOLD\);',
    f'TextView eyebrow = label({jstr(product["eyebrow"].split(" • ")[0])}, 13, sub, Typeface.BOLD);',
    "home eyebrow",
)
home = replace_once(
    home,
    r'TextView title = label\(".*?", 34, accent, Typeface\.BOLD\);',
    f'TextView title = label({jstr(product["name"])}, 34, accent, Typeface.BOLD);',
    "home title",
)
home = replace_once(
    home,
    r'TextView subtitle = label\(".*?", 16, sub, Typeface\.NORMAL\);',
    f'TextView subtitle = label({jstr(product["subtitle"])}, 16, sub, Typeface.NORMAL);',
    "home subtitle",
)
for key, enum_name in (("green", "GREEN"), ("yellow", "YELLOW"), ("red", "RED")):
    level = levels[key]
    home = replace_once(
        home,
        rf'shell\.addView\(levelButton\(MainActivity\.Level\.{enum_name}, ".*?", ".*?"\)\);',
        f'shell.addView(levelButton(MainActivity.Level.{enum_name}, {jstr(level["title"])}, {jstr(level["homeAction"])}));',
        f"home {key} level",
    )

home = replace_once(
    home,
    r'TextView publicBenefit = label\(".*?", 12, sub, Typeface\.NORMAL\);',
    f'TextView publicBenefit = label({jstr(access["publicBenefitLabel"] + " • ללא פרסומות וללא מעקב")}, 12, sub, Typeface.NORMAL);',
    "public benefit label",
)
home = replace_once(
    home,
    r'(String\[] options = new String\[]\{\s*)"🤝 .*?",',
    rf'\g<1>{jstr("🤝 " + community["title"])},',
    "peer-support menu item",
    flags=re.S,
)

peer_message = (
    community["description"]
    + "\n\nהלומבולנס מסומן כעת כשירות עמיתים חשוב. פרטי הקשר שלו נמצאו בפרסומים ציבוריים אמינים, "
      "אבל עדיין לא אומתו ישירות מול הגוף המפעיל. עד האימות הישיר האפליקציה לא מחייגת ולא שולחת אליו אוטומטית."
)
home = replace_once(
    home,
    r'\.setTitle\("אנשים שמבינים / עזרת עמיתים"\)\s*\.setMessage\(".*?"\)',
    f'.setTitle({jstr(community["title"])})\n                .setMessage({jstr(peer_message)})',
    "peer-support dialog",
    flags=re.S,
)

access_message = (
    access["publicBenefitLabel"]
    + " — לכל מי שצריך דרך פשוטה לבקש קשר כשקשה לדבר. "
    + access["helpText"]
    + "\n\nהמטרה היא נגישות: כפתורים גדולים, עברית פשוטה, תמיכה בקורא מסך, ללא הבהוב, ללא פרסומות וללא מעקב."
    + "\n\nהאפליקציה אינה מחליפה שירות חירום או טיפול מקצועי."
)
home = replace_once(
    home,
    r'\.setTitle\("מידע ונגישות"\)\s*\.setMessage\(".*?"\)',
    f'.setTitle("מידע ונגישות")\n                .setMessage({jstr(access_message)})',
    "access dialog",
    flags=re.S,
)

HOME.write_text(home, encoding="utf-8")
print("HOME CONFIG PASS: focused Home synced from org-config/content-he.json")
