# DANI-DIN × HILA V101 --- CODEX MASTER BUILD DIRECTIVE

## Mission

Build a production-grade, local-first Personal Sovereign AI Operating
System owned by Michael Shmidt / Studio Shmidt. This is an
implementation assignment, not brainstorming. Inspect the supplied V100
baseline first, preserve verified behavior, modularize it, implement
missing systems, run real tests, repair failures, and continue through
all safe phases without repeatedly asking the user to re-prompt.

DANI-DIN is not one AI model. It is the orchestration, identity, memory,
policy, evidence, routing, recovery, scheduling, agent/detective and UX
layer above replaceable models and tools. HILA is the continuity/control
layer: canonical state, synchronization, commitments, receipts, routing,
human gates and recovery.

Core policy: LOCAL-FIRST → FREE-FIRST → PROVIDER-AGNOSTIC →
EVIDENCE-FIRST → NEVER AUTO-PAY.

## Non-negotiable engineering contract

-   ZERO_SPEND defaults to ON. Monthly paid-inference budget defaults to
    0.00.
-   Never start trials, buy credits, upgrade subscriptions, or submit
    payment automatically.
-   Commercial providers are optional BYOK adapters. Never bypass
    authentication, quotas, subscriptions, licensing or rate limits.
-   Desktop Commander is OPTIONAL only and must never be required for
    boot, scheduling, recovery, models, browser, files, tests or UI.
-   No fake SUCCESS, fake receipts, fake verifier passes or hardcoded
    PASS results.
-   DONE requires executable acceptance checks, evidence and a
    machine-generated receipt.
-   Secrets are never committed or logged.
-   Network calls are policy-controlled and auditable.
-   Browser automation uses an isolated profile and never
    closes/rearranges the user's pinned personal Chrome tabs.
-   "Worms" means benign local self-healing micro-workers only; no
    propagation, stealth persistence, credential theft or evasion.
-   Security testing is defensive/authorized or confined to an isolated
    Training Room.
-   Every replaceable dependency sits behind an adapter/protocol.

## User experience

Create a polished Hebrew-first RTL local application: DANI-DIN × HILA
--- PERSONAL SOVEREIGN AI OS. The ordinary user must not need to
understand APIs, tokens, JSON, ports or terminal commands.

Home screen: conversation, current mission, active detectives, human
gates, commitments, health, local/cloud status, selected router/model,
cost today/month/hard ceiling, evidence/receipt status.

Rooms: Master, Detectives, Hawk/Browser, Memory, Missions, Research Lab,
Council, Studio Shmidt, Ramzor Bulance, PlayRoom, Photography, Security,
Evidence & Receipts, Settings/Providers/Models.

## Universal Model Exchange

Create a provider-neutral ModelProvider interface with discover_models,
healthcheck, capabilities, estimate_cost, generate, stream, cancel,
usage accounting and normalized errors.

Implement working adapters where credentials/endpoints are available and
clean UNCONFIGURED adapters otherwise.

Local adapters: - Ollama - LM Studio / generic OpenAI-compatible local
endpoint - llama.cpp-compatible endpoint where practical

Optional cloud/BYOK adapters: - OpenAI - Anthropic - Google Gemini -
xAI/Grok - DeepSeek - Alibaba/Qwen - Moonshot/Kimi - Zhipu/GLM -
MiniMax - Mistral - OpenRouter - Hugging Face inference providers -
generic OpenAI-compatible provider

Do not hardcode imaginary model IDs. Discover current models when APIs
permit; otherwise keep model definitions data-driven. The UI must
survive provider/model renames.

## Routing

Policies: LOCAL_ONLY, FREE_ONLY, ZERO_SPEND_AUTO, QUALITY_FIRST,
SPEED_FIRST, PRIVACY_FIRST, CODING, RESEARCH, VISION, LONG_CONTEXT,
MANUAL, COUNCIL.

ZERO_SPEND_AUTO may use local inference and explicitly configured
legitimate free quotas, but must never silently route to paid inference.

Paid inference is disabled by default. It requires explicit
configuration, credentials and budget \> 0. Estimate cost before a call
when possible, record actual usage, and block calls that could exceed a
hard ceiling.

## Model Council

Build heterogeneous multi-model Council roles: Planner, Researcher,
Coder, Critic, Verifier, Judge. Verdicts: ADOPT, IMPROVE, OUTBUILD,
WATCH, REJECT. Store concise decisions/evidence, not hidden
chain-of-thought.

