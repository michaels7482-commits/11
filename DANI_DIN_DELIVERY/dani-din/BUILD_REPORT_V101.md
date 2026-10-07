# DANI-DIN × HILA V101 — build evidence

Release identity: `101.0.6`. Source of truth: [V101 directive](docs/build_inputs/CODEX_MASTER_BUILD_DIRECTIVE_V101.md). Baseline provenance and pre-upgrade requirements: [MIGRATION_V100_TO_V101.md](MIGRATION_V100_TO_V101.md). Architecture and implementation indexes: [ARCHITECTURE.md](ARCHITECTURE.md), [backend](backend/README.md), [frontend](frontend/README.md).

Built systems include versioned migrations, DANI-DIN detective orchestration, HILA canonical state/commitments, persistent scheduling/recovery, independent permissions/leases, Human Gates, Universal Model Exchange, ZERO_SPEND/cost reservations, six-role council, provenance-preserving knowledge, native tools, secret abstraction, receipts/truth verification and desktop handoff. Existing static browser, offline research, audit, snapshots, workspace commander and optional MCP behavior are retained.

Verification results must be read from the final machine-generated [V101 release report](artifacts/v101/release_report.json), [acceptance results](artifacts/acceptance_v101.json) and their actual transcripts. Counts and conclusions below are finalized after the last rerun; no external integration result is inferred from a protocol test. The release packager requires a PASS report whose release identity matches `101.0.6`; historical V100 PASS reports cannot authorize V101 packaging.

Reproducible commands, to distinguish them from recorded executed-command evidence:

```sh
python -m unittest discover -s tests -v
python scripts/verify_release.py --audit-report artifacts/dependency_audit.json
python scripts/package_release.py --report artifacts/v101/release_report.json --version 101.0.6
```

The final report records exact invoked commands, exit codes, counts, skips and output paths. Release downloads use `DANI_DIN_HILA_V101_101.0.6.zip`, `DANI_DIN_HILA_V101_START_HERE.py` and `DANI_DIN_HILA_V101_DOWNLOADS.sha256` unless explicit artifact-name flags select other filenames. SHA-256 checksums establish content integrity relative to the manifest, not a digital signature.

Optional external status: cloud catalog families are UNCONFIGURED without keys/enablement, no paid account or quota bypass was used, local model weights and live semantic inference are not bundled, and browser automation requires an optional installed Chromium. Controlled protocol tests are not live vendor connection tests. Desktop Commander remains optional; native runtime concurrency is one.

Human Gates preserve owner control over supported native/file/process changes and sensitive workflow decisions. No automatic payment/trial/publication, private browser-tab control or broad authenticated-site automation is claimed. [SECURITY.md](SECURITY.md), [PRIVACY.md](PRIVACY.md) and [RECOVERY.md](RECOVERY.md) describe remaining trust/rollback limits. Final execution/count/migration/artifact observations are appended after release verification.

## Final executed evidence

The final local release run passed: **251 tests executed, 248 passed, 3 optional production browser tests skipped**. All **30/30 acceptance scenarios executed and passed**, and are included in the test count. The fresh installation, live HTTP/native subprocess, real Chromium RTL UI and end-to-end receipt checks also passed. A local E2E mission ran 3 scout jobs, produced 3 signal assessments and 4 detective records, a VERIFIED execution receipt, a currently verified truth claim and a fulfilled HILA commitment. Its document is explicitly a local acceptance fixture, not a live scientific source.

Exact final commands executed in `/workspace/dani-din`:

```sh
.venv/bin/python scripts/audit_dependencies.py --allow-network --use-system-proxy
.venv/bin/python scripts/verify_release.py --output-dir artifacts/v101 --audit-report artifacts/dependency_audit.json --wheelhouse /workspace/dani-wheelhouse --verify-ui --allow-test-no-sandbox
.venv/bin/python scripts/package_release.py --report artifacts/v101/release_report.json --output-dir /workspace
```

The release report records the actual child commands, exit codes, durations, transcripts and verified source hashes. The 21 pinned Python dependencies were checked against published PyPI advisory records: 0 unknown responses and 0 known advisories at check time. This does not prove absence of undisclosed defects.

Architecture: typed Python/FastAPI backend; local RTL JavaScript/CSS frontend with no CDN; SQLite WAL canonical state and migrations; independent permission/lease enforcement; durable worker/scheduler/HILA; interchangeable provider protocols; integer-micro-USD ledger; lexical/optional semantic knowledge; isolated maintained browser adapter; immutable audit/evidence/receipts. The native worker concurrency limit is 1.

Files added/changed include `danidin/{migrations,continuity,truth,governance,orchestration,hila,scheduler,exchange,ledger,council_exchange,knowledge,native,secrets,ui_bootstrap,v101_api}.py`, backend integration, the frontend, 30 acceptance scenarios and additional regression suites, desktop/bootstrap/package scripts, all required root documentation, dependency lock/SBOM and artifacts.

Optional connections remain UNCONFIGURED without credentials/model definitions: OpenAI, Anthropic, Gemini, xAI, DeepSeek, Alibaba/Qwen, Moonshot/Kimi, Zhipu/GLM, MiniMax, Mistral, OpenRouter, Hugging Face and generic cloud. Local Ollama/LM Studio/llama.cpp adapters are implemented but no model weights or live inference server are bundled or certified here. Semantic embeddings require a real local embedding model. Vision routing currently selects model metadata; image input/generation is not implemented. Studio/Ramzor/PlayRoom/Photography persist project work but their dedicated production tools are explicitly unconfigured.

Human Gates cover supported exact native writes/commands, sensitive workflows and optional publication. No real external sensitive action required owner approval during this build; none was executed. Native command execution uses owner OS authority and is not an OS sandbox. Windows DPAPI is implemented but was not tested on Windows. UI verification used an isolated root-container Chromium with its sandbox explicitly disabled **only for that UI test**; production Netz retains sandboxed, script-disabled static-document mode. It does not automate authenticated personal browsing.

Security review fixes included receipt-fingerprint tamper detection, evidence-required VERIFIED receipts, per-job execution and scout-signal verification, default-deny independent permissions, cancellation/heartbeat races, secret redaction, bounded streaming context and disconnect cleanup, snapshot DENY preservation and restoration of ZERO_SPEND/0 ceiling/cloud disablement. External provider billing cannot be undone by snapshot restore and must be reconciled before paid use is explicitly enabled again. Unknown paid usage retains conservative accounting; a false free-quota assertion cannot guarantee an external provider will not bill.

Migration: uploaded ZIP contained no V100 source. The tested constructed 1.0 baseline was preserved separately before V101. Real schema-1-to-101 migration/backup/restore checks passed; historical audit format and original positional tables remain compatible. A new V101 truth claim requires new executed V101 job receipts. No unseen owner machine was migrated.

Release artifacts: `/workspace/DANI_DIN_HILA_V101_101.0.6.zip`, `/workspace/DANI_DIN_HILA_V101_START_HERE.py`, `/workspace/DANI_DIN_HILA_V101_DOWNLOADS.sha256`. Actual SHA-256 values are in the download manifest. Integrity hashes are not digital signatures. In Windows, install Python 3.12+ if absent, extract the ZIP and double-click `start.cmd`; the first click installs free Python dependencies if needed. Model weights and Chromium are optional separate downloads.
