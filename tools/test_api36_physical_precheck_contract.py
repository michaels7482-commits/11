#!/usr/bin/env python3
from pathlib import Path
p=Path(__file__).with_name("api36_physical_final_precheck_windows.ps1")
s=p.read_text(encoding="utf-8")
required=[
 "R5CTB26VQ3R",
 "SM-S901E",
 'ExpectedSdk = "36"',
 "app.lomehakim.sos",
 "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734",
 "exactly one authorized physical adb device",
 "installed APK hash mismatch",
 "READ_ONLY_PRECHECK_NO_UI_NO_PERMISSION_CHANGE_NO_SMS",
 "Runtime UI matrix intentionally not executed by this precheck script."
]
for x in required:
    assert x in s, x
forbidden=[
 " shell am start",
 " shell input ",
 "monkey",
 "uiautomator",
 " settings put ",
 " pm grant ",
 " pm revoke ",
 "SmsManager",
 "QuickHelpActivity"
]
low=s.lower()
for x in forbidden:
    assert x.lower() not in low, x
print("API36_PHYSICAL_PRECHECK_CONTRACT_PASS")
