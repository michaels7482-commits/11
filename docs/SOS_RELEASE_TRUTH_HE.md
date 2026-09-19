# SOS — מקור אמת לשחרור

עודכן: 19.09.2026

## CURRENT ACCEPTED RC — P4 PASS / P5 OPEN

- repo: `michaels7482-commits/11`
- controller branch: `candidate/sos-integrated-2026-09-12`
- immutable RC: `build/sos-rc-2026-09-18-af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- exact SHA: `af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- exact tree: `f9876a3bdf54a40a4db5e030995915c23f3bd1ea`
- APK SHA-256: `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`
- AAB SHA-256: `c16610450c9b88d041978e00064a65ebda7a021f2eb3aa30377e6657923176a7`
- P4: **PASS / CLOSED**
- next gate: **P5_EMULATOR_ACCEPTANCE_SAME_EXACT_APK**
- P6 reserved for **physical Android + SIM/carrier** after P5 PASS.

### P4 evidence

- artifact branch: `artifacts/sos-local-p4-af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- artifact commit: `99803e00d19d897495d131bacc5b27b080b18c5a`
- independent evidence branch: `evidence/sos-p4-independent-af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- independent evidence commit: `d263e2632bfba35e48e6716684f77691e43f5d8b`
- reproducibility: **PASS**
- Build Tools: **36.0.0**
- zipalign 16KB: **PASS**
- AAB signature state: **UNSIGNED_VERIFIED**
- promotion eligible: **true**
- playUploadReady: **false** until the remaining release gates and Play preparation are complete.

## P5 truth

P5 must consume exactly APK SHA-256 `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734` without rebuild or re-sign.

Required runtime evidence:
- install + launch via exported `LauncherActivity`
- Home copy / three traffic-light actions
- setup and persistence of one deterministic private target
- RED exact private-target path
- explicit SEND_SMS denied behavior
- safe user-mediated SMS-composer fallback
- dark mode + `font_scale=2.0`
- unexpected sensitive permissions absent
- fatal crash absent
- real SMS sent = false

Canonical harness: `ci/p5_emulator_from_p4.sh`.

A queued job, provider status, workflow creation or failure before step execution is not P5 evidence.

## P6 truth

Only after genuine P5 PASS:
- same exact APK bytes/hash
- physical Android only
- SIM READY
- carrier/SMS acceptance
- all required SIM/permission/success/failure/timeout/retry/reboot/WhatsApp/widget cases

Canonical chain:
`ci/p5_to_p6_handoff.sh` → `ci/p6_physical_from_p5.sh`.

No emulator result can be promoted to P6 PASS.

## Baseline permission boundary

The current immutable baseline artifact remains:
- SEND_SMS as the narrowly scoped restricted permission for the documented physical-safety/emergency-alert core flow
- no INTERNET
- no location
- no POST_NOTIFICATIONS
- no READ_SMS / RECEIVE_SMS / READ_CONTACTS / microphone / CALL_PHONE

Planned Push + paired responders + RED-only one-shot location belong to a future Final Visual RC only. They create a new artifact and require synchronized Privacy/Data Safety/Health declarations plus a fresh P4→P5→P6 chain.

## Historical truth

- `82e39d0bb7e064186e1a7609c0374f0527f2305b` = superseded after the verified P4 RC was promoted.
- `81af875c04ef0e4342820c6f9415ee8ec52c1f3b` and earlier = historical only.
- historical artifacts/runs must never advance the current release.

## Source precedence

For live release identity:
1. `docs/SOS_RC_STATE.json`
2. this document
3. `docs/EXECUTION_PRIORITY.md`
4. exact Git refs / immutable artifact & evidence branches

If these disagree, fail closed and reconcile before any build, P5 or P6 claim.
