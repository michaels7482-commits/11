"""Replaceable secret storage and redaction without returning secrets to a UI.

Environment values take precedence. Windows uses current-user DPAPI with no UI
prompt. Other systems use an honestly labelled owner-only local file fallback;
file permissions are protection at rest, not encryption or an OS keychain.
"""
from __future__ import annotations

import ctypes
import json
import os
import re
import stat
import tempfile
import threading
from pathlib import Path

MASK = "[REDACTED]"
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,127}$")
_KEY = re.compile(r"api[_-]?key|secret|password|passwd|credential|authorization|access[_-]?token|refresh[_-]?token|private[_-]?key|cookie|session", re.I)
_ASSIGNMENT = re.compile(r"(?i)([\"']?(?:api[_-]?key|access[_-]?token|refresh[_-]?token|token|password|secret|authorization)[\"']?\s*[:=]\s*)(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\s,;}]+)")
_BEARER = re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+")
_KNOWN = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{8,}|hf_[A-Za-z0-9]{12,}|ghp_[A-Za-z0-9]{12,}|github_pat_[A-Za-z0-9_]{12,}|AIza[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16})\b")
_PEM = re.compile(r"-----BEGIN [^-\r\n]*PRIVATE KEY-----.*?-----END [^-\r\n]*PRIVATE KEY-----", re.S)


class SecretError(ValueError):
    pass


def _name(name):
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        raise SecretError("Secret name must contain bounded letters, numbers and underscores")
    return name


def _sensitive(key):
    normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
    if normalized in {'sessionid','sessioncount'}: return False  # Public execution IDs; auth cookies are separate.
    return normalized in {"token", "apikey", "auth", "pin"} or bool(_KEY.search(str(key)))


def redact(value, secrets=()):
    """Recursively redact headers, secret fields, credentials and known values.

This is a log safeguard, not a detector capable of identifying every secret in
arbitrary prose. Callers should still avoid logging raw requests and model data.
"""
    values = {secret for secret in secrets if isinstance(secret, str) and secret}
    values.update(secret for name, secret in os.environ.items() if secret and (_sensitive(name) or name.startswith("DANI_SECRET_")))
    def clean(item):
        if isinstance(item, dict):
            return {key: MASK if _sensitive(key) else clean(content) for key, content in item.items()}
        if isinstance(item, (list, tuple)):
            return [clean(content) for content in item]
        if isinstance(item, str):
            text = item
            for secret in sorted(values, key=len, reverse=True):
                text = text.replace(secret, MASK)
            text = _PEM.sub(MASK, text)
            text = _BEARER.sub(lambda match: match.group(1) + " " + MASK, text)
            text = _KNOWN.sub(MASK, text)
            text = _ASSIGNMENT.sub(lambda match: match.group(1) + MASK, text)
            text = re.sub(r"(?i)(https?://)[^/\s:@]+:[^/\s@]+@", r"\1[REDACTED]@", text)
            text = re.sub(r"(?i)([?&](?:api_key|key|token|secret|access_token)=)[^&\s]+", r"\1[REDACTED]", text)
            return text
        if item is None or isinstance(item, (bool, int, float)):
            return item
        return "[UNLOGGED_OBJECT]"
    return clean(value)


class EnvSecretStore:
    def __init__(self, prefix="DANI_SECRET_"):
        self.prefix = prefix

    def get(self, name):
        _name(name)
        return os.environ.get(self.prefix + name.upper()) or os.environ.get(name)

    def set(self, name, value):
        raise SecretError("Configure environment secrets outside the application")

    def delete(self, name):
        raise SecretError("Remove environment secrets outside the application")

    def status(self):
        return {"backend": "environment", "writable": False, "configured_count": sum(bool(value) for key, value in os.environ.items() if key.startswith(self.prefix))}

    def __repr__(self):
        return "<EnvSecretStore values=REDACTED>"


