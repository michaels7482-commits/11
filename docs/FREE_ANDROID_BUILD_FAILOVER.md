# SOS Android — Zero-cost build failover matrix

עודכן: 13.09.2026

מטרה: לא להיות תלויים ב-GitHub Actions. כל הנתיבים כאן חייבים לבנות את **אותו branch / אותו SHA** דרך `bash ci/android_candidate_build.sh`, ולהפיק APK + AAB + SHA256 + SOURCE_COMMIT + log. המאגר נשאר פרטי. אין כרטיס אשראי, אין pay-as-you-go ואין פתיחת repo לציבור.

## בסיס משותף לכל הספקים
- Candidate build: `bash ci/android_candidate_build.sh`.
- Signed release: `bash ci/android_signed_release.sh` עם keystore וסיסמאות דרך protected secrets בלבד.
- Worker שכבר כולל Android SDK 36 משתמש בו ישירות.
- Linux worker כללי יכול להפעיל `ci/bootstrap_android_sdk.sh`, שמוריד Android command-line tools רשמיים ומתקין API 36 / Build Tools 36 / platform-tools.
- bootstrap אינו מאשר רישיון בשם המשתמש בשקט. התקנת packages חדשה מתבצעת רק בסביבה שבה `SOS_ANDROID_SDK_LICENSES_ACCEPTED=1` הוגדר לאחר הסכמה תקפה; אחרת מתקבל `BUILD_TOOLCHAIN_BLOCKED` ולא כשל קוד.
- `tools/preflight_all.py` דורש שה־config generators יהיו idempotent מול HEAD. אם apply משנה tracked source, אין build עד שהשינוי נבדק ונשמר ב־repo.

## סדר ניסיון

### A1 — GitHub Codespaces
- מכסה חינמית נפרדת מ-GitHub Actions בחשבון אישי.
- GitHub Free: 120 core-hours + 15GB-month; GitHub Pro: 180 core-hours + 20GB-month.
- אפשר להתחיל שימוש במכסה הכלולה בלי אמצעי תשלום; אחרי מיצוי המכסה השימוש נחסם אם אין אמצעי תשלום.
- private repository בבעלות חשבון אישי נתמך.
- repo מוכן: `.devcontainer/devcontainer.json` + `.devcontainer/sos_build.sh`.
- deep link ל-candidate: `https://codespaces.new/michaels7482-commits/11/tree/candidate/sos-integrated-2026-09-12?quickstart=1`
- החיבור GitHub הזמין ב-ChatGPT אינו חושף כרגע פעולת יצירת Codespace, לכן אין לטעון שהוא הופעל אוטונומית.
- מקור: https://docs.github.com/en/billing/concepts/product-billing/github-codespaces
- מקור: https://docs.github.com/en/codespaces/about-codespaces/what-are-codespaces

### A2 — Floot native / Linux worker — HOLD במצב הנוכחי
- Project קיים: `SOS Build Worker` (`c314bbfa-0ccf-4912-ab66-f9cf16120261`).
- בדיקה טרייה אחרי איפוס 13.09.2026: plan `free`, native builds used `0`, remaining `2`, reset חודשי `2026-10-01T00:00:00Z`.
- בדיקת עץ הפרויקט הראתה שזה פרויקט Floot נפרד עם `mobileAppId` = `app.floot.uc314bbfa0ccf4912ab66f9cf16120261`, ולא checkout של `michaels7482-commits/11` ולא source tree של Android SOS הקנוני.
- לכן **אסור לצרוך native build** מהפרויקט הזה כמועמד SOS: זה היה בונה מוצר/Package אחר ומפר את same-SHA/source-of-truth rule.
- `run_code_in_vm` של Floot רץ ב-temp isolated ללא גישה לקבצי הפרויקט וללא GitHub private credentials, ולכן אינו מסלול checkout אוטונומי ל-repo הפרטי דרך החיבור הנוכחי.
- אפשר להחזיר Floot למסלול רק אם בעתיד תהיה יכולת מוכחת לבצע checkout ל-private repo באותו SHA ולהריץ את `ci/android_candidate_build.sh` בלי token בצ׳אט ובלי פיצול מוצר.

### A3 — CircleCI Free
- Free: ללא כרטיס; עד 6,000 דקות build על small Docker לפי עמוד התמחור.
- private builds נתמכים במכסת Free.
- repo מוכן: `.circleci/config.yml` עם Android 36, cache ו-build script קנוני.
- מקור: https://circleci.com/pricing/

### A4 — Buildkite Free hosted Linux
- Free: ללא כרטיס; עד 2,000 Linux vCPU minutes/month.
- hosted agents תומכים private GitHub אחרי התקנת GitHub App עם short-lived read token ל-repo.
- repo מוכן: `.buildkite/pipeline.yml`.
- מקור: https://buildkite.com/pricing/
- מקור: https://buildkite.com/docs/agent/buildkite-hosted/code-access

### A5 — GitLab Free CI
- Free: $0; להשתמש כ-build-only private mirror/import בלבד; GitHub נשאר Source of Truth.
- repo מוכן: `.gitlab-ci.yml`.
- כל mirror/build חייב להוכיח `SOURCE_COMMIT.txt` = GitHub canonical SHA.

### A6 — Codemagic Individual Free
- 500 free build minutes/month בחשבון אישי על Mac mini M2.
- billing נוסף הוא מסלול נפרד; אין להפעיל billing.
- repo מוכן: `codemagic.yaml` עם candidate-only trigger, cancel-previous ו-cache.
- מקור: https://docs.codemagic.io/billing/pricing/

