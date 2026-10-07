# Independent V101 candidate review

Reviewed candidate: `/workspace/v101-engine`, against all reference paragraphs 1–440 and the current Dani-Din-only user objective. Read-only review of runtime/API/UI, manager compatibility, all new core/enterprise/safety modules, project asset gates, isolated browser/MCP adapters, and release scripts. No broad test suite, remote device action, external AI call, payment, or application-source edit was performed. Small disposable local probes used `/workspace/v101-venv/bin/python`.

This review records the state observed before root fixes. Concurrent subsequent changes may supersede these findings; final release verification must use the final source hashes and rerun the corresponding regressions.

## Major findings requiring source fixes

### R1 — A single local check can enable global DONE while mandatory targets are pending

- Location: `danidin/marathon.py:22`, `danidin/marathon.py:63`, `danidin/stability_os.py:129`, `danidin/static/company.js:20`.
- Cause: runtime initializes an empty coverage registry and does not register mandatory Windows/S22/council/browser/storage surfaces. The global gate only considers whatever arbitrary surfaces callers registered.
- Reproduced input: create fresh Engine; create one intact `LOCAL_CHECK` evidence; register `CoverageSurface('local-core', PASS, (evidence_id,))`.
- Observed output: `marathon.status()['global_done_allowed'] == True` while `external_targets == {'windows': 'TARGET_PENDING', 's22': 'TARGET_PENDING', 'external_ai': 'UNCONFIGURED'}`. Company UI converts True to overall `אומת`.
- Fix: explicitly seed all mandatory/applicable surfaces with pending next actions and require the registered set to cover the declared acceptance scope. Alternatively expose a clearly named source-only completion field and preserve a separate global deployment gate that includes mandatory targets. A local arbitrary byte artifact must not be allowed to certify target installation.
- Regression: register passing local core evidence on a fresh runtime; assert overall completion remains false and UI names the pending targets. Include source-only PASS vs global DONE distinction.

### R2 — Durable supersession registry is not enforced by normal engine execution

- Location: `danidin/enterprise.py:149`, `danidin/engine.py:377`, `danidin/engine.py:390`, `danidin/supersession.py:115`.
- Cause: preflight checks `sources.allowed`, but no source/task authority registry check occurs at dispatch, queue claim, or source fetch. Merely constructing `MarathonRuntime.authority` does not enforce it.
- Reproduced input: create an allowed `fixture://stale.txt` source; store `AuthorityItem(source['id'], TOMBSTONED, 1)`; call `enterprise.dispatch` referencing that source; execute normal `run_once`.
- Observed output: mission `DONE`, one `mission_findings` result; registry still says `TOMBSTONED`.
- Fix: enforce registered source/root authority at intake/dispatch and immediately before fetch/action. Handle preexisting unregistered source migration deliberately without breaking old tests; new source registration can create its authoritative ACTIVE record. Tombstoning after queueing must block execution. Project adapters and browser/native source paths must share this guard where applicable.
- Regression: tombstone before dispatch; tombstone after queueing but before claim; stale prompt/root selections; ACTIVE compatible source succeeds. Assert no fetch and no DONE for blocked source.

### R3 — Re-registering tombstoned image bytes restores canonical authority

- Location: `danidin/project_adapters.py:67`, `danidin/project_adapters.py:93`, `danidin/project_adapters.py:154`.
- Cause: tombstones attach only to generated asset IDs. Registration always creates a new ACTIVE record without consulting tombstoned hashes or source identities. Gate ignores tombstoned records when checking currently active assets.
- Reproduced input: bind Ramzor project to intact original-photo evidence with `origin='owner_original'`, matching SHA and source identity; register canonical background A; tombstone A; register identical bytes/SHA/source identity again as B.
- Observed output: B `ACTIVE`; gate `asset_gate='PASS'`; A merely appears in `superseded_assets`.
- Fix: persist rejection by content hash/source identity and consult it on registration and selection, including renamed paths/new IDs. Do not silently restore a rejected image through a new authority key. Apply cross-project scope according to the actual rejection contract and retain original evidence.
- Regression: same-path, renamed-path, copied-file, and second-ID resurrection all fail; genuinely distinct approved original still passes.

