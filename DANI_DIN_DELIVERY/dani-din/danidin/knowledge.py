"""Canonical knowledge documents, evidence-backed chunks and scoped retrieval.

FTS remains available without any model. Optional semantic ranking delegates to
the existing replaceable Memory adapter and only reports vectors actually used.
Document evidence proves the supplied bytes, not the truth of their contents.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import time

from .policy import PolicyError, safe_path
from .storage import canonical_json, uid

SCHEMA = """
CREATE TABLE IF NOT EXISTS knowledge_docs(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('STATED','OBSERVED','HYPOTHESIS')),
 provenance TEXT NOT NULL, project_id TEXT REFERENCES projects(id), episode_id TEXT REFERENCES knowledge_episodes(id) ON DELETE SET NULL, source_evidence_id TEXT NOT NULL REFERENCES evidence(id),evidence_ids_json TEXT NOT NULL,
 sha256 TEXT NOT NULL, content TEXT NOT NULL, confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
 expires_at REAL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS knowledge_chunks(
 id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES knowledge_docs(id) ON DELETE CASCADE,
 ordinal INTEGER NOT NULL, start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL,
 memory_id TEXT NOT NULL REFERENCES memories(id), content TEXT NOT NULL, sha256 TEXT NOT NULL,
 UNIQUE(document_id,ordinal));
CREATE INDEX IF NOT EXISTS knowledge_project ON knowledge_docs(project_id,created_at);
CREATE INDEX IF NOT EXISTS knowledge_memory ON knowledge_chunks(memory_id);
CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(content,chunk_id UNINDEXED);
CREATE TABLE IF NOT EXISTS knowledge_episodes(
 id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects(id), document_id TEXT NOT NULL REFERENCES knowledge_docs(id) ON DELETE CASCADE,
 kind TEXT NOT NULL, provenance TEXT NOT NULL, evidence_id TEXT NOT NULL REFERENCES evidence(id),created_at REAL NOT NULL);
