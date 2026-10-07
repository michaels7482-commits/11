# Historical Dani Din 1.0 baseline architecture

Current V101 architecture is documented in [../ARCHITECTURE.md](../ARCHITECTURE.md). This document preserves the constructed V100 baseline; V101 adds independent permissions, HILA canonical state, advanced scheduler, detective orchestration, Universal Model Exchange/cost ledger, knowledge, native tools and verified receipts. Historical limitations or provider boundaries below are not the current V101 interface contract.

This release implements a standalone local opportunity-research application based on the uploaded master directive, with a dedicated agent runtime and workspace commander. It requires no Desktop Commander subscription, external MCP client or paid inference account. It is not a complete personal operating system or a clone of any vendor's Desktop Commander. The deployment unit is one Python process and one private data directory. Independent scouts run through durable job contracts, not arbitrary shell commands. No cloud inference or automatic model download is present.

```mermaid
flowchart TD
    User[Owner: local RTL dashboard] --> API[FastAPI: loopback authentication and CSRF]
    API --> Engine[Mission state machine and durable scheduler]
    Engine --> Jobs[Three scout roles and bounded retries]
    Jobs --> Policy[Signed capability leases]
    Policy --> Fetch[Public HTTPS source fetcher or local fixture]
    Fetch --> Findings[Deduplication and explained scoring]
    Findings --> Store[(SQLite WAL)]
    Store --> Memory[FTS5 + optional vectors + explicit relationships]
    Memory --> Router[Local Ollama adapter]
    Router --> Council[Role-separated model council]
    API --> Preview[Netz preview and human gate]
    Preview --> Static[Sanitized offline Chromium document]
    Store --> Ledger[Hash-chained events and evidence files]
    Store --> Snapshots[Verified snapshot and safety restore]
    Ledger --> API
    API --> Commander[Local workspace read/search and owner-gated write/argv]
    MCP[Optional stdio MCP client] --> Commander
```

## Runtime and persistence

`config.Settings` validates loopback binding and operational limits, and creates owner-token and lease-secret files. `storage.Store` owns the schema, SQLite transactions, evidence registration and audit chain. SQLite foreign keys, busy timeouts and WAL are enabled. Tables and paths are described in [CONTRACT.md](CONTRACT.md); implementation migrations are the authoritative on-disk schema.

The engine translates a mission into three role-specific scout jobs. Jobs persist their status, retry count, readiness and ownership metadata. The scheduler persists repeating mission contracts and source-refresh state, so it can resume after a restart. Authorized sources with a configured refresh interval of at least 60 seconds create refresh missions when due; a source does not overlap its still-active refresh mission. Restart catch-up is bounded rather than expanding into every missed interval. It is a polling service, not a guarantee of continuous execution: a stopped or sleeping machine performs no work. Retries are bounded; repeated failure becomes a visible mission/job state. Role selection never grants additional authority.

`events.EventBus` implements durable named local consumers over committed ledger events. `register` persists an optional event-type filter and consumer offset; `poll` selects ordered matching events before the batch limit and records delivery; `ack` cumulatively advances only that consumer's delivered offset. Re-registering after restart preserves the offset and filter. Async `dispatch` accepts synchronous or asynchronous handlers, acknowledges successful processing, and retains failed or cancelled events for replay. Delivery is at least once, and side-effect handlers must be idempotent; use one dispatcher process per consumer. The bus grants no autonomous action permissions and is not a distributed messaging broker. Event hashes detect alteration relative to the current database chain; a privileged attacker replacing both files and hashes is outside this integrity mechanism's protection.

## Sources and network boundary

Sources must be explicitly registered and authorized. HTTPS access rejects credentials, unusual ports and non-public destinations. The fetcher validates domains and every redirect, connects to a checked IP address with the original TLS hostname, limits response size and time, and observes robots and rate limits. Public information is untrusted data. Content cannot become a policy instruction or acquire permission by asking a model to ignore restrictions. Local `fixture://` sources are confined to the fixture directory.

