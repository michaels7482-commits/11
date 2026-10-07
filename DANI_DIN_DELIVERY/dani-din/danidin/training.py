"""Bounded failure drills on disposable data, with honest local evidence.

The lab exercises application safeguards. It does not train model weights or
claim coverage of remote networks, browsers, hardware faults or local models.
No model text or test result is executed as a command.
"""
from __future__ import annotations

import asyncio
from dataclasses import replace
import hashlib
import inspect
from pathlib import Path
import tempfile
import threading
import time
import zipfile

from .policy import Policy, PolicyError, safe_path
from .storage import Store, canonical_json, now, uid


class _Unavailable(RuntimeError):
    pass


class TrainingLab:
    NOT_COVERED = [
        "Live DNS, TLS and remote HTTP failure conditions",
        "Chromium screenshots, interaction and browser crashes",
        "Local model inference, model quality and model weight training",
        "Power loss, disk exhaustion, hardware failure and operating-system recovery",
    ]

    def __init__(self, store, settings):
        self.store, self.settings = store, settings
        self._run_lock = threading.Lock()

    def run(self):
        if not self._run_lock.acquire(blocking=False):
            raise PolicyError("Training lab is already running")
        identity, started = uid(), now()
        try:
            self.store.event("TRAINING_STARTED", {"id": identity, "isolation": "temporary-data"}, identity)
            drills = []
            for name, expected, method, prevention in self._drills():
                beginning = time.monotonic()
                status = "FAILED"
                try:
                    with tempfile.TemporaryDirectory(prefix="danidin-lab-") as directory:
                        isolated_settings = replace(self.settings, data_dir=Path(directory), models=(),
                                                    max_attempts=2, worker_poll=0.01,
                                                    job_timeout=5, lease_seconds=15)
                        isolated_store = Store(isolated_settings)
                        observed, passed = method(isolated_store, isolated_settings)
                        status = "PASSED" if passed else "FAILED"
                except _Unavailable as exc:
                    status, observed = "SKIPPED", {"reason": str(exc)}
                except Exception as exc:
                    observed = {"error_type": type(exc).__name__, "error": str(exc)[:2000]}
                detail = {
                    "name": name, "status": status, "expected": expected, "observed": observed,
                    "duration_seconds": round(time.monotonic() - beginning, 6),
                    "isolation": "Temporary data directory removed after this drill; owner data was not injected.",
                }
                artifact = self.store.put_evidence(canonical_json(detail).encode(), "training.drill", identity,
                                                   {"name": name, "status": status}, suffix=".json")
                detail["evidence"] = {key: artifact[key] for key in ("id", "sha256", "path")}
                drills.append(detail)
                # These are observed lessons, not assertions that a defect was fixed.
                self.store.execute(
                    "INSERT INTO lessons(id,trigger,result,cause,fix,prevention,evidence_id,created_at) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (uid(), name, status, "Controlled isolated failure injection",
                     "Expected safeguard observed" if status == "PASSED" else
                     "No repair performed; inspect the recorded observation", prevention, artifact["id"], now()),
                )
            counts = {status.lower(): sum(item["status"] == status for item in drills)
                      for status in ("PASSED", "FAILED", "SKIPPED")}
            report = {
                "id": identity, "started_at": started, "finished_at": now(), "drills": drills,
                "counts": counts, "status": "FAILED" if counts["failed"] else
                "PARTIAL" if counts["skipped"] else "PASSED", "not_covered": list(self.NOT_COVERED),
                "scope": "Application failure drills only; no model weight training or universal verification.",
            }
            artifact = self.store.put_evidence(canonical_json(report).encode(), "training.report", identity,
                                               {"status": report["status"], "counts": counts}, suffix=".json")
            report["evidence"] = {key: artifact[key] for key in ("id", "sha256", "path")}
            self.store.event("TRAINING_FINISHED", {"id": identity, "status": report["status"],
                                                    "counts": counts, "evidence_id": artifact["id"],
                                                    "sha256": artifact["sha256"]}, identity)
            return report
        finally:
            self._run_lock.release()

    def _drills(self):
        return [
            ("expired_lease", "An issued valid lease is rejected after actual expiry.", self._expired_lease,
             "Check lease expiry immediately before protected operations."),
            ("revoked_lease", "A valid lease is rejected immediately after revocation.", self._revoked_lease,
             "Recheck persisted revocation for every protected operation."),
            ("evidence_corruption", "Changing recorded evidence is detected by its stored SHA-256.", self._evidence_corruption,
             "Verify evidence digests before trusting or restoring artifacts."),
            ("snapshot_corruption_and_restore", "Reject a corrupted snapshot without changes; restore a valid one with safety backup.",
             self._snapshot_restore, "Verify all snapshot artifacts before a stopped-worker restore; keep a safety snapshot."),
            ("duplicate_sources_and_findings", "Repeated sources and identical content retain one source and one finding across missions.",
             self._duplicates, "Use durable source and raw-content uniqueness plus mission-to-finding links."),
            ("missing_fixture_bounded_recovery", "A genuinely absent fixture ends in FAILED within the configured retry limit, then worker idles.",
             self._missing_fixture, "Bound attempts and persist terminal failures instead of endlessly retrying missing data."),
        ]

    @staticmethod
    def _expired_lease(store, settings):
        policy = Policy(store, settings)
        lease = policy.grant("lab-expiry", ["source.fetch"], {"source_ids": ["lab-source"]}, ttl=0.2)
        initially_valid = policy.check(lease["id"], "lab-expiry", "source.fetch", "lab-source")["id"] == lease["id"]
        # Actual clock expiry rather than database tampering or a fabricated verdict.
        time.sleep(max(0, lease["expires_at"] - now()) + 0.01)
        rejected, reason = False, ""
        try:
            policy.check(lease["id"], "lab-expiry", "source.fetch", "lab-source")
        except PolicyError as exc:
            rejected, reason = True, str(exc)
        observed = {"lease_id": lease["id"], "initially_valid": initially_valid,
                    "expires_at": lease["expires_at"], "checked_at": now(), "rejected": rejected, "reason": reason}
        return observed, initially_valid and rejected and observed["checked_at"] >= lease["expires_at"]

    @staticmethod
    def _revoked_lease(store, settings):
        policy = Policy(store, settings)
        lease = policy.grant("lab-revocation", ["source.fetch"], {"source_ids": ["lab-source"]})
        initially_valid = policy.check(lease["id"], "lab-revocation", "source.fetch", "lab-source")["id"] == lease["id"]
        policy.revoke(lease["id"])
        rejected, reason = False, ""
        try:
            policy.check(lease["id"], "lab-revocation", "source.fetch", "lab-source")
        except PolicyError as exc:
            rejected, reason = True, str(exc)
        row = store.one("SELECT revoked_at FROM leases WHERE id=?", (lease["id"],))
        return {"lease_id": lease["id"], "initially_valid": initially_valid,
                "revoked_at": row["revoked_at"], "rejected": rejected, "reason": reason}, initially_valid and rejected and row["revoked_at"] is not None

    @staticmethod
    def _evidence_corruption(store, settings):
        artifact = store.put_evidence(b"lab original evidence", "lab.fixture", "lab")
        before = store.verify_evidence()
        path = safe_path(settings.evidence_dir, artifact["path"])
        path.write_bytes(b"lab deliberately corrupted evidence")
        changed_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        after = store.verify_evidence()
        return {"before": before, "after": after, "evidence_id": artifact["id"],
                "original_sha256": artifact["sha256"], "corrupt_sha256": changed_hash}, (
                    before["ok"] and not after["ok"] and artifact["id"] in after["errors"] and changed_hash != artifact["sha256"])

    @staticmethod
    def _engine(store, settings):
        try:
            from .engine import Engine
        except ModuleNotFoundError as exc:
            if exc.name == "danidin.engine":
                raise _Unavailable("Engine module is not installed; this drill was not executed") from exc
            raise
        return Engine(store, settings)

    @staticmethod
    def _call_once(engine):
        result = engine.run_once()
        return asyncio.run(result) if inspect.isawaitable(result) else result

    @classmethod
    def _drain(cls, engine, store, *, force_retries=False, limit=24):
        """Skip retry delays in lab data; keep the real worker's attempt/state logic."""
        rounds = 0
        job_columns = {row["name"] for row in store.all("PRAGMA table_info(jobs)")}
        state_field = "state" if "state" in job_columns else "status"
        time_field = "next_run_at" if "next_run_at" in job_columns else "available_at"
        for rounds in range(1, limit + 1):
            if force_retries:
                store.execute(f"UPDATE jobs SET {time_field}=0 WHERE {state_field}='RETRY'")
            if not cls._call_once(engine):
                break
        else:
            raise RuntimeError("Worker did not become idle within the lab iteration limit")
        return rounds

    @staticmethod
    def _state(row):
        return row.get("state", row.get("status"))

    @classmethod
    def _snapshot_restore(cls, store, settings):
        engine = cls._engine(store, settings)
        snapshots = getattr(engine, "snapshots", None)
        if snapshots is None:
            raise _Unavailable("Snapshot implementation is unavailable; this drill was not executed")
        marker = uid()
        store.execute("INSERT INTO memories(id,kind,content,provenance,confidence,created_at) VALUES(?,?,?,?,?,?)",
                      (marker, "OBSERVED", "snapshot-original", "training-lab", 1.0, now()))
        artifact = store.put_evidence(b"snapshot-original-artifact", "lab.snapshot", "lab")
        good = snapshots.create()
        good_verified = snapshots.verify(good["name"])
        bad = snapshots.create()
        root = safe_path(settings.snapshots_dir, bad["name"])
        if root.suffix == ".zip":
            with zipfile.ZipFile(root) as archive:
                payload = {name: archive.read(name) for name in archive.namelist()}
            candidates = sorted(name for name in payload if name != "manifest.json")
            if not candidates:
                raise RuntimeError("Snapshot contains no artifact to corrupt")
            corrupt_artifact = candidates[0]
            original_hash = hashlib.sha256(payload[corrupt_artifact]).hexdigest()
            payload[corrupt_artifact] = b"deliberate lab snapshot corruption"
            with zipfile.ZipFile(root, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, value in payload.items():
                    archive.writestr(name, value)
            corrupt_hash = hashlib.sha256(payload[corrupt_artifact]).hexdigest()
        else:
            candidates = sorted(path for path in root.rglob("*") if path.is_file() and path.name != "manifest.json")
            if not candidates:
                raise RuntimeError("Snapshot contains no artifact to corrupt")
            path = candidates[0]
            corrupt_artifact = str(path.relative_to(root))
            original_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            path.write_bytes(b"deliberate lab snapshot corruption")
            corrupt_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        verification = snapshots.verify(bad["name"])
        rejected, reason = False, ""
        try:
            snapshots.restore(bad["name"])
        except (ValueError, RuntimeError) as exc:
            rejected, reason = True, str(exc)
        unchanged = store.one("SELECT content FROM memories WHERE id=?", (marker,))["content"] == "snapshot-original"
        intact_after_rejection = store.verify_evidence()
        store.execute("UPDATE memories SET content='lab-post-snapshot-change' WHERE id=?", (marker,))
        snapshot_count_before_restore = len(list(settings.snapshots_dir.iterdir()))
        restored = snapshots.restore(good["name"])
        restored_content = store.one("SELECT content FROM memories WHERE id=?", (marker,))["content"]
        evidence_check, events_check = store.verify_evidence(), store.verify_events()
        safety_snapshot_created = len(list(settings.snapshots_dir.iterdir())) > snapshot_count_before_restore
        observation = {
            "valid_snapshot": good["name"], "valid_verification": good_verified,
            "corrupt_snapshot": bad["name"], "corrupt_artifact": corrupt_artifact,
            "original_sha256": original_hash, "corrupt_sha256": corrupt_hash,
            "corrupt_verification": verification, "corrupt_restore_rejected": rejected, "rejection_reason": reason,
            "live_state_unchanged_after_rejection": unchanged, "evidence_after_rejection": intact_after_rejection,
            "valid_restore": restored, "restored_content": restored_content,
            "safety_snapshot_created": safety_snapshot_created,
            "restored_evidence_check": evidence_check, "restored_events_check": events_check,
            "original_evidence_id": artifact["id"], "original_evidence_sha256": artifact["sha256"],
        }
        passed = (good_verified["ok"] and not verification["ok"] and rejected and unchanged and
                  intact_after_rejection["ok"] and restored_content == "snapshot-original" and
                  safety_snapshot_created and evidence_check["ok"] and events_check["ok"])
        return observation, passed

    @classmethod
    def _duplicates(cls, store, settings):
        engine = cls._engine(store, settings)
        raw = b"Public lab report. Solar efficiency is measured at 25 percent in 2026. A research grant opens."
        (settings.fixtures_dir / "duplicate.txt").write_bytes(raw)
        first_source = engine.create_source("fixture://duplicate.txt", license="CC0", terms_checked=True)
        second_source = engine.create_source("fixture://duplicate.txt", license="CC0", terms_checked=True)
        first = engine.create_mission("Lab first", "Find documented research evidence", [first_source["id"]])
        first_rounds = cls._drain(engine, store)
        first_count = store.one("SELECT count(*) AS n FROM findings")["n"]
        second = engine.create_mission("Lab repeat", "Find documented research evidence", [second_source["id"]])
        second_rounds = cls._drain(engine, store)
        second_count = store.one("SELECT count(*) AS n FROM findings")["n"]
        source_count = store.one("SELECT count(*) AS n FROM sources")["n"]
        mission_states = [cls._state(store.one("SELECT * FROM missions WHERE id=?", (mission["id"],))) for mission in (first, second)]
        raw_hash = hashlib.sha256(raw).hexdigest()
        matching_findings = store.all("SELECT id,raw_hash,evidence_id FROM findings WHERE raw_hash=?", (raw_hash,))
        links = store.all("SELECT mission_id,finding_id FROM mission_findings ORDER BY mission_id")
        linked_missions = {link["mission_id"] for link in links}
        observation = {"source_ids": [first_source["id"], second_source["id"]], "source_count": source_count,
                       "first_finding_count": first_count, "second_finding_count": second_count,
                       "mission_states": mission_states, "worker_rounds": [first_rounds, second_rounds],
                       "fixture_sha256": raw_hash, "matching_findings": matching_findings, "mission_links": links,
                       "evidence_check": store.verify_evidence()}
        passed = (first_source["id"] == second_source["id"] and source_count == 1 and
                  first_count == second_count == 1 and len(matching_findings) == 1 and
                  all(state == "DONE" for state in mission_states) and
                  linked_missions == {first["id"], second["id"]} and observation["evidence_check"]["ok"])
        return observation, passed

    @classmethod
    def _missing_fixture(cls, store, settings):
        engine = cls._engine(store, settings)
        missing = settings.fixtures_dir / "deliberately-missing.txt"
        exists = missing.exists()
        source = engine.create_source("fixture://deliberately-missing.txt", license="CC0", terms_checked=True)
        mission = engine.create_mission("Lab unavailable data", "Check missing input recovery", [source["id"]])
        rounds = cls._drain(engine, store, force_retries=True)
        jobs = store.all("SELECT * FROM jobs WHERE mission_id=? ORDER BY scout", (mission["id"],))
        state = cls._state(store.one("SELECT * FROM missions WHERE id=?", (mission["id"],)))
        finding_count = store.one("SELECT count(*) AS n FROM findings")["n"]
        idle = not cls._call_once(engine)
        observation = {"fixture_exists": exists, "mission_state": state, "configured_max_attempts": settings.max_attempts,
                       "jobs": [{"id": job["id"], "scout": job["scout"], "state": cls._state(job),
                                 "attempts": job["attempts"], "last_error": job.get("last_error")} for job in jobs],
                       "finding_count": finding_count, "worker_rounds": rounds, "worker_idle": idle,
                       "events_check": store.verify_events()}
        passed = (not exists and state == "FAILED" and len(jobs) == 3 and
                  all(cls._state(job) == "FAILED" and 1 <= job["attempts"] <= settings.max_attempts and job.get("last_error") for job in jobs)
                  and finding_count == 0 and idle and observation["events_check"]["ok"])
        return observation, bool(passed)
