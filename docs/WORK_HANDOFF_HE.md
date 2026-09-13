# SOS רמזור — WORK HANDOFF

עודכן: 13.09.2026

## מטרה

להוציא APK/AAB אמיתיים ומאומתים של Android „לא מחכים לקצה”, בלי להפוך את מיכאל למנהל טכני, בלי כרטיס אשראי, בלי repo ציבורי ובלי PASS ללא evidence.

## מקור אמת

- Repo: `michaels7482-commits/11`
- Candidate: `candidate/sos-integrated-2026-09-12`
- RC חי בזמן עדכון: `build/sos-rc-2026-09-13-1fafe8b1a6c348cb3bc22ac42cb1677664841508`
- SHA: `1fafe8b1a6c348cb3bc22ac42cb1677664841508`

בתחילת **כל** סבב יש למשוך fresh candidate ולקרוא:
1. `docs/SOS_RELEASE_TRUTH_HE.md`
2. `docs/EXECUTION_PRIORITY.md`
3. `docs/CODESPACES_ONE_CLICK_HE.md`

אם הם מצביעים ל-RC חדש יותר — הוא גובר אוטומטית על SHA במסמך זה.

## מצב בטיחות חי

- RED פונה רק ל-private target מדויק שנבחר מראש.
- model RED routing מחזיר canonical snapshots; target לא-כשיר מסונן.
- extension/pause/wait ו-international trunk-zero notation עמום נכשלים-סגור.
- direct SMS + WhatsApp/prepared SMS/dialer נשארים על אותו endpoint קנוני.
- duplicate guard fail-closed, כולל process death ו-clock rollback.
- background `SmsSentReceiver` לעולם אינו מנקה guard; delayed callback ישן אינו יכול לנקות guard של ניסיון חדש. הוא רק מעביר opaque result למסך החי.
- אין target substitution, אין auto-retry, אין WhatsApp UI automation.
- SecureStore ו-private-circle changes transactional/fail-closed.

## P4 PASS contract

לא לקבל „נבנה” בלי כל אלה על אותו exact SHA:
- APK + AAB לא-ריקים;
- status PASS;
- `SOURCE_COMMIT.txt` exact;
- build log לא-ריק;
- `REPRODUCIBILITY_PASS=1`;
- SHA256 לשני artifacts;
- package `app.lomehakim.sos`;
- versionCode `10000`, versionName `1.0.0`;
- minSdk `26`, targetSdk `36`;
- exact Build Tools `36.0.0`;
- SEND_SMS present וה-sensitive forbidden permissions absent;
- APK signature verified;
- mandatory 16KB zipalign PASS;
- no unexpected native `.so`;
- `ARTIFACT_VERIFICATION.json` schemaVersion 3 + `aabSignatureState=UNSIGNED_VERIFIED` + `playUploadReady=false`;
- lint PASS.

## Build routes

### Codespaces

השתמש רק בקישור החי ב-`docs/CODESPACES_ONE_CLICK_HE.md`. frozen-RC-only, same-run reproducibility, canonical build, immutable per-SHA artifact branch. אם owner-only UI חוסם יצירה — לא עוצרים ולא מבקשים ממיכאל קליק; עוברים הלאה.

### Cloud failover

CircleCI → Buildkite → Codemagic → Appcircle → Semaphore → provider חינמי/private/no-card אחר שעומד בחוזה.

Buddy DEFER עד gate approval. GitLab direct private-GitHub external אינו Free active path. Floot/Replit אינם קנוניים כאשר נדרש wrapper/rewrite.

### Local Windows P4

- `SOS_BUILD_LOCAL_WINDOWS.cmd` → `tools/local_p4_windows.ps1`.
- קורא Source of Truth מ-fresh-fetched candidate commit.
- מאמת remote frozen RC.
- detached exact-SHA worktree זמני; לא מזיז checkout פתוח.
- Git-for-Windows/MSYS בלבד; WSL נדחה.
- Python 3 אמיתי, Java 17, Android SDK 36 + Build Tools 36.0.0, verified Gradle 8.13.
- release signing vars אסורים.
- same-run reproducibility + frozen-RC mode.
- delegation only to `ci/android_candidate_build.sh`.
- success/failure evidence נשמר מחוץ ל-repo תחת `LO_MEHAKIM_SOS_OUTPUT`.

`tools/arm64_cloud_build.sh` הוא diagnostic בלבד ואינו P4: אין לקבל ממנו release evidence.

## מצב build כרגע

GitHub-hosted הופעל על ה-RC החי אך לא קיבל runner; אין steps ואין artifact. זה Infrastructure/Quota בלבד, לא code failure. אין retry עיוור. עדיין אין APK/AAB מאומתים ל-RC החי.

## אחרי P4

P5: emulator/UI — Launcher/Home/RED/widget/static shortcut/RTL/Dark/130%/TalkBack/fallbacks.

P6: Android פיזי + SIM — single/dual/no-default, permission allow/deny, success/failure/timeout/delayed callback, explicit resend, WhatsApp variants, reboot/widget.

אין P6 PASS מתוך emulator.

## NO-STANDBY / NO-CLICK-BACK

אם provider חסום — עוברים לספק הבא או מבצעים עבודה ממשית P1–P4. אין להחזיר למיכאל מספרי שגיאה, branch/tool/Gradle/CI. פעולה שלו היא מוצא אחרון בלבד אחרי מיצוי המסלולים האוטונומיים, המחוברים, החינמיים והבטוחים.
