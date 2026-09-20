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
