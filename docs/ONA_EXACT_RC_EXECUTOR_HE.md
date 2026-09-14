# SOS — Ona/Gitpod exact-RC executor

מעמד נוכחי: `REJECT_NO_CARD` תחת כללי SOS.

מטרת המסלול המקורית הייתה executor נוסף ל-P4 ללא שינוי runtime וללא Source of Truth חדש. מבחינה טכנית Ona מתאים ל-Dev Containers, אך נכון ל-14.09.2026 התיעוד הרשמי של Ona קובע שחשבונות חדשים דורשים אימות כרטיס דרך Stripe עם hold זמני של $1. לכן המסלול אינו admissible תחת כלל `NO-CARD / NO-PAYG` של הפרויקט ואסור לבקש ממיכאל לחבר כרטיס או לפתוח subscription כדי להשתמש בו.

## מקור אמת ויעד
- GitHub private repo: `michaels7482-commits/11`
- frozen RC: `build/sos-rc-2026-09-13-2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- exact SHA: `2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- root tree: `7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e`

לפני כל שימוש עתידי יש לקרוא fresh את `docs/SOS_RELEASE_TRUTH_HE.md` ואת `docs/EXECUTION_PRIORITY.md`. אם ה-RC הוחלף — המסמך הזה stale ואין לבנות את היעד הישן.

## התאמה טכנית בלבד
ה-RC כבר כולל `.devcontainer/devcontainer.json` תקני, עם Android SDK image מקובע ב-digest, דרישות 2 CPU / 8GB / 32GB, ו-`postCreateCommand` שמפעיל אוטומטית `.devcontainer/sos_build.sh`.

Ona משתמש ב-Dev Containers ולכן אין צורך ב-`.gitpod.yml` ואין הצדקה לשינוי ה-RC רק עבור הספק.

## חסם קנוני
התיעוד הרשמי הנוכחי של Ona Billing מציין:
- New accounts require card verification.
- Stripe places a temporary $1 hold on the card.
- Free/Core usage נמדד ב-OCUs, ו-Ona Cloud משמש את Free/Core.

לכן:
- אין לפתוח חשבון חדש לצורך SOS אם הוא דורש card verification.
- אין להזין כרטיס, אין trial בתשלום, אין auto top-up, ואין Core subscription.
- סיווג: `PROVIDER_BILLING_BLOCK / REJECT_NO_CARD`.
- חזרה למסלול זה מותרת רק אם מקור רשמי עדכני מוכיח שניתן ליצור ולהפעיל environment לחשבון חדש ללא אמצעי תשלום וללא PAYG.

## חוזה ביצוע עתידי אם התנאים ישתנו
1. מחברים רק את ה-GitHub private repo הקנוני.
2. יוצרים Environment על ה-frozen RC branch, לא על candidate נע.
3. מאמתים `HEAD == exact SHA` ו-`HEAD^{tree} == root tree`.
4. Dev Container חייב להשתמש ב-image digest שכבר נמצא ב-RC.
5. `postCreateCommand` מפעיל את build path הקנוני עם `SOS_REQUIRE_FROZEN_RC=1` ו-`SOS_VERIFY_REPRODUCIBLE=1`.
6. טקסט UI/agent/green status אינו promotion authority; רק evidence exact-SHA מלא.
7. publication מותרת רק לענף artifact immutable שנקשר ל-full source SHA.
8. P4 PASS רק אחרי artifact/receipt retrievable ובדיקת read-back עצמאית מול exact SHA וה-oracles הקנוניים.

## Stop/Failover
- card/payment requested: `PROVIDER_BILLING_BLOCK` → stop immediately.
- auth/owner-UI בלבד: `OWNER_AUTH_REQUIRED`, לא code failure.
- אין Free credits/runner: `PROVIDER_QUOTA`.
- build אמיתי התחיל ונכשל: שמור evidence ובצע root-cause-first.
- artifact אמיתי הופק: עצור provider survey ועבור מיד ל-P4 independent verification.

## Promotion prohibition
פתיחת environment, הודעת agent, green UI או טקסט PASS אינם P4 PASS. רק bytes + receipts + exact identity + independent verification רשאים לקדם.
