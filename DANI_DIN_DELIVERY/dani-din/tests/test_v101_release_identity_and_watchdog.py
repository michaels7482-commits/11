import tempfile
import unittest
from pathlib import Path

from danidin import __version__
from danidin.api import create_app
from danidin.config import Settings
from danidin.engine import Engine
from danidin.mcp import MCPServer
from danidin.storage import Store, now, uid


class ReleaseIdentityAndWatchdogTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = Settings(data_dir=Path(self.tmp.name), models=(), embedding_model="", worker_poll=0.01)
        self.settings.ensure()
        self.store = Store(self.settings)
        self.engine = Engine(self.store, self.settings)
        self.addAsyncCleanup(self.engine.stop)

    async def test_release_identity_is_single_source_of_truth(self):
        self.assertEqual(__version__, "101.0.7")
        self.assertEqual(self.engine.status()["version"], __version__)
        app = create_app(self.settings, self.engine)
        self.assertEqual(app.version, __version__)
        server = MCPServer(self.engine)
        initialized = await server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}
        })
        self.assertEqual(initialized["result"]["serverInfo"]["version"], __version__)

    async def test_watchdog_finalizes_mission_stranded_after_terminal_job_failure(self):
        source = self.engine.create_source("fixture://research.txt")
        mission = self.engine.create_mission("Recover stranded mission", "Fail closed after terminal jobs", [source["id"]])
        self.store.execute("UPDATE missions SET status='ACTIVE',updated_at=? WHERE id=?", (now(), mission["id"]))
        self.store.execute("UPDATE jobs SET status='FAILED',attempts=max_attempts,finished_at=?,locked_until=NULL WHERE mission_id=?", (now(), mission["id"]))
        recovered = self.engine._recover_terminal_job_missions()
        self.assertEqual(recovered, 1)
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (mission["id"],))["status"], "FAILED")
        events = self.store.all("SELECT type FROM events WHERE trace_id=? ORDER BY id", (mission["id"],))
        self.assertIn("MISSION_STALL_RECOVERED", {row["type"] for row in events})

    async def test_watchdog_does_not_touch_mission_with_retryable_work(self):
        source = self.engine.create_source("fixture://research.txt")
        mission = self.engine.create_mission("Keep retry work", "Do not collapse live work", [source["id"]])
        self.store.execute("UPDATE missions SET status='ACTIVE',updated_at=? WHERE id=?", (now(), mission["id"]))
        job = self.store.one("SELECT id FROM jobs WHERE mission_id=? ORDER BY id LIMIT 1", (mission["id"],))["id"]
        self.store.execute("UPDATE jobs SET status='RETRY',available_at=? WHERE id=?", (now()+120, job))
        self.store.execute("UPDATE jobs SET status='FAILED',attempts=max_attempts,finished_at=? WHERE mission_id=? AND id<>?", (now(), mission["id"], job))
        recovered = self.engine._recover_terminal_job_missions()
        self.assertEqual(recovered, 0)
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (mission["id"],))["status"], "ACTIVE")


if __name__ == "__main__":
    unittest.main()