## Token and cost ledger

Track provider, model, input/output/cached tokens when available,
latency, estimated/reported cost, project, mission and timestamp.
Provide daily/monthly/model/provider summaries, cache savings estimate,
per-mission limits and a hard monthly ceiling. Never label paid
commercial tokens as free. Local inference may show monetary inference
cost 0 plus compute time.

## Real detective/agent framework

Entities: Project, Mission, Detective, Parent/Child Detective, Worker,
Capability Lease, Permission, Tool, Human Gate, Finding, Signal,
Receipt, Truth Claim, Commitment, Schedule.

Implement parent-child delegation, lease expiry/renewal, permission
enforcement at tool invocation, cancellation, timeout, retry/backoff,
idempotency, durable priority queue, dependencies, checkpoints,
resumability, crash recovery, dead-letter state, heartbeat, watchdog and
concurrency limits.

Capability lease is not permission: both must validate when required.

## Scheduler

Persistent one-shot, interval, daily/weekly, cron-like and condition
schedules. Persist next-run state, missed-run policy, pause/resume and
restart reconciliation. Never claim magical "always active": implement
recoverable runtime + scheduler + checkpoints + restart recovery.

## Recovery

On boot detect unclean shutdown, check DB integrity, verify audit chain,
recover stale RUNNING jobs, requeue safe resumable work, preserve
checkpoints, reconcile schedules and emit a recovery receipt. Support
backup before migrations, snapshots, restore, rollback and versioned
migrations.

## Event bus and state machines

Durable event bus with topic, payload, correlation ID, causation ID,
sequence, status, timestamps and retry/dead-letter semantics. Explicit
legal transitions for missions, jobs, approvals, leases, provider health
and commitments. Reject illegal transitions.

## Memory / knowledge

Do not call a JSON keyword search "RAG". Layer memory as: relational
canonical state; append-only audit/evidence; knowledge documents/chunks;
lexical retrieval; optional semantic/vector adapter; project memory;
episodic history; STATED/OBSERVED/HYPOTHESIS provenance; lessons;
commitments. Vector storage is replaceable and never the sole source of
truth. Preserve provenance for every retrieved item.

## Hawk browser agent

Do not build a browser engine from scratch. Use a maintained automation
adapter such as Playwright when installed. Use isolated automation
profile/window, downloads directory, domain policy, redirect
revalidation, screenshots/evidence, cancellation/timeouts and Human
Gates for login/2FA/CAPTCHA/payment/identity. Browser absence must not
stop core boot.

## Network security

Implement URL/scheme/hostname policy, DNS checks,
private/link-local/loopback protection for remote research, redirect
revalidation, timeouts, response-size/content-type limits, allowlists
and audit. Local model endpoints use a distinct LOCAL_PROVIDER policy
that may explicitly allow localhost.

## Permissions and Human Gates

Deny by default. Principals include master, hila, dani-din,
detective:`<id>`{=html}, worker:`<id>`{=html}. Permissions include
capability, resource, scope, expiry, effect and reason. Central Human
Gates: payment/trial, passwords, 2FA, CAPTCHA, identity/selfie,
uncertain destructive deletion, high-impact security action, optional
publication approval. After approval, resume the blocked workflow
automatically.

## Truth Ledger / receipts

Truth Claim: claim, subject, acceptance checks, evidence refs, verifier,
result, timestamp. Receipts come from actual execution telemetry, not
prose. No DONE without evidence.

## Audit integrity

Append-only transactional hash chain: monotonic sequence, previous hash,
canonical payload, event hash, verifier. Concurrent writers must not
corrupt the chain. SHA-256 manifest proves integrity, not authorship;
never call an unsigned hash a digital signature.

## Secrets/security

Provide secrets abstraction, Windows OS-protected storage where
practical, environment/protected local config fallback, `.env.example`,
log redaction, dependency audit, lockfile, safe subprocess execution
without shell interpolation, CSRF/session protection for mutable UI
routes, localhost-only default, optional local PIN/authentication.

## Native local execution

Build native adapters for filesystem, constrained process execution,
Git, test runner, local HTTP, browser and model endpoints. Desktop
Commander may exist only as an optional adapter. Capability
registry/health UI must show unavailable components as
UNCONFIGURED/DOWN/OPTIONAL, never fake UP.

## HILA canonical state and commitments

