"""Real SQLite scheduler planning, delivery, retries and restart boundaries."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import threading
import unittest

from danidin.config import Settings
from danidin.hila import Hila
from danidin.scheduler import DurableScheduler
from danidin.storage import Store, now


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=())
        self.store = Store(self.settings)
        self.scheduler = DurableScheduler(self.store)
        self.store.execute("CREATE TABLE test_schedule_effects(idempotency_key TEXT PRIMARY KEY, effect TEXT NOT NULL)")

    def dispatch(self, schedule, dispatch):
        self.store.execute("INSERT OR IGNORE INTO test_schedule_effects VALUES(?,?)", (dispatch["idempotency_key"], schedule["title"]))
        return {"effect_key": dispatch["idempotency_key"], "effect_count": self.store.one("SELECT count(*) AS n FROM test_schedule_effects")["n"]}

    def test_one_shot_persists_across_restart_and_legacy_schema_remains_compatible(self):
        schedule = self.scheduler.create("Once", kind="once", run_at=100, now_at=50)
        self.store.execute("INSERT INTO schedules VALUES(?,?,?,?,?,?,?,?)", ("legacy", "Legacy", "Outcome", "[]", 60, 100, 1, 50))
        restarted = DurableScheduler(Store(self.settings))
        self.assertEqual(restarted.get(schedule["id"])["next_run_at"], 100)
        self.assertEqual(restarted.tick(self.dispatch, now_at=99), [])
        result = restarted.tick(self.dispatch, now_at=100)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "DONE")
        self.assertEqual(result[0]["attempts"], 1)
        self.assertEqual(restarted.get(schedule["id"])["status"], "COMPLETED")
        self.assertEqual(restarted.tick(self.dispatch, now_at=200), [])
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM test_schedule_effects")["n"], 1)
        self.assertEqual(self.store.one("SELECT title FROM schedules WHERE id='legacy'")["title"], "Legacy")
        self.assertTrue(self.store.verify_events()["ok"])

    def test_missed_policies_skip_coalesce_and_catch_up_execute_distinct_occurrences(self):
        schedules = {policy: self.scheduler.create(policy, kind="interval", interval_seconds=60, start_at=100,
                                                   missed_run_policy=policy, misfire_grace_seconds=10, now_at=50)
                     for policy in ("skip", "coalesce", "catch_up")}
        deliveries = self.scheduler.tick(self.dispatch, now_at=250)
        self.assertEqual(len(deliveries), 4)
        skipped = self.scheduler.dispatches(schedules["skip"]["id"])
        coalesced = self.scheduler.dispatches(schedules["coalesce"]["id"])
        caught_up = self.scheduler.dispatches(schedules["catch_up"]["id"])
        self.assertEqual([row["status"] for row in skipped], ["SKIPPED"])
        self.assertEqual(coalesced[0]["occurrence_at"], 220)
        self.assertEqual(coalesced[0]["context"], {"coalesced_from": 100})
        self.assertEqual([row["occurrence_at"] for row in caught_up], [100, 160, 220])
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM test_schedule_effects")["n"], 4)
        for schedule in schedules.values():
            self.assertEqual(self.scheduler.get(schedule["id"])["next_run_at"], 280)

    def test_pause_resume_and_bounded_catch_up_preserve_next_run(self):
        schedule = self.scheduler.create("Bounded", kind="interval", interval_seconds=60, start_at=100,
                                         missed_run_policy="catch_up", now_at=50)
        self.scheduler.pause(schedule["id"])
        self.assertEqual(self.scheduler.tick(self.dispatch, now_at=350), [])
        self.assertEqual(self.scheduler.get(schedule["id"])["next_run_at"], 100)
        restarted = DurableScheduler(Store(self.settings))
        restarted.resume(schedule["id"])
        self.assertEqual(len(restarted.tick(self.dispatch, now_at=350, limit=2)), 2)
        self.assertEqual(restarted.get(schedule["id"])["next_run_at"], 220)
        self.assertEqual(len(restarted.tick(self.dispatch, now_at=350, limit=2)), 2)
        self.assertEqual(len(restarted.tick(self.dispatch, now_at=350, limit=2)), 1)
        self.assertEqual(restarted.get(schedule["id"])["next_run_at"], 400)
        self.assertEqual(len({row["idempotency_key"] for row in restarted.dispatches(schedule["id"])}), 5)
        restarted.cancel(schedule["id"])
        with self.assertRaises(ValueError):
            restarted.resume(schedule["id"])

    def test_callback_failure_has_durable_bounded_retry_and_redacted_diagnostics(self):
        schedule = self.scheduler.create("Fail", kind="once", run_at=100, max_attempts=2, now_at=50)
        def fail(schedule, dispatch):
            raise ValueError("super-secret-never-log")
        first = self.scheduler.tick(fail, now_at=100)[0]
        self.assertEqual(first["status"], "RETRY")
        self.assertEqual(first["attempts"], 1)
        self.assertNotIn("super-secret", first["last_error"])
        restarted = DurableScheduler(Store(self.settings))
        self.assertEqual(restarted.tick(fail, now_at=101), [])
        second = restarted.tick(fail, now_at=102)[0]
        self.assertEqual(second["status"], "FAILED")
        self.assertEqual(second["attempts"], 2)
        self.assertEqual(second["idempotency_key"], first["idempotency_key"])
        self.assertEqual(restarted.tick(fail, now_at=200), [])
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM test_schedule_effects")["n"], 0)

    def test_crash_after_callback_effect_replays_same_key_without_duplicate_effect(self):
        self.scheduler.create("Crash boundary", kind="once", run_at=100, now_at=50)
        def crash_after_effect(schedule, dispatch):
            self.dispatch(schedule, dispatch)
            raise SystemExit("Simulated interrupted process before acknowledgement")
        with self.assertRaises(SystemExit):
            self.scheduler.tick(crash_after_effect, now_at=100, lease_seconds=20)
        interrupted = self.scheduler.dispatches()[0]
        self.assertEqual(interrupted["status"], "RUNNING")
        restarted = DurableScheduler(Store(self.settings))
        self.assertEqual(restarted.reconcile(now_at=110)["requeued"], 0)
        self.assertEqual(restarted.reconcile(now_at=121)["requeued"], 1)
        recovered = restarted.tick(self.dispatch, now_at=121)[0]
        self.assertEqual(recovered["status"], "DONE")
        self.assertEqual(recovered["attempts"], 2)
        self.assertEqual(recovered["idempotency_key"], interrupted["idempotency_key"])
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM test_schedule_effects")["n"], 1)

    def test_two_workers_do_not_claim_the_same_live_dispatch(self):
        self.scheduler.create("Concurrent", kind="once", run_at=100, now_at=50)
        other = DurableScheduler(Store(self.settings))
        entered, release = threading.Event(), threading.Event()
        def slow(schedule, dispatch):
            entered.set()
            if not release.wait(timeout=5):
                raise RuntimeError("Test release was not received")
            return self.dispatch(schedule, dispatch)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.scheduler.tick, slow, now_at=100)
            self.assertTrue(entered.wait(timeout=5))
            try:
                self.assertEqual(other.tick(self.dispatch, now_at=100), [])
            finally:
                release.set()
            self.assertEqual(first.result(timeout=5)[0]["status"], "DONE")
        self.assertEqual(self.store.one("SELECT count(*) AS n FROM test_schedule_effects")["n"], 1)

    def test_utc_daily_weekly_and_cron_compute_real_calendar_occurrences(self):
        start = datetime(2026, 10, 5, 8, 0, tzinfo=timezone.utc).timestamp()
        daily = self.scheduler.create("Daily", kind="daily", time_of_day="09:30", now_at=start)
        weekly = self.scheduler.create("Weekly", kind="weekly", time_of_day="10:00", weekdays=[2], now_at=start)
        cron = self.scheduler.create("Cron", kind="cron", cron="*/15 8-9 * * 1-5", now_at=start)
        self.assertEqual(datetime.fromtimestamp(daily["next_run_at"], timezone.utc), datetime(2026, 10, 5, 9, 30, tzinfo=timezone.utc))
        self.assertEqual(datetime.fromtimestamp(weekly["next_run_at"], timezone.utc), datetime(2026, 10, 7, 10, 0, tzinfo=timezone.utc))
        self.assertEqual(cron["next_run_at"], start)
        result = self.scheduler.tick(self.dispatch, now_at=start)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["schedule_id"], cron["id"])
        self.assertEqual(self.scheduler.get(cron["id"])["next_run_at"], start + 900)

    def test_closed_conditions_detect_rising_state_and_each_future_matching_event(self):
        hila = Hila(self.store)
        project = hila.create_project("Condition project")
        commitment = hila.create_commitment(project["id"], "Condition commitment", due_at=now() + 3600)
        state_schedule = self.scheduler.create("Open commitment", kind="condition", interval_seconds=60, now_at=100,
                                               condition={"table": "commitments", "field": "state", "equals": "OPEN", "id": commitment["id"]})
        event_schedule = self.scheduler.create("New finding", kind="condition", interval_seconds=60, now_at=100,
                                               condition={"event_type": "TEST_NEW_FINDING", "trace_id": "test-trace"})
        self.assertEqual(len(self.scheduler.tick(self.dispatch, now_at=100)), 1)
        self.assertEqual(self.scheduler.tick(self.dispatch, now_at=160), [])
        hila.transition_commitment(commitment["id"], "ACTIVE")
        self.scheduler.tick(self.dispatch, now_at=220)
        hila.reschedule_commitment(commitment["id"], now() + 3600)
        event = self.store.event("TEST_NEW_FINDING", {"finding": "actual-test-record"}, "test-trace")
        self.assertEqual(len(self.scheduler.tick(self.dispatch, now_at=280)), 2)
        self.assertEqual(len(self.scheduler.dispatches(state_schedule["id"])), 2)
        event_dispatch = self.scheduler.dispatches(event_schedule["id"])[0]
        self.assertEqual(event_dispatch["context"], {"event_id": event["id"]})
        self.assertEqual(self.scheduler.tick(self.dispatch, now_at=340), [])

    def test_invalid_rules_sql_fragments_and_dates_are_rejected(self):
        invalid_options = [
            {"kind": "cron", "cron": "60 * * * *"},
            {"kind": "interval", "interval_seconds": float("nan")},
            {"kind": "daily", "time_of_day": "25:00"},
            {"kind": "weekly", "time_of_day": "12:00", "weekdays": [7]},
            {"kind": "once", "run_at": datetime(2026, 10, 5)},
            {"kind": "condition", "condition": {"table": "missions; DROP TABLE jobs", "field": "status", "equals": "DONE"}},
            {"kind": "condition", "condition": {"table": "jobs", "field": "status", "equals": "DONE", "sql": "SELECT 1"}},
        ]
        for options in invalid_options:
            with self.subTest(options=options):
                with self.assertRaises(ValueError):
                    self.scheduler.create("Invalid", now_at=100, **options)
        self.assertEqual(self.scheduler.list(), [])


if __name__ == "__main__":
    unittest.main()
