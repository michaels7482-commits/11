#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "app/src/main/AndroidManifest.xml"
SMS_DECL = ROOT / "docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md"
DATA_SAFETY = ROOT / "docs/GOOGLE_PLAY_DATA_SAFETY_HE.md"
HEALTH_DECL = ROOT / "docs/GOOGLE_PLAY_HEALTH_DECLARATION_HE.md"
PRIVACY = ROOT / "docs/PRIVACY_HE.md"
PUBLIC_PRIVACY = ROOT / "web/privacy.html"
STORE = ROOT / "org-config/store-listing-he.json"
READINESS = ROOT / "docs/SOS_PUBLIC_RELEASE_READINESS.json"

CANONICAL_APK = "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
FROZEN_SOURCE = "af6f71cc14e8721022f0e1aa442d11b9b4d52223"

FORBIDDEN_PERMISSIONS = (
    "android.permission.INTERNET",
    "android.permission.READ_CONTACTS",
    "android.permission.READ_SMS",
    "android.permission.RECEIVE_SMS",
    "android.permission.CALL_PHONE",
    "android.permission.ACCESS_FINE_LOCATION",
    "android.permission.ACCESS_COARSE_LOCATION",
    "android.permission.ACCESS_BACKGROUND_LOCATION",
    "android.permission.RECORD_AUDIO",
    "android.permission.POST_NOTIFICATIONS",
)