### R4 — Intake export may hash an inconsistent snapshot and omit concurrent work

- Location: `danidin/task_intake.py:457`, `danidin/task_intake.py:469`.
- Cause: export lacks a single read transaction and calls `snapshot()` on a separate connection after enumerating proposals. Summary, proposal list, mission references, and source hashes need not describe one database state.
- Reproduced input: one existing proposal; during first `_detail` result, inject a normal second `ingest`; call owner-authenticated `export_snapshot`.
- Observed output: `summary.proposal_count == 2`, `len(proposals) == 1`, `summary.source_event_count == 2`. Export SHA hashes that inconsistent result.
- Fix: one coherent database read transaction; compute all collections and summary on the same connection/snapshot. Allow snapshot helper to use the provided connection.
- Regression: concurrent ingress during export returns either complete old snapshot or complete new snapshot, never inconsistent counts or missing referenced work; replay export hash is stable without changes.

## Reproducible functional and verification defects

### R5 — Accepted intake and work titles exceed execution title limit

- Location: `danidin/task_intake.py:215`, `danidin/task_intake.py:255`, `danidin/enterprise.py:192`, `danidin/company_api.py:13`, `danidin/static/index.html:36`.
- Cause: intake builds 240-character proposal title, Work API/form accept 300 characters, while enterprise dispatch accepts only 200. Intake also permits newline/control characters that enterprise title validator rejects.
- Reproduced input: `ingest('תוסיף ' + 'א' * 210, 'test', 'long-title')`, followed by authenticated owner dispatch with an allowed local fixture source.
- Observed output: eligible proposal title length 216; dispatch raises `ValueError: Title must be nonempty bounded text without control characters`.
- Fix: share one title limit; derive a single-line bounded title from full recorded input without deleting its safe full text; align API and HTML validation with the backend. Avoid using raw multiline chat text as a strict execution title.
- Regression: long/multiline instructions ingest and dispatch correctly; full source observation survives; direct work form and API have consistent limit behavior.

### R6 — Intake replication/UI never report linked mission completion

- Location: `danidin/task_intake.py:136`, `danidin/task_intake.py:266`, `danidin/task_intake.py:286`, `danidin/static/company.js:37`, `danidin/static/v101.js:6`.
- Cause: proposal lifecycle only contains PROPOSED/QUEUED; terminal missions change `mission_status` in read-time detail but emit no new intake outbox event. UI prioritizes `p.status`, ignoring `p.mission_status`; QUEUED/PROPOSED also lack Hebrew labels.
- Reproduced input: owner-dispatch local intake proposal; register connector, pull+ACK its queued event; complete normal mission; pull connector again.
- Observed output: proposal `status='QUEUED'`, `mission_status='DONE'`, zero new replication events. UI continues showing raw English `QUEUED`.
- Fix: prefer linked mission status for the displayed execution lifecycle and add Hebrew labels. Either persist/reconcile mission-state events into the outbox with idempotency, or explicitly limit this outbox to source-observation intake and provide a distinct durable mission-update replication contract. Do not describe observation-only replication as full task synchronization.
- Regression: downstream reader acknowledged QUEUED receives eventual DONE/FAILED/CANCELLED transition exactly once semantically across restart/replay; UI shows final mission result while preserving original proposal identity.

### R7 — Actual UI verification waits for nonexistent CSS classes

- Location: `scripts/verify_ui.py:76`, `scripts/verify_ui.py:79`, `scripts/verify_ui.py:82`; actual renderer `danidin/static/app.js:22`.
- Cause: verifier looks for `.item`, but shared `card()` creates `.list-item`.
- Failure: department, loop, and intake cardinality waits remain zero despite successfully rendered cards; bounded verifier times out.
- Fix: use `.list-item` or stable dedicated test selectors. Add meaningful assertion for department responsibility and finished mission status, not just card count.
- Regression: run the corrected disposable Chromium UI verifier. Root owns this broader integrated check; it was not run during independent review.

### R8 — Department responsibilities disappear from the new UI