def _dpapi(raw: bytes, protect: bool) -> bytes:
    if os.name != "nt":
        raise SecretError("Windows DPAPI is unavailable on this system")
    from ctypes import wintypes
    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]
    buffer = ctypes.create_string_buffer(raw)
    source = Blob(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    target = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    flags = 1  # CRYPTPROTECT_UI_FORBIDDEN; protection stays with current OS user.
    if protect:
        operation = crypt.CryptProtectData
        operation.argtypes = [ctypes.POINTER(Blob), wintypes.LPCWSTR, ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
        operation.restype = wintypes.BOOL
        success = operation(ctypes.byref(source), "DaniDin local secrets", None, None, None, flags, ctypes.byref(target))
    else:
        operation = crypt.CryptUnprotectData
        operation.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
        operation.restype = wintypes.BOOL
        success = operation(ctypes.byref(source), None, None, None, None, flags, ctypes.byref(target))
    if not success:
        raise SecretError("Windows secret protection/unprotection failed")
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        kernel.LocalFree(ctypes.cast(target.pbData, ctypes.c_void_p))


class SecretStore:
    MAX_BYTES = 128000

    def __init__(self, settings):
        self.env = EnvSecretStore()
        self.directory = Path(settings.data_dir) / "secrets"
        if self.directory.is_symlink():
            raise SecretError("Secret directory must not be a symlink")
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if os.name != "nt":
            self.directory.chmod(0o700)
        self.path = self.directory / "local.sec"
        self._lock = threading.RLock()
        self._observed = set()

    def _read(self):
        if self.path.is_symlink():
            raise SecretError("Secret file must not be a symlink")
        try:
            descriptor = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        except FileNotFoundError:
            return {}
        try:
            with os.fdopen(descriptor, "rb") as file:
                info = os.fstat(file.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > self.MAX_BYTES:
                    raise SecretError("Unsafe secret file")
                if os.name != "nt" and (info.st_mode & 0o077 or info.st_uid != os.getuid()):
                    raise SecretError("Secret file must be owned by this user with mode 0600")
                raw = file.read(self.MAX_BYTES + 1)
            if len(raw) > self.MAX_BYTES:
                raise SecretError("Secret file exceeds its size limit")
            if os.name == "nt":
                raw = _dpapi(raw, False)
            values = json.loads(raw)
            if not isinstance(values, dict) or any(not _NAME.fullmatch(key) or not isinstance(value, str) for key, value in values.items()):
                raise SecretError("Secret storage format is invalid")
            return values
        except (OSError, UnicodeError, json.JSONDecodeError, TypeError) as exc:
            raise SecretError("Secret storage cannot be read safely") from exc

    def _write(self, values):
        raw = json.dumps(values, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        if len(raw) > self.MAX_BYTES:
            raise SecretError("Secret storage exceeds its size limit")
        if os.name == "nt":
            raw = _dpapi(raw, True)
        descriptor, temporary = tempfile.mkstemp(prefix=".secret-", dir=self.directory)
        try:
            with os.fdopen(descriptor, "wb") as file:
                if os.name != "nt":
                    os.fchmod(file.fileno(), 0o600)
                file.write(raw)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.path)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def get(self, name):
        _name(name)
        with self._lock:
            value = self.env.get(name) or self._read().get(name)
            if value:
                self._observed.add(value)
            return value

    def set(self, name, value):
        _name(name)
        if not isinstance(value, str) or not value or len(value) > 32000 or "\x00" in value:
            raise SecretError("Secret value must be nonempty bounded text")
        with self._lock:
            values = self._read()
            values[name] = value
            self._write(values)
            self._observed.add(value)
        return {"stored": True, "name": name, "secret": MASK, "protection": self.status()["backend"]}

    def delete(self, name):
        _name(name)
        with self._lock:
            values = self._read()
            removed = values.pop(name, None) is not None
            self._write(values)
        return {"name": name, "deleted_local": removed, "environment_still_configured": self.env.get(name) is not None}

    def redact(self, value):
        with self._lock:
            return redact(value, secrets=self._observed | set(self._read().values()))

    def status(self):
        return {"backend": "windows_dpapi" if os.name == "nt" else "protected_local_file", "encrypted_at_rest": os.name == "nt", "environment_precedence": True, "configured_local_count": len(self._read()), "file_mode": "0600" if os.name != "nt" else "current-user DPAPI"}

    def __repr__(self):
        return "<SecretStore values=REDACTED>"
