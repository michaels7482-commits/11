# DANI-DIN V101 — architecture

Release `101.0.7` is a local, owner-controlled application above replaceable model and tool adapters. Dani-Din orchestrates work and persists continuity, goals, commitments and the next safe action. Desktop Commander, cloud inference and browser automation are optional. The production code lives in `danidin/`; the `backend/` and `frontend/` indexes describe those implementations without duplicating them.

```mermaid
flowchart TD
    UI[Hebrew RTL desktop UI] --> API[Local API: session, CSRF, v1 schemas]
    API --> Manager[Canonical projects, commitments and reminders]
    API --> Engine[Durable mission runtime]
    Engine --> Detectives[Parent-child detectives, dependencies and checkpoints]
    Detectives --> Authority[Permission AND signed capability lease]
    Authority --> Tools[Native filesystem, constrained process, Git, tests, HTTP]
    Authority --> Hawk[Isolated static-document Playwright adapter]
    Engine --> Scheduler[Persistent calendar and condition scheduler]
    Engine --> Exchange[Universal model exchange and router]
    Exchange --> Models[Local providers and optional configured BYOK]
    Exchange --> Costs[Reservations, token usage and hard ceilings]
    Engine --> Truth[Execution receipts and verified truth claims]
    Manager --> DB[(SQLite WAL and versioned migrations)]
    Scheduler --> DB
    Costs --> DB
    Truth --> Evidence[Evidence files and audit hashes]
    DB --> Recovery[Startup reconciliation, snapshots and restore journal]
```

| Module | Responsibility |
|---|---|
| `config`, `storage`, `migrations` | Validated paths, transactions, foreign keys, indexes, schema version 101 and pre-upgrade backup |
| `engine`, `orchestration` | Missions, detective trees, priority/dependency eligibility, retry/backoff, checkpoints, idempotency, heartbeat/watchdog and dead letters |
| `governance`, `policy` | Independent permission rules, deny precedence, scoped signed leases, expiry/revocation and central Human Gates |
| `events` | Durable named consumers, filtering, ordered delivery, cumulative acknowledgment and replay; at-least-once dispatch |
| `manager`, `scheduler` | Canonical project state, evidence-backed commitments, overdue reminders and persistent schedules |
| `exchange`, `ledger`, `council_exchange` | Provider protocols, discovery/health, routing, bounded streaming/cancellation, cost reservations and six-role decisions |
| `memory`, `knowledge` | Relational provenance, document/chunk lexical retrieval, optional semantic adapters, project memory and episodes |
| `native`, `commander`, `network`, `browser` | Authorized native tools, owner-gated command previews, distinct local/remote network policies and isolated browser evidence |
| `truth`, `snapshots`, `runtime_lock` | Receipts, executed acceptance checks, integrity verification, one runtime owner and recoverable restore |
| `secrets`, `ui_bootstrap`, `api`, `v101_api` | Secret abstraction/redaction, one-use desktop handoff, session/CSRF and versioned endpoints |

The native runtime executes one job at a time. Detective/worker concurrency fields enforce eligibility limits; they do not imply that this release runs a parallel OS-isolated worker farm. A model response is data, never authority to grant a permission, approve a gate or run code.

Schedules support once, interval, daily, weekly, cron-like and condition forms. They persist next-run state, pause/resume, bounded missed-run policy and restart reconciliation. Calendar scheduling uses IANA zones, with pinned tzdata included for Windows. Condition schedules evaluate defined data predicates, not arbitrary Python expressions. Source-refresh state remains durable and prevents overlapping refresh work for the same source.

ModelProvider handlers implement Ollama, OpenAI-compatible, Anthropic and Gemini protocols. Catalog families reuse the relevant protocol adapter, with data-driven models and explicit endpoint/credential configuration. Protocol implementation is not evidence of a live connection to every provider. Cloud entries remain disabled or `UNCONFIGURED` without owner setup; installed local models and actual model quality are separate verification scopes. [MODEL_PROVIDERS.md](MODEL_PROVIDERS.md) and [COST_ROUTER.md](COST_ROUTER.md) describe the boundaries.

The maintained browser adapter remains deliberately limited to sanitized public static documents and local fixtures. It renders a real isolated Chromium context with scripts and page-network access disabled. Live authenticated sites, personal Chrome profiles, CAPTCHA bypass, remote form submission and payments are not implemented. Browser absence does not prevent core boot. Filesystem operations are workspace-confined; an explicitly owner-approved subprocess has the owner's OS authority and is not an OS sandbox.

Audit events use a transactional append-only hash chain; SHA-256 detects alteration relative to trusted state, not authorship or an adversary rewriting all local state. Receipts and truth claims refer to executed checks and registered evidence. A DONE workflow must have an actual receipt and integrity-verified evidence. Model council verdicts remain advice and do not establish factual truth by consensus.

Local data lives in a selected private directory. SQLite remains canonical; vectors are supplementary and replaceable. Snapshots contain database, registered evidence and supported fixture/export files, not an entire machine, workspace backup or model installation. [RECOVERY.md](RECOVERY.md) documents upgrade, restart and rollback. [SECURITY.md](SECURITY.md) documents local trust and remaining risks.

The shipped interface uses local HTML/CSS/JavaScript and Python/Pydantic API types; it requires no Node build, remote assets or commercial client. Optional MCP stdio and OS user-service definitions are adapters. The desktop launcher opens a 60-second one-use nonce in the URL fragment; the UI removes it immediately, exchanges it for a normal session and never exposes the long-lived owner key in its console output.
