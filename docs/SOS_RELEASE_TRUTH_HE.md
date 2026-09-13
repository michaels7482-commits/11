# SOS — מקור אמת לשחרור

עודכן: 13.09.2026

מסמך זה הוא מקור האמת התפעולי לפרויקט „לא מחכים לקצה”. קוד וראיות Build קודמות לכל ניסוח במסמך.

## 1. מקור אמת ומועמד Build

- מאגר פרטי: `michaels7482-commits/11`
- ענף פיתוח קנוני: `candidate/sos-integrated-2026-09-12`
- בכל ריצה מושכים HEAD טרי; אין SHA קבוע שמחליף את הענף הקנוני.
- BUILD TARGET הקפוא הנוכחי: `build/sos-rc-2026-09-13-7e7295b` ב-SHA `7e7295b66db94f3b40d5260eb9d5b224fe25e23d`.
- כדי למנוע HEAD drift בזמן Build חיצוני, מותר ליצור **frozen build snapshot** מ-SHA שכבר עבר review. ה-artifact שייך ל-SHA הקפוא שנבנה בפועל, ולא ל-HEAD עתידי שנוצר אחריו.
- snapshot `build/sos-rc-2026-09-13-6fa04e9` נפסל: Codespaces השתמש ב-Docker tag משתנה וה-preflight לא אכף את devcontainer, ולכן provenance של build ראשון לא היה נעול מספיק.
- snapshots קודמים נפסלים אם נמצא בהם סיכון מוצר/אבטחה/פרובננס מהותי לפני build. בפרט snapshot `build/sos-rc-2026-09-13-d1a4bd4` אינו מועמד לאחר שנמצא external shortcut RED attack surface.

## 2. P1 — one-press safety truth

המסלול הקנוני כעת:
- לחיצה 🔴 **מתוך Home הפנימי** → `QuickHelpActivity`.
- home-screen SOS widget → `QuickHelpActivity` ישירות באמצעות `PendingIntent` שנוצר בידי האפליקציה; זהו fast path one-press מאושר.
- Android static shortcut **אינו** מפעיל SOS ישירות. הוא פותח רק `LauncherActivity` אינרטית ומיוצאת, שמעבירה ל-`HomeActivity` הפנימית; משם נדרשת לחיצה 🔴 של המשתמש.
- `HomeActivity`, `QuickHelpActivity`, `MainActivity` ו-`SmsSentReceiver` הם `exported=false`.
- אסור להוסיף ל-`LauncherActivity` או ל-static shortcut action חיצוני שמפעיל RED/SMS/QuickHelp; אפליקציה אחרת יכולה להפעיל Activity מיוצאת ולכן זו boundary אבטחה מחייבת.

בתוך one-press:
- יעד RED פרטי מדויק נבחר מראש בזמן רגוע.
- אותה פעולה מנסה SMS ישיר כאשר התנאים מאפשרים ופותחת WhatsApp לאותו יעד עם אותה הודעה מוכנה.
- אין החלפת יעד אוטומטית.
- callback SMS חד-פעמי ו-immutable; Activity recreation אינה שולחת SMS נוסף.
- SecureStore/Keystore fail-closed.
- no-SIM / no-default-SIM / permission denied / transport failure / timeout / WhatsApp missing נשארים על אותו יעד ומפעילים fallback בטוח.

`tools/check_one_press_contract.py` ו-`tools/release_gate_77.py` נועלים את גבול ה-Launcher/shortcut החדש.

## 3. P2–P3 — Home / Accessibility / Static gates

- Home ממוקד: רמזור פיזי כהה, 3 נורות עגולות גדולות, צ'קלקת SOS אדום/כחול סטטית, פעולה משנית אחת.
- ללא flashing/pulse/auto-animation.
- RTL, Dark Mode, TalkBack, large text/touch targets.
- Theme/Content/Store הם config-first.
- support contacts שלא אומתו ישירות נשארים quarantine.

שער יחיד לפני build: `python3 tools/preflight_all.py`.
הוא כולל generated-source cleanliness, source-tree cleanliness, org/theme sync, support verification, operator editability, Store/Privacy/Policy, SEND_SMS/Play, contact scaling, SecureStore, one-press, failover/provider config, signing isolation, pinned Codespaces image, 77 gate, toolchain contract, Android 16 UI ו-Play readiness.

אין לרשום PASS ללא execution evidence על אותו SHA.

## 4. P4 — Build truth

פקודת build provider-neutral יחידה:

`bash ci/android_candidate_build.sh`

היא חייבת להפיק על אותו SHA:
- APK אמיתי ולא ריק.
- AAB אמיתי ולא ריק.
- `SOURCE_COMMIT.txt`.
- `status.txt` עם PASS.
- build log.
- Android Lint PASS.
- package/version/minSdk/targetSdk/permissions/signature evidence.
- SHA-256 ל-APK+AAB.
- no unexpected native `.so`; 16 KB zipalign gate.
- לאחר artifact ראשון אמיתי: reproducibility run עם `SOS_VERIFY_REPRODUCIBLE=1` כאשר toolchain דטרמיניסטי.