def fail(message: str) -> None:
    raise SystemExit("PLAY_POLICY_PACKAGE_FAIL: " + message)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def read(path: Path) -> str:
    require(path.is_file(), f"missing {path.relative_to(ROOT)}")
    return path.read_text(encoding="utf-8")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def require_phrases(text: str, phrases: tuple[str, ...], label: str) -> None:
    for phrase in phrases:
        require(phrase in text, f"{label} missing required truth: {phrase}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--submission",
        action="store_true",
        help="also require external privacy/contact evidence needed for Play submission",
    )
    parser.add_argument(
        "--receipt",
        default="",
        help="optional path for a machine-readable receipt",
    )
    args = parser.parse_args()

    manifest = read(MANIFEST)
    sms = read(SMS_DECL)
    data = read(DATA_SAFETY)
    health = read(HEALTH_DECL)
    privacy = read(PRIVACY)
    public_privacy = read(PUBLIC_PRIVACY)
    store_raw = read(STORE)
    store = json.loads(store_raw)
    readiness = json.loads(read(READINESS))
    listing = "\n".join(
        (
            str(store.get("title", "")),
            str(store.get("shortDescription", "")),
            str(store.get("fullDescription", "")),
        )
    )

    require("android.permission.SEND_SMS" in manifest, "SEND_SMS missing from manifest")
    for permission in FORBIDDEN_PERMISSIONS:
        require(permission not in manifest, f"forbidden permission present: {permission}")

    require_phrases(
        sms,
        (
            "Physical safety / emergency alerts to send SMS",
            "SEND_SMS",
            "one-press",
            "אותו אדם",
            "WhatsApp",
            "האפליקציה אינה קוראת SMS",
            "אין החלפת יעד אוטומטית",
            "Permissions Declaration Form",
        ),
        "SMS declaration",
    )

    require_phrases(
        listing,
        (
            "לא מחכים לקצה",
            "יעד SOS פרטי מדויק",
            "לחיצה אחת על SOS מנסה לשלוח SMS קצר ישירות לאותו אדם",
            "WhatsApp שומר את פעולת השליחה הסופית בידי המשתמש",
            "האפליקציה אינה מחליפה את הנמען",
            "אינה שירות חירום רפואי",
        ),
        "Store listing",
    )

    require_phrases(
        data,
        (
            "Collection",
            "Messages",
            "SMS or MMS",
            "Optional / user-enabled",
            "App functionality",
            "Collected: **Yes**",
            "Sharing: **No — user-initiated action exception**",
            "Do not claim Yes for all collected data",
            "user-initiated",
            "Contacts collected: **No**",
            "אין analytics, ads או SDK מעקב",
        ),
        "Data Safety",
    )
    require("No data collected" not in data, "Data Safety must not blindly claim No data collected")

    require_phrases(
        health,
        (
            "Health Apps Declaration",
            "Mental and Behavioral Health",
            "אינה מאבחנת",
            "אינה נותנת טיפול רפואי",
            "אינה מחליפה שירותי חירום",
            "SEND_SMS",
            "Privacy Policy",
        ),
        "Health Apps declaration",
    )
    planned = readiness.get("plannedPlayAnswers") or {}
    require(
        planned.get("healthAppsDeclaration") == "MENTAL_AND_BEHAVIORAL_HEALTH",
        "release readiness health declaration plan mismatch",
    )
    require(
        planned.get("medicalDeviceDeclaration") == "NOT_A_MEDICAL_DEVICE",
        "release readiness medical-device plan mismatch",
    )
    require(
        planned.get("targetAudience") == "AGES_18_AND_OVER_ONLY",
        "release readiness target-audience plan mismatch",
    )
    require(
        planned.get("restrictMinorAccess") == "ENABLE_FOR_V1",
        "release readiness minor-access plan mismatch",
    )
    require(
        planned.get("developerAccountRequiredType") == "ORGANIZATION_FOR_HEALTH_APP",
        "release readiness Health-app developer-account plan mismatch",
    )
    require(
        planned.get("dunsVerificationRequired") == "YES",
        "release readiness D-U-N-S requirement mismatch",
    )
    require(
        planned.get("personalAccountTesting") == "NOT_APPLICABLE_AFTER_ORGANIZATION_COMPLIANCE",
        "release readiness personal-account testing plan mismatch",
    )
    require(
        planned.get("dataSafetySmsMmsCollected") == "YES",
        "release readiness Data Safety SMS collection plan mismatch",
    )
    require(
        planned.get("dataSafetySmsMmsCollectionOptionality") == "OPTIONAL_USER_ENABLED",
        "release readiness Data Safety optionality plan mismatch",
    )
    require(
        planned.get("dataSafetySmsMmsPurpose") == "APP_FUNCTIONALITY",
        "release readiness Data Safety purpose plan mismatch",
    )
    require(
        planned.get("dataSafetySmsMmsShared") == "NO_USER_INITIATED_ACTION_EXCEPTION",
        "release readiness Data Safety sharing plan mismatch",
    )
    require(
        planned.get("dataSafetyAllCollectedDataEncryptedInTransit") == "NO",
        "release readiness Data Safety transit-encryption plan mismatch",
    )

    require_phrases(
        privacy,
        (
            "# פרטיות — לא מחכים לקצה",
            "אין חשבון משתמש",
            "SEND_SMS",
            "Android Keystore",
            "AES/GCM",
            "אין הרשאת אינטרנט",
            "האפליקציה אינה שולחת WhatsApp אוטומטית",
            "מחיקה",
            "גבולות המוצר",
        ),
        "Privacy policy",
    )

    require("לא מחכים לקצה" in public_privacy, "public privacy page must name the app")
    lowered = public_privacy.lower()
    for tracker in (
        "google-analytics",
        "googletagmanager",
        "facebook.net",
        "mixpanel",
        "amplitude",
        "segment.com",
    ):
        require(tracker not in lowered, f"public privacy page must remain tracker-free: {tracker}")

    require(readiness.get("sourceSha") == FROZEN_SOURCE, "release readiness source SHA mismatch")
    require(
        readiness.get("validatedApkSha256") == CANONICAL_APK,
        "release readiness canonical APK mismatch",
    )

    gates = readiness.get("gates") or {}
    ext = readiness.get("externalEvidence") or {}
    static_blockers = []
    if not gates.get("publicPrivacyPolicyUrlVerified"):
        static_blockers.append("publicPrivacyPolicyUrlVerified")
    if not gates.get("privacyPolicyLinkedInAppAndStore"):
        static_blockers.append("privacyPolicyLinkedInAppAndStore")
    if not ext.get("privacyContact"):
        static_blockers.append("privacyContact")

    if args.submission:
        url = ext.get("privacyPolicyUrl")
        require(isinstance(url, str) and url.strip(), "submission privacyPolicyUrl missing")
        parsed = urlparse(url)
        require(parsed.scheme == "https" and parsed.netloc, "privacyPolicyUrl must be public HTTPS")
        require(not parsed.path.lower().endswith(".pdf"), "privacyPolicyUrl must not be PDF")
        require(
            isinstance(ext.get("privacyContact"), str) and ext["privacyContact"].strip(),
            "privacyContact missing",
        )
        require(gates.get("publicPrivacyPolicyUrlVerified") is True, "public privacy URL not verified")
        require(
            gates.get("privacyPolicyLinkedInAppAndStore") is True,
            "privacy policy not yet linked in both app and Play listing",
        )

    receipt = {
        "schemaVersion": 1,
        "kind": "SOS_PLAY_POLICY_PACKAGE_STATIC_RECEIPT",
        "result": "PASS",
        "mode": "SUBMISSION" if args.submission else "STATIC",
        "sourceSha": FROZEN_SOURCE,
        "canonicalApkSha256": CANONICAL_APK,
        "manifestSha256": sha256_text(manifest),
        "smsDeclarationSha256": sha256_text(sms),
        "dataSafetySha256": sha256_text(data),
        "healthDeclarationSha256": sha256_text(health),
        "privacySha256": sha256_text(privacy),
        "publicPrivacySha256": sha256_text(public_privacy),
        "storeListingSha256": sha256_text(store_raw),
        "staticExternalBlockers": static_blockers,
        "submissionReady": len(static_blockers) == 0,
        "checks": {
            "sendSmsOnlySensitivePermission": True,
            "physicalSafetyEmergencyUseDeclared": True,
            "storeListingCoreFunctionAligned": True,
            "whatsAppUserMediatedTruthAligned": True,
            "sameRecipientFallbackTruthAligned": True,
            "dataSafetyDirectSmsCollectionResolved": True,
            "dataSafetyUserInitiatedSharingExceptionAligned": True,
            "dataSafetyTransitEncryptionClaimConservative": True,
            "healthDeclarationProductBoundaryAligned": True,
            "healthDeclarationReadinessPlanAligned": True,
            "targetAudienceAdultsOnlyPlanAligned": True,
            "restrictMinorAccessPlanAligned": True,
            "healthAppOrganizationAccountPlanAligned": True,
            "dunsVerificationPlanAligned": True,
            "privacyProductIdentityPresent": True,
            "publicPrivacyTrackerFree": True,
        },
    }

    if args.receipt:
        out = Path(args.receipt)
        if not out.is_absolute():
            out = ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    print(
        "PLAY_POLICY_PACKAGE_STATIC_PASS"
        + (" SUBMISSION_READY=1" if receipt["submissionReady"] else " SUBMISSION_READY=0")
        + (" blockers=" + ",".join(static_blockers) if static_blockers else "")
    )


if __name__ == "__main__":
    main()
