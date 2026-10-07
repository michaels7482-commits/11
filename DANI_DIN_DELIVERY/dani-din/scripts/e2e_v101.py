#!/usr/bin/env python3
"""Publish reproducible local execution evidence, with no private keys or model fiction."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from danidin.config import Settings
from danidin.engine import Engine
from danidin.storage import Store,canonical_json,now


def main():
    destination=ROOT/'artifacts/e2e_v101';destination.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='dani-e2e-') as temporary:
        settings=Settings(Path(temporary),models=(),embedding_model='')
        store=Store(settings);engine=Engine(store,settings)
        project=engine.hila.create_project('Studio Shmidt — V101 acceptance','Prove a local research result with receipts',owner='Michael Shmidt')
        commitment=engine.hila.create_commitment(project['id'],'Complete verified local research',owner='Michael Shmidt',due_at=now()+1800)
        fixture=settings.fixtures_dir/'research.txt';fixture.write_text('User-authored acceptance fixture, CC0.\nMeasured energy efficiency increased by 12 percent across 100 independent test cycles.\nThis is a local software acceptance document, not externally verified scientific research.',encoding='utf-8')
        source=engine.create_source('fixture://research.txt',license='CC0, local acceptance fixture')
        mission=engine.create_mission('Local sovereign research','Retrieve and assess source provenance',[source['id']],project_id=project['id'],idempotency_key='V101:e2e:local-research')
        for _ in range(20):
            if not engine.run_once():break
        mission=store.one('SELECT * FROM missions WHERE id=?',(mission['id'],))
        claim=store.one('SELECT * FROM truth_claims WHERE subject=?',(mission['id'],))
        verification=engine.truth.verify_claim(claim['id']) if claim else {'ok':False}
        if mission['status']!='DONE' or not verification['ok']:raise RuntimeError('End-to-end executable verification failed')
        receipt=store.one('SELECT * FROM receipts WHERE id=?',(claim['receipt_id'],))
        proof={'mission_id':mission['id'],'truth_claim_id':claim['id'],'mission_receipt_id':receipt['id'],'verified':verification['ok']}
        ev=store.put_evidence(canonical_json(proof).encode(),'COMMITMENT_EXECUTION',commitment['id'],suffix='.json')
        fulfilled=engine.truth.receipt('COMMITMENT_EXECUTION',commitment['id'],'VERIFIED',proof,[ev['id']])
        commitment=engine.hila.transition_commitment(commitment['id'],'FULFILLED',evidence_ids=[ev['id']],receipt_id=fulfilled['id'])
        audit=store.verify_events();evidence=store.verify_evidence()
        if not audit['ok'] or not evidence['ok']:raise RuntimeError('E2E audit/evidence integrity failed')
        objects={'mission':mission,'truth_claim':claim,'receipt':receipt,'verification':verification,'project':engine.hila.state(project['id']),
                 'commitment':commitment,'jobs':store.all('SELECT * FROM jobs'),'detectives':engine.detectives.list(),
                 'signals':store.all('SELECT * FROM signals'),'job_receipts':store.all('SELECT * FROM job_receipts'),'audit':audit}
        for name,value in objects.items():(destination/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        manifest=[]
        for row in store.all('SELECT * FROM evidence'):
            path=destination/'evidence'/row['path'];path.parent.mkdir(exist_ok=True)
            shutil.copyfile(settings.evidence_dir/row['path'],path)
            if hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:raise RuntimeError('Copied evidence hash differs')
            manifest.append({k:row[k] for k in ('id','kind','path','sha256')})
        report={'status':'PASS','mission_id':mission['id'],'receipt_id':receipt['id'],'truth_claim_id':claim['id'],
                'executed_jobs':len(objects['jobs']),'detectives':len(objects['detectives']),'signal_assessments':len(objects['signals']),
                'verified_checks':len(verification['checks']),'fulfilled_commitment':commitment['id'],'paid_inference_calls':0,
                'scope':'Actual deterministic local scouts, fixture provenance, receipts and checks. No installed model, live scientific finding or commercial connection is asserted.',
                'evidence':manifest,'audit':audit}
        (destination/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0


if __name__=='__main__':raise SystemExit(main())
