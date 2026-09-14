#!/usr/bin/env python3
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "tools" / "verify_p4_evidence.py"


def run(cmd, cwd=None, check=True):
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=check)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="sos-p4-verifier-test-") as td:
        base = Path(td)
        repo = base / "repo"
        ev = base / "evidence"
        repo.mkdir()
        ev.mkdir()
        run(["git", "init", "-q"], repo)
        run(["git", "config", "user.email", "qa@example.invalid"], repo)
        run(["git", "config", "user.name", "SOS QA"], repo)
        (repo / "source.txt").write_text("synthetic\n", encoding="utf-8")
        run(["git", "add", "source.txt"], repo)
        run(["git", "commit", "-qm", "synthetic source"], repo)
        sha = run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
        tree = run(["git", "rev-parse", "HEAD^{tree}"], repo).stdout.strip()
        short = sha[:12]

        apk = ev / f"LO_MEHAKIM_SOS_TEST_{short}.apk"
        aab = ev / f"LO_MEHAKIM_SOS_UNSIGNED_TEST_{short}.aab"
        apk.write_bytes(b"apk-bytes")
        aab.write_bytes(b"aab-bytes")
        apk_sha = digest(apk)
        aab_sha = digest(aab)

        (ev / "status.txt").write_text(f"source_sha={sha}\nreproducibility_requested=1\nresult=PASS\n", encoding="utf-8")
        (ev / "SOURCE_COMMIT.txt").write_text(sha + "\n", encoding="utf-8")
        (ev / "REPRODUCIBILITY.txt").write_text("REPRODUCIBILITY_PASS=1\n", encoding="utf-8")
        (ev / "APK_BADGING.txt").write_text(
            "package: name='app.lomehakim.sos' versionCode='10000' versionName='1.0.0'\n"
            "sdkVersion:'26'\ntargetSdkVersion:'36'\n"
            "uses-permission: name='android.permission.SEND_SMS'\n", encoding="utf-8")
        (ev / "APK_SIGNATURE.txt").write_text("Verifies\nSigner #1 certificate DN: CN=Android Debug\n", encoding="utf-8")
        (ev / "ARTIFACT_METADATA.txt").write_text(
            "application_id=app.lomehakim.sos\nversion_code=10000\nversion_name=1.0.0\n"
            "min_sdk=26\ntarget_sdk=36\nbuild_tools_version=36.0.0\n"
            "required_permission=android.permission.SEND_SMS\nforbidden_sensitive_permissions=ABSENT\n"
            "apk_native_so=0\naab_native_so=0\naab_play_upload_ready=0\n", encoding="utf-8")
        (ev / "NATIVE_LIBS_16KB_GATE.txt").write_text("APK_NATIVE_SO=0\nAAB_NATIVE_SO=0\n", encoding="utf-8")
        (ev / "ZIPALIGN_16KB.txt").write_text("Verification successful\n", encoding="utf-8")
        (ev / "SHA256SUMS.txt").write_text(f"{apk_sha}  {apk.name}\n{aab_sha}  {aab.name}\n", encoding="utf-8")
        (ev / "build.log").write_text(f"SOS_ANDROID_BUILD_PASS source_sha={sha}\n", encoding="utf-8")
        verification = {
            "schemaVersion": 3, "result": "PASS", "buildToolsVersion": "36.0.0",
            "applicationId": "app.lomehakim.sos", "versionCode": 10000, "versionName": "1.0.0",
            "minSdk": 26, "targetSdk": 36, "requiredPermission": "android.permission.SEND_SMS",
            "forbiddenSensitivePermissions": "ABSENT", "mergedPermissions": ["android.permission.SEND_SMS"],
            "apkNativeSo": 0, "aabNativeSo": 0, "apkSignatureVerified": True,
            "zipalign16k": "PASS", "aabSignatureState": "UNSIGNED_VERIFIED", "playUploadReady": False,
            "apk": {"sha256": apk_sha, "bytes": apk.stat().st_size},
            "aab": {"sha256": aab_sha, "bytes": aab.stat().st_size},
        }
        (ev / "ARTIFACT_VERIFICATION.json").write_text(json.dumps(verification), encoding="utf-8")

        base_cmd = [sys.executable, str(VERIFIER), str(ev), "--repo", str(repo),
                    "--expected-source-sha", sha, "--expected-root-tree", tree]
        first = run(base_cmd)
        if "promotion_eligible=0" not in first.stdout:
            raise SystemExit("SELFTEST FAIL: same-environment verification became promotion eligible")
        receipt = json.loads((ev / "P4_INDEPENDENT_RECEIPT.json").read_text(encoding="utf-8"))
        if receipt.get("promotionEligible") is not False:
            raise SystemExit("SELFTEST FAIL: default receipt promotionEligible must be false")

        second = run(base_cmd + ["--independent-retrieval-verified"])
        if "promotion_eligible=1" not in second.stdout:
            raise SystemExit("SELFTEST FAIL: independent retrieval flag did not enable promotion eligibility")
        receipt = json.loads((ev / "P4_INDEPENDENT_RECEIPT.json").read_text(encoding="utf-8"))
        if receipt.get("promotionEligible") is not True or receipt.get("independentRetrievalVerified") is not True:
            raise SystemExit("SELFTEST FAIL: independent receipt fields incorrect")

        aab.write_bytes(aab.read_bytes() + b"X")
        tampered = run(base_cmd, check=False)
        if tampered.returncode == 0 or "AAB hash mismatch" not in tampered.stderr:
            raise SystemExit("SELFTEST FAIL: one-byte AAB tamper was not rejected")

    print("P4_EVIDENCE_VERIFIER_SELFTEST_PASS default_no_promotion=PASS independent_flag=PASS tamper_rejected=PASS")


if __name__ == "__main__":
    main()
