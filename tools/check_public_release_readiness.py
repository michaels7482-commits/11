#!/usr/bin/env python3
from __future__ import annotations
import json,re,sys
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/"docs/SOS_PUBLIC_RELEASE_READINESS.json"
SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
HEX64=re.compile(r"[0-9a-f]{64}")

def fail(msg):
    raise SystemExit("PUBLIC_RELEASE_GATE_FAIL: "+msg)

def main():
    if not STATE.is_file(): fail("readiness ledger missing")
    try: s=json.loads(STATE.read_text(encoding="utf-8"))
    except Exception as e: fail(f"invalid readiness JSON: {e}")
    if s.get("schemaVersion")!=1 or s.get("kind")!="SOS_PUBLIC_RELEASE_READINESS": fail("schema/kind mismatch")
    if s.get("sourceSha")!=SOURCE or s.get("validatedApkSha256")!=APK: fail("frozen identity mismatch")
    gates=s.get("gates")
    if not isinstance(gates,dict) or not gates: fail("gates missing")
    false=[k for k,v in gates.items() if v is not True]
    if false: fail("unclosed gates: "+",".join(sorted(false)))

    ext=s.get("externalEvidence")
    if not isinstance(ext,dict): fail("externalEvidence missing")
    url=ext.get("privacyPolicyUrl")
    if not isinstance(url,str) or not url.strip(): fail("privacyPolicyUrl missing")
    u=urlparse(url)
    if u.scheme!="https" or not u.netloc: fail("privacyPolicyUrl must be public HTTPS")
    if u.path.lower().endswith(".pdf"): fail("privacyPolicyUrl must not be PDF")
    contact=ext.get("privacyContact")
    if not isinstance(contact,str) or not contact.strip(): fail("privacyContact missing")
    for key in ("playAppSigningCertificateSha256","uploadCertificateSha256"):
        value=ext.get(key)
        if not isinstance(value,str) or HEX64.fullmatch(value.lower()) is None:
            fail(f"{key} missing/invalid")
    for key in ("signedReleaseApkSha256","signedReleaseAabSha256"):
        value=ext.get(key)
        if not isinstance(value,str) or HEX64.fullmatch(value.lower()) is None:
            fail(f"{key} missing/invalid")
    if not ext.get("smsDeclarationReviewId"): fail("smsDeclarationReviewId missing")
    if not ext.get("signedReleaseArtifactRunId"): fail("signedReleaseArtifactRunId missing")
    if ext.get("adsDeclaration") not in ("NO_ADS","CONTAINS_ADS"): fail("adsDeclaration missing/invalid")
    if ext.get("appAccessDeclaration") not in ("NO_SPECIAL_ACCESS","SPECIAL_ACCESS_INSTRUCTIONS_PROVIDED"): fail("appAccessDeclaration missing/invalid")
    if not ext.get("targetAudienceSelection"): fail("targetAudienceSelection missing")
    if not ext.get("contentRatingId"): fail("contentRatingId missing")
    if not ext.get("healthAppsDeclarationSelection"): fail("healthAppsDeclarationSelection missing")
    if not ext.get("playConsoleDeveloperRequirementsStatus"): fail("playConsoleDeveloperRequirementsStatus missing")
    if ext.get("personalAccountTestingRequirementStatus") not in ("NOT_APPLICABLE","COMPLETED"):
        fail("personalAccountTestingRequirementStatus missing/invalid")

    prepared=s.get("preparedEvidence") or {}
    for label,path in prepared.items():
        p=ROOT/path
        if not p.is_file(): fail(f"prepared evidence missing: {label} -> {path}")

    print("PUBLIC_RELEASE_GATE_PASS")

if __name__=="__main__":
    main()
