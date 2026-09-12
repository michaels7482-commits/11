#!/usr/bin/env python3
from pathlib import Path
import html
import json

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def must(label: str, haystack: str, needle: str):
    if needle not in haystack:
        raise SystemExit(f"ORG SYNC FAIL: {label}: missing {needle!r}")


cfg = json.loads(read("org-config/content-he.json"))
main = read("app/src/main/java/app/lomehakim/pilot/MainActivity.java")
app_config = read("app/src/main/java/app/lomehakim/pilot/AppConfig.java")
quick = read("app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java")
web_app = read("web/app.js")
web_index = read("web/index.html")
web_manifest = json.loads(read("web/manifest.webmanifest"))

product = cfg["product"]
levels = cfg["levels"]

must("Android product name", main, product["name"])
must("Android eyebrow", main, product["eyebrow"])
must("Android home prompt", main, product["homePrompt"])
must("Web product name", web_index, html.escape(product["name"], quote=True))
must("Web eyebrow", web_index, html.escape(product["eyebrow"], quote=True))
must("Web home prompt", web_index, html.escape(product["homePrompt"], quote=True))
if web_manifest.get("short_name") != product["name"]:
    raise SystemExit("ORG SYNC FAIL: PWA short_name diverged from organization product name")

for key in ("green", "yellow", "red"):
    level = levels[key]
    must(f"Android {key} title", main + quick, level["title"])
    must(f"Android {key} detail", main, level["detail"])
    must(f"Android {key} message", app_config, level["message"])
    must(f"Web {key} title", web_index + web_app, html.escape(level["title"], quote=True))
    must(f"Web {key} detail", web_index, html.escape(level["detail"], quote=True))
    must(f"Web {key} message", web_app, level["message"])

must("Android one-press message", app_config, levels["red"]["oneTapMessage"])
must("Android coordination message", main, cfg["coordinationMessage"])
must("Web coordination message", web_app, cfg["coordinationMessage"])

for service in cfg["officialServices"]:
    for field in ("id", "name", "phone"):
        value = str(service[field])
        must(f"Android service {service['id']} {field}", app_config, value)
        must(f"Web service {service['id']} {field}", web_app, value)

for service in cfg["emergencyServices"]:
    must(f"Android emergency {service['name']}", main, service["name"])
    must(f"Android emergency {service['phone']}", main, service["phone"])

print("ORG SYNC PASS: one approved content source drives Android + Web/PWA")
