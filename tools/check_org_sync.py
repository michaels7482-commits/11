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
home = read("app/src/main/java/app/lomehakim/pilot/HomeActivity.java")
app_config = read("app/src/main/java/app/lomehakim/pilot/AppConfig.java")
quick = read("app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java")
web_app = read("web/app.js")
web_index = read("web/index.html")
web_manifest = json.loads(read("web/manifest.webmanifest"))

product = cfg["product"]
levels = cfg["levels"]
access = cfg["accessAndDistribution"]
community = cfg["communitySupport"]

must("Android management product name", main, product["name"])
must("Android focused Home product name", home, product["name"])
must("Android management eyebrow", main, product["eyebrow"])
must("Android focused Home eyebrow", home, product["eyebrow"].split(" • ")[0])
must("Android focused Home subtitle", home, product["subtitle"])
must("Android home prompt", main, product["homePrompt"])
must("Android public-benefit label", home, access["publicBenefitLabel"])
must("Android peer-support title", home, community["title"])
must("Android peer-support description", home, community["description"])
must("Android distribution help", home, access["helpText"])
must("Android distribution contact type", home, "DISTRIBUTION_CONTACT_TYPE = " + json.dumps(str(access.get("contactType", "none")), ensure_ascii=False))
must("Android distribution contact label", home, "DISTRIBUTION_CONTACT_LABEL = " + json.dumps(str(access.get("contactLabel", "")), ensure_ascii=False))
must("Android distribution contact value", home, "DISTRIBUTION_CONTACT_VALUE = " + json.dumps(str(access.get("contactValue", "")), ensure_ascii=False))

must("Web product name", web_index, html.escape(product["name"], quote=True))
must("Web eyebrow", web_index, html.escape(product["eyebrow"], quote=True))
must("Web home prompt", web_index, html.escape(product["homePrompt"], quote=True))
if web_manifest.get("short_name") != product["name"]:
    raise SystemExit("ORG SYNC FAIL: PWA short_name diverged from organization product name")

for key in ("green", "yellow", "red"):
    level = levels[key]
    must(f"Android {key} title", main + home + quick, level["title"])
    must(f"Android {key} full detail", main, level["detail"])
    must(f"Android {key} short Home action", home, level["homeAction"])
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

pending_by_id = {s["id"]: s for s in cfg.get("pendingOfficialServices", [])}
featured_pending = community.get("featuredPendingIds", [])
for service_id in featured_pending:
    if service_id not in pending_by_id:
        raise SystemExit(f"ORG SYNC FAIL: featured pending peer service missing from pendingOfficialServices: {service_id}")
    must(f"Featured peer service name {service_id}", home, pending_by_id[service_id]["name"])

# Unverified contacts must never leak into runtime Home, even when the service name is featured.
for service in pending_by_id.values():
    if service.get("verificationStatus") != "official-source":
        phone = str(service.get("phone", ""))
        whatsapp = str(service.get("whatsapp", ""))
        if phone and phone in home:
            raise SystemExit(f"ORG SYNC FAIL: unverified phone leaked into Home runtime for {service['id']}")
        if whatsapp and whatsapp in home:
            raise SystemExit(f"ORG SYNC FAIL: unverified WhatsApp leaked into Home runtime for {service['id']}")

print("ORG SYNC PASS: focused Home + distribution contact + Android management + Web/PWA share approved content; pending peer contacts quarantined")
