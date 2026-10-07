from __future__ import annotations


def check_source_authority(store, source):
    """Legacy owner-authorized sources remain usable; registered retired inputs do not."""
    if not store.one("SELECT name FROM sqlite_master WHERE type='table' AND name='marathon_authority'"):
        return
    keys = (source['id'], 'source:' + source['id'], source['url'])
    for key in keys:
        item = store.one('SELECT state FROM marathon_authority WHERE key=?', (key,))
        if item is not None and item['state'] != 'ACTIVE':
            raise PolicyError('Source authority is no longer active')

import hashlib
import hmac
import ipaddress
import json
import socket
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from .storage import canonical_json, now, uid


class PolicyError(ValueError): pass


def safe_path(base, relative):
    base = Path(base).resolve()
    relative = str(relative)
    if "\\" in relative or "\x00" in relative or Path(relative).is_absolute():
        raise PolicyError("Unsafe path")
    parts = Path(relative).parts
    if not parts or any(p in {"..", "."} for p in parts): raise PolicyError("Unsafe path")
    candidate = (base / relative).resolve()
    if not candidate.is_relative_to(base) or candidate == base: raise PolicyError("Path escapes storage")
    return candidate


def canonical_url(url):
    if not isinstance(url, str) or len(url) > 2048 or any(ord(c) < 32 for c in url):
        raise PolicyError("Invalid URL")
    try: parts = urlsplit(url)
    except ValueError as exc: raise PolicyError("Invalid URL") from exc
    if parts.scheme == "fixture":
        if parts.query or parts.fragment or parts.path not in {"", "/"} or not parts.netloc:
            raise PolicyError("Fixture URL must identify one filename")
        if not all(c.isalnum() or c in "-_." for c in parts.netloc) or ".." in parts.netloc:
            raise PolicyError("Invalid fixture name")
        return "fixture://" + parts.netloc
    try: port = parts.port
    except ValueError as exc: raise PolicyError("Invalid port") from exc
    if parts.scheme.lower() != "https" or not parts.hostname or parts.username or parts.password or port not in {None,443}:
        raise PolicyError("Only public HTTPS sources without credentials are accepted")
    host = parts.hostname.lower().rstrip(".")
    try: host = host.encode("idna").decode("ascii")
    except UnicodeError as exc: raise PolicyError("Invalid domain") from exc
    authority = f"[{host}]" if ":" in host else host
    return urlunsplit(("https",authority,parts.path or "/",parts.query,""))


def assert_public_url(url):
    normalized = canonical_url(url)
    parsed = urlsplit(normalized)
    if parsed.scheme != "https": raise PolicyError("A public HTTPS URL is required")
    host = parsed.hostname
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost",".local",".internal")):
        raise PolicyError("Local/private network is forbidden")
    try: addresses = {info[4][0] for info in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)}
    except socket.gaierror as exc: raise PolicyError("DNS lookup failed") from exc
    if not addresses: raise PolicyError("No public address found")
    for address in addresses:
        try: ip = ipaddress.ip_address(address)
        except ValueError as exc: raise PolicyError("Invalid IP address") from exc
        if not ip.is_global or ip.is_multicast: raise PolicyError("Local/private network is forbidden")
    return normalized


class Policy:
    CAPABILITIES = {"source.fetch", "browser.navigate", "browser.interact", "report.export",
                    "filesystem.read","filesystem.write","process.run","git.read","tests.run",
                    "local.http","model.generate"}

    def __init__(self,store,settings):
        self.store,self.settings = store,settings
        self.key = settings.secret_path.read_bytes().strip()

    def _signature(self, row):
        fields = {k:row[k] for k in ("id","subject","capabilities_json","scope_json","issued_at","expires_at")}
        return hmac.new(self.key,canonical_json(fields).encode(),hashlib.sha256).hexdigest()

    def grant(self, subject, capabilities, scope, ttl=None):
        if not subject or len(subject)>200 or not capabilities or not set(capabilities)<=self.CAPABILITIES:
            raise PolicyError("Invalid capability request")
        ttl = self.settings.lease_seconds if ttl is None else ttl
        if not 0<ttl<=3600: raise PolicyError("Lease TTL must be 0..3600 seconds")
        record = dict(id=uid(),subject=subject,capabilities_json=canonical_json(sorted(set(capabilities))),
                      scope_json=canonical_json(scope),issued_at=now(),expires_at=now()+ttl,revoked_at=None)
        record["signature"] = self._signature(record)
        with self.store.connect() as c: c.execute("INSERT INTO leases VALUES(?,?,?,?,?,?,?,?)",tuple(record.values()))
        self.store.event("LEASE_GRANTED",{"id":record["id"],"subject":subject,"capabilities":capabilities},subject)
        return {**record,"capabilities":capabilities,"scope":scope}

    def check(self, lease_id, subject, capability, target=None):
        row = self.store.one("SELECT * FROM leases WHERE id=?",(lease_id,))
        if not row or row["subject"]!=subject or row["revoked_at"] is not None or row["expires_at"]<=now():
            raise PolicyError("Lease missing, revoked, expired or wrong subject")
        if not hmac.compare_digest(row["signature"],self._signature(row)):
            raise PolicyError("Lease signature mismatch")
        capabilities,scope = json.loads(row["capabilities_json"]),json.loads(row["scope_json"])
        if capability not in capabilities: raise PolicyError("Capability not granted")
        if capability in {"filesystem.read","filesystem.write","process.run","git.read","tests.run","local.http","model.generate"}:
            if target is None or target not in scope.get("resources",[]):
                raise PolicyError("Resource outside lease")
        if target is not None:
            if capability=="source.fetch" and target not in scope.get("source_ids",[]):
                raise PolicyError("Source outside lease")
            if capability.startswith("browser."):
                parts = urlsplit(target)
                domain = parts.hostname if parts.scheme else target
                if domain not in scope.get("domains",[]): raise PolicyError("Domain outside lease")
            if capability=="report.export" and target not in scope.get("mission_ids",[]):
                raise PolicyError("Mission outside lease")
        return {**row,"capabilities":capabilities,"scope":scope}

    def revoke(self,lease_id):
        self.store.execute("UPDATE leases SET revoked_at=? WHERE id=? AND revoked_at IS NULL",(now(),lease_id))
        self.store.event("LEASE_REVOKED",{"id":lease_id})

    def renew(self,lease_id,subject,ttl=None):
        """Renew current authority by issuing a new signed lease; expired grants stay invalid."""
        row=self.store.one("SELECT * FROM leases WHERE id=?",(lease_id,))
        if not row: raise PolicyError("Unknown lease")
        caps=json.loads(row["capabilities_json"])
        self.check(lease_id,subject,caps[0]) if caps[0] not in {"filesystem.read","filesystem.write","process.run","git.read","tests.run","local.http","model.generate"} else self.check(lease_id,subject,caps[0],json.loads(row["scope_json"]).get("resources",[None])[0])
        result=self.grant(subject,caps,json.loads(row["scope_json"]),ttl)
        self.revoke(lease_id)
        self.store.event("LEASE_RENEWED",{"old":lease_id,"new":result["id"]},subject)
        return result
