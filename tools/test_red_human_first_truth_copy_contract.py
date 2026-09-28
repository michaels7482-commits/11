#!/usr/bin/env python3
from pathlib import Path
s=Path("app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java").read_text(encoding="utf-8")

required=[
  '"🔴 מצב חירום"',
  '"הפעל עזרה — SMS + WhatsApp מוכן"',
  '"הפעל עזרה ל־" + first.name',
  '"פעולה אחת תנסה לשלוח SMS, ובמקביל להכין WhatsApp לאותו אדם. שליחת WhatsApp מתבצעת בתוך WhatsApp."',
  '"בקשת העזרה כבר הופעלה. כדי למנוע SMS כפול, לא שולחים שוב אוטומטית."',
  '"שולח SMS ל־" + contact.name',
  'ONE_PRESS_DUPLICATE_PREVENTED',
  'ONE_PRESS_SMS_DISPATCH_REQUESTED',
  'ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT'
]
for x in required:
    assert x in s, x

for old in [
  '"שלח עזרה — SMS + WhatsApp"',
  '"פעולה אחת תנסה לשלוח SMS ולפתוח WhatsApp לאותו אדם. WhatsApp עדיין דורש את לחיצת השליחה שלו."',
  '"שולח SOS ל־" + contact.name'
]:
    assert old not in s, old

# Truthfulness: WhatsApp must remain a prepared/user-mediated handoff.
assert 'WhatsApp עדיין דורש' not in s or 'שליחת WhatsApp מתבצעת בתוך WhatsApp.' in s
assert 'openInstalledWhatsApp' in s
assert 'showSendUncertain' in s
print("SOS_RED_HUMAN_FIRST_TRUTH_COPY_CONTRACT_PASS")
