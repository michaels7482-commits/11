"""Local owner tools: guarded files and explicitly approved child processes.

The filesystem API is confined to one selected workspace. Approved commands
are intentionally powerful: they run with the owner's OS account and are NOT
an operating-system sandbox. No model or scheduler may approve its own action.
"""
from __future__ import annotations

import difflib
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time

from .policy import PolicyError
from .storage import canonical_json, now, uid


class DesktopCommander:
    MAX_OUTPUT = 128 * 1024
    MAX_FILES = 2000
    MAX_MATCHES = 200
    TIMEOUT = 30
    COMMAND_RISK = ("This approved process runs with your OS account, without an OS sandbox. "
                    "It can access account files and network, change or delete files, or launch other programs. "
                    "Review the exact executable, arguments and working directory before approval.")
    _SECRET = re.compile(r"(?i)(^\.env($|\.)|\.(pem|key|p12|pfx|keystore)$|^id_(rsa|dsa|ecdsa|ed25519)($|\.)|"
                         r"^(access\.token|lease\.key|dani\.db(-wal|-shm)?|credentials|credentials\.json|"
                         r"secrets\.json|\.netrc|\.npmrc|\.pypirc)$)")
    _PRIVATE_DIRS = {".ssh", ".aws", ".gnupg", ".codex", ".git", "secrets", "credentials"}

    def __init__(self, store, settings):
        self.store, self.settings = store, settings
        configured = Path(getattr(settings, "workspace_dir", settings.data_dir / "workspace")).expanduser()
        if configured.is_symlink():
            raise PolicyError("Commander workspace must not be a symlink")
        configured.mkdir(parents=True, exist_ok=True)
        self.root = configured.resolve()
        if not self.root.is_dir():
            raise PolicyError("Commander workspace must be a directory")
        if self.root == settings.data_dir.resolve():
            raise PolicyError("Commander workspace cannot be the application data directory")
        self.max_bytes = min(settings.max_bytes, 2_000_000)
        self._lock = threading.RLock()
        self._key = settings.secret_path.read_bytes().strip()
        self._source = Path(__file__).resolve().parent

    def _relative(self, relative, *, root_allowed=False):
        if not isinstance(relative, str) or len(relative) > 2048 or any(ord(c) < 32 for c in relative) or "\\" in relative:
            raise PolicyError("Invalid workspace path")
        if root_allowed and relative in {"", "."}:
            return ""
        path = Path(relative)
        if not relative or path.is_absolute() or any(part in {"..", "."} or ":" in part for part in path.parts):
            raise PolicyError("Path must stay inside the selected workspace")
        if any(part.lower() in self._PRIVATE_DIRS or self._SECRET.search(part) for part in path.parts):
            raise PolicyError("Credential and secret paths are unavailable to file tools")
        return path.as_posix()

    def _path(self, relative, *, root_allowed=False):
        relative = self._relative(relative, root_allowed=root_allowed)
        candidate = self.root / relative
        # Reject symlinks at every existing path component, including directories.
        current = self.root
        for component in Path(relative).parts:
            current /= component
            if current.is_symlink():
                raise PolicyError("Symlink workspace paths are forbidden")
        resolved = candidate.resolve()
        if not resolved.is_relative_to(self.root):
            raise PolicyError("Path escapes the selected workspace")
        data = self.settings.data_dir.resolve()
        if resolved.is_relative_to(data) and not self.root.is_relative_to(data):
            raise PolicyError("Application runtime data is unavailable to file tools")
        if resolved.is_relative_to(self._source):
            raise PolicyError("Application source is unavailable to file tools")
        return candidate, relative

    def _parent_fd(self, relative):
        """Anchor POSIX operations to opened non-symlink directory handles."""
        if os.name != "posix":
            return None
        flags = os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self.root, flags)
        try:
            for component in Path(relative).parts[:-1]:
                next_fd = os.open(component, flags, dir_fd=fd)
                os.close(fd)
                fd = next_fd
            return fd
        except BaseException:
            os.close(fd)
            raise

    def _read_bytes(self, relative, *, missing_ok=False):
        path, relative = self._path(relative)
        parent = None
        try:
            parent = self._parent_fd(relative)
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            descriptor = os.open(path.name if parent is not None else path, flags, dir_fd=parent)
            with os.fdopen(descriptor, "rb") as source:
                info = os.fstat(source.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise PolicyError("Only regular files with one link are supported")
                if info.st_size > self.max_bytes:
                    raise PolicyError("File exceeds the commander size limit")
                raw = source.read(self.max_bytes + 1)
                if len(raw) > self.max_bytes:
                    raise PolicyError("File exceeds the commander size limit")
                return raw
        except FileNotFoundError:
            if missing_ok:
                return None
            raise PolicyError("Workspace file not found") from None
        except OSError as exc:
            raise PolicyError("Workspace file cannot be read safely") from exc
        finally:
            if parent is not None:
                os.close(parent)

    @staticmethod
    def _sha(raw):
        return hashlib.sha256(raw).hexdigest() if raw is not None else None

    @staticmethod
    def _decode(raw):
        if b"\x00" in raw:
            raise PolicyError("Binary files are unavailable to text tools")
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise PolicyError("Text file must use UTF-8") from exc

    def list_files(self, relative=""):
        path, relative = self._path(relative, root_allowed=True)
        if not path.is_dir():
            raise PolicyError("Workspace directory not found")
        items, truncated, visited = [], False, 0
        with os.scandir(path) as listing:
            for item in listing:
                visited += 1
                if visited > self.MAX_FILES:
                    truncated = True
                    break
                item_relative = (Path(relative) / item.name).as_posix()
                try:
                    self._path(item_relative)
                    if item.is_symlink():
                        continue
                    is_directory = item.is_dir(follow_symlinks=False)
                    if not is_directory and not item.is_file(follow_symlinks=False):
                        continue
                    info = item.stat(follow_symlinks=False)
                    if not is_directory and info.st_nlink != 1:
                        continue
                    items.append({"name": item.name, "path": item_relative,
                                  "type": "directory" if is_directory else "file", "size": info.st_size if not is_directory else None})
                except (PolicyError, OSError):
                    continue
                if len(items) >= self.MAX_FILES:
                    truncated = True
                    break
        return {"root": str(self.root), "path": relative, "items": sorted(items, key=lambda item: (item["type"] != "directory", item["name"])),
                "truncated": truncated}

    def read_file(self, relative):
        _, relative = self._path(relative)
        raw = self._read_bytes(relative)
        return {"path": relative, "content": self._decode(raw), "sha256": self._sha(raw), "size": len(raw)}

    def search(self, query, relative=""):
        if not isinstance(query, str) or not query or len(query) > 2000 or "\x00" in query:
            raise ValueError("Search query must be 1..2000 text characters")
        _, relative = self._path(relative, root_allowed=True)
        queue, matches, scanned, skipped, truncated = [(relative, 0)], [], 0, 0, False
        visited_directories = 0
        while queue and scanned < self.MAX_FILES and len(matches) < self.MAX_MATCHES and visited_directories < self.MAX_FILES:
            directory, depth = queue.pop(0)
            visited_directories += 1
            listing = self.list_files(directory)
            truncated = truncated or listing["truncated"]
            for item in listing["items"]:
                if item["type"] == "directory":
                    if depth < 12 and len(queue) + visited_directories < self.MAX_FILES:
                        queue.append((item["path"], depth + 1))
                    else:
                        truncated = True
                    continue
                scanned += 1
                try:
                    text = self.read_file(item["path"])["content"]
                except PolicyError:
                    skipped += 1
                    continue
                for number, line in enumerate(text.splitlines(), 1):
                    if query.casefold() in line.casefold():
                        matches.append({"path": item["path"], "line": number, "text": line[:1000]})
                        if len(matches) >= self.MAX_MATCHES:
                            break
                if scanned >= self.MAX_FILES or len(matches) >= self.MAX_MATCHES:
                    truncated = True
                    break
        return {"query": query, "path": relative, "matches": matches, "scanned_files": scanned, "scanned_directories": visited_directories,
                "skipped_files": skipped, "truncated": truncated or bool(queue)}

    def _signature(self, preview):
        body = {key: value for key, value in preview.items() if key != "signature"}
        return hmac.new(self._key, canonical_json(body).encode(), hashlib.sha256).hexdigest()

    def _approval(self, action, preview):
        preview = {**preview, "action_type": action, "workspace": str(self.root)}
        preview["signature"] = self._signature(preview)
        timestamp = now()
        row = dict(id=uid(), action_type=action, preview_json=canonical_json(preview), status="PENDING",
                   created_at=timestamp, decided_at=None, expires_at=timestamp + 600)
        self.store.execute("INSERT INTO approvals(id,action_type,preview_json,status,created_at,decided_at,expires_at) VALUES(?,?,?,?,?,?,?)",
                           tuple(row.values()))
        self.store.event("COMMANDER_PREVIEW", {"approval_id": row["id"], "action_type": action,
                                                "preview_sha256": hashlib.sha256(row["preview_json"].encode()).hexdigest()})
        return {**row, "preview": preview, "executed": False}

    def preview_write(self, relative, content, expected_sha256=None):
        if not isinstance(content, str) or "\x00" in content:
            raise ValueError("Write content must be text without NUL")
        encoded = content.encode("utf-8")
        if len(encoded) > self.max_bytes:
            raise ValueError("Write content exceeds the commander size limit")
        path, relative = self._path(relative)
        if not path.parent.is_dir():
            raise PolicyError("Create or select an existing workspace directory first")
        before = self._read_bytes(relative, missing_ok=True)
        before_sha = self._sha(before)
        if expected_sha256 is not None and expected_sha256 != before_sha:
            raise PolicyError("File changed since it was read")
        old = self._decode(before) if before is not None else ""
        diff = "".join(difflib.unified_diff(old.splitlines(keepends=True), content.splitlines(keepends=True),
                                            fromfile=relative + " (before)", tofile=relative + " (after)"))
        return self._approval("file.write", {
            "path": relative, "content": content, "before_sha256": before_sha, "after_sha256": self._sha(encoded),
            "before_exists": before is not None, "diff": diff[:64000], "diff_truncated": len(diff) > 64000,
            "bytes": len(encoded), "undo": "A separate owner-approved preview restores the saved previous contents.",
        })

    def _executable(self, argv):
        if not isinstance(argv, list) or not 1 <= len(argv) <= 64 or any(
            not isinstance(arg, str) or len(arg) > 16000 or "\x00" in arg for arg in argv
        ) or not argv[0] or sum(len(arg) for arg in argv) > 64000:
            raise ValueError("Command requires 1..64 bounded string arguments")
        executable = sys.executable if argv[0] in {"python", "python3"} else shutil.which(argv[0], path=os.environ.get("PATH",os.defpath))
        if executable is None:
            raise PolicyError("Executable is not available locally; no package is downloaded")
        # Preserve the invocation path: resolving a venv Python symlink would
        # silently switch the child to the global Python environment.
        executable = Path(executable).absolute()
        if not executable.is_file() or executable.stat().st_size > 512_000_000:
            raise PolicyError("Executable is invalid or exceeds the hashing limit")
        digest = hashlib.sha256()
        with executable.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        return str(executable), digest.hexdigest()

    def preview_command(self, argv, cwd="."):
        directory, cwd = self._path(cwd, root_allowed=True)
        if not directory.is_dir():
            raise PolicyError("Command working directory must exist inside the workspace")
        executable, digest = self._executable(argv)
        return self._approval("command.run", {"argv": list(argv), "cwd": cwd or ".", "executable": executable,
                                               "executable_sha256": digest, "timeout_seconds": self.TIMEOUT,
                                               "max_output_bytes": self.MAX_OUTPUT, "risk": self.COMMAND_RISK,
                                               "os_sandbox": False, "undo": "Commands have no automatic undo."})

    def execute(self, approval_id):
        with self._lock:
            row = self.store.one("SELECT * FROM approvals WHERE id=?", (approval_id,))
            if not row or row["action_type"] not in {"file.write", "command.run"} or row["status"] != "APPROVED" or row["expires_at"] <= now():
                raise PolicyError("A valid unconsumed owner approval is required")
            preview = json.loads(row["preview_json"])
            if (not isinstance(preview.get("signature"), str) or not hmac.compare_digest(preview["signature"], self._signature(preview)) or
                    preview.get("workspace") != str(self.root) or preview.get("action_type") != row["action_type"]):
                raise PolicyError("Approval preview integrity check failed")
            if row["action_type"] == "file.write":
                self._path(preview["path"])
                if self._sha(self._read_bytes(preview["path"], missing_ok=True)) != preview["before_sha256"]:
                    raise PolicyError("Workspace file changed; request a new preview")
                if self._sha(preview["content"].encode()) != preview["after_sha256"]:
                    raise PolicyError("Write content does not match its approved digest")
            else:
                self._path(preview["cwd"], root_allowed=True)
                executable, digest = self._executable(preview["argv"])
                if executable != preview["executable"] or digest != preview["executable_sha256"]:
                    raise PolicyError("Executable changed; request a new command preview")
            changed = self.store.execute("UPDATE approvals SET status='EXECUTING' WHERE id=? AND status='APPROVED' AND expires_at>?",
                                         (approval_id, now()))
            if changed != 1:
                raise PolicyError("Approval expired or was already consumed")
            try:
                receipt = self._write(approval_id, preview) if row["action_type"] == "file.write" else self._command(approval_id, preview)
                state = "EXECUTED" if receipt["ok"] else "FAILED"
                from .secrets import redact
                receipt = getattr(self.store,'redactor',redact)(receipt)
                self.store.execute("UPDATE approvals SET status=? WHERE id=? AND status='EXECUTING'", (state, approval_id))
                artifact = self.store.put_evidence(canonical_json(receipt).encode(), "commander.receipt", approval_id, suffix=".json")
                receipt["evidence"] = {key: artifact[key] for key in ("id", "path", "sha256")}
                self.store.event("COMMANDER_EXECUTED", {"approval_id": approval_id, "ok": receipt["ok"], "evidence_id": artifact["id"],
                                                        "receipt_sha256": artifact["sha256"]})
                return receipt
            except BaseException:
                self.store.execute("UPDATE approvals SET status='FAILED' WHERE id=? AND status='EXECUTING'", (approval_id,))
                self.store.event("COMMANDER_FAILED", {"approval_id": approval_id})
                raise

    def _write(self, approval_id, preview):
        path, relative = self._path(preview["path"])
        before = self._read_bytes(relative, missing_ok=True)
        if self._sha(before) != preview["before_sha256"]:
            raise PolicyError("File changed before write")
        backup = self.store.put_evidence(before or b"", "commander.before", approval_id,
                                          {"path": relative, "existed": before is not None, "sha256": self._sha(before)}, suffix=".bin")
        parent = self._parent_fd(relative)
        temporary_name = ".danidin-write-" + uid()
        try:
            # Re-read through the same guarded directory before atomic replacement.
            if self._sha(self._read_bytes(relative, missing_ok=True)) != preview["before_sha256"]:
                raise PolicyError("File changed during write preparation")
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            temporary_path = path.parent / temporary_name
            fd = os.open(temporary_name if parent is not None else temporary_path, flags, 0o600, dir_fd=parent)
            with os.fdopen(fd, "wb") as target:
                target.write(preview["content"].encode()); target.flush(); os.fsync(target.fileno())
            if parent is not None:
                os.replace(temporary_name, path.name, src_dir_fd=parent, dst_dir_fd=parent)
                os.fsync(parent)
            else:
                self._path(relative)
                os.replace(temporary_path, path)
            actual = self._read_bytes(relative)
            actual_sha = self._sha(actual)
            if actual_sha != preview["after_sha256"]:
                raise RuntimeError("Write readback digest mismatch")
            return {"ok": True, "approval_id": approval_id, "action_type": "file.write", "path": relative,
                    "before_sha256": preview["before_sha256"], "sha256": actual_sha, "bytes": len(actual),
                    "before_evidence_id": backup["id"], "created_new_file": before is None,
                    "atomic_replace": True, "directory_handle_guard": parent is not None}
        finally:
            try:
                os.unlink(temporary_name if parent is not None else path.parent / temporary_name, dir_fd=parent)
            except FileNotFoundError:
                pass
            finally:
                if parent is not None:
                    os.close(parent)

    @staticmethod
    def _terminate(process):
        try:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
        except (ProcessLookupError, OSError):
            pass

    def _command(self, approval_id, preview):
        directory, _ = self._path(preview["cwd"], root_allowed=True)
        buffers = {"stdout": bytearray(), "stderr": bytearray()}
        lock, exceeded = threading.Lock(), threading.Event()
        started, timed_out = time.monotonic(), False
        with tempfile.TemporaryDirectory(prefix="danidin-command-") as temporary:
            env = {"PATH": os.environ.get("PATH",os.defpath), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "DANI_COMMAND_TMP": temporary,
                   "TMPDIR": temporary, "TMP": temporary, "TEMP": temporary}
            if os.name == "nt":
                for key in ("SystemRoot", "WINDIR", "COMSPEC"):
                    if key in os.environ:
                        env[key] = os.environ[key]
            process = subprocess.Popen([preview["executable"], *preview["argv"][1:]], cwd=directory, env=env,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       shell=False, start_new_session=os.name == "posix")

            def collect(stream, name):
                try:
                    while True:
                        block = os.read(stream.fileno(), 8192)
                        if not block:
                            break
                        with lock:
                            remaining = self.MAX_OUTPUT - sum(len(value) for value in buffers.values())
                            buffers[name].extend(block[:max(0, remaining)])
                            if len(block) > remaining:
                                exceeded.set()
                                self._terminate(process)
                finally:
                    stream.close()

            readers = [threading.Thread(target=collect, args=(process.stdout, "stdout"), daemon=True),
                       threading.Thread(target=collect, args=(process.stderr, "stderr"), daemon=True)]
            for reader in readers:
                reader.start()
            try:
                process.wait(timeout=self.TIMEOUT)
            except subprocess.TimeoutExpired:
                timed_out = True
                self._terminate(process)
                process.wait(timeout=5)
            # Stop descendants holding inherited output handles after their parent exited.
            for reader in readers:
                reader.join(timeout=0.2)
            if any(reader.is_alive() for reader in readers):
                self._terminate(process)
                for reader in readers:
                    reader.join(timeout=1)
        with lock:
            captured = {name: bytes(value) for name, value in buffers.items()}
        receipt = {"ok": process.returncode == 0 and not timed_out and not exceeded.is_set(),
                   "approval_id": approval_id, "action_type": "command.run", "argv": preview["argv"], "cwd": preview["cwd"],
                   "executable": preview["executable"], "exit_code": process.returncode, "timed_out": timed_out,
                   "output_truncated": exceeded.is_set(), "duration_seconds": round(time.monotonic() - started, 6),
                   "os_sandbox": False, "automatic_undo": False}
        for name, raw in captured.items():
            receipt[name] = raw.decode("utf-8", errors="replace")
            receipt[name + "_sha256"] = hashlib.sha256(raw).hexdigest()
            receipt[name + "_bytes"] = len(raw)
        return receipt

    def undo_write(self, approval_id):
        row = self.store.one("SELECT * FROM approvals WHERE id=?", (approval_id,))
        if not row or row["action_type"] != "file.write" or row["status"] != "EXECUTED":
            raise PolicyError("An executed file write is required for undo")
        evidence = self.store.one("SELECT * FROM evidence WHERE trace_id=? AND kind='commander.before' ORDER BY created_at DESC LIMIT 1", (approval_id,))
        if not evidence:
            raise PolicyError("Saved previous contents are unavailable")
        from .policy import safe_path
        raw = safe_path(self.settings.evidence_dir, evidence["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != evidence["sha256"]:
            raise PolicyError("Saved previous contents failed integrity verification")
        metadata = json.loads(evidence["metadata_json"])
        preview = json.loads(row["preview_json"])
        if (not isinstance(preview.get("signature"), str) or not hmac.compare_digest(preview["signature"], self._signature(preview)) or
                metadata.get("path") != preview.get("path") or metadata.get("existed") != preview.get("before_exists") or
                (self._sha(raw) if metadata.get("existed") else None) != preview.get("before_sha256")):
            raise PolicyError("Saved contents do not match the original approved write")
        if not metadata.get("existed"):
            raise PolicyError("This write created a new file. Delete it yourself; automated deletion is unsupported")
        result = self.preview_write(metadata["path"], self._decode(raw), expected_sha256=preview["after_sha256"])
        return {**result, "undo_of": approval_id}