- Location: `danidin/enterprise.py:144`, `danidin/static/company.js:27`.
- Cause: API returns `responsibility_he`; renderer reads `description`.
- Failure: each department card loses its task/authority explanation, including finance/payment and legal/approval limits.
- Fix: use `responsibility_he` explicitly as the primary body field.
- Regression: assert a known department responsibility is visible through the actual API/rendered UI.

## Release and human-message consistency

### R9 — Current public metadata still advertises Hila and an old release/launcher

- Location: `danidin/api.py:234` FastAPI title `Dani Din × Hila`; `danidin/api.py:292` ready endpoint application `dani-din-hila`; `README.md:3` release `101.0.6`; `README.md:204` old `DANI_DIN_HILA_V101_START_HERE.py`; `ARCHITECTURE.md:1` current dual-manager architecture.
- Fix: update current public metadata/docs to Dani-Din and 101.0.7/new launcher name. Retain explicit historical documents and internal compatibility aliases where needed; distinguish historical snapshots from current guidance.
- Regression: API readiness/current application title and current guides use canonical manager/version; hila import/state compatibility tests still pass.

### R10 — Hebrew response helper does not enforce its advertised contract

- Location: `danidin/user_response.py:16`, `danidin/user_response.py:36`, public errors in `danidin/api.py:247`.
- Cause: unknown state, achieved/blocker strings, and structurally valid model text are inserted verbatim. Public manager responses can contain Hila, raw English exception names, technical terms, or false completion wording. Tests use well-formed Hebrew and do not exercise contamination.
- Fix: define which structured fields are trusted/localized, translate internal error/status codes, preserve clearly identified user quotations separately, and validate/filter canonical manager output. Do not claim arbitrary model/user strings passed a Hebrew/no-jargon/truth gate merely because rendering succeeded. Strengthen the system instruction and test final public output, not just helper templates.
- Regression: feed internal `GLOBAL_DONE_BLOCKED`/QUEUE codes and raw legacy-manager strings; rendered system status remains understandable Hebrew and factual. Valid model prose should still be labeled model output with its independent execution/evidence limits.

### R11 — Packager verifies known files but includes newly added unverified code

- Location: `scripts/package_release.py:94`, `scripts/package_release.py:101`; verification collection `scripts/verify_release.py:118`.
- Static cause: every file listed in `verified_source_sha256` is checked, but the current set is not compared with the verified set. Files added after the report can enter the ZIP without any checked digest or tests. Script/report documentation may also drift outside the selected suffixes.
- Failure input: obtain a valid source report, then add a new `.py` or `.js` file; packager iterates the new file into archive because only preexisting manifest entries were compared.
- Fix: check exact source inventory equality and hash all packaged executable/config/setup files; reject added/removed source after verification. Keep expected generated report artifacts separated and explicitly enumerated. Freeze source before final full verifier.
- Regression: post-verification add/remove/change source all reject; allowed report generation alone does not reject. This was a static review finding, not a mutation of the actual candidate.

## Requirements gaps that must not be mislabeled as completed behavior

- `marathon.py:77`: manager loop observes ready missions and gates; it does not assign 3–6 prioritized deltas. Learning loop observes lesson count; it does not convert 1–3 outcomes into implemented guards/tests. These receipts honestly say local maintenance observation, so this is a scope gap, not fabricated execution in this implementation.
- `device_fleet.py:30`: identities are explicitly CALLER_DECLARED and `hardware_observed=False`. This is a declaration gate, not trusted live Windows/S22 identity proof. Wrong role/blank fingerprint validation is useful but cannot satisfy the real-device target gate alone.
- `external_ai.py:174`: required artifacts can be verified, but no Shared Review result is required by `council_executed`; artifact integrity is not external AI authenticity or reviewed council decision. Its docstring correctly limits the claim to submitted artifacts.
- `security_company.py:104`: inventory supports manifest files and exported `.user.js` trees. It does not enumerate Tampermonkey scripts stored in actual browser extension databases; userscript `@grant`, `@connect`, and `@match` metadata are not parsed. All findings remain REVIEW, which is conservative; target browser-security inventory still requires complete actual device evidence.
- `external_ai.py:52` and `external_ai.py:79` reject non-POSIX descriptor reads, and BrowserInventory depends on them. Secure Windows inventory/artifact review remains unsupported and must stay pending rather than using weaker unsafe fallbacks.
- Isolated Chromium deliberately supports static sanitized authorized source capture, not authenticated personal-profile/live-site browser control. Default optional MCP bridge is owner-configured/read-only and does not install Desktop Commander. These are honest capability limits, not source failures.
- Two human operators currently share the single authenticated owner boundary. Twelve named configured roles are not independently executing department AI models, public-company compliance, audited reporting, or proven corporate operation.

