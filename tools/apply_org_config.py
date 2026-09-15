#!/usr/bin/env python3
from pathlib import Path
import html
import json
import re

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "org-config" / "content-he.json"
APP_CONFIG = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "AppConfig.java"
MAIN = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "MainActivity.java"
QUICK = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "QuickHelpActivity.java"
WEB_APP = ROOT / "web" / "app.js"
WEB_INDEX = ROOT / "web" / "index.html"
WEB_MANIFEST = ROOT / "web" / "manifest.webmanifest"


def die(msg: str):
    raise SystemExit(f"org-config error: {msg}")


def jstr(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def hstr(value: str) -> str:
    return html.escape(str(value), quote=True)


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
pending_services = cfg.get("pendingOfficialServices", [])

if not isinstance(services, list) or not services:
    die("officialServices must be a non-empty list")
ids = set()
for s in services:
    for k in ("id", "name", "phone", "note", "verificationStatus", "verifiedAt", "officialSource"):
        if not str(s.get(k, "")).strip():
            die(f"official service missing {k}")
    if s["id"] in ids:
        die(f"duplicate official service id {s['id']}")
    ids.add(s["id"])
    if s.get("verificationStatus") != "official-source":
        die(f"official service {s['id']} is not verified from an official source")
    if not str(s.get("officialSource", "")).startswith("https://"):
        die(f"official service {s['id']} must have an https officialSource")

if not isinstance(pending_services, list):
    die("pendingOfficialServices must be a list")
for s in pending_services:
    if not str(s.get("id", "")).strip() or not str(s.get("phone", "")).strip():
        die("pending official service must include id and phone")
    if s.get("id") in ids:
        die(f"pending service {s['id']} must not also exist in officialServices")

if not isinstance(emergency, list) or len(emergency) < 2:
    die("emergencyServices must contain at least two entries")
for s in emergency:
    for k in ("name", "phone", "verificationStatus", "verifiedAt", "officialSource"):
        if not str(s.get(k, "")).strip():
            die(f"emergency service missing {k}")
    if s.get("verificationStatus") != "official-source":
        die(f"emergency service {s['name']} is not verified from an official source")
    if not str(s.get("officialSource", "")).startswith("https://"):
        die(f"emergency service {s['name']} must have an https officialSource")

# AppConfig: user-editable message defaults, organization-controlled one-tap copy,
# and external support directory.
app = APP_CONFIG.read_text(encoding="utf-8")
app = regex_once(app, r'String greenMessage = ".*?";', f'String greenMessage = {jstr(levels["green"]["message"])};', "green message")
app = regex_once(app, r'String yellowMessage = ".*?";', f'String yellowMessage = {jstr(levels["yellow"]["message"])};', "yellow message")
app = regex_once(app, r'String redMessage = ".*?";', f'String redMessage = {jstr(levels["red"]["message"])};', "red message")
app = regex_once(app, r'String oneTapMessage = ".*?";', f'String oneTapMessage = {jstr(one_tap_message)};', "one-tap message")
service_lines = []
for s in services:
    enabled = "true" if s.get("enabledByDefault", False) else "false"
    service_lines.append(
        "        services.add(new OfficialService(" + ", ".join([
            jstr(s["id"]), jstr(s["name"]), jstr(s["phone"]), jstr(s.get("whatsapp", "")), jstr(s.get("note", "")), enabled
        ]) + "));"
    )
new_method = "    private void addOfficialDefaults() {\n" + "\n".join(service_lines) + "\n    }"
app = regex_once(app, r'    private void addOfficialDefaults\(\) \{.*?\n    \}', new_method, "official services", flags=re.S)
APP_CONFIG.write_text(app, encoding="utf-8")

# MainActivity: product copy and traffic-light wording only. Layout semantics belong
# to reviewed Java source changes, not to an organization-content generator.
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
main = regex_once(main, r'Button police = secondaryButton\(".*?"\);', f'Button police = secondaryButton({jstr(second["name"] + " — " + second["phone"])}, Level.RED.color);' if False else f'Button police = secondaryButton({jstr(second["name"] + " — " + second["phone"])});', "emergency secondary label")
main = regex_once(main, r'mda\.setOnClickListener\(v -> \{ d\.dismiss\(\); openDialer\(".*?"\); \}\);', f'mda.setOnClickListener(v -> {{ d.dismiss(); openDialer({jstr(first["phone"])}); }});', "emergency primary number")
main = regex_once(main, r'police\.setOnClickListener\(v -> \{ d\.dismiss\(\); openDialer\(".*?"\); \}\);', f'police.setOnClickListener(v -> {{ d.dismiss(); openDialer({jstr(second["phone"])}); }});', "emergency secondary number")
MAIN.write_text(main, encoding="utf-8")

# Quick red widget: wording only. Routing remains personal-only by design.
quick = QUICK.read_text(encoding="utf-8")
quick = quick.replace('"צריך עזרה עכשיו"', jstr(levels["red"]["title"]))
quick = quick.replace('"🔴 צריך עזרה עכשיו"', jstr("🔴 " + levels["red"]["title"]))
quick = quick.replace('"🔴 צריך עזרה עכשיו\\n"', jstr("🔴 " + levels["red"]["title"] + "\n"))
QUICK.write_text(quick, encoding="utf-8")

# Web companion: the same approved organization content must drive the PWA so an authorized
# editor does not have to keep a second, easily-diverging copy of sensitive wording/numbers.
web = WEB_APP.read_text(encoding="utf-8")
web_services = []
for s in services:
    web_services.append({
        "id": s["id"],
        "name": s["name"],
        "phone": s["phone"],
        "whatsapp": s.get("whatsapp", ""),
        "note": s.get("note", ""),
    })
web = regex_once(
    web,
    r'const OFFICIAL = \[.*?\];',
    "const OFFICIAL = " + json.dumps(web_services, ensure_ascii=False, separators=(",", ":")) + ";",
    "web official services",
    flags=re.S,
)
web_defaults = {s["id"]: bool(s.get("enabledByDefault", False)) for s in services}
web = regex_once(
    web,
    r'officialEnabled:\{.*?\},',
    "officialEnabled:" + json.dumps(web_defaults, ensure_ascii=False, separators=(",", ":")) + ",",
    "web official defaults",
)
for key in ("green", "yellow", "red"):
    web = regex_once(
        web,
        rf'{key}:(?:\'[^\n]*\'|"[^\n]*")',
        key + ":" + jstr(levels[key]["message"]),
        f"web {key} message",
    )
web = regex_once(
    web,
    r'function coordinationMessage\(\)\{return (?:\'[^\n]*\'|"[^\n]*");\}',
    "function coordinationMessage(){return " + jstr(coordination) + ";}",
    "web coordination message",
)
web = regex_once(
    web,
    r"function levelMeta\(level\)\{return \{.*?\}\[level\];\}",
    "function levelMeta(level){return {green:{symbol:'🟢',title:" + jstr(levels["green"]["title"]) + "},yellow:{symbol:'🟡',title:" + jstr(levels["yellow"]["title"]) + "},red:{symbol:'🔴',title:" + jstr(levels["red"]["title"]) + "}}[level];}",
    "web level titles",
)
WEB_APP.write_text(web, encoding="utf-8")

index = WEB_INDEX.read_text(encoding="utf-8")
index = regex_once(index, r'<meta name="apple-mobile-web-app-title" content=".*?">', f'<meta name="apple-mobile-web-app-title" content="{hstr(product_name)}">', "web app title meta")
index = regex_once(index, r'<title>.*?</title>', f'<title>{hstr(product_name)}</title>', "web title")
index = regex_once(index, r'<div class="eyebrow">.*?</div>', f'<div class="eyebrow">{hstr(eyebrow)}</div>', "web eyebrow")
index = regex_once(index, r'<h1>.*?</h1>', f'<h1>{hstr(product_name)}</h1>', "web h1")
index = regex_once(index, r'(<section class="card intro">\s*<h2>).*?(</h2>)', rf'\g<1>{hstr(home_prompt)}\g<2>', "web home prompt", flags=re.S)
for key, symbol in (("green", "🟢"), ("yellow", "🟡"), ("red", "🔴")):
    pattern = rf'(<button class="level {key}" data-level="{key}"><span aria-hidden="true">{symbol}</span><span><b>).*?(</b><small>).*?(</small></span></button>)'
    replacement = rf'\g<1>{hstr(levels[key]["title"])}\g<2>{hstr(levels[key]["detail"])}\g<3>'
    index = regex_once(index, pattern, replacement, f"web {key} level", flags=re.S)
WEB_INDEX.write_text(index, encoding="utf-8")

manifest_text = WEB_MANIFEST.read_text(encoding="utf-8")
manifest_text = regex_once(manifest_text, r'("name"\s*:\s*)".*?"', lambda m: m.group(1) + jstr(product_name + " — לחצן תמיכה"), "web manifest name")
manifest_text = regex_once(manifest_text, r'("short_name"\s*:\s*)".*?"', lambda m: m.group(1) + jstr(product_name), "web manifest short_name")
WEB_MANIFEST.write_text(manifest_text, encoding="utf-8")

print("Organization content applied successfully")
print(f"Product: {product_name}")
print(f"Verified official services: {len(services)}")
print(f"Pending services quarantined: {len(pending_services)}")
print(f"Emergency services: {len(emergency)}")
print(f"One-tap SOS copy length: {len(one_tap_message)}")
print("Targets: Android + Web/PWA")
