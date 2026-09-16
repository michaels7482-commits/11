#!/usr/bin/env python3
import json
import sys
from pathlib import Path

CONFIG = Path("org-config/store-listing-he.json")


def fail(message: str) -> None:
    print(f"STORE LISTING GATE FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def main() -> None:
    require(CONFIG.is_file(), f"missing {CONFIG}")
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"invalid JSON: {exc}")

    require(data.get("schemaVersion") == 1, "unsupported schemaVersion")
    require(data.get("locale") == "he-IL", "expected Hebrew Israel listing")

    title = data.get("title", "")
    short = data.get("shortDescription", "")
    full = data.get("fullDescription", "")
    limits = data.get("limits", {})

    require(0 < len(title) <= int(limits.get("title", 0)), f"title length {len(title)} exceeds limit")
    require(0 < len(short) <= int(limits.get("shortDescription", 0)), f"short description length {len(short)} exceeds limit")
    require(0 < len(full) <= int(limits.get("fullDescription", 0)), f"full description length {len(full)} exceeds limit")

    for truth in data.get("requiredTruths", []):
        require(truth in full, f"required safety truth missing: {truth}")

    listing_text = "\n".join((title, short, full))
    for claim in data.get("forbiddenClaims", []):
        require(claim not in listing_text, f"forbidden or misleading claim present: {claim}")

    require("SEND_SMS" not in title and "SEND_SMS" not in short, "permission jargon must not be used as marketing copy")
    require("Android" in full, "platform-specific direct-SMS limitation must remain explicit")
    require("האפליקציה אינה מחליפה את הנמען" in full, "safe fallback must state that the configured recipient is never silently replaced")

    print(
        "STORE LISTING GATE PASS: "
        f"title={len(title)}/{limits['title']}, "
        f"short={len(short)}/{limits['shortDescription']}, "
        f"full={len(full)}/{limits['fullDescription']}"
    )


if __name__ == "__main__":
    main()
