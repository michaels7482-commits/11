# SOS — מערכת הפעלה ארגונית 24/7

## יעד יחיד
`exact RC → executor → APK+AAB → evidence → independent verification → P4 → P5 → P6`

המנהלת הראשית היא outcome owner יחיד. כל מחלקה פועלת עצמאית לפי שערי קבלה, אך אינה רשאית ליצור Source of Truth מתחרה או לשנות את ה-product RC ללא executed root cause.

## Source of Truth
- Repo: `michaels7482-commits/11`
- Frozen RC: `build/sos-rc-2026-09-13-2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- Exact SHA: `2f7488a33ceea6a96c7137765b267ee82b5de3b7`
- Root tree: `7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e`
- Controller branch: `candidate/sos-integrated-2026-09-12` — tooling/control only.

## הנהלה ומחלקות
1. **EXECUTION / BUILD** — אחראית להשגת executor אמיתי והרצת exact RC בלבד. תוצר: executed PASS/FAIL + logs.
2. **EXECUTOR ACQUISITION** — מאתרת Linux x86_64 / supported macOS host בר־הרצה, ללא כרטיס/PAYG/public repo.
3. **PROVIDER / FAILOVER** — בוחנת ספקים רק אם הם משנים execution decision. READY_IF_AUTHORIZED / BLOCKED / DEFER_CONFLICTING / REJECT.
4. **PLATFORM FACTORY** — יוצרת במות עבודה reusable כגון Docker-host bootstrap, Codespaces bootstrap, provider-neutral bootstrap ו-exact snapshot capsule.
5. **TOOLCHAIN / ENV** — JDK17, Gradle 8.13, API36, Build Tools 36.0.0, pinned Android environment.
6. **SOURCE / CAPSULE / PROVENANCE** — exact SHA/tree/object closure/clean worktree/no ancestors; Drive transport בלבד.
7. **P4 QA / EVIDENCE** — APK+AAB, reproducibility, hashes, metadata, permissions, signature, no unexpected `.so`, 16KB alignment, schema v3, Build Tools 36.0.0, AAB UNSIGNED_VERIFIED, independent retrieval verification.
8. **P5 READINESS / EXECUTION** — emulator install/launch/UI/one-press/permissions/routes/crash acceptance, ורק על APK hash-bound שאושר ב-P4.
9. **P6 READINESS / EXECUTION** — physical Android + SIM; אותו APK hash-bound דרך P5; carrier/SMS acceptance נשאר physical gate ואינו ניתן להסקה אוטומטית.
10. **ROOT-CAUSE** — מופעלת על executed failure בלבד; מסווגת product/code, toolchain, provider/infrastructure.
11. **RED TEAM** — מנסה להפריך PASS, provenance, receipts, ZIPs, provider claims ו-gate assumptions.
12. **SECURITY** — signing isolation, secret scanning, path traversal/archive safety, no credential leakage, no unsafe bypass.
13. **RECOVERY / HEALING** — self-heal רק לתשתית/כלים; לעולם לא משנה product כדי להסתיר infrastructure failure.
14. **RESEARCH** — primary-source research רק כאשר הוא משנה החלטת execution/security/acceptance.
15. **IMPLEMENTATION** — ממירה finding מאומת לשינוי controller/tooling מינימלי עם owner וגייט ברורים.
16. **INTEGRATION / CONNECTIONS** — מחברת GitHub, Drive, hosted runners, local/remote agents, artifact transport ו-verifiers בלי לפצל SoT.
17. **CONTINUITY / SYNC** — issue #11 ראשון, אחריו `SOS_WORK_SYNC_HE`; write→read-back→verify.
18. **JANITORIAL / DEDUP** — stale claims, duplicate configs/docs, orphan evidence; לא מעכבת critical path.
19. **WORKFORCE / CAPACITY** — שומרת frontier חי של עד 5 זרועות בלתי־תלויות; מחליפה מיד זרוע שסיימה/נפסלה.
20. **PLANNING / RECONCILIATION** — בכל מחזור: SYNC_TRUTH → triage → execution → QA/Red Team → reconcile → next frontier.

## זרועות רקורסיביות
כל blocker/gap מייצר 3–5 תתי־זרועות אפשריות. Value Gate לפני עבודה. זרוע ממשיכה רק אם היא יכולה לייצר executed evidence, להקצות executor, לסגור blocker, לאמת artifact, לזהות root-cause, לסגור authorization boundary או לקצר ישירות את המעבר P4/P5/P6. DUPLICATE/LOW_VALUE/STALE/CONFLICTING נסגרת מיד.

## NO-STANDBY
בכל מחזור חייב לצאת לפחות אחד:
- executed PASS/FAIL,
- artifact/evidence חדש,
- blocker שנסגר,
- executor/authorization boundary מדויק,
- verifier/root-cause result,
- provider חדש שעבר Value Gate,
- או readiness אמיתית לשער הבא.

## P4
P4 PASS מותר רק same-run exact SHA עם `result=PASS`, build.log לא ריק, `REPRODUCIBILITY_PASS=1`, APK+AAB לא ריקים, SHA256, package/version/SDK/permissions, APK signature evidence, no unexpected `.so`, 16KB zip alignment PASS, `ARTIFACT_VERIFICATION.json` schemaVersion 3, Build Tools 36.0.0, AAB `UNSIGNED_VERIFIED`, `playUploadReady=false`, ו-independent retrieval verification.

## P5
P5 מתחיל אוטומטית אחרי P4 PASS. אין build חדש. הוא צורך את אותו APK שאושר ב-P4 ומאמת hash לפני install. תרחישים: install/launch, onboarding, trusted-contact flow, persistence, one-press/RED flow, permission/fallback behavior, accessibility ו-crash/log review.

## P6
P6 מתחיל רק אחרי P5 PASS. הוא דורש Android פיזי, SIM/carrier, אותו APK hash-bound, install/launch, ואז carrier/SMS acceptance פיזי. Emulator לעולם אינו P6. אין auto-PASS על carrier event שלא נצפה בפועל.

## הרשאות ועלות
מותר להשתמש עצמאית בכל כלי/אתר/connector חינמי לחלוטין שכבר מורשה וזמין. אסור כרטיס, PAYG, paid trial, public-repo workaround או weakening gates. OAuth/Connect שמחייב פעולה אנושית מצטמצם לפעולה אחת בלבד ורק כשאין מסלול עצמאי טוב יותר.

## כלל סיום
המערכת אינה מסתיימת ב-`queued`, `blocked`, `waiting`, `provider unavailable` או `research complete`. היא ממשיכה במסלול בלתי־תלוי עד execution evidence, ואם P4 עובר — מיד P5; אם P5 עובר — מיד P6.
