from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import threading
from urllib.parse import urlsplit

from .config import Settings
from . import __version__
from .policy import Policy, PolicyError, canonical_url, safe_path, check_source_authority
from .runtime_lock import RuntimeLock
from .signals import SCOUTS
from .snapshots import Snapshots
from .storage import Store, canonical_json, now, uid


log = logging.getLogger("danidin")
TERMINAL = {"DONE","BLOCKED","FAILED","CANCELLED","REJECTED","ROLLED_BACK"}
TRANSITIONS = {
 "DRAFT":{"READY","CANCELLED"},"READY":{"ACTIVE","BLOCKED","CANCELLED"},
 "ACTIVE":{"VERIFYING","WAITING_HUMAN","BLOCKED","FAILED","CANCELLED"},
 "WAITING_HUMAN":{"ACTIVE","VERIFYING","REJECTED","CANCELLED"},
 "VERIFYING":{"DONE","FAILED","BLOCKED","ROLLED_BACK","CANCELLED"},
 "DONE":{"ROLLED_BACK"},"BLOCKED":set(),"FAILED":set(),"CANCELLED":set(),"REJECTED":set(),"ROLLED_BACK":set(),
}


class Engine:
    def __init__(self,store=None,settings=None):
        self.settings = settings or (store.settings if store else Settings.from_env())
        self.store = store or Store(self.settings)
        from .events import EventBus
        self.events = EventBus(self.store)
        self.policy = Policy(self.store,self.settings)
        from .network import SourceFetcher
        from .models import ModelRouter
        from .memory import Memory
        from .council import Council
        from .browser import Netz
        self.fetcher = SourceFetcher(self.store,self.settings,self.policy)
        if self.settings.model_backend=="openai-local":
            from .local_openai import OpenAILocalBackend
            self.router=OpenAILocalBackend(self.settings)
        else: self.router = ModelRouter(self.settings)
        self.memory = Memory(self.store,self.router)
        self.council = Council(self.store,self.router)
        self.netz = Netz(self.store,self.settings,self.policy)
        self._task = None
        self._stop = asyncio.Event()
        self._run_lock = threading.RLock()
        self._runtime_lock = RuntimeLock(self.settings.data_dir/"worker.lock")
        self.snapshots = Snapshots(self.store,self.settings,lambda:self.running,self._runtime_lock)
        from .training import TrainingLab
        from .vault import InventionVault
        self.training = TrainingLab(self.store,self.settings)
        self.vault = InventionVault(self.store)
        from .commander import DesktopCommander
        from .assistant import LocalAssistant
        self.commander = DesktopCommander(self.store,self.settings)
        self.assistant = LocalAssistant(self.store,self.router,self.memory,self.commander)
        from .manager import DaniDinManager
        from .scheduler import DurableScheduler
        from .governance import Permissions, HumanGates
        from .orchestration import DetectiveFramework
        from .truth import TruthLedger
        from .exchange import Exchange,ExchangeRouter
        from .council_exchange import V101Council
        from .knowledge import Knowledge
        from .native import NativeTools
        from .secrets import SecretStore
        from .continuity import Continuity
        self.secrets=SecretStore(self.settings)
        self.store.redactor=self.secrets.redact
        self.permissions=Permissions(self.store)
        self.gates=HumanGates(self.store)
        self.manager=DaniDinManager(self.store)
        self.hila=self.manager  # Legacy client/state compatibility; one canonical manager.
        self.scheduler=DurableScheduler(self.store)
        self.truth=TruthLedger(self.store)
        self.detectives=DetectiveFramework(self.store,self.policy,self.permissions)
        self.exchange=Exchange(self.store,self.settings)
        self.exchange_router=ExchangeRouter(self.store,self.settings,self.exchange)
        self.ledger=self.exchange_router.ledger
        self.council_v101=V101Council(self.store,self.exchange_router)
        self.knowledge=Knowledge(self.store,self.memory)
        self.native=NativeTools(self.store,self.settings,self.commander,self.policy,self.permissions)
        self.native.browser=self.netz
        self.continuity=Continuity(self)
        self.assistant.router=self.exchange_router
        self._worker_id=None
        from .enterprise import EnterpriseManager
        from .marathon import MarathonRuntime
        from .task_intake import TaskIntake
        self.enterprise=EnterpriseManager(self)
        self.marathon=MarathonRuntime(self)
        self.intake=TaskIntake(self)
        from .independent_browser import IndependentBrowser
        self.independent_browser=IndependentBrowser(self.store,self.settings,self.policy,self.permissions,self.truth)

    async def ask(self,question): return await self.assistant.ask(question)

    async def owner_independent_browser(self,source_id,*,headed=False,hold_seconds=0):
        from .independent_browser import owner_capture
        return await owner_capture(self,source_id,headed=headed,hold_seconds=hold_seconds)

    def _owner_authority(self,capability,resource):
        scope={'domains':[resource]} if capability.startswith('browser.') else {'resources':[resource]}
        lease=self.policy.grant('master',[capability],scope)
        permission=self.permissions.grant('master',capability,resource,expires_at=lease['expires_at'],
                                          reason='One explicit owner invocation; exact resource and bounded lifetime')
        try:self.permissions.check_tool(self.policy,lease['id'],'master',capability,resource)
        except BaseException:
            self.policy.revoke(lease['id']);self.permissions.revoke(permission['id']);raise
        return lease,permission

    def owner_native(self,method,*args):
        """Owner boundary for UI/MCP. Internal adapters confer no worker authority."""
        if method in {'list_files','read_file','search','preview_write','undo_write'}:
            relative=args[1] if method=='search' and len(args)>1 else args[0] if args else ''
            if method=='undo_write':
                row=self.store.one('SELECT preview_json FROM approvals WHERE id=?',(args[0],))
                if not row:raise ValueError('Unknown approval')
                relative=json.loads(row['preview_json'])['path']
            _,relative=self.commander._path(relative,root_allowed=method in {'list_files','search'})
            capability='filesystem.write' if method in {'preview_write','undo_write'} else 'filesystem.read'
            resource='workspace:'+(relative or '.')
        elif method in {'preview_command','execute'}:
            if method=='execute':
                row=self.store.one('SELECT * FROM approvals WHERE id=?',(args[0],))
                if not row:raise ValueError('Unknown approval')
                preview=json.loads(row['preview_json'])
                if row['action_type']=='file.write':
                    capability='filesystem.write';resource='workspace:'+preview['path']
                elif row['action_type']=='command.run':
                    capability='process.run';resource='process:'+hashlib.sha256(canonical_json({'argv':preview['argv'],'cwd':preview['cwd']}).encode()).hexdigest()
                else:raise PolicyError('Unsupported owner native action')
            else:
                capability='process.run';resource='process:'+hashlib.sha256(canonical_json({'argv':args[0],'cwd':args[1] if len(args)>1 else '.'}).encode()).hexdigest()
        else:raise PolicyError('Unknown owner native method')
        lease,permission=self._owner_authority(capability,resource)
        try:
            self.store.event('OWNER_NATIVE_INVOKED',{'method':method,'capability':capability,'resource':resource,'lease_id':lease['id'],'permission_id':permission['id']})
            return getattr(self.commander,method)(*args)
        finally:
            self.policy.revoke(lease['id']);self.permissions.revoke(permission['id'])

    async def owner_browser_preview(self,source_id,action=None):
        source=self.store.one('SELECT * FROM sources WHERE id=? AND allowed=1',(source_id,))
        if not source:raise PolicyError('Unknown or revoked browser source')
        self._require_source_authority(source)
        action=action or {'type':'navigate'}
        capability='browser.navigate' if action.get('type')=='navigate' else 'browser.interact'
        lease,permission=self._owner_authority(capability,source['domain'])
        try:
            execution=await self.native.invoke(capability,{'source_id':source_id,'action':action},lease['id'],'master')
            return {**execution['result'],'native_evidence':execution['evidence'],'correlation_id':execution['correlation_id']}
        finally:self.policy.revoke(lease['id']);self.permissions.revoke(permission['id'])

    async def owner_browser_execute(self,approval_id):
        row=self.store.one('SELECT * FROM approvals WHERE id=?',(approval_id,))
        if not row:raise ValueError('Unknown browser approval')
        source=self.store.one('SELECT * FROM sources WHERE id=? AND allowed=1',(json.loads(row['preview_json'])['source_id'],))
        if not source:raise PolicyError('Browser source revoked')
        lease,permission=self._owner_authority('browser.interact',source['domain'])
        try:
            execution=await self.native.invoke('browser.execute',{'approval_id':approval_id},lease['id'],'master')
            return {**execution['result'],'native_evidence':execution['evidence'],'correlation_id':execution['correlation_id']}
        finally:self.policy.revoke(lease['id']);self.permissions.revoke(permission['id'])

    @property
    def running(self): return self._task is not None and not self._task.done()

    def status(self):
        counts = {t:self.store.one(f"SELECT count(*) AS n FROM {t}")["n"] for t in
                  ("missions","jobs","findings","sources","approvals","memories","events")}
        budget=self.store.one("SELECT * FROM budgets WHERE scope='monthly'")
        return dict(version=__version__,running=self.running,counts=counts,offline_capable=True,
                    model_inference="Requires installed local models; no automatic download",model_backend=self.settings.model_backend,
                    browser_mode="static offline document, script-disabled",cloud_inference=False,
                    zero_spend=bool(budget['zero_spend']),paid_ceiling_microusd=budget['ceiling_microusd'],
                    backup_encrypted=False,worker_error=getattr(self,"_worker_error",None),
                    native_worker_concurrency=1,desktop_commander_required=False)

    def create_source(self,url,license="unknown",refresh_interval=0,terms_checked=False):
        normalized=canonical_url(url)
        is_fixture=normalized.startswith("fixture://")
        if not is_fixture and not terms_checked: raise PolicyError("Confirm source terms and authorized access first")
        if refresh_interval and refresh_interval<60: raise ValueError("Refresh interval must be zero or at least 60 seconds")
        existing=self.store.one("SELECT * FROM sources WHERE url=?",(normalized,))
        if existing: return existing
        record=dict(id=uid(),url=normalized,domain="fixture" if is_fixture else urlsplit(normalized).hostname,
                    allowed=1,license=str(license)[:500],terms_checked_at=now() if (terms_checked or is_fixture) else None,
                    refresh_interval=float(refresh_interval),last_fetch_at=None)
        with self.store.connect() as c: c.execute("INSERT OR IGNORE INTO sources VALUES(?,?,?,?,?,?,?,?)",tuple(record.values()))
        source=self.store.one("SELECT * FROM sources WHERE url=?",(normalized,))
        if refresh_interval:
            self.store.execute("INSERT OR IGNORE INTO source_refresh_state VALUES(?,?,NULL)",(source["id"],now()))
        self.store.event("SOURCE_AUTHORIZED",{"id":source["id"],"url":normalized})
        return source

    def preview_source(self,url,license="unknown"):
        normalized=canonical_url(url)
        preview=dict(url=normalized,license=str(license)[:500],action="Authorize one exact source",
                     owner_check="Confirm that you may access the source and have checked its terms before approving")
        preview["signature"]=hmac.new(self.policy.key,canonical_json(preview).encode(),hashlib.sha256).hexdigest()
        record=dict(id=uid(),action_type="source.authorize",preview_json=canonical_json(preview),status="PENDING",
                    created_at=now(),decided_at=None,expires_at=now()+600)
        with self.store.connect() as c: c.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,?)",tuple(record.values()))
        self.store.event("APPROVAL_REQUESTED",{"id":record["id"],"action_type":"source.authorize"})
        return {**record,"preview":preview}

    def execute_source(self,approval_id):
        row=self.store.one("SELECT * FROM approvals WHERE id=?",(approval_id,))
        if not row or row["action_type"]!="source.authorize" or row["status"]!="APPROVED" or row["expires_at"]<=now():
            raise PolicyError("Source authorization requires current owner approval")
        preview=json.loads(row["preview_json"])
        signature=preview.pop("signature","")
        expected=hmac.new(self.policy.key,canonical_json(preview).encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature,expected): raise PolicyError("Source preview changed")
        if self.store.execute("UPDATE approvals SET status='EXECUTING' WHERE id=? AND status='APPROVED'",(approval_id,))!=1:
            raise PolicyError("Source approval already consumed")
        try:
            source=self.create_source(preview["url"],preview["license"],terms_checked=True)
            self.store.execute("UPDATE approvals SET status='EXECUTED' WHERE id=?",(approval_id,))
            return dict(ok=True,source=source,approval_id=approval_id)
        except BaseException:
            self.store.execute("UPDATE approvals SET status='FAILED' WHERE id=?",(approval_id,))
            raise

    def _require_source_authority(self, source):
        check_source_authority(self.store, source)

    def _validate_mission(self,title,outcome,source_ids,priority=50):
        if not isinstance(title,str) or not 1<=len(title.strip())<=200: raise ValueError("Title must be 1..200 characters")
        if not isinstance(outcome,str) or not 1<=len(outcome.strip())<=10000: raise ValueError("Outcome must be 1..10000 characters")
        if not isinstance(priority,int) or not 0<=priority<=100: raise ValueError("Priority must be 0..100")
        source_ids=list(dict.fromkeys(source_ids))
        if not 1<=len(source_ids)<=10: raise ValueError("A mission needs 1..10 sources")
        for identity in source_ids:
            source=self.store.one("SELECT * FROM sources WHERE id=? AND allowed=1",(identity,))
            if not source: raise PolicyError("Unknown or revoked source")
            self._require_source_authority(source)
        return source_ids

    def _insert_mission(self,c,title,outcome,source_ids,priority):
        timestamp=now()
        mission=dict(id=uid(),title=title.strip(),outcome=outcome.strip(),status="READY",priority=priority,
                     next_action="Run three scoped scouts per authorized source",next_check_at=timestamp,
                     source_ids_json=canonical_json(source_ids),created_at=timestamp,updated_at=timestamp)
        c.execute("INSERT INTO missions VALUES(?,?,?,?,?,?,?,?,?,?)",tuple(mission.values()))
        for source_id in source_ids:
            for name in SCOUTS:
                c.execute("INSERT INTO jobs(id,mission_id,source_id,scout,status,max_attempts,available_at,created_at) VALUES(?,?,?,?,?,?,?,?)",
                          (uid(),mission["id"],source_id,name,"PENDING",self.settings.max_attempts,timestamp,timestamp))
        return mission

    def _attach_detectives(self,mission):
        parent_id='mission:'+mission['id']
        if not self.store.one('SELECT id FROM detectives WHERE id=?',(parent_id,)):
            self.detectives.spawn(mission['title'],mission_id=mission['id'],detective_id=parent_id,max_children=30)
        for job in self.store.all('SELECT * FROM jobs WHERE mission_id=?',(mission['id'],)):
            if not self.store.one('SELECT id FROM detectives WHERE id=?',(job['id'],)):
                self.detectives.spawn(job['scout'],mission_id=mission['id'],parent_id=parent_id,detective_id=job['id'])
            self.detectives.bind_job(job['id'],job['id'],timeout_seconds=self.settings.job_timeout,
                                     idempotency_key='source:'+job['mission_id']+':'+job['source_id']+':'+job['scout'])

    def create_mission(self,title,outcome,source_ids,priority=50,*,project_id=None,idempotency_key=None):
        source_ids=self._validate_mission(title,outcome,source_ids,priority)
        if project_id is not None and not self.store.one('SELECT id FROM projects WHERE id=?',(project_id,)):
            raise ValueError('Unknown project')
        if idempotency_key is not None and (not isinstance(idempotency_key,str) or not 1<=len(idempotency_key)<=300):
            raise ValueError('Invalid idempotency key')
        with self.store.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            previous=c.execute('SELECT m.* FROM missions m JOIN mission_projects p ON p.mission_id=m.id WHERE p.idempotency_key=?',(idempotency_key,)).fetchone() if idempotency_key else None
            if previous:
                if previous['title']!=title.strip() or previous['outcome']!=outcome.strip() or json.loads(previous['source_ids_json'])!=source_ids:
                    raise PolicyError('Idempotency key was already bound to different work')
                mission=dict(previous)
            else:
                mission=self._insert_mission(c,title,outcome,source_ids,priority)
                c.execute('INSERT INTO mission_projects VALUES(?,?,?)',(mission['id'],project_id,idempotency_key))
        if previous and mission['status'] in TERMINAL:return mission
        self._attach_detectives(mission)
        if previous:return mission
        if project_id:
            state=self.manager.state(project_id)
            self.manager.update_project(project_id,phase='EXECUTION',open_queue=state['open_queue']+[mission['id']],
                                     source_refs=list(dict.fromkeys(state['source_of_truth_refs']+['source:'+s for s in source_ids])),
                                     next_safe_action='Execute authorized source jobs and verify their evidence')
        self.store.event("MISSION_CREATED",{"title":title,"sources":source_ids,"scouts":list(SCOUTS)},mission["id"])
        self.store.event("MISSION_PLANNED",{"jobs":len(source_ids)*len(SCOUTS)},mission["id"])
        return mission

    def transition_mission(self,mission_id,state):
        if state=='DONE':
            claim=self.store.one("SELECT id FROM truth_claims WHERE subject=? AND result='VERIFIED' ORDER BY created_at DESC LIMIT 1",(mission_id,))
            if not claim or not self.truth.verify_claim(claim['id'])['ok']:
                raise PolicyError('DONE requires an executed receipt and currently verified truth claim')
        with self.store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT status FROM missions WHERE id=?",(mission_id,)).fetchone()
            if not row: raise ValueError("Unknown mission")
            old=row["status"]
            if state not in TRANSITIONS.get(old,set()): raise ValueError(f"Illegal transition {old} -> {state}")
            next_action=None if state in TERMINAL else "Continue pending jobs and verify evidence"
            next_check=None if state in TERMINAL else now()+self.settings.worker_poll
            c.execute("UPDATE missions SET status=?,next_action=?,next_check_at=?,updated_at=? WHERE id=?",
                      (state,next_action,next_check,now(),mission_id))
        self.store.event("MISSION_STATE_CHANGED",{"from":old,"to":state},mission_id)
        self.intake.reconcile_missions(mission_id)
        return self.store.one("SELECT * FROM missions WHERE id=?",(mission_id,))

    def cancel(self,mission_id):
        with self._run_lock:
            result=self.transition_mission(mission_id,"CANCELLED")
            self.store.execute("UPDATE jobs SET status='CANCELLED',finished_at=?,locked_until=NULL WHERE mission_id=? AND status IN ('PENDING','RETRY','RUNNING')",(now(),mission_id))
            for lease in self.store.all("SELECT lease_id FROM jobs WHERE mission_id=? AND lease_id IS NOT NULL",(mission_id,)):
                self.policy.revoke(lease["lease_id"])
            if self.store.one('SELECT id FROM detectives WHERE id=?',('mission:'+mission_id,)):
                self.detectives.cancel('mission:'+mission_id)
            return result

    def schedule(self,title,outcome,source_ids,interval_seconds):
        source_ids=self._validate_mission(title,outcome,source_ids)
        if not 60<=interval_seconds<=31_536_000: raise ValueError("Schedule interval must be 60s..1year")
        record=dict(id=uid(),title=title,outcome=outcome,source_ids_json=canonical_json(source_ids),
                    interval_seconds=float(interval_seconds),next_run_at=now(),enabled=1,created_at=now())
        with self.store.connect() as c: c.execute("INSERT INTO schedules VALUES(?,?,?,?,?,?,?,?)",tuple(record.values()))
        self.store.event("SCHEDULE_CREATED",{"id":record["id"],"interval_seconds":interval_seconds})
        return record

    def _due_schedules(self):
        created=[]
        with self.store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            due=c.execute("SELECT * FROM schedules WHERE enabled=1 AND next_run_at<=?",(now(),)).fetchall()
            for row in due:
                ids=json.loads(row["source_ids_json"])
                revoked=any(not c.execute("SELECT id FROM sources WHERE id=? AND allowed=1",(s,)).fetchone() for s in ids)
                if revoked:
                    c.execute("UPDATE schedules SET enabled=0 WHERE id=?",(row["id"],)); continue
                # One catch-up mission per schedule, never a backlog explosion.
                mission=self._insert_mission(c,row["title"],row["outcome"],ids,50)
                c.execute("UPDATE schedules SET next_run_at=? WHERE id=?",(now()+row["interval_seconds"],row["id"]))
                created.append((row["id"],mission["id"]))
            refresh=c.execute("SELECT s.*,r.next_run_at,r.mission_id FROM sources s JOIN source_refresh_state r ON r.source_id=s.id WHERE s.allowed=1 AND s.refresh_interval>=60 AND r.next_run_at<=?",(now(),)).fetchall()
            for source in refresh:
                active=c.execute("SELECT status FROM missions WHERE id=?",(source["mission_id"],)).fetchone() if source["mission_id"] else None
                if active and active["status"] not in TERMINAL: continue
                mission=self._insert_mission(c,"Refresh authorized source",source["url"],[source["id"]],30)
                c.execute("UPDATE source_refresh_state SET next_run_at=?,mission_id=? WHERE source_id=?",(now()+source["refresh_interval"],mission["id"],source["id"]))
                created.append(("source:"+source["id"],mission["id"]))
        for schedule_id,mission_id in created: self.store.event("SCHEDULE_FIRED",{"schedule_id":schedule_id},mission_id)

    def _dispatch_schedule(self,schedule,dispatch):
        if schedule.get('metadata',{}).get('marathon_loop'):
            return self.marathon.dispatch(schedule,dispatch)
        if schedule['source_ids']:
            mission=self.create_mission(schedule['title'],schedule['outcome'] or schedule['title'],schedule['source_ids'],
                                        project_id=schedule.get('metadata',{}).get('project_id'),idempotency_key=dispatch['idempotency_key'])
            return {'mission_id':mission['id'],'idempotency_key':dispatch['idempotency_key']}
        # An empty source list is a local reminder, with actual durable telemetry.
        evidence=self.store.put_evidence(canonical_json({'schedule_id':schedule['id'],'dispatch_id':dispatch['id'],'title':schedule['title']}).encode(),'SCHEDULE_REMINDER',schedule['id'],suffix='.json')
        receipt=self.truth.receipt('SCHEDULE_REMINDER',schedule['id'],'VERIFIED',{'dispatch_id':dispatch['id'],'action':'local_inbox_reminder'},[evidence['id']])
        return {'receipt_id':receipt['id'],'evidence_id':evidence['id']}

    def recover(self):
        timestamp=now()
        resumed=0
        for receipt in self.store.all("SELECT r.*,j.status,j.locked_until FROM job_receipts r JOIN jobs j ON j.id=r.job_id WHERE j.status='RETRY' OR (j.status='RUNNING' AND j.locked_until<=?)",(timestamp,)):
            result=json.loads(receipt['result_json'])
            ev=self.store.one('SELECT * FROM evidence WHERE id=?',(receipt['evidence_id'],))
            try:valid=bool(ev) and hashlib.sha256(safe_path(self.settings.evidence_dir,ev['path']).read_bytes()).hexdigest()==ev['sha256']
            except (OSError,ValueError):valid=False
            fingerprint=hashlib.sha256(canonical_json({'job_id':receipt['job_id'],'result':result,'evidence_sha256':ev['sha256'] if ev else None}).encode()).hexdigest()
            audited=self.detectives.verify_receipt(receipt['id'])
            if audited['ok'] and audited['execution_ok'] and valid and hmac.compare_digest(fingerprint,receipt['fingerprint']) and result.get('ok') is True and result.get('acceptance_checks') and all(c.get('passed') is True for c in result['acceptance_checks']):
                resumed+=self.store.execute("UPDATE jobs SET status='DONE',finished_at=?,locked_until=NULL,last_error=NULL WHERE id=? AND status IN ('RUNNING','RETRY')",(timestamp,receipt['job_id']))
        count=self.store.execute("UPDATE jobs SET status=CASE WHEN attempts>=max_attempts THEN 'FAILED' ELSE 'RETRY' END,locked_until=NULL,available_at=?,last_error='Interrupted worker lock expired' WHERE status='RUNNING' AND locked_until<=?",(timestamp,timestamp))
        if count or resumed: self.store.event("JOBS_RECOVERED",{"count":count,'completed_from_execution_receipt':resumed})
        for row in self.store.all("SELECT id FROM missions WHERE status IN ('ACTIVE','VERIFYING')"):
            self._finish(row["id"])
        return dict(recovered=count,completed_from_receipt=resumed)

    def _claim(self):
        with self.store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            predicate=self.detectives.claim_predicate('j')
            job=c.execute("SELECT j.* FROM jobs j JOIN missions m ON m.id=j.mission_id WHERE j.status IN ('PENDING','RETRY') AND j.attempts<j.max_attempts AND j.available_at<=? AND m.status IN ('READY','ACTIVE') AND "+predicate+" ORDER BY m.priority DESC,j.created_at,j.id LIMIT 1",(now(),)).fetchone()
            if not job: return None
            c.execute("UPDATE jobs SET status='RUNNING',attempts=attempts+1,locked_until=? WHERE id=?",(now()+self.settings.lease_seconds,job["id"]))
            result=dict(job); result["attempts"]+=1
            return result

    def _cached(self,job):
        return self.store.one("SELECT f.* FROM findings f JOIN mission_findings mf ON mf.finding_id=f.id WHERE mf.mission_id=? AND f.source_id=? ORDER BY f.observed_at DESC LIMIT 1",(job["mission_id"],job["source_id"]))

    def _job(self,job):
        subject="detective:"+job["id"]
        source=self.store.one("SELECT * FROM sources WHERE id=? AND allowed=1",(job["source_id"],))
        if not source: raise PolicyError("Source permission revoked")
        self._require_source_authority(source)
        mission=self.store.one("SELECT * FROM missions WHERE id=?",(job["mission_id"],))
        if mission["status"] in TERMINAL: return
        lease=self.policy.grant(subject,["source.fetch"],{"source_ids":[source["id"]]})
        permission=self.permissions.grant(subject,'source.fetch',source['id'],expires_at=lease['expires_at'],
                                          reason='Authorized mission source, constrained to this detective and lease lifetime')
        self.permissions.check_tool(self.policy,lease['id'],subject,'source.fetch',source['id'])
        self.detectives.checkpoint(job['id'],'STARTED',{'source_id':source['id'],'attempt':job['attempts']})
        self.store.execute("UPDATE jobs SET lease_id=? WHERE id=?",(lease["id"],job["id"]))
        self.store.event("SCOUT_STARTED",{"job_id":job["id"],"role":job["scout"]},mission["id"])
        try:
            cached=self._cached(job)
            if cached:
                title,text=cached["title"],cached["summary"]
                finding=cached; novel=False
            else:
                fetched=self.fetcher.fetch(source,lease,subject)
                self.policy.check(lease["id"],subject,"source.fetch",source["id"])
                self.permissions.check(subject,'source.fetch',source['id'])
                if not self.store.one("SELECT id FROM sources WHERE id=? AND allowed=1",(source["id"],)):
                    raise PolicyError("Source revoked during fetch")
                raw=fetched["raw"]
                digest=hashlib.sha256(raw).hexdigest()
                existing=self.store.one("SELECT * FROM findings WHERE source_id=? AND raw_hash=?",(source["id"],digest))
                title,text=fetched.get("title",source["url"]),fetched["text"][:40000]
                novel=existing is None
                if existing: finding=existing
                else:
                    evidence=self.store.put_evidence(raw,"SOURCE_DOCUMENT",mission["id"],
                        dict(url=source["url"],license=source["license"],trust="UNTRUSTED_DATA"),".txt")
                    score,reasons=SCOUTS[job["scout"]].assess(mission,title,text,novel)
                    finding=dict(id=uid(),source_id=source["id"],mission_id=mission["id"],scout=job["scout"],
                                 title=title[:500],summary=text,raw_hash=digest,observed_at=now(),evidence_id=evidence["id"],
                                 score=score,reasons_json=canonical_json(reasons))
                    with self.store.connect() as c:
                        c.execute("INSERT INTO findings VALUES(?,?,?,?,?,?,?,?,?,?,?)",tuple(finding.values()))
                        memory_id="finding-"+finding["id"]
                        content=(title+"\n"+text)[:40000]
                        c.execute("INSERT INTO memories VALUES(?,?,?,?,?,?,?,?,?)",(memory_id,"OBSERVED",content,"evidence:"+evidence["id"],.7,now()+30*86400,now(),None,None))
                        c.execute("INSERT INTO memory_fts(content,memory_id) VALUES(?,?)",(content,memory_id))
                    self.store.event("FINDING_RECORDED",{"id":finding["id"],"hash":digest,"evidence_id":evidence["id"]},mission["id"])
                self.store.execute("UPDATE sources SET last_fetch_at=? WHERE id=?",(now(),source["id"]))
                self.store.event("SOURCE_FETCHED",{"id":source["id"],"hash":digest,"reused":not novel},mission["id"])
            self.store.execute("INSERT OR IGNORE INTO mission_findings VALUES(?,?)",(mission["id"],finding["id"]))
            score,reasons=SCOUTS[job["scout"]].assess(mission,title,text,novel)
            self.store.event("SIGNAL_SCORED",{"job_id":job['id'],"finding_id":finding["id"],"scout":job["scout"],"score":score,"reasons":reasons},mission["id"])
            self.store.execute('INSERT OR IGNORE INTO signals VALUES(?,?,?,?,?,?,?,?)',(uid(),mission['id'],job['id'],finding['id'],job['scout'],score,canonical_json(reasons),now()))
            self.detectives.checkpoint(job['id'],'RESULT',{'finding_id':finding['id'],'evidence_id':finding['evidence_id'],'score':score})
            authority=self.permissions.check_tool(self.policy,lease['id'],subject,'source.fetch',source['id'])
            evidence=self.store.one('SELECT * FROM evidence WHERE id=?',(finding['evidence_id'],))
            evidence_valid=bool(evidence) and hashlib.sha256(safe_path(self.settings.evidence_dir,evidence['path']).read_bytes()).hexdigest()==evidence['sha256']==finding['raw_hash']
            checks=[{'name':'evidence_sha256','passed':bool(evidence_valid)},
                    {'name':'permission_and_scoped_lease','passed':authority['authorized'] is True},
                    {'name':'bounded_signal_score','passed':isinstance(score,(int,float)) and 0<=score<=100 and bool(reasons)}]
            self._require_source_authority(source)
            self.detectives.complete(job['id'],'result:'+job['id'],{'ok':all(c['passed'] for c in checks),'acceptance_checks':checks,'finding_id':finding['id'],'role':job['scout'],'score':score,'evidence_sha256':finding['raw_hash']},finding['evidence_id'])
        finally:
            self.policy.revoke(lease["id"])
            self.permissions.revoke(permission['id'])

    def _finish(self,mission_id):
        mission=self.store.one("SELECT * FROM missions WHERE id=?",(mission_id,))
        if not mission or mission["status"] in TERMINAL: return
        if mission['status']=='WAITING_HUMAN' or self.store.one("SELECT id FROM human_gates WHERE mission_id=? AND status='PENDING'",(mission_id,)):return
        states=[r["status"] for r in self.store.all("SELECT status FROM jobs WHERE mission_id=?",(mission_id,))]
        if not states or any(s in {"PENDING","RUNNING","RETRY"} for s in states): return
        if any(s=="FAILED" for s in states):
            if mission["status"]=="READY": self.transition_mission(mission_id,"ACTIVE")
            self.transition_mission(mission_id,"FAILED"); return
        if mission["status"]=="READY": self.transition_mission(mission_id,"ACTIVE")
        if mission["status"]!="VERIFYING": self.transition_mission(mission_id,"VERIFYING")
        ids=self.store.all("SELECT f.evidence_id FROM findings f JOIN mission_findings mf ON f.id=mf.finding_id WHERE mf.mission_id=?",(mission_id,))
        valid=bool(ids)
        for r in ids:
            ev=self.store.one("SELECT * FROM evidence WHERE id=?",(r["evidence_id"],))
            try: valid=valid and bool(ev) and hashlib.sha256(safe_path(self.settings.evidence_dir,ev["path"]).read_bytes()).hexdigest()==ev["sha256"]
            except (OSError,ValueError): valid=False
        claim=self.truth.verify_mission(mission_id)
        valid=valid and claim['result']=='VERIFIED'
        self.transition_mission(mission_id,"DONE" if valid else "FAILED")
        self.store.execute('UPDATE detectives SET status=?,updated_at=? WHERE mission_id=? AND status=\'ACTIVE\'',('COMPLETED' if valid else 'FAILED',now(),mission_id))
        project=self.store.one('SELECT project_id FROM mission_projects WHERE mission_id=?',(mission_id,))
        if valid and project and project['project_id']:
            state=self.manager.state(project['project_id'])
            self.manager.update_project(project['project_id'],last_receipt_id=claim['receipt_id'],
                                     open_queue=[x for x in state['open_queue'] if x!=mission_id],next_safe_action='Review the verified research evidence')

    def _recover_terminal_job_missions(self):
        """Finish missions left non-terminal after all jobs already became terminal.

        A crash can occur after the final job state is persisted but before _finish()
        updates the mission. This recovery is intentionally conservative: missions
        with pending/retry/running/waiting/blocking jobs or pending human gates are
        left untouched.
        """
        active_job_states = {"PENDING", "RUNNING", "RETRY", "WAITING_HUMAN", "BLOCKED"}
        recovered = 0
        candidates = self.store.all(
            "SELECT m.id FROM missions m WHERE m.status IN ('READY','ACTIVE','VERIFYING') "
            "AND EXISTS(SELECT 1 FROM jobs j WHERE j.mission_id=m.id)"
        )
        for row in candidates:
            mission_id = row["id"]
            if self.store.one("SELECT 1 ok FROM human_gates WHERE mission_id=? AND status='PENDING' LIMIT 1", (mission_id,)):
                continue
            states = [x["status"] for x in self.store.all("SELECT status FROM jobs WHERE mission_id=?", (mission_id,))]
            if not states or any(state in active_job_states for state in states):
                continue
            before = self.store.one("SELECT status FROM missions WHERE id=?", (mission_id,))["status"]
            self._finish(mission_id)
            after = self.store.one("SELECT status FROM missions WHERE id=?", (mission_id,))["status"]
            if after != before:
                recovered += 1
                self.store.event("MISSION_STALL_RECOVERED", {"from": before, "to": after}, mission_id)
        return recovered

    def run_once(self):
        with self._run_lock:
            self.intake.poll_inbox()
            self.intake.reconcile_missions()
            self.scheduler.tick(self._dispatch_schedule,limit=10)
            self.manager.detect_overdue()
            self._due_schedules()
            self.recover()
            self.detectives.watchdog()
            self._recover_terminal_job_missions()
            self.detectives.validate_workflow_graph()
            if self._worker_id:self.detectives.heartbeat(self._worker_id,status='IDLE')
            job=self._claim()
            if not job: return False
            self._attach_detectives(self.store.one('SELECT * FROM missions WHERE id=?',(job['mission_id'],)))
            if self._worker_id:self.detectives.mark_running(job['id'],self._worker_id)
            mission=self.store.one("SELECT * FROM missions WHERE id=?",(job["mission_id"],))
            if mission["status"]=="READY": self.transition_mission(mission["id"],"ACTIVE")
            try: self._job(job)
            except Exception as exc:
                # Never log raw credentials or source body in failure messages.
                message=self.secrets.redact(f"{type(exc).__name__}: {str(exc)[:400]}")
                terminal=isinstance(exc,PolicyError) or job["attempts"]>=job["max_attempts"]
                changed=self.store.execute("UPDATE jobs SET status=?,locked_until=NULL,available_at=?,last_error=?,finished_at=? WHERE id=? AND status='RUNNING'",
                  ("FAILED" if terminal else "RETRY",now()+min(30,2**job["attempts"]),message,now() if terminal else None,job["id"]))
                if changed:self.store.event("JOB_FAILED" if terminal else "JOB_RETRY",{"job_id":job["id"],"error":message},mission["id"])
                if terminal and changed:self.detectives.deadletter(job['id'],message)
            self._finish(mission["id"])
            return True

    def start(self):
        if self.running: return
        self._runtime_lock.acquire()
        self._stop=asyncio.Event()
        try:
            self.continuity.boot()
            self._worker_id=self.detectives.register_worker(max_concurrency=1,heartbeat_timeout=min(3600,max(60,self.settings.job_timeout+15)))['id']
            self._task=asyncio.create_task(self._loop())
        except BaseException:
            self._runtime_lock.release(); raise

    async def _loop(self):
        self._worker_error=None
        try:
            while not self._stop.is_set():
                # Keep a strong reference to the executor work. Cancelling
                # to_thread's awaiter does NOT cancel its underlying OS thread.
                iteration=asyncio.create_task(asyncio.to_thread(self.run_once))
                try:
                    worked=await asyncio.shield(iteration)
                    self._worker_error=None
                except asyncio.CancelledError:
                    # Never release the single-writer lock or log a graceful
                    # shutdown while a cancelled loop still has live DB work.
                    # Repeated cancellation requests must not bypass this join.
                    while not iteration.done():
                        try:
                            await asyncio.shield(iteration)
                        except asyncio.CancelledError:
                            continue
                        except Exception:
                            break
                    if iteration.done() and not iteration.cancelled():
                        error=iteration.exception()
                        if error is not None:
                            self._worker_error=f"{type(error).__name__}: cancelled worker iteration failed"
                            log.error("Worker iteration failed while stopping (%s)",type(error).__name__)
                    raise
                except Exception as exc:
                    self._worker_error=f"{type(exc).__name__}: worker iteration failed; retries remain active"
                    log.error("Worker iteration failed (%s)",type(exc).__name__)
                    worked=False
                if not worked:
                    try: await asyncio.wait_for(self._stop.wait(),timeout=self.settings.worker_poll)
                    except TimeoutError: pass
        finally:
            try:self.continuity.shutdown()
            finally:self._runtime_lock.release()

    async def stop(self):
        self._stop.set()
        if self._task:
            await self._task
            self._task=None

    def export_mission(self,mission_id):
        mission=self.store.one("SELECT * FROM missions WHERE id=?",(mission_id,))
        if not mission: raise ValueError("Unknown mission")
        findings=self.store.all("SELECT f.* FROM findings f JOIN mission_findings mf ON f.id=mf.finding_id WHERE mf.mission_id=?",(mission_id,))
        report=canonical_json(dict(mission=mission,findings=findings))
        preview=dict(mission_id=mission_id,path=f"mission-{mission_id}.json",content=report,
                     sha256=hashlib.sha256(report.encode()).hexdigest(),undo="Delete the generated local export file")
        record=dict(id=uid(),action_type="report.export",preview_json=canonical_json(preview),status="PENDING",
                    created_at=now(),decided_at=None,expires_at=now()+600)
        with self.store.connect() as c: c.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,?)",tuple(record.values()))
        self.store.event("APPROVAL_REQUESTED",{"id":record["id"],"action_type":"report.export"},mission_id)
        return {**record,"preview":preview}

    def decide(self,approval_id,approved):
        row=self.store.one("SELECT * FROM approvals WHERE id=?",(approval_id,))
        if row and row['action_type'].startswith('human.'):
            gate=self.store.one('SELECT id FROM human_gates WHERE approval_id=?',(approval_id,))
            if not gate:raise PolicyError('Human gate has no canonical state')
            return self.gates.decide(gate['id'],approved,owner='master')
        if not row or row["status"]!="PENDING" or row["expires_at"]<now(): raise PolicyError("Approval not pending or expired")
        state="APPROVED" if approved else "REJECTED"
        changed=self.store.execute("UPDATE approvals SET status=?,decided_at=? WHERE id=? AND status='PENDING'",(state,now(),approval_id))
        if changed!=1: raise PolicyError("Concurrent approval decision")
        self.store.event("APPROVAL_GRANTED" if approved else "APPROVAL_REJECTED",{"id":approval_id})
        return self.store.one("SELECT * FROM approvals WHERE id=?",(approval_id,))

    def execute_export(self,approval_id):
        row=self.store.one("SELECT * FROM approvals WHERE id=?",(approval_id,))
        if not row or row["status"]!="APPROVED" or row["expires_at"]<now() or row["action_type"]!="report.export":
            raise PolicyError("A valid local export approval is required")
        preview=json.loads(row["preview_json"])
        content=preview["content"].encode()
        if hashlib.sha256(content).hexdigest()!=preview["sha256"]: raise PolicyError("Export preview changed")
        path=safe_path(self.settings.data_dir/"exports",preview["path"])
        if path.exists(): raise PolicyError("Export already exists; create a new preview after deleting it yourself")
        changed=self.store.execute("UPDATE approvals SET status='EXECUTING' WHERE id=? AND status='APPROVED'",(approval_id,))
        if changed!=1: raise PolicyError("Approval already consumed")
        try:
            import os
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"wb") as out: out.write(content); out.flush(); os.fsync(out.fileno())
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            if digest!=preview["sha256"]: raise RuntimeError("Export readback failed")
            self.store.execute("UPDATE approvals SET status='EXECUTED' WHERE id=?",(approval_id,))
            receipt=dict(approval_id=approval_id,path=path.name,sha256=digest)
            self.store.event("ACTION_EXECUTED",receipt)
            return receipt
        except BaseException:
            self.store.execute("UPDATE approvals SET status='FAILED' WHERE id=?",(approval_id,))
            raise
