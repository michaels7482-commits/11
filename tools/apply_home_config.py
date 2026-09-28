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
    out, count = re.subn(pattern, lambda _m: replacement, text, count=1, flags=flags)
    if count != 1:
        die(f"expected exactly one {label} replacement, found {count}")
    return out


cfg = json.loads(CFG.read_text(encoding="utf-8"))
product = cfg["product"]
levels = cfg["levels"]
reassurance = str(product.get("reassurance", "")).strip()
if not reassurance:
    die("product.reassurance is required for focused Home")
access = cfg["accessAndDistribution"]
community = cfg["communitySupport"]
pending_by_id = {s["id"]: s for s in cfg.get("pendingOfficialServices", [])}

for key in ("green", "yellow", "red"):
    if not str(levels[key].get("homeAction", "")).strip():
        die(f"levels.{key}.homeAction is required for low-cognitive-load Home")

contact_type = str(access.get("contactType", "none")).strip().lower()
contact_label = str(access.get("contactLabel", "")).strip()
contact_value = str(access.get("contactValue", "")).strip()
allowed_contact_types = {"none", "phone", "whatsapp", "email", "url"}
if access.get("contactMode") != "deployment-configurable":
    die("accessAndDistribution.contactMode must remain deployment-configurable")
if contact_type not in allowed_contact_types:
    die(f"unsupported accessAndDistribution.contactType: {contact_type}")
if not contact_label:
    die("accessAndDistribution.contactLabel is required")
if contact_type == "none" and contact_value:
    die("contactValue must be empty when contactType is none")
if contact_type != "none" and not contact_value:
    die("contactValue is required when a distribution contactType is enabled")
if contact_type == "url" and not contact_value.startswith("https://"):
    die("distribution URL must use https://")
if contact_type == "email" and "@" not in contact_value:
    die("distribution email is invalid")
if contact_type in {"phone", "whatsapp"} and len(re.sub(r"[^0-9]", "", contact_value)) < 7:
    die("distribution phone/WhatsApp value is too short")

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

home = replace_once(home, r'private static final String PEER_SERVICE_URL = ".*?";', f'private static final String PEER_SERVICE_URL = {jstr(peer_url)};', "verified peer landing page")
home = replace_once(home, r'private static final String DISTRIBUTION_CONTACT_TYPE = ".*?";', f'private static final String DISTRIBUTION_CONTACT_TYPE = {jstr(contact_type)};', "distribution contact type")
home = replace_once(home, r'private static final String DISTRIBUTION_CONTACT_LABEL = ".*?";', f'private static final String DISTRIBUTION_CONTACT_LABEL = {jstr(contact_label)};', "distribution contact label")
home = replace_once(home, r'private static final String DISTRIBUTION_CONTACT_VALUE = ".*?";', f'private static final String DISTRIBUTION_CONTACT_VALUE = {jstr(contact_value)};', "distribution contact value")
home = replace_once(home, r'TextView eyebrow = label\(".*?", largeText \? 11 : 14, sub, Typeface\.BOLD\);', f'TextView eyebrow = label({jstr(product["name"])}, largeText ? 11 : 14, sub, Typeface.BOLD);', "home product name")
home = replace_once(home, r'TextView title = label\(".*?", largeText \? 22 : 34, accent, Typeface\.BOLD\);', f'TextView title = label({jstr(reassurance)}, largeText ? 22 : 34, accent, Typeface.BOLD);', "home reassurance")
home = replace_once(home, r'TextView subtitle = label\(".*?", largeText \? 12 : 16, sub, Typeface\.NORMAL\);', f'TextView subtitle = label({jstr(product["subtitle"])}, largeText ? 12 : 16, sub, Typeface.NORMAL);', "home subtitle")
for key, enum_name in (("green", "GREEN"), ("yellow", "YELLOW"), ("red", "RED")):
    level = levels[key]
    home = replace_once(home, rf'shell\.addView\(levelButton\(MainActivity\.Level\.{enum_name}, ".*?", ".*?"\)\);', f'shell.addView(levelButton(MainActivity.Level.{enum_name}, {jstr(level["title"])}, {jstr(level["homeAction"])}));', f"home {key} level")

home = replace_once(home, r'TextView publicBenefit = label\(".*?", 12, sub, Typeface\.NORMAL\);', f'TextView publicBenefit = label({jstr(access["publicBenefitLabel"] + " • ללא פרסומות וללא מעקב")}, 12, sub, Typeface.NORMAL);', "public benefit label")
home = replace_once(home, r'"🤝 .*?",', f'{jstr("🤝 " + community["title"])},', "peer-support menu item")
home = replace_once(home, r'"♿ .*?"\n        \};', f'{jstr("♿ " + access["helpLabel"])}\n        }};', "access/help menu item")

peer_message = (
    community["description"]
    + f"\n\n{peer['name']} הוא שירות עמיתים/חירום רגשי שמופעל בידי מתנדבים. דף השירות והמפעיל אומתו. "
      "מספר הטלפון שנמצא בפרסומים ציבוריים עדיין לא אומת ישירות מול המפעיל ולכן אינו מוצג כאן ואינו מחובר לחיוג."
      "\n\nפתיחת הלינק היא מעבר לשירות חיצוני עם תנאי פרטיות משלו; SOS אינו מעביר אליו אוטומטית אנשי קשר, מיקום או מידע אישי."
)
home = replace_once(home, r'\.setTitle\("אנשים שמבינים / עזרת עמיתים"\)\s*\.setMessage\(".*?"\)', f'.setTitle({jstr(community["title"])})\n                .setMessage({jstr(peer_message)})', "peer-support dialog", flags=re.S)
# The external landing-page button label stays reviewed Java copy. The pending
# service name is not allowed to silently rewrite a user-facing action label.

access_message = (
    "האפליקציה מיועדת לטובת כולם — לכל מי שצריך דרך פשוטה לבקש קשר כשקשה לדבר. "
    + access["helpText"]
    + "\n\nהמטרה היא נגישות: כפתורים גדולים, עברית פשוטה, תמיכה בקורא מסך, ללא הבהוב, ללא פרסומות וללא מעקב."
    + "\n\nהאפליקציה אינה מחליפה שירות חירום או טיפול מקצועי."
)
home = replace_once(home, r'\.setTitle\("מידע ונגישות"\)\s*\.setMessage\(".*?"\)', f'.setTitle("מידע ונגישות")\n                .setMessage({jstr(access_message)})', "access dialog", flags=re.S)

HOME.write_text(home, encoding="utf-8")
print(f"HOME CONFIG PASS: focused Home + peer support + distribution contact ({contact_type}) synced from content-he.json")
