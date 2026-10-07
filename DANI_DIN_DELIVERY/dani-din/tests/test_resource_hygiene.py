"""Resource hygiene regression checks for V101 patch releases."""
from __future__ import annotations

import gc
import tempfile
import unittest
import warnings
from pathlib import Path

from danidin.config import Settings
from danidin.storage import Store
from danidin.snapshots import Snapshots


class ResourceHygieneTests(unittest.TestCase):
    def test_migration_snapshot_verify_do_not_leak_sqlite_connections(self):
        with tempfile.TemporaryDirectory() as folder:
            settings = Settings(Path(folder), models=(), embedding_model="")
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", ResourceWarning)
                store = Store(settings)
                snapshots = Snapshots(store, settings)
                snapshot = snapshots.create()
                self.assertTrue(snapshots.verify(snapshot["name"])["ok"])
                del snapshots, store
                gc.collect()
            leaked = [str(item.message) for item in caught if issubclass(item.category, ResourceWarning)]
            self.assertEqual(leaked, [], "SQLite/file handles leaked: " + " | ".join(leaked))


if __name__ == "__main__":
    unittest.main()
