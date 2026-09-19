# SOS רמזור — Google Play / Policy / Economics Gate

עודכן: 2026-09-19

מטרה: למנוע חסם מאוחר בשחרור. מסמך זה הוא Release-readiness בלבד ואינו משנה את ה-APK הקנוני או את P5/P6.

## 1. עלות הפצה

### Full public distribution
- להפצה ציבורית מלאה נדרש חשבון Android Developer מלא.
- Google מציגה דמי רישום חד-פעמיים של USD 25.
- אין דמי רישום חודשיים רק עבור עצם הימצאות אפליקציה חינמית בחנות.
- תשלומים/עמלות נוספות רלוונטיים רק אם יהיו מכירות, רכישות דיגיטליות, subscriptions או שירותים בתשלום.

### Limited distribution
- מסלול Limited Distribution ללא דמי רישום זמין להפצה עד 20 מכשירים.
- מתאים לפיילוט/קבוצה סגורה; אינו תחליף להפצה ציבורית רחבה.

## 2. חשבון אישי חדש — runway שחייב להיכנס ללוח הזמנים

אם חשבון ה-Play/Developer הוא חשבון Personal שנוצר אחרי 2023-11-13:
- נדרש Closed Test.
- לפחות 12 testers חייבים להיות opted-in ברצף 14 ימים.
- לאחר מכן מגישים בקשה ל-Production access ומסכמים את ה-feedback וה-readiness.
- Google מציינת שבדיקת בקשת Production access בדרך כלל עד 7 ימים, אך עשויה להימשך יותר.
- נדרש גם verification של גישה למכשיר Android אמיתי עבור חשבונות אישיים חדשים.

Action:
- לברר את סוג/ותק החשבון לפני תאריך ההשקה.
- אם התנאי חל, להתחיל את שעון 14 הימים ברגע שיש Final Visual RC שעבר מספיק QA כדי להיות בטוח לבודקים.
- לגייס מעל 12 testers (buffer) כדי שמי שיוצא לא יאפס את התנאי.

## 3. SEND_SMS — נמצא מסלול Play חוקי, אבל דורש declaration מדויק

Google Play מגדירה במפורש שימוש מותר:
`Physical safety/emergency alerts to send SMS` -> `SEND_SMS`.

משמעות ל-SOS:
- ה-core functionality חייב להיות באמת מצב בטיחות/חירום.
- Store listing, onboarding וה-Permissions Declaration חייבים לתאר זאת באופן בולט ועקבי.
- אסור להפוך SEND_SMS לערוץ כללי להזמנות, שיתוף, marketing או הודעות לא-חירום.
- permission request צריך להופיע בהקשר ברור של core safety flow.
- האישור נתון ל-Play review; עצם הופעת החריג במדיניות אינה אישור אוטומטי.

Evidence package שנכין לפני submission:
- וידאו קצר שמראה RED אמיתי + target שהוגדר מראש + למה direct SMS נדרש.
- צילום/טקסט onboarding שמסביר את permission.
- manifest permission inventory.
- privacy policy.
- fallback כאשר permission נדחה.
- הוכחה שאין READ_SMS/RECEIVE_SMS/READ_CONTACTS/CALL_PHONE אם אינם נדרשים.

## 4. Health / mental-health policy

כל אפליקציה ב-Google Play חייבת להשלים Health Apps Declaration — גם אם התשובה היא שאין health features.

ל-SOS צפויה בדיקת health declaration כי המוצר עוסק בעזרה/חירום ובבריאות נפש.
הקטגוריות הסופיות לא יינעלו לפני שה-copy וה-features של Final Visual RC נסגרים.

חובה:
- declaration מדויק שתואם למה שקיים בפועל.
- privacy policy ציבורית, פעילה, non-geofenced, לא PDF בלבד.
- privacy link בתוך Play Console וגם link/text בתוך האפליקציה.
- לא להציג את המוצר כתחליף לטיפול/מוקד רפואי/שירותי חירום אם אינו כזה.
- לא לתת הבטחת הצלה או delivery שאין לנו evidence עבורה.

## 5. Location — RED-only transactional design

הכיוון הקנוני:
- location רק כאשר המשתמש מפעיל RED ובחר זאת מראש.
- one-shot / foreground / transactional.
- primary alert אינו ממתין ל-GPS.
- אין background tracking.
- אם permission/location service חסר -> שולחים RED ללא location ומציגים אמת למשתמש.
- request minimum scope; coarse אם הוא מספיק, precise רק אם יש הצדקה.

Future-proof:
- Google הודיעה שמ-Android 17 / target API 37, one-time precise location use cases יידרשו להשתמש ב-Android Location Button לפי minimum-scope policy.
- Final architecture צריכה להיות מוכנה לשינוי הזה בלי redesign של RED.

## 6. Push / responder alerts

Firebase Cloud Messaging (FCM):
- no-cost product.
- HIGH priority מיועד לתוכן דחוף/user-visible ו-FCM מנסה להעביר אותו מיד, כולל wake ב-Doze.
- זה אינו guarantee של delivery.
- server receiving an FCM message ID means accepted for delivery — לא הוכחה שהמכשיר הציג/שהאדם ראה.

UX truth model:
- SERVER_ACCEPTED != DEVICE_DELIVERED != HUMAN_ACK.
- "קיבל את הקריאה" יוצג רק לפי signal שאנחנו באמת יכולים להוכיח.
- human ACK הוא state נפרד וברור.
- multi-channel RED אינו ממתין ל-push ACK לפני הפעלת SMS/ערוצים אחרים.

## 7. WhatsApp

v1 personal WhatsApp:
- user-mediated intent/composer.
- UI חייב לומר "הודעה מוכנה" / "פתח WhatsApp לשליחה", לא "נשלחה", עד שיש הוכחת send שאפשר למדוד.

Future auto-WhatsApp:
- WhatsApp Business Platform הוא מסלול server/business נפרד.
- pricing הוא per delivered message ותלוי market/category/Meta rate card.
- דורש onboarding עסקי/מספר/operational backend והגדרות Meta.
- לכן אינו core dependency ל-v1 עד review של עלות, privacy, availability ו-template/consent constraints.
- אין להבטיח auto-send דרך personal WhatsApp.

## 8. Economics — current known floor

Known:
- Public/full Android developer registration: USD 25 one-time.
- FCM: no-cost.
- Firebase App Distribution: no-cost.
- Firebase Test Lab has daily no-cost quotas, then usage-based charges; do not enable paid use automatically.
- WhatsApp Business auto messaging: variable delivered-message costs; exact rate must be checked at implementation against Meta current rate card.
- No card / PAYG / Blaze / paid CI is authorized by default.

## 9. Release order

1. P5 PASS exact canonical APK.
2. P6 PASS same exact APK on physical Android + SIM/carrier.
3. Final Visual RC after explicit visual approval.
4. New P4->P5->P6 chain for Final Visual RC.
5. SMS declaration + Health + Data Safety + Privacy + Location declarations.
6. Security gate (MobSF + OWASP MASVS/MASTG).
7. Play account verification / closed-test clock when applicable.
8. Pre-launch report.
9. Production access / release.

## Sources reviewed 2026-09-19

Primary current sources:
- Google Play / Android Developer Console — account distribution and registration.
- Google Play — SMS and Call Log Permissions policy.
- Google Play — Health Apps Declaration / Health Content and Services.
- Google Play — Location minimum-scope/background-location guidance.
- Firebase — FCM priority/delivery and pricing.
- Google Play — new personal account closed-testing requirements.

The exact current online policy always takes precedence at submission time.
