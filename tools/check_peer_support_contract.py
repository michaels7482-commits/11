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
        "android.permission.CALL_PHONE",
    ):
        require(forbidden not in manifest, f"unexpected permission added: {forbidden}")

    require('"https://halombulance.com/halom-bulance"' in directory,
            "verified provider service URL missing")
    require('true,\n            true,\n            true,\n            true,' in directory,
            "published provider capability flags changed unexpectedly")
    require('"",   // Promotional phone' in directory,
            "direct phone must fail closed until independently verified")
    require('"",   // WhatsApp routing' in directory,
            "direct WhatsApp endpoint must fail closed until independently verified")
    require('""    // No verified video endpoint' in directory,
            "video endpoint must fail closed until independently verified")

    require("לא שולח" in hub or "אינו מעביר" in hub,
            "external-provider privacy disclosure missing")
    require("QuickHelpActivity.class" in hub,
            "immediate-danger escape back to private RED flow missing")
    require("video" in research.lower() and "WATCH / FUTURE" in research,
            "video must remain research/watch until endpoint verification")

    print("PEER_SUPPORT_CONTRACT_PASS")


if __name__ == "__main__":
    main()
