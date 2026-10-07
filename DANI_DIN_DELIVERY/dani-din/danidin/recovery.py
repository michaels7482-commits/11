"""Owner-invoked recovery when SQLite cannot even open the live database."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import zipfile

from .config import Settings
from .policy import safe_path
from .runtime_lock import RuntimeLock
from .snapshots import Snapshots
from .storage import Store,canonical_json,now,uid


def restore_corrupt_database(settings,name):
    """Verify a clean target independently; preserve raw failed state before repair."""
    original=safe_path(settings.snapshots_dir,name)
    # Validate using a fresh, isolated SQLite instance, not the broken live DB.
    with tempfile.TemporaryDirectory(prefix="dani-restore-validation-") as temporary:
        isolated=Settings(Path(temporary),models=(),embedding_model="")
        isolated.ensure()
        # Keep the same local recovery identity for isolated validation. The key
        # itself is never copied into the snapshot archive.
        isolated.secret_path.write_bytes(settings.secret_path.read_bytes())
        if os.name!="nt": isolated.secret_path.chmod(0o600)
        store=Store(isolated)
        shutil.copyfile(original,isolated.snapshots_dir/name)
        verification=Snapshots(store,isolated).verify(name)
        if not verification["ok"]: raise ValueError("Recovery snapshot invalid: "+verification.get("error","unknown"))
    lock=RuntimeLock(settings.data_dir/"worker.lock")
    lock.acquire()
    try:
        files=[]
        for suffix in ("","-wal","-shm"):
            path=Path(str(settings.db_path)+suffix)
            if path.is_file() and not path.is_symlink(): files.append(path)
        for directory in (settings.evidence_dir,settings.fixtures_dir,settings.data_dir/"exports"):
            files.extend(p for p in directory.rglob("*") if p.is_file() and not p.is_symlink())
        if sum(p.stat().st_size for p in files)>512_000_000: raise ValueError("Failed-state archive exceeds 512MB; preserve raw data manually before recovery")
        forensic=settings.snapshots_dir/f"forensic-database-{int(now())}-{uid()[:12]}.zip"
        with zipfile.ZipFile(forensic,"w",zipfile.ZIP_DEFLATED) as archive:
            manifest={}
            for path in files:
                relative=path.relative_to(settings.data_dir).as_posix()
                archive.write(path,relative)
                manifest[relative]=hashlib.sha256(path.read_bytes()).hexdigest()
            archive.writestr("FORENSIC_MANIFEST.json",canonical_json(dict(integrity_verified=False,reason="Live SQLite could not open",files=manifest)))
        if os.name!="nt": forensic.chmod(0o600)
        # Leave all original bytes in the forensic archive, never overwrite the only copy.
        for suffix in ("","-wal","-shm"):
            Path(str(settings.db_path)+suffix).unlink(missing_ok=True)
        fresh=Store(settings,migration_lock_held=True)
        snapshots=Snapshots(fresh,settings,runtime_lock=lock)
        result=snapshots.restore(name)
        result["forensic_backup"]=forensic.name
        result["forensic_sha256"]=hashlib.sha256(forensic.read_bytes()).hexdigest()
        result["database_recovered"]=True
        fresh.event("DATABASE_RECOVERED",dict(snapshot=name,forensic_backup=forensic.name,sha256=result["forensic_sha256"]))
        return result
    finally: lock.release()
