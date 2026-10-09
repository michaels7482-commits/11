#!/usr/bin/env python3
"""HILA/DANI-DIN proof-first universal outcome gate, v1.

This external executable gate can be invoked from CI or a local release path.
It CANNOT constrain ChatGPT's conversational model unless that path calls it.
Evidence is a file *integrity* check, not proof of human approval authenticity.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

COMPLETE = 'VERIFIED_COMPLETE'
REVIEW = 'REVIEW_REQUIRED'
BLOCKED = 'BLOCKED'
IMAGE_SIGNATURES = {'.png': b'\x89PNG\r\n\x1a\n', '.jpg': b'\xff\xd8\xff', '.jpeg': b'\xff\xd8\xff'}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def verify_evidence(evid: dict, root: Path) -> list[str]:
    faults = []
    pstr = evid.get('path')
    checksum = evid.get('sha256')
    if not isinstance(pstr, str) or not pstr or not isinstance(checksum, str) or len(checksum) != 64:
        return ['Missing file path or complete SHA-256']
    p = Path(pstr)
    if p.is_absolute() or '..' in p.parts:
        return ['Evidence must be inside the package; external paths rejected']
    path = (root / p).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        return ['Evidence file not found inside package']
    if path.stat().st_size == 0:
        faults.append('Evidence is empty')
    try:
        if sha256_file(path).lower() != checksum.lower():
            faults.append('SHA-256 mismatch')
        if evid.get('kind') == 'visual':
            suffix = path.suffix.lower()
            sig = IMAGE_SIGNATURES.get(suffix)
            if not sig or not path.read_bytes()[:len(sig)].startswith(sig):
                faults.append('Not a supported real PNG/JPEG image')
    except OSError as err:
        faults.append(f'Evidence read error: {err}')
    return faults


def evaluate(contract: dict, root: Path) -> dict:
    """Fail-closed: no DONE for missing user-required demo/proof or human signoff."""
    fail, waiting, trace = [], [], []
    task = contract.get('task_id')
    if not isinstance(task, str) or not task:
        fail.append('TASK_ID_MISSING')
    source = contract.get('original_user_request')
    if not isinstance(source, str) or not source.strip():
        fail.append('ORIGINAL_USER_REQUEST_MISSING')
    if contract.get('source_reconciled') is not True:
        fail.append('ORIGINAL_SOURCE_NOT_RECONCILED')
    if contract.get('product_kind') not in ('visual','software','document','research','other'):
        fail.append('PRODUCT_KIND_INVALID')

    evidence = contract.get('evidence', {})
    if not isinstance(evidence, dict):
        evidence = {}
        fail.append('EVIDENCE_INVALID')
    for key, item in evidence.items():
        problems = verify_evidence(item, root) if isinstance(item, dict) else ['Invalid evidence object']
        for problem in problems:
            fail.append(f'EVIDENCE_{key}: {problem}')
        if not problems:
            trace.append({'evidence_id':key,'sha256':item['sha256'],'path':item['path'],'verified':'FILE_INTEGRITY_ONLY'})

    required_kinds = ['deliverable','readback','independent_qc']
    if contract.get('visual_proof_required') is True:
        required_kinds.append('visual_preview')
    if contract.get('source_reconciled') is True:
        required_kinds.append('original_source')
    if contract.get('requires_physical_acceptance') is True:
        required_kinds.append('physical_test')
    for key in required_kinds:
        if key not in evidence:
            fail.append(f'REQUIRED_EVIDENCE_MISSING:{key}')
    if contract.get('visual_proof_required') is not True and contract.get('product_kind') == 'visual':
        fail.append('VISUAL_PRODUCT_REQUIRES_VISUAL_PROOF')
    if contract.get('visual_proof_required') is not True and contract.get('original_user_request','').find('הדמיה') >= 0:
        fail.append('USER_REQUESTED_SIMULATION_BUT_VISUAL_FLAG_FALSE')

    specs = contract.get('acceptance_criteria')
    if not isinstance(specs,list) or not specs:
        fail.append('ACCEPTANCE_CRITERIA_MISSING')
    else:
        seen=set()
        for item in specs:
            if not isinstance(item,dict) or not item.get('id') or not item.get('description'):
                fail.append('ACCEPTANCE_CRITERION_MALFORMED')
                continue
            if item['id'] in seen: fail.append(f'DUPLICATE_CRITERION:{item["id"]}')
            seen.add(item['id'])
            if item.get('result') != 'PASS':
                fail.append(f'CRITERION_NOT_PASSED:{item["id"]}')
            ids = item.get('evidence_ids', [])
            if not isinstance(ids,list) or not ids:
                fail.append(f'CRITERION_UNGROUNDED:{item["id"]}')
            else:
                for evid_id in ids:
                    if evid_id not in evidence or any(v.startswith(f'EVIDENCE_{evid_id}:') for v in fail):
                        fail.append(f'CRITERION_EVIDENCE_UNVERIFIED:{item["id"]}:{evid_id}')

    if contract.get('independent_qc_result') != 'PASS':
        fail.append('INDEPENDENT_QC_NOT_PASS')
    if contract.get('readback_result') != 'PASS':
        fail.append('READBACK_NOT_PASS')
    if contract.get('release_guard_installed') is not True:
        fail.append('RELEASE_PATH_NOT_ENFORCING_GATE')
    if contract.get('owner_approval_required') is True:
        if contract.get('owner_approval_status') != 'APPROVED':
            waiting.append('OWNER_APPROVAL_NOT_VERIFIED')
        if 'owner_approval_record' not in evidence:
            waiting.append('OWNER_APPROVAL_RECORD_MISSING')
    if contract.get('requires_physical_acceptance') is True and contract.get('physical_test_result') != 'PASS':
        fail.append('PHYSICAL_TEST_NOT_PASS')
    if contract.get('creative_source_status') == 'DISPUTED':
        waiting.append('USER_CREATIVE_SOURCE_DISPUTED')

    status = BLOCKED if fail else REVIEW if waiting else COMPLETE
    return {
        'task_id':task,
        'status':status,
        'total_acceptance_criteria':len(specs) if isinstance(specs,list) else 0,
        'verified_evidence_items':len(trace),
        'failures':sorted(set(fail)),
        'waiting_human':sorted(set(waiting)),
        'receipt':{'claim_allowed':status==COMPLETE, 'human_review_needed':bool(waiting), 'last_verified':'Gate checked on current local input only'},
        'evidence_trace':trace,
        'notice':'PASS certifies this configured evidence path only, not model behavior globally or approval authenticity.'
    }


def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument('contract',type=Path)
    p.add_argument('--json-output',type=Path)
    args=p.parse_args()
    doc=json.loads(args.contract.read_text(encoding='utf-8'))
    result=evaluate(doc,args.contract.parent)
    report=json.dumps(result,ensure_ascii=False,indent=2)
    if args.json_output: args.json_output.write_text(report,encoding='utf-8')
    print(report)
    return 0 if result['status']==COMPLETE else 2

if __name__=='__main__': raise SystemExit(main())