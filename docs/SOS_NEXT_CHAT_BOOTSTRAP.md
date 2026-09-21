# SOS רמזור — FUTURE CONTROL-ROOM TRANSFER BOOTSTRAP

Status: DORMANT. The current centralized SOS chat remains the sole canonical human control room.

This file is used only if Michael explicitly instructs a future transfer to another SOS chat. Opening another chat by itself does NOT transfer authority.

If Michael explicitly transfers control:
1. Read `docs/SOS_CHAT_HANDOFF_LATEST.md` from branch `candidate/sos-integrated-2026-09-12`.
2. Read GitHub Issue #11.
3. Read `docs/P5_RUNTIME_READINESS.json`, `docs/SOS_OUTCOME_BOARD.md`, `docs/SOS_PRINCIPAL_ARCHITECT_PRODUCT_CHARTER.md`, `docs/SOS_PUBLIC_RELEASE_READINESS.json`, and `docs/SOS_FINAL_VISUAL_RC_READINESS.json`.
4. Fresh-check the current P5 workflow/evidence state before any mutation.
5. Do not ask Michael to repeat project state or manage an old chat.
6. Respect the P5 controller freeze unless fresh evidence or a new evidence-backed defect requires a change.
7. Continue the critical path: genuine P5 PASS -> same-APK P6 physical/SIM + same-APK API36 compatibility -> release readiness.
8. Keep Visual RC as approval-only until Michael explicitly approves the complete visual package.

Current durable baseline:
- P4 CLOSED/PASS.
- frozen source: `af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- exact APK SHA-256: `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`
- canonical P5 runtime controller: `7de8f27dd971773c4a171dc8cedb0a8e46799650`
- canonical P5 run: `35535437256`
- canonical P5 job: `106143507604`
- P6 remains locked until genuine P5 PASS.

Carry-forward safety rule:
`SEND_SMS` is dangerous + hard-restricted. Before a real P6 carrier SMS, prove installer identity/route and actual permission grantability/held state; fail closed if it cannot be held. P5 never sends a real SMS.

Current centralized SOS chat is ACTIVE. Prior chats/WORK/research are subordinate evidence only.
