#!/usr/bin/env python3
from pathlib import Path
import json

def read(p): return Path(p).read_text(encoding="utf-8")

main=read("app/src/main/java/app/lomehakim/pilot/MainActivity.java")
home=read("app/src/main/java/app/lomehakim/pilot/HomeActivity.java")
quick=read("app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java")
strings=read("app/src/main/res/values/strings.xml")
org=json.loads(read("org-config/content-he.json"))
theme=json.loads(read("org-config/theme-he.json"))
gate=read("tools/release_gate_77.py")
qa=read(".github/workflows/qa-gates.yml")
visual=read("docs/SOS_VISUAL_FINAL_LOCK_2026-09-27.md")

assert org["product"]["name"]=="רמזור בולנס"
assert '<string name="app_name">רמזור בולנס</string>' in strings
assert 'PRODUCT_NAME = "רמזור בולנס"' in main
assert 'label("רמזור בולנס"' in home

for key,label in [("green","קשר אנושי עכשיו"),("yellow","מעגל תמיכה"),("red","מצב חירום")]:
    assert org["levels"][key]["title"]==label
    assert label in main
    assert label in home or (key=="red" and label in quick)
    assert label in gate

assert theme["sosBeacon"]["style"]=="static-red-blue"
assert theme["sosBeacon"]["flashing"] is False
assert theme["sosBeacon"]["animated"] is False
assert "buildStaticBeacon()" in home
assert 'if (!largeText) {\n            shell.addView(buildStaticBeacon());' not in home
assert "mandatory static red/blue emergency light-bar" in visual

assert len(org["levels"]["red"]["oneTapMessage"])<=60
assert "ONE_PRESS_DUPLICATE_PREVENTED" in quick
assert "ONE_PRESS_SMS_DISPATCH_REQUESTED" in quick
assert "ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT" in quick
assert "הפעל עזרה — SMS + WhatsApp מוכן" in quick
assert "שליחת WhatsApp מתבצעת בתוך WhatsApp." in quick

assert "! grep -q '\"halumbulance\"' \"$config\"" in qa
assert "! grep -q 'app.lomehakim.pilot.RED' app/src/main/res/xml/shortcuts.xml" in qa
assert 'android:targetClass="app.lomehakim.pilot.LauncherActivity"' in qa

old=[
 "משהו מתחיל לעלות",
 "אני רוצה קשר מוקדם",
 "אני צריך קשר בהקדם",
 "שלח עזרה — SMS + WhatsApp",
 "לחיצה אחת כשאין מילים",
 "soft-rescue-red"
]
joined="\n".join([main,home,quick,json.dumps(org,ensure_ascii=False),json.dumps(theme,ensure_ascii=False),gate,qa])
for x in old:
    assert x not in joined, x

print("SOS_HUMAN_FIRST_POST_FROZEN_CONSISTENCY_PASS")
