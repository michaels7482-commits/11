import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from danidin.config import Settings
from danidin.engine import Engine
from danidin.storage import Store


class CorruptDatabaseRecoveryTests(unittest.TestCase):
    def test_cli_restores_a_database_that_sqlite_cannot_open_and_keeps_failed_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            settings=Settings(Path(temporary),models=(),embedding_model="")
            store=Store(settings); engine=Engine(store,settings)
            (settings.fixtures_dir/"proof.txt").write_text("Local proof and evidence",encoding="utf-8")
            source=engine.create_source("fixture://proof.txt")
            mission=engine.create_mission("Local proof","Find local evidence",[source["id"]])
            for _ in range(5): engine.run_once()
            snapshot=engine.snapshots.create()
            damaged=b"This is not a SQLite database.\n"*100
            settings.db_path.write_bytes(damaged)
            env={**os.environ,"DANI_DATA_DIR":temporary,"DANI_WORKSPACE_DIR":str(settings.workspace_dir)}
            result=subprocess.run([sys.executable,"-m","danidin","restore",snapshot["name"]],text=True,capture_output=True,env=env,timeout=15)
            self.assertEqual(result.returncode,0,result.stderr)
            receipt=json.loads(result.stdout)
            self.assertTrue(receipt["database_recovered"])
            restored=Store(settings)
            self.assertEqual(restored.one("SELECT status FROM missions WHERE id=?",(mission["id"],))["status"],"DONE")
            self.assertTrue(restored.verify_events()["ok"]); self.assertTrue(restored.verify_evidence()["ok"])
            with zipfile.ZipFile(settings.snapshots_dir/receipt["forensic_backup"]) as archive:
                self.assertEqual(archive.read("dani.db"),damaged)
                self.assertFalse(json.loads(archive.read("FORENSIC_MANIFEST.json"))["integrity_verified"])


if __name__=="__main__": unittest.main()
