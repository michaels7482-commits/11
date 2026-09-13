# SOS — Build פרטי ב-Codespaces בלחיצה אחת

מסלול failover פרטי ל-Android כאשר GitHub-hosted אינו מקבל runner. מקור האמת תמיד קודם לקישור במסמך זה.

## BUILD TARGET חי

https://codespaces.new/michaels7482-commits/11/tree/build/sos-rc-2026-09-13-1fafe8b1a6c348cb3bc22ac42cb1677664841508?quickstart=1

- branch: `build/sos-rc-2026-09-13-1fafe8b1a6c348cb3bc22ac42cb1677664841508`
- exact SHA: `1fafe8b1a6c348cb3bc22ac42cb1677664841508`

לפני כל שימוש חובה לקרוא fresh את:
- `docs/SOS_RELEASE_TRUTH_HE.md`
- `docs/EXECUTION_PRIORITY.md`

אם הם מצביעים ל-RC חדש יותר — החדש גובר ואין לבנות את הקישור הישן.

## חוזה המסלול

1. Codespace נפתח על full-SHA frozen RC, לא על moving candidate.
2. `.devcontainer/devcontainer.json` משתמש ב-toolchain image immutable המאושר.
3. `postCreateCommand` מפעיל `.devcontainer/sos_build.sh`.
4. נדרשים `SOS_REQUIRE_FROZEN_RC=1` ו-`SOS_VERIFY_REPRODUCIBLE=1`.
5. build מתבצע רק דרך `ci/android_candidate_build.sh` הקנוני.
6. PASS דורש preflight, lint, APK+AAB, exact package/version/sdk/permissions, signature state, 16KB zipalign, hashes, build log, exact `SOURCE_COMMIT` ו-same-run reproducibility.
7. publication מותרת רק לענף immutable `artifacts/sos-codespaces-<FULL_SOURCE_SHA>`; אין force-push ואין branch משותף.
8. אם artifact branch כבר קיים, idempotent PASS מותר רק אחרי complete nonempty evidence + content consistency מול bytes של APK/AAB + exact source SHA.

## איסורים

- אין כרטיס אשראי / paid trial / overage.
- אין repo ציבורי.
- אין החלשת gate או signing isolation.
- אין build של candidate נע.
- אין הכרזת PASS ללא artifact אמיתי.

אם יצירת Codespace דורשת owner-only UI במשטח הפעיל, זה **אינו standby**: עוברים מיד ל-provider הבא או ל-Local Windows P4 / עבודה ממשית P1–P4. אין להחזיר למיכאל בקשת לחיצה כברירת מחדל.
