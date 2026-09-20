#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
WIN=ROOT/"tools/run_api36_same_apk_windows.ps1"
HARNESS=ROOT/"ci/api36_same_apk_from_p5.sh"
TEMPLATE=ROOT/"tools/api36_make_visual_review_template.py"
FINALIZER=ROOT/"tools/finalize_api36_same_apk_receipt.py"
CONTRACT=ROOT/"tools/api36_same_apk_contract_check.py"

def fail(msg):
    print("API36_EXECUTION_GATE_FAIL: "+msg,file=sys.stderr)
    raise SystemExit(1)

def req(text,needle,label):
    if needle not in text:
        fail(f"{label}: missing {needle}")

def forbid(text,needle,label):
    if needle in text:
        fail(f"{label}: forbidden {needle}")

def main():
    for p in (WIN,HARNESS,TEMPLATE,FINALIZER,CONTRACT):
        if not p.is_file(): fail(f"missing {p.relative_to(ROOT)}")
    w=WIN.read_text(encoding="utf-8")
    h=HARNESS.read_text(encoding="utf-8")
    t=TEMPLATE.read_text(encoding="utf-8")
    f=FINALIZER.read_text(encoding="utf-8")
    c=CONTRACT.read_text(encoding="utf-8")

    required_windows=(
        "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734",
        "system-images;android-36;google_apis_playstore;x86_64",
        "commandlinetools-win-15859902_latest.zip",
        "90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a",
        "microsoft-jdk-17-windows-x64.zip",
        ".sha256sum.txt",
        "android-sdk-license",
        "-accel-check",
        "Hardware acceleration is unavailable; software-emulated API36 is rejected.",
        "SOS_API36_COMPAT_EXACT",
        "-accel','on",
        "-wipe-data",
        "api36_same_apk_from_p5.sh",
        "Visual review remains REVIEW_REQUIRED; no API36 PASS is claimed yet.",
    )
    for x in required_windows: req(w,x,"Windows executor")
    for x in ("--licenses","-accel','off","API36_CONTRACT_PASS","API36_FINALIZED output="):
        forbid(w,x,"Windows executor")

    required_harness=(
        "p5_receipt_contract_check.sh",
        "git diff --quiet",
        "p5-prerequisite",
        'QEMU="$(adb shell getprop ro.kernel.qemu',
        '[ "$SDK" = "36" ]',
        'targetSdk=36',
        "android.permission.SEND_SMS",
        '[ "$SEND_SMS" = "denied" ]',
        "check_android16_ui_readiness.py",
        "com.android.internal.systemui.navbar.gestural",
        "com.android.internal.systemui.navbar.threebutton",
        "enable-exclusive --category",
        '^\[x\][[:space:]]+$overlay$',
        "api36-predictive-back.mp4",
        "input swipe 2",
        "input keyevent 4",
        "font_scale 2.0",
        "Night mode:[[:space:]]*yes",
        "FATAL EXCEPTION",
        "ANR in app",
        "ONE_PRESS_SMS_DISPATCH_REQUESTED|ONE_PRESS_SMS_RESULT=OK",
        '"realSmsSent":False',
        "api36_make_visual_review_template.py",
        "API36_AUTOMATED_RUNTIME_PASS",
    )
    for x in required_harness: req(h,x,"runtime harness")
    forbid(h,"pm grant","API36 SEND_SMS grant")
    forbid(h,"sendTextMessage","API36 direct SMS")
    forbid(h,"API36_CONTRACT_PASS","runtime false final PASS")

    for x in (
        "predictiveBackTransitionUsable","edgeToEdgeGesturalSafe",
        "edgeToEdgeThreeButtonSafe","largeFont200Readable","darkModeUsable",
        "api36-predictive-back.mp4","runtimeSha256",
        '"result":"REVIEW_REQUIRED"',
    ): req(t,x,"visual template")

    for x in (
        '"result":"PASS"','"api36Pass":True',"runtimeSha256",
        "visualReviewSha256","p5-prerequisite","visual criterion not PASS",
    ): req(f,x,"finalizer")

    for x in (
        "runtimeSha256","visualReviewSha256","p5-prerequisite",
        "visual evidence hash mismatch","canonical P5 prerequisite rejected",
        "checks.realSmsSent != false",
    ): req(c,x,"final contract")

    print("API36_EXECUTION_GATE_PASS")

if __name__=="__main__":
    main()
