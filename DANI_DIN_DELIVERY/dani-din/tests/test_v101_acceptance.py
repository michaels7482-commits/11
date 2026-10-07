"""The 30 build-contract scenarios execute code in isolated local test stores.

Provider fixtures below are explicitly test protocol responses, never evidence
of a live installed model or an authenticated commercial connection.
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, closing
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import httpx

from danidin.config import Settings
from danidin.engine import Engine
from danidin.storage import Store,SCHEMA,canonical_json,now
from danidin.policy import PolicyError,assert_public_url
from danidin.browser import _Unavailable
from danidin.scheduler import DurableScheduler
from danidin.exchange import Exchange,ExchangeRouter
from danidin.council_exchange import V101Council
from danidin.ledger import BudgetError
from danidin.secrets import redact


class V101Acceptance(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.settings=Settings(Path(self.temp.name),models=(),embedding_model='',worker_poll=.01,model_timeout=.2)
        self.store=Store(self.settings);self.engine=Engine(self.store,self.settings)
        self.addAsyncCleanup(self.engine.stop)
        (self.settings.fixtures_dir/'facts.txt').write_text('Measured solar energy efficiency increased by 12 percent. Public CC0 research evidence.',encoding='utf-8')
        self.source=self.engine.create_source('fixture://facts.txt',license='CC0')

    def mission(self,**kwargs):
        return self.engine.create_mission('Research evidence','Find measured energy research',[self.source['id']],**kwargs)

    def drain(self):
        for _ in range(20):
            if not self.engine.run_once():return
        self.fail('Bounded mission execution did not finish')

    async def test_01_fresh_install(self):
        expected={'projects','missions','jobs','job_dependencies','checkpoints','workers','detectives','leases','permissions','human_gates','events','audit_events','receipts','truth_claims','providers','models','model_health','usage_ledger','budgets','schedules','commitments','knowledge_docs','knowledge_chunks','memories','lessons','findings','signals','council_sessions','council_votes','capability_registry','browser_sessions','snapshots','migrations'}
        actual={r['name'] for r in self.store.all("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertFalse(expected-actual)
        self.assertEqual(self.store.one('SELECT max(version) v FROM schema_versions')['v'],101)
        self.assertTrue(self.engine.status()['zero_spend'])

    async def test_02_restart_recovery(self):
        self.engine.continuity.marker.write_text('{"interrupted":true}')
        self.engine.start();await self.engine.stop()
        receipt=self.store.one("SELECT * FROM receipts WHERE kind='BOOT_RECOVERY' ORDER BY created_at DESC LIMIT 1")
        self.assertTrue(json.loads(receipt['payload_json'])['unclean_shutdown'])
        self.assertFalse(self.engine.continuity.marker.exists())

    async def test_03_stale_job_recovery(self):
        m=self.mission();j=self.store.one('SELECT * FROM jobs WHERE mission_id=?',(m['id'],))
        self.store.execute("UPDATE jobs SET status='RUNNING',attempts=1,locked_until=0 WHERE id=?",(j['id'],))
        recovered=self.engine.recover()
        self.assertGreater(recovered['recovered'],0)
        self.assertEqual(self.store.one('SELECT status FROM jobs WHERE id=?',(j['id'],))['status'],'RETRY')
        self.drain();self.assertEqual(self.store.one('SELECT status FROM missions WHERE id=?',(m['id'],))['status'],'DONE')

    async def test_04_scheduler_persistence(self):
        stamp=now();s=self.engine.scheduler.create('Persisted reminder',kind='once',run_at=stamp,now_at=stamp)
        restarted=DurableScheduler(Store(self.settings));calls=[]
        restarted.tick(lambda schedule,dispatch:calls.append(dispatch['idempotency_key']) or {'recorded':True},now_at=stamp+1)
        restarted.tick(lambda *args:self.fail('One-shot ran twice'),now_at=stamp+2)
        self.assertEqual(len(calls),1);self.assertEqual(restarted.get(s['id'])['status'],'COMPLETED')

    async def test_05_invalid_state_transition(self):
        m=self.mission()
        with self.assertRaises(ValueError):self.engine.transition_mission(m['id'],'DONE')
        self.assertEqual(self.store.one('SELECT status FROM missions WHERE id=?',(m['id'],))['status'],'READY')

    async def test_06_expired_lease(self):
        lease=self.engine.policy.grant('detective:test',['source.fetch'],{'source_ids':[self.source['id']]})
        with patch('danidin.policy.now',return_value=lease['expires_at']+1),self.assertRaises(PolicyError):
            self.engine.policy.check(lease['id'],'detective:test','source.fetch',self.source['id'])

    async def test_07_missing_permission(self):
        lease=self.engine.policy.grant('worker:test',['source.fetch'],{'source_ids':[self.source['id']]})
        with self.assertRaises(PolicyError):
            self.engine.permissions.check_tool(self.engine.policy,lease['id'],'worker:test','source.fetch',self.source['id'])
        grant=self.engine.permissions.grant('worker:test','source.fetch',self.source['id'],reason='isolated acceptance grant')
        self.engine.permissions.check_tool(self.engine.policy,lease['id'],'worker:test','source.fetch',self.source['id'])
        self.engine.permissions.revoke(grant['id'])
        with self.assertRaises(PolicyError):self.engine.permissions.check('worker:test','source.fetch',self.source['id'])

    async def test_08_zero_spend_blocks_paid(self):
        requests=[]
        exchange=Exchange(self.store,self.settings,transport=httpx.MockTransport(lambda req: requests.append(req) or httpx.Response(500)))
        with patch.dict('os.environ',{'OPENAI_API_KEY':'acceptance-fixture-key'}):
            exchange.configure('openai',enabled=True,models=[{'id':'owner-selected-fixture-model','pricing':{'input_microusd_per_million':1000000,'output_microusd_per_million':1000000}}])
            result=await ExchangeRouter(self.store,self.settings,exchange).generate('hello',policy='MANUAL',provider='openai',model='owner-selected-fixture-model')
        self.assertFalse(result['available']);self.assertEqual(requests,[])
        self.assertIn('ZERO_SPEND',json.dumps(result))

    async def test_09_budget_ceiling_blocks(self):
        ledger=self.engine.ledger;ledger.configure_budget('monthly',100,zero_spend=False)
        ledger.reserve('paid-test','model-test',80)
        with self.assertRaises(BudgetError):ledger.reserve('paid-test','model-test',21)
        self.assertEqual(self.store.one('SELECT count(*) n FROM reservations')['n'],1)

    async def test_10_provider_failover(self):
        calls=[]
        def protocol(req):
            calls.append(str(req.url))
            if req.url.port==11434:return httpx.Response(503,json={'error':'injected unavailable provider'})
            return httpx.Response(200,json={'model':'actual-fixture-model','choices':[{'message':{'content':'actual fixture response'}}],'usage':{'prompt_tokens':4,'completion_tokens':3}})
        exchange=Exchange(self.store,self.settings,transport=httpx.MockTransport(protocol))
        exchange.configure('ollama',enabled=True,models=[{'id':'fixture-first'}],priority=0)
        exchange.configure('lmstudio',enabled=True,models=[{'id':'fixture-second'}],priority=1)
        result=await ExchangeRouter(self.store,self.settings,exchange).generate('hello',policy='LOCAL_ONLY')
        self.assertTrue(result['available']);self.assertEqual(result['provider'],'lmstudio');self.assertEqual(result['model'],'actual-fixture-model')
        self.assertGreaterEqual(len(calls),2);self.assertTrue(self.store.verify_events()['ok'])

    async def test_11_local_model_unavailable(self):
        exchange=Exchange(self.store,self.settings,transport=httpx.MockTransport(lambda req:httpx.Response(503,json={'error':'test unavailable'})))
        exchange.configure('ollama',enabled=True,models=[{'id':'missing-fixture-model'}])
        response=await ExchangeRouter(self.store,self.settings,exchange).generate('hello',policy='LOCAL_ONLY')
        self.assertFalse(response['available']);self.assertTrue(response['errors'])
        self.assertFalse(response.get('text'))

    async def test_12_council_partial_provider_failure(self):
        class IsolatedCouncilRouter:
            async def generate(self,prompt,role='researcher',**kwargs):
                if role=='critic':return {'available':False,'errors':[{'kind':'INJECTED_PROVIDER_FAILURE'}]}
                return {'available':True,'provider':'isolated-test','model':'fixture-'+role,'text':json.dumps({'verdict':'IMPROVE','decision':'Inspect source evidence before adoption','evidence':['fixture:acceptance']}),'usage':{'input_tokens':1,'output_tokens':1},'errors':[]}
        result=await V101Council(self.store,IsolatedCouncilRouter()).run('Review an isolated test proposal')
        self.assertEqual(result['status'],'PARTIAL');self.assertEqual(result['verdict'],'IMPROVE')
        self.assertEqual(len(result['roles']),6);self.assertEqual(self.store.one('SELECT count(*) n FROM council_votes')['n'],6)
        self.assertEqual(result['receipt']['status'],'PARTIAL')

    async def test_13_event_ordering(self):
        bus=self.engine.events;bus.register('acceptance-consumer',types=['acceptance.event'])
        events=[bus.publish('acceptance.event',{'number':i},'acceptance') for i in range(10)]
        rows=bus.poll('acceptance-consumer');self.assertEqual([r['id'] for r in rows],[r['id'] for r in events])
        bus.ack('acceptance-consumer',rows[-1]['id']);self.assertEqual(bus.poll('acceptance-consumer'),[])

    async def test_14_audit_verify(self):
        self.store.event('ACCEPTANCE',{ 'executed':True})
        self.assertTrue(self.store.verify_events()['ok']);self.assertTrue(self.store.verify_evidence()['ok'])

    async def test_15_audit_tamper_detected(self):
        event=self.store.event('ACCEPTANCE',{ 'executed':True})
        with self.store.connect() as c:
            c.execute('DROP TRIGGER events_no_update');c.execute("UPDATE events SET payload_json='{}' WHERE id=?",(event['id'],))
        self.assertFalse(self.store.verify_events()['ok'])

    async def test_16_snapshot_restore(self):
        m=self.mission();self.drain();snapshot=self.engine.snapshots.create()
        self.assertTrue(self.engine.snapshots.verify(snapshot['name'])['ok'])
        self.store.execute("UPDATE sources SET allowed=0 WHERE id=?",(self.source['id'],))
        restored=self.engine.snapshots.restore(snapshot['name'])
        self.assertTrue(restored['ok']);self.assertEqual(self.store.one('SELECT allowed FROM sources WHERE id=?',(self.source['id'],))['allowed'],1)
        claim=self.store.one('SELECT id FROM truth_claims WHERE subject=?',(m['id'],));self.assertTrue(self.engine.truth.verify_claim(claim['id'])['ok'])

    async def test_17_migration_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            settings=Settings(Path(folder),models=(),embedding_model='');settings.ensure()
            with closing(sqlite3.connect(settings.db_path)) as c:
                c.executescript(SCHEMA)
                c.execute('INSERT INTO schema_versions VALUES(1,?)',(now(),))
                c.commit()
            migrated=Store(settings);row=migrated.one('SELECT * FROM migrations WHERE version=101')
            self.assertIsNotNone(row['backup_path']);path=Path(row['backup_path']);self.assertTrue(path.is_file())
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),row['backup_sha256'])
            from danidin.snapshots import Snapshots
            self.assertTrue(Snapshots(migrated,settings).verify(path.name)['ok'])

    async def test_18_ssrf_private_target(self):
        for url in ('https://127.0.0.1/','https://169.254.169.254/','https://[::1]/','https://10.1.2.3/'):
            with self.subTest(url=url),self.assertRaises(PolicyError):assert_public_url(url)

    async def test_19_redirect_policy(self):
        source=self.engine.create_source('https://example.com/facts',terms_checked=True)
        lease=self.engine.policy.grant('redirect-test',['source.fetch'],{'source_ids':[source['id']]})
        replies=[(200,{'content-type':'text/plain'},b'User-agent: *\nAllow: /\n'),(302,{'location':'https://evil.example/facts'},b'')]
        dns=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('93.184.216.34',443))]
        with patch('danidin.network.socket.getaddrinfo',return_value=dns),patch('danidin.network._https_get',side_effect=replies) as get,patch.object(self.engine.fetcher,'_throttle'),self.assertRaises(PolicyError):
            self.engine.fetcher.fetch(source,lease,'redirect-test')
        self.assertEqual(get.call_count,2)

    async def test_20_browser_unavailable_core_boot(self):
        @asynccontextmanager
        async def unavailable():
            raise _Unavailable('Browser deliberately absent in test')
            yield
        before=self.store.one('SELECT count(*) n FROM evidence')['n']
        with patch.object(self.engine.netz,'_session',unavailable):result=await self.engine.netz.dry_run(self.source['id'])
        self.assertFalse(result['available']);self.assertEqual(result['evidence'],[])
        self.assertEqual(self.store.one('SELECT count(*) n FROM evidence')['n'],before)
        m=self.mission();self.drain();self.assertEqual(self.store.one('SELECT status FROM missions WHERE id=?',(m['id'],))['status'],'DONE')

    async def test_21_desktop_commander_absent_core_boot(self):
        with patch.dict('sys.modules',{'desktop_commander':None}):
            e=Engine(Store(self.settings),self.settings);self.addAsyncCleanup(e.stop)
            self.assertFalse(e.status()['desktop_commander_required']);e.start();await e.stop()
        self.assertTrue(self.store.verify_events()['ok'])

    async def test_22_human_gate_block_resume(self):
        m=self.mission();self.engine.transition_mission(m['id'],'ACTIVE')
        gate=self.engine.gates.request('publication',mission_id=m['id'],reason='Owner must review proposed publication')
        self.assertEqual(self.store.one('SELECT status FROM missions WHERE id=?',(m['id'],))['status'],'WAITING_HUMAN')
        self.assertFalse(self.engine.run_once())
        self.engine.gates.decide(gate['id'],True,owner='master')
        self.assertEqual(self.store.one('SELECT status FROM missions WHERE id=?',(m['id'],))['status'],'ACTIVE')
        self.drain();self.assertEqual(self.store.one('SELECT status FROM missions WHERE id=?',(m['id'],))['status'],'DONE')

    async def test_23_idempotent_retry(self):
        first=self.mission(idempotency_key='acceptance:idempotent');second=self.mission(idempotency_key='acceptance:idempotent')
        self.assertEqual(first['id'],second['id']);self.drain()
        third=self.mission(idempotency_key='acceptance:idempotent');self.assertEqual(first['id'],third['id'])
        self.assertEqual(self.store.one('SELECT count(*) n FROM jobs WHERE mission_id=?',(first['id'],))['n'],3)

    async def test_24_overdue_commitment(self):
        project=self.engine.hila.create_project('Studio acceptance','Finish documented local work')
        commitment=self.engine.hila.create_commitment(project['id'],'Review acceptance evidence',owner='Michael',due_at=now()-10)
        result=self.engine.hila.detect_overdue()
        self.assertIn(commitment['id'],result['overdue_ids']);self.assertEqual(result['external_messages_sent'],0)
        self.assertEqual(self.engine.hila.get_commitment(commitment['id'])['state'],'OVERDUE')
        self.assertTrue(self.engine.hila.state(project['id'])['reminders'])

    async def test_25_knowledge_provenance(self):
        evidence=self.store.put_evidence(b'Observed solar measurement','ACCEPTANCE','knowledge')
        doc=await self.engine.knowledge.add('Solar observation','Observed solar measurement',kind='OBSERVED',provenance='evidence:'+evidence['id'],evidence_id=evidence['id'])
        result=await self.engine.knowledge.search('solar',semantic=False)
        self.assertTrue(result)
        serialized=json.dumps(result);self.assertIn(evidence['id'],serialized);self.assertIn('OBSERVED',serialized)
        self.assertTrue(self.engine.knowledge.get(doc['id']))

    async def test_26_secret_redaction(self):
        secret='owner-acceptance-local-secret';self.engine.secrets.set('ACCEPTANCE_SECRET',secret)
        event=self.store.event('SECRET_REDACTION',{'message':'value '+secret,'password':'sensitive'})
        self.assertNotIn(secret,event['payload_json']);self.assertNotIn('sensitive',event['payload_json'])
        self.assertNotIn('sk-acceptance123456',json.dumps(redact({'message':'Bearer sk-acceptance123456'})))

    async def test_27_concurrent_audit_writes(self):
        before=self.store.one('SELECT count(*) n FROM events')['n']
        def append(i):return Store(self.settings).event('CONCURRENT_AUDIT',{'writer':i})['id']
        with ThreadPoolExecutor(max_workers=4) as pool:identities=list(pool.map(append,range(20)))
        self.assertEqual(len(set(identities)),20);self.assertEqual(self.store.one('SELECT count(*) n FROM events')['n'],before+20)
        self.assertTrue(self.store.verify_events()['ok'])

    async def test_28_api_mutation_security(self):
        from danidin.api import create_app
        app=create_app(self.settings,self.engine)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app,client=('127.0.0.1',1234)),base_url='http://127.0.0.1:7475') as client:
            self.assertIn((await client.post('/api/v1/projects',json={'title':'Unauthorized'})).status_code,(401,403))
            login=await client.post('/api/session',json={'token':self.settings.token_path.read_text().strip()})
            self.assertEqual(login.status_code,200)
            self.assertEqual((await client.post('/api/v1/projects',json={'title':'No CSRF'})).status_code,403)
            nonce=__import__('danidin.ui_bootstrap',fromlist=['issue']).issue(self.settings)
            first=await client.post('/api/bootstrap',json={'nonce':nonce});second=await client.post('/api/bootstrap',json={'nonce':nonce})
            self.assertEqual(first.status_code,200);self.assertEqual(second.status_code,401)

    async def test_29_graceful_shutdown(self):
        self.engine.start();self.assertTrue(self.engine.continuity.marker.exists());await self.engine.stop()
        self.assertFalse(self.engine.running);self.assertFalse(self.engine.continuity.marker.exists())
        receipt=self.store.one("SELECT * FROM receipts WHERE kind='GRACEFUL_SHUTDOWN' ORDER BY created_at DESC LIMIT 1")
        self.assertEqual(receipt['status'],'VERIFIED');self.assertEqual(json.loads(receipt['payload_json'])['running_jobs'],0)

    async def test_30_end_to_end_receipt_verified_truth(self):
        project=self.engine.hila.create_project('Studio Shmidt','Verify the local sovereign research pipeline')
        m=self.mission(project_id=project['id']);self.drain()
        self.assertEqual(self.store.one('SELECT status FROM missions WHERE id=?',(m['id'],))['status'],'DONE')
        detectives=self.store.all('SELECT * FROM detectives WHERE mission_id=?',(m['id'],));self.assertEqual(len(detectives),4)
        claim=self.store.one("SELECT * FROM truth_claims WHERE subject=? AND result='VERIFIED'",(m['id'],))
        self.assertIsNotNone(claim);self.assertTrue(self.engine.truth.verify_claim(claim['id'])['ok'])
        receipt=self.store.one('SELECT * FROM receipts WHERE id=?',(claim['receipt_id'],));self.assertEqual(receipt['status'],'VERIFIED')
        self.assertEqual(self.engine.hila.state(project['id'])['last_verified_receipt']['id'],receipt['id'])
        evidence=json.loads(receipt['evidence_ids_json']);self.assertTrue(evidence);self.assertTrue(self.store.verify_evidence()['ok'])


if __name__=='__main__':unittest.main()
