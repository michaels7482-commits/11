"""Machine receipts and bounded claims about executed work, never model prose."""
from __future__ import annotations

import hashlib
import json

from .policy import PolicyError, safe_path
from .storage import canonical_json, now, uid

SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts(
 id TEXT PRIMARY KEY,kind TEXT NOT NULL,subject TEXT NOT NULL,status TEXT NOT NULL,
 payload_json TEXT NOT NULL,evidence_ids_json TEXT NOT NULL,created_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS receipt_subject ON receipts(subject,created_at);
CREATE TABLE IF NOT EXISTS receipt_semantic_keys(
 semantic_key TEXT PRIMARY KEY,receipt_id TEXT UNIQUE NOT NULL REFERENCES receipts(id),created_at REAL NOT NULL);
CREATE TRIGGER IF NOT EXISTS receipt_semantic_keys_no_update BEFORE UPDATE ON receipt_semantic_keys BEGIN SELECT RAISE(ABORT,'append-only receipt semantic keys'); END;
CREATE TRIGGER IF NOT EXISTS receipt_semantic_keys_no_delete BEFORE DELETE ON receipt_semantic_keys BEGIN SELECT RAISE(ABORT,'append-only receipt semantic keys'); END;
CREATE TABLE IF NOT EXISTS truth_claims(
 id TEXT PRIMARY KEY,claim TEXT NOT NULL,subject TEXT NOT NULL,checks_json TEXT NOT NULL,
 evidence_ids_json TEXT NOT NULL,verifier TEXT NOT NULL,result TEXT NOT NULL,
 receipt_id TEXT NOT NULL REFERENCES receipts(id),created_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS truth_subject ON truth_claims(subject,created_at);
CREATE TRIGGER IF NOT EXISTS receipts_no_update BEFORE UPDATE ON receipts BEGIN SELECT RAISE(ABORT,'append-only receipts'); END;
CREATE TRIGGER IF NOT EXISTS receipts_no_delete BEFORE DELETE ON receipts BEGIN SELECT RAISE(ABORT,'append-only receipts'); END;
CREATE TRIGGER IF NOT EXISTS truth_no_update BEFORE UPDATE ON truth_claims BEGIN SELECT RAISE(ABORT,'append-only truth claims'); END;
CREATE TRIGGER IF NOT EXISTS truth_no_delete BEFORE DELETE ON truth_claims BEGIN SELECT RAISE(ABORT,'append-only truth claims'); END;
CREATE TABLE IF NOT EXISTS mission_projects(
 mission_id TEXT PRIMARY KEY REFERENCES missions(id),project_id TEXT REFERENCES projects(id),
 idempotency_key TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS snapshots(
 id TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,sha256 TEXT NOT NULL,created_at REAL NOT NULL,
 metadata_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS signals(
 id TEXT PRIMARY KEY,mission_id TEXT NOT NULL REFERENCES missions(id),
 job_id TEXT NOT NULL REFERENCES jobs(id),finding_id TEXT NOT NULL REFERENCES findings(id),
 role TEXT NOT NULL,score REAL NOT NULL CHECK(score BETWEEN 0 AND 100),
 reasons_json TEXT NOT NULL,created_at REAL NOT NULL,UNIQUE(job_id));
CREATE TABLE IF NOT EXISTS migrations(
 version INTEGER PRIMARY KEY,from_version INTEGER NOT NULL,applied_at REAL NOT NULL,
 sql_sha256 TEXT NOT NULL,backup_path TEXT,backup_sha256 TEXT);
CREATE TABLE IF NOT EXISTS audit_events(
 event_id INTEGER PRIMARY KEY REFERENCES events(id),sequence INTEGER UNIQUE NOT NULL,
 event_hash TEXT NOT NULL,created_at REAL NOT NULL);
INSERT OR IGNORE INTO audit_events SELECT id,id,hash,created_at FROM events;
CREATE TRIGGER IF NOT EXISTS audit_mirror_insert AFTER INSERT ON events BEGIN
 INSERT INTO audit_events(event_id,sequence,event_hash,created_at) VALUES(NEW.id,NEW.id,NEW.hash,NEW.created_at); END;
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_events BEGIN SELECT RAISE(ABORT,'append-only audit'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_events BEGIN SELECT RAISE(ABORT,'append-only audit'); END;
"""


class TruthLedger:
    def __init__(self, store):
        self.store = store
        with store.connect() as c: c.executescript(SCHEMA)

    def evidence_checks(self, identities):
        checks = []
        for identity in dict.fromkeys(identities):
            ev = self.store.one('SELECT * FROM evidence WHERE id=?', (identity,))
            try:
                valid = bool(ev) and hashlib.sha256(safe_path(self.store.settings.evidence_dir, ev['path']).read_bytes()).hexdigest() == ev['sha256']
            except (OSError, ValueError): valid = False
            checks.append({'check':'evidence_sha256','evidence_id':identity,'passed':bool(valid)})
        return checks

    def receipt(self, kind, subject, status, payload, evidence_ids=()):
        from .secrets import redact
        payload = getattr(self.store,'redactor',redact)(payload)
        evidence_ids = list(dict.fromkeys(evidence_ids))
        if status == 'VERIFIED' and (not evidence_ids or not all(x['passed'] for x in self.evidence_checks(evidence_ids))):
            raise PolicyError('Verified receipt requires intact evidence')
        payload_json = canonical_json(payload)
        evidence_ids_json = canonical_json(evidence_ids)
        semantic_key = hashlib.sha256(canonical_json({
            'kind':kind,'subject':subject,'status':status,
            'payload_json':payload_json,'evidence_ids_json':evidence_ids_json,
        }).encode()).hexdigest()
        created = False
        with self.store.connect() as c:
            existing = c.execute('SELECT r.* FROM receipt_semantic_keys k JOIN receipts r ON r.id=k.receipt_id WHERE k.semantic_key=?', (semantic_key,)).fetchone()
            if existing is None:
                # Backfill-safe idempotency: reuse an equivalent append-only receipt created before
                # semantic keys existed instead of duplicating it.
                existing = c.execute('SELECT * FROM receipts WHERE kind=? AND subject=? AND status=? AND payload_json=? AND evidence_ids_json=? ORDER BY created_at,id LIMIT 1',
                                     (kind,subject,status,payload_json,evidence_ids_json)).fetchone()
            if existing is not None:
                try: c.execute('INSERT OR IGNORE INTO receipt_semantic_keys VALUES(?,?,?)', (semantic_key,existing['id'],now()))
                except Exception: pass
                row = dict(existing)
            else:
                row = dict(id=uid(),kind=kind,subject=subject,status=status,payload_json=payload_json,
                           evidence_ids_json=evidence_ids_json,created_at=now())
                c.execute('INSERT INTO receipts VALUES(?,?,?,?,?,?,?)', tuple(row.values()))
                c.execute('INSERT INTO receipt_semantic_keys VALUES(?,?,?)', (semantic_key,row['id'],row['created_at']))
                created = True
        if created:
            self.store.event('RECEIPT_CREATED', {'id':row['id'],'kind':kind,'status':status,
                             'sha256':hashlib.sha256(canonical_json(row).encode()).hexdigest()},subject)
        return {**row,'payload':payload,'evidence_ids':evidence_ids}

    def mission_checks(self, mission_id):
        mission = self.store.one('SELECT * FROM missions WHERE id=?',(mission_id,))
        if not mission: raise ValueError('Unknown mission')
        jobs = self.store.all('SELECT id,source_id,scout,status,attempts,finished_at FROM jobs WHERE mission_id=? ORDER BY id',(mission_id,))
        findings = self.store.all('SELECT f.id,f.evidence_id,f.raw_hash FROM findings f JOIN mission_findings mf ON mf.finding_id=f.id WHERE mf.mission_id=?',(mission_id,))
        evidence_ids = list(dict.fromkeys(r['evidence_id'] for r in findings))
        checks = [{'check':'all_jobs_executed','passed':bool(jobs) and all(j['status']=='DONE' and j['attempts']>0 and j['finished_at'] is not None for j in jobs)},
                  {'check':'findings_present','passed':bool(findings)},
                  {'check':'audit_chain','passed':self.store.verify_events()['ok']}]
        checks += self.evidence_checks(evidence_ids)
        from .signals import SCOUTS
        expected_sources=json.loads(mission['source_ids_json'])
        checks.append({'check':'three_scout_roles_per_source','passed':len(jobs)==len(expected_sources)*len(SCOUTS) and all({j['scout'] for j in jobs if j['source_id']==source}==set(SCOUTS) for source in expected_sources)})
        from .orchestration import DetectiveFramework
        from .governance import Permissions
        from .policy import Policy
        framework=DetectiveFramework(self.store,Policy(self.store,self.store.settings),Permissions(self.store))
        for job in jobs:
            receipt=self.store.one('SELECT * FROM job_receipts WHERE job_id=? ORDER BY created_at DESC LIMIT 1',(job['id'],))
            verified=framework.verify_receipt(receipt['id']) if receipt else {'ok':False,'execution_ok':False}
            checks.append({'check':'audited_job_execution_receipt','job_id':job['id'],'passed':verified['ok'] and verified['execution_ok']})
            signal=self.store.one('SELECT * FROM signals WHERE job_id=?',(job['id'],))
            result=json.loads(receipt['result_json']) if receipt else {}
            checks.append({'check':'persisted_scout_signal','job_id':job['id'],'passed':bool(signal) and signal['role']==job['scout'] and signal['finding_id']==result.get('finding_id') and signal['score']==result.get('score') and result.get('role')==job['scout']})
        for finding in findings:
            ev=self.store.one('SELECT sha256 FROM evidence WHERE id=?',(finding['evidence_id'],))
            checks.append({'check':'finding_content_hash','finding_id':finding['id'],'passed':bool(ev) and finding['raw_hash']==ev['sha256']})
        return checks, evidence_ids, jobs

    def verify_mission(self, mission_id):
        checks, evidence_ids, jobs = self.mission_checks(mission_id)
        verified = all(c['passed'] for c in checks)
        receipt = self.receipt('MISSION_EXECUTION',mission_id,'VERIFIED' if verified else 'FAILED',
                               {'checks':checks,'jobs':jobs,'claim_scope':'authorized documents retrieved and assessed; external assertions are not independently proven'},evidence_ids)
        claim = dict(id=uid(),claim='Authorized source research completed with intact provenance and three executed scout roles',
                     subject=mission_id,checks_json=canonical_json(checks),evidence_ids_json=canonical_json(evidence_ids),
                     verifier='native-mission-verifier-v101',result='VERIFIED' if verified else 'FAILED',
                     receipt_id=receipt['id'],created_at=now())
        with self.store.connect() as c: c.execute('INSERT INTO truth_claims VALUES(?,?,?,?,?,?,?,?,?)',tuple(claim.values()))
        self.store.event('TRUTH_CLAIM_VERIFIED' if verified else 'TRUTH_CLAIM_FAILED',
                         {'id':claim['id'],'receipt_id':receipt['id'],'checks':checks},mission_id)
        return {**claim,'checks':checks,'receipt':receipt,'evidence_ids':evidence_ids}

    def verify_claim(self, identity):
        claim=self.store.one('SELECT * FROM truth_claims WHERE id=?',(identity,))
        if not claim: raise ValueError('Unknown truth claim')
        checks,_,_=self.mission_checks(claim['subject'])
        receipt=self.store.one('SELECT * FROM receipts WHERE id=?',(claim['receipt_id'],))
        return {'ok':claim['result']=='VERIFIED' and bool(receipt) and receipt['status']=='VERIFIED' and all(c['passed'] for c in checks),'checks':checks,'claim':claim}
