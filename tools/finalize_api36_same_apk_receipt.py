#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, subprocess, sys
from pathlib import Path

SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
VISUAL_FILES=(
    "api36-gesture-home.png","api36-gesture-home.xml",
    "api36-threebutton-home.png","api36-threebutton-home.xml",
    "api36-large-dark.png","api36-large-dark.xml",
    "api36-predictive-back.mp4","API36_NAV_STATE.txt","API36_DEVICE.txt",
)
CRITERIA=(
    "predictiveBackTransitionUsable","edgeToEdgeGesturalSafe",
    "edgeToEdgeThreeButtonSafe","largeFont200Readable","darkModeUsable",
    "noTextClipping","noTextOverlap","noHiddenPrimaryActions","rtlHebrewReadable",
)

def fail(msg):
    raise SystemExit("API36_FINALIZE_FAIL: "+msg)

def sha256(path:Path)->str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for c in iter(lambda:f.read(1024*1024),b""):
            h.update(c)
    return h.hexdigest()

def load(path:Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        fail(f"invalid JSON {path.name}: {e}")

def main():
    if len(sys.argv) not in (2,3):
        fail("usage: finalize_api36_same_apk_receipt.py <evidence-dir> [output-json]")
    root=Path(sys.argv[1]).resolve()
    runtime_path=root/"API36_RUNTIME.json"
    review_path=root/"API36_VISUAL_REVIEW.json"
    p5_path=root/"p5-prerequisite"/"P5_RECEIPT.json"
    for p in (runtime_path,review_path,p5_path):
        if not p.is_file() or p.stat().st_size==0:
            fail(f"required file missing/empty: {p}")

    repo=Path(__file__).resolve().parents[1]
    p5_contract=repo/"ci"/"p5_receipt_contract_check.sh"
    completed=subprocess.run(["bash",str(p5_contract),str(p5_path)],text=True,capture_output=True)
    if completed.returncode!=0:
        fail("copied P5 prerequisite rejected: "+(completed.stderr or completed.stdout).strip())

    runtime=load(runtime_path)
    if runtime.get("schemaVersion")!=1 or runtime.get("kind")!="SOS_API36_AUTOMATED_RUNTIME":
        fail("runtime schema/kind mismatch")
    if runtime.get("result")!="AUTOMATED_PASS":
        fail("runtime is not AUTOMATED_PASS")
    if runtime.get("sourceSha")!=SOURCE or runtime.get("apkSha256")!=APK or runtime.get("installedApkSha256")!=APK:
        fail("runtime source/APK identity mismatch")
    if runtime.get("deviceClass")!="EMULATOR" or runtime.get("roKernelQemu")!="1":
        fail("runtime is not a real emulator")
    if runtime.get("androidSdk")!=36 or runtime.get("targetSdk")!=36:
        fail("runtime SDK/target mismatch")
    if runtime.get("p5ReceiptSha256")!=sha256(p5_path):
        fail("runtime P5 receipt binding mismatch")
    auto=runtime.get("checks") or {}
    required_auto={
        "installLaunch":"PASS","installedExactApk":"PASS","launcherOnlyNavigation":"PASS",
        "gestureNavigation":"PASS","threeButtonNavigation":"PASS",
        "predictiveBackRuntimeTransition":"PASS","largeFont200Observed":"PASS",
        "darkModeObserved":"PASS","fatalCrash":"ABSENT","anr":"ABSENT",
    }
    for k,v in required_auto.items():
        if auto.get(k)!=v: fail(f"runtime check not PASS: {k}")
    if auto.get("realSmsSent") is not False:
        fail("API36 runtime must not send real SMS")

    review=load(review_path)
    if review.get("schemaVersion")!=1 or review.get("kind")!="SOS_API36_VISUAL_REVIEW":
        fail("visual review schema/kind mismatch")
    if review.get("result")!="PASS":
        fail("visual review result is not PASS")
    if review.get("sourceSha")!=SOURCE or review.get("apkSha256")!=APK:
        fail("visual review source/APK mismatch")
    if review.get("runtimeSha256")!=sha256(runtime_path):
        fail("visual review runtime hash mismatch")
    criteria=review.get("criteria")
    if not isinstance(criteria,dict): fail("visual review criteria missing")
    for key in CRITERIA:
        if criteria.get(key) is not True: fail(f"visual criterion not PASS: {key}")
    hashes=review.get("visualEvidence")
    if not isinstance(hashes,dict): fail("visualEvidence missing")
    if set(hashes)!=set(VISUAL_FILES): fail("visualEvidence file set mismatch")
    for name in VISUAL_FILES:
        p=root/name
        if not p.is_file() or p.stat().st_size==0: fail(f"visual evidence missing: {name}")
        if hashes.get(name)!=sha256(p): fail(f"visual evidence hash mismatch: {name}")

    receipt={
        "schemaVersion":1,
        "kind":"SOS_API36_SAME_APK_COMPATIBILITY_RECEIPT",
        "result":"PASS",
        "api36Pass":True,
        "sourceSha":SOURCE,
        "apkSha256":APK,
        "p4ApkSha256":APK,
        "installedApkSha256":APK,
        "deviceClass":"EMULATOR",
        "roKernelQemu":"1",
        "androidSdk":36,
        "targetSdk":36,
        "p5Prerequisite":"PASS",
        "p5ReceiptSha256":sha256(p5_path),
        "runtimeSha256":sha256(runtime_path),
        "visualReviewSha256":sha256(review_path),
        "replacesCanonicalP5":False,
        "checks":{
            "installLaunch":"PASS",
            "installedExactApk":"PASS",
            "launcherOnlyNavigation":"PASS",
            "predictiveBack":"PASS",
            "edgeToEdgeSafeAreas":"PASS",
            "gestureNavigation":"PASS",
            "threeButtonNavigation":"PASS",
            "largeFont200":"PASS",
            "darkMode":"PASS",
            "fatalCrash":"ABSENT",
            "anr":"ABSENT",
            "realSmsSent":False,
        },
    }
    out=Path(sys.argv[2]).resolve() if len(sys.argv)==3 else root/"API36_RECEIPT.json"
    out.write_text(json.dumps(receipt,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")

    # Do not announce a finalized PASS until the canonical final contract independently
    # validates the just-written receipt and its hash-bound P5/runtime/visual evidence.
    final_contract=repo/"tools"/"api36_same_apk_contract_check.py"
    completed=subprocess.run(
        [sys.executable,str(final_contract),str(out),str(p5_path)],
        text=True,capture_output=True,
    )
    if completed.returncode!=0:
        try:
            out.unlink()
        except OSError:
            pass
        fail("canonical final contract rejected generated receipt: "+(completed.stderr or completed.stdout).strip())

    # A final API36 PASS is not durable until the validated receipt + hash-bound
    # visual/runtime evidence are persisted to a dedicated evidence branch.
    persist=repo/"tools"/"persist_api36_runtime_evidence.ps1"
    try:
        persisted=subprocess.run(
            [
                "powershell.exe","-NoProfile","-ExecutionPolicy","Bypass",
                "-File",str(persist),"-EvidenceDir",str(root),"-ExitCode","0","-Stage","Final",
            ],
            text=True,capture_output=True,
        )
    except FileNotFoundError:
        try:
            out.unlink()
        except OSError:
            pass
        fail("powershell.exe unavailable for durable API36 final evidence persistence")
    if persisted.returncode!=0:
        try:
            out.unlink()
        except OSError:
            pass
        fail("durable API36 final evidence persistence failed: "+(persisted.stderr or persisted.stdout).strip())

    print(f"API36_FINALIZED_PERSISTED output={out}")

if __name__=="__main__":
    main()
