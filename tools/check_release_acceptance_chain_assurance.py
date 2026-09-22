#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P5 = (ROOT / "tools/check_p5_provenance_assurance.py").read_text(encoding="utf-8")
P6 = (ROOT / "tools/check_p6_assurance_contract.py").read_text(encoding="utf-8")
API36 = (ROOT / "tools/check_api36_official_behavior_contract.py").read_text(encoding="utf-8")
RELEASE = (ROOT / "tools/check_release_workflow_contract.py").read_text(encoding="utf-8")
PUBLIC = (ROOT / "tools/check_public_release_readiness.py").read_text(encoding="utf-8")

SOURCE = "af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK = "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"


def need(text: str, needle: str, label: str) -> None:
    if needle not in text:
        raise SystemExit(f"RELEASE ACCEPTANCE CHAIN FAIL: {label}: missing {needle}")


def main() -> None:
    # P5 must remain exact-identity, anti-replay and visually bound.
    for needle, label in (
        (SOURCE, "P5 frozen source"),
        (APK, "P5 frozen APK"),
        ("startedUtc", "P5 run-start anti-replay"),
        ("p5ReceiptSha256", "P5 receipt/visual binding"),
        ("controllerCommit=$controller", "P5 controller provenance"),
        ("P5_EVIDENCE_POINTER.json", "P5 durable pointer"),
    ):
        need(P5, needle, label)

    # P6 must consume final P5 and the same installed APK with one human carrier send.
    for needle, label in (
        ("p5_receipt_contract_check.sh", "P6 final-P5 prerequisite"),
        ("sameApkRequired=$true", "P6 same-APK requirement"),
        ("p5InstalledApkRehashVerified=$true", "P6 installed APK rehash"),
        ("Press RED exactly once", "P6 one-human-send boundary"),
        ("recipient receipt was not explicitly confirmed", "P6 recipient confirmation"),
        ("LoMehakimSOS:I", "P6 privacy-minimized log evidence"),
    ):
        need(P6, needle, label)

    # API36 remains compatibility evidence, never a P5 substitute.
    for needle, label in (
        ('a.get("androidSdk") == 36', "API36 SDK"),
        ('a.get("targetSdk") == 36', "API36 target SDK"),
        ('a.get("hardwareAccelerationRequired") is True', "API36 hardware acceleration"),
        ('a.get("gestureNavigation") is True', "API36 gesture navigation"),
        ('a.get("threeButtonNavigation") is True', "API36 three-button navigation"),
        ('a.get("predictiveBackVideo") is True', "API36 predictive back"),
        ('a.get("sendSmsDenied") is True and a.get("realSmsSent") is False', "API36 no-real-SMS boundary"),
    ):
        need(API36, needle, label)

    # Public release independently fetches durable P5/P6/API36 receipts and binds identity.
    for needle, label in (
        ("evidence/sos-p5-pass-", "release P5 durable branch"),
        ("evidence/sos-p6-carrier-", "release P6 durable branch"),
        ("evidence/sos-api36-final-", "release API36 durable branch"),
        ("durable receipt SHA256 mismatch", "release receipt hash verification"),
        ("durable receipt frozen identity mismatch", "release frozen identity verification"),
    ):
        need(RELEASE, needle, label)
        need(PUBLIC, needle, label)

    print("RELEASE ACCEPTANCE CHAIN PASS: P5 -> same-APK P6 -> same-APK API36 -> durable release truth locked")


if __name__ == "__main__":
    main()
