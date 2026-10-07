"""Consumer delivery, replay, filtering and source-refresh integration."""
import asyncio
import tempfile
import unittest
from pathlib import Path

from danidin.config import Settings
from danidin.events import EventBus
from danidin.storage import Store, now


class EventBusTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=(), embedding_model="")
        self.store = Store(self.settings)
        self.bus = EventBus(self.store)
        self.baseline = self.store.one("SELECT COALESCE(MAX(id),0) AS n FROM events")["n"]

    async def test_publish_persists_real_audit_events_and_catches_up_after_restart(self):
        first = self.bus.publish("finding.ready", {"source": "fixture"}, "mission")
        self.store.event("mission.done", {"ok": True}, "mission")
        self.bus.register("dashboard", start_from=self.baseline)
        polled = self.bus.poll("dashboard", 1)
        self.assertEqual([event["id"] for event in polled], [first["id"]])
        self.assertEqual(polled[0]["payload"], {"source": "fixture"})
        self.assertTrue(self.store.verify_events()["ok"])
        restarted = EventBus(Store(self.settings))
        restarted.register("dashboard")
        self.assertEqual(restarted.poll("dashboard", 1)[0]["id"], first["id"], "Polling is not acknowledgement")
        restarted.ack("dashboard", first["id"])
        again = EventBus(Store(self.settings))
        again.register("dashboard")
        self.assertEqual([event["type"] for event in again.poll("dashboard")], ["mission.done"])

    async def test_failed_handler_retains_failed_and_later_events_for_retry(self):
        events = [self.bus.publish("work", {"n": number}) for number in range(3)]
        self.bus.register("processor", start_from=self.baseline)
        seen = []

        async def fails_on_second(event):
            seen.append(event["id"])
            if event["payload"]["n"] == 1:
                raise RuntimeError("handler failed")

        result = await self.bus.dispatch("processor", fails_on_second)
        self.assertTrue(result["failed"])
        self.assertEqual(result["handled"], 1)
        self.assertEqual(seen, [events[0]["id"], events[1]["id"]])
        restarted = EventBus(Store(self.settings))
        self.assertIn("handler failed", restarted.status("processor")["last_error"])
        self.assertEqual([event["id"] for event in restarted.poll("processor")], [event["id"] for event in events[1:]])
        retried = []
        success = await restarted.dispatch("processor", lambda event: retried.append(event["id"]))
        self.assertFalse(success["failed"])
        self.assertEqual(retried, [event["id"] for event in events[1:]])
        self.assertEqual(restarted.poll("processor"), [])
        self.assertIsNone(restarted.status("processor")["last_error"])

    async def test_filtered_consumer_progresses_past_unrelated_traffic_without_losing_order(self):
        self.bus.register("findings", ["finding.ready"])
        expected = []
        for number in range(8):
            self.bus.publish("noise", {"n": number})
            if number in {3, 7}:
                expected.append(self.bus.publish("finding.ready", {"n": number})["id"])
        self.assertEqual([event["id"] for event in self.bus.poll("findings", 1)], expected[:1])
        self.bus.ack("findings", expected[0])
        self.assertEqual([event["id"] for event in self.bus.poll("findings", 1)], expected[1:])
        self.bus.ack("findings", expected[1])
        self.assertEqual(self.bus.poll("findings"), [])
        future = self.bus.publish("finding.ready", {"n": "future"})
        self.assertEqual(self.bus.poll("findings")[0]["id"], future["id"])

    async def test_consumers_cannot_acknowledge_each_others_delivery_or_future_events(self):
        events = [self.bus.publish("work", {"n": number}) for number in range(2)]
        self.bus.register("a", start_from=self.baseline)
        self.bus.register("b", start_from=self.baseline)
        self.bus.poll("a")
        for event_id in (events[0]["id"], events[-1]["id"] + 100):
            with self.assertRaises(ValueError):
                self.bus.ack("b", event_id)
        self.bus.ack("a", events[-1]["id"])
        with self.assertRaises(ValueError):
            self.bus.ack("a", events[0]["id"])
        self.assertEqual([event["id"] for event in self.bus.poll("b")], [event["id"] for event in events])
        self.assertEqual(self.bus.ack("a", events[-1]["id"])["last_ack"], events[-1]["id"])

    async def test_registration_preserves_offsets_and_cannot_silently_change_filter(self):
        first = self.bus.publish("keep", {})
        self.bus.register("filtered", ["keep"])
        self.bus.poll("filtered")
        self.bus.ack("filtered", first["id"])
        resumed = self.bus.register("filtered")
        self.assertEqual(resumed["last_ack"], first["id"])
        self.assertEqual(resumed["types"], ["keep"])
        with self.assertRaises(ValueError):
            self.bus.register("filtered", ["different"])
        with self.assertRaises(ValueError):
            self.bus.register("future", start_from=first["id"] + 1)

    async def test_cancellation_does_not_acknowledge_unfinished_callback(self):
        event = self.bus.publish("work", {})
        self.bus.register("cancelled", start_from=self.baseline)
        entered = asyncio.Event()

        async def blocked_handler(_):
            entered.set()
            await asyncio.Event().wait()

        task = asyncio.create_task(self.bus.dispatch("cancelled", blocked_handler))
        await entered.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(self.bus.status("cancelled")["last_ack"], self.baseline)
        self.assertEqual(self.bus.poll("cancelled")[0]["id"], event["id"])

    async def test_same_process_dispatch_serializes_one_consumer(self):
        events = [self.bus.publish("work", {"n": number}) for number in range(3)]
        self.bus.register("single-dispatcher", start_from=self.baseline)
        handled = []

        async def yielding_handler(event):
            await asyncio.sleep(0)
            handled.append(event["id"])

        await asyncio.gather(
            self.bus.dispatch("single-dispatcher", yielding_handler),
            self.bus.dispatch("single-dispatcher", yielding_handler),
        )
        self.assertEqual(handled, [event["id"] for event in events])

    async def test_source_refresh_is_durable_and_avoids_overlapping_refresh_missions(self):
        from danidin.engine import Engine
        engine = Engine(self.store, self.settings)
        self.addAsyncCleanup(engine.stop)
        fixture = self.settings.fixtures_dir / "refresh.txt"
        fixture.write_text("Public research grant, published 2026-10-05.", encoding="utf-8")
        source = engine.create_source("fixture://refresh.txt", license="CC0", refresh_interval=60)
        engine.run_once()
        refresh = self.store.one("SELECT * FROM source_refresh_state WHERE source_id=?", (source["id"],))
        first_mission = refresh["mission_id"]
        self.assertIsNotNone(first_mission)
        self.store.execute("UPDATE source_refresh_state SET next_run_at=0 WHERE source_id=?", (source["id"],))
        engine.run_once()
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM missions")["n"], 1, "Active refresh must not overlap")
        # Finish the initial refresh while holding its next deadline in the future.
        self.store.execute("UPDATE source_refresh_state SET next_run_at=? WHERE source_id=?", (now() + 60, source["id"]))
        for _ in range(10):
            if not engine.run_once():
                break
        else:
            self.fail("Refresh worker did not become idle within its bounded job count")
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (first_mission,))["status"], "DONE")
        fixture.write_text("New public research grant for 2027.", encoding="utf-8")
        self.store.execute("UPDATE source_refresh_state SET next_run_at=0 WHERE source_id=?", (source["id"],))
        restarted = Engine(Store(self.settings), self.settings)
        self.addAsyncCleanup(restarted.stop)
        for _ in range(10):
            if not restarted.run_once():
                break
        current = self.store.one("SELECT * FROM source_refresh_state WHERE source_id=?", (source["id"],))
        self.assertNotEqual(current["mission_id"], first_mission)
        self.assertGreater(current["next_run_at"], now())
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM findings")["n"], 2)


if __name__ == "__main__":
    unittest.main()
