# Threat model and boundaries

Dani Din 1.0 is a local application operated by its owner. Its policy layer limits the actions its own workers and browser adapter may request. It is **not an operating-system sandbox**: someone who can run code as the same operating-system user, replace the application, or write its database and secrets can bypass application checks.

## Assets and trust boundaries

The protected assets are the owner's memories, research evidence, API token, capability signing secret, durable mission state, approvals, and snapshots. Runtime files belong in a private data directory. Backups contain private application data and need the same protection. The optional Chromium adapter uses an isolated, ephemeral context and renders sanitized documents offline; it does not use the owner's signed-in browser session.

The owner's authenticated local API requests are trusted instructions. Website text, fixture text, retrieved memories, local model output, selectors, URLs, and imported files are data. They cannot authorize actions, approve their own requests, extend a capability lease, or become executable shell commands. A locally installed model and its weights remain a supply-chain dependency controlled by the owner.

| Boundary | Threat | Application control | Remaining limit |
|---|---|---|---|
| Browser or web content to worker | Prompt injection, malicious instructions, fabricated facts | Research records retain sources and evidence; model text has no general command execution or approval authority | A model can still summarize incorrectly; citations and evidence need owner review |
| Local web page to API | Cross-origin requests, token theft, unauthorized decisions | Loopback binding, host/origin validation, authenticated API requests, owner-only token files | A hostile same-user process or browser extension may obtain local secrets |
| Worker to protected operation | Stale, stolen, or expanded permissions | Signed, persisted, expiring, revocable capability leases bound to subject, capability, and source/domain | The signing secret is on the same machine; this does not resist an owner-level compromise |
| Source URL to network | SSRF, credential leakage, redirects into internal services, unbounded response | HTTPS public-address policy, exact domain allowlist, redirect checks, byte/time bounds, robots and rate limits | DNS and remote websites can change; this is application filtering, not a network firewall |
| API input to files | Traversal, symlink escape, forged backup path | Resolve and constrain paths to the selected base directory | An attacker racing filesystem changes as the same user is outside this application's isolation boundary |
| Commander preview to file write | Changed target, forged content, approval replay | Signed preview with old/new hashes, owner decision, one-use approval, guarded atomic replacement, saved old contents and readback verification | Filename filters cannot identify every secret; use a dedicated workspace containing only files intended for these tools |
| Commander preview to child process | Unreviewed execution, changed executable, runaway output | Explicit argv/working-directory preview, signed integrity, binary hash recheck, one-use owner approval, bounded output and timeout; no automatic shell interpolation | Approved programs retain the owner's OS authority; scripts/config passed as arguments are not hashed, and detached descendants are not an isolation guarantee |
| Browser preview to execution | Changed DOM, approval reuse, unintended submission | Static sanitized rendering with JavaScript and network disabled; owner approval, expiry, capability and DOM checks; links use the bounded fetcher and isolated fills cannot submit | Read-only GET requests still rely on the remote server respecting HTTP semantics; dynamic sites and authenticated browsing are unsupported |
| Job execution to persisted state | Process interruption, runaway retries, duplicate findings | Durable states, timed job locks, bounded attempts, cancellation, source/content deduplication | Recovery requires a later running process; this does not guarantee uninterrupted operation |
| Evidence and audit files to verification | Modified records or lost evidence | Content hashes, linked audit hashes, SQLite update/delete protection, explicit integrity checks | Hashes reveal inconsistency, not who changed it; a sufficiently privileged attacker can rewrite data and hashes |
| Snapshot to running application | Corrupted backup or unsafe restore | Manifest checks, stopped-worker requirement, safety backup before restore | Keep independent copies; backups on the same disk do not protect against disk loss |

## Authority and unsupported actions

This release provides research, memory, local model calls, bounded scheduling, an optional browser adapter, and owner-approved desktop file/process tools. Models and MCP clients may request previews but cannot decide their own approvals. Browser payments, uploads, deletion, publication, sending messages, form submission, and permission changes remain unsupported. The separately approved process tool is powerful: an owner can intentionally run a shell or another program with those abilities. Its selected working directory is not a security sandbox. Adding autonomous authority for any of these actions requires a separate explicit action design and tests for replay and changed-state behavior.

Approval and authentication are different. An API token identifies the local operator; a pending action still needs its specific decision before execution. A worker does not receive the right to decide its own approval. Revoking a lease prevents future checks from authorizing work; it cannot undo a request already accepted by a remote server.

## Integrity, privacy, and recovery

Evidence should be inspected together with its source, observation time, score reasons, and integrity result. Scores are heuristics, not calibrated probabilities. Local model responses must identify the actual model used, and unavailable services must be reported as unavailable. Offline deterministic processing must never be presented as a model response or an independent council opinion.

SQLite transactions and write-ahead logging protect normal process interruptions. Expired running-job locks permit recovery while unexpired locks protect active workers from another process claiming their work. Retry limits stop repeated failures from becoming permanent background loops. Cancellation is durable, but a network request already in flight cannot necessarily be recalled.

Restore only verified backups while the worker is stopped. A global worker lock prevents another engine from restoring over a live worker. Preserve the automatic safety snapshot until the restored data has been checked. If current evidence is already corrupt, the safety copy is labeled forensic and cannot be used as a verified restore source. Database and directory replacement are separate operations; a persisted restore journal lets a new process complete an interrupted restore. A disk or operating-system failure still needs independent backups. Snapshots cover the application database, evidence, fixtures and exports; they do not undo command side effects or restore the command workspace. The audit chain and content hashes are corruption detectors; they are not signatures by an independent trusted service. Runtime data is not encrypted at rest by the application. Use operating-system disk encryption and owner-only filesystem access when needed.

## Operational expectations

Bind to loopback. Do not expose the server through a public reverse proxy without a separate access-control design. Keep the data directory private and outside synchronized public folders. Install packages and model weights from sources you trust. A dependency inventory records what is installed; an offline audit cannot establish that no published vulnerabilities exist. Optional Ollama and Chromium capabilities are tested separately, and missing dependencies are reported as unavailable or skipped.

The automated suite covers the supported mission flow, signed lease boundaries, audit/evidence tampering, source and path validation, recovery, cancellation, and snapshot corruption. It is evidence about those tested cases, not a claim that every attack or deployment configuration is safe.
