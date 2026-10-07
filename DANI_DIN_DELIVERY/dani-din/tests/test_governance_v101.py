"""V101 authority, gates and durable detective execution guarantees."""
import json
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from danidin.config import Settings
from danidin.governance import HumanGates, Permissions, validate_transition
from danidin.orchestration import DetectiveFramework
from danidin.policy import Policy, PolicyError
from danidin.storage import Store, now, uid
from danidin.events import EventBus


class GovernanceV101Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=(), embedding_model="", max_attempts=2)
        self.store = Store(self.settings)
        self.policy = Policy(self.store, self.settings)
        self.permissions = Permissions(self.store)
        self.gates = HumanGates(self.store)
        self.framework = DetectiveFramework(self.store, self.policy, self.permissions)
        self.source_id = uid()
        self.store.execute("INSERT INTO sources(id,url,domain,allowed,license,terms_checked_at,refresh_interval) VALUES(?,?,?,?,?,?,?)", (self.source_id, "fixture://test.txt", "fixture", 1, "CC0", now(), 0))
        self.mission_id = uid()
        self.store.execute("INSERT INTO missions(id,title,outcome,status,priority,source_ids_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)", (self.mission_id, "Test mission", "Verify durable behavior", "READY", 50, json.dumps([self.source_id]), now(), now()))

    def job(self, detective=None, status="PENDING", attempts=0):
        identity = uid()
        self.store.execute("INSERT INTO jobs(id,mission_id,source_id,scout,status,attempts,max_attempts,available_at,created_at) VALUES(?,?,?,?,?,?,?,?,?)", (identity, self.mission_id, self.source_id, "test-" + identity, status, attempts, 2, 0, now()))
        if detective:
            self.framework.bind_job(identity, detective["id"])
        return identity

    def test_tool_invocation_requires_both_permission_and_scoped_signed_lease(self):
        actor = self.framework.spawn("Reader", self.mission_id)
        lease = self.policy.grant(actor["principal"], ["source.fetch"], {"source_ids": [self.source_id]})
        observed = []
        with self.assertRaises(PolicyError):
            self.framework.invoke(lease["id"], actor["principal"], "source.fetch", self.source_id, lambda: observed.append("ran"))
        self.assertEqual(observed, [])
        self.permissions.grant(actor["principal"], "source.fetch", self.source_id, reason="Owner authorized this source")
        result = self.framework.invoke(lease["id"], actor["principal"], "source.fetch", self.source_id, lambda: observed.append("ran") or "real result")
        self.assertEqual(result, "real result")
        self.assertEqual(observed, ["ran"])
        with self.assertRaises(PolicyError):
            self.framework.invoke(lease["id"], actor["principal"], "source.fetch", "other-source", lambda: observed.append("wrong"))
        self.assertEqual(observed, ["ran"])

    def test_deny_overrides_allow_and_context_cannot_forge_the_resource(self):
        self.permissions.grant("worker:test", "source.fetch", "*", scope={"source_ids": ["good", "bad"]})
        deny = self.permissions.grant("worker:test", "source.fetch", "*", scope={"source_ids": ["bad"]}, effect="DENY", reason="Blocked source")
        self.permissions.check("worker:test", "source.fetch", "good")
        with self.assertRaises(PolicyError):
            self.permissions.check("worker:test", "source.fetch", "bad", {"source_ids": ["good"]})
        self.permissions.revoke(deny["id"])
        self.permissions.check("worker:test", "source.fetch", "bad")
        with self.assertRaises(PolicyError):
            self.permissions.check("worker:test", "source.fetch", "missing")

    def test_permission_expiry_and_revocation_survive_restart(self):
        expiry = now() + 100
        grant = self.permissions.grant("worker:test", "source.fetch", "s", expires_at=expiry)
        with patch("danidin.governance.now", return_value=expiry + 1):
            with self.assertRaises(PolicyError):
                self.permissions.check("worker:test", "source.fetch", "s")
        self.permissions.revoke(grant["id"])
        restarted = Permissions(Store(self.settings))
        with self.assertRaises(PolicyError):
            restarted.check("worker:test", "source.fetch", "s")
        for invalid in (float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                restarted.grant("worker:test", "source.fetch", "s", expires_at=invalid)

    def test_human_gate_blocks_and_owner_decision_resumes_without_sensitive_authority(self):
        gate = self.gates.request("password", self.mission_id, context={"password": "do-not-persist", "site": "research"})
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (self.mission_id,))["status"], "WAITING_HUMAN")
        self.assertNotIn("do-not-persist", gate["context_json"])
        linked = self.store.one("SELECT * FROM approvals WHERE id=?", (gate["approval_id"],))
        self.assertNotIn("do-not-persist", linked["preview_json"])
        with self.assertRaises(PolicyError):
            self.gates.decide(gate["id"], True, owner="worker:test")
        resumed = self.gates.decide(gate["id"], True, owner="master", resolution={"completed_manually": True})
        self.assertTrue(resumed["resumed"])
        self.assertFalse(resumed["automated_sensitive_execution"])
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (self.mission_id,))["status"], "READY")
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM permissions")["n"], 0)
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM leases")["n"], 0)
        self.assertTrue(self.store.verify_events()["ok"])

    def test_multiple_gates_and_cancellation_cannot_accidentally_resume_work(self):
        first = self.gates.request("payment", self.mission_id)
        second = self.gates.request("publication", self.mission_id)
        self.gates.decide(first["id"], False, owner="master")
        result = self.gates.decide(second["id"], True, owner="master")
        self.assertFalse(result["resumed"])
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (self.mission_id,))["status"], "BLOCKED")
        self.store.execute("UPDATE missions SET status='READY' WHERE id=?", (self.mission_id,))
        cancelled = self.gates.request("owner_review", self.mission_id)
        self.store.execute("UPDATE missions SET status='CANCELLED' WHERE id=?", (self.mission_id,))
        self.assertFalse(self.gates.decide(cancelled["id"], True, owner="master")["resumed"])
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (self.mission_id,))["status"], "CANCELLED")

    def test_expired_gate_never_resumes_a_mission(self):
        gate = self.gates.request("owner_review", self.mission_id)
        self.store.execute("UPDATE human_gates SET expires_at=0 WHERE id=?", (gate["id"],))
        result = self.gates.decide(gate["id"], True, owner="master")
        self.assertEqual(result["status"], "EXPIRED")
        self.assertFalse(result["resumed"])

    def test_central_state_machines_reject_terminal_and_skipped_transitions(self):
        for domain, old, new in (("jobs", "RUNNING", "DONE"), ("approvals", "PENDING", "APPROVED"), ("leases", "ACTIVE", "REVOKED"), ("provider_health", "UP", "DOWN"), ("commitments", "OPEN", "ACTIVE")):
            self.assertEqual(validate_transition(domain, old, new), new)
        for domain, old, new in (("jobs", "PENDING", "DONE"), ("approvals", "PENDING", "EXECUTED"), ("leases", "REVOKED", "ACTIVE"), ("commitments", "FULFILLED", "ACTIVE"), ("provider_health", "INVENTED", "UP")):
            with self.subTest(domain=domain):
                with self.assertRaises(ValueError):
                    validate_transition(domain, old, new)

    def test_delegation_cannot_widen_authority_and_parent_cancellation_revokes_children(self):
        parent = self.framework.spawn("Master detective", self.mission_id, max_children=2)
        permission = self.permissions.grant(parent["principal"], "source.fetch", self.source_id)
        lease = self.policy.grant(parent["principal"], ["source.fetch"], {"source_ids": [self.source_id]})
        with self.assertRaises(PolicyError):
            self.framework.delegate(parent["id"], "Unauthorized child", capabilities=["source.fetch"], scope={"source_ids": ["elsewhere"]}, parent_lease_id=lease["id"])
        child = self.framework.delegate(parent["id"], "Scoped child", capabilities=["source.fetch"], scope={"source_ids": [self.source_id]}, parent_lease_id=lease["id"])
        self.permissions.check_tool(self.policy, child["lease"]["id"], child["principal"], "source.fetch", self.source_id)
        job = self.job(child)
        self.framework.cancel(parent["id"])
        self.assertEqual(self.framework.detail(child["id"])["status"], "CANCELLED")
        self.assertEqual(self.store.one("SELECT status FROM jobs WHERE id=?", (job,))["status"], "CANCELLED")
        with self.assertRaises(PolicyError):
            self.policy.check(child["lease"]["id"], child["principal"], "source.fetch", self.source_id)

    def test_dependencies_prevent_early_claim_and_cycles_are_rejected(self):
        detective = self.framework.spawn("Worker", self.mission_id, max_concurrency=2)
        before, after = self.job(detective), self.job(detective)
        self.framework.add_dependency(after, before)
        self.assertFalse(self.framework.eligible(after))
        with self.assertRaises(ValueError):
            self.framework.add_dependency(before, after)
        worker = self.framework.register_worker(detective["id"], max_concurrency=2)
        self.assertEqual(self.framework.claim(worker["id"])["id"], before)
        self.assertIsNone(self.framework.claim(worker["id"]))
        self.store.execute("UPDATE jobs SET status='DONE' WHERE id=?", (before,))
        self.assertEqual(self.framework.claim(worker["id"])["id"], after)

    def test_dependency_cannot_cross_mission_boundary(self):
        other_mission = uid()
        self.store.execute(
            "INSERT INTO missions(id,title,outcome,status,priority,source_ids_json,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
            (other_mission, "Other mission", "Independent work", "READY", 50, json.dumps([self.source_id]), now(), now()),
        )
        first = self.job()
        other_job = uid()
        self.store.execute(
            "INSERT INTO jobs(id,mission_id,source_id,scout,status,attempts,max_attempts,available_at,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (other_job, other_mission, self.source_id, "other-" + other_job, "PENDING", 0, 2, 0, now()),
        )
        with self.assertRaisesRegex(ValueError, "same mission"):
            self.framework.add_dependency(first, other_job)

    def test_resume_contract_reports_where_saved_and_next_action(self):
        detective = self.framework.spawn("Resume worker", self.mission_id)
        job = self.job(detective)
        self.framework.checkpoint(job, "cursor", {"page": 4, "item": "alpha"})
        contract = self.framework.resume_contract(job)
        self.assertEqual(contract["job_id"], job)
        self.assertEqual(contract["mission_id"], self.mission_id)
        self.assertEqual(contract["where_i_was"], {"checkpoint_key": "cursor", "data": {"page": 4, "item": "alpha"}})
        self.assertEqual(contract["what_is_saved"]["cursor"], {"page": 4, "item": "alpha"})
        self.assertEqual(contract["next_action"], "Resume from checkpoint 'cursor' without restarting completed work")

    def test_watchdog_preserves_checkpoints_and_deadletters_exhausted_jobs(self):
        detective = self.framework.spawn("Resumable worker", self.mission_id)
        job = self.job(detective)
        worker = self.framework.register_worker(detective["id"], heartbeat_timeout=10)
        self.framework.checkpoint(job, "cursor", {"page": 4})
        self.framework.claim(worker["id"])
        self.framework.heartbeat(worker["id"], "BUSY")
        healthy = self.framework.watchdog()
        self.assertEqual(healthy["workers_down"], 0)
        self.assertEqual(healthy["jobs_recovered"], 0)
        self.assertEqual(self.store.one("SELECT status FROM jobs WHERE id=?", (job,))["status"], "RUNNING")
        self.store.execute("UPDATE workers SET last_heartbeat=0 WHERE id=?", (worker["id"],))
        recovered = self.framework.watchdog()
        self.assertEqual(recovered["jobs_recovered"], 1)
        self.assertEqual(self.store.one("SELECT status FROM jobs WHERE id=?", (job,))["status"], "RETRY")
        restarted = DetectiveFramework(Store(self.settings), self.policy, self.permissions)
        self.assertEqual(restarted.checkpoints(job), {"cursor": {"page": 4}})
        restarted.heartbeat(worker["id"])
        self.store.execute("UPDATE jobs SET available_at=0 WHERE id=?", (job,))
        restarted.claim(worker["id"])
        self.store.execute("UPDATE workers SET last_heartbeat=0 WHERE id=?", (worker["id"],))
        restarted.watchdog()
        failed = self.store.one("SELECT * FROM jobs WHERE id=?", (job,))
        self.assertEqual(failed["status"], "FAILED")
        self.assertEqual(failed["attempts"], 2)
        self.assertEqual(len(restarted.deadletters()), 1)
        self.assertEqual(json.loads(restarted.deadletters()[0]["checkpoint_json"]), {"cursor": {"page": 4}})

    def test_result_receipt_is_idempotent_and_done_requires_intact_evidence_and_checks(self):
        detective = self.framework.spawn("Verifier", self.mission_id)
        job = self.job(detective, status="RUNNING", attempts=1)
        raw = b"actual execution evidence"
        evidence = self.store.put_evidence(raw, "test.execution", job)
        result = {"ok": True, "acceptance_checks": [{"name": "readback_equals_actual", "passed": (self.settings.evidence_dir / evidence["path"]).read_bytes() == raw}]}
        first = self.framework.complete(job, "execution:once", result, evidence["id"])
        again = self.framework.complete(job, "execution:once", result, evidence["id"])
        self.assertEqual(first["id"], again["id"])
        self.assertTrue(again["reused"])
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM job_receipts")["n"], 1)
        self.assertTrue(self.framework.verify_receipt(first["id"])["ok"])
        with self.assertRaises(ValueError):
            self.framework.record_result(job, "execution:once", {"ok": False}, evidence["id"])
        another = self.job(detective, status="RUNNING", attempts=1)
        with self.assertRaises(ValueError):
            self.framework.complete(another, "missing-checks", {"ok": True}, evidence["id"])
        (self.settings.evidence_dir / evidence["path"]).write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            self.framework.complete(another, "corrupt-evidence", result, evidence["id"])
        self.assertEqual(self.store.one("SELECT status FROM jobs WHERE id=?", (another,))["status"], "RUNNING")
        self.assertFalse(self.framework.verify_receipt(first["id"])["ok"])

    def test_receipt_telemetry_mutation_is_detected_even_if_its_mutable_hash_is_recomputed(self):
        import hashlib
        from danidin.storage import canonical_json
        detective = self.framework.spawn("Audited verifier", self.mission_id)
        job = self.job(detective, status="RUNNING", attempts=1)
        evidence = self.store.put_evidence(b"actual evidence", "execution", job)
        original = {"ok": True, "acceptance_checks": [{"name": "actual_readback", "passed": (self.settings.evidence_dir / evidence["path"]).read_bytes() == b"actual evidence"}], "result": "observed"}
        receipt = self.framework.complete(job, "audit-bound", original, evidence["id"])
        changed = {**original, "result": "fabricated"}
        fingerprint = hashlib.sha256(canonical_json({"job_id": job, "result": changed, "evidence_sha256": evidence["sha256"]}).encode()).hexdigest()
        self.store.execute("UPDATE job_receipts SET result_json=?,fingerprint=? WHERE id=?", (canonical_json(changed), fingerprint, receipt["id"]))
        checked = self.framework.verify_receipt(receipt["id"])
        self.assertFalse(checked["ok"])
        self.assertTrue(self.store.verify_events()["ok"], "Original ledger remains intact and disproves mutable receipt")

    def test_concurrency_and_child_limits_are_enforced(self):
        detective = self.framework.spawn("Bounded", self.mission_id, max_concurrency=1, max_children=1)
        self.framework.spawn("Only child", self.mission_id, parent_id=detective["id"])
        with self.assertRaises(PolicyError):
            self.framework.spawn("Excess child", self.mission_id, parent_id=detective["id"])
        self.job(detective)
        self.job(detective)
        worker = self.framework.register_worker(detective["id"], max_concurrency=2)
        self.assertIsNotNone(self.framework.claim(worker["id"]))
        self.assertIsNone(self.framework.claim(worker["id"]))

    def test_renewal_rechecks_permissions_and_does_not_change_scope(self):
        actor = self.framework.spawn("Renewable reader", self.mission_id)
        permission = self.permissions.grant(actor["principal"], "source.fetch", self.source_id)
        lease = self.policy.grant(actor["principal"], ["source.fetch"], {"source_ids": [self.source_id]})
        renewed = self.framework.renew_lease(lease["id"], actor["principal"])
        self.assertNotEqual(renewed["id"], lease["id"])
        self.assertEqual(renewed["scope"], lease["scope"])
        with self.assertRaises(PolicyError):
            self.policy.check(lease["id"], actor["principal"], "source.fetch", self.source_id)
        self.permissions.revoke(permission["id"])
        with self.assertRaises(PolicyError):
            self.framework.renew_lease(renewed["id"], actor["principal"])

    def test_configured_secrets_are_absent_from_persisted_gates_checkpoints_and_failures(self):
        from danidin.secrets import SecretStore
        secrets = SecretStore(self.settings)
        secret = "arbitrary-owner-credential-without-a-known-prefix"
        secrets.set("TEST_CREDENTIAL", secret)
        self.store.redactor = secrets.redact
        detective = self.framework.spawn("Failing worker", self.mission_id)
        job = self.job(detective, status="RUNNING", attempts=1)
        self.framework.checkpoint(job, "actual_request", {"diagnostic": "configured value " + secret})
        gate = self.gates.request("owner_review", self.mission_id,
                                  context={"diagnostic": secret}, reason="review " + secret)
        self.framework.fail(job, "tool error contained " + secret, retryable=False)
        permission = self.permissions.grant("master", "source.fetch", self.source_id, reason=secret)
        persisted = [gate, permission, self.framework.checkpoints(job), self.framework.deadletters(),
                     self.store.one("SELECT last_error FROM jobs WHERE id=?", (job,)),
                     self.store.all("SELECT payload_json FROM events")]
        serialized = json.dumps(persisted)
        self.assertNotIn(secret, serialized)
        self.assertIn("[REDACTED]", serialized)
        self.assertEqual(self.store.one("SELECT status FROM jobs WHERE id=?", (job,))["status"], "FAILED")
        self.assertTrue(self.store.verify_events()["ok"])