Toolchain locked: AGP 8.11.1 + Gradle 8.13 + JDK 17 + compile/target 36 + Build Tools 36.0.0 + Android command-line tools rev 15859902. Gradle distribution checksum מאומת.

## 5. CI / Build failover

GitHub-hosted או self-hosted job נשאר INFRASTRUCTURE/RUNNER כאשר מתקבל `runner_id=0/NULL`, `steps=[]/null` וללא logs. זה אינו CODE FAILURE ואין לבצע retries עיוורים.

מסלול ראשון: GitHub Codespaces על frozen approved snapshot. `.devcontainer/sos_build.sh` הוא wrapper דק בלבד: הוא קורא ל-`ci/android_candidate_build.sh`, אינו משנה את source branch, ואחרי PASS רשאי לפרסם evidence רק לענף `artifacts/sos-codespaces` דרך `ci/publish_codespaces_artifacts.sh`.

Codespaces חייב להשתמש ב-image immutable זהה למסלולי container שנבדקו:
`saschpe/android-sdk@sha256:316f22cf82e99c5b9aff0cfd2d7d8a50105943c6a1bb208f237108174de48754`.
`tools/check_failover_configs.py` חייב להכשיל preflight אם ה-devcontainer חוזר ל-tag משתנה או מאבד את ה-digest המאושר.

Artifact branch מותר רק אחרי:
- `result=PASS`.
- `SOURCE_COMMIT == HEAD` של ה-snapshot שנבנה.
- SHA-256 verification.

הוא מכיל candidate evidence בלבד (`SOS_CURRENT_TEST.apk`, unsigned structural AAB, hashes/status/log/manifest). ה-AAB במסלול candidate **אינו** Play upload candidate.

Failover נוסף: CircleCI → Buildkite → GitLab → Codemagic → Appcircle → Semaphore → Buddy, ורק אם private repo + free/no-card + exact-SHA checkout + אותה פקודת build.

Floot native project אינו checkout של Android source הקנוני ולכן אין לצרוך עליו native-build allowance. Floot VM נבדק ואינו Android worker מתאים: אין persistence, Docker/Podman, Java או Git. Hugging Face Jobs נדחה כ-pay-as-you-go; Replit נדחה כל עוד דורש subscription.

## 6. Signed Release / Google Play

`ci/android_signed_release.sh` הוא מסלול Release נפרד מ-candidate build:
- secrets מגיעים רק דרך protected release environment.
- stale release artifacts נמחקים fail-closed.
- Gradle checksum מאומת.
- APK/AAB חייבים להיות חתומים באותו certificate SHA-256 של release keystore.
- AAB JAR verification משתמש ב-non-strict verification + `jar verified.` מפורש, משום Android upload certificate יכול להיות self-signed; certificate identity נבדקת בנפרד.
- zipalign 16 KB evidence חובה.
- `.github/workflows/release-product.yml` משתמש ב-`contents: read`, environment `production-release` ו-actions pinned ל-immutable commit SHAs.

Google Play:
- applicationId: `app.lomehakim.sos`.
- compile/target SDK 36.
- `SEND_SMS` רק תחת use case `Physical safety/emergency alerts to send SMS` ובהתאמה מלאה בין behavior, disclosure, Store Listing, Privacy, Data Safety ו-Permissions Declaration.
- אין READ_SMS/RECEIVE_SMS/READ_CONTACTS/location/microphone/CALL_PHONE/INTERNET בלי review עתידי מפורש.
- אם Play דוחה חריג SEND_SMS: אין עקיפה; עוברים למסלול Play-safe עם prepared SMS.

## 7. Runtime / physical acceptance

Release ציבורי אסור עד evidence אמיתי על אותו build/source:
1. Launcher → Home.
2. לחיצה 🔴 בתוך Home → QuickHelp.
3. widget one-press → QuickHelp.
4. static shortcut → Launcher/Home בלבד; אסור direct SOS dispatch.
5. permission allow/deny.
6. SIM יחיד, dual-SIM, no-default subscription.
7. SMS success/failure/timeout.
8. WhatsApp standard/business/absent.
9. restart/widget persistence.
10. RTL, Dark Mode, 130% font, TalkBack.
11. Samsung/Pixel אמיתי ככל שנגיש; emulator אינו תחליף ל-SIM/carrier acceptance.

## 8. ניהול ומסירה

מקורות ניהול בסיסיים:
- `org-config/content-he.json`
- `org-config/theme-he.json`
- `org-config/store-listing-he.json`
- `org-config/EDIT_ME_FIRST_HE.md`
- `APPLY_BASIC_CHANGES.cmd`
- `python tools/apply_operator_config.py`

מנהל עתידי רשאי לשנות תוכן, מיתוג, צבעים ופרטי הפצה במסגרת Gates. Theme/content אינם רשאים לשנות יעד SOS, ניתוב בטיחותי, SEND_SMS, fallback, הצפנה, SecureStore או מספרי חירום.

## כלל עליון

הוכחה לפני הכרזה. חסם של ספק אינו חסם של הפרויקט. אין להעביר למיכאל ניהול CI/Gradle/YAML/billing. אם פעולה פיזית באמת בלתי-נמנעת, מחזירים פעולה אחת בלבד.
