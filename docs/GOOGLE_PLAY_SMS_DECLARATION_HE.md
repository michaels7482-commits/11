# Google Play — חבילת הצהרה ל־SEND_SMS

עודכן: 13.09.2026

מטרת המסמך: להכין מראש את המידע הנדרש להגשת האפליקציה "לא מחכים לקצה" ל־Google Play כאשר היא מבקשת את ההרשאה `android.permission.SEND_SMS`.

## סטטוס מדיניות

Google Play מגדיר הרשאות SMS כהרשאות מוגבלות/רגישות. עם זאת, ברשימת החריגים המותרים מופיע במפורש שימוש של **Physical safety / emergency alerts to send SMS** עם הרשאת `SEND_SMS`, כאשר שליחת ה־SMS היא פונקציונליות ליבה של האפליקציה ואין חלופה שנותנת את אותה יכולת בזמן חירום.

מקורות רשמיים לאימות לפני הגשה:
- https://support.google.com/googleplay/android-developer/answer/10208820
- https://support.google.com/googleplay/android-developer/answer/9214102
- https://support.google.com/googleplay/android-developer/answer/9859455

יש לאמת שוב את נוסח המדיניות סמוך לכל הגשה, משום ש־Google Play רשאי לעדכן את התנאים.

## למה האפליקציה מבקשת SEND_SMS

"לא מחכים לקצה" היא אפליקציית בטיחות/מצוקה שמטרתה לאפשר לאדם, לאחר הגדרה רגועה מראש, לפנות בלחיצה אחת לאדם פרטי מדויק שהוא עצמו בחר מראש.

ההרשאה משמשת רק למסלול זה:
1. המשתמש מגדיר איש קשר פרטי לרמת 🔴.
2. המשתמש בוחר במפורש את אותו אדם כיעד SOS בזמן רגוע.
3. המשתמש רואה גילוי בולט ומאשר את הרשאת `SEND_SMS` של Android.
4. לחיצה אחת על SOS מנסה לשלוח SMS קצר רק לאותו יעד מדויק ובאותה פעולה פותחת WhatsApp לאותו אדם עם אותה הודעה מוכנה.
5. WhatsApp עצמו שומר את פעולת השליחה הסופית בידי המשתמש; האפליקציה אינה טוענת שפתיחת הצ׳אט היא שליחה או מסירה.
6. אם אין הרשאה, אין יכולת SMS, אין SIM ברירת מחדל או שהשליחה נכשלת — אין בחירת יעד חלופי אוטומטית. WhatsApp מוכן, SMS מוכן או אפשרויות קשר ידניות נשארים לאותו אדם שנבחר מראש.

האפליקציה אינה קוראת SMS, אינה קוראת אנשי קשר, אינה קוראת מיקום, אינה מאזינה למיקרופון ואינה מחזיקה הרשאת Internet ביישום Android.

## נוסח מוצע ל־Permissions Declaration Form

### Core functionality

The app’s core safety function is a user-configured one-press emergency alert. While calm, the user explicitly selects one trusted private RED contact and grants SEND_SMS. During distress, one press attempts to send a short prewritten SOS SMS only to that exact contact and, in the same user action, opens WhatsApp to the same contact with the same message prefilled. WhatsApp retains the final send action under the user’s control. The app never selects another recipient automatically and never sends the private traffic-light alert to an official service.

### Why SEND_SMS is required

SEND_SMS is required to provide the one-press SMS emergency alert without requiring the user to complete additional SMS UI steps at the moment of distress. A standard SMS intent remains available as a safe fallback, but it requires additional user interaction and therefore does not provide the same direct-SMS one-press capability. Opening WhatsApp with a prefilled message is an additional same-target channel and does not replace the direct SMS capability because WhatsApp still requires the user’s final send action.

### Data access / minimization

The app requests SEND_SMS only. It does not request READ_SMS, RECEIVE_SMS, READ_CONTACTS, CALL_PHONE, location, microphone, or Android INTERNET permission. Private contacts are entered manually or selected through a one-time system picker and are stored locally using Android Keystore-backed encryption. The app does not upload SMS content or contact data.

### User control

The user chooses the exact recipient in advance, sees a prominent explanation before enabling one-press SOS, and can deny or revoke SEND_SMS. If permission is unavailable or direct sending fails, the app fails safely and never silently substitutes another recipient. The same trusted contact remains the target of the prepared WhatsApp/SMS or manual contact fallback.

## נוסח גילוי בולט למשתמש לפני בקשת ההרשאה

האפליקציה מציגה לפני בקשת ההרשאה שהאפליקציה עצמה מבקשת רק `SEND_SMS` כדי לאפשר SMS ישיר לאדם הפרטי שנבחר מראש; היא אינה קוראת SMS או אנשי קשר. לחיצה אחת על SOS מנסה SMS ישיר ובאותה פעולה פותחת WhatsApp לאותו אדם עם אותה הודעה מוכנה. WhatsApp שומר את פעולת השליחה הסופית בידי המשתמש. אם SMS ישיר אינו זמין, אין החלפת יעד אוטומטית.

לפני Release ציבורי יש לבצע התאמה אחרונה בין הנוסח שבאפליקציה, מדיניות הפרטיות, Store Listing וה־Permissions Declaration Form כדי שלא תהיה סתירה ביניהם.

