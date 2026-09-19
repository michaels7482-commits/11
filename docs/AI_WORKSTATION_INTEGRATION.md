# SHMIDT AI ONE — Ramzor SOS Operator-Layer Boundary

Date: 2026-09-19

## Purpose

This document defines how the optional **SHMIDT AI ONE** workstation layer may assist Ramzor SOS engineering while preserving the product's privacy, offline, safety and evidence boundaries.

The intended front door is AionUi, with local-first inference through Ollama and optional already-authorized zero-cost cloud fallbacks. It is a developer/operator tool only.

## Authority

The following remain authoritative and outrank this document:

1. `AGENTS.md`
2. `docs/GLOBAL_WORK_GOVERNOR.md`
3. `docs/RESEARCH_INTELLIGENCE_PROTOCOL.md`
4. current project Source of Truth
5. active PR / Issue / exact-SHA / artifact / device evidence

An agent report, chat result, AionUi status, model response, or automation completion can never create P4/P5/P6 PASS or release truth.

## Non-negotiable runtime boundary

AionUi, Ollama, cloud models, MCP servers, agent orchestration and SHMIDT AI ONE must **never become runtime dependencies of the Ramzor SOS Android path**.

The released Android product keeps its repository-defined rules, including no Internet permission and the current local/private behavior. AI tooling may help research, code, review, documentation and test preparation only.

## Priority and execution

Ramzor SOS remains Priority 1 while the active release path is open. SHMIDT AI ONE must follow the current governor and preserve the single shared HEAVY lane.

It must not:

- rebuild between P4/P5/P6 when the release protocol requires the exact same artifact;
- replace exact-SHA / same-artifact evidence with agent prose;
- treat emulator/CI evidence as physical SIM/device evidence;
- retry paid/quota infrastructure blindly;
- introduce a cloud dependency to make testing or development easier.

## Preferred workstation baseline

- Front door: AionUi
- Local inference: Ollama
- Initial conservative local model: `qwen3:4b`
- SOS workspace: the existing private repository directory
- Remote/LAN access: disabled by default
- Payment path: none; no card, PAYG, paid trial or metered fallback
- Secrets: never committed or written into prompts/logs

The workstation opens the existing repository directly. It does not create an alternate SOS master/root or duplicate product truth.

## Agent roles

A Leader may delegate bounded engineering work to:

- Research — current official sources + field evidence when it can change a decision.
- Builder — isolated, smallest safe implementation delta.
- QA / Red Team — independent verification and failure-mode review.
- Ops — local tooling, logs, build environment and zero-cost failover.
- Synthesizer — reconcile independent branches without upgrading evidence class.

Every agent must read the repository instructions before material work.

## Work modes

The operator layer may select a bounded work mode automatically:

- `SOS_READONLY` — default; read/inspect/analyze without changes.
- `SOS_RELEASE_SAFE` — release assistance that preserves exact SHA and exact artifact; no rebuild substitution.
- `SOS_RED_TEAM` — independent safety/privacy/evidence review.
- `BUILD` — only when project truth permits an implementation delta, followed by separate QA.
- `CONSENSUS` — independent branches + Synthesizer for decision support only.

No work mode can bypass P4/P5/P6, same-artifact requirements or physical device/SIM evidence.

## Automatic team bootstrap

SHMIDT AI ONE V3 may create a local AionUi team named `SHMIDT — Ramzor SOS` after all of the following are true:

- AionUi backend is running on localhost;
- the existing private SOS repository directory is found;
- required SHMIDT assistants exist and are team-selectable;
- no existing SOS team with the same workspace already exists.

The proposed SOS team is:

- Leader
- Research
- Builder
- QA / Red Team
- Ops
- Synthesizer

Bootstrap is idempotent: it does not delete or overwrite an existing team. It probes localhost only and does not enable Remote/LAN access. Team creation performs no Android build, no SMS/contact action, no runtime modification and no release promotion.

## Privacy and safety

The workstation must not ingest or export real end-user data, support-circle contacts, SMS content or other sensitive runtime data to cloud providers.

For repository work:

- prefer synthetic fixtures;
- keep private repositories private;
- keep Remote/LAN workstation access off by default;
- do not add analytics, Internet permission or cloud calls to the Android app through this integration;
- do not auto-approve destructive operations.

## Reliability gate for workstation use

Before SHMIDT AI ONE becomes the default operator interface for SOS engineering, verify:

- AionUi starts reliably on the target Windows machine;
- Ollama local inference works;
- read-only repository analysis is correct;
- `SHMIDT — Ramzor SOS` can be created or verified without duplicate/overwrite behavior;
- workspace separation prevents Studio/SOS truth leakage;
- a documentation-only isolated-branch change can be produced and independently reviewed;
- no secrets are written to logs;
- no runtime Android manifest/network/privacy behavior changes;
- no PASS state is inferred from agent success text.

This validates only the developer workstation, not the SOS product.

## Safe adoption order

1. Local Hebrew inference smoke.
2. Read-only SOS analysis.
3. Verify automatic SOS team creation without repository mutation.
4. Documentation-only isolated-branch task.
5. Independent diff/evidence review.
6. Bounded code assistance only where the active SOS Source of Truth permits it.
7. Physical device/SIM acceptance remains physical evidence according to the existing release protocol.

A provider blocker is a failover signal, not a reason to introduce payment or weaken privacy/safety.

## V4 direct local API bootstrap

SHMIDT AI ONE V4 removes the remaining dependency on first-run configuration state. After AionUi starts, the workstation may synchronize only SHMIDT-owned workstation objects through AionUi's local REST API on `127.0.0.1`.

The bounded synchronization surface is:

- local provider `shmidt-ollama-local` pointing to `http://127.0.0.1:11434/v1`;
- provider health check for `qwen3:4b`;
- SHMIDT-owned assistants whose ids start with `shmidt-`;
- Hebrew/English fallback assistant rules;
- idempotent Studio / SOS team creation;
- optional AI Council creation from already-installed and already-authorized external agents.

The bootstrap must not modify unrelated assistants, unrelated providers, or an existing team with the same workspace. It must not open Remote/LAN access, create cloud accounts, add billing, or alter Android runtime behavior.

If the local API, provider, agent, or workspace cannot be verified, the bootstrap fails closed and retries on a later workstation start. Unknown state is never promoted to P4/P5/P6 PASS or release truth.

### AI Council boundary

The optional `SHMIDT — AI Council` may include one representative from each already-available external agent backend (for example Codex, Claude, Gemini, Qwen, OpenCode, Goose, Hermes, OpenClaw or Cursor) plus SHMIDT Leader, Research, QA and Synthesizer.

The Council is engineering decision-support only. It never receives real SOS end-user/support-circle/SMS data, never becomes an Android runtime dependency, and never substitutes for exact-artifact or physical SIM/device evidence.
