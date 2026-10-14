"""V101 ROOT isolated regression, 2026-10-14.
Source under test: michaels7482-commits/11, commit
6f427e3dda7949a74a9c76b5cf6fc0b2b98d662b,
sovereign_queue_binding.py Git blob 75b2456b4f775f4464b03de5e8311879508e49e9.

The baseline WHERE fragment is copied from _source_commit (line 73) and verified
against the exact fetched Git blob by ROOT. A hypothetical one-predicate
hardening is tested ONLY in an in-memory SQLite laboratory. This is NOT a
production patch, owner approval, live execution, peer ACK or release gate.
"""
import sqlite3
import unittest

BASELINE_WHERE = (
    "p.mission_id=? AND p.status='QUEUED' AND p.dispatch_eligible=1 "
    "AND a.status='ASSIGNED' AND m.status IN ('READY','ACTIVE')"
)
INTENT_WHERE = BASELINE_WHERE.replace(
    "p.dispatch_eligible=1", "p.dispatch_eligible=1 AND p.explicit_instruction=1"
)
SOURCE_JOIN = """
 SELECT p.id FROM intake_proposals p
 JOIN enterprise_assignments a ON a.id=p.assignment_id AND a.mission_id=p.mission_id
 JOIN missions m ON m.id=p.mission_id
 WHERE {where}
"""


class ExplicitIntentGateLab(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript('''
            CREATE TABLE missions (id TEXT PRIMARY KEY, status TEXT);
            CREATE TABLE enterprise_assignments
                (id TEXT PRIMARY KEY, mission_id TEXT, status TEXT);
            CREATE TABLE intake_proposals
                (id TEXT PRIMARY KEY, mission_id TEXT, assignment_id TEXT,
                 status TEXT, dispatch_eligible INTEGER, explicit_instruction INTEGER);
            INSERT INTO missions VALUES ('mission-1', 'READY');
            INSERT INTO enterprise_assignments VALUES ('assign-1', 'mission-1', 'ASSIGNED');
        ''')

    def add(self, pid, explicit, eligible=1, status='QUEUED'):
        self.db.execute('INSERT INTO intake_proposals VALUES (?,?,?,?,?,?)',
                        (pid, 'mission-1', 'assign-1', status, eligible, explicit))

    def matched(self, predicate):
        return [x[0] for x in self.db.execute(
            SOURCE_JOIN.format(where=predicate), ('mission-1',))]

    def test_bad_path_current_predicate_accepts_noninstruction(self):
        self.add('context-only', 0)
        self.assertEqual(self.matched(BASELINE_WHERE), ['context-only'])

    def test_desired_path_refuses_noninstruction_even_if_eligible(self):
        self.add('context-only', 0)
        self.assertEqual(self.matched(INTENT_WHERE), [])

    def test_desired_path_accepts_only_positive_explicit_intent(self):
        self.add('explicit', 1)
        self.add('context', 0)
        self.add('unknown', None)
        self.assertEqual(self.matched(INTENT_WHERE), ['explicit'])

    def test_explicit_flag_alone_cannot_bypass_dispatch_eligibility(self):
        self.add('explicit-but-ineligible', 1, eligible=0)
        self.assertEqual(self.matched(INTENT_WHERE), [])

    def test_explicit_flag_alone_cannot_bypass_queued_status(self):
        self.add('not-queued', 1, status='PROPOSED')
        self.assertEqual(self.matched(INTENT_WHERE), [])

    def test_scale_upstream_misclassification_997_to_2(self):
        for i in range(997):
            self.add(f'context-{i:03}', 0, eligible=1)
        for i in range(2):
            self.add(f'explicit-{i}', 1, eligible=1)
        self.assertEqual(len(self.matched(BASELINE_WHERE)), 999)
        self.assertEqual(len(self.matched(INTENT_WHERE)), 2)

    def test_intent_column_is_mandatory_and_fails_closed(self):
        self.db.execute('ALTER TABLE intake_proposals RENAME TO intake_proposals_old')
        self.db.execute('''CREATE TABLE intake_proposals AS
            SELECT id,mission_id,assignment_id,status,dispatch_eligible
            FROM intake_proposals_old''')
        with self.assertRaises(sqlite3.OperationalError):
            self.matched(INTENT_WHERE)


if __name__ == '__main__':
    unittest.main(verbosity=2)
