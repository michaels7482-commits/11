"""Conservative security classification and explicitly authorized read-only inventory.

Unknown software is protected pending review. This module never disables an
extension, deletes a script, modifies a profile or concludes a device is secure.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import os
from pathlib import Path
import re

from .external_ai import open_artifact_directory, read_artifact, safe_artifact_path
from .storage import canonical_json, now, uid


SCHEMA = """
CREATE TABLE IF NOT EXISTS security_inventory_findings(
 id TEXT PRIMARY KEY,scan_id TEXT NOT NULL,evidence_id TEXT NOT NULL REFERENCES evidence(id),
 finding_json TEXT NOT NULL,created_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS security_inventory_scan ON security_inventory_findings(scan_id);
CREATE TRIGGER IF NOT EXISTS security_inventory_no_update BEFORE UPDATE ON security_inventory_findings
 BEGIN SELECT RAISE(ABORT,'append-only security observations'); END;
CREATE TRIGGER IF NOT EXISTS security_inventory_no_delete BEFORE DELETE ON security_inventory_findings
 BEGIN SELECT RAISE(ABORT,'append-only security observations'); END;
"""


class SecurityDisposition(str, Enum):
    REQUIRED = "REQUIRED"
    ALLOW = "ALLOW"
    REVIEW = "REVIEW"
    REMOVE_CANDIDATE = "REMOVE_CANDIDATE"
    BLOCK = "BLOCK"


@dataclass(frozen=True)
class SoftwareFinding:
    device: str
    surface: str
    software_id: str
    version: str
    source: str
    permissions: tuple[str, ...] = ()
    scripts: tuple[str, ...] = ()


class SecurityClassifier:
    def classify(self, finding: SoftwareFinding, *, provenance_ok: bool, behavior_known: bool, needed: bool) -> SecurityDisposition:
        if not isinstance(finding, SoftwareFinding) or any(type(value) is not bool for value in (provenance_ok, behavior_known, needed)):
            raise ValueError("Security classification requires explicit boolean observations")
        missing_source = not isinstance(finding.source, str) or not finding.source.strip() or finding.source.strip().upper() in {"UNKNOWN", "UNVERIFIED_MANIFEST_OR_SCRIPT"}
        if not provenance_ok or not behavior_known or missing_source:
            return SecurityDisposition.REVIEW
        return SecurityDisposition.REQUIRED if needed else SecurityDisposition.ALLOW

    @staticmethod
    def incident_claim(*, evidence: list[str], claim: str, store=None) -> dict:
        from .truth import TruthLedger
        if not isinstance(claim, str) or claim not in {"COMPROMISED", "THEFT", "MALWARE", "OBSERVED", "SUSPECTED"}:
            raise ValueError("Unknown security observation claim")
        if not isinstance(evidence, list) or not 1 <= len(evidence) <= 100 or any(not isinstance(item, str) or not item for item in evidence) or store is None:
            raise RuntimeError("SECURITY_CLAIM_WITHOUT_EVIDENCE")
        if not all(check["passed"] for check in TruthLedger(store).evidence_checks(evidence)):
            raise RuntimeError("SECURITY_CLAIM_WITHOUT_INTACT_EVIDENCE")
        result = {"claim": claim, "evidence": list(dict.fromkeys(evidence)), "status": "EVIDENCE_RECORDED",
                  "claim_scope": "cited observation bytes exist; malware, compromise, theft and attribution still require qualified review"}
        result["receipt"] = TruthLedger(store).receipt("SECURITY_OBSERVATION", "security", "REVIEW", result, evidence)
        return result


class BrowserInventory:
    """Inspect only extension manifests and userscripts below an authorized root.

    Profile authorization is supplied by the trusted caller. This adapter does
    not grant permission: its API/native caller must check owner scope first.
    No passwords, cookies, history or browser preferences are opened.
    """

    def __init__(self, root, profile, *, authorized=False, store=None, device="authorized-local-profile",
                 max_files=200, max_bytes=2_000_000, max_entries=2000):
        if type(authorized) is not bool or not authorized:
            raise ValueError("Explicit profile inventory authorization is required")
        if not isinstance(device, str) or not device.strip() or len(device) > 128:
            raise ValueError("Invalid inventory device label")
        for name, value, maximum in (("max_files", max_files, 1000), ("max_bytes", max_bytes, 20_000_000), ("max_entries", max_entries, 10000)):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError("Invalid inventory " + name)
        self.root, self.profile = Path(root).absolute(), profile
        self.path = safe_artifact_path(self.root, profile)
        if not self.path.is_dir():
            raise ValueError("Authorized inventory profile is unavailable")
        self.store, self.device = store, device
        self.max_files, self.max_bytes, self.max_entries = max_files, max_bytes, max_entries

    @staticmethod
    def _strings(value):
        return [item[:200] for item in value[:100] if isinstance(item, str)] if isinstance(value, list) else []

    def scan(self):
        findings, warnings = [], []
        pending = deque()
        for name in ("Extensions", "Userscripts", "UserScripts"):
            relative = self.profile + "/" + name
            try:
                path = safe_artifact_path(self.root, relative)
                if path.is_dir():
                    pending.append(path)
            except (OSError, ValueError):
                warnings.append("Unsupported symlink or inaccessible inventory directory")
        examined = entries = bytes_read = 0
        complete = not warnings
        while pending:
            directory = pending.popleft()
            directory_descriptor = None
            try:
                directory_descriptor = open_artifact_directory(self.root, directory.relative_to(self.root).as_posix())
                iterator = os.scandir(directory_descriptor)
            except (OSError, ValueError):
                if directory_descriptor is not None:
                    os.close(directory_descriptor)
                complete = False
                warnings.append("Inventory directory became unavailable")
                continue
            # scandir(fd) does not own the descriptor. Its own descriptor remains
            # valid after closing ours, and no pathname race follows a symlink.
            os.close(directory_descriptor)
            with iterator:
                for entry in iterator:
                    entries += 1
                    if entries > self.max_entries:
                        complete = False
                        warnings.append("Directory entry limit reached")
                        pending.clear()
                        break
                    if entry.is_symlink():
                        complete = False
                        warnings.append("Symlink entry skipped; original protected")
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(directory / entry.name)
                        continue
                    relative = (directory / entry.name).relative_to(self.root).as_posix()
                    in_extensions = (directory / entry.name).is_relative_to(self.path / "Extensions")
                    if not entry.is_file(follow_symlinks=False) or not ((in_extensions and entry.name == "manifest.json") or (not in_extensions and entry.name.endswith(".user.js"))):
                        continue
                    if examined >= self.max_files or bytes_read >= self.max_bytes:
                        complete = False
                        warnings.append("Inventory file or byte limit reached")
                        pending.clear()
                        break
                    examined += 1
                    try:
                        data = read_artifact(self.root, relative, self.max_bytes - bytes_read, allow_empty=True)
                        bytes_read += len(data)
                        text = data.decode("utf8")
                        if in_extensions:
                            manifest = json.loads(text)
                            if not isinstance(manifest, dict):
                                raise ValueError("Manifest must be an object")
                            name = manifest.get("name", entry.name)
                            version = manifest.get("version", "unknown")
                            permissions = self._strings(manifest.get("permissions", [])) + self._strings(manifest.get("host_permissions", []))
                            scripts = []
                            for content in manifest.get("content_scripts", [])[:100]:
                                if isinstance(content, dict):
                                    scripts.extend(self._strings(content.get("js", [])))
                        else:
                            name_match = re.search(r"^\s*//\s*@name\s+(.{1,200})$", text, re.MULTILINE)
                            version_match = re.search(r"^\s*//\s*@version\s+(.{1,100})$", text, re.MULTILINE)
                            name, version = name_match.group(1) if name_match else entry.name, version_match.group(1) if version_match else "unknown"
                            permissions, scripts = [], [entry.name]
                        finding = {"device": self.device, "surface": "extension" if in_extensions else "userscript", "software_id": relative,
                                   "name": str(name)[:200], "version": str(version)[:100], "source": "UNVERIFIED_MANIFEST_OR_SCRIPT",
                                   "permissions": permissions[:100], "scripts": scripts[:100], "sha256": hashlib.sha256(data).hexdigest(),
                                   "disposition": SecurityDisposition.REVIEW.value, "protected_original": True}
                        findings.append(finding)
                    except (OSError, ValueError, UnicodeError, TypeError, RecursionError):
                        complete = False
                        warnings.append("Malformed, oversized or changing software artifact protected for review")
            if entries > self.max_entries or examined >= self.max_files or bytes_read >= self.max_bytes:
                if pending:
                    complete = False
                    warnings.append("Inventory bounds reached before all directories were inspected")
                pending.clear()
        result = {"scan_id": uid(), "mode": "READ_ONLY", "complete": complete, "findings": findings,
                  "bytes_read": bytes_read, "files_examined": examined, "warnings": list(dict.fromkeys(warnings))[:20],
                  "claim_scope": "bounded local inventory observations; not behavioral analysis or device security certification"}
        if self.store is not None:
            from .truth import TruthLedger
            with self.store.connect() as connection:
                connection.executescript(SCHEMA)
            evidence = self.store.put_evidence(canonical_json(result).encode(), "SECURITY_INVENTORY", result["scan_id"], suffix=".json")
            with self.store.connect() as connection:
                for finding in findings:
                    connection.execute("INSERT INTO security_inventory_findings VALUES(?,?,?,?,?)",
                                       (uid(), result["scan_id"], evidence["id"], canonical_json(finding), now()))
            result["receipt"] = TruthLedger(self.store).receipt("SECURITY_INVENTORY", result["scan_id"], "COMPLETED" if complete else "PARTIAL", result, [evidence["id"]])
            result["evidence_id"] = evidence["id"]
        return result
