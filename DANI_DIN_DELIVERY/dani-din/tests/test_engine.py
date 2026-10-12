"""Core work is verified through durable mission outcomes, not UI counters."""

import inspect
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from danidin.config import Settings
from danidin.engine import Engine
from danidin.policy import PolicyError
from danidin.storage import Store, now


class EngineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(
            data_dir=Path(self.temp.name), models=(), embedding_model="", max_attempts=2, worker_poll=0.01
        )
        self.settings.ensure()
        self.store = Store(self.settings)
        self.engine = Engine(self.store, self.settings)
        self.addAsyncCleanup(self.engine.stop)
        self.fixture = self.settings.fixtures_dir / "market.txt"
        self.fixture.write_text(
            "Public technical report: Solar battery efficiency rose by 12 percent.\n"
            "Published 2026-10-05. The device costs 350 dollars.\n"
            "Measurement method: 100 independent battery cycles.\n"
            "A grant opens next month for local clean energy researchers.\n",
            encoding="utf-8",
        )
        self.source = self.engine.create_source(
            "fixture://market.txt", license="CC0", terms_checked=True
        )

    def mission(self):
        return self.engine.create_mission(
            "Energy opportunities", "Find verifiable battery research and funding", [self.source["id"]]
        )

    async def run_once(self, engine=None):
        result = (engine or self.engine).run_once()
        if inspect.isawaitable(result):
            return await result
        return result

    async def drain(self, engine=None, rounds=30):
        for _ in range(rounds):
            if not await self.run_once(engine):
                break
        else:
            self.fail("Worker did not reach an idle state in bounded iterations")

    def mission_row(self, mission):
        return self.store.one("SELECT * FROM missions WHERE id=?", (mission["id"],))

    def jobs(self, mission):
        return self.store.all("SELECT * FROM jobs WHERE mission_id=?", (mission["id"],))

    async def test_run_once_fails_closed_on_invalid_cross_mission_dependency_graph(self):
        first = self.mission()
        second = self.mission()
        a = self.jobs(first)[0]
        b = self.jobs(second)[0]
        self.store.execute("INSERT INTO job_dependencies(job_id,depends_on,created_at) VALUES(?,?,?)", (a["id"], b["id"], now()))
        with self.assertRaisesRegex(PolicyError, "workflow graph"):
            await self.run_once()
        self.assertEqual(self.store.one("SELECT status FROM jobs WHERE id=?", (a["id"],))["status"], "PENDING")

    async def test_offline_mission_executes_three_scouts_and_persists_scored_evidence(self):
        mission = self.mission()
        jobs = self.jobs(mission)
        self.assertEqual(len(jobs), 3, "Each source needs all three independent scout tasks")
        self.assertEqual(len({job["scout"] for job in jobs}), 3)
        await self.drain()
        self.assertEqual(self.mission_row(mission)["status"], "DONE")
        self.assertTrue(all(job["status"] == "DONE" for job in self.jobs(mission)))
        scored = self.store.all(
            "SELECT payload_json FROM events WHERE trace_id=? AND type='SIGNAL_SCORED'",
            (mission["id"],),
        )
        assessments = [json.loads(event["payload_json"]) for event in scored]
        self.assertEqual(len(assessments), 3)
        self.assertEqual({item["scout"] for item in assessments}, {job["scout"] for job in jobs})
        for assessment in assessments:
            self.assertTrue(assessment["reasons"])
            self.assertGreaterEqual(assessment["score"], 0)
            self.assertLessEqual(assessment["score"], 100)
        findings = self.store.all("SELECT * FROM findings WHERE mission_id=?", (mission["id"],))
        self.assertTrue(findings, "A completed research mission must retain a finding")
        for finding in findings:
            self.assertGreaterEqual(finding["score"], 0)
            self.assertLessEqual(finding["score"], 100)
            self.assertTrue(json.loads(finding["reasons_json"]))
            self.assertEqual(finding["source_id"], self.source["id"])
            self.assertTrue(finding["raw_hash"])
            evidence = self.store.one("SELECT * FROM evidence WHERE id=?", (finding["evidence_id"],))
            self.assertIsNotNone(evidence, "Every finding needs inspectable persisted evidence")
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertTrue(self.store.verify_events()["ok"])

    async def test_repeated_source_and_content_do_not_duplicate_findings(self):
        again = self.engine.create_source("fixture://market.txt", license="CC0", terms_checked=True)
        self.assertEqual(self.source["id"], again["id"])
        first = self.mission()
        await self.drain()
        count = self.store.one("SELECT COUNT(*) AS n FROM findings")["n"]
        self.assertGreater(count, 0)
        second = self.mission()
        await self.drain()
        self.assertEqual(self.mission_row(first)["status"], "DONE")
        self.assertEqual(self.mission_row(second)["status"], "DONE")
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM findings")["n"], count)
        linked = self.store.one(
            "SELECT COUNT(*) AS n FROM mission_findings WHERE mission_id=?", (second["id"],)
        )["n"]
        self.assertGreater(linked, 0, "A deduplicated finding must remain visible in the new mission")

    async def test_fetch_failure_has_bounded_durable_retries(self):
        mission = self.mission()
        with patch.object(self.engine.fetcher, "fetch", side_effect=OSError("fixture unavailable")):
            # Make scheduled retries eligible without wall-clock sleeps.
            for _ in range(15):
                self.store.execute("UPDATE jobs SET available_at=0 WHERE status='RETRY'")
                await self.run_once()
        jobs = self.jobs(mission)
        self.assertTrue(all(job["status"] == "FAILED" for job in jobs))
        self.assertTrue(all(job["attempts"] == self.settings.max_attempts for job in jobs))
        self.assertEqual(self.mission_row(mission)["status"], "FAILED")
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM findings")["n"], 0)
        self.assertFalse(await self.run_once())

    async def test_restart_recovers_expired_work_without_stealing_live_work(self):
        mission = self.mission()
        jobs = self.jobs(mission)
        expired, live = jobs[:2]
        self.store.execute(
            "UPDATE jobs SET status='RUNNING', attempts=1, locked_until=? WHERE id=?",
            (now() - 60, expired["id"]),
        )
        self.store.execute(
            "UPDATE jobs SET status='RUNNING', attempts=1, locked_until=? WHERE id=?",
            (now() + 600, live["id"]),
        )
        restarted = Engine(Store(self.settings), self.settings)
        self.addAsyncCleanup(restarted.stop)
        restarted.recover()
        recovered = self.store.one("SELECT * FROM jobs WHERE id=?", (expired["id"],))
        still_live = self.store.one("SELECT * FROM jobs WHERE id=?", (live["id"],))
        self.assertIn(recovered["status"], ("PENDING", "RETRY"))
        self.assertEqual(still_live["status"], "RUNNING")
        # Once the other process's lock expires, all three tasks can complete.
        self.store.execute("UPDATE jobs SET locked_until=0 WHERE id=?", (live["id"],))
        restarted.recover()
        self.store.execute("UPDATE jobs SET available_at=0 WHERE status='RETRY'")
        await self.drain(restarted)
        self.assertEqual(self.mission_row(mission)["status"], "DONE")

    async def test_cancel_prevents_any_pending_fetch_and_survives_restart(self):
        mission = self.mission()
        self.engine.cancel(mission["id"])
        with patch.object(self.engine.fetcher, "fetch", side_effect=AssertionError("cancelled work ran")):
            await self.drain()
        self.assertEqual(self.mission_row(mission)["status"], "CANCELLED")
        self.assertTrue(all(job["status"] == "CANCELLED" for job in self.jobs(mission)))
        restarted = Engine(Store(self.settings), self.settings)
        self.addAsyncCleanup(restarted.stop)
        await self.drain(restarted)
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM findings")["n"], 0)
        self.assertEqual(self.mission_row(mission)["status"], "CANCELLED")

    async def test_invalid_state_transition_and_terminal_reactivation_are_rejected(self):
        mission = self.mission()
        initial = self.mission_row(mission)["status"]
        with self.assertRaises(ValueError):
            self.engine.transition_mission(mission["id"], "DONE")
        self.assertEqual(self.mission_row(mission)["status"], initial)
        self.engine.cancel(mission["id"])
        with self.assertRaises(ValueError):
            self.engine.transition_mission(mission["id"], "ACTIVE")
        self.assertEqual(self.mission_row(mission)["status"], "CANCELLED")

    async def test_due_schedule_creates_work_and_advances_its_next_run(self):
        schedule = self.engine.schedule(
            "Scheduled energy research", "Track public research", [self.source["id"]], 60
        )
        self.store.execute("UPDATE schedules SET next_run_at=? WHERE id=?", (now() - 1, schedule["id"]))
        await self.drain()
        missions = self.store.all("SELECT * FROM missions WHERE title='Scheduled energy research'")
        self.assertEqual(len(missions), 1)
        self.assertEqual(missions[0]["status"], "DONE")
        persisted = self.store.one("SELECT * FROM schedules WHERE id=?", (schedule["id"],))
        self.assertGreater(persisted["next_run_at"], now())
        restarted = Engine(Store(self.settings), self.settings)
        self.addAsyncCleanup(restarted.stop)
        await self.drain(restarted)
        self.assertEqual(
            self.store.one("SELECT COUNT(*) AS n FROM missions WHERE title='Scheduled energy research'")["n"],
            1,
            "Restart must not repeat a schedule before it becomes due",
        )

    async def test_report_export_requires_specific_owner_approval_and_is_single_use(self):
        mission = self.mission()
        await self.drain()
        pending = self.engine.export_mission(mission["id"])
        with self.assertRaises(ValueError):
            self.engine.execute_export(pending["id"])
        self.engine.decide(pending["id"], False)
        with self.assertRaises(ValueError):
            self.engine.execute_export(pending["id"])
        allowed = self.engine.export_mission(mission["id"])
        self.engine.decide(allowed["id"], True)
        result = self.engine.execute_export(allowed["id"])
        path = Path(result["path"])
        if not path.is_absolute():
            path = self.settings.data_dir / "exports" / path
        self.assertTrue(path.is_relative_to((self.settings.data_dir / "exports").resolve()))
        self.assertTrue(path.is_file())
        self.assertIn("Energy opportunities", path.read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            self.engine.execute_export(allowed["id"])

    async def test_cancellation_during_fetch_cannot_be_overwritten_by_failure_handling(self):
        mission = self.mission()
        original = self.engine.fetcher.fetch

        def fetched_then_cancelled(source, lease, subject):
            document = original(source, lease, subject)
            self.engine.cancel(mission["id"])
            return document

        with patch.object(self.engine.fetcher, "fetch", side_effect=fetched_then_cancelled):
            await self.run_once()
        self.assertEqual(self.mission_row(mission)["status"], "CANCELLED")
        self.assertTrue(all(job["status"] == "CANCELLED" for job in self.jobs(mission)))
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM findings")["n"], 0)
        self.assertFalse(await self.run_once())

    async def test_external_cancel_waits_for_executor_before_releasing_lock(self):
        import threading

        started, release, completed = threading.Event(), threading.Event(), threading.Event()

        def slow_iteration():
            started.set()
            if not release.wait(timeout=5):
                raise TimeoutError("Test executor did not receive release signal")
            completed.set()
            return False

        with patch.object(self.engine, "run_once", side_effect=slow_iteration):
            self.engine.start()
            self.assertTrue(await __import__("asyncio").to_thread(started.wait, 2))
            task = self.engine._task
            task.cancel()
            try:
                await __import__("asyncio").sleep(0.04)
                self.assertFalse(task.done(), "Cancellation returned while executor was still writing")
                self.assertIsNotNone(self.engine._runtime_lock.file)
                self.assertTrue(self.engine.continuity.marker.exists())
                self.assertFalse(completed.is_set())
            finally:
                release.set()
                self.assertTrue(await __import__("asyncio").to_thread(completed.wait, 2))
                with self.assertRaises(__import__("asyncio").CancelledError):
                    await __import__("asyncio").wait_for(task, 2)
                self.engine._task = None

        self.assertIsNone(self.engine._runtime_lock.file)
        self.assertFalse(self.engine.continuity.marker.exists())

    async def test_second_cancel_does_not_release_active_writer(self):
        import threading
        import asyncio

        started, release, completed = threading.Event(), threading.Event(), threading.Event()

        def slow_iteration():
            started.set()
            if not release.wait(timeout=5):
                raise TimeoutError("Test executor did not receive release signal")
            completed.set()
            return False

        with patch.object(self.engine, "run_once", side_effect=slow_iteration):
            self.engine.start()
            self.assertTrue(await asyncio.to_thread(started.wait, 2))
            task = self.engine._task
            task.cancel()
            await asyncio.sleep(0.02)
            task.cancel()
            try:
                await asyncio.sleep(0.02)
                self.assertFalse(task.done())
                self.assertIsNotNone(self.engine._runtime_lock.file)
                self.assertFalse(completed.is_set())
            finally:
                release.set()
                self.assertTrue(await asyncio.to_thread(completed.wait, 2))
                with self.assertRaises(asyncio.CancelledError):
                    await asyncio.wait_for(task, 2)
                self.engine._task = None

        self.assertIsNone(self.engine._runtime_lock.file)

    async def test_only_one_background_worker_can_own_a_data_directory(self):
        other = Engine(Store(self.settings), self.settings)
        self.addAsyncCleanup(other.stop)
        self.engine.start()
        with self.assertRaises(RuntimeError):
            other.start()
        await self.engine.stop()
        other.start()
        self.assertTrue(other.running)
        await other.stop()


if __name__ == "__main__":
    unittest.main()
