#!/usr/bin/env python3
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "org-config/content-he.json"
HOME = ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java"


def fail(message: str) -> None:
    raise SystemExit(f"DISTRIBUTION CONTACT FAIL: {message}")


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def jstr(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def main() -> None:
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    home = HOME.read_text(encoding="utf-8")
    access = cfg.get("accessAndDistribution", {})

    require(access.get("contactMode") == "deployment-configurable", "contactMode must stay deployment-configurable")
    contact_type = str(access.get("contactType", "none")).strip().lower()
    contact_label = str(access.get("contactLabel", "")).strip()
    contact_value = str(access.get("contactValue", "")).strip()
    allowed = {"none", "phone", "whatsapp", "email", "url"}
    require(contact_type in allowed, f"unsupported contactType {contact_type!r}")
    require(bool(contact_label), "contactLabel is required")

    if contact_type == "none":
        require(contact_value == "", "contactValue must be empty when contactType is none")
    elif contact_type == "url":
        require(contact_value.startswith("https://"), "URL contact must use https://")
    elif contact_type == "email":
        require(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contact_value) is not None, "invalid email contact")
    else:
        digits = re.sub(r"[^0-9]", "", contact_value)
        require(7 <= len(digits) <= 15, "phone/WhatsApp contact must contain 7-15 digits")

    require(f'DISTRIBUTION_CONTACT_TYPE = {jstr(contact_type)}' in home, "Android contact type is not synced")
    require(f'DISTRIBUTION_CONTACT_LABEL = {jstr(contact_label)}' in home, "Android contact label is not synced")
    require(f'DISTRIBUTION_CONTACT_VALUE = {jstr(contact_value)}' in home, "Android contact value is not synced")
    require('if (!DISTRIBUTION_CONTACT_VALUE.trim().isEmpty() && !"none".equals(DISTRIBUTION_CONTACT_TYPE))' in home,
            "Android must hide the contact action when no distribution contact is configured")
    require('case "phone":' in home and 'case "whatsapp":' in home and 'case "email":' in home and 'case "url":' in home,
            "Android distribution contact handlers are incomplete")

    print(f"DISTRIBUTION CONTACT PASS: mode={contact_type}; no dead/unconfigured contact action can be shown")


if __name__ == "__main__":
    main()
