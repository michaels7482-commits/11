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


def forbid(condition: bool, message: str) -> None:
    if condition:
        raise SystemExit(f"PEER_SUPPORT_CONTRACT_FAIL: {message}")


def main() -> None:
    for path in (HOME, HUB, DIRECTORY, MANIFEST, RESEARCH):
        require(path.exists(), f"missing {path.relative_to(ROOT)}")

    home = HOME.read_text(encoding="utf-8")
    hub = HUB.read_text(encoding="utf-8")
    directory = DIRECTORY.read_text(encoding="utf-8")
    manifest = MANIFEST.read_text(encoding="utf-8")
    research = RESEARCH.read_text(encoding="utf-8")

    # Preserve the existing generated Home contract until a dedicated generator-aware
    # routing delta is implemented and committed. Do not silently bypass apply_home_config.py.
    require("PEER_SERVICE_URL" in home, "generated Home peer-service slot missing")
    require('setTitle("אנשים שמבינים / עזרת עמיתים")' in home,
            "generated Home peer-support entry missing")

    require('android:name="app.lomehakim.pilot.PeerSupportActivity"' in manifest,
            "PeerSupportActivity not registered")
    peer_manifest = manifest.split('android:name="app.lomehakim.pilot.PeerSupportActivity"', 1)[1][:220]
    require('android:exported="false"' in peer_manifest,
            "PeerSupportActivity must remain internal-only")

    for forbidden_permission in (
        "android.permission.RECEIVE_SMS",
        "android.permission.READ_SMS",
        "android.permission.ACCESS_FINE_LOCATION",
        "android.permission.ACCESS_COARSE_LOCATION",
        "android.permission.ACCESS_BACKGROUND_LOCATION",
        "android.permission.CALL_PHONE",
    ):
        require(forbidden_permission not in manifest,
                f"unexpected permission added: {forbidden_permission}")

    require('"https://halombulance.com/halom-bulance"' in directory,
            "verified provider service URL missing")
    require("peerVolunteers" in directory,
            "peer-volunteer capability model missing")
    require("whatsappRoutingPublished" in directory,
            "operator-published WhatsApp routing capability missing")
    require("locationMatchingPublished" in directory,
            "operator-published location-matching capability missing")

    # 24/7 appears in the user-provided current promo, but was not independently
    # re-verified in the current first-party web pass. It must not drive runtime copy.
    forbid("published24x7" in directory, "unverified 24/7 capability leaked into runtime model")
    forbid("24/7" in hub, "unverified 24/7 claim leaked into runtime UI")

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
    require("24/7" in research and "not independently re-verified" in research,
            "research must distinguish promo 24/7 from independently verified runtime evidence")

    print("PEER_SUPPORT_CONTRACT_PASS: staged hub + verified capabilities + fail-closed endpoints")


if __name__ == "__main__":
    main()