Canonical project state includes current goal, phase, open queue,
blockers, human gates, commitments, last verified receipt, next safe
action and source-of-truth refs. Commitments persist owner/project/due
time/state/evidence/reminder policy. Startup and scheduler detect
overdue commitments and take/propose the next safe action rather than
forgetting.

## Training Room

Isolated simulation for routing, permissions, browser plans, defensive
red-team tests, failure injection and recovery scenarios. No real
external destructive actions.

## UI/API

Recommended: typed Python backend + local REST/WebSocket API + modern
TypeScript frontend, Hebrew RTL first, English supported. Features:
streaming chat, mission timeline, detective visualization,
model/provider/router picker, usage/cost dashboard, Human Gate inbox,
evidence viewer, health, scheduler, memory/search. Version API schemas.
Bind localhost by default.

## Data model

Use migrations, foreign keys, indexes and constraints. At minimum:
projects, missions, jobs, job_dependencies, checkpoints, workers,
detectives, leases, permissions, human_gates, events, audit_events,
receipts, truth_claims, providers, models, model_health, usage_ledger,
budgets, schedules, commitments, knowledge_docs, knowledge_chunks,
memories, lessons, findings, signals, council_sessions, council_votes,
capability_registry, browser_sessions, snapshots, migrations.

## Test framework --- minimum 30 executable scenarios

1 fresh install 2 restart recovery 3 stale job recovery 4 scheduler
persistence 5 invalid state transition rejected 6 expired lease rejected
7 missing permission rejected 8 ZERO_SPEND blocks paid provider 9 budget
ceiling blocks request 10 provider failover 11 local model unavailable
12 Council partial-provider failure 13 event ordering 14 audit verify 15
audit tamper detected 16 snapshot/restore 17 migration backup 18
SSRF/private target blocked 19 redirect policy 20 browser
unavailable/core boots 21 Desktop Commander absent/core boots 22 Human
Gate block/resume 23 idempotent retry 24 overdue commitment detection 25
knowledge provenance 26 secret redaction 27 concurrent audit writes 28
API mutation security 29 graceful shutdown 30 end-to-end mission →
detectives → result → receipt → verified truth claim

Every PASS must execute real code.

## Repository structure/deliverables

Create professional modular repository, not one giant production file:
README.md AGENTS.md ARCHITECTURE.md SECURITY.md PRIVACY.md
MODEL_PROVIDERS.md COST_ROUTER.md RECOVERY.md TESTING.md
MIGRATION_V100_TO_V101.md CHANGELOG.md .env.example backend/ frontend/
tests/ scripts/ migrations/ docs/ artifacts/

AGENTS.md must preserve ZERO_SPEND, evidence-first DONE, adapter
boundaries, tests and no-Desktop-Commander-dependency for future Codex
sessions.

## Implementation order

A audit V100 + in-repo migration plan B modular core + migrations C
event bus/state machines/permissions/leases D
scheduler/recovery/commitments E Universal Model Exchange F token/cost
ledger/budgets/router G detectives + Council H
memory/knowledge/provenance I Hawk browser adapter J UI/API K security
hardening L automated tests M Windows bootstrap/package N final E2E +
receipts + manifest + release report

Do not stop after planning. Continue through safe phases. If a true
credential/Human Gate is needed, finish everything around it, mark only
that optional adapter UNCONFIGURED, and continue.

## Definition of Done

V101 is DONE only when clean install works; core runs without Desktop
Commander and without cloud AI; local-provider path is implemented;
listed provider families have adapter support; ZERO_SPEND is
test-proven; scheduler/recovery survive restart; permissions+leases
enforce; Council works; provenance is preserved; browser is optional;
Hebrew RTL UI works; cost ledger works; audit tamper is detected; all 30
scenarios execute; final E2E creates actual receipt + verified truth
claim; docs and SHA-256 release manifest exist; no critical test is a
hardcoded PASS.

## Final Codex report

Return: 1 what was built 2 architecture summary 3 files created/changed
4 exact commands executed 5 test results/pass-fail counts 6 optional
UNCONFIGURED adapters 7 Human Gates 8 security findings 9 migration
result 10 release artifact path + SHA-256

If something fails, report FAILED and continue repairing where possible.
Never convert failure into prose-only success.

## START NOW

Read this directive and V100 completely. Audit the baseline, create the
migration plan inside the repository, then immediately implement V101.
Do not reduce the vision merely to make the task easier. Do not fake
unavailable integrations. Build the strongest legal, testable,
local-first implementation the environment permits.
