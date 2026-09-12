#!/usr/bin/env python3
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def fail(message: str) -> None:
    print(f"SUPPORT DIRECTORY VERIFICATION FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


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
        require(service.get("verificationStatus") == "official-source",
                f"{sid} is not marked official-source")
        require(source.startswith("https://"), f"{sid} has no HTTPS official source")
        require(f'new OfficialService("{sid}"' in app,
                f"verified service {sid} was not injected into Android")
        require(f'"id":"{sid}"' in web or f"id:'{sid}'" in web,
                f"verified service {sid} was not injected into Web/PWA")

    for service in pending:
        sid = str(service.get("id", "")).strip()
        phone = str(service.get("phone", "")).strip()
        require(sid and phone, "pending service is missing id/phone")
        require(service.get("verificationStatus") != "official-source",
                f"pending service {sid} must not masquerade as verified")
        require(f'new OfficialService("{sid}"' not in app,
                f"pending service {sid} leaked into Android runtime")
        require(f'"id":"{sid}"' not in web and f"id:'{sid}'" not in web,
                f"pending service {sid} leaked into Web/PWA runtime")

    for service in emergency:
        name = str(service.get("name", "")).strip()
        source = str(service.get("officialSource", "")).strip()
        require(service.get("verificationStatus") == "official-source",
                f"emergency service {name} is not official-source")
        require(source.startswith("https://"),
                f"emergency service {name} has no HTTPS official source")

    require(cfg.get("releaseNotes", {}).get("pendingServicesMustNotReachRuntime") is True,
            "release policy must fail closed on pending support services")

    print(f"SUPPORT DIRECTORY VERIFICATION PASS: verified={len(verified)} pending_quarantined={len(pending)} emergency={len(emergency)}")


if __name__ == "__main__":
    main()
