"""Recoverable worker lifecycle: an unclean marker is evidence, not immortality."""
from __future__ import annotations

import json
import os

from .storage import canonical_json,now,uid


class Continuity:
    def __init__(self,engine):
        self.engine=engine; self.store=engine.store
        self.marker=engine.settings.data_dir/'runtime-unclean.json'
        self.session_id=None

    def boot(self):
        unclean=self.marker.exists()
        with self.store.connect() as c:
            integrity=c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            foreign_keys=c.execute('PRAGMA foreign_key_check').fetchone() is None
        audit=self.store.verify_events()
        if not integrity or not foreign_keys or not audit['ok']:
            raise RuntimeError('Boot blocked: database or audit integrity failed; restore a verified snapshot')
        recovery=self.engine.recover()
        schedules=self.engine.scheduler.reconcile()
        commitments=self.engine.manager.reconcile_boot()
        self.session_id=uid()
        payload={'session_id':self.session_id,'unclean_shutdown':unclean,'integrity':integrity,
                 'foreign_keys':foreign_keys,'audit':audit,'recovery':recovery,'schedules':schedules,'commitments':commitments}
        evidence=self.store.put_evidence(canonical_json(payload).encode(),'BOOT_RECOVERY','runtime',suffix='.json')
        receipt=self.engine.truth.receipt('BOOT_RECOVERY','runtime','VERIFIED',payload,[evidence['id']])
        fd=os.open(self.marker,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as out:
            out.write(canonical_json({'session_id':self.session_id,'started_at':now(),'boot_receipt':receipt['id']}));out.flush();os.fsync(out.fileno())
        return receipt

    def shutdown(self):
        if self.session_id is None:return
        payload={'session_id':self.session_id,'stopped_at':now(),'running_jobs':self.store.one("SELECT count(*) n FROM jobs WHERE status='RUNNING'")['n']}
        evidence=self.store.put_evidence(canonical_json(payload).encode(),'GRACEFUL_SHUTDOWN','runtime',suffix='.json')
        receipt=self.engine.truth.receipt('GRACEFUL_SHUTDOWN','runtime','VERIFIED',payload,[evidence['id']])
        self.marker.unlink(missing_ok=True); self.session_id=None
        return receipt
