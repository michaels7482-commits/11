"""QA-only release blocker: owner intent must not become false DONE.

SOURCE-BOUND: inspect the exact candidate code checked out on this branch.
No production service, SQLite database, queues, or owner computer are touched.
Known RED from 2026-10-15: binder.verify_and_finish lacks a query
that rejects unfinished child jobs before binding state=DONE.
Run: python -m unittest qa.test_root_queue_terminal_gate_20261015 -v
"""
import ast
from pathlib import Path
import unittest

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "danidin"


def function_source(file_name, function_name):
    source = (PACKAGE_ROOT / file_name).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=file_name)
    matches = [n for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name == function_name]
    if len(matches) != 1:
        raise AssertionError("Missing/ambiguous source function: " + function_name)
    return ast.get_source_segment(source, matches[0]), matches[0]


class OwnerQueueSourceGate(unittest.TestCase):
    def test_01_claim_only_durable_queued_source(self):
        s, _ = function_source("sovereign_queue_binding.py", "_source_commit")
        for token in ("p.status='QUEUED'", "p.dispatch_eligible=1",
                      "intake_outbox", "PROPOSAL_QUEUED", "s.allowed!=1"):
            self.assertIn(token, s)

    def test_02_ingest_stays_proposed_without_dispatch(self):
        s, _ = function_source("task_intake.py", "ingest")
        self.assertIn("'PROPOSED'", s)
        self.assertNotIn("status='QUEUED'", s)

    def test_03_dispatch_requires_owner_and_allowed_sources(self):
        s, _ = function_source("task_intake.py", "dispatch")
        self.assertIn("owner_authenticated is not True", s)
        self.assertIn("sources WHERE id=? AND allowed=1", s)

    def test_04_claim_uses_atomic_fence_and_stop(self):
        s, _ = function_source("sovereign_queue_binding.py", "claim")
        for token in ("BEGIN IMMEDIATE", "sovereign_execution_fence",
                      "_stop_check(stop_reader)", "fencing_token"):
            self.assertIn(token, s)

    def test_05_finish_refuses_nonterminal_children_BEFORE_DONE(self):
        s, node = function_source("sovereign_queue_binding.py", "verify_and_finish")
        sql = [n.value for n in ast.walk(node)
               if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        status_queries = [q for q in sql if "jobs" in q.lower()
                          and any(x in q for x in ("PENDING", "RETRY", "RUNNING", "DONE"))]
        done_update = [q for q in sql
                       if "UPDATE sovereign_execution_bindings SET state='DONE'" in q]
        self.assertTrue(done_update, "Missing binding transition evidence")
        self.assertTrue(status_queries,
                        "RELEASE BLOCK: binder can mark binding DONE without checking child job terminal state")
        self.assertLess(s.index("jobs"), s.index("UPDATE sovereign_execution_bindings"),
                        "Terminal-child check must precede binding DONE")

    def test_06_finish_verifies_fence_lease_and_artifact_hash(self):
        s, _ = function_source("sovereign_queue_binding.py", "verify_and_finish")
        for token in ("BEGIN IMMEDIATE", "lease_expires", "fencing_token",
                      "sha256", "report.export", "_stop_check(stop_reader)"):
            self.assertIn(token, s)


if __name__ == "__main__":
    unittest.main()
