# SOS — NO-STANDBY provider decisions

Updated: 2026-09-22

Purpose: prevent repeated provider churn and keep only exact-source, private, no-card/no-PAYG execution paths.

## Hard rule
A blocked executor is not a stopping condition. Continue with another eligible autonomous path or a concrete security/evidence/release delta. Never weaken frozen identity, P5 acceptance, hardware-acceleration, privacy, or evidence provenance to obtain a green result.

Every external executor must preserve:
- private repository / private evidence;
- no credit card, paid trial, PAYG, automatic billing, or paid credits;
- exact approved source/APK identity;
- hardware acceleration where canonical P5 requires it;
- same-run evidence and hashes;
- no rebuild/re-sign/substitution of the frozen APK;
- no software-emulation acceptance.

## Current decisions

### Local Windows / self-hosted Windows — APPLY / PRIMARY
Direct Windows remains the primary canonical P5 execution lane. Firmware virtualization has already been proven enabled; do not return Michael to BIOS from stale diagnosis. Remaining local scope is Windows hypervisor/WHPX/Android Emulator acceleration plus SOS-owned runner persistence.

### GitHub Codespaces — PARK FOR P5 RUNTIME
Useful for static/build work within included account quota, but it does not by itself prove the canonical hardware-accelerated Windows P5 runtime contract. Do not substitute it for P5 FINAL.

### Firebase Test Lab Spark — CONDITIONAL / SUPPLEMENTARY
Fresh official Firebase verification on 2026-09-22: Spark provides a no-cost testing quota of **10 virtual tests/day + 5 physical tests/day**, and Android Device Streaming has a separate no-cost allowance. Spark is the only admissible Firebase mode under the project's no-card/no-PAYG boundary; do not attach/enable a billing account or Blaze merely to increase quota.

Decision: **PARK as supplementary capability until exact-contract feasibility is proven.** It may be used for additional compatibility/device evidence when an already-authorized Spark project is available, but it **must not substitute canonical P5** unless it can prove the exact frozen APK, required API/device state, hardware-accelerated execution, no-real-SMS behavior, required screenshots/XML/logs, current-run provenance, and the same visual/final acceptance semantics. Robo success alone is never P5 FINAL PASS.

Existing repo adapter `ci/p5_firebase_robo_from_p4.sh` remains a capability probe/support lane only; do not turn it into a PASS shortcut.

Official source checked 2026-09-22:
https://firebase.google.com/docs/test-lab/usage-quotas-pricing

### CircleCI / Buildkite / Codemagic / Appcircle — PARK unless already authorized
Existing adapters/configs may be reused if authorization already exists and the exact frozen identity can be preserved. Do not spend user effort on new account linking while Local Windows remains recoverable.

### Semaphore / Hugging Face Jobs — REJECT UNDER NO-PAYG
PAYG/credit dependence conflicts with the standing no-card/no-PAYG boundary.

### Replit / Vercel / Floot native — REJECT AS CANONICAL ANDROID P5 EXECUTOR
Current connected surfaces do not provide the exact canonical private Android hardware-accelerated P5 contract. Do not rewrite or substitute the product to fit a provider.

## Transition rule
1. Prefer direct Local Windows / SOS-owned self-hosted runner when reachable.
2. Never infer PC-offline from Remote Desktop agent-offline.
3. Do not send Michael back to BIOS: firmware virtualization is already proven enabled.
4. A cloud/device provider is useful only if it changes an unresolved acceptance decision with exact evidence.
5. Every provider investigation ends APPLY, MODIFY, REJECT, PARK, or REUSE; never status-only.
