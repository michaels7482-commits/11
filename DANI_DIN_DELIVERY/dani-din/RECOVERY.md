# Recovery, migration and rollback — V101

The runtime is recoverable, not magically always active. Durable jobs, dependencies, checkpoints, schedules and commitments survive process restart. A global runtime lock prevents competing worker/restore operations. Native execution concurrency is one in this release.

Startup records and checks prior runtime state, database integrity and audit/evidence integrity, reconciles schedules and commitments, and recovers eligible stale RUNNING work. Safe jobs retain checkpoints and bounded retry counts; exhausted work enters visible failure/dead-letter state. Heartbeat/watchdog detection cannot undo an external side effect: idempotency keys and actual receipts are required when resuming work. Integrity failure must be reported rather than overwritten with a manufactured success receipt.

Schema upgrade from version 1 to 101 is additive and versioned. Existing missions, findings, memories, approvals, events and evidence remain the baseline. A non-fresh upgrade verifies the old chain/evidence and makes a consistent pre-migration SQLite/evidence archive before applying the migration SQL. Migration metadata records prior/new version, SQL SHA-256, backup path/hash and time. Unknown newer schema is rejected. Fresh installation does not claim that a nonexistent old database was backed up.

Before upgrade or restore, stop the old server/user service and retain a separate private copy of its data and matching code. Choose the same `DANI_DATA_DIR` only when deliberately upgrading. The embedded extraction launcher refuses to overwrite source files that differ; extract a new release to a separate application directory and keep data separately.

Advanced CLI maintenance, using the project's venv:

```sh
python -m danidin snapshot
python -m danidin verify
python -m danidin restore SNAPSHOT_NAME
```

Use the name returned by snapshot creation. Restore requires a stopped worker and verified archive/manifest, creates a safety snapshot, revokes old leases and reconciles supported schema state. Existing DENY permission rules are preserved. Restore forces ZERO_SPEND on, the paid ceiling to zero and cloud providers disabled; external usage/billing must be reconciled before paid inference can be explicitly re-enabled. An older snapshot does not reverse external charges or demonstrate unused vendor balance. A pre-restore corrupt state may be preserved as a forensic archive explicitly unsuitable as a trusted restore source. A restore journal permits restart to finish an interrupted replacement; never manually edit it to force a PASS.

Application snapshots include database, registered evidence and supported fixture/export files. They omit model weights, Python, arbitrary workspace files and local identity secrets. Back up those separately when desired. Snapshots are unencrypted; their manifests are authenticated by the local recovery identity, while file hashes alone are not signatures. Keep snapshots on trusted private storage. A copied DPAPI secret file can depend on its original Windows user/machine and is not a portable credentials export.

For pre-install recovery, `tools/v101_snapshot.py` creates a separate online
SQLite backup without changing the live database. Its V2 manifest records the
device alias, Windows owner SID and exact source Git commit, hashes every
payload, and authenticates the manifest with HMAC-SHA256. The recovery key is
required for create, verify and restore-drill, is never copied into the
snapshot, and must be kept on separately protected media. A wrong key, an
unsigned legacy manifest, changed provenance, changed content, path traversal,
or an incomplete staging directory fails closed. Example (PowerShell):

```powershell
python tools/v101_snapshot.py create --source-db C:\path\dani.db `
  --output-root E:\V101-Snapshots --device-id laptop `
  --owner-sid S-1-5-21-... --source-git-sha <40-or-64-hex-sha> `
  --auth-key-file E:\V101-Recovery\recovery.key
python tools/v101_snapshot.py verify --snapshot E:\V101-Snapshots\V101_... `
  --auth-key-file E:\V101-Recovery\recovery.key
python tools/v101_snapshot.py restore-drill --snapshot E:\V101-Snapshots\V101_... `
  --output-root C:\V101-Restore-Drill --auth-key-file E:\V101-Recovery\recovery.key
```

The tool's `independent_media_proven` field remains false. Copying a snapshot
to a second approved encrypted device, verifying it there, and retaining the
recovery key separately are still required before the independent-media gate
can pass. The tool currently covers the SQLite database and restore guidance;
Windows task XML, configuration, logs and encrypted secrets remain separate
backup scopes.

Rollback means stop V101, retain its current data safely, restore a verified pre-V101 archive with the compatible V100 code/data procedure, and verify integrity. V100 code must not be pointed at a schema-101 database. [MIGRATION_V100_TO_V101.md](MIGRATION_V100_TO_V101.md) records the source baseline and upgrade constraints.

Optional user systemd/LaunchAgent/Task Scheduler definitions can restart failed processes. They require explicit owner installation and do not run when the computer is powered off. [docs/AUTOSTART_HE.md](docs/AUTOSTART_HE.md) provides install/status/stop commands; disable automatic restart during restore and migration maintenance.
