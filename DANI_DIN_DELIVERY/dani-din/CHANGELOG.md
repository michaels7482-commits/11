# Changelog

## 101.0.6 — semantic receipt idempotency hardening

- Adds append-only semantic receipt keys so identical receipt writes return the original receipt instead of duplicating evidence.
- Backfill-safe behavior reuses equivalent receipts created before the semantic-key table existed.
- Adds regression coverage for repeated receipt writes and preserves evidence requirements for VERIFIED receipts.

## 101.0.5 — release identity + stall recovery hardening

- Runtime/API/MCP release identity now derives from the package version instead of stale hard-coded 101.0.2 values.
- Added conservative mission stall recovery: after restart/iteration, a non-terminal mission whose jobs are all terminal is finalized automatically; missions with pending jobs or Human Gates are not touched.
- Added regression coverage for release identity convergence and post-crash mission finalization.
- No schema change; compatible with V101 schema 101 and 101.0.4 state/snapshots.

## 101.0.4 — signed recovery identity / snapshot trust boundary

- Sign every new snapshot manifest with HMAC-SHA256 using the local recovery identity key, without embedding the key in the archive.
- Reject snapshots transplanted from another local recovery identity before restore.
- Reject attacker-rewritten snapshot payloads even when internal file hashes and the manifest are recomputed.
- Sign the pre-V101 migration backup with the same recovery identity so migration rollback remains verifiable.
- Corrupt-database recovery now carries the original local recovery identity into isolated snapshot validation instead of silently trusting a fresh temporary identity.
- Legacy unsigned snapshots remain restorable only when the current local snapshot registry still proves the exact package SHA-256; corrupt-database recovery fails closed on unsigned legacy packages.
- Complete regression: 259 tests PASS, 3 optional tests skipped, with ResourceWarning promoted to error.
- No schema change; compatible with V101 schema 101.

## 101.0.3 — resume contract + workflow graph fail-closed

- Added a first-class Resume Contract for durable jobs: last trusted checkpoint ("where I was"), saved checkpoint state, and the exact next action without restart-from-zero.
- Added authenticated `/api/v1/jobs/{id}/resume-contract` readback so UI/automation can recover a job from persisted state instead of guessing.
- Reject job dependencies across mission boundaries at creation time.
- Added pre-run workflow-graph validation that fails closed on cross-mission dependencies, missing job references, or cycles before any job is claimed.
- Added red→green regression coverage for cross-mission dependency rejection, resume contract readback, API exposure, and fail-closed execution.
- No schema change; compatible with V101 schema 101 and 101.0.2 data/snapshots.

## 101.0.2 — operational observability hardening

- Added an authenticated aggregate `/api/v1/observability` endpoint and included the same snapshot in V101 status.
- Exposes queue depth, worker/schedule state, unresolved dead-letter count, aggregate 24-hour job latency, event volume and receipt/truth counts without returning prompt, payload or secret fields.
- Added regression coverage proving the observability surface is aggregate/payload-free.
- Complete unittest suite now runs 253 tests with ResourceWarning promoted to an error; 3 optional tests remain skipped.
- No schema change; compatible with V101 schema 101 and V101.0.1 snapshots.


## 101.0.1 — V101 resource-hygiene hardening

- Closed raw SQLite connections used by snapshot verification/restore and migration backup instead of relying on sqlite context-manager transaction semantics.
- Added a regression test that forces garbage collection and fails on leaked ResourceWarning handles.
- Re-ran the complete unittest suite with ResourceWarning promoted to an error: clean.
- No schema change; compatible with V101 schema 101 and existing V101 data/snapshots.

## 101.0.0 — DANI-DIN × HILA V101

- Add versioned additive schema migration, verified pre-upgrade backup and migration metadata.
- Add independent permissions alongside capability leases, central Human Gates and constrained native-tool adapters.
- Add detective parent/child delegation, dependencies, checkpoints, idempotent results, watchdog/dead-letter tracking and explicit concurrency limits.
- Add HILA canonical projects, evidence-backed commitments and overdue reminder reconciliation.
- Add persistent one-shot/calendar/cron-like/condition schedules and missed-run policies.
- Add Universal Model Exchange protocol adapters, provider/model discovery, normalized failures, bounded streaming/cancellation and six-role council decisions.
- Add conservative token/cost ledger, atomic reservations and monthly/project/mission ceilings with ZERO_SPEND defaults.
- Add project-scoped knowledge documents/chunks, lexical retrieval, optional semantic support and provenance-preserving episodes.
- Add secret abstraction/redaction, optional Windows DPAPI and one-use token-free desktop startup.
- Add execution receipts/truth claims, V101 acceptance tests and explicit release packaging/report selection.
- Preserve offline mission research, SQLite audit/evidence, isolated static browser, owner commander, snapshots and optional MCP/user-service adapters.

Cloud adapters without credentials remain UNCONFIGURED. No model weights are bundled, paid live provider connection is not claimed, and native execution remains single-concurrency.

## 1.0.0 — constructed V100 baseline

Local mission/scout pipeline, source allowlist, memory retrieval, council adapter, hash-chained audit/evidence, snapshots/recovery, Hebrew dashboard, owner-gated workspace tools, MCP and reproducible release scripts. Historical verification is preserved under `artifacts/baseline`; the supplied V101 ZIP contained directives rather than a second V100 implementation.
