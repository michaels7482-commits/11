"""Verify local worker artifacts without claiming external inference executed.

An artifact hash establishes byte integrity, not author/model authenticity.
All paths are relative to the caller's authorized workspace and reject symlinks.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
import hashlib
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import stat


def _identity(value, name):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:@-]{1,128}", value):
        raise ValueError("Invalid " + name)
    return value


def relative_path(value):
    if not isinstance(value, str) or not value or len(value) > 500 or "\\" in value or "\x00" in value:
        raise ValueError("A safe relative artifact path is required")
    path = PurePosixPath(value)
    if path.is_absolute() or PureWindowsPath(value).drive or any(part in {"", ".", ".."} for part in value.split("/")):
        raise ValueError("Artifact paths cannot be absolute or traverse directories")
    return path


def safe_artifact_path(workspace, value):
    root = Path(workspace).absolute()
    # Checking the entire root chain also rejects an authorized root that itself
    # has been replaced by a symlink.
    if any(path.is_symlink() for path in (root, *root.parents)):
        raise ValueError("Artifact workspace cannot contain symlinks")
    root = root.resolve(strict=True)
    relative = relative_path(value)
    target = root
    for part in relative.parts:
        target = target / part
        if target.is_symlink():
            raise ValueError("Artifact symlinks are unsupported")
    if not target.resolve().is_relative_to(root):
        raise ValueError("Artifact escaped its workspace")
    return target


def open_artifact_directory(workspace, value=None):
    """Caller owns the returned descriptor; every path component rejects links."""
    if os.name != "posix":
        raise ValueError("Secure descriptor-relative artifact reads are unavailable on this platform")
    root = Path(workspace).absolute()
    if value is not None:
        safe_artifact_path(root, value)
    elif any(path.is_symlink() for path in (root, *root.parents)):
        raise ValueError("Artifact workspace cannot contain symlinks")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(root.anchor, flags)
    try:
        components = list(root.parts[1:]) + ([] if value is None else list(relative_path(value).parts))
        for part in components:
            child = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def read_artifact(workspace, value, max_bytes=2_000_000, *, allow_empty=False):
    """Descriptor-relative O_NOFOLLOW reads prevent symlink replacement races."""
    if type(max_bytes) is not int or not 1 <= max_bytes <= 20_000_000:
        raise ValueError("Invalid artifact byte limit")
    if type(allow_empty) is not bool:
        raise ValueError("allow_empty must be boolean")
    if os.name != "posix":
        raise ValueError("Secure descriptor-relative artifact reads are unavailable on this platform")
    path = safe_artifact_path(workspace, value)
    root = Path(workspace).resolve(strict=True)
    relative = path.relative_to(root)
    directory = open_artifact_directory(root)
    descriptor = None
    try:
        for part in relative.parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        descriptor = os.open(relative.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or not (0 if allow_empty else 1) <= before.st_size <= max_bytes:
            raise ValueError("Artifact must be a nonempty bounded regular file")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            data = stream.read(max_bytes + 1)
            after = os.fstat(stream.fileno())
        if len(data) > max_bytes or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError("Artifact changed during bounded read")
        return data
    finally:
        if descriptor is not None:
            os.close(descriptor)
        os.close(directory)


def valid_sha256(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value) is not None


@dataclass(frozen=True)
class AIWorkerContract:
    worker_id: str
    root_revision: str
    task_id: str
    output_name: str
    outbox: str
    review_queue: str
    zero_spend: bool = True

    def validate(self):
        for name in ("worker_id", "root_revision", "task_id"):
            _identity(getattr(self, name), name)
        for name in ("output_name", "outbox", "review_queue"):
            relative_path(getattr(self, name))
        if type(self.zero_spend) is not bool or not self.zero_spend:
            raise ValueError("ZERO_SPEND_REQUIRED")
        if self.outbox == self.review_queue:
            raise ValueError("Review queue and worker outbox must be distinct")
        return {**asdict(self), "artifact_ref": (relative_path(self.outbox) / relative_path(self.output_name)).as_posix()}


@dataclass(frozen=True)
class AIArtifactReceipt:
    worker_id: str
    task_id: str
    artifact_ref: str
    sha256: str
    produced_at: str
    root_revision: str = ""

    def validate(self, *, contract=None, workspace=None, max_bytes=2_000_000):
        if not isinstance(contract, AIWorkerContract) or workspace is None:
            raise ValueError("Artifact verification requires its worker contract and authorized workspace")
        validated = contract.validate()
        if any(getattr(self, name) != getattr(contract, name) for name in ("worker_id", "task_id", "root_revision")):
            raise ValueError("Artifact receipt does not match worker/task/root contract")
        if self.artifact_ref != validated["artifact_ref"] or not valid_sha256(self.sha256):
            raise ValueError("Artifact path or SHA-256 does not match contract")
        try:
            produced = datetime.fromisoformat(self.produced_at.replace("Z", "+00:00"))
        except (TypeError, ValueError, AttributeError) as error:
            raise ValueError("Artifact receipt requires an ISO timestamp") from error
        if produced.tzinfo is None:
            raise ValueError("Artifact timestamp must include its timezone")
        data = read_artifact(workspace, self.artifact_ref, max_bytes)
        if hashlib.sha256(data).hexdigest() != self.sha256.lower():
            raise ValueError("Artifact bytes do not match receipt SHA-256")
        return {**asdict(self), "verified": True, "size_bytes": len(data)}

    def record(self, store, contract, workspace):
        from .truth import TruthLedger
        validation = self.validate(contract=contract, workspace=workspace)
        data = read_artifact(workspace, self.artifact_ref)
        if hashlib.sha256(data).hexdigest() != self.sha256.lower():
            raise ValueError("Artifact changed before evidence capture")
        evidence = store.put_evidence(data, "AI_WORKER_ARTIFACT", self.task_id,
                                      {"contract": contract.validate(), "receipt": asdict(self)}, suffix=".bin")
        return TruthLedger(store).receipt("AI_WORKER_ARTIFACT", self.task_id, "VERIFIED",
                                         {"artifact": validation, "claim_scope": "verified submitted artifact bytes and contract binding; this does not prove a named external AI or model executed"}, [evidence["id"]])


def council_executed(receipts, required_workers, *, contracts=None, workspace=None, root_revision=None, task_id=None):
    """True means required bound artifacts exist now; it does not prove AI calls."""
    if not isinstance(required_workers, (set, frozenset)) or not required_workers or len(required_workers) > 32:
        return False
    if not isinstance(receipts, (list, tuple)) or len(receipts) > 128 or not isinstance(contracts, (list, tuple)) or len(contracts) > 32 or workspace is None:
        return False
    if not isinstance(root_revision, str) or not root_revision or not isinstance(task_id, str) or not task_id:
        return False
    try:
        bound, outputs = {}, set()
        for contract in contracts:
            validated = contract.validate()
            if contract.worker_id in bound or contract.root_revision != root_revision or contract.task_id != task_id:
                return False
            if validated["artifact_ref"] in outputs:
                return False
            outputs.add(validated["artifact_ref"])
            bound[contract.worker_id] = contract
        if not required_workers.issubset(bound):
            return False
        good = set()
        for receipt in receipts:
            if not isinstance(receipt, AIArtifactReceipt):
                return False
            if receipt.worker_id in required_workers:
                receipt.validate(contract=bound[receipt.worker_id], workspace=workspace)
                good.add(receipt.worker_id)
        return required_workers.issubset(good)
    except (ValueError, OSError, AttributeError, TypeError):
        return False
