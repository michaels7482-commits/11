# SOS — WORKFORCE FRONTIER

מטרת המסמך: להחזיק כוח עבודה פעיל גם כאשר הזרוע הקריטית חסומה.

## Frontier קבוע — עד 5 זרועות פעילות במקביל
1. **EXECUTION NOW** — executor חי ל-exact RC.
2. **FAILOVER EXECUTOR** — host/supplier חלופי decision-relevant.
3. **TOOLCHAIN / PLATFORM** — סביבת Android reproducible ומסלולי bootstrap.
4. **QA / EVIDENCE / RED TEAM** — verifiers, artifact intake, tamper tests, receipts.
5. **NEXT-STAGE READINESS / RECOVERY** — P5/P6 readiness, recovery, security, continuity.

## Workforce refill
כאשר זרוע נסגרת ב-PASS/FAIL/REJECT/LOW_VALUE:
- סגור אותה עם evidence קצר.
- בחר את ה-gap בעל Expected Value הגבוה ביותר.
- צור 3–5 תתי-זרועות אפשריות.
- הפעל Value Gate.
- הכנס רק את הטובה ביותר ל-frontier; השאר נשמרות backlog ולא רצות סתם.

## Capacity priorities
P0: executed exact-RC build / artifact verification.
P1: executor allocation / authorization boundary / root-cause executed failure.
P2: P5/P6 readiness שחוסכת זמן מיד לאחר PASS.
P3: security/provenance/recovery שמונעים false PASS או איבוד עבודה.
P4: cleanup/dedup/docs רק בזמן idle capacity.

## Burden transfer
אין להעביר למיכאל:
- בחירת provider,
- בחירת branch,
- פקודות build,
- השוואת CI,
- איסוף logs,
- בדיקת hashes,
- ארגון evidence,
- תכנון P5/P6.

מותר לבקש ממנו רק פעולה שאי אפשר לבצע מרחוק: OAuth/Connect אינטראקטיבי שהמערכת דורשת, הפעלת מכשיר פיזי/SIM, או פעולה מקומית שאין לה executor חלופי. גם אז — פעולה אחת בלבד.
