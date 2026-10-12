# דני־דין 101 — לקחי משתמשים אמיתיים → שערי שחרור מחייבים
**12.10.2026 | נספח מחקר וביצוע ל־AUTONOMY_EXECUTION_MASTER_HE_20261012.md | SOURCE_STAGED, לא פריסה**

## החלטת הבנייה
אותו מנוע V101, אותו מאגר, תור ומשימות קיימים. אין הקמת Roo Code כמנוע חלופי, אין רכישת מפתח OpenRouter, אין CDP ‏9222 בפרופיל Chrome אישי, ואין פתיחת שרת ציבורי. הרחבות מקומיות מוחזקות בענף `fix/v101-local-process-recovery-20261012` עד גיבוי, מבחני Windows ו־single-writer integration. ייעודן להפחית תלות ב־Desktop Commander/Git/מודל חיצוני, לא לטעון שכבר הוסרה תלות ברשת.

## מקורות ניסיון אנושי (דיווח מקור, לא הוכחת גורם אצלנו)

| דיווח אנושי והקשר | כשל שמאמצים כמבחן | השפעה על דני־דין |
|---|---|---|
| Roo Code, התיעוד הרשמי: סגירת כל המוצרים ב־15.05.2026, כולל הרחבה, Cloud ו־Router; פרויקט מאורכב | ספק תוכנה יכול להיסגר, גם אם ״מפתח אחד״ נשמע עצמאי | אל תמליץ להתקין Roo או לקנות מנוי/קרדיטים כמסלול חובה; שמור Backend נייד |
| GitHub Browser Use #5048, משתמש Windows ‏16.06.2026 | ניתוק CDP/WebSocket והשהיית פעולות אף כשהדפדפן עצמו קיים | העדף Playwright Chromium launch/context זמני; נהל timeout, קריסת תהליך, קבלה ותיעוד |
| GitHub Browser Use #1275, משתמש ‏02.04.2025 | לולאת ניסיון חוזר אינסופית לאחר נפילת CDP | ספירת ניסיונות עמידה, מגבלת זמן, סטטוס UNCERTAIN/WAITING, לא שיגור חוזר של פעולה עם השפעה |
| GitHub Roo Code #10675, משתמש ‏13.01.2026 | בקשה שנשלחת בעת הרצת פקודה אינה נכנסת לתור | קודם COMMIT לעמידות, אחר כך ACK; אימות מספר אירועי מקור, בקשה וקבלה |
| Reddit r/LocalLLaMA, שרשור ‏18.04.2026 | מודלים מקומיים הצהירו שיצרו קובץ כשהוא לא קיים, או נתקעו בלולאה | DONE רק אחרי path/hash/readback + בודק בלתי תלוי; מודל קטן אינו סמכות ביצוע |
| Reddit r/LocalLLaMA, דיון ‏25.02.2026 | הסוכן מאבד זיכרון/תזמון עם סיום שיחה | מקור אמת SQLite/אירועי owner, לא Memory של הצ׳אט; בדיקת חידוש משימה אחרי ניתוק |
| Playwright תיעוד רשמי | context מבודד אכן מפריד עוגיות, אך route() עלול לפספס תעבורת Service Workers | context חדש, service_workers=block, deny downloads; אין להציג BrowserContext כ־OS sandbox או הבטחת בידוד כל תעבורה |

### קישורים ומעמד
1. Roo Code sunset (רשמי): https://github.com/RooCodeInc/Roo-Code-Docs/blob/main/docs/sunset.md
2. Browser Use Windows CDP user report: https://github.com/browser-use/browser-use/issues/5048
3. Browser Use infinite loop user report: https://github.com/browser-use/browser-use/issues/1275
4. Roo lost queue user report: https://github.com/RooCodeInc/Roo-Code/issues/10675
5. Reddit failed local tool calling: https://www.reddit.com/r/LocalLLaMA/comments/1sp631h/
6. Reddit persistent memory: https://www.reddit.com/r/LocalLLaMA/comments/1re897q/
7. Playwright browser contexts: https://playwright.dev/python/docs/api/class-browsercontext
8. Playwright Service Workers/network: https://playwright.dev/python/docs/network
9. Microsoft IgnoreNew: https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-multipleinstancespolicy-settingstype-element

