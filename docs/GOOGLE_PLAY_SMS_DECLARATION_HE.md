# Google Play — חבילת הצהרה ל־SEND_SMS

עודכן: 12.09.2026

מטרת המסמך: להכין מראש את המידע הנדרש להגשת האפליקציה "לא מחכים לקצה" ל־Google Play כאשר היא מבקשת את ההרשאה `android.permission.SEND_SMS`.

## סטטוס מדיניות

Google Play מגדיר הרשאות SMS כהרשאות מוגבלות/רגישות. עם זאת, ברשימת החריגים המותרים מופיע במפורש שימוש של **Physical safety / emergency alerts to send SMS** עם הרשאת `SEND_SMS`, כאשר שליחת ה־SMS היא פונקציונליות ליבה של האפליקציה ואין חלופה שנותנת את אותה יכולת בזמן חירום.

מקורות רשמיים לאימות לפני הגשה:
- https://support.google.com/googleplay/android-developer/answer/10208820
- https://support.google.com/googleplay/android-developer/answer/9214102
- https://support.google.com/googleplay/android-developer/answer/9859455

יש לאמת שוב את נוסח המדיניות סמוך לכל הגשה, משום ש־Google Play רשאי לעדכן את התנאים.

### אימות טרי — 12.09.2026

נבדק מחדש מקור המדיניות הרשמי של Google Play. נכון למועד זה:
- `Physical safety/emergency alerts to send SMS` עדיין מופיע במפורש כחריג אפשרי עם `SEND_SMS` בלבד, בכפוף לבדיקת Google Play ואישור ההצהרה.
- Google Play דורש שהשימוש יהיה **Core functionality** אמיתי ושלא תהיה חלופה שנותנת את אותה פונקציונליות קריטית.
- יש להגיש `Permissions Declaration Form`; שימוש לא מוצהר או לא תואם עלול להוביל להסרת האפליקציה.
- שינוי המדיניות שהוכרז ל־27.01.2027 עוסק בהסרת `READ_CALL_LOG` לאימות חשבון בשיחת טלפון, ולא מבטל בנוסח הנוכחי את חריג הבטיחות/התראת החירום של `SEND_SMS`.
- מסלול fallback באמצעות SMS Intent / `ACTION_SENDTO` נשאר חלופה ללא הרשאת SMS רגישה, אך הוא דורש אינטראקציה נוספת ולכן אינו שקול למסלול SOS אמיתי בלחיצה אחת.

מסקנת יישום: אין להרחיב הרשאות. `SEND_SMS` נשארת ההרשאה הרגישה היחידה למסלול one-press, וכל סטייה עתידית מחייבת בדיקת מדיניות מחדש לפני Release.

## למה האפליקציה מבקשת SEND_SMS

"לא מחכים לקצה" היא אפליקציית בטיחות/מצוקה שמטרתה לאפשר לאדם, לאחר הגדרה רגועה מראש, לשלוח בלחיצה אחת הודעת SOS קצרה לאדם פרטי מדויק שהוא עצמו בחר מראש.

ההרשאה משמשת רק למסלול זה:
1. המשתמש מגדיר איש קשר פרטי לרמת 🔴.
2. המשתמש בוחר במפורש את אותו אדם כיעד SOS בזמן רגוע.
3. המשתמש מאשר את הרשאת `SEND_SMS` של Android.
4. לחיצה על SOS מנסה לשלוח הודעת SMS קצרה רק לאותו יעד מדויק.
5. אם אין הרשאה, אין SIM/ברירת מחדל תקינה או שהשליחה נכשלת — אין בחירת יעד חלופי אוטומטית. האפליקציה עוברת למסלול SMS מוכן/חיוג/WhatsApp לאותו אדם או למסך אפשרויות.

האפליקציה אינה קוראת SMS, אינה קוראת אנשי קשר, אינה קוראת מיקום, אינה מאזינה למיקרופון ואינה מחזיקה הרשאת Internet ביישום Android.

## נוסח מוצע ל־Permissions Declaration Form

### Core functionality

The app’s core safety function is a user-configured one-press emergency alert. While calm, the user explicitly selects one trusted private RED contact and grants SEND_SMS. During distress, one press attempts to send a short prewritten SOS SMS only to that exact contact. The app never selects another recipient automatically and never sends the private traffic-light alert to an official service.

### Why SEND_SMS is required

SEND_SMS is required to provide the one-press emergency alert without requiring the user to complete additional UI steps at the moment of distress. A standard SMS intent remains available as the safe fallback, but it requires additional user interaction and therefore does not provide the same emergency one-press capability.

### Data access / minimization

The app requests SEND_SMS only. It does not request READ_SMS, RECEIVE_SMS, READ_CONTACTS, CALL_PHONE, location, microphone, or Android INTERNET permission. Private contacts are entered manually or selected through a one-time system picker and are stored locally using Android Keystore-backed encryption. The app does not upload SMS content or contact data.

### User control

The user chooses the exact recipient in advance, sees a prominent explanation before enabling one-press SOS, and can deny or revoke SEND_SMS. If permission is unavailable or direct sending fails, the app fails safely and never silently substitutes another recipient.

## נוסח גילוי בולט למשתמש לפני בקשת ההרשאה

האפליקציה כבר מציגה לפני בקשת ההרשאה הסבר שלפיו SOS בלחיצה אחת ינסה לשלוח מיד הודעה מוכנה רק לאדם הפרטי שהמשתמש בחר; ההרשאה היא לשליחת SMS בלבד; אין קריאת SMS/אנשי קשר; ואם ההרשאה חסרה או השליחה אינה זמינה — המערכת עוברת למסלול חלופי ואינה בוחרת יעד אחר.

לפני Release ציבורי יש לבצע התאמה אחרונה בין הנוסח שבאפליקציה, מדיניות הפרטיות, Store Listing וה־Permissions Declaration Form כדי שלא תהיה סתירה ביניהם.

## צ'קליסט הגשה

- [ ] `SEND_SMS` הוא חלק מהפונקציונליות המרכזית המוצהרת ב־Store Listing.
- [ ] הוגש Permissions Declaration Form עבור `SEND_SMS` תחת שימוש בטיחות/התראת חירום.
- [ ] צורף הסבר מדויק על one-press SOS ועל היעד הפרטי שנבחר מראש.
- [ ] אין ב־Manifest הרשאות SMS/Call Log נוספות שאינן נדרשות.
- [ ] Privacy Policy תואמת להתנהגות בפועל.
- [ ] גילוי בולט ואישור משתמש מוצגים לפני בקשת ההרשאה.
- [ ] נבדק מסלול שלילת הרשאה וכשל שליחה.
- [ ] נבדק שאין החלפת יעד אוטומטית.
- [ ] הועלה AAB חתום במפתח Release יציב.
- [ ] מספרי התמיכה הרשמיים אומתו מחדש לפני ההגשה.

## נקודת עצירה

אין לפרסם ב־Google Play אם Google Play דוחה את חריג ה־SEND_SMS או אם נוסח ההרשאה/השימוש בפועל אינו תואם למדיניות המעודכנת. במקרה כזה נשמר מסלול בטוח ללא הרשאה באמצעות `ACTION_SENDTO`/SMS composer, ואין לעקוף את מדיניות החנות.