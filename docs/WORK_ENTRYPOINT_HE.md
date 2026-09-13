# SOS — Work Mode Entrypoint

מטרת המסמך: נקודת כניסה אחת ל-ChatGPT Work/Cloud Browser כדי להמשיך את פרויקט רמזור SOS בלי להפוך את מיכאל למנהל הטכני. המסמך אינו Source of Truth מתחרה; בכל סתירה גוברים `docs/EXECUTION_PRIORITY.md`, `docs/SOS_RELEASE_TRUTH_HE.md`, הקוד וראיות build על exact SHA.

## התחלה מחייבת
1. repo פרטי: `michaels7482-commits/11`.
2. candidate קנוני: `candidate/sos-integrated-2026-09-12`.
3. בתחילת כל ריצה למשוך HEAD טרי ולקרוא קודם:
   - `docs/EXECUTION_PRIORITY.md`
   - `docs/SOS_RELEASE_TRUTH_HE.md`
   - `docs/CODESPACES_ONE_CLICK_HE.md`
   - `docs/FREE_ANDROID_BUILD_FAILOVER.md`
4. מהם בלבד לחלץ את ה-BUILD TARGET/RC הקפוא החי. אין לבנות `candidate` נע כאשר Release Truth מגדיר RC קפוא.
5. כל SHA/RC שמופיע בשיחה או במסמך handoff ישן הוא מידע היסטורי בלבד אם אינו תואם ל-Release Truth החי.

## Outcome
להגיע ל-Android APK + AAB אמיתיים, לא ריקים ומאומתים, עם evidence על exact frozen RC, בלי תשלום, בלי כרטיס אשראי, בלי public repo ובלי החלשת פרטיות/בטיחות.

## פקודת build קנונית
`bash ci/android_candidate_build.sh`

אין להחליף את entrypoint הזה בפקודות build ספק-ספציפיות. כל builder חייב לבצע checkout ל-RC/SHA המאושר ולהריץ אותו.

## P4 — Build failover
הסדר הקנוני נקרא מ-`docs/SOS_RELEASE_TRUTH_HE.md` ו-`docs/EXECUTION_PRIORITY.md`. אם GitHub job מציג `runner_id=0/NULL`, אפס steps או no logs — זה INFRASTRUCTURE/RUNNER ולא CODE FAILURE; אין retry עיוור.

Codespaces הוא המסלול הראשון כאשר הוא זמין ללא תשלום:
- לפתוח רק את ה-RC הקפוא שמופיע ב-Release Truth.
- `.devcontainer/devcontainer.json` משתמש ב-image immutable pinned by digest.
- `postCreateCommand` מפעיל `.devcontainer/sos_build.sh`.
- Codespaces מבצע `SOS_VERIFY_REPRODUCIBLE=1` באותה ריצה כברירת מחדל.
- אחרי PASS מותר לפרסם רק לענף immutable פר-SHA: `artifacts/sos-codespaces-<FULL_SOURCE_SHA>`.
- אין force-push ואין publication ל-candidate.

אם Codespaces דורש card/payment/paid trial/overage — לא ממשיכים בו ועוברים מיד לספק הבא.

## Same-SHA gates לפני PASS
חובה להריץ `python3 tools/preflight_all.py` מתוך אותו checkout. PASS של P4 דורש באותה ריצה:
- APK + AAB אמיתיים ולא ריקים.
- `SOURCE_COMMIT.txt` = exact frozen RC SHA.
- `status.txt` = PASS.
- `REPRODUCIBILITY_PASS=1`.
- lint PASS.
- package/version/minSdk/targetSdk/permissions evidence.
- exact Build Tools `36.0.0`; `aapt2`, `apksigner`, `zipalign` ללא PATH/highest-installed fallback.
- `zipalign -c -P 16 -v 4` PASS; 16KB אינו best-effort.
- `ARTIFACT_VERIFICATION.json` schemaVersion 3 עם `buildToolsVersion=36.0.0`, `zipalign16k=PASS`, `aabSignatureState=UNSIGNED_VERIFIED`, `playUploadReady=false`.
- Candidate AAB ללא JAR signature entries תחת `META-INF` (`.SF/.RSA/.DSA/.EC`).
- SHA256 ל-APK+AAB.
- אין `.so` חדש/לא-מאושר.

## P5 אחרי P4 PASS
להמשיך ל-emulator/runtime smoke על אותו artifact/source SHA: Launcher→Home, Home RED→QuickHelp, widget→QuickHelp, static shortcut→Launcher/Home בלבד, RTL/Dark/130%/TalkBack בסיסי, permission denied/no handler/WhatsApp missing fallbacks. אין לטעון SIM/carrier PASS מתוך emulator.

## Product invariants שאסור לשבור
- `LauncherActivity` היא exported boundary אינרטית בלבד ומעבירה ל-Home.
- `HomeActivity`, `QuickHelpActivity`, `MainActivity`, `SmsSentReceiver` הם `exported=false`.
- widget הוא fast path one-press דרך app-created `PendingIntent` ל-QuickHelp.
- static shortcut אינו direct SOS.
- RED routes only to exact private contact selected מראש.
- אותה פעולה: direct SMS attempt כאשר מותר/זמין + WhatsApp prepared לאותו יעד ולאותה הודעה.
- אין picker, target substitution או WhatsApp UI automation במסלול החירום.
- RecentDispatchGuard persistence fail-closed; recreation/process death אינם יוצרים duplicate SMS.
- `makePrimary`, `removeContact`, clear ו-target changes transactional; כשל persistence מחזיר מצב קודם וה-UI מודיע שלא נשמר.
- SecureStore fail-closed; אין infer/overwrite/send אם הנתונים לא נקראים.
- שום גוף רשמי אינו יעד אוטומטי של הרמזור.
- אין READ_SMS/RECEIVE_SMS/READ_CONTACTS/INTERNET/location/microphone/CALL_PHONE ללא שינוי מוצר מפורש שעבר review.

## P6 / P7
P6 דורש Android אמיתי + SIM matrix; emulator אינו תחליף. P7 signed release רק דרך `ci/android_signed_release.sh` והמסלול המוגן. Candidate AAB הוא `UNSIGNED_TEST` ואינו Play upload candidate. SEND_SMS רק תחת ה-use case הרשמי `Physical safety/emergency alerts to send SMS`; Play reject → no bypass, prepared-SMS fallback.

## גבולות
- Android + Google Play בלבד כרגע. iOS עתידי.
- אין עבודה על Studio Shmidt כאן.
- אין paid trial, pay-as-you-go, credits בתשלום, card-required flow, public repo או privacy weakening.

## כללי פעולה ב-Work
- לא לשאול את מיכאל לבחור branch/tool/CI כאשר אפשר להחליט לבד.
- NO-STANDBY: אם builder חסום, לעבור לספק הבא או לבצע עבודה ממשית שמקדמת P1–P4.
- אם אתר דורש login/2FA/consent שלא ניתן לבצע אוטונומית, להחזיר למיכאל פעולה אחת בלבד, מדויקת וקצרה.
- לדווח רק על APK/AAB מאומתים, PASS/FAIL אמיתי, תיקון משמעותי, provider transition, release decision או פעולה אחת שרק מיכאל יכול לבצע.

## מצב כניסה
בכל שימוש ב-Work יש להתעלם מכל RC/SHA היסטורי. Release Truth החי קובע את ה-BUILD TARGET; artifact מתקבל רק אם `SOURCE_COMMIT` תואם לו בדיוק.
