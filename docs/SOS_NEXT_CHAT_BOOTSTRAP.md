# SOS רמזור — NEXT CANONICAL CHAT BOOTSTRAP

When Michael opens the next Ramzor SOS chat, that chat becomes the sole canonical human control room.

First actions in the new chat:
1. Read `docs/SOS_CHAT_HANDOFF_LATEST.md` from branch `candidate/sos-integrated-2026-09-12`.
2. Read GitHub Issue #11.
3. Read `docs/P5_RUNTIME_READINESS.json`, `docs/SOS_OUTCOME_BOARD.md`, and `docs/SOS_PRINCIPAL_ARCHITECT_PRODUCT_CHARTER.md`.
4. Fresh-check current P5 workflow/evidence state before any mutation.
5. Do not ask Michael to repeat project state.
6. Respect controller freeze unless fresh evidence/Red Team defect requires a change.
7. Continue critical path: genuine P5 PASS -> same-APK P6 physical/SIM -> same-APK API36 compatibility -> release readiness.

Transfer snapshot:
- P4 CLOSED/PASS.
- P5 OPEN.
- P6 LOCKED.
- frozen source: af6f71cc14e8721022f0e1aa442d11b9b4d52223
- exact APK SHA-256: c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734
- current P5 run at transfer: 35535437256
- current P5 job at transfer: 106143507604
- controller: 7de8f27dd971773c4a171dc8cedb0a8e46799650
- state at transfer: queued, runner not allocated, steps=null, artifacts=0
- controller freeze: ACTIVE
- app/src drift: ZERO

Carry-forward P6 Red Team finding:
SEND_SMS is dangerous + hard-restricted. Before a real P6 SMS, prove installer identity/route, actual permission grantability/held state, and fail closed if the permission cannot be held. Never send a real SMS in P5.

Current chat is RETIRED. Prior chats/WORK/research are subordinate evidence only.
