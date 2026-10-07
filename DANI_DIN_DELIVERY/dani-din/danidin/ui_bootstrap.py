"""Short-lived, one-use launcher handoff; only a hash is written to disk."""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import time

TTL_SECONDS = 60


def issue(settings) -> str:
    settings.ensure()
    nonce = secrets.token_urlsafe(32)
    digest = hashlib.sha256(nonce.encode("ascii")).hexdigest()
    for path in settings.data_dir.glob("ui-bootstrap-*.json"):
        try:
            if path.stat().st_mtime < time.time() - TTL_SECONDS * 2:
                path.unlink()
        except FileNotFoundError:
            pass
    path = settings.data_dir / ("ui-bootstrap-" + digest + ".json")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump({"hash": digest, "expires_at": time.time() + TTL_SECONDS}, handle)
        handle.flush()
        os.fsync(handle.fileno())
    return nonce


def consume(settings, nonce: str) -> bool:
    if not isinstance(nonce, str) or not 20 <= len(nonce) <= 128 or not nonce.isascii():
        return False
    digest = hashlib.sha256(nonce.encode("ascii")).hexdigest()
    path = settings.data_dir / ("ui-bootstrap-" + digest + ".json")
    claimed = settings.data_dir / ("ui-bootstrap-claimed-" + secrets.token_hex(16) + ".json")
    try:
        # Atomic rename means only one concurrent consumer can claim this nonce.
        path.rename(claimed)
    except FileNotFoundError:
        return False
    try:
        if claimed.is_symlink() or claimed.stat().st_size > 1000:
            return False
        data = json.loads(claimed.read_text(encoding="utf-8"))
        expiry = data.get("expires_at")
        return (isinstance(expiry, (float, int)) and 0 < expiry - time.time() <= TTL_SECONDS
                and secrets.compare_digest(str(data.get("hash", "")), digest))
    except (OSError, ValueError, TypeError):
        return False
    finally:
        claimed.unlink(missing_ok=True)
