# רמזור SOS — FINAL VISUAL RC APPROVAL SPEC

Status: DRAFT FOR MICHAEL APPROVAL — NOT PRODUCT CODE
Purpose: approval gate before any visual/product change.
Current frozen APK remains unchanged until explicit visual approval.

## A. כיוון חזותי נעול
- מסך הבית נשאר רמזור פשוט, גדול וברור.
- שלושת הצבעים הם מרכז המוצר ולא תפריט משני.
- כפתורים/אזורים גדולים מאוד, ברורים גם במצוקה וב-200% font.
- עברית RTL מלאה.
- ללא הבהוב.
- dark mode + light mode.
- כל מצב חייב להיות מובן גם ללא הסתמכות על צבע בלבד: אייקון + טקסט + צבע.
- אין עומס של אפשרויות במסך החירום.

## B. מסך הבית המוצע לאישור
1. אזור עליון:
   - "לא מחכים לקצה"
   - שורת משנה קצרה: "לחיצה אחת כשאין מילים"
2. גוף מרכזי:
   - 🟢 "משהו מתחיל לעלות"
   - 🟡 "קשה לי עכשיו"
   - 🔴 "צריך עזרה עכשיו"
   כל אחד ככפתור גדול נפרד, עם תיאור קצר מתחת.
3. מתחת לרמזור:
   - אזור "לכתוב משהו" זמין תמיד.
   - הוא אינו שולח דבר בעצמו.
   - הטקסט יכול לשמש כהערה מקומית או להיכנס להודעה המוכנה רק לאחר בחירה מפורשת.
   - אפשרות עיצוב: כרטיס כתיבה על רקע שקט/מתחלף, בלי לגרוע מנראות הרמזור.
4. תחתית:
   - "האנשים שלי"
   - "הודעות"
   - "עוד עזרה"
   - "הגדרות/פרטיות"
   אפשר כ-bar פשוט או כפתור "עוד עזרה והגדרות", לפי בדיקת צפיפות ב-200%.

## C. כלל כתיבה
דרישת Michael: תמיד תהיה דרך לכתוב.
לכן Final Visual RC חייב לכלול לפחות אחת מהאפשרויות הבאות, בלי להפוך אותה לחסם:
- שדה "רוצה להוסיף כמה מילים?" במסך הבית;
- או action קבוע "כתוב משהו" שמעלה sheet;
- או כרטיס רקע/פתק שנשמר מקומית.

ההתנהגות המועדפת:
- טקסט נשמר מקומית בלבד כברירת מחדל.
- לחיצה על צבע אינה שולחת את הטקסט אוטומטית.
- במסך האישור לאדם הנבחר מופיעה בחירה מפורשת: "צרף את מה שכתבתי".
- ב-SOS one-tap לא מוסיפים טקסט חופשי חדש אוטומטית; משתמשים בהודעת SOS שנקבעה בזמן רגוע, כדי לשמור על לחיצה אחת ויעד/מסר דטרמיניסטיים.

## D. מפת האינטראקציה המוצעת
HOME
- GREEN -> בחירת אדם ירוק -> מסך פעולה -> WhatsApp / SMS / חיוג.
- YELLOW -> בחירת אדם צהוב -> מסך פעולה -> WhatsApp / SMS / חיוג.
- RED -> QuickHelp / one-tap לפי ההגדרה הקיימת.
- WRITE -> עריכת טקסט מקומי; אין dispatch.
- PEOPLE -> ניהול המעגל.
- MESSAGES -> הודעות מוכנות.
- MORE -> peer support / קווי סיוע / פרטיות / נגישות.

GREEN/YELLOW ACTION
- מציג מי נבחר.
- מציג הודעה מוכנה.
- מציג טקסט חופשי אם קיים, עם checkbox מפורש לצירוף.
- שום דבר אינו יוצא לפני בחירת channel.

RED / QUICK HELP
- אם one-tap configured: שומר את semantics הקיימים; אין מסך חדש שמעכב את הלחיצה.
- אם לא configured: בחירת אדם אדום + channel.
- כל fallback נשאר לאותו יעד קנוני.

## E. מסכים/מצבים שחייבים לקבל הדמיה לפני נעילה
1. Home — light.
2. Home — dark.
3. Home — 200% font.
4. Home — עם טקסט מקומי כתוב.
5. Green selected / person selection.
6. Yellow selected / person selection.
7. Red / Quick Help ללא one-tap.
8. Red / one-tap configured.
9. SEND_SMS denied fallback.
10. SMS confirmed failure.
11. SMS uncertain timeout.
12. duplicate-send prevented.
13. People manager.
14. Add person manual.
15. Contact edit + color assignments.
16. Prepared messages.
17. One-tap target selection.
18. One-tap consent.
19. Permission denied setup result.
20. Support/emergency hub.
21. Privacy.
22. private-data locked.
23. secure-reset confirmation.
24. Widget configuration.
25. Widget home-screen state.

