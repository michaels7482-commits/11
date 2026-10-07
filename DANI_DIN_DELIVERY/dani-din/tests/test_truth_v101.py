"""Adversarial receipts, crash windows and restored authority regression tests."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from danidin.config import Settings
from danidin.engine import Engine
from danidin.storage import Store,canonical_json,now
from danidin.policy import PolicyError


class TruthHardeningTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.settings=Settings(Path(self.temp.name),models=(),embedding_model='')
        self.store=Store(self.settings);self.engine=Engine(self.store,self.settings)
        (self.settings.fixtures_dir/'truth.txt').write_text('Research measured energy performance increased 12 percent.',encoding='utf8')
        source=self.engine.create_source('fixture://truth.txt',license='CC0')
        self.mission=self.engine.create_mission('Energy evidence','Verify measured research',[source['id']])

    def complete(self):
        for _ in range(10):
            if not self.engine.run_once():break
        self.assertEqual(self.store.one('SELECT status FROM missions WHERE id=?',(self.mission['id'],))['status'],'DONE')

    def test_verified_receipt_requires_nonempty_evidence(self):
        with self.assertRaises(PolicyError):self.engine.truth.receipt('TEST','subject','VERIFIED',{'executed':True},[])

    def test_forged_done_fields_cannot_replace_job_execution_receipts(self):
        self.engine.run_once()
        self.store.execute("UPDATE jobs SET status='DONE',attempts=1,finished_at=? WHERE mission_id=?",(now(),self.mission['id']))
        claim=self.engine.truth.verify_mission(self.mission['id'])
        self.assertEqual(claim['result'],'FAILED')
        self.assertTrue(any(c['check']=='audited_job_execution_receipt' and not c['passed'] for c in claim['checks']))

    def test_receipt_and_recomputed_fingerprint_tamper_cannot_resume_done(self):
        self.engine.run_once();receipt=self.store.one('SELECT * FROM job_receipts')
        payload=json.loads(receipt['result_json']);payload['score']=99
        evidence=self.store.one('SELECT * FROM evidence WHERE id=?',(receipt['evidence_id'],))
        fingerprint=hashlib.sha256(canonical_json({'job_id':receipt['job_id'],'result':payload,'evidence_sha256':evidence['sha256']}).encode()).hexdigest()
        self.store.execute('UPDATE job_receipts SET result_json=?,fingerprint=? WHERE id=?',(canonical_json(payload),fingerprint,receipt['id']))
        self.store.execute("UPDATE jobs SET status='RUNNING',locked_until=0 WHERE id=?",(receipt['job_id'],))
        recovery=self.engine.recover()
        self.assertEqual(recovery['completed_from_receipt'],0)
        self.assertFalse(self.engine.detectives.verify_receipt(receipt['id'])['ok'])
        self.assertEqual(self.store.one('SELECT status FROM jobs WHERE id=?',(receipt['job_id'],))['status'],'RETRY')

    def test_crash_after_valid_receipt_resumes_completed_work_without_repeat(self):
        self.engine.run_once();receipt=self.store.one('SELECT * FROM job_receipts')
        self.store.execute("UPDATE jobs SET status='RUNNING',locked_until=0 WHERE id=?",(receipt['job_id'],))
        recovered=self.engine.recover()
        self.assertEqual(recovered['completed_from_receipt'],1)
        self.assertEqual(self.store.one('SELECT status FROM jobs WHERE id=?',(receipt['job_id'],))['status'],'DONE')

    def test_signal_tamper_invalidates_existing_truth(self):
        self.complete();claim=self.store.one('SELECT * FROM truth_claims')
        self.store.execute('UPDATE signals SET score=CASE WHEN score=99 THEN 98 ELSE 99 END')
        self.assertFalse(self.engine.truth.verify_claim(claim['id'])['ok'])

    def test_restore_preserves_deny_and_disables_paid_authority(self):
        self.engine.permissions.grant('master','filesystem.write','*',effect='DENY',reason='Owner prohibition')
        self.engine.ledger.configure_budget('monthly',1000000,zero_spend=False)
        self.engine.exchange.configure('openai',enabled=True)
        snapshot=self.engine.snapshots.create();self.engine.snapshots.restore(snapshot['name'])
        with self.assertRaises(PolicyError):self.engine.permissions.check('master','filesystem.write','workspace:any.txt')
        budget=self.store.one("SELECT * FROM budgets WHERE scope='monthly'")
        self.assertEqual(budget['zero_spend'],1);self.assertEqual(budget['ceiling_microusd'],0)
        self.assertFalse(any(p['enabled'] for p in self.engine.exchange.list_providers() if p['kind']=='CLOUD'))

    def test_owner_gateway_checks_deny_before_file_write_preview(self):
        self.engine.permissions.grant('master','filesystem.write','workspace:blocked.txt',effect='DENY',reason='Explicit owner denial')
        with self.assertRaises(PolicyError):self.engine.owner_native('preview_write','blocked.txt','blocked contents')
        self.assertFalse((self.settings.workspace_dir/'blocked.txt').exists())
        self.assertEqual(self.store.one("SELECT count(*) n FROM leases WHERE subject='master' AND revoked_at IS NULL")['n'],0)


if __name__=='__main__':unittest.main()


def test_receipt_semantic_idempotency(tmp_path):
    from danidin.config import Settings
    from danidin.storage import Store
    from danidin.truth import TruthLedger
    settings = Settings(data_dir=tmp_path / 'data')
    store = Store(settings)
    ledger = TruthLedger(store)
    first = ledger.receipt('TEST', 'same-subject', 'COMPLETED', {'ok': True}, [])
    second = ledger.receipt('TEST', 'same-subject', 'COMPLETED', {'ok': True}, [])
    assert second['id'] == first['id']
    assert store.one("SELECT count(*) AS n FROM receipts WHERE kind='TEST' AND subject='same-subject'")['n'] == 1
    assert store.one("SELECT count(*) AS n FROM receipt_semantic_keys")['n'] == 1
