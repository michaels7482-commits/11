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
pending_by_id = {s["id"]: s for s in cfg.get("pendingOfficialServices", [])}

for key in ("green", "yellow", "red"):
    if not str(levels[key].get("homeAction", "")).strip():
        die(f"levels.{key}.homeAction is required for low-cognitive-load Home")

featured_ids = community.get("featuredPendingIds", [])
if not featured_ids:
    die("communitySupport.featuredPendingIds must include at least one peer-support service")
peer = pending_by_id.get(featured_ids[0])
if not peer:
    die(f"featured peer service {featured_ids[0]} missing from pendingOfficialServices")
peer_url = str(peer.get("verifiedLandingPage", "")).strip()
operator_source = str(peer.get("operatorSource", "")).strip()
if not peer_url.startswith("https://") or not operator_source.startswith("https://"):
    die("featured peer service requires verified HTTPS landing page and operator source")
if peer.get("verificationStatus") == "official-source":
    die("featured pending peer service must not masquerade as a fully verified phone service")

home = HOME.read_text(encoding="utf-8")

home = replace_once(
    home,
    r'private static final String PEER_SERVICE_URL = ".*?";',
    f'private static final String PEER_SERVICE_URL = {jstr(peer_url)};',
    "verified peer landing page",
)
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
    r'"🤝 .*?",',
    f'{jstr("🤝 " + community["title"])},',
    "peer-support menu item",
)

peer_message = (
    community["description"]
    + f"\n\n{peer['name']} הוא שירות עמיתים/חירום רגשי שמופעל בידי מתנדבים. דף השירות והמפעיל אומתו. "
      "מספר הטלפון שנמצא בפרסומים ציבוריים עדיין לא אומת ישירות מול המפעיל ולכן אינו מוצג כאן ואינו מחובר לחיוג."
      "\n\nפתיחת הלינק היא מעבר לשירות חיצוני עם תנאי פרטיות משלו; SOS אינו מעביר אליו אוטומטית אנשי קשר, מיקום או מידע אישי."
)
home = replace_once(
    home,
    r'\.setTitle\("אנשים שמבינים / עזרת עמיתים"\)\s*\.setMessage\(".*?"\)',
    f'.setTitle({jstr(community["title"])})\n                .setMessage({jstr(peer_message)})',
    "peer-support dialog",
    flags=re.S,
)
home = replace_once(
    home,
    r'\.setPositiveButton\("פתח הלום בולנס", \(d, w\) -> openExternal\(PEER_SERVICE_URL\)\)',
    f'.setPositiveButton({jstr("פתח " + peer["name"])}, (d, w) -> openExternal(PEER_SERVICE_URL))',
    "peer-support open button",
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
print("HOME CONFIG PASS: focused Home + verified peer landing page synced from org-config/content-he.json")
