# Migration to V101

The uploaded V101 ZIP contains the directive, paste instructions and SHA-256
manifest. It contains no V100 implementation. The available baseline is the
constructed and tested 1.0.0 engine, preserved in artifacts/baseline before
changes. Its last release run executed 110 tests, with 3 optional browser skips;
an additional corrupt-database recovery test was subsequently added.

Preserve the existing mission, source, memory, approval, evidence and audit
formats. Existing positional inserts retain their column widths. New entities
use separate tables and foreign-key extensions. Database version 1 is upgraded
transactionally to version 101 after a consistent SQLite/evidence snapshot.
An unknown newer schema is rejected. Historical audit hashes are unchanged.

Implementation: versioned migrations; receipts and truth claims; independent
permissions and capability leases; detective/work queues and event delivery;
HILA projects, commitments and schedules; model exchange, routing and budget
ledger; knowledge provenance and native tools; versioned API and Hebrew UI;
security verification; 30 executable acceptance scenarios; release artifacts.

Migration evidence records the prior version, backup path/hash, applied SQL hash
and timestamp. Restores revoke old authority and run schema reconciliation.
Backups prove integrity, not authorship, and do not contain identity secrets.

## Concrete upgrade procedure

1. Stop the baseline server and any automatic user service. Keep its code and a private data backup.
2. Extract V101 into a new application directory; the embedded extraction launcher intentionally refuses differing source overwrites.
3. Install V101 pinned dependencies. Select the existing data directory deliberately through `DANI_DATA_DIR`; leave it unset for a new isolated installation.
4. Initialize/start V101. `danidin.migrations` accepts version 1, verifies baseline audit/evidence, creates a consistent `snapshot-pre-v101-*.zip`, and records additive schema-101 application with backup and SQL hashes.
5. Run integrity and acceptance checks. Retain the actual migration receipt and pre-upgrade archive; a fresh install has no old-data backup to report.

New tables implement permissions/gates, detective/dependency/checkpoint state, projects/commitments/schedules, provider/model/usage/budget state, knowledge chunks, receipts and truth claims. Existing positional baseline inserts and audit payload/hash formatting are preserved. Individual feature modules live in `danidin/`; backend/frontend/migration directories index the real implementation rather than duplicate it.

Cloud families start UNCONFIGURED without owner configuration and credentials. Native runtime concurrency is one. Lexical retrieval is implemented without model weights; live embeddings/generation and headed browser behavior depend on optional installed resources. These are availability limits, not migration successes.

Rollback requires stopped processes and a verified compatible baseline archive plus V100 code; never use V100 against schema 101. Preserve current V101 data separately before rollback. Snapshots are unencrypted and omit workspace/model/identity-secret files. Actual upgrade/backup/restore evidence and counts are indexed in [BUILD_REPORT_V101.md](BUILD_REPORT_V101.md) after the V101 suite completes.
