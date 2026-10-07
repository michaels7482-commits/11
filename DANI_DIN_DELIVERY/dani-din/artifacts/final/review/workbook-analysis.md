# Uploaded central task workbook: executed read-only inventory

Source SHA-256: `1b6865a14dc5ab424439b18150a9116bf955049ba64885d460c82b753f1f3af3`.

The workbook was read as ZIP/XML data using Python's standard library. No workbook command, formula, macro, external link, business instruction or claimed AI contribution was executed. Its source bytes remain unchanged. No new dependency is needed.

| Sheet | Header row | Nonempty rows | Data rows | Candidate proposals | Selected task field |
|---|---:|---:|---:|---:|---|
| סיכום יומי | 1 | 17 | 16 | 16 | G / נשאר / remaining |
| מועצת AI | 1 | 17 | 16 | 16 | D / משימה / task |

There are **32 data rows**, all with a usable proposed task. The daily sheet is a historical portfolio summary dated `05.10.2026 בוקר`; the council sheet is dated `2026-10-06`. Those source date strings are preserved as context and are not treated as machine occurrence timestamps or evidence of current device/application state.

## Deterministic column mapping

| Daily column | Source header | Intake field |
|---|---|---|
| A | תאריך | date |
| B | פרויקט | project |
| C | מחלקה | department |
| D | בוצע | completed_claim |
| E | אומת | verified_claim |
| F | בתהליך | in_progress |
| G | נשאר | remaining |
| H | צפי | estimate |
| I | בעלים | owner |
| J | סיכון/חסם | blockers |
| K | מועצת AI | council |
| L | תרומת AI | ai_contribution |
| M | הבא | next_action |
| N | הערות | notes |

| Council column | Source header | Intake field |
|---|---|---|
| A | תאריך | date |
| B | פרויקט | project |
| C | מנוע/AI | ai_role |
| D | משימה | task |
| E | תרומה | contribution |
| F | סתירה/ביקורת | critique |
| G | החלטה | decision_claim |
| H | עלות/פרטיות | cost_privacy |
| I | ראיה | evidence_claim |
| J | הבא | next_action |

The importer chooses the first populated field in this order: `task`, `next_action`, `remaining`, `in_progress`. The explicit council task remains the task; its next action stays documentary context. The daily sheet has no explicit task column and all 16 `next_action` cells (M2:M17) are empty, so it uses `remaining`. The 16 daily notes cells (N2:N17) are also empty.

Missing/empty field observations:

- Daily rows 2–17: no explicit `task` column; all `next_action` fields empty; a populated `remaining` field supplies each candidate.
- Council rows 2–17: no `department` column; each explicit task is populated.
- Both sheets: all 32 project labels are populated, but none is an engine `project_id` or an authorized source ID. All 32 proposals retain `project_id` and `source_ids` as unresolved requirements.
- No data row is silently discarded for an empty task. Formula-cell count in this file is 0.

## Executed import and provenance checks

An isolated real SQLite Store and Engine imported **32 proposals** and **32 source events** with **0 missions created**. Reimport replayed **32/32 rows** without additional proposals or events. Every proposal records the workbook hash, original sheet name, physical row number and selected task field. The source-event identity derives from the workbook hash and sheet/row identity. Different content under the same source-event key is rejected as a conflict.

Non-sensitive workbook fields are retained as source context. Two rows concerning personal/medical or private family material are retained as `REDACTED_METADATA_ONLY`: row locators and cryptographic commitments remain, while sensitive prose is omitted from persisted proposal text, outbox snapshots and authorized exports. Credential redaction uses the existing SecretStore redactor; this is a bounded safeguard, not a guarantee of recognizing every sensitive phrase.

`completed_claim`, `verified_claim`, `evidence_claim` and `decision_claim` are **unverified source claims**. Spreadsheet statements about live editors, connected apps, source counts, completion or verification do not change mission status, grant permissions, open gates, establish live connectivity or become execution receipts. Workbook proposals are never dispatch eligible. A separate authenticated owner invocation can queue eligible explicit chat/manual instructions against existing authorized local fixture sources through EnterpriseManager and the existing mission/jobs runtime.

## Local synchronization and limits

