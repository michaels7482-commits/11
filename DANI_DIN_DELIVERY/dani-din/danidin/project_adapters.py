"""Project-specific asset provenance gates; product/device checks stay pending.

Ramzor canonical backgrounds must match bytes recorded as owner originals and a
recorded source identity. These checks establish provenance record integrity,
not independent legal ownership or completion of a product UI.
"""
from __future__ import annotations

import hashlib
import json

from .external_ai import read_artifact, valid_sha256
from .storage import canonical_json, now, uid
from .truth import TruthLedger


SCHEMA = """
CREATE TABLE IF NOT EXISTS project_adapter_bindings(
 project_id TEXT PRIMARY KEY REFERENCES projects(id),adapter TEXT NOT NULL,
 truth_refs_json TEXT NOT NULL,updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS project_adapter_assets(
 id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id),root TEXT NOT NULL,
 artifact_ref TEXT NOT NULL,sha256 TEXT NOT NULL,origin TEXT NOT NULL,source_identity TEXT NOT NULL,
 provenance_evidence_id TEXT REFERENCES evidence(id),artifact_evidence_id TEXT NOT NULL REFERENCES evidence(id),
 role TEXT NOT NULL,canonical INTEGER NOT NULL,state TEXT NOT NULL CHECK(state IN ('ACTIVE','TOMBSTONED')),
 created_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS project_adapter_assets_project ON project_adapter_assets(project_id);
CREATE TABLE IF NOT EXISTS project_adapter_tombstones(
 asset_id TEXT PRIMARY KEY REFERENCES project_adapter_assets(id),project_id TEXT NOT NULL REFERENCES projects(id),
 sha256 TEXT NOT NULL,source_identity TEXT NOT NULL,reason TEXT NOT NULL,created_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS project_adapter_tombstone_content ON project_adapter_tombstones(project_id,sha256);
CREATE INDEX IF NOT EXISTS project_adapter_tombstone_source ON project_adapter_tombstones(project_id,source_identity);
CREATE TRIGGER IF NOT EXISTS project_adapter_tombstones_no_update BEFORE UPDATE ON project_adapter_tombstones
 BEGIN SELECT RAISE(ABORT,'append-only asset tombstones'); END;
CREATE TRIGGER IF NOT EXISTS project_adapter_tombstones_no_delete BEFORE DELETE ON project_adapter_tombstones
 BEGIN SELECT RAISE(ABORT,'append-only asset tombstones'); END;
"""


def _text(value, name, maximum=300, empty=False):
    if not isinstance(value, str) or "\x00" in value or len(value) > maximum or (not empty and not value.strip()):
        raise ValueError("Invalid " + name)
    return value