class EventV101Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=(), embedding_model="")
        self.store = Store(self.settings)
        self.bus = EventBus(self.store)

    async def test_callback_failure_redacts_configured_secret_in_return_and_deadletter(self):
        from danidin.secrets import SecretStore
        secrets = SecretStore(self.settings)
        secret = "local-secret-without-a-provider-format"
        secrets.set("EVENT_TEST_KEY", secret)
        self.store.redactor = secrets.redact
        event = self.bus.publish("secret.failure", {"diagnostic": secret}, max_attempts=1)
        self.bus.register("safe-errors", ["secret.failure"])

        def fails(_):
            raise RuntimeError("real callback error " + secret)

        result = await self.bus.dispatch("safe-errors", fails)
        self.assertTrue(result["failed"])
        persisted = [result, self.bus.status("safe-errors"), self.bus.dead_letters("safe-errors"),
                     self.store.one("SELECT payload_json FROM events WHERE id=?", (event["id"],))]
        serialized = json.dumps(persisted)
        self.assertNotIn(secret, serialized)
        self.assertIn("[REDACTED]", serialized)
        self.assertTrue(self.store.verify_events()["ok"])

    async def test_topics_causation_and_sequences_preserve_legacy_audit_integrity(self):
        first = self.bus.publish("job.created", {"job": "a"}, topic="missions", correlation_id="project-a")
        second = self.bus.publish("job.ready", {"job": "a"}, topic="detectives", correlation_id="project-a", causation_id=first["id"])
        self.bus.register("observer", ["job.created", "job.ready"])
        events = self.bus.poll("observer")
        self.assertEqual([event["sequence"] for event in events], [first["id"], second["id"]])
        self.assertEqual(events[1]["topic"], "detectives")
        self.assertEqual(events[1]["causation_id"], first["id"])
        self.assertEqual(events[1]["correlation_id"], "project-a")
        self.assertTrue(self.store.verify_events()["ok"])
        before = self.store.one("SELECT COUNT(*) AS n FROM events")["n"]
        with self.assertRaises(ValueError):
            self.bus.publish("bad", {}, causation_id=second["id"] + 1000)
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM events")["n"], before)

    async def test_backoff_and_deadletter_are_durable_and_consumer_specific(self):
        event = self.bus.publish("failure.test", {"n": 1}, max_attempts=2)
        self.bus.register("failing", ["failure.test"])
        self.bus.register("healthy", ["failure.test"])
        called = []

        def fails(record):
            called.append(record["id"])
            raise RuntimeError("actual handler failure")

        initial = await self.bus.dispatch("failing", fails, retry_delay=10)
        self.assertTrue(initial["failed"])
        delayed = await self.bus.dispatch("failing", fails, retry_delay=10)
        self.assertTrue(delayed["waiting_retry"])
        self.assertEqual(len(called), 1)
        self.store.execute("UPDATE event_attempts SET next_attempt_at=0 WHERE consumer='failing'")
        restarted = EventBus(Store(self.settings))
        again = await restarted.dispatch("failing", fails, retry_delay=10)
        self.assertTrue(again["failed"])
        letters = restarted.dead_letters("failing")
        self.assertEqual(len(letters), 1)
        self.assertEqual(letters[0]["attempts"], 2)
        self.assertEqual(letters[0]["event_id"], event["id"])
        self.assertEqual(restarted.poll("failing"), [])
        self.assertEqual(restarted.poll("healthy")[0]["id"], event["id"])
        self.assertTrue(self.store.verify_events()["ok"])

    async def test_interrupted_handler_cannot_exceed_event_attempt_budget(self):
        event = self.bus.publish("interrupt.test", {}, max_attempts=1)
        self.bus.register("interrupted", ["interrupt.test"])
        entered = asyncio.Event()

        async def interrupted(_):
            entered.set()
            await asyncio.Event().wait()

        task = asyncio.create_task(self.bus.dispatch("interrupted", interrupted))
        await entered.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        executed = []
        restarted = EventBus(Store(self.settings))
        result = await restarted.dispatch("interrupted", lambda record: executed.append(record["id"]))
        self.assertTrue(result["failed"])
        self.assertEqual(executed, [])
        self.assertEqual(restarted.dead_letters("interrupted")[0]["attempts"], 1)

    async def test_async_tool_invocation_has_an_actual_deadline(self):
        policy = Policy(self.store, self.settings)
        permissions = Permissions(self.store)
        framework = DetectiveFramework(self.store, policy, permissions)
        actor = framework.spawn("Timed async worker")
        permissions.grant(actor["principal"], "source.fetch", "s")
        lease = policy.grant(actor["principal"], ["source.fetch"], {"source_ids": ["s"]})
        self.settings.job_timeout = 0.02
        entered = []

        async def blocked():
            entered.append(True)
            await asyncio.Event().wait()

        with self.assertRaises(TimeoutError):
            await framework.invoke_async(lease["id"], actor["principal"], "source.fetch", "s", blocked)
        self.assertEqual(entered, [True])
        self.assertEqual(self.store.one("SELECT COUNT(*) AS n FROM events WHERE type='TOOL_INVOCATION_COMPLETED'")["n"], 0)


if __name__ == "__main__":
    unittest.main()
