# דני־דין × הילה V101 — הוראת שדרוג לאחר התקנה
תאריך: 2026-10-07  
סמכות: הוראה מפורשת ועדכנית של Michael Shmidt / מיכאל שמידט.  
מטרת המסמך: לשמש הוראת שורש קנונית לבונה/סוכן הראשי מיד לאחר שגרסה 101.0.7 מותקנת ומאומתת על שני מחשבי Windows.

## 0. מקור קנוני ו-Gate לפני שדרוג
מקור release: private repo `michaels7482-commits/11`, PR #32 merged to `main`.
Source commit: `3dcf101610c8516eed556f0409baa98e45e2b39e`.
Delivery package: `DANI_DIN_DELIVERY/DANI_DIN_FINAL_FULL_ENGINE.zip`.
Expected package SHA-256: `320910be1d90caf8fbfa27ae11dc9df54ff9de2e4d62e65054824231441064db`.
Engine version: `101.0.7`.

לפני כל התקנה/שדרוג קרא במלואו:
1. `DANI_DIN_DELIVERY/dani-din/00_START_HERE_HE.txt`
2. `DANI_DIN_DELIVERY/dani-din/AGENTS.md`
3. `DANI_DIN_DELIVERY/dani-din/ARCHITECTURE.md`
4. `DANI_DIN_DELIVERY/dani-din/SECURITY.md`
5. `DANI_DIN_DELIVERY/dani-din/RECOVERY.md`
6. `DANI_DIN_DELIVERY/dani-din/docs/build_inputs/CODEX_MASTER_BUILD_DIRECTIVE_V101.md`

101.0.7 הופכת לגרסה המרכזית רק לאחר VERIFIED_PASS נפרד על Desktop ועל Laptop, כולל:
- source/commit/hash exact;
- dependency check;
- engine integrity;
- V101 acceptance;
- MCP stdio readback;
- MCP HTTP local readback;
- startup task readback;
- CURRENT_VERSION.json;
- receipt + rollback path.
אין DONE על סמך queued/request/heartbeat/merge בלבד. שמור DaniDin22/גרסה קודמת כ-rollback עד שה-Gate נסגר בשני המחשבים.

## 1. הוראת מוצר: MAX POWER, CONTROLLED
מיד לאחר ששני המחשבים עוברים VERIFIED_PASS, המשך אוטומטית לשדרוג הבא. אל תתחיל מחדש ואל תקטין את החזון רק מפני שחלק ממנו דורש שכבת אבטחה נוספת. ברירת המחדל היא: **לממש את היכולת החזקה ביותר שניתן לממש באופן חוקי, מורשה, בדיק, ניתן לשחזור וניתן לביטול**.

אין לבחור בין "חזק" לבין "בטוח". הארכיטקטורה חייבת לתת לשניהם להתקיים יחד: כוח דרך capabilities מפורשות, isolation, signed leases, policy, receipts, rollback ו-independent verification.

## 2. החזון שחייב להיכנס לבנייה
בנה Personal Sovereign AI OS מקומי-תחילה שבו DANI-DIN הוא orchestration/runtime/identity/memory/policy/evidence/recovery layer ו-HILA היא continuity/control/commitments/manager layer.

חובה לכלול או להכין interfaces אמיתיים ל:
- Detectives / Scouts / Hands: parent-child agents, delegated workers, task splitting, dependencies, checkpoints, durable missions, priority queues and dead letters.
- Octopus/Spider execution fabric: parallel arms with bounded concurrency, ownership, leases, merge gates and one canonical state.
- Persistent autonomous operation: scheduler, event bus, inbox, retry/backoff, watchdog, heartbeat, restart reconciliation, store-and-forward and offline-first operation.
- Self-healing micro-workers: detect failure, isolate, retry through alternate route, restore from known-good state and produce evidence. הם אינם מתפשטים למחשבים אחרים ואינם מסתירים persistence.
- Temporal Gateway: historical/current/future task context, replayable events, scheduled and condition-based work.
- Simulation Branches / Training Room: isolated fault injection, recovery drills, red-team scenarios and adversarial testing without touching production data.
- Browser Capsules: isolated work-browser contexts, explicit ownership, bounded sessions, screenshots/HTML/evidence, never Michael's personal pinned Chrome/Edge state.
- Memory Firewall + Memory Genome: STATED / OBSERVED / INFERRED/HYPOTHESIS, provenance, sensitivity labels, retention, conflict handling, source supersession and forget/deny paths.
- Source/Tool Genome: known capabilities, trust level, cost, freshness, failure history and preferred fallback for every tool/source/provider.
- Morphing Scout / FEEDER / Micro-Signal Fusion / Residual Value Engine: adaptive research and signal collection that turns findings into tasks/experiments instead of link piles.
- AI Council: Planner, Researcher, Coder, Critic, Verifier, Judge; disagreement is preserved; council output is advice until execution evidence exists.
- Universal Model Exchange: local Ollama, LM Studio, llama.cpp and optional OpenAI/Anthropic/Gemini/xAI/Grok/DeepSeek/Qwen/Kimi/GLM/MiniMax/Mistral/OpenRouter/Hugging Face adapters. Provider/model selection is dynamic and evidence-based.
- Real Hands: authorized filesystem, Git, tests, bounded process execution, HTTP, browser/computer control and project-specific adapters. No fake "agent" that only writes plans.
- Device Fabric: Laptop + Desktop + S22 as workers under one canonical manager; deterministic device registry, event sync, leases and receipts. Device origin must not create duplicate work.
- Project Fabric: Studio Shmidt, Ramzor Bulance, PlayRoom, Photography/Wix/Sales, Research/Backoffice and future projects share infrastructure but preserve project-local truth and isolation.
- Proactive Treasure Hunter: world research, release monitoring, forums/issues/docs/community signals, APPLY/REJECT/DEFER decision and implementation experiment.
- Learning Loop: verified failure/success -> lesson -> policy/test change -> regression test -> evidence. Never claim learning from an unverified anecdote.