The transactional outbox records safe event/proposal snapshots with monotonically increasing cursors. A configured local connector receives replayable batches until it acknowledges a previously delivered cursor. Acknowledgements cannot rewind, skip to an undelivered future cursor or claim an unknown connector. Source events and outbox entries are immutable; event conflicts and stale arrival tests protect task identity and current queued state. Delivery is at least once and requires idempotent receiving consumers.

`reconcile_missions(mission_id=None)` republishes changed state from linked existing missions. Durable checkpoints prevent duplicate terminal updates after replay/restart. A recorded `DONE` is reported as `DONE` only if its existing executed truth claim still verifies; otherwise the feed and proposal detail report `UNVERIFIED_COMPLETION`. Calls after every engine state transition retain intermediate states, while periodic calls repair current-state synchronization after a crash. An intake proposal's `QUEUED` field describes its link to the runtime; `mission_status` describes actual execution. Source workbook claims never supply either completion proof or permission.

This implementation provides a local intake and replication contract. It does not establish a connection to every chat, phone, desktop, Drive, Gmail or other application. Each such source still needs its actual configured adapter, scoped access and executed readback before live synchronization can be claimed. Speech dissatisfaction/satisfaction labels are observations of wording and support bounded proposal ordering; they never imply medical/emotional certainty, external authorization or completion.

## Autonomous local capture connector

`poll_inbox()` collects JSON event captures from the one owned directory `settings.data_dir / 'inbox'`. The integrating engine invokes it through its existing single worker; it creates no additional scheduler. Each poll processes at most 25 files and each file at most 100KiB. A durable hashed round-robin cursor prevents more than 25 files from starving; a persistent SHA cache avoids reparsing unchanged inputs. Input files are never deleted, renamed or overwritten. Symlink roots/files, nonregular files, oversized captures, unsupported fields and malformed JSON are rejected independently while valid captures continue.

A configured source adapter can submit a capture using a temporary file followed by an atomic rename to a `.json` filename in the owned inbox. It must supply stable `source_id` and `event_id` values and hold its own authorized access to the source. Example data:

```json
{
  "text": "תעשה בדיקת מקור מקומי",
  "source_id": "owner-chat-capture",
  "event_id": "message-0001",
  "device_id": "laptop",
  "chat_id": "conversation-001",
  "source_kind": "chat",
  "occurred_at": 1791244800,
  "department_id": "operations"
}
```

Accepted fields are exactly `text`, `source_id`, `event_id`, `device_id`, `chat_id`, `occurred_at`, `project_id`, `department_id`, `source_kind` and `provenance`. `text`, `source_id` and `event_id` are required. Omitted `source_kind` defaults to `source`, which records contextual data without dispatch eligibility. Documents should use `document`; workbook data uses `workbook`. No capture field can grant owner authentication, automatically dispatch, claim a live connection or mark work complete. Different content/provenance reusing an existing source/event ID produces a durable visible `CONFLICT`.

Only file-name hashes, content hashes, safe event/proposal references, statuses and exception **types** appear in inbox results/audit records. Raw failed JSON, secret-bearing exception messages and filenames are omitted. Current inbox file/error totals are available in the aggregate snapshot. Repeated unchanged failures remain visible without being reparsed. Submitting a capture demonstrates receipt of that local event; it does not demonstrate that every message from the named source was collected.

The uploaded workbook remains read-only. `snapshot()` exposes aggregate counts; `export_snapshot(owner_authenticated=True)` exports the unified redacted JSON snapshot with source hashes and existing mission references. Its count, proposal and mission-reference queries share one coherent SQLite read transaction even while another normal writer ingests data. Workbook parsing consumes the exact byte buffer whose hash was recorded. Neither operation overwrites the workbook or creates a competing executable task register.

Validation command: `/workspace/v101-venv/bin/python -m unittest discover -s tests -p test_task_intake.py -v`. Latest focused result: **27 tests passed**, including workbook replay/provenance, immutable events, restart, simultaneous device events, arrival-order convergence, bounded cursor replay, source conflict rejection, owner/local-source dispatch, metadata-only redaction, transactional rollback, verified completion synchronization, intermediate/cancelled state synchronization, invalid-DONE rejection in both feed and export, coherent export during concurrent ingest, formula omission, macro/external-link/entity rejection, autonomous inbox capture/replay, isolated malformed/symlink rejection, authority-field/size rejection, visible file conflicts and fair rotation across 30 capture files. Broader release/API validation belongs to the integrating agent.
