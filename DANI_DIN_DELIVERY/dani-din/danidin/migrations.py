"""Versioned additive migration with a verified pre-migration restore archive."""
from __future__ import annotations

import hashlib
import hmac
import importlib
import os
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

from .runtime_lock import RuntimeLock
from .storage import canonical_json, now, uid

VERSION = 101
MODULES = ('manager','scheduler','governance','orchestration','truth','exchange','ledger','council_exchange','knowledge','native','events','browser')


def migration_sql():
    sections=[]
    for module in MODULES:
        schema=getattr(importlib.import_module('.'+module,__package__),'SCHEMA','')
        if schema: sections.append(schema)
    return '\n'.join(sections)


def backup(store):
    settings=store.settings
    name=f'snapshot-pre-v101-{uid()[:12]}.zip'
    target=settings.snapshots_dir/name
    with tempfile.TemporaryDirectory(dir=settings.data_dir) as temporary:
        root=Path(temporary)
        with store.connect() as source:
            with closing(sqlite3.connect(root/'dani.db')) as destination:
                source.backup(destination)
        if not store.verify_events()['ok'] or not store.verify_evidence()['ok']:
            raise RuntimeError('Migration blocked: baseline audit or evidence integrity failed')
        paths=[root/'dani.db']
        for directory in ('evidence','fixtures','exports'):
            for original in sorted((settings.data_dir/directory).glob('*')):
                if original.is_symlink(): raise RuntimeError('Migration snapshot rejects symlinks')
                if original.is_file():
                    if original.stat().st_size>20_000_000: raise RuntimeError('Migration snapshot file exceeds limit')
                    copied=root/directory/original.name;copied.parent.mkdir(exist_ok=True)
                    shutil.copyfile(original,copied); paths.append(copied)
        manifest={'version':1,'created_at':now(),'encrypted':False,'integrity_verified':True,'corrupt_files':[],
                  'files':{p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
        key=settings.secret_path.read_bytes().strip()
        if len(key)<32: raise RuntimeError('Migration recovery identity key is invalid')
        body=dict(manifest)
        manifest['auth']={
            'version':1,
            'algorithm':'HMAC-SHA256',
            'key_id':hashlib.sha256(key).hexdigest()[:24],
            'signature':hmac.new(key,canonical_json(body).encode(),hashlib.sha256).hexdigest(),
        }
        partial=target.with_suffix('.partial')
        try:
            with zipfile.ZipFile(partial,'w',zipfile.ZIP_DEFLATED) as archive:
                for p in paths: archive.write(p,p.relative_to(root).as_posix())
                archive.writestr('manifest.json',canonical_json(manifest))
            partial.replace(target)
            if os.name!='nt': target.chmod(0o600)
        finally: partial.unlink(missing_ok=True)
    return str(target),hashlib.sha256(target.read_bytes()).hexdigest()


def migrate(store, fresh=False, lock_held=False):
    sql=migration_sql()
    with store.connect() as c: version=c.execute('SELECT max(version) FROM schema_versions').fetchone()[0]
    if version==VERSION: return
    if version!=1: raise RuntimeError(f'Unsupported database schema version {version}')
    lock=RuntimeLock(store.settings.data_dir/'worker.lock')
    if not lock_held: lock.acquire()
    try:
        with store.lock:
            with store.connect() as c: version=c.execute('SELECT max(version) FROM schema_versions').fetchone()[0]
            if version==VERSION:return
            path,digest=(None,None) if fresh else backup(store)
            with store.connect() as c:
                # executescript commits an existing transaction: explicitly wrap the script itself.
                c.executescript('BEGIN IMMEDIATE;\n'+sql)
                c.execute('INSERT INTO migrations VALUES(?,?,?,?,?,?)',(VERSION,1,now(),hashlib.sha256(sql.encode()).hexdigest(),path,digest))
                c.execute('INSERT INTO schema_versions VALUES(?,?)',(VERSION,now()))
            store.event('DATABASE_MIGRATED',{'from':1,'to':VERSION,'backup_sha256':digest,'sql_sha256':hashlib.sha256(sql.encode()).hexdigest()})
    finally:
        if not lock_held: lock.release()