## Positive integration/trust-boundary observations

- `company_api.py:46` reuses existing authenticated owner and CSRF dependencies. Intake dispatch's trusted owner flag is supplied by this boundary, not request JSON.
- Role profiles explicitly grant no tool authority, adaptation uses expected-revision CAS, and enterprise multi-table work uses process/file locking plus deterministic mission idempotency.
- External artifact reads use bounded descriptor-relative `O_NOFOLLOW`, regular-file validation, byte hash recheck, and worker/task/root/path binding. They do not assert a named AI actually produced the bytes.
- Security findings remain conservative REVIEW; inventory does not disable extensions or delete scripts.
- Independent browser uses fresh engine-generated isolated profiles, sandbox on, JavaScript/network blocked, existing HTTPS SourceFetcher verification, scoped caller-lifetime delegation, repeated permission checks, and real DOM/PNG evidence receipts.
- MCP exposes a bounded read-only allowlist and explicitly reports that the trusted external server is not OS-sandboxed; command/mutation tools are not offered.
- Legacy `Hila = DaniDinManager` preserves existing state while runtime canonical manager is a single object. Removing compatibility aliases is unnecessary; public/current branding fixes are required.

## Source fingerprints recorded during review

These identify the review snapshot, not the final release. Later root changes must be separately verified.

| File | SHA-256 |
|---|---|
| danidin/marathon.py | f1ea4d3ff844df763f93035373899a1804d8511db7963ed7d3838ec9ddc6b225 |
| danidin/stability_os.py | 24652af27e9afda04aef04ba1059db081bcad5b416476b5965e28b2a94fca1d8 |
| danidin/supersession.py | d0b8c4f5500e2303e37958f2160e08967d68f871147e7e4694449546438bdb1a |
| danidin/project_adapters.py | 2023ff52a9a8cd6f7f27073dca029bcf868a297f152980ee4a04e2caaf199702 |
| danidin/enterprise.py | 17c269669bd16d2bf0d44a3eaf177d0d7b4f550b8be8fc7cfa96c4ebd4f8b326 |
| danidin/task_intake.py | 0044befdd500a0a3550da0f7a5e68848f87da598120296a7aca749fe7b654569 |
| danidin/user_response.py | 178de3cfa9cd9f460b724ee11770dff20d1a2056a17d755f89d2b1110e7c6bf3 |
| danidin/company_api.py | 0544121b13559fb0d239998a5da86e072156c6463edebbabacdc205f87e7ed57 |
| danidin/engine.py | ed42e909e9e0bf143cdd3e9e1f67fc10b0704df01355b2f2c644f544651b5f07 |
| danidin/api.py | d65a43b8197f2a2153fca4a5537af8ac1eb6188bc636071742ed97d240a4d296 |
| danidin/static/company.js | 2119f49d3383fac2176954b9b159bbf424c3d650a06c5fd5a80d2130960d8daa |
| scripts/package_release.py | 04001f5f32f03414581a3cab6f4ddfdd44ca60b679572f642608c51389ac4af3 |
| scripts/verify_release.py | 2857e52c488527dbbc0a3982bf6626c66832c2aa7cb33cd88b73d0e51a0c2907 |
| scripts/verify_ui.py | 6941fc5a66d7a9c5c728654b8710a2f2b3416f6944b6230f2cf82ea423e8da50 |

No claim of final readiness is made by this review. The reproduced major source findings above must be fixed; mandatory Windows/S22/storage/browser/external-AI proofs remain separately classified until genuinely executed.
