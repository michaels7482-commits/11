# SOS — Security / Recovery Playbook

## Purpose
למנוע מצב שבו חסם תשתיתי, artifact פגום או provider failure גורמים לשינוי מוצר, false PASS או אובדן provenance.

## Recovery hierarchy
1. Reuse exact verified artifact/checkpoint if identity + authority + lineage + completeness + consistency pass.
2. Re-materialize from canonical Git objects when durable checkpoint invalidates.
3. Re-run minimum affected stage only.
4. Change provider only for infrastructure/provider failure, never to hide code/toolchain failure.
5. Product/runtime change only after executed failure proves root cause there.

## Security gates
- No release signing secrets on candidate/failover workers.
- No public-repo workaround.
- No card/PAYG/paid trial.
- No archive path traversal, symlink escape or absolute-path extraction.
- No credential/token inclusion in handoff packages.
- Exact SHA + root tree + clean worktree before build.
- Independent retrieval verification before P4 promotion.
- Same APK hash chain across P4 → P5 → P6.

## Healing department
Self-heal may repair only:
- missing toolchain components,
- environment variables that can be safely derived,
- stale controller checkout,
- corrupted caches,
- incomplete artifact transport,
- provider-specific packaging,
- recoverable CI/controller configuration.

Self-heal must NOT:
- alter frozen product RC,
- weaken permissions/safety gates,
- replace canonical APK/AAB with legacy artifacts,
- spoof architecture/device identity,
- fabricate carrier/SMS acceptance,
- convert UNKNOWN into PASS.

## Evidence preservation
On executed failure preserve:
- exact source SHA/tree,
- environment/provider/architecture,
- command/step,
- nonempty logs,
- exit code,
- partial text/JSON diagnostic evidence only when artifacts are not verified,
- classification: PRODUCT/CODE, TOOLCHAIN, PROVIDER/INFRASTRUCTURE, SECURITY, UNKNOWN.

UNKNOWN fails closed and becomes a root-cause task.
