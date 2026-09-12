#!/usr/bin/env python3
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]

REQUIRED = [
    "org-config/EDIT_ME_FIRST_HE.md",
    "org-config/content-he.json",
    "org-config/theme-he.json",
    "org-config/store-listing-he.json",
    "tools/apply_operator_config.py",
    "tools/apply_org_config.py",
    "tools/apply_theme_config.py",
    "APPLY_BASIC_CHANGES.cmd",
    "docs/ORG_HANDOFF.md",
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"OPERATOR EDITABILITY FAIL: {message}")


def main() -> None:
    for path in REQUIRED:
        require((ROOT / path).is_file(), f"missing managed handoff file: {path}")

    guide = (ROOT / "org-config/EDIT_ME_FIRST_HE.md").read_text(encoding="utf-8")
    operator = (ROOT / "tools/apply_operator_config.py").read_text(encoding="utf-8")
    org_apply = (ROOT / "tools/apply_org_config.py").read_text(encoding="utf-8")
    content = json.loads((ROOT / "org-config/content-he.json").read_text(encoding="utf-8"))
    theme = (ROOT / "org-config/theme-he.json").read_text(encoding="utf-8")
    theme_apply = (ROOT / "tools/apply_theme_config.py").read_text(encoding="utf-8")
    app_config = (ROOT / "app/src/main/java/app/lomehakim/pilot/AppConfig.java").read_text(encoding="utf-8")
    handoff = (ROOT / "docs/ORG_HANDOFF.md").read_text(encoding="utf-8")

    for needle in (
        "content-he.json",
        "theme-he.json",
        "store-listing-he.json",
        "APPLY_BASIC_CHANGES.cmd",
        "אין צורך לערוך Java",
    ):
        require(needle in guide, f"operator guide missing {needle!r}")

    for step in (
        "tools/apply_org_config.py",
        "tools/apply_home_config.py",
        "tools/apply_theme_config.py",
        "tools/check_org_sync.py",
        "tools/check_theme_config.py",
        "tools/check_focused_home.py",
        "tools/check_store_listing.py",
        "tools/check_support_directory_verification.py",
    ):
        require(step in operator, f"one-command operator flow missing {step}")

    for token in (
        'palette["green"]',
        'palette["yellow"]',
        'palette["red"]',
        'palette["beaconRed"]',
        'palette["beaconBlue"]',
        'traffic["lampDiameterDp"]',
    ):
        require(token in theme_apply, f"managed Android theme path missing {token}")

    for blocked in (
        "oneTapContactId",
        "smsPermissionBehavior",
        "trafficLightRoutingRules",
        "officialEmergencyNumbers",
        "fallbackBehavior",
        "encryption",
        "storage",
    ):
        require(blocked in theme, f"theme safety boundary missing {blocked}")

    # The emergency one-press copy is operator-controlled release content. It must come from
    # content-he.json on every build and must not be persisted as stale personal state.
    one_tap = str(content.get("levels", {}).get("red", {}).get("oneTapMessage", "")).strip()
    require(bool(one_tap), "levels.red.oneTapMessage missing from managed content")
    require("len(one_tap_message) > 60" in org_apply, "one-press single-SMS length guard missing")
    require('String oneTapMessage = ' in app_config, "AppConfig one-press default missing")
    require('root.put("oneTapMessage"' not in app_config, "one-press copy must not persist as user state")
    require('root.optString("oneTapMessage"' not in app_config, "one-press copy must not load stale user state")

    require("המאגר נשאר פרטי" in handoff, "handoff must keep repository private")
    require("אותו SHA" in handoff, "handoff must require same-SHA release evidence")

    print("OPERATOR EDITABILITY PASS: text/theme/store edits are config-first, one-press copy is release-managed, and safety is bounded")


if __name__ == "__main__":
    main()