class ProjectAdapterGate:
    ADAPTERS = frozenset({"ramzor", "studio", "photography", "playroom", "security", "generic"})
    ORIGINS = frozenset({"owner_original", "ai", "stock", "unknown"})

    def __init__(self, store):
        self.store, self.truth = store, TruthLedger(store)
        with store.connect() as connection:
            connection.executescript(SCHEMA)
            # Preserve earlier tombstones when upgrading this additive adapter
            # schema; a new row ID or filename must not erase rejected identity.
            for asset in connection.execute("SELECT * FROM project_adapter_assets WHERE state='TOMBSTONED'").fetchall():
                connection.execute("INSERT OR IGNORE INTO project_adapter_tombstones VALUES(?,?,?,?,?,?)",
                                   (asset["id"], asset["project_id"], asset["sha256"], asset["source_identity"].strip(),
                                    "Existing tombstone preserved during adapter upgrade", now()))

    def _tombstoned_identity(self, project_id, sha256, source_identity, connection=None):
        sql = "SELECT asset_id FROM project_adapter_tombstones WHERE project_id=? AND (sha256=? OR (?<>'' AND source_identity=?)) LIMIT 1"
        values = (project_id, sha256.lower(), source_identity.strip(), source_identity.strip())
        return bool(connection.execute(sql, values).fetchone() if connection is not None else self.store.one(sql, values))

    def _project(self, project_id):
        _text(project_id, "project identity", 128)
        if not self.store.one("SELECT id FROM projects WHERE id=?", (project_id,)):
            raise ValueError("Unknown project")

    def register_project(self, project_id, truth_refs, *, adapter="generic"):
        self._project(project_id)
        if adapter not in self.ADAPTERS:
            raise ValueError("Unknown project adapter")
        if not isinstance(truth_refs, list) or not 1 <= len(truth_refs) <= 100:
            raise ValueError("Project requires bounded nonempty evidence/receipt references")
        for reference in truth_refs:
            _text(reference, "truth reference", 200)
            if not reference.startswith(("evidence:", "receipt:")) or not reference.split(":", 1)[1]:
                raise ValueError("Project truth references must cite recorded evidence or receipts")
        row = {"project_id": project_id, "adapter": adapter, "truth_refs": list(dict.fromkeys(truth_refs))}
        self.store.execute("INSERT INTO project_adapter_bindings VALUES(?,?,?,?) ON CONFLICT(project_id) DO UPDATE SET adapter=excluded.adapter,truth_refs_json=excluded.truth_refs_json,updated_at=excluded.updated_at",
                           (project_id, adapter, canonical_json(row["truth_refs"]), now()))
        self.store.event("PROJECT_ADAPTER_BOUND", row, project_id)
        return row

    def register_asset(self, project_id, *, root, artifact_ref, sha256, origin, source_identity="",
                       provenance_evidence_id=None, role="background", canonical=True):
        self._project(project_id)
        if not self.store.one("SELECT project_id FROM project_adapter_bindings WHERE project_id=?", (project_id,)):
            raise ValueError("Project adapter must be bound before assets are registered")
        if origin not in self.ORIGINS or type(canonical) is not bool or not valid_sha256(sha256):
            raise ValueError("Invalid asset origin, canonical flag or SHA-256")
        source_identity = _text(source_identity, "asset source identity", empty=True).strip()
        _text(role, "asset role", 100)
        if provenance_evidence_id is not None and not self.store.one("SELECT id FROM evidence WHERE id=?", (provenance_evidence_id,)):
            raise ValueError("Unknown asset provenance evidence")
        if self._tombstoned_identity(project_id, sha256, source_identity):
            raise ValueError("TOMBSTONED_CONTENT_OR_SOURCE")
        data = read_artifact(root, artifact_ref)
        if hashlib.sha256(data).hexdigest() != sha256.lower():
            raise ValueError("Asset bytes do not match SHA-256")
        from pathlib import Path
        evidence = self.store.put_evidence(data, "PROJECT_ASSET", project_id,
                                          {"artifact_ref": artifact_ref, "origin": origin, "source_identity": source_identity}, suffix=".bin")
        row = {"id": uid(), "project_id": project_id, "root": str(Path(root).absolute()), "artifact_ref": artifact_ref,
               "sha256": sha256.lower(), "origin": origin, "source_identity": source_identity,
               "provenance_evidence_id": provenance_evidence_id, "artifact_evidence_id": evidence["id"],
               "role": role, "canonical": int(canonical), "state": "ACTIVE", "created_at": now()}
        with self.store.connect() as connection:
            # Recheck under a write transaction, preventing another process from
            # tombstoning a source between validation and this registration.
            connection.execute("BEGIN IMMEDIATE")
            if self._tombstoned_identity(project_id, sha256, source_identity, connection):
                raise ValueError("TOMBSTONED_CONTENT_OR_SOURCE")
            connection.execute("INSERT INTO project_adapter_assets VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)", tuple(row.values()))
        self.store.event("PROJECT_ASSET_REGISTERED", {"asset_id": row["id"], "project_id": project_id, "sha256": row["sha256"], "origin": origin}, project_id)
        return row

    def tombstone(self, asset_id, *, reason):
        _text(reason, "asset tombstone reason", 1000)
        asset = self.store.one("SELECT * FROM project_adapter_assets WHERE id=?", (asset_id,))
        if not asset:
            raise ValueError("Unknown project asset")
        with self.store.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("INSERT OR IGNORE INTO project_adapter_tombstones VALUES(?,?,?,?,?,?)",
                               (asset_id, asset["project_id"], asset["sha256"], asset["source_identity"].strip(), reason, now()))
            connection.execute("UPDATE project_adapter_assets SET state='TOMBSTONED' WHERE id=?", (asset_id,))
        self.store.event("PROJECT_ASSET_TOMBSTONED", {"asset_id": asset_id, "sha256": asset["sha256"],
                                                     "source_identity": asset["source_identity"].strip(), "reason": reason,
                                                     "original_preserved": True}, asset["project_id"])
        return {"id": asset_id, "state": "TOMBSTONED", "original_preserved": True}

    def _truth_reference(self, reference):
        prefix, identity = reference.split(":", 1)
        if prefix == "evidence":
            return self.truth.evidence_checks([identity])[0]["passed"], [identity]
        if prefix == "receipt":
            receipt = self.store.one("SELECT * FROM receipts WHERE id=?", (identity,))
            if not receipt or receipt["status"] != "VERIFIED":
                return False, []
            evidence_ids = json.loads(receipt["evidence_ids_json"])
            return bool(evidence_ids) and all(check["passed"] for check in self.truth.evidence_checks(evidence_ids)), evidence_ids
        return False, []

    def _asset_check(self, asset, ramzor):
        reasons = []
        if asset["state"] != "ACTIVE":
            reasons.append("TOMBSTONED")
        if self._tombstoned_identity(asset["project_id"], asset["sha256"], asset["source_identity"]):
            reasons.append("TOMBSTONED_CONTENT_OR_SOURCE")
        try:
            data = read_artifact(asset["root"], asset["artifact_ref"])
            if hashlib.sha256(data).hexdigest() != asset["sha256"]:
                reasons.append("ARTIFACT_HASH_MISMATCH")
        except (OSError, ValueError):
            reasons.append("ARTIFACT_UNAVAILABLE_OR_UNSAFE")
        evidence = self.store.one("SELECT * FROM evidence WHERE id=?", (asset["artifact_evidence_id"],))
        if not evidence or evidence["sha256"] != asset["sha256"] or not self.truth.evidence_checks([asset["artifact_evidence_id"]])[0]["passed"]:
            reasons.append("ARTIFACT_EVIDENCE_INVALID")
        if ramzor and asset["canonical"] and asset["role"] == "background":
            if asset["origin"] != "owner_original":
                reasons.append("CANONICAL_BACKGROUND_REQUIRES_OWNER_ORIGINAL")
            source = self.store.one("SELECT * FROM evidence WHERE id=?", (asset["provenance_evidence_id"],)) if asset["provenance_evidence_id"] else None
            source_metadata = json.loads(source["metadata_json"]) if source else {}
            if not isinstance(source_metadata, dict):
                source_metadata = {}
            if (not source or not asset["source_identity"] or source["sha256"] != asset["sha256"]
                    or source_metadata.get("origin") != "owner_original"
                    or source_metadata.get("source_identity") != asset["source_identity"]
                    or not self.truth.evidence_checks([source["id"]])[0]["passed"]):
                reasons.append("ORIGINAL_SOURCE_IDENTITY_OR_BYTES_UNVERIFIED")
        return {"asset_id": asset["id"], "passed": not reasons, "reasons": reasons}

    def gate(self, project_id):
        self._project(project_id)
        binding = self.store.one("SELECT * FROM project_adapter_bindings WHERE project_id=?", (project_id,))
        if not binding:
            raise ValueError("Project adapter is unconfigured")
        references = json.loads(binding["truth_refs_json"])
        reference_checks, evidence_ids = [], []
        for reference in references:
            valid, identities = self._truth_reference(reference)
            reference_checks.append({"reference": reference, "passed": valid})
            evidence_ids.extend(identities)
        assets = self.store.all("SELECT * FROM project_adapter_assets WHERE project_id=? ORDER BY created_at,id", (project_id,))
        ramzor = binding["adapter"] == "ramzor"
        checks = [self._asset_check(asset, ramzor) for asset in assets if asset["canonical"] and asset["state"] == "ACTIVE"]
        active_background = any(asset["canonical"] and asset["role"] == "background" and asset["state"] == "ACTIVE" for asset in assets)
        truth_ok = bool(reference_checks) and all(check["passed"] for check in reference_checks)
        asset_ok = truth_ok and bool(checks) and all(check["passed"] for check in checks) and (not ramzor or active_background)
        result = {"project_id": project_id, "adapter": binding["adapter"], "truth_refs_verified": truth_ok,
                  "truth_checks": reference_checks, "asset_checks": checks, "asset_gate": "PASS" if asset_ok else "BLOCKED",
                  "superseded_assets": [asset["id"] for asset in assets if asset["state"] == "TOMBSTONED"],
                  "product_ui_gate": "PENDING", "device_gate": "PENDING", "status": "PENDING" if asset_ok else "BLOCKED",
                  "claim_scope": "current local asset bytes and recorded provenance bindings only; ownership is owner asserted, product UI and device execution remain unverified"}
        gate_evidence = self.store.put_evidence(canonical_json(result).encode(), "PROJECT_ADAPTER_GATE", project_id, suffix=".json")
        # The receipt covers this executed gate and its observed failures. It
        # cannot promote the product to VERIFIED while UI/device checks are open.
        result["receipt"] = self.truth.receipt("PROJECT_ADAPTER_GATE", project_id, result["status"], result, [gate_evidence["id"]])
        result["evidence_id"] = gate_evidence["id"]
        return result
