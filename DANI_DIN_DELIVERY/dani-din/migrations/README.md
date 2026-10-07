# Versioned migration index

Migration execution is implemented in [`../danidin/migrations.py`](../danidin/migrations.py). It assembles the version-101 additive schemas from the actual typed subsystem modules, records the applied SQL hash and version metadata, and creates a verified pre-migration archive for a non-fresh version-1 database. This directory intentionally does not contain a second divergent SQL runner.

Version 1 is the preserved constructed baseline; version 101 is V101. Existing event hashes and baseline table formats are retained. A newer unknown schema is rejected. Fresh initialization creates version 101 directly without pretending to back up a prior installation. Downgrade requires stopping V101 and restoring a compatible pre-upgrade archive with matching baseline code.

Read [MIGRATION_V100_TO_V101.md](../MIGRATION_V100_TO_V101.md), [RECOVERY.md](../RECOVERY.md) and the recorded migration test/evidence. Before adding a migration, preserve rollback, integrity checks, foreign keys/indexes and transactional application; never rewrite prior audit events.
