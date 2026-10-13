"""No live machine, no internet, no credentials: temp SQLite + temp file only."""
import contextlib, hashlib, json, sqlite3, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from danidin.sovereign_queue_binding import (ExistingQueueBinder, BindingRejected,
                                     ReconcileRequired, _source_commit,compute_receipt)
from danidin.sovereign_dispatch import (Assignment, Decision, ExecutorLease, decide, sign_observation)

class FakeStore:
    def __init__(self, path): self.path=path
    @contextlib.contextmanager
    def connect(self):
        c=sqlite3.connect(self.path,timeout=3)
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA foreign_keys=OFF')
        try:
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally: c.close()

class QueueAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.store=FakeStore(self.root/'canonical.db')
        with self.store.connect() as c:
            c.executescript('''
            CREATE TABLE missions(id TEXT PRIMARY KEY,status TEXT);
            CREATE TABLE sources(id TEXT PRIMARY KEY,allowed INTEGER);
            CREATE TABLE jobs(id TEXT PRIMARY KEY,mission_id TEXT,status TEXT,source_id TEXT);
            CREATE TABLE human_gates(id TEXT PRIMARY KEY,mission_id TEXT,status TEXT);
            CREATE TABLE enterprise_assignments(id TEXT PRIMARY KEY,idempotency_key TEXT,mission_id TEXT,status TEXT);
            CREATE TABLE intake_proposals(id TEXT PRIMARY KEY,assignment_id TEXT,mission_id TEXT,status TEXT,dispatch_eligible INTEGER);
            CREATE TABLE events(id INTEGER PRIMARY KEY,type TEXT,hash TEXT);
            CREATE TABLE intake_outbox(cursor INTEGER PRIMARY KEY,proposal_id TEXT,type TEXT,audit_event_id INTEGER);
            CREATE TABLE approvals(id TEXT PRIMARY KEY,action_type TEXT,status TEXT,expires_at INTEGER,preview_json TEXT,decided_at INTEGER);
            ''')
            c.execute("INSERT INTO missions VALUES('task-1','READY')")
            c.execute("INSERT INTO sources VALUES('source-1',1)")
            c.execute("INSERT INTO jobs VALUES('job-1','task-1','PENDING','source-1')")
            c.execute("INSERT INTO enterprise_assignments VALUES('a-1','intake:prop-1','task-1','ASSIGNED')")
            c.execute("INSERT INTO intake_proposals VALUES('prop-1','a-1','task-1','QUEUED',1)")
            c.execute("INSERT INTO events VALUES(8,'TASK_INTAKE_QUEUED',?)",('a'*64,))
            c.execute("INSERT INTO intake_outbox VALUES(1,'prop-1','PROPOSAL_QUEUED',8)")
        with self.store.connect() as c:
            actual=compute_receipt(_source_commit(c,'task-1'),device_id='laptop',fingerprint='b'*64,capability='LOCAL_REPORT_EXPORT')
        self.receipt=actual
        self.assign=SimpleNamespace(task_id='task-1',owner='master',device_id='laptop',fingerprint='b'*64,
              capability='LOCAL_REPORT_EXPORT',idempotency_key='intake:prop-1',not_after=1500,
              owner_granted=True,durable_receipt=actual,paid=False,irreversible=False,private_export=False,
              gui=False,personal_browser=False,cost_limit_nis=0)
        scope={'mission_id':'task-1','device_id':'laptop','fingerprint':'b'*64,'capability':'LOCAL_REPORT_EXPORT',
               'idempotency_key':'intake:prop-1','queue_receipt':actual}
        with self.store.connect() as c:
            c.execute("INSERT INTO approvals VALUES('ap-1','sovereign.dispatch','APPROVED',1500,?,NULL)",(json.dumps(scope),))
        self.binder=ExistingQueueBinder(self.store)
        self.binder.prepare_schema()
        self.device_secret=b'isolated-test-secret-32bytes-example!!!!'
        self.observation=sign_observation(self.device_secret,'laptop','b'*64,1000,'isolated-nonce')

    def add_verified_export(self,path, content=None, status='EXECUTED', digest=None):
        content=path.read_text(encoding='utf-8') if content is None else content
        digest=hashlib.sha256(content.encode('utf-8')).hexdigest() if digest is None else digest
        with self.store.connect() as c:
            c.execute("INSERT INTO approvals VALUES('exp-1','report.export',?,1500,?,1000)",
                      (status,json.dumps({'mission_id':'task-1','path':path.name,
                                          'content':content,'sha256':digest})))

    def claim(self,**kw):
        opts=dict(assignment=self.assign,approval_id='ap-1',holder='worker-1',now=1000,
                  observation=self.observation,device_secret=self.device_secret,
                  stop_reader=lambda: False)
        opts.update(kw)
        return self.binder.claim(**opts)
    def test_durable_queue_and_owner_approval_succeeds_once(self):
        claim=self.claim()
        self.assertEqual(claim.fencing_token,1)
        with self.store.connect() as c:
            self.assertEqual(c.execute('SELECT status FROM approvals').fetchone()[0],'EXECUTING')
    def test_real_gate_READY_requires_valid_bound_claim(self):
        c=self.claim()
        real_assignment=Assignment(task_id=self.assign.task_id, owner=self.assign.owner,
          device_id=self.assign.device_id,fingerprint=self.assign.fingerprint,
          capability=self.assign.capability,idempotency_key=self.assign.idempotency_key,
          not_after=self.assign.not_after,owner_granted=self.assign.owner_granted,
          durable_receipt=self.assign.durable_receipt)
        lease=ExecutorLease(holder=c.holder,task_id=c.mission_id,fencing_token=c.fencing_token,
                            not_after=c.lease_expires,durable=True)
        outcome=decide(real_assignment,self.observation,self.device_secret,lease,
                       now=1000,owner_stopped=False,
                       permitted_capabilities=frozenset({'LOCAL_REPORT_EXPORT'}),
                       expected_lease_holder=c.holder,last_fencing_token=c.fencing_token,
                       desktop_id='protected-desktop')
        self.assertEqual(outcome, Decision.READY)

    def test_stale_device_proof_cannot_acquire_claim(self):
        stale=sign_observation(self.device_secret,'laptop','b'*64,500,'stale-nonce')
        with self.assertRaisesRegex(BindingRejected,'device observation'):
            self.claim(observation=stale)
        with self.store.connect() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM sovereign_execution_bindings').fetchone()[0],0)

    def test_wrong_device_secret_cannot_acquire_claim(self):
        with self.assertRaisesRegex(BindingRejected,'device observation'):
            self.claim(device_secret=b'wrong-password-not-really-a-credential-xxxxxxx')

    def test_forged_hex_receipt_denied(self):
        self.assign.durable_receipt='f'*64
        with self.assertRaisesRegex(BindingRejected,'Receipt not backed'):
            self.claim()
    def test_owner_stop_denied(self):
        with self.assertRaisesRegex(BindingRejected,'STOP'):
            self.claim(stop_reader=lambda:True)
    def test_stop_reader_missing_denied(self):
        with self.assertRaisesRegex(BindingRejected,'STOP'):
            self.claim(stop_reader=None)
    def test_owner_stop_unknown_denied(self):
        with self.assertRaisesRegex(BindingRejected,'STOP'):
            self.claim(stop_reader=lambda:None)
    def test_approval_wrong_scope_denied(self):
        with self.store.connect() as c:
            c.execute("UPDATE approvals SET preview_json='{}' WHERE id='ap-1'")
        with self.assertRaisesRegex(BindingRejected,'scope'):
            self.claim()
    def test_unapproved_source_denied(self):
        with self.store.connect() as c:
            c.execute("DELETE FROM intake_outbox")
        with self.assertRaisesRegex(BindingRejected,'durable'):
            self.claim()
    def test_revoked_source_blocks_claim(self):
        with self.store.connect() as c:
            c.execute("UPDATE sources SET allowed=0 WHERE id='source-1'")
        with self.assertRaisesRegex(BindingRejected,'Source authority'):
            self.claim()
    def test_pending_human_gate_blocks_claim(self):
        with self.store.connect() as c:
            c.execute("INSERT INTO human_gates VALUES('gate-1','task-1','PENDING')")
        with self.assertRaisesRegex(BindingRejected,'human gate'):
            self.claim()
    def test_context_only_proposal_blocks_claim(self):
        with self.store.connect() as c:
            c.execute("UPDATE intake_proposals SET dispatch_eligible=0 WHERE id='prop-1'")
        with self.assertRaisesRegex(BindingRejected,'canonical'):
            self.claim()
    def test_missing_job_denied(self):
        with self.store.connect() as c:
            c.execute("DELETE FROM jobs")
        with self.assertRaisesRegex(BindingRejected,'actionable'):
            self.claim()
    def test_wrong_device_denied(self):
        self.assign.device_id='desktop'
        with self.assertRaises(BindingRejected):self.claim()
    def test_paid_action_denied(self):
        self.assign.paid=True
        with self.assertRaises(BindingRejected):self.claim()
    def test_unknown_capability_denied(self):
        self.assign.capability='SHELL_EXECUTE'
        with self.assertRaisesRegex(BindingRejected,'Capability'):
            self.claim()
    def test_concurrent_replay_cannot_claim_twice(self):
        c=self.claim()
        with self.assertRaises(ReconcileRequired):self.claim()
        self.assertEqual(c.fencing_token,1)
    def test_restarted_process_cannot_replay_uncertain_task(self):
        self.claim()
        another=ExistingQueueBinder(FakeStore(self.root/'canonical.db'))
        with self.assertRaises(ReconcileRequired):another.claim(self.assign,approval_id='ap-1',holder='worker-2',now=1010,observation=self.observation,device_secret=self.device_secret,stop_reader=lambda:False)
    def test_transaction_rollback_when_stop_changes_after_lock(self):
        calls = [False, True]
        def changing_stop():
            return calls.pop(0)
        with self.assertRaisesRegex(BindingRejected, 'STOP'):
            self.claim(stop_reader=changing_stop)
        with self.store.connect() as c:
            self.assertEqual(c.execute("SELECT status FROM approvals WHERE id='ap-1'").fetchone()[0], 'APPROVED')
            self.assertEqual(c.execute('SELECT count(*) FROM sovereign_execution_bindings').fetchone()[0], 0)
            self.assertEqual(c.execute('SELECT count(*) FROM sovereign_execution_fence').fetchone()[0], 0)

    def test_separate_store_instance_claim_race(self):
        from concurrent.futures import ThreadPoolExecutor
        def take(holder):
            local=ExistingQueueBinder(FakeStore(self.root/'canonical.db'))
            try:
                return ('CLAIMED', local.claim(self.assign,approval_id='ap-1',holder=holder,
                                              now=1000,observation=self.observation,device_secret=self.device_secret,stop_reader=lambda:False).fencing_token)
            except (BindingRejected,ReconcileRequired) as e:
                return ('REJECTED',str(e))
        with ThreadPoolExecutor(max_workers=2) as pool:
            r=list(pool.map(take,['worker-1','worker-2']))
        self.assertEqual([v[0] for v in r].count('CLAIMED'),1,r)
        with self.store.connect() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM sovereign_execution_bindings').fetchone()[0],1)

    def test_report_export_real_readback_once(self):
        claim=self.claim()
        folder=self.root/'exports'; folder.mkdir()
        artifact=folder/'owner_evidence.json'
        # Real disk I/O by the existing exporter in integration; test only mimics it.
        artifact.write_text('{"ok":true,"owner":"master"}',encoding='utf-8')
        self.add_verified_export(artifact)
        result=self.binder.verify_and_finish(claim,export_approval_id='exp-1',output_root=folder,output_file=artifact,now=1010,stop_reader=lambda:False)
        self.assertEqual(result['artifact_sha256'],hashlib.sha256(artifact.read_bytes()).hexdigest())
        with self.assertRaises(BindingRejected):self.claim()
    def test_file_cannot_be_marked_done_without_existing_export_receipt(self):
        c=self.claim();folder=self.root/'exports';folder.mkdir();f=folder/'x.json';f.write_text('{}')
        with self.assertRaisesRegex(BindingRejected,'report.export'):
            self.binder.verify_and_finish(c,export_approval_id='missing',output_root=folder,output_file=f,now=1010,stop_reader=lambda:False)
    def test_unfinished_export_approval_cannot_be_marked_done(self):
        c=self.claim();folder=self.root/'exports';folder.mkdir();f=folder/'x.json';f.write_text('{}')
        self.add_verified_export(f,status='EXECUTING')
        with self.assertRaisesRegex(BindingRejected,'report.export'):
            self.binder.verify_and_finish(c,export_approval_id='exp-1',output_root=folder,output_file=f,now=1010,stop_reader=lambda:False)
    def test_export_digest_mismatch_cannot_be_marked_done(self):
        c=self.claim();folder=self.root/'exports';folder.mkdir();f=folder/'x.json';f.write_text('{}')
        self.add_verified_export(f,digest='a'*64)
        with self.assertRaisesRegex(BindingRejected,'artifact'):
            self.binder.verify_and_finish(c,export_approval_id='exp-1',output_root=folder,output_file=f,now=1010,stop_reader=lambda:False)
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT state FROM sovereign_execution_bindings').fetchone()[0],'RUNNING')
    def test_export_outside_root_denied(self):
        claim=self.claim();folder=self.root/'exports';folder.mkdir()
        foreign=self.root/'secret.txt';foreign.write_text('test')
        with self.assertRaisesRegex(BindingRejected,'outside'):
            self.binder.verify_and_finish(claim,export_approval_id='exp-1',output_root=folder,output_file=foreign,now=1010,stop_reader=lambda:False)
    def test_linked_export_path_refused(self):
        claim=self.claim(); folder=self.root/'exports';folder.mkdir()
        original=folder/'actual.json';original.write_text('{}')
        alias=folder/'alias.json'
        try:
            alias.symlink_to(original)
        except (OSError, NotImplementedError):
            self.skipTest('Symlinks unavailable in test runtime')
        with self.assertRaisesRegex(BindingRejected,'Linked'):
            self.binder.verify_and_finish(claim,export_approval_id='exp-1',output_root=folder,output_file=alias,now=1010,stop_reader=lambda:False)

    def test_stale_fencing_token_denied(self):
        from dataclasses import replace
        c=self.claim();folder=self.root/'exports';folder.mkdir();f=folder/'x.json';f.write_text('{}')
        with self.assertRaises(ReconcileRequired):
            self.binder.verify_and_finish(replace(c,fencing_token=50),export_approval_id='exp-1',output_root=folder,output_file=f,now=1010,stop_reader=lambda:False)
    def test_expired_lease_requires_reconciliation(self):
        c=self.claim();folder=self.root/'exports';folder.mkdir();f=folder/'x.json';f.write_text('{}')
        with self.assertRaises(ReconcileRequired):
            self.binder.verify_and_finish(c,export_approval_id='exp-1',output_root=folder,output_file=f,now=1200,stop_reader=lambda:False)
    def test_do_not_mark_done_when_stop_activated(self):
        c=self.claim();folder=self.root/'exports';folder.mkdir();f=folder/'x.json';f.write_text('{}')
        with self.assertRaises(BindingRejected):
            self.binder.verify_and_finish(c,export_approval_id='exp-1',output_root=folder,output_file=f,now=1010,stop_reader=lambda:True)
        with self.store.connect() as conn:
            self.assertEqual(conn.execute("SELECT state FROM sovereign_execution_bindings").fetchone()[0],'RUNNING')

if __name__=='__main__':unittest.main()