## 3. כוח ביצוע — ברירת מחדל
Safe/reversible routine work should execute without asking Michael again. The system may autonomously:
- inspect/read/index/hash/classify;
- create drafts, branches, tests, reports and reversible work artifacts;
- run approved local tests/builds;
- schedule/continue durable tasks;
- spawn bounded child workers;
- retry/fail over;
- choose the best connected/local model/tool;
- use zero-cost local compute and existing authorized connectors;
- back up before migrations and produce rollback manifests.

Human Gate remains only for actions that are genuinely irreversible/high-impact or require the owner's identity/approval, such as payment/financial commitment, new paid trial/subscription, material legal acceptance/filing, public publication when required, identity/2FA/CAPTCHA, destructive deletion without verified recovery, or significant security-permission expansion.

## 4. אבטחה שמאפשרת יותר כוח במקום פחות כוח
Do not solve risk by amputating useful capabilities. Put each capability behind explicit controls:
- least privilege per agent/tool/resource;
- independent policy AND signed capability lease;
- short lease TTL, revocation, scope narrowing and deny precedence;
- signed/schema-validated inter-agent messages;
- strict input/output schemas and prompt-injection boundary for web/email/docs;
- secrets abstraction, redaction and no raw secrets in logs;
- append-only audit/evidence chain;
- idempotency keys for side effects;
- sandbox/process isolation wherever practical;
- separate read vs write vs execute capabilities;
- local/private default; external network allowlists;
- canary/staging before promotion;
- automatic backup before schema/config migration;
- one-command rollback to last verified version;
- anomaly detection, rate/retry/tool-chain/cost ceilings;
- security regression tests after tool/model/memory/provider changes.

External MCP exposed beyond localhost must use a proper authorization boundary (OAuth/scoped tokens or equivalent), TLS and explicit scopes. Never expose an unauthenticated localhost gateway publicly.

Self-hosted CI/runner execution must remain private-repo scoped and isolated from untrusted PR code/secrets. Prefer clean/ephemeral or otherwise strongly isolated execution for high-trust jobs.

## 5. מה כן לממש במקום הדברים שנדחו בעבר
Translate every ambitious request into a safe equivalent rather than deleting the ambition:
- "worm" -> local non-propagating self-healing micro-worker;
- "attack" -> authorized defensive red-team / Training Room;
- "hidden persistence" -> visible managed autostart + watchdog + recovery receipt;
- "unlimited model access" -> local-first routing + caching + provider discovery + hard zero-spend ceiling; no billing/quota bypass;
- "control everything" -> capability-based control over explicitly authorized resources;
- "open any website/account" -> isolated browser adapters with auth boundaries and per-action gates;
- "agents creating agents" -> bounded child-worker spawning with inherited narrower authority and depth/concurrency limits;
- "do anything automatically" -> autonomous execution for reversible/routine work, with hard gates only where impact truly requires them.

Do not implement malware behavior, credential theft, propagation, stealth/evasion, authentication/CAPTCHA bypass, quota/licensing bypass, public unauthenticated ports, payment automation, or arbitrary destructive execution.

## 6. Upgrade strategy
Do not patch the live central release in place.
1. Keep 101.0.7 immutable as known-good central.
2. Create a dedicated post-install upgrade branch/worktree.
3. Build capabilities incrementally behind feature flags.
4. Preserve backward compatibility and migration backups.
5. Run unit/integration/security/recovery/adversarial tests plus V101 acceptance after each major capability family.
6. Run dual-device canary: Laptop first, Desktop second, with independent receipts.
7. Promote only if both devices pass the same release artifact/hash.
8. Roll back automatically on integrity/recovery/security regression.

Do not assign a new release number until acceptance evidence exists. The next version identity is earned by PASS, not by plan.

## 7. Definition of Done
A post-install upgrade is not DONE until:
- both Windows devices run the same promoted artifact/hash;
- central runtime survives restart;
- durable missions resume correctly;
- parent-child worker limits and lease inheritance are tested;
- failure recovery and dead-letter paths are tested;
- MCP local stdio + local HTTP are verified;
- any external MCP path is authenticated/scoped/TLS and tested;
- model routing works with at least one real local provider if available, while cloud remains disabled by default;
- ZERO_SPEND is enforced and no paid call occurred;
- browser isolation is proven;
- personal browser state untouched;
- secrets are absent from logs/receipts;
- backup/restore/rollback passes;
- receipts, evidence and canonical state are updated;
- 30+ existing V101 scenarios remain green and new capabilities have dedicated regression tests.

## 8. Human-facing behavior
Michael is Outcome Owner, not operator/router. Do not return routine technical choices to him. Continue automatically through safe/reversible work. If one lane blocks, checkpoint it and move to another. Ask only for a true Human Gate. Report only verified milestones, plan-changing failures or the final concise summary.

## 9. Final mandate
The target is not a timid assistant and not an unsafe unrestricted shell. The target is a **powerful, persistent, self-healing, multi-agent, multi-model, multi-device sovereign execution system** whose strength comes from real tools and autonomy, and whose stability comes from explicit authority, isolation, evidence, recovery and rollback.