This release intentionally does not support general browser network access. Netz fetches a permitted static document through that boundary, sanitizes it, and renders the result in a script-disabled offline Playwright context. Chromium therefore does not independently follow a page's scripts, third-party assets, private-network URLs or service workers. Screenshots and traces are real artifacts when a compatible Chromium is installed. A missing browser returns an unavailable capability.

Approved supported actions are static-link navigation through the same fetch policy and text changes in the isolated document. A preview includes the proposed action and document hash; execution requires an unexpired owner approval and checks document consistency. A fill changes only the isolated representation and cannot submit data to a website. Payments, submit, send, publish, upload, delete and permission changes remain unsupported even if a user tries to approve them. Logged-in accounts, complex live sites, CAPTCHA bypass and private browser profiles are outside this release.

## Human authority and secrets

The web application binds only to `127.0.0.1`. The owner logs in with the locally generated token; subsequent requests use an expiring local session. Write endpoints require CSRF validation, and the gateway checks Host/Origin. This is a local HTTP application, so it does not claim HTTPS transport encryption. Do not forward its port or expose it through a public reverse proxy without designing a different deployment boundary.

Capability leases are signed, persisted and limited by subject, capability, target scope and expiration. Revocation, tampering and expiry deny authorization. Scouts do not automatically execute arbitrary code generated by an LLM. Scout isolation is logical application authorization, not a container or OS sandbox. Possession of the owner token gives owner-level application control; operating-system access to data and secret files must also be restricted.

On POSIX, private files/directories use owner permissions where supported. Windows confidentiality depends on account and directory ACLs; chmod alone is not an ACL policy. Data and snapshots are unencrypted in this release. A filesystem attacker, compromised dependency or malicious local administrator cannot be contained by the application alone.

## Standalone workspace and optional MCP

`DANI_WORKSPACE_DIR` selects a local workspace, by default `workspace` under the data directory. Read, directory-listing and text-search operations are confined to it. Write and command requests prepare an exact preview first; the owner grants or rejects the request in the authenticated dashboard. Model/MCP clients may request a preview but cannot approve it. Execution uses an explicit argv list and does not invoke a shell implicitly; an explicitly approved shell or interpreter still runs. The executable digest is checked, but arbitrary script/config arguments are not an immutable bundle. An approved subprocess runs with the owner's OS privileges and can affect locations outside the workspace; descendant processes are not fully contained. This is a human-authorized command runner, not an OS sandbox.

`python -m danidin mcp` exposes local tools over stdio from the project directory. GUI clients can launch `scripts/mcp_server.py` by absolute path, without depending on a client-specific working-directory setting. It requires no remote service or API key; it is an optional adapter for compatible MCP clients. MCP callers cannot approve their own actions. The main dashboard remains usable without a client. A client that uses cloud inference may transmit tool results to its model provider; keeping this application local does not determine an external client's privacy behavior.

`python -m danidin chat` provides an optional direct terminal chat through the local Ollama adapter. Text generated in chat is not authority to run commands, and missing inference is reported explicitly. Models and browser binaries are installed or transferred separately by the owner. This release does not bundle model weights or manage model-provider accounts.

## Models, memory and council

`models.ModelRouter` is the sole Ollama inference adapter. Its configured endpoint must be loopback. Default candidates are `qwen2.5:3b`, `llama3.2:3b` and `gemma2:2b`. Models are interchangeable by configuration; inference-provider replacement requires a compatible adapter. Timeouts and fallback attempts are bounded. The router reports model names and failures, and never presents a canned offline response as generated inference.

The memory layer combines real SQLite FTS5/BM25 retrieval, optional real embedding vectors, and explicitly recorded relationships. Embeddings are tagged with their model; incompatible dimensions/model identities cannot silently become valid similarity comparisons. Expired memories are excluded and provenance/confidence accompany retrieval. Deletion removes the record and its searchable representation. The graph is a SQLite relationship table, not a separate graph database. The release does not claim a learned knowledge graph or semantic search without an embedding model.

An answer request retrieves local context first and supplies it to the local model when available. Without a model, it returns retrieved context and an explicit generation-unavailable status. The council assigns different reasoning roles and records actual model identities and warnings. Fallback can cause one model to perform several roles; this is visible. Council agreement is not verified factual truth and does not authorize actions.

