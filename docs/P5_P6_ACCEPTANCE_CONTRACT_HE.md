# SOS — חוזה מעבר P5 → P6

מסמך controller בלבד. אינו משנה product/runtime.

## עיקרון
P5 ו-P6 אינם builds חדשים. שניהם חייבים לצרוך את אותו APK שאושר ב-P4, באמצעות SHA-256 binding רציף:

`P4 independent receipt → P5 receipt → P6 physical receipt`

## P5 receipt — שדות חובה
- `result = PASS`
- `p5Pass = true`
- `apkSha256 = <64-hex>` — SHA-256 של ה-APK שאושר ב-P4
- `p4ReceiptSha256 = <64-hex>` כאשר זמין
- `emulatorSerial` / environment identity
- install/launch result
- one-press/safety result
- permission/fallback result
- crash/log result

P5 אינו רשאי לייצר APK חלופי.

## P6 preflight — שדות/בדיקות חובה
- P5 receipt קיים ו-PASS
- APK קיים וה-SHA256 שלו זהה ל-`apkSha256` ב-P5 receipt
- בדיוק מכשיר Android פיזי מורשה אחד
- emulator/virtual device rejection
- SIM state READY
- package install/launch PASS
- no immediate crash/ANR

## P6 carrier gate
P6 אינו PASS אוטומטי לאחר install/launch. נדרש אירוע carrier/SMS פיזי אמיתי ותצפית/receipt על התנהגות המוצר ברשת סלולרית. עד אז:
- `result = PARTIAL_PASS`
- `p6_pass = 0`
- `carrier_sms_acceptance_verified = 0`

רק לאחר carrier/SMS acceptance בפועל ניתן ליצור receipt סופי עם `p6_pass = 1`.

## Fail-closed
כל mismatch ב-hash, receipt חסר, emulator, SIM לא READY, יותר ממכשיר אחד, install failure, crash/ANR או ambiguity עוצר P6. אין infer, אין legacy APK, אין rebuild, אין bypass.
