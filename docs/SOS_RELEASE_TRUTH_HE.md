# SOS — מקור אמת לשחרור

עודכן: 12.09.2026

מסמך זה הוא תמונת מצב תפעולית אחת לפרויקט „לא מחכים לקצה”. הוא אינו מחליף את קוד המקור או את ה־CI; הוא מונע עבודה כפולה, merge שגוי והכרזה מוקדמת על Release.

## 1. מועמד ה־Release הפעיל

- מאגר: `michaels7482-commits/11`
- Pull Request: `#4`
- ענף: `release-readiness-2026-09-12`
- HEAD שנבדק אחרון: `759deb9b5c274284e6cdb5b2ced5712cec942289`
- Base: `main`
- מצב PR: פתוח, לא ממוזג.

אין למזג את PR #4 עד שכל שערי ה־CI ירוקים מחדש על אותו HEAD או על HEAD מאוחר יותר שנבדק כולו.

## 2. מה הוכח לפני חסם ה־runner

על commit מוקדם יותר באותו PR, `33305fdaac7c100cceed3a5fde667fa74200766a`:
- `Build Android APK` עבר.
- `Android Emulator Smoke` עבר.
- `Product Release QA Gates` הגיע עד Android Lint; 77/77 שערי הבטיחות עברו.
- ה־Lint הצביע על שתי שגיאות `NewApi` הקשורות ל־`android:windowLightNavigationBar`, שנדרש עבורו API 27 בזמן `minSdk=26`.

התיקון ב־HEAD הפעיל מפריד את אותו מאפיין למשאבי `values-v27` ו־`values-night-v27`, בלי להעלות `minSdk`, בלי Lint baseline ובלי להחליש Gate.

## 3. החסם הנוכחי

הריצות האחרונות של GitHub-hosted Actions נכשלות לפני `Checkout` ולפני כל Step, עם `runner_id=0` ואפס Steps. גם rerun ידני נוסף של Build חזר באותה צורה.

לכן כרגע אין ראיה חדשה שכשל Android/Gradle נוצר ב־`759deb9...`; ה־runner אינו מוקצה ולכן הקוד אינו מגיע למכונת Build.

כלל: אין להסיק מכשל כזה שה־APK שבור, אבל גם אין להכריז שהתיקון עבר עד שה־CI ירוץ באמת.

## 4. ענף עבודה בטוח שאינו מפעיל CI

- ענף: `release-docs-2026-09-12`
- ייעוד: Store/Privacy/Handoff/Theme והכנת ניהול עתידי.
- אין לפתוח ממנו PR ל־`main` לפני שה־runner חוזר, כדי לא לייצר רעש CI מיותר.

נבנו בו:
- `docs/GOOGLE_PLAY_DATA_SAFETY_HE.md`
- `docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md`
- `docs/PRIVACY_HE.md`
- דף Privacy סטטי מוכן לפרסום.
- Store Listing בעברית.
- `org-config/content-he.json` — מקור אמת לתוכן.
- `org-config/theme-he.json` — מקור אמת חזותי/ניהולי.
- `tools/check_theme_config.py` — Gate שמפריד Theme מלוגיקת SOS.
- `docs/ORG_HANDOFF.md` — מסירת ניהול לגוף מקצועי.
- `docs/REAL_DEVICE_ACCEPTANCE_HE.md` — בדיקות מכשיר אמיתי.
- `docs/RELEASE_OPERATOR.md` — תהליך שחרור מבוקר.

## 5. גבול קשיח בין ניהול לעזרה עצמה

מנהל עתידי רשאי לשנות תוכן, מיתוג, צבעים, לוגו, אייקונים, עומק חזותי ומיקרו־קופי במסגרת Gate.

Theme אינו רשאי לשנות:
- אנשי קשר פרטיים.
- יעד SOS בלחיצה אחת.
- ניתוב 🟢 / 🟡 / 🔴.
- הרשאת `SEND_SMS`.
- מספרי חירום רשמיים.
- fallback.
- הצפנה או אחסון.

ריבוי אנשים ברמה מסוימת מותר, אבל יעד SOS הישיר נשאר האדם המדויק שנבחר מראש עד לשינוי מפורש של המשתמש.

## 6. תנאי Release מחייבים

Release ציבורי אסור עד שכל הסעיפים הבאים מתקיימים:
1. Build Android APK ירוק.
2. Product Release QA Gates ירוק, כולל 77/77 ו־Lint.
3. Android Emulator Smoke ירוק.
4. שלושת השערים מתייחסים לאותו commit.
5. בדיקת מכשיר Android אמיתי עם SIM פעיל למסלול direct SMS.
6. בדיקת multi-SIM, הרשאה שנשללה, כשל שליחה, restart ועדכון גרסה.
7. אימות מחדש של מספרי סיוע רשמיים.
8. התאמה מלאה בין Privacy Policy, Data Safety, הרשאות APK/AAB והצהרת `SEND_SMS`.
9. חתימת Release יציבה ו־SHA-256 של APK/AAB.

## 7. סדר ההמשך האוטומטי

כאשר GitHub-hosted runner חוזר:
1. להריץ Build בלבד על HEAD הפעיל.
2. אם Build נכשל עם Steps — לפתוח log ולתקן root cause.
3. אם Build ירוק — להריץ QA + Smoke על אותו HEAD.
4. אין להשתמש ב־Lint baseline, אין להשבית Gate ואין להעלות `minSdk` רק כדי להסתיר את שגיאת התאימות.
5. לאחר שלושת הירוקים — לשלב את שכבת Theme בענף נפרד, להוסיף בדיקות Android/Web ולתת לה לעבור את כל אותם Gate.
6. רק לאחר מכן להתקדם ל־signed release ולבדיקות SIM אמיתי.

## כלל עליון

הוכחה לפני הכרזה: `נבנה`, `תוקן`, `מוכן` או `Release candidate` נאמרים רק כאשר קיימת ראיה טרייה מהשער המתאים. חסם תשתית אינו מועבר למשתמש כעבודה ידנית אם ניתן להמשיך במסלול אחר.
