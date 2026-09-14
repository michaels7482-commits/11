# SOS — Ona/Gitpod exact-RC executor

מטרת המסלול: executor נוסף ל-P4 עבור הרמזור, ללא שינוי runtime וללא Source of Truth חדש.

## מקור אמת ויעד
- GitHub private repo: `michaels7482-commits/11`
- frozen RC: `build/sos-rc-2026-09-13-2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- exact SHA: `2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- root tree: `7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e`

לפני כל שימוש יש לקרוא fresh את `docs/SOS_RELEASE_TRUTH_HE.md` ואת `docs/EXECUTION_PRIORITY.md`. אם ה-RC הוחלף — המסמך הזה stale ואין לבנות את היעד הישן.

## למה Ona מתאים ללא שינוי מוצר
ה-RC כבר כולל `.devcontainer/devcontainer.json` תקני, עם Android SDK image מקובע ב-digest, דרישות 2 CPU / 8GB / 32GB, ו-`postCreateCommand` שמפעיל אוטומטית `.devcontainer/sos_build.sh`.

Ona משתמש ב-Dev Containers ולכן אין צורך ב-`.gitpod.yml` ואין הצדקה לשינוי ה-RC רק עבור הספק.

## חוזה ביצוע
1. מחברים ב-Ona את ה-GitHub private repo הקנוני בלבד.
2. יוצרים Project/Environment על ה-frozen RC branch, לא על candidate נע.
3. לפני promotion מאמתים בתוך הסביבה `HEAD == exact SHA` ו-`HEAD^{tree} == root tree`.
4. Dev Container חייב להשתמש ב-image digest שכבר נמצא ב-RC; אין החלפת image/toolchain לצורך הספק.
5. `postCreateCommand` מפעיל את build path הקנוני עם `SOS_REQUIRE_FROZEN_RC=1` ו-`SOS_VERIFY_REPRODUCIBLE=1`.
6. `CODESPACES_BUILD_PASS`/שם התיקייה ההיסטורי בתוך הסקריפט הוא טקסט legacy של worker ואינו סמכות promotion. הסמכות היא evidence עצמו: exact source SHA, reproducibility, APK+AAB, verification schema, hashes ו-read-back.
7. publication מותרת רק לענף artifact immutable שנקשר ל-full source SHA. אין commit חזרה ל-RC ואין force-push.
8. P4 PASS מוכר רק אחרי artifact/receipt retrievable ובדיקת read-back עצמאית מול exact SHA וה-oracles הקנוניים.

## Free/no-card gate
Ona Free נחשב admissible רק כל עוד החשבון בפועל נשאר Free/bonus credits ואינו דורש הכנסת אמצעי תשלום או Core. אם UI דורש subscription/payment כדי להקצות environment — סווג `PROVIDER_BILLING_BLOCK` ועבור מיד ל-executor הבא. אין trial בתשלום ואין auto top-up.

## Stop/Failover
- auth/owner-UI בלבד: `OWNER_AUTH_REQUIRED`, לא code failure.
- אין Free credits/runner: `PROVIDER_QUOTA`.
- build התחיל ונכשל: שמור evidence ובצע root-cause-first; אין blind retry אצל ספק אחר לפני סיווג הכשל.
- artifact אמיתי הופק: עצור provider survey ועבור מיד ל-P4 independent verification.

## Promotion prohibition
פתיחת environment, הודעת agent, green UI או טקסט PASS אינם P4 PASS. רק bytes + receipts + exact identity + independent verification רשאים לקדם.
