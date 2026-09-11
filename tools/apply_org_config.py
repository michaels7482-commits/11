#!/usr/bin/env python3
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "org-config" / "content-he.json"
APP_CONFIG = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "AppConfig.java"
MAIN = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "MainActivity.java"
QUICK = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "QuickHelpActivity.java"


def die(msg: str):
    raise SystemExit(f"org-config error: {msg}")


def jstr(value: str) -> str:
    # JSON string syntax is compatible with Java for the content we allow here.
    return json.dumps(str(value), ensure_ascii=False)


def need(obj, path):
    cur = obj
    for part in path.split('.'):
        if not isinstance(cur, dict) or part not in cur:
            die(f"missing {path}")
        cur = cur[part]
    if isinstance(cur, str) and not cur.strip():
        die(f"empty {path}")
    return cur


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        die(f"expected exactly one {label} replacement, found {count}")
    return text.replace(old, new, 1)


def regex_once(text: str, pattern: str, repl: str, label: str, flags=0) -> str:
    out, count = re.subn(pattern, repl, text, count=1, flags=flags)
    if count != 1:
        die(f"expected exactly one {label} regex replacement, found {count}")
    return out


cfg = json.loads(CFG.read_text(encoding="utf-8"))
if cfg.get("schemaVersion") != 1:
    die("schemaVersion must be 1")

product_name = need(cfg, "product.name")
subtitle = need(cfg, "product.subtitle")
home_prompt = need(cfg, "product.homePrompt")
home_hint = need(cfg, "product.homeHint")
levels = need(cfg, "levels")
for key in ("green", "yellow", "red"):
    for field in ("title", "detail", "message"):
        need(cfg, f"levels.{key}.{field}")
coordination = need(cfg, "coordinationMessage")
services = need(cfg, "officialServices")
emergency = need(cfg, "emergencyServices")

if not isinstance(services, list) or not services:
    die("officialServices must be a non-empty list")
ids = set()
for s in services:
    for k in ("id", "name", "phone", "note"):
        if not str(s.get(k, "")).strip():
            die(f"official service missing {k}")
    if s["id"] in ids:
        die(f"duplicate official service id {s['id']}")
    ids.add(s["id"])
if not isinstance(emergency, list) or len(emergency) < 2:
    die("emergencyServices must contain at least two entries")
for s in emergency:
    if not str(s.get("name", "")).strip() or not str(s.get("phone", "")).strip():
        die("each emergency service needs name and phone")

# --- AppConfig: defaults and official directory ---
app = APP_CONFIG.read_text(encoding="utf-8")
app = regex_once(app, r'String greenMessage = ".*?";', f'String greenMessage = {jstr(levels["green"]["message"])};', "green message")
app = regex_once(app, r'String yellowMessage = ".*?";', f'String yellowMessage = {jstr(levels["yellow"]["message"])};', "yellow message")
app = regex_once(app, r'String redMessage = ".*?";', f'String redMessage = {jstr(levels["red"]["message"])};', "red message")
service_lines = []
for s in services:
    service_lines.append(
        "        services.add(new OfficialService(" + ", ".join([
            jstr(s["id"]), jstr(s["name"]), jstr(s["phone"]), jstr(s.get("whatsapp", "")), jstr(s.get("note", "")), "true"
        ]) + "));"
    )
new_method = "    private void addOfficialDefaults() {\n" + "\n".join(service_lines) + "\n    }"
app = regex_once(app, r'    private void addOfficialDefaults\(\) \{.*?\n    \}', new_method, "official services", flags=re.S)
APP_CONFIG.write_text(app, encoding="utf-8")

# --- Main screen / level copy / coordination / emergency labels ---
main = MAIN.read_text(encoding="utf-8")
main = regex_once(main, r'GREEN\("🟢", ".*?",', f'GREEN("🟢", {jstr(levels["green"]["title"])},', "green title")
main = regex_once(main, r'YELLOW\("🟡", ".*?",', f'YELLOW("🟡", {jstr(levels["yellow"]["title"])},', "yellow title")
main = regex_once(main, r'RED\("🔴", ".*?",', f'RED("🔴", {jstr(levels["red"]["title"])},', "red title")
main = regex_once(main, r'TextView title = text\(".*?", 34, titleColor, Typeface\.BOLD\);', f'TextView title = text({jstr(product_name)}, 34, titleColor, Typeface.BOLD);', "product name")
main = regex_once(main, r'TextView subtitle = text\(".*?", 16, subTextColor, Typeface\.NORMAL\);', f'TextView subtitle = text({jstr(subtitle)}, 16, subTextColor, Typeface.NORMAL);', "subtitle")
main = regex_once(main, r'root\.addView\(infoCard\(".*?",\n\s*".*?"\)\);', f'root.addView(infoCard({jstr(home_prompt)},\n                {jstr(home_hint + " שום הודעה או שיחה לא יוצאת בלי פעולה שלך.")}));', "home card", flags=re.S)
main = regex_once(main, r'root\.addView\(levelButton\(Level\.GREEN, ".*?"\)\);', f'root.addView(levelButton(Level.GREEN, {jstr(levels["green"]["detail"])}));', "green detail")
main = regex_once(main, r'root\.addView\(levelButton\(Level\.YELLOW, ".*?"\)\);', f'root.addView(levelButton(Level.YELLOW, {jstr(levels["yellow"]["detail"])}));', "yellow detail")
main = regex_once(main, r'root\.addView\(levelButton\(Level\.RED, ".*?"\)\);', f'root.addView(levelButton(Level.RED, {jstr(levels["red"]["detail"])}));', "red detail")
main = regex_once(main, r'    private String coordinationMessage\(\) \{\n\s*return ".*?";\n\s*\}', f'    private String coordinationMessage() {{\n        return {jstr(coordination)};\n    }}', "coordination message", flags=re.S)

# Emergency screen is intentionally always separate from the personal circle.
first = emergency[0]
second = emergency[1]
main = regex_once(main, r'Button mda = primaryButton\(".*?", Level\.RED\.color\);', f'Button mda = primaryButton({jstr(first["name"] + " — " + first["phone"])}, Level.RED.color);', "emergency primary label")
main = regex_once(main, r'Button police = secondaryButton\(".*?"\);', f'Button police = secondaryButton({jstr(second["name"] + " — " + second["phone"]) });', "emergency secondary label")
main = regex_once(main, r'openDialer\("101"\)', f'openDialer({jstr(first["phone"])})', "emergency primary number")
main = regex_once(main, r'openDialer\("100"\)', f'openDialer({jstr(second["phone"])})', "emergency secondary number")
MAIN.write_text(main, encoding="utf-8")

# --- Quick SOS screen uses the organization-selected red wording ---
quick = QUICK.read_text(encoding="utf-8")
quick = quick.replace('"צריך עזרה עכשיו"', jstr(levels["red"]["title"]))
quick = quick.replace('"🔴 צריך עזרה עכשיו\\n"', jstr("🔴 " + levels["red"]["title"] + "\n"))
QUICK.write_text(quick, encoding="utf-8")

print("Organization content applied successfully")
print(f"Product: {product_name}")
print(f"Official services: {len(services)}")
print(f"Emergency services: {len(emergency)}")
