#!/usr/bin/env python3
import datetime as dt
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]

OFFICIAL_HOSTS = {
    "natal": {"natal.org.il", "www.natal.org.il"},
    "one_soul": {"mod.gov.il", "www.mod.gov.il"},
    "eran": {"eran.org.il", "www.eran.org.il"},
}
EMERGENCY_HOSTS = {
    "מד״א": {"mdais.org", "www.mdais.org"},
    "משטרה": {"gov.il", "www.gov.il"},
}


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def fail(message: str) -> None:
    print(f"SUPPORT DIRECTORY VERIFICATION FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def verified_date(value: object, label: str) -> None:
    require(isinstance(value, str) and value, f"{label} verifiedAt missing")
    try:
        day = dt.date.fromisoformat(value)
    except ValueError:
        fail(f"{label} verifiedAt is not ISO date")
    require(day <= dt.date.today(), f"{label} verifiedAt is in the future")


def official_url(source: str, allowed_hosts: set[str], label: str) -> None:
    parsed = urlparse(source)
    require(parsed.scheme == "https", f"{label} official source is not HTTPS")
    host = (parsed.hostname or "").lower()
    require(host in allowed_hosts, f"{label} source host is not an allowlisted official domain: {host}")
    require(parsed.username is None and parsed.password is None, f"{label} official source contains URL credentials")


def main() -> None:
    cfg = json.loads(read("org-config/content-he.json"))
    app = read("app/src/main/java/app/lomehakim/pilot/AppConfig.java")
    web = read("web/app.js")

    verified = cfg.get("officialServices", [])
    pending = cfg.get("pendingOfficialServices", [])
    emergency = cfg.get("emergencyServices", [])

    require(verified, "officialServices must not be empty")
    for service in verified:
        sid = str(service.get("id", "")).strip()
        phone = str(service.get("phone", "")).strip()
        source = str(service.get("officialSource", "")).strip()
        require(sid and phone, "verified service is missing id/phone")
        require(sid in OFFICIAL_HOSTS, f"verified service {sid} has no canonical official-domain policy")
        require(service.get("verificationStatus") == "official-source", f"{sid} is not marked official-source")
        official_url(source, OFFICIAL_HOSTS[sid], sid)
        verified_date(service.get("verifiedAt"), sid)
        require(f'new OfficialService("{sid}"' in app, f"verified service {sid} was not injected into Android")
        require(f'"id":"{sid}"' in web or f"id:'{sid}'" in web, f"verified service {sid} was not injected into Web/PWA")

    for service in pending:
        sid = str(service.get("id", "")).strip()
        phone = str(service.get("phone", "")).strip()
        require(sid and phone, "pending service is missing id/phone")
        require(service.get("verificationStatus") != "official-source", f"pending service {sid} must not masquerade as verified")
        require(f'new OfficialService("{sid}"' not in app, f"pending service {sid} leaked into Android runtime")
        require(f'"id":"{sid}"' not in web and f"id:'{sid}'" not in web, f"pending service {sid} leaked into Web/PWA runtime")

    for service in emergency:
        name = str(service.get("name", "")).strip()
        source = str(service.get("officialSource", "")).strip()
        require(name in EMERGENCY_HOSTS, f"emergency service {name} has no canonical official-domain policy")
        require(service.get("verificationStatus") == "official-source", f"emergency service {name} is not official-source")
        official_url(source, EMERGENCY_HOSTS[name], name)
        verified_date(service.get("verifiedAt"), name)

    require(cfg.get("releaseNotes", {}).get("pendingServicesMustNotReachRuntime") is True,
            "release policy must fail closed on pending support services")

    print(f"SUPPORT DIRECTORY VERIFICATION PASS: verified={len(verified)} pending_quarantined={len(pending)} emergency={len(emergency)} official_domains=allowlisted")


if __name__ == "__main__":
    main()
