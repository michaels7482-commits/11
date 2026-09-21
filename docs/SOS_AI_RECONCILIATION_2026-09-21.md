# SOS AI Reconciliation — 2026-09-21

> Supporting reconciliation document only. **GitHub Issue #11 remains the execution ledger and Source of Truth.**
> External AI outputs are advisory. They cannot move the frozen RC, substitute artifacts, or declare P5/P6/API36 PASS.

## 1. Canonical product identity — unchanged

- Frozen source SHA: `af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- Canonical APK SHA-256: `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`
- Canonical AAB SHA-256: `c16610450c9b88d041978e00064a65ebda7a021f2eb3aa30377e6657923176a7`
- P4: CLOSED / PASS
- P5: OPEN
- P6: LOCKED until genuine P5 PASS
- API36 compatibility: LOCKED until genuine P5 PASS; additive to P5/P6, not a substitute.

## 2. Fresh runtime truth

- Historical self-hosted run `35535437256` / job `106143507604`: completed / cancelled before runner allocation; no steps/artifacts/runtime evidence.
- Recovery self-hosted run `35564441440` / job `106223370641`: **QUEUED**, no steps, no artifacts, no runtime evidence.
- Current P5 evidence branches: only historical local diagnostics from 2026-09-20.
- No current P5 PASS branch, no P6 evidence branch, no API36 evidence branch.
- Michael already launched the prepared local one-click once. Do not request a duplicate launch while that attempt may still be active.

## 3. External AI intake — final classification

### A. Generic "all modules passed / ready for production" report

**Decision: REJECT AS RELEASE AUTHORITY / PARTLY VERIFIED CONTEXT ONLY.**

Rejected claims:
- "all modules 01–07 PASSED"
- "zero critical vulnerabilities"
- "QA coverage 100%"
- "READY FOR PRODUCTION RELEASE"
- "Target SDK 34+ compliant"
- "SafetyNet active & verified"

Reason: no supporting runtime artifacts/logs/hashes were supplied, and current canonical release gates remain open.

### B. Claude security/evidence handoff

**Overall: PARTLY VERIFIED.**

Adopted in modified form:
- Independent downstream re-hash of the APK that P5 actually installed/pulled.
- Implemented in the existing P5→P6 trust boundary; no second validator authority created.

Implemented control-plane commits:
- `b92e556b81b8cac9479a4d6fa89741449e363271` — P6 handoff independently re-hashes P5 `installed-base.apk`.
- `fc6bad6a1dcf452c9ad95cfc0240fce3b318bd14` — Windows P6 wrapper requires and re-checks that evidence.
- `3760f5c9fc0d7516e8f3647392e1eb76b460cedf` — handoff contract gate.
- `13a9076b03eed43360f86612c89497edc23c08dc` — wrapper contract gate.

Already closed before Claude:
- canonical/P4/installed APK hash equality inside P5;
- emulator identity;
- P6 physical device + SIM READY;
- exact physical installed APK hash;
- SEND_SMS grantability/held state;
- exactly one carrier dispatch;
- explicit human RED press;
- recipient `RECEIVED` confirmation;
- durable P5/P6 evidence persistence.

Rejected:
- Claude's supplied `verify_evidence_chain.py` as a canonical validator. Negative review found it does not actually bind `--canonical-source-sha` to evidence and does not require permission state=denied/fallback_triggered=true.
- IMSI-last-4 requirement: unnecessary privacy collection.
- mandatory P6 video: not adopted absent a demonstrated gap; current physical + carrier + recipient confirmation chain is stronger and lower-burden.

Parked:
- per-file `captured_utc` receipt schema expansion; current run-window selection and hash inventories already reduce stale-evidence risk. Revisit only if runtime evidence exposes an ambiguity.
- test-matrix reduction until QWEN/other matrix evidence exists.

### C. Grok executor/provider research

**Overall: HIGH-VALUE, PARTLY VERIFIED, REQUIRES CANONICAL MODIFICATION.**

Verified externally from official sources:
- Standard 2-vCPU GitHub-hosted Linux runners support hardware-accelerated Android virtualization with the documented KVM udev permission step.
- GitHub Free private repositories include 2,000 hosted Linux minutes/month and 500 MB artifact storage; usage is blocked after quota if no payment method is available.
- Self-hosted Actions usage is currently documented as free.
- Ubuntu 26.04 became GA on 2026-09-17; `ubuntu-latest` migrates 24.04→26.04 during 2026-10-19..2026-11-19, so a fallback should pin `ubuntu-24.04`.
- Firebase Test Lab Spark documents 10 virtual + 5 physical tests/day; separate console docs currently require Blaze for console setup, so no-card console execution is not guaranteed.
- Android 16 / API36 emulator images are officially available.

Important corrections to Grok:
1. **Current queued P5 run is self-hosted Windows**, not a GitHub-hosted Linux job. Therefore hosted-minute quota / $0 spend cap is **not** the cause of run `35564441440` being queued. It is queued because no matching self-hosted runner has been allocated/connected.
2. Grok recommended API36 for P5. **Do not merge gates.** Canonical P5 intentionally runs the existing API35 emulator acceptance contract. Android 16/API36 is a separate same-APK compatibility gate after genuine P5 PASS.
3. Grok's local-Windows recommendation is **ALREADY ADOPTED**: the one-click local P5 lane exists and Michael already launched it once. Do not ask him to launch again.
4. Grok's proposed `p5_bind_canonical_apk.sh` is not adopted as a second authority; its useful hash/device-binding ideas already exist in the canonical P5 harness and Claude-derived independent P6 handoff re-hash.

## 4. Final executor strategy — one ordered path

### Primary lane — KEEP
**Local Windows exact-APK P5 / existing one-click.**
- No rebuild.
- Current canonical P5 contract stays API35.
- Await durable local evidence rather than asking Michael to rerun.

### Parallel observation lane — KEEP
**Current self-hosted recovery run `35564441440`.**
- It remains queued because no matching self-hosted runner is allocated.
- Do not cancel/re-run blindly.
- If a trusted runner comes online, the manual-only workflow may execute.
- No duplicate heavy P5 lane while local attempt may still be active.

### Fallback lane — PREPARED IN POLICY, NOT LAUNCHED
**GitHub-hosted `ubuntu-24.04` x64 + KVM** using the exact canonical APK, no Gradle assemble/rebuild.
Use only if:
1. the current local attempt is conclusively dead/no durable evidence, and
2. the self-hosted recovery lane remains unallocated, and
3. a single-heavy-lane handoff is recorded first.

Canonical modification to Grok proposal:
- run **P5 API35**, matching the existing receipt/harness contract;
- keep API36 for the separate post-P5 compatibility gate;
- pin `ubuntu-24.04`;
- require `/dev/kvm` and fail if acceleration is unavailable;
- install the already-built APK only;
- preserve the exact same receipt/evidence authority.

### Supplementary only
**Firebase Test Lab / Robo** may be used as an extra smoke signal on API36 if a no-card Spark path actually works.
It can never replace P5 because it does not provide the same ADB-controlled permission-denied/fallback evidence contract.

## 5. Red-Team findings after deduplication

Already enforced:
- wrong/rebuilt APK rejection;
- local vs installed APK hash equality;
- emulator vs physical separation;
- SEND_SMS denied in P5 and real SMS only in P6;
- no duplicate P6 resend;
- P5 receipt validation before P6;
- visual sidecar hash-binding;
- durable P5 PASS persistence before downstream gates;
- physical P6 exact-APK pull/re-hash;
- recipient confirmation.

Additional accepted hardening:
- independent P5 installed-APK re-hash in the P6 handoff.

Still worth watching, not currently code-changing:
- evidence replay across runs;
- screenshot/video reuse;
- current-run time-window ambiguity;
- stale external-AI snapshots;
- executor substitution / acceleration-off fallback.

## 6. No-action rule for Michael

At this point Michael should **not**:
- relaunch P5;
- add a credit card;
- switch the product repo public;
- rebuild the APK;
- create a second RC;
- manually choose another provider.

Main Control owns:
- watch current local/self-hosted evidence;
- validate every external AI handoff;
- keep single-heavy-lane discipline;
- activate the hosted Linux KVM fallback only if the primary/current lanes are conclusively unavailable;
- after genuine P5 PASS: immediately advance the same APK to P6 and API36 compatibility.

## 7. Official references used for Grok reconciliation

- GitHub Actions billing:
  https://docs.github.com/en/billing/concepts/product-billing/github-actions
- GitHub hardware-accelerated Android virtualization:
  https://github.blog/changelog/2024-04-02-github-actions-hardware-accelerated-android-virtualization-now-available/
- GitHub Ubuntu 26 migration:
  https://github.blog/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/
- Firebase Test Lab quotas:
  https://firebase.google.com/docs/test-lab/usage-quotas-pricing
- Firebase Test Lab console prerequisite:
  https://firebase.google.com/docs/test-lab/android/firebase-console
- Android 16 emulator:
  https://developer.android.com/about/versions/16/get


## 8. Intake closure

This reconciliation batch is COMPLETE for the auxiliary chat that collected the generic AI report, Claude, and Grok.

Durable routing:
- Issue #11 remains the execution ledger.
- `docs/SOS_CHAT_HANDOFF_LATEST.md` remains the chat continuity root.
- `docs/SOS_OUTCOME_BOARD.md` remains the management root.
- The main SOS chat declared by Michael on 2026-09-21 07:16+03 is the only active human control room.
- The auxiliary intake chat is retired/read-only.
- Future external-AI material must be ingested in the main control room under the standing verification/classification rule.
