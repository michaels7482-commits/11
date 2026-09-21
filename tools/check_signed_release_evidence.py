#!/usr/bin/env python3
from __future__ import annotations
import hashlib,json,re,sys
from pathlib import Path

SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
BASELINE="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
HEX64=re.compile(r"[0-9a-f]{64}")

def fail(msg):
    raise SystemExit("SIGNED_RELEASE_EVIDENCE_FAIL: "+msg)

def sha(path:Path)->str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for c in iter(lambda:f.read(1024*1024),b""): h.update(c)
    return h.hexdigest()

def one(root:Path,pattern:str)->Path:
    xs=list(root.glob(pattern))
    if len(xs)!=1: fail(f"expected exactly one {pattern}, found {len(xs)}")
    return xs[0]

def kv(path:Path)->dict[str,str]:
    out={}
    for line in path.read_text(encoding="utf-8",errors="replace").splitlines():
        if "=" in line:
            k,v=line.split("=",1); out[k.strip()]=v.strip()
    return out

def main():
    if len(sys.argv)!=2: fail("usage: check_signed_release_evidence.py DIST_DIR")
    root=Path(sys.argv[1]).resolve()
    if not root.is_dir(): fail("release evidence dir missing")
    required=("status.txt","SOURCE_COMMIT.txt","CONTROLLER_COMMIT.txt","SHA256SUMS.txt","APK_BADGING.txt",
              "APK_SIGNATURE.txt","AAB_SIGNATURE.txt","KEYSTORE_CERT.txt","AAB_CERT.txt",
              "SIGNING_CERT_MATCH.txt","ZIPALIGN_16KB.txt","README.txt",
              "GOOGLE_PLAY_DATA_SAFETY_HE.md","GOOGLE_PLAY_SMS_DECLARATION_HE.md",
              "GOOGLE_PLAY_HEALTH_DECLARATION_HE.md",
              "PLAY_POLICY_PACKAGE_RECEIPT.json","RELEASE_PRIVACY_HE.md",
              "RELEASE_PUBLIC_PRIVACY.html","RELEASE_STORE_LISTING_HE.json")
    for name in required:
        p=root/name
        if not p.is_file() or p.stat().st_size==0: fail(f"missing/empty {name}")
    status=kv(root/"status.txt")
    if status.get("result")!="PASS" or status.get("exit_code")!="0" or status.get("source_sha")!=SOURCE:
        fail("release status/source mismatch")
    if (root/"SOURCE_COMMIT.txt").read_text().strip()!=SOURCE: fail("SOURCE_COMMIT mismatch")
    controller_sha=(root/"CONTROLLER_COMMIT.txt").read_text().strip()
    if re.fullmatch(r"[0-9a-f]{40}",controller_sha) is None:
        fail("CONTROLLER_COMMIT invalid")
    apk=one(root,"LO_MEHAKIM_SOS_RELEASE_*.apk")
    aab=one(root,"LO_MEHAKIM_SOS_PLAY_*.aab")
    sums=(root/"SHA256SUMS.txt").read_text(encoding="utf-8",errors="replace")
    if sha(apk) not in sums or sha(aab) not in sums: fail("SHA256SUMS does not bind release APK/AAB")
    badging=(root/"APK_BADGING.txt").read_text(encoding="utf-8",errors="replace")
    for needle in ("package: name='app.lomehakim.sos'","versionCode='10000'","versionName='1.0.0'",
                   "sdkVersion:'26'","targetSdkVersion:'36'","android.permission.SEND_SMS"):
        if needle not in badging: fail(f"APK badging missing {needle}")
    for forbidden in ("android.permission.READ_SMS","android.permission.RECEIVE_SMS","android.permission.READ_CONTACTS",
                      "android.permission.ACCESS_FINE_LOCATION","android.permission.ACCESS_COARSE_LOCATION",
                      "android.permission.RECORD_AUDIO","android.permission.CALL_PHONE","android.permission.INTERNET"):
        if forbidden in badging: fail(f"forbidden permission present: {forbidden}")
    signing=kv(root/"SIGNING_CERT_MATCH.txt")
    if signing.get("signing_cert_match")!="PASS": fail("signing cert match missing")
    certs=[signing.get("expected_release_cert_sha256"),signing.get("apk_signer_cert_sha256"),signing.get("aab_signer_cert_sha256")]
    if any(not isinstance(x,str) or HEX64.fullmatch(x) is None for x in certs): fail("signing certificate SHA256 invalid")
    if len(set(certs))!=1: fail("APK/AAB/keystore certificate mismatch")
    if "Verification succesful" not in (root/"ZIPALIGN_16KB.txt").read_text(encoding="utf-8",errors="replace") and \
       "Verification successful" not in (root/"ZIPALIGN_16KB.txt").read_text(encoding="utf-8",errors="replace"):
        fail("16KB zipalign verification marker missing")
    policy=root/"PLAY_POLICY_PACKAGE_RECEIPT.json"
    try: p=json.loads(policy.read_text(encoding="utf-8"))
    except Exception as exc: fail(f"Play policy receipt invalid: {exc}")
    if p.get("kind")!="SOS_PLAY_POLICY_PACKAGE_STATIC_RECEIPT" or p.get("result")!="PASS":
        fail("Play policy package receipt not PASS")
    if p.get("sourceSha")!=SOURCE or p.get("canonicalApkSha256")!=BASELINE:
        fail("Play policy package identity mismatch")
    checks=p.get("checks") or {}
    if not checks or any(value is not True for value in checks.values()):
        fail("Play policy package static checks incomplete")
    policy_files={
        "smsDeclarationSha256": root/"GOOGLE_PLAY_SMS_DECLARATION_HE.md",
        "dataSafetySha256": root/"GOOGLE_PLAY_DATA_SAFETY_HE.md",
        "healthDeclarationSha256": root/"GOOGLE_PLAY_HEALTH_DECLARATION_HE.md",
        "privacySha256": root/"RELEASE_PRIVACY_HE.md",
        "publicPrivacySha256": root/"RELEASE_PUBLIC_PRIVACY.html",
        "storeListingSha256": root/"RELEASE_STORE_LISTING_HE.json",
    }
    for key,path in policy_files.items():
        if p.get(key)!=sha(path):
            fail(f"Play policy receipt hash mismatch for {key}")
    eq=root/"RELEASE_APK_EQUIVALENCE.json"
    if not eq.is_file(): fail("RELEASE_APK_EQUIVALENCE.json missing")
    try: e=json.loads(eq.read_text(encoding="utf-8"))
    except Exception as exc: fail(f"equivalence JSON invalid: {exc}")
    if e.get("kind")!="SOS_RELEASE_APK_SEMANTIC_EQUIVALENCE" or e.get("result")!="PASS":
        fail("semantic equivalence receipt not PASS")
    if e.get("baselineApkSha256")!=BASELINE or e.get("releaseApkSha256")!=sha(apk):
        fail("semantic equivalence identity mismatch")
    if e.get("allComparedEntryHashesEqual") is not True: fail("semantic equivalence hashes not all equal")
    if e.get("nativeLibraries")!=[]: fail("native libraries unexpectedly present")
    receipt={
        "schemaVersion":1,
        "kind":"SOS_SIGNED_RELEASE_EVIDENCE_RECEIPT",
        "result":"PASS",
        "sourceSha":SOURCE,
        "releaseControllerSha":controller_sha,
        "validatedBaselineApkSha256":BASELINE,
        "signedReleaseApkSha256":sha(apk),
        "signedReleaseAabSha256":sha(aab),
        "uploadCertificateSha256":certs[0],
        "semanticEquivalenceSha256":sha(eq),
        "playPolicyPackageSha256":sha(policy),
        "permissionsVerified":True,
        "signaturesVerified":True,
        "zipalign16kVerified":True,
    }
    out=root/"SIGNED_RELEASE_RECEIPT.json"
    out.write_text(json.dumps(receipt,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(f"SIGNED_RELEASE_EVIDENCE_PASS receipt={out}")

if __name__=="__main__":
    main()
