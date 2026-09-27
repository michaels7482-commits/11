# SOS — MONDAY ONE-ACTION HANDOFF

Purpose: reduce Michael's Monday involvement to the smallest unavoidable physical action.

## Before involving Michael — machine-side checklist
The assistant must first re-read Global Root + Issue #11 and verify:
- Remote live command/read healthy;
- one healthy authorized execution lane exists. Remote Desktop Commander is sufficient for the remaining direct-Windows path; a GitHub Actions Runner is required only if a chosen remaining workflow explicitly depends on it. Never register a duplicate runner merely to satisfy this checklist;
- canonical P6 watcher/autopilot enabled/running;
- no emulator/QEMU on the P6 ADB lane;
- frozen source/APK identity unchanged;
- staged frozen APK re-hashes exactly;
- physical S22 is visible and authorized over ADB;
- SIM/carrier preconditions remain valid;
- P6 durable state is still PARTIAL_PASS with only carrier acceptance open;
- no prior P6 receipt exists and no duplicate carrier event has occurred.

If any machine-side item fails, fix it without involving Michael when safe.

## Current pre-handoff evidence — 2026-09-27
- Remote direct-command lane is healthy.
- staged frozen APK re-hashed exactly to `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`.
- ADB lane restored empty after isolated API36 diagnostics.
- `SOS Ramzor Autopilot` restored to Ready.
- no emulator/QEMU remains after cleanup.
- missing historical Runner.Listener is not a P6 blocker while the authorized Remote path remains healthy and no remaining step requires a self-hosted Actions job.

## The single human action
Only after all checks pass:
1. Present one concise instruction identifying the consenting test recipient.
2. Michael presses RED exactly once on the physical S22.
3. Recipient confirms receipt.

No second RED press unless canonical evidence proves the first event did not occur.

## Immediately after the action — assistant-owned
- capture carrier evidence;
- validate exact target/message and exactly-one event;
- write durable P6 receipt;
- re-check installed APK hash;
- close P6 only if evidence is complete;
- immediately read physical S22 API level with ADB.
- if the S22 reports API 36, prefer that same physical S22 as the API36 compatibility runtime for the same frozen APK; this avoids substituting emulator evidence and provides direct hardware evidence.
- if the S22 is below API 36, use the prepared hardware-only API36 emulator fallback; software rendering remains forbidden.
- execute gesture + 3-button navigation, Predictive Back, edge-to-edge, dark mode, 200% font, no crash/ANR, no real SMS, installed APK rehash and hash-bound runtime visuals on whichever valid API36 hardware runtime is selected.
- then complete Release Truth;
- then close Final UI Gate package.

## Safety
No automatic SMS dispatch.
No substitute phone.
No emulator as physical evidence.
No rebuild/re-sign/substitution.
No payment or external publication.
