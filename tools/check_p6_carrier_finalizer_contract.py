#!/usr/bin/env python3
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
FINALIZER=ROOT/"tools/finalize_p6_carrier_acceptance.ps1"
RECEIPT=ROOT/"tools/check_p6_carrier_receipt.py"

def fail(msg):
    print("P6_CARRIER_FINALIZER_GATE_FAIL: "+msg,file=sys.stderr)
    raise SystemExit(1)

def require(text,needle,label):
    if needle not in text:
        fail(f"{label}: missing {needle}")

def forbid(text,needle,label):
    if needle in text:
        fail(f"{label}: forbidden {needle}")

def main():
    if not FINALIZER.is_file(): fail("finalizer missing")
    if not RECEIPT.is_file(): fail("receipt validator missing")
    f=FINALIZER.read_text(encoding="utf-8")
    r=RECEIPT.read_text(encoding="utf-8")

    for needle,label in (
        ("[int]$WaitSeconds = 300","five-minute explicit-action window"),
        ("P6_STATUS.txt","pre-carrier status"),
        ("P6_SEND_SMS_GRANTABILITY.txt","hard-restricted grantability evidence"),
        ("physical_installed_exact_apk_verified=1","exact APK physical proof"),
        ("installer_identity_verified=1","installer proof"),
        ("send_sms_grantability_verified=1","grantability proof"),
        ("send_sms_held_verified=1","held-state proof"),
        ("carrier_sms_acceptance_verified=0","pre-carrier truth boundary"),
        ("ONE_PRESS_SMS_DISPATCH_REQUESTED","dispatch marker"),
        ("ONE_PRESS_SMS_RESULT=OK","sent callback marker"),
        ("ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT","uncertain fail-closed marker"),
        ("ONE_PRESS_SMS_RESULT=FAILED_CODE_","failure fail-closed marker"),
        ("ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1","resend rejection marker"),
        ("System.Windows.MessageBox","one-click recipient confirmation"),
        ("MessageBoxButton]::YesNo","recipient yes/no boundary"),
        ('Read-Host "Type RECEIVED only after the recipient confirms receipt"',"recipient confirmation fallback"),
        ("recipientReceiptOperatorConfirmed=$true","receipt confirmation binding"),
        ("realSmsSent=$true","real-SMS truth binding"),
        ("check_p6_carrier_receipt.py","receipt validator invocation"),
    ):
        require(f,needle,label)

    # The finalizer is an observer/orchestrator, never a synthetic RED clicker or
    # direct SMS sender. The human presses RED once on the physical phone.
    for needle,label in (
        ("input tap","ADB synthetic RED tap"),
        ("input touchscreen","ADB synthetic touch"),
        ("sendTextMessage","direct SMS API"),
        ("am start -n app.lomehakim.sos/app.lomehakim.pilot.QuickHelpActivity","internal activity bypass"),
        ("pm grant app.lomehakim.sos android.permission.SEND_SMS","duplicate grant mutation"),
    ):
        forbid(f,needle,label)

    for needle,label in (
        ('"duplicateDispatchCount":1',"single dispatch contract"),
        ('"realSmsSent":True',"real SMS contract"),
        ('"recipientReceiptOperatorConfirmed":True',"recipient confirmation contract"),
        ('log.count("ONE_PRESS_SMS_DISPATCH_REQUESTED") != 1',"single dispatch evidence"),
        ('log.count("ONE_PRESS_SMS_RESULT=OK") != 1',"single OK evidence"),
        ('"ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT"',"uncertain rejection"),
        ('"ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1"',"resend rejection"),
        ('P6_FINAL_INSTALLED_BASE.apk',"final installed APK hash binding"),
    ):
        require(r,needle,label)

    print("P6_CARRIER_FINALIZER_GATE_PASS")

if __name__=="__main__":
    main()
