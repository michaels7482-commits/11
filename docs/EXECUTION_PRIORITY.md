# SOS — סדר ביצוע קנוני עד שחרור Android

עודכן: 19.09.2026

## CURRENT ACCEPTED RC — P4 PASS / P5 OPEN

- BUILD TARGET הקפוא: `build/sos-rc-2026-09-18-af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- exact SHA: `af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- exact tree: `f9876a3bdf54a40a4db5e030995915c23f3bd1ea`
- P4: **PASS / CLOSED**
- APK SHA-256: `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`
- AAB SHA-256: `c16610450c9b88d041978e00064a65ebda7a021f2eb3aa30377e6657923176a7`
- artifact branch: `artifacts/sos-local-p4-af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- artifact commit: `99803e00d19d897495d131bacc5b27b080b18c5a`
- independent evidence branch: `evidence/sos-p4-independent-af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- independent evidence commit: `d263e2632bfba35e48e6716684f77691e43f5d8b`
- reproducibility: **PASS**
- Build Tools: **36.0.0**
- 16KB alignment: **PASS**
- promotion eligible: **true**
- next gate: **P5 emulator acceptance on the exact same APK bytes, no rebuild**
- P6 begins only after genuine P5 PASS and uses the same APK hash on physical Android + SIM/carrier.

`docs/SOS_RC_STATE.json`, מסמך זה ו-`docs/SOS_RELEASE_TRUTH_HE.md` חייבים להצביע לאותו RC בדיוק.

## סדר עבודה חי

1. **P5 — active gate**
   - canonical harness: `ci/p5_emulator_from_p4.sh`
   - local Windows entrypoint: `SOS_FINISH_P5_P6_ONE_CLICK.cmd`
   - use exact APK hash `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`
   - launch only via exported `LauncherActivity`
   - deterministic private test target `SmokeFriend / 0501234567`
   - cold-restart persistence
   - RED exact-target verification
   - explicit SEND_SMS-denied path
   - user-mediated SMS composer fallback
   - dark mode + `font_scale=2.0`
   - unexpected sensitive-permission audit
   - fatal-crash absence
   - `realSmsSent=false`
   - no false PASS from provider/queued/pre-run failures.

2. **P6 — after P5 PASS only**
   - `ci/p5_to_p6_handoff.sh` → `ci/p6_physical_from_p5.sh`
   - same exact APK hash, no rebuild/re-sign
   - one real physical Android device
   - SIM READY
   - real carrier/SMS acceptance
   - single/dual SIM, no-default-SMS, allow/deny, success/failure/timeout/delayed callback, explicit resend, process death/reboot, WhatsApp variants, widget after reboot
   - emulator evidence never substitutes for P6.

3. **Final Visual RC — separate future artifact**
   - visual freeze + RED multi-channel / paired responder Push / optional RED-only one-shot location belong to a future RC.
   - they must not mutate the current baseline artifact.
   - after implementation, that future RC must run a fresh P4→P5→P6 chain.

## NO-STANDBY / NO-CLICK-BACK

- A provider blocker is not a project blocker.
- Hosted Actions failures before runner/steps are infrastructure evidence only.
- Do not retry the same root cause under a new label.
- Prefer the direct local Windows path for P5 when available.
- Do not buy CI minutes, activate PAYG, provide payment credentials, make the private repo public, rebuild the product for P5, or weaken evidence quality.
- If Michael must perform an unavoidable manual step, it must be one clear action only after autonomous routes are exhausted.

## Historical RCs

- `82e39d0bb7e064186e1a7609c0374f0527f2305b` — **SUPERSEDED_BY_P4_VERIFIED_RC**
- `81af875c04ef0e4342820c6f9415ee8ec52c1f3b` and earlier — historical only.
- No historical RC/artifact may advance current P5/P6.
