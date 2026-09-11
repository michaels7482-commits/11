#!/usr/bin/env python3
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "org-config" / "content-he.json"
APP_CONFIG = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "AppConfig.java"
MAIN = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "MainActivity.java"
QUICK = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "QuickHelpActivity.java"


def die(msg: str):
    raise SystemExit(f"org-config error: {msg}")


def jstr(value: str) -> str:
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


def regex_once(text: str, pattern: str, repl: str, label: str, flags=0) -> str:
    out, count = re.subn(pattern, repl, text, count=1, flags=flags)
    if count != 1:
        die(f"expected exactly one {label} replacement, found {count}")
    return out


cfg = json.loads(CFG.read_text(encoding="utf-8"))
if cfg.get("schemaVersion") != 1:
    die("schemaVersion must be 1")

product_name = need(cfg, "product.name")
eyebrow = need(cfg, "product.eyebrow")
subtitle = need(cfg, "product.subtitle")
home_prompt = need(cfg, "product.homePrompt")
home_hint = need(cfg, "product.homeHint")
levels = need(cfg, "levels")
for key in ("green", "yellow", "red"):
    for field in ("title", "detail", "message"):
        need(cfg, f"levels.{key}.{field}")
one_tap_message = need(cfg, "levels.red.oneTapMessage")
if "\n" in one_tap_message or "\r" in one_tap_message:
    die("levels.red.oneTapMessage must be a single line")
if len(one_tap_message) > 60:
    die("levels.red.oneTapMessage must stay <= 60 characters to preserve single-SMS reliability")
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

# AppConfig: user-editable message defaults, organization-controlled one-tap copy,
# and external support directory.
app = APP_CONFIG.read_text(encoding="utf-8")
app = regex_once(app, r'String greenMessage = ".*?";', f'String greenMessage = {jstr(levels["green"]["message"])};', "green message")
app = regex_once(app, r'String yellowMessage = ".*?";', f'String yellowMessage = {jstr(levels["yellow"]["message"])};', "yellow message")
app = regex_once(app, r'String redMessage = ".*?";', f'String redMessage = {jstr(levels["red"]["message"])};', "red message")
app = regex_once(app, r'String oneTapMessage = ".*?";', f'String oneTapMessage = {jstr(one_tap_message)};', "one-tap message")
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

# MainActivity: product copy and traffic-light wording.
main = MAIN.read_text(encoding="utf-8")
main = regex_once(main, r'private static final String PRODUCT_NAME = ".*?";', f'private static final String PRODUCT_NAME = {jstr(product_name)};', "product name")
main = regex_once(main, r'private static final String PRODUCT_SUBTITLE = ".*?";', f'private static final String PRODUCT_SUBTITLE = {jstr(subtitle)};', "subtitle")
main = regex_once(main, r'private static final String HOME_PROMPT = ".*?";', f'private static final String HOME_PROMPT = {jstr(home_prompt)};', "home prompt")
main = regex_once(main, r'private static final String HOME_HINT = ".*?";', f'private static final String HOME_HINT = {jstr(home_hint)};', "home hint")
main = regex_once(main, r'private static final String GREEN_DETAIL = ".*?";', f'private static final String GREEN_DETAIL = {jstr(levels["green"]["detail"])};', "green detail")
main = regex_once(main, r'private static final String YELLOW_DETAIL = ".*?";', f'private static final String YELLOW_DETAIL = {jstr(levels["yellow"]["detail"])};', "yellow detail")
main = regex_once(main, r'private static final String RED_DETAIL = ".*?";', f'private static final String RED_DETAIL = {jstr(levels["red"]["detail"])};', "red detail")
main = regex_once(main, r'GREEN\("🟢", ".*?",', f'GREEN("🟢", {jstr(levels["green"]["title"])},', "green title")
main = regex_once(main, r'YELLOW\("🟡", ".*?",', f'YELLOW("🟡", {jstr(levels["yellow"]["title"])},', "yellow title")
main = regex_once(main, r'RED\("🔴", ".*?",', f'RED("🔴", {jstr(levels["red"]["title"])},', "red title")
main = regex_once(main, r'TextView eyebrow = text\(".*?", 12, subTextColor, Typeface\.BOLD\);', f'TextView eyebrow = text({jstr(eyebrow)}, 12, subTextColor, Typeface.BOLD);', "eyebrow")
main = regex_once(main, r'    private String coordinationMessage\(\) \{\n\s*return ".*?";\n\s*\}', f'    private String coordinationMessage() {{\n        return {jstr(coordination)};\n    }}', "coordination message", flags=re.S)

first = emergency[0]
second = emergency[1]
main = regex_once(main, r'Button mda = primaryButton\(".*?", Level\.RED\.color\);', f'Button mda = primaryButton({jstr(first["name"] + " — " + first["phone"])}, Level.RED.color);', "emergency primary label")
main = regex_once(main, r'Button police = secondaryButton\(".*?"\);', f'Button police = secondaryButton({jstr(second["name"] + " — " + second["phone"]) });', "emergency secondary label")
main = regex_once(main, r'openDialer\("101"\)', f'openDialer({jstr(first["phone"])})', "emergency primary number")
main = regex_once(main, r'openDialer\("100"\)', f'openDialer({jstr(second["phone"])})', "emergency secondary number")
MAIN.write_text(main, encoding="utf-8")

# Quick red widget: wording only. Routing remains personal-only by design.
quick = QUICK.read_text(encoding="utf-8")
quick = quick.replace('"צריך עזרה עכשיו"', jstr(levels["red"]["title"]))
quick = quick.replace('"🔴 צריך עזרה עכשיו"', jstr("🔴 " + levels["red"]["title"]))
quick = quick.replace('"🔴 צריך עזרה עכשיו\\n"', jstr("🔴 " + levels["red"]["title"] + "\n"))
QUICK.write_text(quick, encoding="utf-8")

print("Organization content applied successfully")
print(f"Product: {product_name}")
print(f"Official services: {len(services)}")
print(f"Emergency services: {len(emergency)}")
print(f"One-tap SOS copy length: {len(one_tap_message)}")
