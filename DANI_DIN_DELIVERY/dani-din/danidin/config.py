from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Settings:
    data_dir: Path
    host: str = "127.0.0.1"
    port: int = 7475
    ollama_url: str = "http://127.0.0.1:11434"
    models: tuple[str, ...] = ("qwen2.5:3b", "llama3.2:3b", "gemma2:2b")
    embedding_model: str = "nomic-embed-text"
    headed: bool = True
    worker_poll: float = 0.5
    max_attempts: int = 3
    job_timeout: float = 45
    lease_seconds: float = 120
    max_bytes: int = 2_000_000
    model_timeout: float = 30
    workspace_root: Path | None = None
    model_backend: str = "ollama"
    local_model_url: str = "http://127.0.0.1:8080"

    def __post_init__(self):
        self.data_dir = Path(self.data_dir).expanduser().resolve()
        if self.workspace_root is not None:
            self.workspace_root = Path(self.workspace_root).expanduser().resolve()
        if self.model_backend not in {"ollama","openai-local"}: raise ValueError("Unknown local model backend")
        if self.host != "127.0.0.1":
            raise ValueError("Only 127.0.0.1 binding is supported")
        if not 1024 <= self.port <= 65535:
            raise ValueError("Port must be between 1024 and 65535")
        if self.worker_poll <= 0 or self.max_attempts < 1 or self.job_timeout <= 0:
            raise ValueError("Worker limits must be positive")
        if self.lease_seconds <= self.job_timeout:
            raise ValueError("Lease duration must exceed job timeout")
        if not 1024 <= self.max_bytes <= 10_000_000:
            raise ValueError("max_bytes must be 1024..10000000")

    @classmethod
    def from_env(cls):
        return cls(
            data_dir=Path(os.environ.get("DANI_DATA_DIR", "data")),
            host=os.environ.get("DANI_BIND", "127.0.0.1"),
            port=int(os.environ.get("DANI_PORT", "7475")),
            ollama_url=os.environ.get("DANI_OLLAMA_HOST", "http://127.0.0.1:11434"),
            models=tuple(x.strip() for x in os.environ.get("DANI_MODELS", "qwen2.5:3b,llama3.2:3b,gemma2:2b").split(",") if x.strip()),
            embedding_model=os.environ.get("DANI_EMBEDDING_MODEL", "nomic-embed-text"),
            headed=os.environ.get("DANI_BROWSER_HEADED", "true").lower() in {"1", "true", "yes"},
            workspace_root=Path(os.environ["DANI_WORKSPACE_DIR"]) if os.environ.get("DANI_WORKSPACE_DIR") else None,
            model_backend=os.environ.get("DANI_MODEL_BACKEND","ollama"),
            local_model_url=os.environ.get("DANI_LOCAL_MODEL_URL","http://127.0.0.1:8080"),
        )

    @property
    def db_path(self): return self.data_dir / "dani.db"
    @property
    def evidence_dir(self): return self.data_dir / "evidence"
    @property
    def snapshots_dir(self): return self.data_dir / "snapshots"
    @property
    def fixtures_dir(self): return self.data_dir / "fixtures"
    @property
    def token_path(self): return self.data_dir / "access.token"
    @property
    def secret_path(self): return self.data_dir / "lease.key"
    @property
    def workspace_dir(self): return self.workspace_root or self.data_dir / "workspace"

    def ensure(self):
        for path in (self.data_dir, self.evidence_dir, self.snapshots_dir, self.fixtures_dir,
                     self.data_dir / "exports", self.data_dir / "quarantine", self.workspace_dir):
            existed=path.exists()
            path.mkdir(parents=True, exist_ok=True)
            preserve_workspace=path==self.workspace_dir and self.workspace_root is not None and existed
            if os.name != "nt" and not preserve_workspace: path.chmod(0o700)
        for path in (self.token_path, self.secret_path):
            if not path.exists():
                # O_EXCL avoids overwriting an existing identity during concurrent startup.
                try:
                    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                except FileExistsError:
                    continue
                with os.fdopen(fd, "w", encoding="ascii") as out:
                    out.write(secrets.token_hex(32) + "\n")
            if os.name != "nt": path.chmod(0o600)
