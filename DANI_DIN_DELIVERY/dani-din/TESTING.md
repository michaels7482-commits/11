# Verification and release evidence — V101

No verification result is inferred from a feature label or mocked success. The regression suite and V101 acceptance scenarios execute the shipped code. Controlled provider transports and test fakes cover protocol/error contracts; they do not prove remote accounts, installed model weights or model quality. Optional missing Chromium or other capabilities are reported as skipped/unavailable.

Run from the project with its venv active:

```sh
python -m unittest discover -s tests -v
python scripts/verify_release.py --audit-report artifacts/dependency_audit.json
```

The acceptance suite covers the directive's 30 scenarios: fresh install; restart/stale-job recovery; scheduler persistence; illegal transitions; expired leases; missing permission; ZERO_SPEND and budget ceiling; provider failover/unavailability; partial council failure; event ordering; audit verification/tampering; snapshot/restore; migration backup; SSRF/redirect policy; optional browser/DC absence; Human Gate block/resume; idempotency; overdue commitments; provenance; redaction; concurrent audit writers; API mutation security; graceful shutdown; and mission→detectives→receipt→verified truth claim. Actual test names, execution/skip counts and failed assertions are in the generated output, not a hardcoded "30 passes" list.

The release verifier checks Python syntax, actual unittest output, a live local HTTP/UI/native-tool smoke, dependency consistency and lock versions, isolated init/demo/lab/integrity, SBOM generation and source/report hashes. Its temporary data and workspace do not replace production data. Read the verifier help for any release-specific report flags; the exact executed commands are captured with exit codes in the release report.

Separate inventory and advisory checks:

```sh
python scripts/dependency_inventory.py
python scripts/audit_dependencies.py --allow-network
```

Use `--use-system-proxy` only for an operator-configured proxy. The online audit queries published PyPI advisories for locked versions. Unknown/network-error entries keep the audit incomplete. `COMPLETE_NO_KNOWN_ADVISORIES` is a timestamped result for that advisory source, not proof of absence of all vulnerabilities. Inventory and CycloneDX SBOM list components; neither is a CVE audit.

Release evidence lives under `artifacts/`: [V101 release report](artifacts/v101/release_report.json), [30-scenario acceptance results](artifacts/acceptance_v101.json), actual test transcripts, migration/receipt/integrity observations, dependency audit/inventory, SBOM and checksums. [BUILD_REPORT_V101.md](BUILD_REPORT_V101.md) indexes the final recorded artifacts and commands. Older preserved baseline reports are historical and must not be labeled V101 results.

The CI workflow configures Python 3.12 on Linux, macOS and Windows with pinned dependencies. It uploads actual outputs and optional-capability skips. A workflow file is not evidence those remote jobs already executed. User-service generation checks serialize/review files only; no service installation is claimed by that check. Live paid-cloud inference, semantic model weights and headed desktop behavior require separate owner-environment verification and credentials.
