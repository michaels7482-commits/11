# רמזור SOS — הכרעות מחקר קנוניות — 2026-09-16

מטרת המסמך: למנוע חזרה על מחקר שכבר הוכרע ולתרגם ממצאים חיצוניים למסלול ביצוע אחד. מסמך זה אינו מחליף את `SOS_RC_STATE.json`, את מסמכי release truth או את Gates הקיימים; הוא מתעד רק הכרעות מהסבב הנוכחי.

## ADOPT — נכנס למסלול

### 1. SEND_SMS — חריג Physical safety / emergency alerts
Google Play ממשיך לפרסם חריג מפורש ל־`SEND_SMS` עבור Physical safety / emergency alerts to send SMS, בכפוף לביקורת ואישור. המוצר שומר על scope צר: `SEND_SMS` בלבד למסלול SOS פרטי שנבחר מראש, ללא READ_SMS/RECEIVE_SMS/Call Log.

מקורות רשמיים לבדיקת revalidation לפני כל הגשה:
- https://support.google.com/googleplay/android-developer/answer/10208820
- https://support.google.com/googleplay/android-developer/answer/9214102

החלטה: להשאיר `SEND_SMS` כחלק מפונקציונליות הליבה; לא להרחיב הרשאות בלי החלטת מוצר חדשה.

### 2. P4 signed provenance + independent no-rebuild verification
ה־build הקנוני הקיים נשאר `ci/android_candidate_build.sh`. לא נוצרת מערכת build מקבילה.

לאחר canonical P4:
- נועלים permission surface על ה־APK הממוזג;
- מפיקים GitHub Artifact Attestation על ה־APK/AAB המדויקים;
- runner טרי מוריד את אותם artifacts, בודק שוב SHA-256 ומבצע `gh attestation verify`;
- המאמת העצמאי אסור בבנייה מחדש של APK/AAB.

### 3. T1 canonical receipt
T1 מקבל full commit SHA + full tree SHA מפורשים, מאמת clean tree לפני ואחרי static preflight, stale ignored binaries, submodules וזהות Git. אין SHA מחקר ישן כברירת מחדל.

### 4. Stage-0 / P6 pilot — עד 20 מכשירים
שלב הפיילוט הטכני הראשון מוגדר כקבוצה סגורה של עד 20 מכשירים. Limited Distribution ב־Android Developer Console הוא מסלול הפצה אפשרי עבור Stage-0 בלבד, לא תחליף להשקה ציבורית עתידית.

המצב הרשמי נכון ל־2026-09-16:
- ללא registration fee;
- עד 20 מכשירים מורשים;
- ללא government ID;
- נדרשים Google Account, 2-Step Verification, Google payments profile וכתובת קשר;
- המשתמשים מאשרים מכשירים באמצעות flow ייעודי של Google.

מקורות רשמיים:
- https://developer.android.com/developer-verification/guides/limited-distribution
- https://support.google.com/android-developer-console/answer/16640817

החלטה: Stage-0 נשאר ≤20; מסלול זה אינו חוסם T1/P4/P5 והוא יופעל רק כשנגיע להפצה פיזית רלוונטית.

## MERGE — נכון, אבל כבר היה מיושם

### Reproducible double build
`ci/android_candidate_build.sh` כבר מבצע build שני נקי ומשווה byte-for-byte SHA-256 של APK וגם AAB כאשר `SOS_VERIFY_REPRODUCIBLE=1`.

### 16 KB / native library gate
ה־canonical build כבר נכשל אם מופיעה `.so` ללא review, ומבצע `zipalign -P 16` ב־APK. אין לפתוח משימה כפולה בנושא.

### Exact frozen RC / provenance inputs
`ci/assert_provider_checkout.sh` כבר דורש frozen RC full-SHA binding ב־P4 ומכשיל dirty checkout.

## REJECT — לא להכניס למוצר/תשתית

### 1. Direct visibility flip של Source-of-Truth repo
ה־SoT repository נשאר פרטי. שינוי ישיר ל־public חסום עד `G-PUBLIC-PRIVACY` PASS + אישור מפורש. Git history מכיל metadata של commits ולכן חשיפה ישירה אינה פעולה טכנית ניטרלית.

### 2. שימוש ב־repo ציבורי של פרויקט אחר כ־SOS harness
אסור לערבב `רמזור SOS` עם repositories של פרויקטים אחרים גם אם הם כבר ציבוריים.

### 3. USE_FULL_SCREEN_INTENT
המוצר אינו אפליקציית calling/alarm. אין לבקש `USE_FULL_SCREEN_INTENT`, אין להשתמש בו כפתרון UX ואין להרחיב surface מדיניות בשביל לעקוף מגבלות background.

### 4. SYSTEM_ALERT_WINDOW / exact alarm כפתרון ברירת מחדל
לא להוסיף overlay/exact-alarm permissions כדי לייצר UI חירום. כל צורך עתידי דורש threat-model והחלטת מוצר נפרדת.

### 5. Green = technical readiness
ירוק/צהוב/אדום הם שפת המצוקה של המשתמש, לא סטטוס מערכת:
- ירוק: משהו מתחיל לעלות;
- צהוב: קשה לי עכשיו;
- אדום: צריך עזרה עכשיו.

אסור לשנות צבע מצוקה בגלל SIM, הרשאה, self-test או network state. readiness טכני, אם יוצג, יהיה רכיב נפרד שאינו משנה את משמעות הרמזור.

### 6. P5 שמריץ connectedCheck ובונה APK אחר
P5 חייב לבדוק את אותו APK שאושר ב־P4. אין להשתמש ב־flow שמבצע build נוסף ומכריז עליו כאותו artifact.

### 7. automatic second-SIM / automatic resend
אין לבחור SIM חלופי או לבצע resend אוטומטי בשקט. כשל/אי-ודאות נשמרים fail-closed, והמשתמש מקבל פעולה מפורשת.

## VERIFY / PARK

### Public build harness ייעודי
מועמד אפשרי: repository ציבורי קטן ונקי שמריץ runner חינמי ובונה exact private RC read-only. עדיין לא מאושר, משום שצריך להוכיח provenance end-to-end בלי לפרסם את ה־SoT ובלי שה־harness עצמו יהפוך למקור אמת מתחרה.

### Technical readiness indicator
אפשרי כרכיב נפרד מהרמזור: סטטוס SEND_SMS/default SMS subscription/self-test. כרגע PARK עד לאחר סגירת T1/P4, כדי לא להרחיב scope UI לפני ה־critical path.

## Critical path לאחר ההכרעות

1. להשיג fresh static preflight PASS על integration tree.
2. לקדם רק שינויים שעברו evidence ל־candidate.
3. להריץ T1 על commit+tree הקנוניים החדשים.
4. REFREEZE_READY → ליצור RC חדש ששמו מסתיים ב־full 40-char SHA.
5. P4 canonical reproducible build → permission receipt → artifact attestation → fresh-runner no-rebuild verify.
6. P5 על אותו APK.
7. P6 על אותו APK במכשירים אמיתיים; Stage-0 מוגדר עד 20 מכשירים.
8. רק לאחר physical acceptance עוברים למסלול release/distribution הרחב.