## Evidence, snapshots and verification

Evidence files are stored locally with SHA-256, metadata and trace identifiers. Event entries form a hash chain. Integrity checks read back files and hashes; missing/corrupt evidence or chain failures produce failed checks. Evidence is append-only by application convention; the filesystem and SQLite are still writable by their owner.

Snapshots take a coordinated SQLite backup with registered evidence, supported direct fixture/export files and a manifest. Workspace files, model weights, Python and local identity-secret files are not inside the application snapshot; back up the complete private directories separately when needed. Restore validates the selected snapshot, requires worker stoppage, and creates a safety snapshot before replacement. A corrupt pre-restore state can be retained as a forensic safety snapshot, explicitly unsuitable as a restore source. A restore journal permits restart recovery of an interrupted replacement. Shut down the server entirely before running CLI restore to avoid a competing process. Recovery does not undo external side effects, replace model weights, reinstall Python or recreate the whole operating system.

`scripts/verify_release.py` runs syntax checks, unittest, dependency-lock matching, pip dependency consistency, isolated initialization and integrity readback. It stores output, the real test/skip counts and SHA-256 checksums. It never assumes that optional external inference, a headed display or another operating system has been tested. `scripts/dependency_inventory.py` inventories installed versions and metadata offline; inventory is not a vulnerability audit. The separate `scripts/audit_dependencies.py --allow-network` retrieves published PyPI advisories for each locked version and records source URLs, response hashes and unknown/finding states. Add `--use-system-proxy` only when using an operator-configured proxy. The actual release advisory result is in [dependency_audit.json](../artifacts/dependency_audit.json); no known advisories at the recorded time does not prove absence of vulnerabilities. Unit fakes test failure contracts and are labeled by the tests; they do not establish real model availability.

## Training drills and local invention notes

The failure laboratory injects bounded faults into disposable SQLite/evidence directories and records observations, hashes and lessons into the owner's evidence store. Implemented drills cover lease expiration/revocation, altered evidence, corrupt-snapshot rejection and valid restore, duplicate sources/findings, and bounded retry of a missing fixture. Results distinguish passed, failed and skipped. The laboratory does not train model weights, simulate unexecuted capabilities as success, test live hardware failure, or cover every scenario in the master directive.

The invention vault stores local idea notes and a digest, always marking prior-art status unverified. It can prepare an owner approval preview for local export. The preview does not export a file or disclose content externally. A hash is an integrity check, not proof of inventorship, filing priority, novelty or patentability.

## Replaceability and current limits

Modules provide boundaries for engine, storage, policy, networking, memory, local inference, council, browser and snapshots. Changing model names is a configuration operation. Replacing SQLite, the vector representation, Ollama protocol or the Playwright renderer is an engineering task with adapter tests and data migration, not an already implemented one-click switch. The deployment has no compulsory proprietary API provider and remains usable without local inference.

Optional process supervision is supported through `scripts/generate_service.py`, which writes a reviewed user systemd unit, macOS LaunchAgent plist, or Windows Task Scheduler XML. It never installs or starts a service, writes outside the project, or stores owner tokens in a service definition. Windows uses the included `service_runner.py` and a local environment sidecar because Task Scheduler actions do not provide an environment map. Definitions use this machine's absolute project paths; owner installation instructions are in [AUTOSTART_HE.md](AUTOSTART_HE.md). Restart policies cannot provide execution while powered off or guarantee OS availability.

The [CI workflow](../.github/workflows/tests.yml) configures Python 3.12 checks on Linux, macOS and Windows, installing the pinned dependency closure and saving actual local test, skip and isolated CLI smoke results. Its existence is a configuration, not evidence that those remote jobs have already passed. No local installation requires GitHub or that workflow.

Features still outside this release include a complete personal OS, automatic OS service installation, encrypted backups, multi-user roles, container-isolated scouts, arbitrary autonomous building, the full failure-training laboratory, external invention disclosures or patent assessment, and broad live account automation. Extension work should preserve explicit permission scopes, local provenance, bounded work, real verification evidence and owner authority.