## F. Gate לפני שינוי מוצר
לא משנים `app/src` עד שיש:
- approval board מלא;
- מפת כפתורים;
- הדמיית light/dark/200%;
- סימון ברור של כל action;
- בדיקת שאין מסך/מצב קיים שנעלם;
- אישור Michael על המראה.

לאחר אישור:
Visual RC חדש הוא שינוי מוצר נפרד ולכן עובר מחדש P4 -> P5 -> P6. ה-APK הנוכחי אינו מוחלף בדיעבד.

## G. סדר שילוב קנוני — מתי מכניסים מה

### G0 — עכשיו, בזמן P5 של ה-APK הקפוא
מותר:
- חקר, מיפוי, הדמיות, interaction map, copy, נגישות ובדיקת עקביות.
- שמירת כל רעיון ב-ledger הזה.
- הכנת approval board מלא.

אסור:
- שינוי `app/src`.
- שינוי הרשאות/Manifest.
- שינוי התנהגות RED.
- הכנסת Location / Push / Backend / Torch / auto-retry.
- כל שינוי שעלול ליצור APK אחר במקום ה-APK הקנוני שכבר עבר P4.

הסיבה: run הקנוני של P5 חייב להמשיך לבדוק את אותו artifact, בלי self-inflicted reset.

### G1 — מיד אחרי P5 PASS של ה-APK הקפוא
- מבצעים P6 פיזי/SIM על אותו APK בדיוק.
- לפני SMS אמיתי מוכיחים installer route + יכולת החזקה בפועל של `SEND_SMS`; אין הנחה שסיידלואד רגיל מספיק.
- לא מערבבים בשלב הזה את העיצוב החדש עם ה-baseline evidence.

### G2 — אחרי סגירת P6 baseline
מכינים Final Visual RC כמוצר חדש ונפרד:
- Home Light / Dark / 200%.
- כל 25 המצבים שבסעיף E.
- מפת כל כפתור -> יעד -> מצב אמת.
- "לכתוב משהו" זמין תמיד.
- שמירה על RED one-tap semantics ללא מסך ביניים חדש שמעכב חירום.

### G3 — רק אחרי שהמראה הסופי הוצג למיכאל ואושר
- פותחים product branch ייעודי ל-Visual RC.
- מיישמים רק את מה שסווג ADOPT/NEXT VISUAL RC.
- מריצים preflight/Red Team מחדש.
- בונים artifact חדש ועוברים מחדש P4 -> P5 -> P6.
- ה-APK הישן נשמר כ-baseline evidence ואינו "מתעדכן" בדיעבד.

### G4 — פיצ'רים שמרחיבים משטח הרשאות/רשת
Location / Push / paired responders / backend / auto-ack הם artifact עתידי נפרד:
- permission/privacy/data-safety review;
- threat model;
- cost/reliability review;
- visual approval חדש;
- P4 -> P5 -> P6 חדש.
הם אינם נדחפים לתוך Visual RC רק משום שהם רעיונות טובים.

## H. Idea Ledger — שום רעיון לא הולך לאיבוד

