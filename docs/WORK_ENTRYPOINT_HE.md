# SOS — Work Mode Entrypoint

מטרת המסמך: נקודת כניסה אחת ל-ChatGPT Work/Cloud Browser כדי להמשיך את פרויקט רמזור SOS בלי להפוך את מיכאל למנהל הטכני. המסמך אינו Source of Truth מתחרה; בכל סתירה גוברים `docs/EXECUTION_PRIORITY.md`, `docs/SOS_RELEASE_TRUTH_HE.md`, הקוד והראיות על exact HEAD.

## התחלה מחייבת
1. repo פרטי: `michaels7482-commits/11`
2. branch: `candidate/sos-integrated-2026-09-12`
3. למשוך HEAD טרי בתחילת כל ריצה. לעולם לא לקבע SHA היסטורי כפעיל.
4. לקרוא תחילה:
   - `docs/EXECUTION_PRIORITY.md`
   - `docs/SOS_RELEASE_TRUTH_HE.md`
   - `docs/FREE_ANDROID_BUILD_FAILOVER.md`
5. לפעול רק לפי השלב הפעיל P0→P8; כרגע המיקוד הוא P4 כל עוד אין APK+AAB current-head אמיתיים.

## Outcome
להגיע ל-Android APK + AAB אמיתיים, לא ריקים, ראויים לבדיקה, עם evidence על אותו exact HEAD, בלי תשלום, בלי כרטיס אשראי, בלי public repo ובלי החלשת פרטיות/בטיחות.

## פקודת build קנונית
`bash ci/android_candidate_build.sh`

אין להחליף את entrypoint הזה בפקודות ספק ספציפיות. כל builder חייב לבצע checkout לאותו SHA ולהריץ אותו.

## Build failover
לפי `docs/FREE_ANDROID_BUILD_FAILOVER.md` ובסדר הקנוני. להשתמש ב-Cloud Browser/Computer כדי לבצע בפועל כניסה, checkout, build, הורדת artifacts ובדיקתם כאשר השירות דורש UI. אם GitHub Actions נכשל עם `runner_id=0/NULL`, אפס steps או no logs — לסווג INFRASTRUCTURE/QUOTA ולעבור לספק הבא בלי retry עיוור.

## Same-HEAD gate לפני build
חובה להריץ את שרשרת ה-preflight הקנונית מתוך ה-repo. אם generators משנים tracked source, build חייב להיעצר עד שהשינוי נבדק ונשמר ב-repo; אין למסור artifact ממקור שאינו זהה ל-SHA המוצהר.

## Artifact truth
P4 עובר רק כאשר קיימים על אותו HEAD:
- APK אמיתי ולא ריק
- AAB אמיתי ולא ריק
- `SOURCE_COMMIT=HEAD`
- build status PASS + log
- lint PASS
- APK identity/SDK/permissions/signature verification
- SHA256 ל-APK+AAB
- אין `.so` חדש ללא review
- 16KB zipalign כאשר הכלי זמין

לאחר APK ראשון אמיתי: להריץ `SOS_VERIFY_REPRODUCIBLE=1 bash ci/android_candidate_build.sh` כאשר toolchain דטרמיניסטי.

## P5 מיד אחרי P4 PASS
להמשיך ל-emulator/runtime smoke על אותו artifact/source commit: Home launch, RTL/Dark/130%/TalkBack בסיסי, RED/widget/shortcut→QuickHelpActivity, permission denied/no handler/WhatsApp missing fallbacks. אין לטעון SIM/carrier PASS מתוך emulator.

## Product invariants שאסור לשבור
- HomeActivity הוא launcher boundary הקנוני.
- QuickHelpActivity non-exported ו-recreation-idempotent: recreation לא שולח SMS נוסף.
- RED routes only to private contact explicitly selected מראש.
- אותה פעולה: SMS direct כאשר מותר/זמין + WhatsApp prepared לאותו יעד/מסר.
- אין מסך בחירת SMS/WhatsApp במסלול החירום.
- אין החלפת יעד אוטומטית.
- SecureStore fail-closed; אין infer/overwrite/send אם הנתונים לא נקראים.
- שום גוף רשמי/עמיתים אינו יעד אוטומטי של הרמזור.
- אין Accessibility/UI automation לשליחת WhatsApp.
- אין READ_SMS/RECEIVE_SMS/READ_CONTACTS/location/microphone/CALL_PHONE/INTERNET ללא דרישה חדשה שעברה בדיקה.

## Google Play
compile/target SDK 36. `SEND_SMS` רק במסגרת use case המתאים ל-Physical safety/emergency alerts ובהתאמה מלאה בין functionality, disclosure, Store Listing, Privacy ו-Permissions Declaration. אם Play דוחה את החריג — אין עקיפה; עוברים ל-Play-safe prepared-message fallback.

## גבולות
- Android + Google Play בלבד כרגע. iOS/Apple עתידי.
- אין עבודה על Studio Shmidt כאן.
- מותר ללמוד רק מנגנוני build/evidence כלליים בהתאם ל-firewall שכבר הוגדר.
- אין paid trial, pay-as-you-go, credits, card-required flow, public repo או Replit subscription.

## כללי פעולה ב-Work
- לא לשאול את מיכאל לבחור branch/tool/CI כאשר אפשר להחליט לבד.
- אם UI/website דורש login/2FA/consent שלא ניתן לבצע אוטונומית, להחזיר למיכאל פעולה אחת בלבד, מדויקת וקצרה, ואז להמשיך מיד לאחריה.
- לדווח רק על שינוי ממשי: APK/AAB חדש, PASS/FAIL אמיתי על exact SHA, תיקון משמעותי, blocker מהותי או פעולה אחת שרק מיכאל יכול לבצע.

## מצב כניסה
בכל שימוש ב-Work יש להתעלם מכל SHA שמופיע במסמך זה או בשיחה אם ה-branch כבר התקדם. ראשית למשוך HEAD טרי, ואז להמשיך מה-Release Truth הקנוני.
