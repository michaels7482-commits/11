"""Regression: Windows must release invalid SQLite files before forensic recovery."""
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from danidin.config import Settings
from danidin.storage import Store


class WindowsConnectionCleanup(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows-specific database lock")
    def test_corrupt_initialization_releases_file_for_forensic_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Settings(Path(directory), models=(), embedding_model="")
            settings.ensure()
            settings.db_path.write_bytes(b"BROKEN_SQLITE_HEADER_" * 100)
            try:
                Store(settings)
            except sqlite3.DatabaseError:
                # The failing connection must be closed before the caller
                # starts the forensic archive/restore transaction.
                settings.db_path.unlink()
            else:
                self.fail("Expected sqlite3.DatabaseError")
            self.assertFalse(settings.db_path.exists())


if __name__ == "__main__":
    unittest.main()
