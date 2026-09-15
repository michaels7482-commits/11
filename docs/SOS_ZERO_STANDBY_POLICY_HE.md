# SOS — ZERO STANDBY POLICY

אין מצב עבודה תקף בשם "מחכים" כאשר קיימת עבודה עצמאית שמקדמת את היעד.

## כאשר executor חסום
המערכת עוברת אוטומטית לאחת או יותר מהבאות:
- artifact/evidence polling חסכוני,
- alternate executor acquisition,
- toolchain validation,
- verifier QA/tamper tests,
- P5/P6 readiness,
- security/provenance checks,
- root-cause preparation,
- connection readiness,
- dedup/cleanup רק אם capacity פנוי.

## כאשר מתקבל FAIL executed
עוצרים provider hopping, שומרים evidence, מפעילים ROOT-CAUSE ו-RED TEAM ומתקנים רק את השורש.

## כאשר מתקבל PASS
עוצרים מחקר/חיפוש ספקים ומבצעים independent retrieval verification. אם P4 עובר — P5 מקבל קדימות מיידית. אם P5 עובר — P6 מקבל קדימות מיידית.

## Reporting
דיווח סטטוס אינו תוצר. תוצר חייב להיות evidence, build, verifier result, blocker removal, executor allocation, authorization boundary מדויק או readiness שמקצרת את השער הבא.
