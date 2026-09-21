#!/usr/bin/env python3
from __future__ import annotations
import hashlib,json,re,subprocess,sys
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/"docs/SOS_PUBLIC_RELEASE_READINESS.json"
SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
HEX40=re.compile(r"[0-9a-f]{40}")
HEX64=re.compile(r"[0-9a-f]{64}")

def fail(msg):
    raise SystemExit("PUBLIC_RELEASE_GATE_FAIL: "+msg)

def sha256_bytes(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def git(*args:str,text:bool=True):
    return subprocess.run(
        ["git",*args],
        cwd=ROOT,
        text=text,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

def verify_remote_receipt(
    entry:dict,
    *,
    label:str,
    branch_prefix:str,
    path_prefix:str,
    receipt_name:str,
    kind:str,
    pass_key:str,
)->dict:
    if not isinstance(entry,dict):
        fail(f"{label} durable evidence missing")
    branch=entry.get("branch")
    commit=entry.get("commit")
    path=entry.get("receiptPath")
    digest=entry.get("receiptSha256")
    if not isinstance(branch,str) or not branch.startswith(branch_prefix):
        fail(f"{label} evidence branch missing/invalid")
    if not isinstance(commit,str) or HEX40.fullmatch(commit) is None:
        fail(f"{label} evidence commit missing/invalid")
    if (
        not isinstance(path,str)
        or not path.startswith(path_prefix)
        or not path.endswith("/"+receipt_name)
        or ".." in Path(path).parts
        or path.startswith("/")
    ):
        fail(f"{label} receipt path missing/invalid")
    if not isinstance(digest,str) or HEX64.fullmatch(digest.lower()) is None:
        fail(f"{label} receipt SHA256 missing/invalid")

    remote=git("ls-remote","--exit-code","origin",f"refs/heads/{branch}")
    if remote.returncode!=0:
        fail(f"{label} evidence branch not found on origin: "+remote.stderr.strip())
    lines=[line for line in remote.stdout.splitlines() if line.strip()]
    if len(lines)!=1:
        fail(f"{label} evidence branch resolved ambiguously")
    remote_sha=lines[0].split()[0]
    if remote_sha!=commit:
        fail(f"{label} evidence branch/commit mismatch: {remote_sha} != {commit}")

    fetched=git("fetch","--no-tags","--depth=1","origin",commit)
    if fetched.returncode!=0:
        fail(f"{label} evidence commit fetch failed: "+fetched.stderr.strip())

    shown=git("show",f"{commit}:{path}",text=False)
    if shown.returncode!=0:
        err=(shown.stderr or b"").decode("utf-8","replace").strip()
        fail(f"{label} durable receipt missing at commit: {err}")
    raw=shown.stdout
    if sha256_bytes(raw)!=digest.lower():
        fail(f"{label} durable receipt SHA256 mismatch")
    try:
        receipt=json.loads(raw.decode("utf-8"))
    except Exception as exc:
        fail(f"{label} durable receipt JSON invalid: {exc}")

    if receipt.get("schemaVersion")!=1 or receipt.get("kind")!=kind:
        fail(f"{label} durable receipt schema/kind mismatch")
    if receipt.get("result")!="PASS" or receipt.get(pass_key) is not True:
        fail(f"{label} durable receipt is not PASS")
    if receipt.get("sourceSha")!=SOURCE or receipt.get("apkSha256")!=APK:
        fail(f"{label} durable receipt frozen identity mismatch")
    return receipt

def main():
    if not STATE.is_file(): fail("readiness ledger missing")
    try: s=json.loads(STATE.read_text(encoding="utf-8"))
    except Exception as e: fail(f"invalid readiness JSON: {e}")
    if s.get("schemaVersion")!=1 or s.get("kind")!="SOS_PUBLIC_RELEASE_READINESS": fail("schema/kind mismatch")
    if s.get("sourceSha")!=SOURCE or s.get("validatedApkSha256")!=APK: fail("frozen identity mismatch")
    planned=s.get("plannedPlayAnswers")
    if not isinstance(planned,dict): fail("plannedPlayAnswers missing")
    expected_planned={
        "adsDeclaration":"NO_ADS",
        "appAccessDeclaration":"NO_SPECIAL_ACCESS",
        "healthAppsDeclaration":"MENTAL_AND_BEHAVIORAL_HEALTH",
        "medicalDeviceDeclaration":"NOT_A_MEDICAL_DEVICE",
        "targetAudience":"AGES_18_AND_OVER_ONLY",
        "restrictMinorAccess":"ENABLE_FOR_V1",
        "developerAccountRequiredType":"ORGANIZATION_FOR_HEALTH_APP",
        "dunsVerificationRequired":"YES",
    }
    for key,value in expected_planned.items():
        if planned.get(key)!=value:
            fail(f"plannedPlayAnswers mismatch: {key}={planned.get(key)!r}, expected {value!r}")

    gates=s.get("gates")
    if not isinstance(gates,dict) or not gates: fail("gates missing")
    false=[k for k,v in gates.items() if v is not True]
    if false: fail("unclosed gates: "+",".join(sorted(false)))
    if s.get("status")!="READY_FOR_PUBLIC_RELEASE":
        fail("status must be explicitly READY_FOR_PUBLIC_RELEASE after all gates close")

    durable=s.get("durableAcceptanceEvidence")
    if not isinstance(durable,dict):
        fail("durableAcceptanceEvidence missing")
    p5=verify_remote_receipt(
        durable.get("p5"),
        label="P5",
        branch_prefix="evidence/sos-p5-pass-",
        path_prefix="evidence/p5/pass-",
        receipt_name="P5_RECEIPT.json",
        kind="SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT",
        pass_key="p5Pass",
    )
    if p5.get("p6Eligible") is not True or (p5.get("checks") or {}).get("realSmsSent") is not False:
        fail("P5 durable receipt safety boundary mismatch")

    p6=verify_remote_receipt(
        durable.get("p6"),
        label="P6",
        branch_prefix="evidence/sos-p6-carrier-",
        path_prefix="evidence/p6/carrier-",
        receipt_name="P6_RECEIPT.json",
        kind="SOS_P6_PHYSICAL_CARRIER_ACCEPTANCE_RECEIPT",
        pass_key="p6Pass",
    )
    if (
        p6.get("realSmsSent") is not True
        or p6.get("recipientReceiptOperatorConfirmed") is not True
        or p6.get("duplicateDispatchCount")!=1
    ):
        fail("P6 durable receipt carrier/recipient boundary mismatch")

    api36=verify_remote_receipt(
        durable.get("api36"),
        label="API36",
        branch_prefix="evidence/sos-api36-final-",
        path_prefix="evidence/api36/final-",
        receipt_name="API36_RECEIPT.json",
        kind="SOS_API36_SAME_APK_COMPATIBILITY_RECEIPT",
        pass_key="api36Pass",
    )
    if (api36.get("checks") or {}).get("realSmsSent") is not False:
        fail("API36 durable receipt must prove no real SMS")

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
    if ext.get("adsDeclaration")!="NO_ADS":
        fail("adsDeclaration must match v1 NO_ADS plan")
    if ext.get("appAccessDeclaration")!="NO_SPECIAL_ACCESS":
        fail("appAccessDeclaration must match v1 NO_SPECIAL_ACCESS plan")
    if ext.get("targetAudienceSelection")!="AGES_18_AND_OVER_ONLY":
        fail("targetAudienceSelection must match adults-only v1 plan")
    if ext.get("restrictMinorAccessStatus")!="ENABLED":
        fail("restrictMinorAccessStatus must be ENABLED for v1")
    if not ext.get("contentRatingId"): fail("contentRatingId missing")
    if ext.get("healthAppsDeclarationSelection")!="MENTAL_AND_BEHAVIORAL_HEALTH":
        fail("healthAppsDeclarationSelection must match truthful v1 Mental and Behavioral Health plan")
    if ext.get("playConsoleDeveloperRequirementsStatus")!="VERIFIED":
        fail("playConsoleDeveloperRequirementsStatus must be VERIFIED")
    if ext.get("developerAccountType")!="ORGANIZATION":
        fail("developerAccountType must be ORGANIZATION for the v1 Health-app declaration")
    if ext.get("dunsVerificationStatus")!="VERIFIED":
        fail("dunsVerificationStatus must be VERIFIED")
    if not ext.get("organizationAccountVerificationEvidence"):
        fail("organizationAccountVerificationEvidence missing")
    if ext.get("personalAccountTestingRequirementStatus")!="NOT_APPLICABLE":
        fail("personalAccountTestingRequirementStatus must be NOT_APPLICABLE after Organization compliance")

    prepared=s.get("preparedEvidence") or {}
    for label,path in prepared.items():
        p=ROOT/path
        if not p.is_file(): fail(f"prepared evidence missing: {label} -> {path}")

    static=s.get("staticPreparation") or {}
    if static.get("result")!="PASS" or static.get("productMutation") is not False:
        fail("staticPreparation must be PASS with productMutation=false")

    print("PUBLIC_RELEASE_GATE_PASS durable_acceptance=P5,P6,API36")

if __name__=="__main__":
    main()
