#!/usr/bin/env python3
from pathlib import Path

home=Path("app/src/main/java/app/lomehakim/pilot/HomeActivity.java").read_text(encoding="utf-8")
strings=Path("app/src/main/res/values/strings.xml").read_text(encoding="utf-8")

required_home=[
    'label("לא נשארים לבד."',
    'label("שלושה מצבים. דרך קצרה לאדם הנכון."',
    'buildStaticBeacon()',
    '"קשר אנושי עכשיו"',
    '"מעגל תמיכה"',
    '"מצב חירום"',
    '"לא צריך לחכות שיהיה יותר קשה"',
    '"קשה עכשיו? מרחיבים את המעגל"',
    '"צריך עזרה עכשיו"'
]
for x in required_home:
    assert x in home, x

# The old large-text branch that hid the checklaka must be gone.
assert 'if (!largeText) {\n            shell.addView(buildStaticBeacon());' not in home

for old in [
    '"משהו מתחיל לעלות"',
    '"אני רוצה קשר מוקדם"',
    '"אני צריך קשר בהקדם"'
]:
    assert old not in home, old

assert '<string name="app_name">רמזור בולנס</string>' in strings
print("SOS_POST_FROZEN_HOME_VISUAL_COPY_CONTRACT_PASS")