## סרטון חובה לבודק Google Play

Google Play דורש סרטון הדגמה כדי שהבודק יוכל לראות בקלות את פונקציונליות הליבה שמצדיקה הרשאה מוגבלת. הסרטון צריך להיות קצר, רציף וללא מידע אישי אמיתי. יש להשתמש באיש קשר ייעודי לבדיקה בלבד.

### תסריט מומלץ — 60–90 שניות
1. פתיחת האפליקציה והצגת ההפרדה הברורה בין **האנשים שלי** לבין **קווי תמיכה וחירום**.
2. הוספת איש קשר בדיקה לרמת 🔴.
3. פתיחת הגדרת SOS בלחיצה אחת ובחירה מפורשת של אותו איש קשר בזמן רגוע.
4. הצגת ההסבר לפני בקשת ההרשאה ואז בקשת `SEND_SMS` של Android.
5. לחיצה אחת על SOS והצגת ניסיון SMS ישיר ובמקביל פתיחת WhatsApp לאותו איש קשר עם אותה הודעה מוכנה. יש להראות ש־WhatsApp עדיין משאיר את פעולת "שלח" בידי המשתמש.
6. הצגת callback מוצלח של SMS והניסוח שמבהיר שה־SMS **יצא מהמכשיר**, בלי לטעון שהנמען קרא אותו ובלי לטעון שה־WhatsApp נשלח.
7. הרצה שנייה עם הרשאת `SEND_SMS` מבוטלת או ללא SIM ברירת מחדל, והצגת WhatsApp/SMS מוכן **לאותו אדם** ללא החלפת יעד.
8. סיום במסך קווי התמיכה כדי להראות שהם נפרדים ואינם מקבלים את לחיצת ה־SOS הפרטית.

### כללי הסרטון
- אין לצלם מספר טלפון אמיתי של משתמש/מטפל/בן משפחה.
- אין להשתמש בשירות חירום אמיתי כנמען בדיקה.
- אין לערוך את הסרטון באופן שמסתיר את חלון ההרשאה או את בחירת היעד.
- אם נבדק Dual-SIM, יש להראות שהאפליקציה מזהה מראש בזמן ההגדרה שאין SIM ברירת מחדל ואינה בוחרת SIM או נמען בשקט.
- הסרטון צריך להתאים בדיוק לגרסה ול־AAB שמוגשים לבדיקה.

## הוראות Review מוצעות

1. Launch the app; no account or special login is required.
2. Add a test contact and assign it to RED.
3. Open one-press SOS setup and explicitly choose that RED test contact while calm.
4. Grant SEND_SMS when Android asks and confirm the readiness result.
5. Press RED/widget once. The app attempts direct SMS only to the previously selected private contact and, in the same action, opens WhatsApp to that same contact with the same text prefilled. WhatsApp still requires the reviewer to press Send.
6. Confirm that SMS success wording is shown only after the platform sent callback; the app never claims message read/delivery.
7. Revoke SEND_SMS or test without a default SMS subscription. Repeat and verify that the app keeps the same recipient and provides WhatsApp/prepared-SMS/manual fallback rather than silently changing recipient.
8. Open support/emergency lines separately to verify that official services are not recipients of the private traffic-light SOS.

## צ'קליסט הגשה

- [ ] `SEND_SMS` הוא חלק מהפונקציונליות המרכזית המוצהרת ב־Store Listing.
- [ ] הוגש Permissions Declaration Form עבור `SEND_SMS` תחת שימוש בטיחות/התראת חירום.
- [ ] צורף הסבר מדויק על one-press SOS, היעד הפרטי שנבחר מראש, והעובדה ש־WhatsApp נפתח עם הודעה מוכנה אך אינו נשלח אוטומטית.
- [ ] צורף סרטון Review רציף שמדגים יעד פרטי, בקשת הרשאה, SMS ישיר, WhatsApp מוכן, callback ו־fallback.
- [ ] נוספו הוראות Review מפורשות; אין חשבון או גישה מיוחדת שנדרשים להפעלת פונקציונליות הליבה.
- [ ] אין ב־Manifest הרשאות SMS/Call Log נוספות שאינן נדרשות.
- [ ] Privacy Policy תואמת להתנהגות בפועל.
- [ ] גילוי בולט ואישור משתמש מוצגים לפני בקשת ההרשאה.
- [ ] נבדק מסלול שלילת הרשאה, Dual-SIM/no-default וכשל שליחה.
- [ ] נבדק שאין החלפת יעד אוטומטית ואין טענה ש־WhatsApp נשלח ללא פעולת המשתמש.
- [ ] ה־AAB נחתם במפתח **upload** נפרד, ומוגש עם Play App Signing; אין keystore/סיסמה במאגר.
- [ ] מספרי התמיכה הרשמיים אומתו מחדש לפני ההגשה.

## נקודת עצירה

אין לפרסם ב־Google Play אם Google Play דוחה את חריג ה־SEND_SMS או אם נוסח ההרשאה/השימוש בפועל אינו תואם למדיניות המעודכנת. במקרה כזה נשמר מסלול בטוח ללא הרשאה באמצעות `ACTION_SENDTO`/SMS composer, ואין לעקוף את מדיניות החנות.