### B1 — Appcircle Starter
- Starter מיועד ל-Android CI וכולל free allowance; לפני חיבור יש לאמת signup טרי שאין דרישת כרטיס.
- אם מופיע billing/card — לעצור.

### B2 — Semaphore
- free credits ו-private GitHub זמינים; לפני חיבור יש לאמת שאין payment method נדרש.
- repo מוכן: `.semaphore/semaphore.yml`.

### B3 — Buddy Free
- free pipeline allowance ו-GitHub/Android CI נתמכים.
- להשתמש רק אם מסלולי A לא זמינים; אין לפצל Source of Truth.

## TESTED HOLD / REJECT

### GitHub-hosted Actions — INFRASTRUCTURE/QUOTA (confirmed after 00:00 UTC on 13.09.2026)
- run `34727531809` על SHA `599aef910ff3449b0aa08686ead35085e3e05460` התחיל ב-`2026-09-13T00:16:06Z` ונכשל לפני כל Step.
- job: `runner_id=0`, `steps=[]`, ללא runner/log execution.
- run `34727575987` על SHA `e83dcec5d2b891aeaf605dad05d74824a764a228` חזר באותו מצב ב-`2026-09-13T00:17:10Z`.
- לכן החסם אינו רק daily reset שטרם קרה. אין retries עיוורים נוספים עד evidence שהמכסה/runner חזרו.
- workflow הוקשח כך ש-docs-only pushes אינם מפעילים Android build, כדי לא לבזבז מכסה עתידית.

### Base44 built-in/free route — REJECT for canonical Android build (confirmed 13.09.2026)
- האפליקציה המחוברת קיימת, אבל ניסיון להשתמש ב-sandbox shell כדי לבצע checkout/build של המקור הקנוני נחסם עם `PREMIUM_REQUIRED`: direct shell/file sandbox bridge דורש Builder plan ומעלה.
- הכלל בפרויקט אוסר upgrade, paid trial או card-required route, ולכן sandbox shell אינו מסלול מותר.
- ה-free built-in AI builder (`edit_base44_app`) מיועד לעריכת אפליקציית Base44 עצמה; הוא אינו מספק evidence של checkout ל-private repo `michaels7482-commits/11` באותו SHA והרצת `ci/android_candidate_build.sh`.
- לכן אין להשתמש בו כדי לייצר "SOS APK" חלופי: זה היה מפצל Source of Truth ולא עומד ב-same-SHA artifact contract.
- אפשר לבחון מחדש רק אם Base44 יחשוף במסלול חינמי יכולת מוכחת checkout ל-private canonical repo + shell/build של אותו SHA בלי billing.

### Local ChatGPT container — HOLD (confirmed 13.09.2026)
- Java 21 קיים, אבל Android SDK/Gradle/Docker/Podman/`gh` אינם מותקנים.
- Python/shell internet ו-download של Android command-line tools נבדקו ונחסמו.
- אין local SDK/cache שמיש.
- לכן ה-container אינו current-head Android builder כרגע.

### Hugging Face Jobs — REJECT (confirmed 13.09.2026)
- החשבון מחובר, אך Jobs הוא pay-as-you-go ודורש יתרת קרדיט חיובית.
- אינו תואם NO-CARD / NO-PAID ולכן לא מריצים אפילו build ניסיון.

### Azure DevOps hosted agents — HOLD (confirmed 13.09.2026)
- Microsoft מפרסמת free tier של עד 1,800 דקות/month לפרויקט פרטי, אך ההקצאה לפרויקט פרטי תלויה בקישור הארגון ל-Azure subscription.
- בגלל גבול no-billing/no-card שלנו, אין לפתוח subscription או billing רק לצורך build.

### Vercel Hobby — HOLD
- מתאים ל-web deployment ולא מספק כרגע דרך אוטונומית לקחת את private Android repo ולבנות native artifact מתוך החיבור הקיים.

### Netlify Free — HOLD
- אין כרגע Android native build route אוטונומי דרך החיבור הקיים.

### Replit — REJECT/HOLD
- נבדק ודרש active subscription עבור המסלול שניסינו. לא לחזור אלא אם מצב החשבון/המוצר השתנה.

### Bitrise — HOLD
- מקורות רשמיים שנבדקו נתנו תמונה לא עקבית לגבי Hobby לעומת trial/card. אין להשתמש עד אימות חד-משמעי חדש.

### Public-repo tricks — REJECT
אסור להפוך את repo לציבורי כדי לקבל CI חינם.

### Paid trials / card verification — REJECT
גם חיוב אימות קטן או trial שלא מחייב בפועל אינו מתאים לכללי הפרויקט אם נדרש כרטיס.

## כלל מעבר בין ספקים
1. sync HEAD טרי של `candidate/sos-integrated-2026-09-12`.
2. provider חייב checkout לאותו SHA.
3. להריץ `bash ci/android_candidate_build.sh` — אין build logic חלופי.
4. PASS דורש `dist/ci/status.txt=result=PASS`, APK+AAB לא ריקים, `SOURCE_COMMIT.txt` = אותו SHA ו-SHA256 לשני הקבצים.
5. AAB ללא חתימת release מאושרת הוא build evidence בלבד, לא קובץ להעלאה ל-Google Play.
6. לאחר APK ראשון אמיתי יש להריץ `SOS_VERIFY_REPRODUCIBLE=1 bash ci/android_candidate_build.sh` כדי לבדוק clean-build reproducibility.
7. Signed Play candidate חייב לעבור `ci/android_signed_release.sh`; signing secrets לעולם אינם נכנסים ל-repo/logs.
8. real-device/SIM acceptance נשאר gate נפרד לפני public release.
