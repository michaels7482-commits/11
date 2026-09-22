#!/usr/bin/env python3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=(ROOT/'tools/check_p5_serial_successor_eligibility.ps1').read_text(encoding='utf-8')
TEMPLATE=(ROOT/'ci/p5_serial_successor_workflow.yml.template').read_text(encoding='utf-8')

def need(text,needle,label):
    if needle not in text: raise SystemExit(f'P5 SUCCESSOR CONTRACT FAIL: {label}: missing {needle}')
def forbid(text,needle,label):
    if needle in text: raise SystemExit(f'P5 SUCCESSOR CONTRACT FAIL: {label}: forbidden {needle}')

for needle,label in (
    ('QueueCeilingHours = 24','24h queue ceiling'),
    ("status -eq 'in_progress'",'running-owner rejection'),
    ('artifacts?per_page=100','artifact evidence read'),
    ('owner has runtime artifacts; evidence must be processed before successor','artifact evidence-first rule'),
    ('matching-refs/heads/evidence/sos-p5','durable evidence branch read'),
    ('evidence/sos-p5-(runtime|pass)-','runtime/pass evidence scope'),
    ('durable P5 $($Matches[1]) evidence exists in current owner window','durable evidence-first rejection'),
    ('owner still queued below ${QueueCeilingHours}h ceiling','early-transfer rejection'),
    ('P5_SERIAL_SUCCESSOR_ELIGIBLE=1','explicit eligibility marker'),
): need(SCRIPT,needle,label)
for needle,label in (
    ('DORMANT SERIAL SUCCESSOR TEMPLATE','dormant successor'),
    ('cancel-in-progress: false','no auto-cancel'),
    ('runs-on: [self-hosted, Windows, X64]','trusted Windows successor'),
    ('af6f71cc14e8721022f0e1aa442d11b9b4d52223','frozen source'),
    ('c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734','frozen APK'),
): need(TEMPLATE,needle,label)
forbid(TEMPLATE,'-accel off','software emulation')
print('P5 SERIAL SUCCESSOR CONTRACT PASS')
