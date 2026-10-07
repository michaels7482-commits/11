from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

from .policy import PolicyError, safe_path
from .storage import canonical_json, now, uid
from .runtime_lock import RuntimeLock


class Snapshots:
    """Consistent SQLite + evidence snapshots, verified before any restore."""
    def __init__(self, store, settings, running=lambda: False, runtime_lock=None):
        self.store, self.settings, self.running = store, settings, running
        self.runtime_lock=runtime_lock or RuntimeLock(settings.data_dir/"worker.lock")
        self.journal=settings.data_dir/"restore-journal.json"
        if self.journal.exists(): self.recover_interrupted()

    def _identity_key(self):
        key=self.settings.secret_path.read_bytes().strip()
        if len(key)<32: raise PolicyError("Recovery identity key is invalid")
        return key

    def _sign_manifest(self,manifest):
        body={k:v for k,v in manifest.items() if k!="auth"}
        key=self._identity_key()
        manifest["auth"]={
            "version":1,
            "algorithm":"HMAC-SHA256",
            "key_id":hashlib.sha256(key).hexdigest()[:24],
            "signature":hmac.new(key,canonical_json(body).encode(),hashlib.sha256).hexdigest(),
        }
        return manifest

    def _verify_manifest_auth(self,manifest,path,name):
        auth=manifest.get("auth")
        if not auth:
            # Backward compatibility is intentionally narrow: an old local snapshot
            # is trusted only when the current database still carries the exact
            # immutable package digest recorded at creation time. This path is not
            # available for corrupt-database recovery or transplanted snapshots.
            try:
                row=self.store.one("SELECT sha256 FROM snapshots WHERE name=?",(name,))
            except Exception:
                row=None
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            if row and hmac.compare_digest(str(row.get("sha256", "")),digest):
                return "legacy-local-registry"
            raise PolicyError("Snapshot signature missing; trusted recovery identity unavailable")
        if not isinstance(auth,dict) or auth.get("version")!=1 or auth.get("algorithm")!="HMAC-SHA256":
            raise PolicyError("Invalid snapshot signature metadata")
        key=self._identity_key()
        expected_key_id=hashlib.sha256(key).hexdigest()[:24]
        if not isinstance(auth.get("key_id"),str) or not hmac.compare_digest(auth["key_id"],expected_key_id):
            raise PolicyError("Snapshot recovery identity mismatch")
        body={k:v for k,v in manifest.items() if k!="auth"}
        expected=hmac.new(key,canonical_json(body).encode(),hashlib.sha256).hexdigest()
        if not isinstance(auth.get("signature"),str) or not hmac.compare_digest(auth["signature"],expected):
            raise PolicyError("Snapshot signature mismatch")
        return "hmac-sha256"

    def create(self,allow_corrupt=False):
        name = f"snapshot-{int(now())}-{uid()[:12]}.zip"
        target = self.settings.snapshots_dir / name
        with self.store.lock, tempfile.TemporaryDirectory(dir=self.settings.data_dir) as temporary:
            root = Path(temporary)
            with self.store.connect() as source:
                destination = sqlite3.connect(root / "dani.db")
                try: source.backup(destination)
                finally: destination.close()
            rows = self.store.all("SELECT path,sha256 FROM evidence")
            paths = [root / "dani.db"]
            corrupt=[]
            if not self.store.verify_events()["ok"]: corrupt.append("audit-chain")
            with self.store.connect() as c:
                if c.execute("PRAGMA integrity_check").fetchone()[0]!="ok": corrupt.append("database-integrity")
                if c.execute("PRAGMA foreign_key_check").fetchone(): corrupt.append("foreign-keys")
            if corrupt and not allow_corrupt: raise PolicyError("Corrupt database or audit chain cannot be snapshotted")
            for row in rows:
                original = safe_path(self.settings.evidence_dir, row["path"])
                copied = root / "evidence" / row["path"]
                copied.parent.mkdir(parents=True,exist_ok=True)
                if not original.is_file():
                    if allow_corrupt: corrupt.append(row["path"]); continue
                    raise PolicyError("Missing evidence cannot be snapshotted")
                shutil.copyfile(original,copied)
                if hashlib.sha256(copied.read_bytes()).hexdigest()!=row["sha256"]:
                    if not allow_corrupt: raise PolicyError("Corrupt evidence cannot be snapshotted")
                    corrupt.append(row["path"])
                paths.append(copied)
            for directory in ("fixtures", "exports"):
                for original in sorted((self.settings.data_dir/directory).glob("*")):
                    if original.is_file() and not original.is_symlink():
                        if original.stat().st_size>20_000_000: raise PolicyError("Snapshot file too large")
                        copied = root/directory/original.name
                        copied.parent.mkdir(parents=True,exist_ok=True)
                        shutil.copyfile(original,copied); paths.append(copied)
            manifest = dict(version=1,created_at=now(),encrypted=False,integrity_verified=not corrupt,corrupt_files=corrupt,
                            files={str(p.relative_to(root)).replace(os.sep,"/"):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
            self._sign_manifest(manifest)
            (root/"manifest.json").write_text(canonical_json(manifest),encoding="utf-8")
            temporary_zip = target.with_suffix(".partial")
            try:
                with zipfile.ZipFile(temporary_zip,"w",zipfile.ZIP_DEFLATED) as archive:
                    for p in paths+[root/"manifest.json"]: archive.write(p,p.relative_to(root).as_posix())
                temporary_zip.replace(target)
                if os.name!="nt": target.chmod(0o600)
            finally: temporary_zip.unlink(missing_ok=True)
        result = dict(name=name,path=str(target),sha256=hashlib.sha256(target.read_bytes()).hexdigest(),encrypted=False,integrity_verified=not corrupt)
        self.store.event("SNAPSHOT_CREATED",{k:v for k,v in result.items() if k!="path"})
        if self.store.one("SELECT name FROM sqlite_master WHERE type='table' AND name='snapshots'"):
            self.store.execute("INSERT INTO snapshots VALUES(?,?,?,?,?)",(uid(),name,result['sha256'],now(),canonical_json(result)))
        return result

    def list(self):
        return [dict(name=p.name,size=p.stat().st_size) for p in sorted(self.settings.snapshots_dir.glob("snapshot-*.zip"),reverse=True)]

    def _read(self,name):
        path = safe_path(self.settings.snapshots_dir,name)
        if path.suffix!=".zip": raise PolicyError("Invalid snapshot extension")
        if path.stat().st_size>512_000_000: raise PolicyError("Snapshot exceeds size limit")
        try:
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
                if len(entries)>20000 or sum(i.file_size for i in entries)>512_000_000:
                    raise PolicyError("Snapshot exceeds expansion limits")
                names = [i.filename for i in entries]
                if len(names)!=len(set(names)) or "manifest.json" not in names: raise PolicyError("Invalid snapshot entries")
                for entry in entries:
                    name_parts = Path(entry.filename).parts
                    if "\\" in entry.filename or not name_parts or Path(entry.filename).is_absolute() or ".." in name_parts:
                        raise PolicyError("Unsafe snapshot path")
                    if (entry.external_attr>>16)&0o170000 == 0o120000: raise PolicyError("Snapshot symlink rejected")
                if archive.getinfo("manifest.json").file_size>2_000_000: raise PolicyError("Manifest too large")
                manifest = json.loads(archive.read("manifest.json"))
                if manifest.get("version")!=1 or not isinstance(manifest.get("files"),dict): raise PolicyError("Invalid manifest")
                self._verify_manifest_auth(manifest,path,name)
                if manifest.get("integrity_verified") is False: raise PolicyError("Forensic snapshot contains corruption and cannot be a restore source")
                files = manifest["files"]
                if "dani.db" not in files or set(files)!=(set(names)-{"manifest.json"}): raise PolicyError("Manifest mismatch")
                payload = {}
                for filename,digest in files.items():
                    if filename!="dani.db" and not filename.startswith(("evidence/","fixtures/","exports/")):
                        raise PolicyError("Unexpected snapshot file")
                    data = archive.read(filename)
                    if hashlib.sha256(data).hexdigest()!=digest: raise PolicyError("Snapshot hash mismatch")
                    payload[filename] = data
            # Verify actual schema and DB integrity before replacing anything.
            with tempfile.TemporaryDirectory(dir=self.settings.data_dir) as temporary:
                checked = Path(temporary)/"checked.db"
                checked.write_bytes(payload["dani.db"])
                with closing(sqlite3.connect(checked)) as conn:
                    if conn.execute("PRAGMA integrity_check").fetchone()[0]!="ok": raise PolicyError("Snapshot database corrupt")
                    if conn.execute("SELECT max(version) FROM schema_versions").fetchone()[0] not in {1,101}:
                        raise PolicyError("Unsupported snapshot schema")
                    for row in conn.execute("SELECT path,sha256 FROM evidence"):
                        raw = payload.get("evidence/"+row[0])
                        if raw is None or hashlib.sha256(raw).hexdigest()!=row[1]: raise PolicyError("Snapshot evidence incomplete")
                    from .storage import canonical_json
                    conn.row_factory = sqlite3.Row
                    previous = "0"*64
                    for r in conn.execute("SELECT * FROM events ORDER BY id"):
                        body = {k:r[k] for k in ("trace_id","type","payload_json","created_at","prev_hash")}
                        if r["prev_hash"]!=previous or hashlib.sha256(canonical_json(body).encode()).hexdigest()!=r["hash"]:
                            raise PolicyError("Snapshot audit chain corrupt")
                        previous=r["hash"]
                    if conn.execute("PRAGMA foreign_key_check").fetchone(): raise PolicyError("Snapshot foreign keys invalid")
            return payload,manifest
        except (zipfile.BadZipFile,KeyError,json.JSONDecodeError,sqlite3.DatabaseError) as exc:
            raise PolicyError("Invalid or corrupted snapshot") from exc

    def verify(self,name):
        try:
            _, manifest = self._read(name)
            return dict(ok=True,name=name,files=len(manifest["files"]),encrypted=False)
        except (OSError,ValueError) as exc: return dict(ok=False,name=name,error=str(exc))

    def _apply(self,payload):
            with tempfile.TemporaryDirectory(dir=self.settings.data_dir) as temporary:
                stage = Path(temporary)
                for filename,data in payload.items():
                    p = safe_path(stage,filename)
                    p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
                    if os.name!="nt": p.chmod(0o600)
                for directory in ("evidence","fixtures","exports"):
                    destination = self.settings.data_dir/directory
                    displaced = stage/(directory+"-old")
                    replacement = stage/directory
                    replacement.mkdir(exist_ok=True)
                    if destination.exists(): destination.replace(displaced)
                    replacement.replace(destination)
                    if os.name!="nt": destination.chmod(0o700)
                # DB is switched last; durable restore journal completes a crash-interrupted operation.
                with closing(sqlite3.connect(stage/"dani.db")) as source:
                    with closing(sqlite3.connect(self.settings.db_path)) as target:
                        source.backup(target)

    def _finish_restore(self,name,safety_name,recovered=False):
            self.store.ensure_schema(lock_held=True)
            # Snapshot carries old leases and gates. Restoring never replays old authority.
            self.store.execute("UPDATE leases SET revoked_at=? WHERE revoked_at IS NULL",(now(),))
            self.store.execute("UPDATE approvals SET status='EXPIRED' WHERE status IN ('PENDING','APPROVED','EXECUTING')")
            self.store.execute("UPDATE permissions SET expires_at=? WHERE effect='ALLOW' AND (expires_at IS NULL OR expires_at>?)",(now(),now()))
            from .ledger import Ledger
            Ledger(self.store).configure_budget('monthly',0,zero_spend=True)
            self.store.execute("UPDATE providers SET enabled=0 WHERE kind='CLOUD'")
            self.store.execute("UPDATE human_gates SET status='EXPIRED' WHERE status='PENDING'")
            self.store.execute("UPDATE jobs SET status=CASE WHEN attempts>=max_attempts THEN 'FAILED' ELSE 'RETRY' END,locked_until=NULL,available_at=? WHERE status='RUNNING'",(now(),))
            self.store.event("RESTORE_COMPLETED",dict(name=name,safety_snapshot=safety_name,authority_revoked=True,recovered=recovered,
                                                      zero_spend_restored=True,external_usage_reconciliation_required=True,deny_rules_preserved=True))
            verification = dict(events=self.store.verify_events(),evidence=self.store.verify_evidence())
            if not all(x["ok"] for x in verification.values()): raise RuntimeError("Restore verification failed")
            self.journal.unlink(missing_ok=True)
            return dict(ok=True,name=name,safety_snapshot=safety_name,verification=verification,recovered=recovered)

    def restore(self,name):
        if self.running(): raise PolicyError("Stop worker before restore")
        self.runtime_lock.acquire()
        try:
            with self.store.lock:
                payload,_=self._read(name)
                safety=self.create(allow_corrupt=True)
                record=dict(target=name,safety=safety["name"])
                fd=os.open(self.journal,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
                with os.fdopen(fd,"w",encoding="utf-8") as out:
                    out.write(canonical_json(record)); out.flush(); os.fsync(out.fileno())
                self._apply(payload)
                return self._finish_restore(name,safety["name"])
        finally: self.runtime_lock.release()

    def recover_interrupted(self):
        self.runtime_lock.acquire()
        try:
            with self.store.lock:
                record=json.loads(self.journal.read_text(encoding="utf-8"))
                payload,_=self._read(record["target"])
                self._apply(payload)
                return self._finish_restore(record["target"],record["safety"],recovered=True)
        finally: self.runtime_lock.release()
