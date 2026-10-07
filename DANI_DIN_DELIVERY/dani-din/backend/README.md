# Backend implementation index

The installable Python package is [`../danidin/`](../danidin/), preserving existing imports and launch commands. This directory is an index, not a duplicate backend or placeholder service.

Core adapters and orchestration: `exchange.py`/`ledger.py`/`council_exchange.py`, `native.py`, `orchestration.py`, `governance.py`, `policy.py`, `network.py`, `browser.py`, `memory.py`/`knowledge.py`. Canonical continuity and time: `hila.py`, `scheduler.py`. Persistence/verification: `storage.py`, `migrations.py`, `events.py`, `truth.py`, `snapshots.py`, `runtime_lock.py`. Interface/security: `api.py`, `v101_api.py`, `secrets.py`, `ui_bootstrap.py`.

Run the existing FastAPI application with `python -m danidin serve`, or the desktop launcher for a one-use browser handoff. Versioned endpoints are registered by `v101_api`; legacy endpoints preserve baseline behavior. Keep permission and lease checks at tool invocation; do not put provider credentials or business logic into UI code. See [ARCHITECTURE.md](../ARCHITECTURE.md).