## יישום שנבדק, לא משוער
**נץ:** נוסף `danidin/netz_dynamic_probe.py` כהרחבת QA *כבויה ומבודדת*, שלא מקבלת HTML/URL חיצוני. בדיקת Chromium עם JavaScript פעיל + לחיצה על רכיב בדף ניסוי עברי, בדיקת דחיית fetch בחלון sandbox, סשן חדש בלי עוגיות או פרופיל אישי, DOM וסקרינשוט בחתימות SHA256. בדיקה זו אינה מנוע browser-use חי לאתרים חיצוניים.

**מכשירים:** נוסף `danidin/device_heartbeat.py` עם HMAC חתום, מפתחות שונים לכל מחשב (בעת התקנה בלבד), תוקף קצר, device_uid/target מחייבים, stop flag ואימות replay מול אוסף nonce. חתימה מוכיחה החזקת מפתח בלבד — לא שזו חומרה נצפית, לא שקיימת גישה מרחוק, ולא שהפקודה בוצעה. טרם שולב שמירת nonce אטומית במסד הפעיל.

**בדיקה**: סביבת Linux QA מבודדת, לא הלפטופ של מיכאל: `python -m unittest discover -s tests`, 10/10 מבחנים, 0 שגיאות/דילוגים; בתוך אלה 1,000 ניסיונות אסורים של נץ (31 מסכות הרשאה שונות) ועוד 1,000 שינויי heartbeat לא מורשים (12 שדות). אלה 2,000 ניסיונות קלט, **לא 2,000 תרחישי ייצור ולא 30–50 עובדים רצים**. בדיקות קוד מקור וקריאה חוזרת דרך GitHub בוצעו. קבלת נץ: `docs/evidence/NETZ_QA_RECEIPT_20261012.json`. בדיקות Windows 2 מחשבים, outage, restart ו־30 ימים NOT_RUN.

## שער יחיד לקראת התקנה אחת
1. לאחד בזהירות ענפי פיתוח קיימים תחת תיאום המאסטר הראשי. לבלום שינוי ל־main עד review/test. לא להתקין review4 הקפוא.
2. מקור אמת אחד של writer על כל DB, nonce/lease/fencing עמיד, התנהגות STOP, ללא fallback אוטומטי לנייח וללא דליפת מפתחות/מדיה.
3. לבדוק נץ חי ברשת מוגנת ברמת מערכת הפעלה, WebSocket/WebRTC/redirect/localhost/LAN/SSR, פקודות JS זרות, טפסים, 2FA והרשאות. עד אז `NETZ_LIVE_READ=DISABLED` ו־`NETZ_LIVE_ACCOUNT=DISABLED`.
4. Windows E2E: שתי זהויות נפרדות; ניסוי חי של task → receipt → hash → disconnect → resume → replay without duplicate; גיבוי ושחזור לעותק מבודד; בדיקת מחשב נעול וישֵן. אין להסתמך על heartbeat בלבד.
5. להכין **חבילת מסירה אחת בלבד** הכוללת בדיקות טרום־התקנה, גיבוי ושחזור, תוצאת gate; אין להתקין את חבילת המקור בלי שה־gate הוכח.
6. אפס תשלום/קרדיטים/Work/תוספים חדשים; 50 תפקידים הם שמות לוגיים עד קבלות ריצה של כל מבצע. אין לעקוף מכסות של פלטפורמה באמצעות תור מקומי.

## חסם פעיל ונקודת המשך
ב־12.10.2026 21:xx ישראל לפטופ MICHAEL-LAPTOP עדיין OFFLINE בערוץ Desktop Commander, וב־GitHub control/runtime פעימת החיים האחרונה מתאריך 9.10. בקשת בדיקה פגה ללא קבלת מכשיר. **לא הותקן בלפטופ דבר** במחזור זה. הנייח של OWNER מוגן ואינו יעד חלופי. בינתיים הושלם קוד ובדיקות QA במבודד, והמסירה תתועד ב־CURRENT SYNC + ENGINE-101. אין צורך במעורבות של מיכאל כעת; חזרת מכשיר אינה מובטחת מראש. אין הבטחה לאוטונומיה מלאה ב־13.10 ללא ראיות תשתית, התקנה ומבחני קבלה.
