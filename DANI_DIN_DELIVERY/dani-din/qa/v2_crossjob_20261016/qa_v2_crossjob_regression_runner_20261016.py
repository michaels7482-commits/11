"""Run 41 inherited tests + four event-type tests against pinned QA-only candidate.
Wrap *fixture setup only* in memory: production source and old test files unchanged.
"""
import hashlib
import importlib.util
import json
import pathlib
import sys
import unittest

HERE=pathlib.Path(__file__).resolve().parent
SOURCE=HERE/"receipt_authority_v2_crossjob_candidate_20261016.py"
EXPECTED_SHA="968ff651defb3c8ece7b1984b2b608c6d52fb2a0df4aa1b0a6f70e7e8fbc004d"
sha=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
if sha != EXPECTED_SHA:
    raise SystemExit("STOP source sha changed: "+sha)
spec=importlib.util.spec_from_file_location("receipt_v2_crossjob_qa",SOURCE)
auth=importlib.util.module_from_spec(spec)
spec.loader.exec_module(auth)
import test_receipt_authority_v2_owner_isolated as base
base.auth=auth
original_setup=base.ReceiptV2OwnerIsolated.setUp
def fixture_setup_with_audit_identity(self):
    original_setup(self)
    with self.fx.store.connect() as conn:
        conn.execute("ALTER TABLE events ADD COLUMN payload_json TEXT")
        conn.execute("UPDATE events SET payload_json=? WHERE id=9",
                     (json.dumps({"job_id":"job-1","mission_id":"task-1"},sort_keys=True),))
base.ReceiptV2OwnerIsolated.setUp=fixture_setup_with_audit_identity

import test_v2_audit_event_type_20261016 as event_type
suite=unittest.TestSuite()
suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(base.QueueAcceptanceTests))
suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(base.ReceiptV2OwnerIsolated))
suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(event_type.AuditEventTypeGate))
expected_count=suite.countTestCases()
print("QA_SOURCE_SHA256="+sha)
print("EXPECTED_UNIQUE_TESTS="+str(expected_count))
if expected_count != 45:
    raise SystemExit("STOP unexpected unique test count")
result=unittest.TextTestRunner(stream=sys.stdout,verbosity=1).run(suite)
print("REGRESSION_RESULT="+json.dumps({"tests":result.testsRun,
    "failures":len(result.failures),"errors":len(result.errors),
    "skipped":len(result.skipped),"passed":result.wasSuccessful(),
    "scope":"TEMP_SQLITE_ONLY"}))
sys.exit(0 if result.wasSuccessful() else 1)
