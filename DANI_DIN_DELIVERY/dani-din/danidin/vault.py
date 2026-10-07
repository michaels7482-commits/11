"""Local invention notes with an owner approval preview, never external disclosure.

An idea record is not a patentability or novelty determination. Content hashes
detect changes to a stored note; they do not prove authorship or filing priority.
"""
from __future__ import annotations

import hashlib

from .policy import PolicyError
from .storage import canonical_json, now, uid


class InventionVault:
    PRIOR_ART_STATUS = "UNVERIFIED"
    NOTICE = "Novelty is a hypothesis. No prior-art or patentability review has been performed."
    _CONTENT_FIELDS = ("title", "problem", "mechanism", "novelty_hypothesis", "prior_art_status")

    def __init__(self, store):
        self.store = store

    @staticmethod
    def _text(value, name, maximum, *, required=True):
        if not isinstance(value, str):
            raise ValueError(name + " must be text")
        value = value.strip()
        if (required and not value) or len(value) > maximum or "\x00" in value:
            raise ValueError("Invalid " + name)
        return value

    @classmethod
    def _digest(cls, row):
        return hashlib.sha256(canonical_json({key: row[key] for key in cls._CONTENT_FIELDS}).encode()).hexdigest()

    def add(self, title, problem, mechanism, novelty_hypothesis=""):
        row = {
            "id": uid(),
            "title": self._text(title, "title", 300),
            "problem": self._text(problem, "problem", 40_000),
            "mechanism": self._text(mechanism, "mechanism", 40_000),
            "novelty_hypothesis": self._text(novelty_hypothesis, "novelty_hypothesis", 40_000, required=False),
            "prior_art_status": self.PRIOR_ART_STATUS,
        }
        row.update(hash=self._digest(row), created_at=now())
        self.store.execute(
            "INSERT INTO inventions(id,title,problem,mechanism,novelty_hypothesis,prior_art_status,hash,created_at) "
            "VALUES(?,?,?,?,?,?,?,?)", tuple(row.values()),
        )
        self.store.event("INVENTION_RECORDED", {"id": row["id"], "hash": row["hash"]}, row["id"])
        return {**row, "notice": self.NOTICE, "integrity_ok": True}

    def list(self):
        rows = self.store.all("SELECT * FROM inventions ORDER BY created_at DESC, id DESC")
        return [{**row, "notice": self.NOTICE, "integrity_ok": self._digest(row) == row["hash"]} for row in rows]

    def get(self, invention_id):
        row = self.store.one("SELECT * FROM inventions WHERE id=?", (invention_id,))
        if row is None:
            raise KeyError(invention_id)
        if self._digest(row) != row["hash"]:
            raise PolicyError("Invention content integrity check failed")
        return {**row, "notice": self.NOTICE, "integrity_ok": True}

    def export_preview(self, invention_id, destination="local"):
        if destination != "local":
            raise PolicyError("Only a local invention export preview is supported")
        invention = self.get(invention_id)
        preview = {
            "invention_id": invention_id,
            "destination": "local",
            "filename": "invention-" + invention["id"] + ".json",
            "content_hash": invention["hash"],
            "content": {key: invention[key] for key in self._CONTENT_FIELDS},
            "notice": self.NOTICE,
            "effects": "Preview only. No file is exported and no external disclosure is sent.",
        }
        preview["preview_hash"] = hashlib.sha256(canonical_json(preview).encode()).hexdigest()
        created = now()
        approval = dict(id=uid(), action_type="invention.export", preview_json=canonical_json(preview),
                        status="PENDING", created_at=created, decided_at=None, expires_at=created + 600)
        self.store.execute(
            "INSERT INTO approvals(id,action_type,preview_json,status,created_at,decided_at,expires_at) "
            "VALUES(?,?,?,?,?,?,?)", tuple(approval.values()),
        )
        self.store.event("INVENTION_EXPORT_PREVIEW", {
            "invention_id": invention_id, "approval_id": approval["id"],
            "content_hash": invention["hash"], "preview_hash": preview["preview_hash"], "destination": "local",
        }, invention_id)
        return {**approval, "preview": preview, "exported": False, "disclosed": False}
