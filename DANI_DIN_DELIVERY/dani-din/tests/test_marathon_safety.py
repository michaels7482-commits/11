"""Real local file operations and evidence gates; no external AI/device claims."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from danidin.config import Settings
from danidin.storage import Store


class ModuleContractTests(unittest.TestCase):
    def test_required_safety_adapters_exist(self):
        for name in ("fallback_router", "security_company", "external_ai", "project_adapters"):
            self.assertIsNotNone(importlib.util.find_spec("danidin." + name), name)


class FallbackTests(unittest.TestCase):
    def setUp(self):
        module = importlib.import_module("danidin.fallback_router")
        self.Route, self.Router, self.NoSafeRoute = module.Route, module.FallbackRouter, module.NoSafeRoute

    def test_default_chooses_only_authorized_available_free_safe_routes(self):
        routes = [self.Route("paid", True, True, cost=0.01, rank=0),
                  self.Route("denied", False, True, rank=0),
                  self.Route("offline", True, False, rank=0),
                  self.Route("destructive", True, True, destructive=True, rank=0),
                  self.Route("local", True, True)]
        self.assertEqual(self.Router().choose(routes).name, "local")

    def test_nonfinite_negative_bool_cost_and_nonbool_authority_rejected(self):
        for bad in (-1, float("nan"), float("inf"), True):
            with self.subTest(cost=bad), self.assertRaises(ValueError):
                self.Router().choose([self.Route("bad", True, True, cost=bad)])
        for keyword in ("authorized", "available", "destructive"):
            values = dict(name="bad", authorized=True, available=True)
            values[keyword] = "yes"
            with self.subTest(flag=keyword), self.assertRaises(ValueError):
                self.Router().choose([self.Route(**values)])
        with self.assertRaises(ValueError):
            self.Router().choose([self.Route("good", True, True)], max_cost=float("inf"))

    def test_failed_local_operation_falls_back_to_actual_local_read(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "report.txt"
            path.write_text("measured result", encoding="utf8")
            attempted = []
            def operation(route):
                attempted.append(route.name)
                return (Path(root) / "missing.txt" if route.name == "broken" else path).read_text()
            router = self.Router(max_attempts=2, failure_threshold=1)
            result = router.execute([self.Route("broken", True, True, rank=1), self.Route("native", True, True, rank=2)], operation)
            self.assertEqual(result["value"], "measured result")
            self.assertEqual(attempted, ["broken", "native"])
            self.assertEqual(router.choose([self.Route("broken", True, True), self.Route("native", True, True)]).name, "native")
            self.assertEqual(result["attempts"], 2)

    def test_attempts_and_route_failure_state_are_bounded(self):
        router = self.Router(max_attempts=1, failure_threshold=2, max_routes=2)
        for _ in range(5):
            result = router.record_failure(self.Route("one", True, True), "failure")
        self.assertEqual(result["failures"], 2)
        self.assertEqual(result["circuit"], "OPEN")
        router.record_failure(self.Route("two", True, True), "failure")
        with self.assertRaises(ValueError):
            router.record_failure(self.Route("three", True, True), "failure")
        calls = []
        def failure(route):
            calls.append(route.name)
            raise OSError("actual local operation failure")
        with self.assertRaises(self.NoSafeRoute):
            self.Router(max_attempts=1).execute([self.Route("first", True, True), self.Route("second", True, True)], failure)
        self.assertEqual(len(calls), 1)

    def test_paid_callback_is_never_called_by_default(self):
        called = []
        with self.assertRaises(self.NoSafeRoute):
            self.Router().execute([self.Route("paid", True, True, cost=1)], lambda route: called.append(route))
        self.assertEqual(called, [])

    def test_explicit_reset_requires_valid_route_and_reopens_only_that_route(self):
        router = self.Router(failure_threshold=1)
        first, second = self.Route("first", True, True), self.Route("second", True, True)
        router.record_failure(first, "down")
        router.record_failure(second, "down")
        router.reset(first)
        self.assertEqual(router.choose([first, second]).name, "first")
        with self.assertRaises(self.NoSafeRoute):
            router.choose([second])


class EvidenceCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = Store(Settings(self.root / "data", models=(), embedding_model=""))


class SecurityTests(EvidenceCase):
    def setUp(self):
        super().setUp()
        module = importlib.import_module("danidin.security_company")
        self.Classifier, self.Finding, self.Disposition, self.Inventory = module.SecurityClassifier, module.SoftwareFinding, module.SecurityDisposition, module.BrowserInventory

    def test_unknown_behavior_or_provenance_is_review_even_without_scripts(self):
        finding = self.Finding("fixture", "extension", "sample", "1", "unknown")
        classifier = self.Classifier()
        self.assertEqual(classifier.classify(finding, provenance_ok=True, behavior_known=False, needed=False), self.Disposition.REVIEW)
        self.assertEqual(classifier.classify(finding, provenance_ok=False, behavior_known=True, needed=True), self.Disposition.REVIEW)

    def test_missing_source_cannot_be_promoted_by_provenance_boolean(self):
        for source in ("", "unknown", "UNVERIFIED_MANIFEST_OR_SCRIPT", " \tunknown\n", "  UNVERIFIED_MANIFEST_OR_SCRIPT  "):
            finding = self.Finding("fixture", "extension", "sample", "1", source)
            self.assertEqual(self.Classifier().classify(finding, provenance_ok=True, behavior_known=True, needed=True), self.Disposition.REVIEW)

    def test_incident_requires_existing_intact_evidence(self):
        for evidence in ([], ["invented-id"]):
            with self.assertRaises(RuntimeError):
                self.Classifier.incident_claim(evidence=evidence, claim="MALWARE", store=self.store)
        evidence = self.store.put_evidence(b"observed bytes, not a malware verdict", "SECURITY_OBSERVATION", "incident")
        result = self.Classifier.incident_claim(evidence=[evidence["id"]], claim="MALWARE", store=self.store)
        self.assertEqual(result["status"], "EVIDENCE_RECORDED")
        (self.store.settings.evidence_dir / evidence["path"]).write_bytes(b"altered")
        with self.assertRaises(RuntimeError):
            self.Classifier.incident_claim(evidence=[evidence["id"]], claim="MALWARE", store=self.store)

    def test_authorized_inventory_reads_extension_and_userscript_without_changes(self):
        profile = self.root / "browser" / "isolated"
        extension = profile / "Extensions" / "abc" / "1"
        extension.mkdir(parents=True)
        manifest = extension / "manifest.json"
        manifest.write_text(json.dumps({"name":"Unverified add-on", "version":"1", "permissions":["tabs"], "content_scripts":[{"js":["content.js"]}]}))
        scripts = profile / "Userscripts"
        scripts.mkdir()
        script = scripts / "sample.user.js"
        script.write_text("// ==UserScript==\n// @name Sample\n// ==/UserScript==\n", encoding="utf8")
        before = {file.relative_to(profile).as_posix(): file.read_bytes() for file in (manifest, script)}
        result = self.Inventory(self.root / "browser", "isolated", authorized=True, store=self.store).scan()
        self.assertEqual(len(result["findings"]), 2)
        self.assertTrue(all(item["disposition"] == "REVIEW" and item["protected_original"] for item in result["findings"]))
        self.assertEqual(result["mode"], "READ_ONLY")
        self.assertEqual(result["receipt"]["status"], "COMPLETED")
        after = {file.relative_to(profile).as_posix(): file.read_bytes() for file in (manifest, script)}
        self.assertEqual(before, after)
        self.assertEqual(self.store.one("SELECT count(*) n FROM security_inventory_findings")["n"], 2)

    def test_inventory_denies_missing_authority_traversal_and_symlink_escape(self):
        (self.root / "browser" / "isolated").mkdir(parents=True)
        for profile, authorized in (("isolated", False), ("../data", True)):
            with self.assertRaises(ValueError):
                self.Inventory(self.root / "browser", profile, authorized=authorized).scan()
        (self.root / "browser" / "linked").symlink_to(self.root / "data", target_is_directory=True)
        with self.assertRaises(ValueError):
            self.Inventory(self.root / "browser", "linked", authorized=True).scan()

    def test_inventory_bounds_files_and_byte_reads(self):
        directory = self.root / "browser" / "isolated" / "Userscripts"
        directory.mkdir(parents=True)
        for name in ("a.user.js", "b.user.js"):
            (directory / name).write_text("x" * 20)
        result = self.Inventory(self.root / "browser", "isolated", authorized=True, max_files=1, max_bytes=10).scan()
        self.assertFalse(result["complete"])
        self.assertLessEqual(result["bytes_read"], 10)
        self.assertTrue(result["warnings"])

    def test_empty_userscript_is_observed_without_claiming_it_is_safe(self):
        directory = self.root / "browser" / "isolated" / "Userscripts"
        directory.mkdir(parents=True)
        (directory / "blank.user.js").write_bytes(b"")
        result = self.Inventory(self.root / "browser", "isolated", authorized=True).scan()
        self.assertEqual(len(result["findings"]), 1)
        self.assertEqual(result["findings"][0]["disposition"], "REVIEW")


class ExternalArtifactTests(EvidenceCase):
    def setUp(self):
        super().setUp()
        module = importlib.import_module("danidin.external_ai")
        self.Contract, self.Receipt, self.executed = module.AIWorkerContract, module.AIArtifactReceipt, module.council_executed
        (self.root / "outbox").mkdir()
        self.file = self.root / "outbox" / "review.md"
        self.file.write_bytes(b"Human supplied review artifact; no API model call claimed.")
        self.contract = self.Contract("local-reviewer", "v101.0.7", "task-1", "review.md", "outbox", "reviews")
        self.receipt = self.Receipt("local-reviewer", "task-1", "outbox/review.md", hashlib.sha256(self.file.read_bytes()).hexdigest(), "2026-10-06T12:00:00+00:00", root_revision="v101.0.7")

    def check(self, receipts=None, workers=None, **kwargs):
        return self.executed([self.receipt] if receipts is None else receipts, {"local-reviewer"} if workers is None else workers,
                             contracts=[self.contract], workspace=self.root, root_revision="v101.0.7", task_id="task-1", **kwargs)

    def test_empty_workers_and_unbound_hashes_cannot_claim_executed(self):
        self.assertFalse(self.check(workers=set()))
        self.assertFalse(self.executed([self.receipt], {"local-reviewer"}))
        bad = self.Receipt("local-reviewer", "task-1", "outbox/review.md", "z" * 64, self.receipt.produced_at, root_revision="v101.0.7")
        self.assertFalse(self.check(receipts=[bad]))

    def test_matching_bytes_bound_task_root_worker_and_path_verify(self):
        self.assertTrue(self.check())
        validated = self.receipt.validate(contract=self.contract, workspace=self.root)
        self.assertEqual(validated["size_bytes"], self.file.stat().st_size)
        receipt = self.receipt.record(self.store, self.contract, self.root)
        self.assertEqual(receipt["status"], "VERIFIED")
        self.assertIn("does not prove", receipt["payload"]["claim_scope"])

    def test_artifact_alteration_or_missing_file_invalidates_execution(self):
        self.assertTrue(self.check())
        self.file.write_bytes(b"tampered")
        self.assertFalse(self.check())
        self.file.unlink()
        self.assertFalse(self.check())

    def test_wrong_task_root_or_worker_cannot_satisfy_council(self):
        for field, value in (("task_id", "task-other"), ("root_revision", "stale-root"), ("worker_id", "other")):
            values = dict(vars(self.receipt))
            values[field] = value
            self.assertFalse(self.check(receipts=[self.Receipt(**values)]))

    def test_contract_rejects_absolute_traversal_and_symlink_paths(self):
        for outbox, output in (("../outbox", "review.md"), ("/tmp", "review.md"), ("outbox", "../review.md"), ("outbox", "C:\\review.md")):
            with self.subTest(outbox=outbox, output=output), self.assertRaises(ValueError):
                self.Contract("reviewer", "root", "task", output, outbox, "reviews").validate()
        outside = self.root / "elsewhere"
        outside.mkdir()
        (outside / "review.md").write_bytes(self.file.read_bytes())
        self.file.unlink()
        self.file.symlink_to(outside / "review.md")
        self.assertFalse(self.check())

    def test_artifact_reader_rejects_fifo_without_waiting_for_a_writer(self):
        import os
        self.file.unlink()
        os.mkfifo(self.file)
        self.assertFalse(self.check())

    def test_distinct_workers_cannot_reuse_one_artifact_path(self):
        second_contract = self.Contract("second-reviewer", "v101.0.7", "task-1", "review.md", "outbox", "reviews")
        values = dict(vars(self.receipt), worker_id="second-reviewer")
        second_receipt = self.Receipt(**values)
        self.assertFalse(self.executed([self.receipt, second_receipt], {"local-reviewer", "second-reviewer"},
                                       contracts=[self.contract, second_contract], workspace=self.root,
                                       root_revision="v101.0.7", task_id="task-1"))


class ProjectAdapterTests(EvidenceCase):
    def setUp(self):
        super().setUp()
        self.Gate = importlib.import_module("danidin.project_adapters").ProjectAdapterGate
        from danidin.manager import DaniDinManager
        DaniDinManager(self.store)
        self.store.execute("INSERT INTO projects(id,title,owner,current_goal,phase,next_safe_action,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
                           ("project-1", "Ramzor Bulance", "owner", "original backgrounds", "BUILD", "verify", 1, 1))
        self.truth = self.store.put_evidence(b"Project source record", "PROJECT_SOURCE", "project-1")
        self.asset = self.root / "source.png"
        self.asset.write_bytes(b"owner-original-source-bytes")
        self.source = self.store.put_evidence(self.asset.read_bytes(), "OWNER_ORIGINAL", "project-1",
                                              {"origin":"owner_original", "source_identity":"owner-photo-01"}, suffix=".png")
        self.gate = self.Gate(self.store)
        self.gate.register_project("project-1", ["evidence:" + self.truth["id"]], adapter="ramzor")

    def register(self, **extra):
        options = dict(origin="owner_original", source_identity="owner-photo-01", provenance_evidence_id=self.source["id"],
                       sha256=hashlib.sha256(self.asset.read_bytes()).hexdigest(), role="background", canonical=True)
        options.update(extra)
        artifact_ref = options.pop("artifact_ref", "source.png")
        return self.gate.register_asset("project-1", root=self.root, artifact_ref=artifact_ref, **options)

    def test_verified_owner_original_bytes_pass_asset_gate_but_product_checks_stay_pending(self):
        self.register()
        result = self.gate.gate("project-1")
        self.assertEqual(result["asset_gate"], "PASS")
        self.assertEqual(result["status"], "PENDING")
        self.assertEqual(result["product_ui_gate"], "PENDING")
        self.assertEqual(result["device_gate"], "PENDING")
        self.assertEqual(result["receipt"]["status"], "PENDING")

    def test_ai_stock_and_unverified_original_rejected_as_canonical_backgrounds(self):
        for origin in ("ai", "stock", "unknown"):
            asset = self.register(origin=origin)
            result = self.gate.gate("project-1")
            self.assertEqual(result["asset_gate"], "BLOCKED")
            self.assertFalse(next(check for check in result["asset_checks"] if check["asset_id"] == asset["id"])["passed"])
        self.register(provenance_evidence_id=None)
        self.assertEqual(self.gate.gate("project-1")["asset_gate"], "BLOCKED")

    def test_tombstoned_asset_never_canonical_and_original_file_is_preserved(self):
        asset = self.register()
        original = self.asset.read_bytes()
        self.gate.tombstone(asset["id"], reason="owner replaced background")
        self.assertEqual(self.gate.gate("project-1")["asset_gate"], "BLOCKED")
        self.assertEqual(self.asset.read_bytes(), original)

    def test_valid_replacement_supersedes_tombstoned_nonoriginal_without_deleting_it(self):
        original = self.asset.read_bytes()
        superseded = self.register(origin="ai")
        self.gate.tombstone(superseded["id"], reason="owner replaced canonical input")
        replacement = self.root / "replacement.png"
        replacement.write_bytes(b"different owner original source")
        source = self.store.put_evidence(replacement.read_bytes(), "OWNER_ORIGINAL", "project-1",
                                         {"origin":"owner_original", "source_identity":"owner-photo-02"}, suffix=".png")
        self.register(artifact_ref="replacement.png", sha256=source["sha256"], source_identity="owner-photo-02", provenance_evidence_id=source["id"])
        result = self.gate.gate("project-1")
        self.assertEqual(result["asset_gate"], "PASS")
        self.assertEqual(result["superseded_assets"], [superseded["id"]])
        self.assertEqual(self.asset.read_bytes(), original)

    def test_tombstoned_bytes_cannot_be_registered_again_under_same_or_renamed_path(self):
        original = self.register()
        self.gate.tombstone(original["id"], reason="rejected original content")
        self.assertEqual(self.gate.gate("project-1")["asset_gate"], "BLOCKED")
        with self.assertRaisesRegex(ValueError, "TOMBSTONED"):
            self.register()
        renamed = self.root / "renamed.png"
        renamed.write_bytes(self.asset.read_bytes())
        with self.assertRaisesRegex(ValueError, "TOMBSTONED"):
            self.register(artifact_ref="renamed.png", source_identity="alternate-source-label")
        self.assertEqual(self.asset.read_bytes(), renamed.read_bytes())

    def test_tombstoned_source_identity_cannot_be_reused_for_different_bytes(self):
        original = self.register()
        self.gate.tombstone(original["id"], reason="rejected source identity")
        replacement = self.root / "replacement.png"
        replacement.write_bytes(b"different bytes under the rejected source identity")
        source = self.store.put_evidence(replacement.read_bytes(), "OWNER_ORIGINAL", "project-1",
                                         {"origin":"owner_original", "source_identity":"owner-photo-01"})
        with self.assertRaisesRegex(ValueError, "TOMBSTONED"):
            self.register(artifact_ref="replacement.png", sha256=source["sha256"], provenance_evidence_id=source["id"], source_identity=" \towner-photo-01\n")

    def test_tombstone_blocks_already_registered_aliases_with_same_bytes(self):
        original = self.register()
        renamed = self.root / "existing-alias.png"
        renamed.write_bytes(self.asset.read_bytes())
        alias = self.register(artifact_ref="existing-alias.png")
        self.assertEqual(self.gate.gate("project-1")["asset_gate"], "PASS")
        self.gate.tombstone(original["id"], reason="rejected content must stay rejected")
        result = self.gate.gate("project-1")
        self.assertEqual(result["asset_gate"], "BLOCKED")
        alias_check = next(check for check in result["asset_checks"] if check["asset_id"] == alias["id"])
        self.assertIn("TOMBSTONED_CONTENT_OR_SOURCE", alias_check["reasons"])

    def test_tombstone_scope_is_project_local(self):
        original = self.register()
        self.gate.tombstone(original["id"], reason="rejected only for project one")
        self.store.execute("INSERT INTO projects(id,title,owner,current_goal,phase,next_safe_action,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
                           ("project-2", "Independent authorized project", "owner", "original backgrounds", "BUILD", "verify", 1, 1))
        self.gate.register_project("project-2", ["evidence:" + self.truth["id"]], adapter="ramzor")
        self.gate.register_asset("project-2", root=self.root, artifact_ref="source.png", sha256=self.source["sha256"],
                                 origin="owner_original", source_identity="owner-photo-01", provenance_evidence_id=self.source["id"])
        self.assertEqual(self.gate.gate("project-2")["asset_gate"], "PASS")
        self.assertEqual(self.gate.gate("project-1")["asset_gate"], "BLOCKED")

    def test_tombstone_content_record_is_immutable_and_survives_asset_state_forgery(self):
        import sqlite3
        original = self.register()
        self.gate.tombstone(original["id"], reason="irreversible content supersession")
        self.assertIsNotNone(self.store.one("SELECT name FROM sqlite_master WHERE type='table' AND name='project_adapter_tombstones'"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.execute("UPDATE project_adapter_tombstones SET source_identity='forged' WHERE asset_id=?", (original["id"],))
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.execute("DELETE FROM project_adapter_tombstones WHERE asset_id=?", (original["id"],))
        self.store.execute("UPDATE project_adapter_assets SET state='ACTIVE' WHERE id=?", (original["id"],))
        self.assertEqual(self.gate.gate("project-1")["asset_gate"], "BLOCKED")

    def test_asset_truth_or_source_identity_tampering_blocks_gate(self):
        asset = self.register()
        self.asset.write_bytes(b"changed")
        self.assertEqual(self.gate.gate("project-1")["asset_gate"], "BLOCKED")
        self.asset.write_bytes(b"owner-original-source-bytes")
        self.store.execute("UPDATE project_adapter_assets SET source_identity='forged' WHERE id=?", (asset["id"],))
        self.assertEqual(self.gate.gate("project-1")["asset_gate"], "BLOCKED")
        (self.store.settings.evidence_dir / self.truth["path"]).write_bytes(b"altered truth")
        self.assertFalse(self.gate.gate("project-1")["truth_refs_verified"])

    def test_malformed_provenance_metadata_fails_closed_without_claiming_original(self):
        bad_source = self.store.put_evidence(self.asset.read_bytes(), "OWNER_ORIGINAL", "project-1", ["not a source identity mapping"])
        self.register(provenance_evidence_id=bad_source["id"])
        try:
            result = self.gate.gate("project-1")
        except AttributeError:
            self.fail("Nonmapping provenance metadata must block the gate rather than raise an unhandled error")
        self.assertEqual(result["asset_gate"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
