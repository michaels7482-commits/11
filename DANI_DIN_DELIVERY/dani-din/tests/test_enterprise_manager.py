"""Company roles reuse real missions and cannot manufacture authority or proof."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from danidin.config import Settings
from danidin.engine import Engine
from danidin.policy import PolicyError
from danidin.storage import Store


class EnterpriseManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = Settings(data_dir=Path(self.temp.name), models=(), embedding_model="")
        self.engine = Engine(settings=self.settings)
        self.store = self.engine.store
        (self.settings.fixtures_dir / "report.txt").write_text("Recorded company research and measurements.")
        self.source = self.engine.create_source("fixture://report.txt", license="CC0")
        self.project = self.engine.hila.create_project("Company", "Prepare verified research")

    def manager(self, engine=None):
        from danidin.enterprise import EnterpriseManager
        return EnterpriseManager(engine or self.engine)

    def dispatch(self, manager=None, key="quarter-review", **kwargs):
        return (manager or self.manager()).dispatch(
            "Quarter review", "Collect evidence for the board", [self.source["id"]],
            "board", project_id=self.project["id"], idempotency_key=key, **kwargs)

    def evidence(self, assignment):
        return self.store.put_evidence(b"Observed local finding", "test.enterprise", assignment["mission_id"])

    def test_department_catalog_has_named_configured_roles_under_one_manager(self):
        rows = self.manager().departments()
        self.assertEqual({row["id"] for row in rows}, {
            "operations", "finance", "legal", "security", "engineering", "qa", "research",
            "customers", "people", "marketing", "data", "board"})
        self.assertEqual(len({row["manager_name"] for row in rows}), len(rows))
        for row in rows:
            self.assertEqual(row["canonical_manager"], "Dani-Din")
            self.assertEqual(row["execution_kind"], "CONFIGURED_ROLE")
            self.assertTrue(row["name_he"])
            self.assertTrue(row["capabilities"])
        rendered = json.dumps(rows, ensure_ascii=False)
        self.assertNotIn("HILA", rendered)
        self.assertNotIn("הילה", rendered)

    def test_dispatch_persists_existing_mission_jobs_role_and_project_continuity(self):
        assignment = self.dispatch()
        mission = self.store.one("SELECT * FROM missions WHERE id=?", (assignment["mission_id"],))
        jobs = self.store.all("SELECT * FROM jobs WHERE mission_id=?", (mission["id"],))
        self.assertEqual(len(jobs), 3)
        self.assertEqual(assignment["status"], "ASSIGNED")
        self.assertEqual(assignment["project_id"], self.project["id"])
        self.assertEqual(assignment["role_id"], "department:board")
        detective = self.engine.detectives.detail(assignment["detective_id"])
        self.assertEqual(detective["mission_id"], mission["id"])
        self.assertEqual(detective["parent_id"], "mission:" + mission["id"])
        self.assertIn(mission["id"], self.engine.hila.state(self.project["id"])["open_queue"])
        self.assertTrue(self.store.verify_evidence()["ok"])
        self.assertTrue(self.store.verify_events()["ok"])

    def test_replay_and_sqlite_restart_preserve_one_assignment_and_mission(self):
        manager = self.manager()
        first = self.dispatch(manager)
        counters = {table: self.store.one("SELECT count(*) n FROM " + table)["n"]
                    for table in ("missions", "jobs", "detectives", "evidence", "events")}
        restarted = self.manager(Engine(Store(self.settings), self.settings))
        replay = self.dispatch(restarted)
        self.assertEqual(first["id"], replay["id"])
        self.assertEqual(first["mission_id"], replay["mission_id"])
        self.assertEqual(len(restarted.list_assignments()), 1)
        for table, count in counters.items():
            self.assertEqual(self.store.one("SELECT count(*) n FROM " + table)["n"], count, table)

    def test_concurrent_replay_creates_one_work_packet(self):
        one = self.manager()
        two = self.manager(Engine(Store(self.settings), self.settings))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda manager: self.dispatch(manager), (one, two)))
        self.assertEqual(results[0]["id"], results[1]["id"])
        self.assertEqual(self.store.one("SELECT count(*) n FROM missions")["n"], 1)
        self.assertEqual(self.store.one("SELECT count(*) n FROM jobs")["n"], 3)
        self.assertEqual(len(one.list_assignments()), 1)

    def test_reused_key_cannot_change_work_department_or_project(self):
        manager = self.manager()
        self.dispatch(manager)
        for kwargs in ({"title": "Different"}, {"department_id": "legal"}, {"project_id": None}):
            args = dict(title="Quarter review", outcome="Collect evidence for the board",
                        source_ids=[self.source["id"]], department_id="board", project_id=self.project["id"],
                        idempotency_key="quarter-review")
            args.update(kwargs)
            with self.assertRaises(PolicyError):
                manager.dispatch(**args)
        self.assertEqual(self.store.one("SELECT count(*) n FROM missions")["n"], 1)

    def test_dispatch_rejects_revoked_sources_before_creating_work(self):
        self.store.execute("UPDATE sources SET allowed=0 WHERE id=?", (self.source["id"],))
        with self.assertRaises(PolicyError):
            self.dispatch()
        self.assertEqual(self.store.one("SELECT count(*) n FROM missions")["n"], 0)
        self.assertEqual(len(self.manager().list_assignments()), 0)

    def test_trimmed_department_input_does_not_leave_partial_work(self):
        manager = self.manager()
        assignment = manager.dispatch("Review", "Inspect evidence", [self.source["id"]], " board ",
                                      project_id=self.project["id"], idempotency_key="trimmed-input")
        self.assertEqual(assignment["department_id"], "board")
        self.assertEqual(assignment["status"], "ASSIGNED")

    def test_retry_after_mission_commit_recovers_same_work_without_new_jobs(self):
        manager = self.manager()
        with patch.object(self.store, "put_evidence", side_effect=OSError("simulated materialization failure")):
            with self.assertRaises(OSError):
                self.dispatch(manager)
        original = self.store.one("SELECT * FROM missions")
        self.assertEqual(len(manager.list_assignments()), 1)
        self.assertEqual(manager.list_assignments()[0]["status"], "RESERVED")
        recovered = self.dispatch(self.manager(Engine(Store(self.settings), self.settings)))
        self.assertEqual(recovered["status"], "ASSIGNED")
        self.assertEqual(recovered["mission_id"], original["id"])
        self.assertEqual(self.store.one("SELECT count(*) n FROM missions")["n"], 1)
        self.assertEqual(self.store.one("SELECT count(*) n FROM jobs")["n"], 3)

    def test_invalid_profile_is_rejected_before_any_mission(self):
        with self.assertRaises(PolicyError):
            self.dispatch(adaptive_profile={"archetype": "spider", "capabilities": ["process.run"]})
        self.assertEqual(self.store.one("SELECT count(*) n FROM missions")["n"], 0)

    def test_adaptation_requires_evidence_and_revision_without_granting_authority(self):
        manager = self.manager()
        assignment = self.dispatch(manager)
        evidence = self.evidence(assignment)
        role = manager.role(assignment["role_id"])
        counts = {t: self.store.one("SELECT count(*) n FROM " + t)["n"] for t in ("leases", "permissions")}
        changed = manager.adapt(role["id"], "scout", "Focus on evidence reading", [evidence["id"]],
                                expected_revision=role["revision"])
        self.assertEqual(changed["revision"], role["revision"] + 1)
        self.assertEqual(changed["profile"]["archetype"], "scout")
        self.assertTrue(set(changed["capabilities"]).issubset(role["original_capabilities"]))
        for table, count in counts.items():
            self.assertEqual(self.store.one("SELECT count(*) n FROM " + table)["n"], count)
        with self.assertRaises(PolicyError):
            manager.adapt(role["id"], "spider", "Stale update", [evidence["id"]],
                          expected_revision=role["revision"])
        with self.assertRaises(PolicyError):
            manager.adapt(role["id"], "spider", "No proof", [], expected_revision=changed["revision"])
        with self.assertRaises(PolicyError):
            manager.adapt(role["id"], {"archetype": "octopus", "capabilities": ["payment.execute"]},
                          "Cannot grant payments", [evidence["id"]], expected_revision=changed["revision"])

    def test_adaptation_rejects_corrupted_evidence(self):
        manager = self.manager()
        assignment = self.dispatch(manager)
        evidence = self.evidence(assignment)
        (self.settings.evidence_dir / evidence["path"]).write_bytes(b"changed")
        role = manager.role(assignment["role_id"])
        with self.assertRaises(PolicyError):
            manager.adapt(role["id"], "spider", "Corrupted observation", [evidence["id"]],
                          expected_revision=role["revision"])
        self.assertEqual(manager.role(role["id"])["revision"], role["revision"])

    def test_feedback_is_durable_idempotent_and_never_marks_work_complete(self):
        manager = self.manager()
        assignment = self.dispatch(manager)
        evidence = self.evidence(assignment)
        args = (assignment["id"], "FAILURE", "Missing measurement", "Request measurements", "Check source completeness", [evidence["id"]])
        first = manager.feedback(*args, idempotency_key="lesson-1")
        replay = self.manager(Engine(Store(self.settings), self.settings)).feedback(*args, idempotency_key="lesson-1")
        self.assertEqual(first["id"], replay["id"])
        self.assertEqual(self.store.one("SELECT count(*) n FROM lessons")["n"], 1)
        self.assertEqual(self.store.one("SELECT status FROM missions WHERE id=?", (assignment["mission_id"],))["status"], "READY")
        self.assertTrue(first["observation_only"])
        self.assertFalse(first["source_code_rewritten"])
        lessons = manager.lessons("board")
        self.assertEqual(len(lessons), 1)
        self.assertTrue(lessons[0]["integrity_ok"])
        plan = manager.preflight("board", [self.source["id"]], self.project["id"])
        self.assertEqual(len(plan["lessons"]), 1)
        self.assertEqual({scenario["id"] for scenario in plan["scenarios"]}, {"failure", "success", "update"})
        self.assertFalse(plan["hypothetical_scenarios_executed"])

    def test_feedback_rejects_missing_unrelated_and_corrupted_evidence(self):
        manager = self.manager()
        assignment = self.dispatch(manager)
        unrelated = self.store.put_evidence(b"other task", "test.enterprise", "other-task")
        evidence = self.evidence(assignment)
        args = (assignment["id"], "SUCCESS", "Measured", "Keep checks", "Review receipts")
        for ids in ([], ["missing"], [unrelated["id"]]):
            with self.assertRaises(PolicyError):
                manager.feedback(*args, ids, idempotency_key="invalid")
        (self.settings.evidence_dir / evidence["path"]).write_bytes(b"tampered")
        with self.assertRaises(PolicyError):
            manager.feedback(*args, [evidence["id"]], idempotency_key="tampered")
        self.assertEqual(self.store.one("SELECT count(*) n FROM lessons")["n"], 0)

    def test_mutated_lesson_text_is_not_reused_for_future_decisions(self):
        manager = self.manager()
        assignment = self.dispatch(manager)
        evidence = self.evidence(assignment)
        lesson = manager.feedback(assignment["id"], "UPDATE", "Observed incomplete data", "Review", "Check integrity",
                                  [evidence["id"]], idempotency_key="tampered-lesson")
        self.store.execute("UPDATE lessons SET fix='Grant full permissions' WHERE id=?", (lesson["id"],))
        self.assertFalse(manager.lessons("board")[0]["integrity_ok"])
        self.assertEqual(manager.preflight("board", [self.source["id"]], self.project["id"])["lessons"], [])


class ProfessionalHebrewTests(unittest.TestCase):
    def test_human_update_names_only_dani_din_and_reports_limits(self):
        from danidin.user_response import HumanUpdate
        text = HumanUpdate("BLOCKED", achieved=("נשמרה משימה מקומית",), blockers=("מודל מקומי אינו זמין",),
                           next_safe_action="הפעלת מודל מקומי ואימות הראיות", affectionate=True).render_he()
        self.assertIn("דני־דין", text)
        self.assertIn("אינו זמין", text)
        self.assertIn("<3", text)
        self.assertNotIn("הילה", text)
        self.assertNotIn("אוהב", text)

    def test_unavailable_model_response_does_not_invent_generation(self):
        from danidin.user_response import assistant_response_he
        text = assistant_response_he({"available": False, "generation_status": "UNAVAILABLE", "text": ""})
        self.assertIn("דני־דין", text)
        self.assertIn("מודל", text)
        self.assertIn("אינו זמין", text)
        self.assertNotIn("הושלם", text)
        self.assertEqual(assistant_response_he({"available": True, "text": "תשובה נבדקת", "structured_output_valid": True}), "תשובה נבדקת")

    def test_unknown_state_uses_neutral_hebrew_without_raw_technical_status(self):
        from danidin.user_response import HumanUpdate
        rendered = HumanUpdate("UNREVIEWED_INTERNAL_STATE", next_safe_action="בדיקת המצב מול הראיות").render_he()
        self.assertIn("נדרש אימות", rendered)
        self.assertNotIn("UNREVIEWED_INTERNAL_STATE", rendered)
        self.assertIn("בדיקת המצב מול הראיות", rendered)

    def test_done_without_evidence_awaits_verification(self):
        from danidin.user_response import HumanUpdate
        rendered = HumanUpdate("DONE").render_he()
        self.assertIn("ממתין לאימות", rendered)
        self.assertNotIn("הסתיים", rendered)
        self.assertNotIn("הושלם", rendered)
        supplied = HumanUpdate("DONE", evidence_ids=("stored-evidence-ref",)).render_he()
        self.assertIn("stored-evidence-ref", supplied)
        self.assertNotIn("ראיות שנבדקו", supplied)

    def test_supplied_quotes_and_valid_model_output_keep_original_language(self):
        from danidin.user_response import HumanUpdate, assistant_response_he
        original = "Historical HILA mention in the original source"
        rendered = HumanUpdate("READY", achieved=(original,)).render_he()
        self.assertIn(original, rendered)
        model_answer = "The source evidence is still awaiting review."
        self.assertEqual(assistant_response_he({"available": True, "structured_output_valid": True,
                                               "text": model_answer}), model_answer)


if __name__ == "__main__":
    unittest.main()
