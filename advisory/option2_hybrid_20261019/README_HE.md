# 👑 דני־דין — חלופה 2 עם הגנת חלופה 3 (מועמד 19.10.2026)

## מה קיים בפועל

`governor_v2.py` — קוד Python 3.10+ ללא חבילות צד ג׳, המממש ברמת candidate חוזה **כותב יחיד → כשל 429/קרדיט/ניתוק → עצירה מגודרת → נקודת המשך SHA → בונה גיבוי מבודד → QA → העברת lease מבוקרת**. מצב מקומי ב־SQLite WAL תחת `BEGIN IMMEDIATE`, שרשרת SHA לאירועים, ואיסור ספק בתשלום. הקוד אינו פונה לאינטרנט, אינו יוצר חשבון, אינו נוגע ב־Chrome ואינו פותח מנוע מתחרה.

`test_governor_v2.py` — בדיקות unit עצמאיות בציוד בדיקה בלבד, כולל תחרות בין שני בונים, תקופת lease, גידור כותב ישן, חיוב חסום, SHA שונה, QA חסר, יומן שנפגם, והשלמה עם קבלת נמען.

`ספר_הליבה_שכבות_על_חלופה_2_3.md` — 18 סעיפים כתוספת המיועדת לספר הקיים, עם מפת חוזה→קוד→פערי שילוב.

## שימוש בדגימה בטוחה (לא LIVE)

```powershell
python -m unittest -v test_governor_v2.py
python governor_v2.py --db .\candidate_TEST.sqlite create ENGINE-101
python governor_v2.py --db .\candidate_TEST.sqlite status ENGINE-101
python governor_v2.py --db .\candidate_TEST.sqlite verify
```

**אין להפעיל את `candidate_TEST.sqlite` כבסיס נתונים חדש של המנוע החי.** Codex בלבד משלב את הלוגיקה אל תוך מצב ה־V101 הקיים לאחר QA, בלי לשנות ROOT/CURRENT או משימות קיימות. גרסאות Windows עדיין לא עברו בדיקות ותקשורת Codex החיה לא אומתה במסגרת חבילה זו.

## קריטריונים ל־LIVE

1. בעלים ו־QA מאמתים קבצים מקוריים ונעילת כותב אחת במנוע המקורי.
2. External `owner_policy_receipt_sha` ו־`qa_receipt_sha` כאן הם רק SHA של מחרוזות עדות; לפני פריסה נדרש verifier עצמאי/חתום המזהה גם מקור, משימה וגרסה. אין להסיק שהמועמד מאמת את זהות החותם.
3. לאדם נשמר STOP, אין תשלום אוטומטי ואין שליחה חיצונית.
4. מתחברים אל Codex app-server / CLI דרך API מורשה בלבד. אין להסיק שהתקנת אפליקציית Codex לבדה תפעיל fallback.
5. יש מבחן נמען אמיתי `משימה→קוד/ארטיפקט→SHA→QA→עצירה→התאוששות→ACK` עם בדיקת אי־ביצוע כפול.
6. עד השלמת כל הסעיפים: CANDIDATE_QA_ONLY, NOT_LIVE.

## מקור מחקר ציבורי

OpenAI, 19.10.2026: Codex harness מציע `codex exec`, Codex SDK ו־app-server כנתיבים שונים; app-server מנהל שיחות מקומיות ואירועים. Codex app תומך ב־worktrees ובסוכנים במקביל, אך אין להסיק מכך שיש מנגנון אוטומטי להעברת חשבון או קרדיטים בין חברות שונות. מקורות: https://developers.openai.com/blog/codex-as-a-platform ; https://openai.com/index/introducing-the-codex-app/ .

## יעד שילוב בעל סמכות

`ENGINE-101` הקיים בלבד (Codex sole LIVE writer) + `QA34` עצמאי + `DRIVE52` לשימור המקור + `SUPSYNC20` לתיאום. משימת `SYNC-FABRIC-053` הקיימת ב־GitHub issue #35; בטיחות התקנה issue #37. אין לפתוח issue/branch/work queue כפולים ללא החלטת מפעיל הקוד היחיד.
