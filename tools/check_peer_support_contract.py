#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "app/src/main/java/app/lomehakim/pilot/HomeActivity.java"
HUB = ROOT / "app/src/main/java/app/lomehakim/pilot/PeerSupportActivity.java"
DIRECTORY = ROOT / "app/src/main/java/app/lomehakim/pilot/PeerSupportDirectory.java"
MANIFEST = ROOT / "app/src/main/AndroidManifest.xml"
RESEARCH = ROOT / "docs/PEER_HUMAN_SUPPORT_RESEARCH_2026-09-16.md"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"PEER_SUPPORT_CONTRACT_FAIL: {message}")


def main() -> None:
    for path in (HOME, HUB, DIRECTORY, MANIFEST, RESEARCH):
        require(path.exists(), f"missing {path.relative_to(ROOT)}")

    home = HOME.read_text(encoding="utf-8")
    hub = HUB.read_text(encoding="utf-8")
    directory = DIRECTORY.read_text(encoding="utf-8")
    manifest = MANIFEST.read_text(encoding="utf-8")
    research = RESEARCH.read_text(encoding="utf-8")

    require("new Intent(this, PeerSupportActivity.class)" in home,
            "home does not route peer support to internal hub")
    require('android:name="app.lomehakim.pilot.PeerSupportActivity"' in manifest,
            "PeerSupportActivity not registered")
    peer_manifest = manifest.split('android:name="app.lomehakim.pilot.PeerSupportActivity"', 1)[1][:220]
    require('android:exported="false"' in peer_manifest,
            "PeerSupportActivity must remain internal-only")

    for forbidden in (
        "android.permission.RECEIVE_SMS",
        "android.permission.READ_SMS",
        "android.permission.ACCESS_FINE_LOCATION",
        "android.permission.ACCESS_COARSE_LOCATION",
        "android.permission.ACCESS_BACKGROUND_LOCATION",
        "android.permission.CALL_PHONE",
    ):
        require(forbidden not in manifest, f"unexpected permission added: {forbidden}")

    require('"https://halombulance.com/halom-bulance"' in directory,
            "verified provider service URL missing")
    require("published24x7" in directory,
            "24/7 provider claim must be modeled as published, not guaranteed")
    require("bestEffortNoAvailabilityGuarantee" in directory,
            "best-effort/no-guarantee provider semantics missing")
    require("אין הבטחה למענה או לזמן תגובה" in hub,
            "user-facing no-response-guarantee disclosure missing")
    require("הספק מפרסם את השירות כ־24/7" in hub,
            "user-facing 24/7 wording must be explicitly attributed to provider")

    require('"",   // Promotional phone' in directory,
            "direct phone must fail closed until independently verified")
    require('"",   // WhatsApp routing' in directory,
            "direct WhatsApp endpoint must fail closed until independently verified")
    require('""    // No verified video endpoint' in directory,
            "video endpoint must fail closed until independently verified")

    require("רמזור SOS אינו מעביר" in hub,
            "external-provider privacy disclosure missing")
    require("QuickHelpActivity.class" in hub,
            "immediate-danger escape back to private RED flow missing")
    require("WATCH / FUTURE" in research and "Video" in research,
            "video must remain research/watch until endpoint verification")
    require("best-effort" in research.lower() and "no guarantee" in research.lower(),
            "research must document provider best-effort/no-guarantee terms")
    require("24/7" in research and "not a Ramzor guarantee" in research,
            "research must separate published 24/7 from Ramzor guarantees")

    print("PEER_SUPPORT_CONTRACT_PASS")


if __name__ == "__main__":
    main()
