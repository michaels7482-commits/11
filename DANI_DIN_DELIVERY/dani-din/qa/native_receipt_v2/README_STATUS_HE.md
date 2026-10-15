# דני־דין V101 — חיזוק אימות קבלות (מועמד QA בלבד)

עדכון: 15.10.2026. בעל הסמכות היחיד: מיכאל שמידט. זהו רכיב התייחסות מבודד לענף המחקר והבדיקות במאגר הקיים, **לא** התקנה או החלפה של שירות V101.

## מה נבנה בפועל

- `receipt_authority_v2.py`: פרוטוקול קבלה חתומה HMAC-SHA256 עם הפרדת תחומים, זהות משימה ועבודה, owner approval, device, writer holder, fencing token, idempotency, audit event, SHA-256 תוצר ותוצאה, תוקף, nonce וגרסת מפתח.
- `consume_once`: רישום חד־פעמי בתוך transaction קיים בטבלת SQLite ייעודית עם אילוצי UNIQUE למניעת כפילויות. יצירת הסכמה דורשת את כותב המיגרציה היחיד.
- `verify_persisted_after_restart`: בדיקה לקריאה בלבד של קבלה שמורה, ללא הרצת פעולה מחדש וללא שינוי סטטוס.
- `test_receipt_authority_v2.py`: 18 מבחנים עצמאיים על SQLite זמני ועל חותמת קובץ בדיקת מקור V101 אמיתי וקיים (לא נתונים אישיים). מפתח הבדיקה זמני ולא נשמר.
- `receipt_chain_static_QA.json`: מיפוי התלות המדויק במנוע המותקן. הנתיבים והחתימות במקור הבדיקה.

## אמת מצב QA

הרצה ראשונה במחשב: 17 מבחנים עברו, שגיאת ניקוי אחת במערכת הקבצים של Windows. קוד cleanup תוקן, אך הרצה חוזרת באותו ממשק נחסמה לפני ביצוע. לכן מצב `QA_PENDING_RERUN`, **לא** `QA_PASS`, אף שהקוד מועבר בענף לצורך בדיקה נוספת.
לא אומתה חתימה של כותב LIVE, לא אומת session בעלים, ולא הודגם ביצוע nonfixture או recovery אוטומטי. פריסת LIVE **חסומה**.

## תחומי האחריות לשילוב

כותב ENGINE-101 הקיים בלבד יבחן התאמה למסד ולמקור `sourceRev`, מפתח חתימה מגודר ב־SecretStore, וניפוק חתימה רק אחרי פעולה אמיתית מאושרת. יש לחבר **יחד** את `DetectiveFramework.record_result`, `verify_receipt`, `Engine.recover`, `TruthLedger.mission_checks`, `sovereign_queue_binding`, `sovereign_dispatch`, נעילת worker, STOP ו־PinnedArtifact, לצד מדיניות תאימות לקבלות היסטוריות; לעולם לא לחתום בדיעבד על רשומות ישנות או לסמן DONE ללא הוכחת תוצר.

QA עצמאי יבדוק SHA מדויק, מבחני שלילה למפתח/חתימה מזויפת/שינוי הרשאה/שינוי מכשיר/lease/fence/replay/STOP, 1:1 job-receipt-evidence, שחזור מבודד ו־rollback. רק אחר כך ניסוי LIVE יחיד בנתיב הבעלים המורשה: הוראה עברית → פעולה שימושית שאינה fixture → קובץ SHA/readback → קבלת עבודה חתומה → QA + ACK מקבל → התאוששות. אין לפנות לממשק פעולה שנדחה או לפתוח עובד/מנוע חדש.

## הוראות בעלים

ZERO-SPEND. ללא נגיעה בנייח תחת STOP, כונן D:/שירים, Chrome אישי, תמונות מקור או מסמכים משפחתיים/רפואיים. אין מיזוג לענף התקנה, אין פרסום או חיוב, אין קידום אוטומטי של 999 הצעות. `SENT`, `READBACK`, `WORKER_ACK`, `IMPLEMENTED`, `VERIFIED` הם מצבים נפרדים. מקור המצב הראשי ב־Google Drive CURRENT SYNC ובמשימות Asana הקיימות.

## תיקון FAIL-CLOSED להתאוששות — 15.10.2026

בהוראת OWNER הוסף תיקון קוד ממוקד **בענף QA הקיים בלבד**:
- `receipt_authority_v2.py` נבדק לאחר commit `3e034f584a41d9b6440418ac44870758427a9d63`: `verify_persisted_after_restart` אינו מסתפק ב-HMAC ובקבלת SQLite; מחייב גם job.status=DONE, binding.state=DONE, approval.status=EXECUTED והקשר mission/approval/device/holder/fence/idempotency בטבלת SQLite הקיימת. בדיקה היסטורית עם job=RUNNING אינה עוד יעד קבלה חיובי.
- `test_receipt_authority_v2.py` קיבל ארבע בדיקות שלילה נוספות ב-commit `682e8302edc51b5a69b701af97d71927d28f6c58`: קבלה לפני COMMIT סופי; משימה שנפתחה מחדש; שינוי זהות/lease-fencing; ביטול אישור אחרי commit. מספר הבדיקות בקובץ כעת 22 (לא תוצאת ריצה).
- בוצעה קריאת GitHub חוזרת אחרי שני העדכונים, blob SHA קוד `ee68f2feb699a5755572fa5289334125c4628d17`, blob SHA בדיקות `da86fbc78a76d41e2046038ae42501eb76da741d`.
- ניסיונות כתיבה ל-Asana ויצירת סביבת QA במחשב נבלמו בבקרת כלי; לא נעקפו. לכן `TEST_RESULT=NOT_RUN`, `INDEPENDENT_QA_ACK=PENDING`, `LIVE_INTEGRATION=NO`, `E2E=OPEN`.
- זהו תיקון אי־אישור שגוי ב-recovery; לא פותר בפני עצמו שילוב signer/SecretStore/TruthLedger, עדות COMMIT עצמאית או תיקון של כל דרישות משימת ENGINE-101. אין להשתמש ב-commit כהרשאת deploy.

**נתיב להמשך:** כותב ENGINE-101 המורשה יאמת sourceRev+owner STOP+lease, יריץ על exact SHA את הבדיקות החדשות בסביבת Windows מבודדת עם readback/rollback, יקבל QA עצמאי ורק אז יבחן merge/התקנה הפיכה ומבחן E2E מורשה. נייח STOP, כונן D והשירים מוגנים. Zero-Spend.