| רעיון | החלטה | מתי | הערה מחייבת |
|---|---|---|---|
| רמזור גדול כמרכז המסך | ADOPT | NEXT VISUAL RC | שלושת המצבים נשארים הליבה |
| "לא מחכים לקצה" + "לחיצה אחת כשאין מילים" | ADOPT | NEXT VISUAL RC | copy קצר, לא מטיף |
| צ'קלקה/Beacon ויזואלי | ADOPT WITH GUARDRAIL | NEXT VISUAL RC | סטטית ב-idle; ללא הבהוב |
| Light + Dark | ADOPT | NEXT VISUAL RC | שניהם עוברים 200% font |
| צבע + אייקון + טקסט | ADOPT | NEXT VISUAL RC | צבע לעולם לא הסמן היחיד |
| אזור "לכתוב משהו" תמיד זמין | ADOPT | NEXT VISUAL RC | local by default; never auto-dispatch |
| רקעים/כרטיס כתיבה מתחלפים | ADOPT WITH GUARDRAIL | NEXT VISUAL RC | רקע שקט; contrast נשמר; לא מסתיר רמזור |
| "האנשים שלי" | ADOPT | NEXT VISUAL RC | private circle נפרד מתמיכה רשמית |
| הודעות מוכנות | ADOPT | NEXT VISUAL RC | ניתנות לעריכה בזמן רגוע |
| Green/Yellow user-mediated | KEEP | BASELINE + NEXT RC | אין direct send אוטומטי |
| Red one-tap ליעד פרטי שנבחר מראש | KEEP | BASELINE + NEXT RC | אין recipient substitution |
| אמת במצב שליחה | KEEP | ALL | לא כותבים "נמסר/נקרא/עזרה בדרך" בלי evidence |
| משוב מישושי בלחיצת RED | PARK FOR VISUAL RC | AFTER BASELINE P6 | רק predefined/action-oriented; מכבד הגדרות מערכת |
| לחיצה רציפה 3 שניות על SOS | PARK / NOT APPROVED | FUTURE REVIEW | עלול לעכב פעולת חירום; לא נכנס בלי בדיקת UX מפורשת |
| חלון ביטול 5 שניות | PARK / NOT APPROVED | FUTURE REVIEW | לא מעכבים alert ראשי כברירת מחדל |
| Flash/Torch | PARK / NOT APPROVED | FUTURE REVIEW | לא baseline; דורש הצדקה ונגישות |
| GPS/Location | FUTURE ARTIFACT | AFTER VISUAL RC | RED-only, one-shot, foreground, opt-in; alert לא מחכה למיקום |
| Push לאנשים מחוברים | FUTURE ARTIFACT | AFTER VISUAL RC | דורש backend, pairing, privacy + truth states |
| Human ACK ("קיבלתי") | FUTURE ARTIFACT | WITH PUSH | רק פעולה מפורשת של responder |
| בחירת SIM אוטומטית | REJECT BASELINE | NOT PLANNED | אין silent SIM substitution |
| auto-resend | REJECT BASELINE | NOT PLANNED | retry רק בפעולה מפורשת |
| תמיכה רשמית/עמותות | KEEP SEPARATE | NEXT VISUAL RC | לעולם לא מתערבב אוטומטית במעגל הפרטי |
| 100/101 | KEEP AS DIALER ACTION | NEXT VISUAL RC | baseline ללא CALL_PHONE direct |
| התאמת צבעים למשתמש | ADOPT WITH GUARDRAIL | NEXT VISUAL RC | semantic colors נשארים מובחנים ונגישים |

## I. Guardrails עיצוביים/טכניים נעולים

- Android 16 / targetSdk 36: ה-UI חייב להיות edge-to-edge safe; אין להסתמך על opt-out.
- Back navigation: כל מסכי Visual RC חייבים לעבוד עם Predictive Back APIs ולא עם הנחות ישנות על `onBackPressed`.
- Touch targets: מינימום 48dp לכל control אינטראקטיבי; בכפתורי הרמזור היעד בפועל גדול משמעותית.
- Contrast: טקסט קטן נשמר לפחות 4.5:1; אין שילוב צבעים שמחליש RED/YELLOW/GREEN.
- Haptics: אם יאושר, משתמשים ב-`HapticFeedbackConstants`/predefined effects; לא waveform "מזמזם" ארוך.
- `SEND_SMS`: נשאר permission מסוכן + hard-restricted; P6 חייב להוכיח installer allowlist/held state בפועל לפני SMS carrier אמיתי.
- אין Internet/Location/Microphone/Notifications ב-baseline רק בשביל "נוחות עיצובית".
- שום טקסט חופשי לא מצטרף אוטומטית ל-RED one-tap.
- שום visual polish לא רשאי להסתיר failure/fallback/uncertain/duplicate-guard states.

## J. Definition of Ready ל-Visual Approval Package

החבילה שמוצגת למיכאל לפני שינוי מוצר חייבת להיות יחידה ומלאה:
1. Home Light.
2. Home Dark.
3. Home 200%.
4. Home + writing card populated.
5. GREEN selected.
6. YELLOW selected.
7. RED not configured.
8. RED configured.
9. SEND_SMS denied fallback.
10. SMS confirmed failure.
11. SMS uncertain timeout.
12. Duplicate-send prevented.
13. People manager.
14. Manual person add.
15. Contact edit + level assignments.
16. Prepared messages.
17. One-tap target selection.
18. One-tap consent.
19. Permission-denied setup result.
20. Support/emergency hub.
21. Privacy.
22. Private-data locked.
23. Secure-reset confirmation.
24. Widget configuration.
25. Widget home state.

לכל מצב מצורפים:
- screenshot/mockup;
- שם ה-control;
- tap result;
- destination screen/action;
- האם יש dispatch;
- recipient;
- channel;
- truth state;
- fallback;
- accessibility note;
- baseline / next RC / future classification.

ה-Gate נשאר: אין product mutation עד שהחבילה הזאת מוצגת ואושרת חזותית.

