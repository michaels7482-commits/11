#!/usr/bin/env python3
from pathlib import Path
s=Path(__file__).with_name("api36_physical_night_collector_windows.ps1").read_text(encoding="utf-8")
required=[
 "00:30-05:00",
 "R5CTB26VQ3R",
 "SM-S901E",
 "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734",
 "app.lomehakim.sos/app.lomehakim.pilot.LauncherActivity",
 "pm revoke $Pkg android.permission.SEND_SMS",
 "pm grant $Pkg android.permission.SEND_SMS",
 "finally{",
 "COLLECTED_PENDING_VISUAL_REVIEW",
 "automaticFinalPass=$false"
]
for x in required:
    assert x in s, x
forbidden=[
 "QuickHelpActivity",
 "MainActivity.ACTION_RED",
 "SmsManager",
 "sendTextMessage",
 "sendMultipartTextMessage",
 "smsto:",
 "wa.me/",
 "geo:",
 "ACCESS_FINE_LOCATION",
 "ACCESS_COARSE_LOCATION",
 "result=\"PASS\"",
 "status=\"PASS\""
]
for x in forbidden:
    assert x.lower() not in s.lower(), x
revoke_i=s.index("pm revoke $Pkg android.permission.SEND_SMS")
first_start_i=s.index("StartHome\n  Shot")
assert revoke_i < first_start_i
finally_i=s.index("finally{")
grant_i=s.index("pm grant $Pkg android.permission.SEND_SMS")
assert finally_i < grant_i
print("API36_NIGHT_COLLECTOR_CONTRACT_PASS")
