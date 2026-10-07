# DANI-DIN V101 — Capability Intake / Preparation Gate
Date: 2026-10-07
Status: PREPARED — NOT PROMOTED / NOT INSTALLED
Base: main @ ec78391f5554b94b4a5de6a4dbf33e7465946406
Purpose: prepare externally researched capabilities for controlled post-101.0.7 integration without mutating the known-good release.

## Locked rules
- 101.0.7 remains immutable until the existing dual-device VERIFIED_PASS gate is closed.
- ZERO_SPEND. No paid API, trial, credits, hosted CI purchase, or future billing.
- No personal/pinned Chrome or Edge profile may be touched.
- External code is never trusted merely because it is popular/open source.
- Intake -> source/license/security review -> isolated canary -> tests -> evidence -> promotion.
- Prefer local Ollama/OpenAI-compatible endpoints. Cloud providers stay disabled by default.
- Every capability must be reversible and feature-flagged.

## Intake 001 — SandBase Harness
Source: https://github.com/sandbaseai/sandbase-harness
Decision: ADOPT-CANDIDATE / PREPARE ONLY
License observed: Apache-2.0
Target role: optional runtime adapter for persistent sessions, MCP tool governance, memory, audit/replay, credential abstraction and sandbox backends.
Useful overlap with V101: durable sessions, SQLite state, MCP, permissions, audit, recovery evidence.
Integration rule: do NOT replace DANI-DIN orchestration or canonical ledger. Treat Harness as an adapter/worker runtime behind DANI-DIN policy and capability leases.
Security rule: local-process backend is NOT a security boundary. Untrusted/generated execution must use an isolated backend (prefer Docker where locally available) or remain disabled.
Provider rule: configure only local/free already-authorized OpenAI-compatible endpoint (for example Ollama-compatible routing) during canary. Never auto-enable paid provider keys.
Pin rule: install only from a reviewed tagged GitHub source release; do not install the unrelated unscoped npm package named managed-agents.

### Canary acceptance
- source/tag/commit/hash receipt
- dependency/license inventory
- localhost-only bind
- no raw secrets in logs
- local model round-trip
- MCP stdio round-trip
- restart/session-resume test
- audit/replay receipt
- sandbox escape negative tests
- rollback removal test
- ZERO_SPEND proof

## Intake 002 — SandBase Skills
Source: https://github.com/sandbaseai/sandbase-skills
Decision: ADOPT-SELECTIVE / PREPARE ONLY
Target role: reusable skills, especially research/multi-source workflows.
Rule: never bulk-install the full catalog into production. Review and vendor only selected skills that add capability not already present in V101.
First candidate: multi-source-search.
Acceptance: inspect SKILL.md + bundled scripts/dependencies, network behavior, prompt-injection boundary, output schema, provenance/citation behavior, and regression against existing Treasure Hunter.

## Intake 003 — WebPilot
Source: https://github.com/ahamSel/WebPilot
Decision: WATCH -> ISOLATED CANARY CANDIDATE
License observed: GPL-3.0-or-later.
Target role: Browser Capsule experiment using Playwright MCP + local Ollama.
Hard isolation:
- managed Playwright Chromium only;
- temporary/dedicated app profile;
- never connect through CDP to Michael's personal browser;
- never select Michael's existing Chrome/Edge profile folder;
- localhost-only control plane;
- screenshots/HTML/log evidence retained according to V101 policy.
Promotion requires explicit proof that personal browser state is untouched after failure/restart scenarios.

## Integration architecture
DANI-DIN remains sovereign manager:
DANI-DIN Policy + Lease -> Adapter -> isolated external capability -> normalized receipt -> Verifier -> canonical ledger.

No external project may become a second master, second source of truth, or autonomous billing/network authority.

## Next executable preparation
1. Pin exact upstream revisions/releases.
2. Create third-party manifest with source, license, hash, dependency and risk metadata.
3. Define feature flags: harness_adapter=false, sandbase_skills=false, browser_capsule_webpilot=false.
4. Add preflight that refuses paid/cloud provider configuration and personal browser profiles.
5. Build isolated canary scripts and rollback manifest.
6. Run static/source review before downloading/executing third-party dependencies.
7. Only after 101.0.7 dual VERIFIED_PASS: execute laptop canary first; desktop second only after independent PASS.

## Promotion states
DISCOVERED -> REVIEWED -> PREPARED -> CANARY_PASS -> DUAL_PASS -> PROMOTED.
This file currently authorizes PREPARATION only. It is not installation evidence.