"""


def _text(value, name, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or "\x00" in value:
        raise PolicyError(name + " must be bounded nonempty text")
    return value


class Knowledge:
    MAX_DOCUMENT = 500000
    CHUNK_SIZE = 2400
    OVERLAP = 200

    def __init__(self, store, memory):
        self.store, self.memory = store, memory

    def _project(self, project_id):
        if project_id is None:
            return
        _text(project_id, "Project identity", 128)
        if not self.store.one("SELECT name FROM sqlite_master WHERE type='table' AND name='projects'") or not self.store.one("SELECT id FROM projects WHERE id=?", (project_id,)):
            raise PolicyError("Knowledge project does not exist")

    def _evidence(self, evidence_id):
        row = self.store.one("SELECT id,path,sha256,kind FROM evidence WHERE id=?", (evidence_id,))
        if not row:
            raise PolicyError("Knowledge evidence does not exist")
        path = safe_path(self.store.settings.evidence_dir, row["path"])
        try:
            verified = hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
        except OSError:
            verified = False
        if not verified:
            raise PolicyError("Knowledge evidence integrity verification failed")
        return row

    async def add(self, title: str, content: str, kind: str = "STATED", provenance: str = "user",
                  project_id: str | None = None, episode_id: str | None = None,
                  evidence_id: str | None = None, confidence: float = 1, expires_at: float | None = None) -> dict:
        _text(title, "Document title", 300)
        _text(content, "Document content", self.MAX_DOCUMENT)
        _text(provenance, "Provenance", 512)
        if kind not in {"STATED", "OBSERVED", "HYPOTHESIS"}:
            raise PolicyError("Knowledge must preserve STATED/OBSERVED/HYPOTHESIS provenance")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise PolicyError("Knowledge confidence must be finite and 0..1")
        if expires_at is not None and (isinstance(expires_at, bool) or not isinstance(expires_at, (int, float)) or not math.isfinite(expires_at)):
            raise PolicyError("Knowledge expiry must be a finite UTC timestamp")
        self._project(project_id)
        if episode_id is not None and not self.store.one("SELECT id FROM knowledge_episodes WHERE id=?", (episode_id,)):
            raise PolicyError("Knowledge episode does not exist")
        document_id, created = uid(), time.time()
        raw = content.encode("utf-8")
        sha = hashlib.sha256(raw).hexdigest()
        if evidence_id is not None:
            self._evidence(evidence_id)
        source = self.store.put_evidence(raw, "knowledge.source", document_id, {"title": title, "kind": kind, "provenance": provenance, "project_id": project_id}, suffix=".txt")
        evidence_ids = list(dict.fromkeys([source["id"], *([evidence_id] if evidence_id else [])]))
        # The actual document's source is always stored, even when supplemental
        # evidence is supplied. It cannot be replaced by an unrelated citation.
        with self.store.connect() as connection:
            connection.execute("INSERT INTO knowledge_docs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (document_id, title, kind, provenance, project_id, episode_id, source["id"], canonical_json(evidence_ids), sha, content, float(confidence), expires_at, created))
            chunks = []
            for ordinal, start in enumerate(range(0, len(content), self.CHUNK_SIZE - self.OVERLAP)):
                chunk = content[start:start + self.CHUNK_SIZE]
                chunk_id, memory_id = uid(), uid()
                chunk_sha = hashlib.sha256(chunk.encode()).hexdigest()
                connection.execute("INSERT INTO memories (id,kind,content,provenance,confidence,expires_at,created_at) VALUES (?,?,?,?,?,?,?)", (memory_id, kind, chunk, provenance, float(confidence), expires_at, created))
                connection.execute("INSERT INTO memory_fts(content,memory_id) VALUES (?,?)", (chunk, memory_id))
                connection.execute("INSERT INTO knowledge_chunks VALUES (?,?,?,?,?,?,?,?)", (chunk_id, document_id, ordinal, start, start + len(chunk), memory_id, chunk, chunk_sha))
                connection.execute("INSERT INTO knowledge_fts(content,chunk_id) VALUES (?,?)", (chunk, chunk_id))
                chunks.append({"id": chunk_id, "ordinal": ordinal, "memory_id": memory_id, "sha256": chunk_sha})
                if start + self.CHUNK_SIZE >= len(content):
                    break
        self.store.event("KNOWLEDGE_ADDED", {"document_id": document_id, "kind": kind, "provenance": provenance, "project_id": project_id, "source_evidence_id": source["id"], "supplemental_evidence_id": evidence_id, "sha256": sha, "chunks": len(chunks)})
        return {"id": document_id, "title": title, "kind": kind, "provenance": provenance, "project_id": project_id, "episode_id": episode_id, "sha256": sha, "source_evidence": source, "supplemental_evidence_id": evidence_id, "chunks": chunks, "semantic_indexed": False}

    def get(self, document_id):
        row = self.store.one("SELECT * FROM knowledge_docs WHERE id=?", (document_id,))
        if not row:
            raise PolicyError("Knowledge document does not exist")
        return {**row, "source_evidence": self._evidence(row["source_evidence_id"]), "evidence": [self._evidence(identity) for identity in json.loads(row["evidence_ids_json"])], "chunks": self.store.all("SELECT id,ordinal,start_offset,end_offset,memory_id,sha256 FROM knowledge_chunks WHERE document_id=? ORDER BY ordinal", (document_id,))}

    def list(self, project_id=None, limit=50):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise PolicyError("Knowledge list limit must be 1..100")
        self._project(project_id)
        scope, args = (" AND project_id=?", (project_id,)) if project_id is not None else ("", ())
        return self.store.all("SELECT id,title,kind,provenance,project_id,episode_id,source_evidence_id,sha256,confidence,expires_at,created_at FROM knowledge_docs WHERE (expires_at IS NULL OR expires_at>?)" + scope + " ORDER BY created_at DESC LIMIT ?", (time.time(), *args, limit))

    async def search(self, query, limit=8, project_id=None, semantic=True):
        _text(query, "Knowledge query", 2048)
        if type(limit) is not int or not 1 <= limit <= 50:
            raise PolicyError("Knowledge retrieval limit must be 1..50")
        if type(semantic) is not bool:
            raise PolicyError("Semantic retrieval option must be boolean")
        self._project(project_id)
        tokens = list(dict.fromkeys(re.findall(r"[^\W_]+", query, flags=re.UNICODE)))[:32]
        expression = " OR ".join('"' + token.replace('"', '""') + '"' for token in tokens)
        scope = " AND d.project_id=?" if project_id is not None else ""
        args = (expression, time.time(), *((project_id,) if project_id is not None else ()), 200)
        lexical = self.store.all("SELECT c.id,c.memory_id,bm25(knowledge_fts) AS rank FROM knowledge_fts JOIN knowledge_chunks c ON c.id=knowledge_fts.chunk_id JOIN knowledge_docs d ON d.id=c.document_id JOIN memories m ON m.id=c.memory_id WHERE knowledge_fts MATCH ? AND (d.expires_at IS NULL OR d.expires_at>?)" + scope + " ORDER BY rank LIMIT ?", args) if expression else []
        scores, matches = {}, {}
        for position, row in enumerate(lexical, 1):
            scores[row["id"]] = 1 / (60 + position)
            matches[row["id"]] = {"lexical": True, "semantic": False, "bm25": row["rank"]}
        memory_result = await self.memory.search(query, limit=50) if semantic else {"hits": [], "retrieval": {"vector": False, "warnings": []}}
        for position, hit in enumerate(memory_result["hits"], 1):
            if not hit.get("match", {}).get("vector"):
                continue
            row = self.store.one("SELECT c.id FROM knowledge_chunks c JOIN knowledge_docs d ON d.id=c.document_id WHERE c.memory_id=? AND (d.expires_at IS NULL OR d.expires_at>?)" + scope, (hit["id"], time.time(), *((project_id,) if project_id is not None else ())))
            if row:
                scores[row["id"]] = scores.get(row["id"], 0) + 1 / (60 + position)
                matches.setdefault(row["id"], {"lexical": False, "semantic": False})["semantic"] = True
        hits = []
        for identity in sorted(scores, key=lambda item: (-scores[item], item)):
            row = self.store.one("SELECT c.*,d.title,d.kind,d.provenance,d.project_id,d.episode_id,d.source_evidence_id,d.evidence_ids_json,d.confidence,d.expires_at,d.sha256 AS document_sha256 FROM knowledge_chunks c JOIN knowledge_docs d ON d.id=c.document_id JOIN memories m ON m.id=c.memory_id WHERE c.id=? AND (d.expires_at IS NULL OR d.expires_at>?) AND (m.expires_at IS NULL OR m.expires_at>?)", (identity, time.time(), time.time()))
            if row:
                row.update(score=round(scores[identity], 8), match=matches[identity], citation="knowledge:" + identity, evidence=[self._evidence(evidence) for evidence in json.loads(row["evidence_ids_json"])])
                source = next((evidence for evidence in row["evidence"] if evidence["id"] == row["source_evidence_id"]), None)
                if not source or source["sha256"] != row["document_sha256"] or hashlib.sha256(row["content"].encode()).hexdigest() != row["sha256"]:
                    raise PolicyError("Knowledge document/chunk integrity verification failed")
                source_text = safe_path(self.store.settings.evidence_dir, source["path"]).read_text(encoding="utf-8")
                if source_text[row["start_offset"]:row["end_offset"]] != row["content"]:
                    raise PolicyError("Knowledge chunk does not match its source evidence")
                hits.append(row)
            if len(hits) >= limit:
                break
        return {"query": query, "project_id": project_id, "hits": hits, "retrieval": {"lexical": bool(lexical), "semantic": any(hit["match"]["semantic"] for hit in hits), "embedding_available": bool(memory_result.get("retrieval", {}).get("vector")), "warnings": memory_result.get("retrieval", {}).get("warnings", []), "provenance_preserved": True}}

    async def record_episode(self, summary, project_id=None, kind="OBSERVED", provenance="runtime", evidence_id=None):
        result = await self.add("Episode", summary, kind=kind, provenance=provenance, project_id=project_id, evidence_id=evidence_id)
        identity, created = uid(), time.time()
        self.store.execute("INSERT INTO knowledge_episodes VALUES (?,?,?,?,?,?,?)", (identity, project_id, result["id"], kind, provenance, result["source_evidence"]["id"], created))
        self.store.execute("UPDATE knowledge_docs SET episode_id=? WHERE id=?", (identity, result["id"]))
        return {"id": identity, "project_id": project_id, "document_id": result["id"], "kind": kind, "provenance": provenance, "evidence_id": result["source_evidence"]["id"], "created_at": created}

    def delete(self, document_id):
        with self.store.connect() as connection:
            rows = connection.execute("SELECT id,memory_id FROM knowledge_chunks WHERE document_id=?", (document_id,)).fetchall()
            for row in rows:
                connection.execute("DELETE FROM knowledge_fts WHERE chunk_id=?", (row["id"],))
                connection.execute("DELETE FROM memory_fts WHERE memory_id=?", (row["memory_id"],))
                connection.execute("DELETE FROM relations WHERE subject=? OR object=?", (row["memory_id"], row["memory_id"]))
            connection.execute("DELETE FROM knowledge_docs WHERE id=?", (document_id,))
            for row in rows:
                connection.execute("DELETE FROM memories WHERE id=?", (row["memory_id"],))
        self.store.event("KNOWLEDGE_DELETED", {"document_id": document_id, "chunks_removed": len(rows), "evidence_retained": True})
        return {"id": document_id, "deleted": bool(rows), "evidence_retained": True}
