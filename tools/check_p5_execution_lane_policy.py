#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELF = ROOT / ".github/workflows/p5-self-hosted-same-apk.yml"
KVM = ROOT / ".github/workflows/sos-p5-kvm.yml"
HARNESS = ROOT / "ci/p5_emulator_from_p4.sh"
RECEIPT = ROOT / "ci/p5_receipt_contract_check.sh"
WINDOWS_RUNNER = ROOT / "tools/run_p5_from_p4_windows.ps1"
RUNNER_BOOTSTRAP = ROOT / "tools/setup_self_hosted_runner.ps1"
STARTER = ROOT / "tools/start_sos_ci.ps1"
VISUAL_FINALIZER = ROOT / "tools/finalize_p5_visual_review.py"
FINAL_PIPELINE = ROOT / "tools/complete_p5_final.ps1"
POST_P5_CONTINUATION = ROOT / "tools/continue_after_p5_final.ps1"
CONTROL_PLANE_CMD = ROOT / "SOS_WINDOWS_CONTROL_PLANE.cmd"
RECOVERY_ONE_CLICK = ROOT / "SOS_RECOVER_TO_P5_ONE_CLICK.cmd"
VIRTUALIZATION_REPAIR = ROOT / "tools/diagnose_and_repair_windows_virtualization.ps1"
WINDOWS_ACCEL_TEST = ROOT / "tools/test_windows_accel_gate.py"

CHECKOUT_PIN = "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803"
UPLOAD_PIN = "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02"
EMULATOR_PIN = "reactivecircus/android-emulator-runner@e89f39f1abbbd05b1113a29cf4db69e7540cae5a"
HEAVY_GROUP = "group: sos-p5-heavy-exact-apk"


def fail(message: str) -> None:
    raise SystemExit("P5 EXECUTION LANE POLICY FAIL: " + message)


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"{label}: missing {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        fail(f"{label}: forbidden {needle}")


def main() -> None:
    self_hosted = SELF.read_text(encoding="utf-8")
    kvm = KVM.read_text(encoding="utf-8")
    harness = HARNESS.read_text(encoding="utf-8")
    receipt = RECEIPT.read_text(encoding="utf-8")
    windows_runner = WINDOWS_RUNNER.read_text(encoding="utf-8")
    runner_bootstrap = RUNNER_BOOTSTRAP.read_text(encoding="utf-8")
    starter = STARTER.read_text(encoding="utf-8")
    visual_finalizer = VISUAL_FINALIZER.read_text(encoding="utf-8")
    final_pipeline = FINAL_PIPELINE.read_text(encoding="utf-8")
    post_p5_continuation = POST_P5_CONTINUATION.read_text(encoding="utf-8")
    control_plane_cmd = CONTROL_PLANE_CMD.read_text(encoding="utf-8")
    recovery_one_click = RECOVERY_ONE_CLICK.read_text(encoding="utf-8")
    virtualization_repair = VIRTUALIZATION_REPAIR.read_text(encoding="utf-8")
    windows_accel_test = WINDOWS_ACCEL_TEST.read_text(encoding="utf-8")

    # Both heavy P5 lanes remain manual-only and serialized. A fallback can be
    # dispatched only after ownership transfer; it can never auto-cancel an owner.
    for label, text in (("self-hosted", self_hosted), ("hosted KVM", kvm)):
        require(text, "workflow_dispatch:", f"{label} manual trigger")
        forbid(text, "  push:", f"{label} automatic push trigger")
        require(text, HEAVY_GROUP, f"{label} shared heavy-lane group")
        require(text, "cancel-in-progress: false", f"{label} no-auto-cancel")
        require(text, CHECKOUT_PIN, f"{label} checkout pin")
        require(text, UPLOAD_PIN, f"{label} upload pin")
        require(text, "if-no-files-found: error", f"{label} missing-evidence rejection")

    # Self-hosted execution is immutable to its workflow event SHA and cannot
    # silently move to a newer candidate head after dispatch.
    require(self_hosted, "ref: ${{ github.sha }}", "self-hosted immutable controller ref")
    require(self_hosted, "persist-credentials: false", "self-hosted credential isolation")
    require(self_hosted, "fetch-depth: 0", "self-hosted preloaded immutable refs")
    require(self_hosted, "Get-CimInstance Win32_Service", "self-hosted scoped runner service lookup")
    require(self_hosted, "IndexOf($runnerRootResolved", "self-hosted owning runner path binding")
    forbid(self_hosted, "Get-Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -like 'actions.runner.*' } | Select-Object -First 1", "self-hosted unscoped runner service selection")
    require(runner_bootstrap, "Get-CimInstance Win32_Process", "runner bootstrap scoped SOS ownership")
    require(runner_bootstrap, "StartsWith($resolvedDir", "runner bootstrap process path ownership")
    require(runner_bootstrap, "Get-CimInstance Win32_Service", "runner bootstrap service path ownership")
    forbid(runner_bootstrap, "--labels 'sos-ci'", "runner bootstrap custom label dependency")
    require(runner_bootstrap, "InstallAsService", "runner service persistence switch")
    require(runner_bootstrap, "StartupType Automatic", "runner service automatic startup")
    require(runner_bootstrap, "persistence READY", "runner persistence readiness proof")
    require(starter, "Ensure-UserRunnerAutostart", "runner starter non-admin persistence")
    require(starter, "SOSGitHubRunner", "runner starter HKCU Run registration")
    require(starter, "& $RunnerScript -InstallAsService", "runner starter admin service persistence")
    require(windows_runner, "git show-ref --verify --quiet", "Windows local-first P4 ref resolution")
    require(windows_runner, "no additional repository authentication required", "Windows no-auth P4 ref path")
    normalized_self_hosted = self_hosted.replace("\\", "/")
    require(normalized_self_hosted, "tools/run_p5_controller_preflight.ps1", "self-hosted controller preflight")
    require((ROOT / "tools/run_p5_controller_preflight.ps1").read_text(encoding="utf-8"), "check_p5_frozen_ui_contract.py", "controller frozen UI contract gate")
    require(self_hosted, "SOS_P5_RUN_STARTED_UTC", "self-hosted current-run timestamp")
    require(self_hosted, "P5_RECEIPT.json", "self-hosted receipt evidence lookup")
    require(self_hosted, "startedUtc", "self-hosted receipt start binding")
    require(self_hosted, "P5_VISUAL_REVIEW_LOCAL_PERSISTED", "self-hosted local visual sidecar persistence")
    require(self_hosted, "Expected exactly one current-run P5 evidence directory", "self-hosted stale-evidence rejection")

    # Hosted fallback is pinned to the verified Ubuntu image and exact prebuilt
    # P4 APK. It must not invoke Gradle/assemble or mutate product source.
    require(kvm, "runs-on: ubuntu-24.04", "KVM Ubuntu pin")
    require(kvm, EMULATOR_PIN, "KVM emulator runner pin")
    require(kvm, "api-level: 35", "KVM API35 acceptance")
    require(kvm, "target: google_apis_playstore", "KVM messaging-capable image")
    require(kvm, "ci/p5_input_contract_check.py", "KVM exact input contract")
    require(kvm, "c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734", "KVM exact APK hash")
    require(kvm, "ref: ${{ github.sha }}", "KVM immutable controller ref")
    require(kvm, "persist-credentials: false", "KVM credential isolation")
    forbid(kvm, "gradlew", "KVM product rebuild")
    forbid(kvm, "assemble", "KVM product assemble")

    # Runtime success and final P5 acceptance are intentionally distinct. The
    # emulator harness may validate runtime evidence, but only the default final
    # receipt contract may consume the hash-bound human visual-review sidecar.
    require(harness, 'p5_receipt_contract_check.sh" "$OUT/P5_RECEIPT.json" --runtime-only', "runtime-only receipt validation")
    require(harness, "P5_FROM_P4_RUNTIME_PASS_PENDING_VISUAL", "runtime pending-visual marker")
    forbid(harness, "P5_FROM_P4_PASS ", "false final PASS marker")
    require(receipt, "MODE=\"${2:-final}\"", "receipt final-by-default mode")
    require(receipt, "if mode == '--runtime-only':", "receipt runtime-only boundary")
    require(receipt, "P5_VISUAL_REVIEW.json", "final visual sidecar requirement")
    require(receipt, "visual evidence hash mismatch", "final visual hash binding")
    require(visual_finalizer, "--approve-after-visual-inspection", "visual finalizer explicit attestation")
    require(visual_finalizer, "visual evidence changed since template creation", "visual finalizer hash drift rejection")
    require(visual_finalizer, "explicit_visual_inspection_completed", "visual finalizer completion attestation")
    require(final_pipeline, "--approve-after-visual-inspection", "P5 final pipeline explicit visual boundary")
    require(final_pipeline, "p5_receipt_contract_check.sh", "P5 final pipeline canonical receipt contract")
    require(final_pipeline, "persist_p5_runtime_evidence.ps1", "P5 final pipeline durable persistence")
    require(final_pipeline, "P5_FINAL_PIPELINE_PASS=1", "P5 final pipeline terminal marker")
    require(post_p5_continuation, "complete_p5_final.ps1", "post-P5 continuation FINAL prerequisite")
    require(post_p5_continuation, "prepare_p6_physical_handoff.ps1", "post-P5 continuation P6 handoff")
    require(post_p5_continuation, "$runDir=Split-Path $EvidenceDir -Parent", "post-P5 continuation current-run handoff")
    require(post_p5_continuation, "P6 BLOCKED: exactly one physical Android device is required; API36 remains locked.", "post-P5 continuation exact-one-physical-device gate")
    require(post_p5_continuation, "run_api36_same_apk_windows.ps1", "post-P5 continuation API36 lane")
    require(post_p5_continuation, "SOS_POST_P5_CONTINUATION_READY=1", "post-P5 continuation terminal marker")
    require(visual_finalizer, 'review["criteria"] = {k: True for k in CRITERIA}', "visual finalizer canonical criteria closure")
    require(receipt, "startedUtc", "receipt current-run start binding")
    require(receipt, "p5ReceiptSha256", "visual review exact receipt binding")
    require(harness, "SOS_P5_RUN_STARTED_UTC", "harness current-run start propagation")
    require(windows_runner, "SOS_P5_RUN_STARTED_UTC", "Windows current-run start propagation")
    persist=(ROOT / "tools/persist_p5_runtime_evidence.ps1").read_text(encoding="utf-8")
    visual_template=(ROOT / "ci/p5_make_visual_review_template.py").read_text(encoding="utf-8")
    control_plane=(ROOT / "tools/ensure_sos_windows_control_plane.ps1").read_text(encoding="utf-8")
    serial_successor=(ROOT / "ci/p5_serial_successor_workflow.yml.template").read_text(encoding="utf-8")
    require(persist, "authoritative run-start identity", "durable evidence stale-run rejection")
    require(persist, "different run start", "durable evidence exact-run receipt rejection")
    require(persist, "p5ReceiptSha256", "durable evidence receipt-hash binding")
    require(visual_template, "p5ReceiptSha256", "visual review receipt-hash binding")
    require(control_plane, ".desktop-commander-device", "Remote Desktop persisted-device ownership")
    require(control_plane, "setup_self_hosted_runner.ps1", "SOS runner control-plane binding")
    require(control_plane, "StartupType Automatic", "SOS runner automatic service persistence")
    require(control_plane, "REMOTE_CONFIG_RECOVERED", "Remote Desktop invalid-config recovery")
    require(control_plane, "WatchSeconds -1", "Windows control-plane persistent watchdog")
    require(control_plane, "SOSWindowsControlPlane", "Windows control-plane singleton mutex")
    require(control_plane, "owned.Count -gt 1", "Remote Desktop duplicate-agent detection")\n    require(control_plane, "REMOTE_AGENT_RECOVERY", "Remote Desktop duplicate-agent recovery")
    require(control_plane, "SOSWindowsControlPlane", "control-plane user-logon fallback")
    require(control_plane, "CONTROL_USER_AUTOSTART_READY", "control-plane HKCU persistence proof")
    require(control_plane, "CONTROL_TASK_INSTALL_WARN", "control-plane scheduled-task graceful fallback")
    require(control_plane, "/RL HIGHEST", "control-plane highest runlevel")
    require(control_plane, "runlevel=HIGHEST", "control-plane highest-runlevel proof")
    require(control_plane_cmd, "Start-Process -FilePath '%~f0' -Verb RunAs", "control-plane installer self-elevation")
    require(recovery_one_click, "Start-Process -FilePath '%~f0' -Verb RunAs", "canonical recovery self-elevation")
    require(recovery_one_click, "FeatureName:HypervisorPlatform", "canonical recovery WHPX enablement")
    require(recovery_one_click, "hypervisorlaunchtype auto", "canonical recovery hypervisor boot")
    require(recovery_one_click, "not\\s+installed", "canonical recovery acceleration negative guard")
    require(recovery_one_click, "installed\\s+and\\s+usable", "canonical recovery usable acceleration proof")
    require(recovery_one_click, "SOSRemoteDesktopCommander", "canonical recovery remote persistence")
    require(recovery_one_click, "SOS Recovery Control", "canonical recovery elevated logon persistence")
    require(recovery_one_click, "Runner.Listener", "canonical recovery scoped runner readiness")
    require(recovery_one_click, "if exist \"%RUNNER%\\.runner\"", "canonical recovery existing-runner-only boundary")
    forbid(recovery_one_click, "shutdown /r /fw", "canonical recovery BIOS re-entry")
    forbid(recovery_one_click, "-accel off", "canonical recovery software emulation")
    forbid(recovery_one_click, "config.cmd --url", "canonical recovery duplicate runner registration")




    require(control_plane, "Ensure-AndroidAcceleration", "control-plane acceleration gate")
    require(control_plane, "SOS_RUNNER_HELD", "control-plane runner hold until acceleration")
    require(control_plane, "ANDROID_ACCEL_READY verified emulator -accel-check", "control-plane acceleration proof")
    require(virtualization_repair, "accelExitCode", "virtualization accel exit-code binding")
    require(virtualization_repair, "installed\\s+and\\s+usable", "virtualization usable-hypervisor proof")
    forbid(virtualization_repair, "ACCELERATION_READY_OR_PRESENT", "virtualization ambiguous acceleration readiness")
    require(virtualization_repair, "ACCELERATION_READY", "virtualization strict acceleration readiness")
    require(virtualization_repair, "HypervisorPlatform=Enabled", "WHPX repair target")
    require(windows_accel_test, "hypervisor driver is not installed", "Windows acceleration negative regression")
    require(windows_accel_test, "WHPX(10.0.26100) is installed and usable", "Windows acceleration positive regression")
    require((ROOT / "tools/run_p5_controller_preflight.ps1").read_text(encoding="utf-8"), "test_windows_accel_gate.py", "controller acceleration regression execution")


    require(serial_successor, "DORMANT SERIAL SUCCESSOR TEMPLATE", "successor must remain dormant outside workflow directory")
    require(serial_successor, "paths:", "successor self-file trigger scope")
    require(serial_successor, ".github/workflows/p5-corrected-one-shot.yml", "successor exact one-shot trigger path")
    require(serial_successor, "fetch-depth: 0", "successor complete immutable ref preload")
    require(serial_successor, "persist-credentials: false", "successor credential isolation")
    require(serial_successor, "runs-on: [self-hosted, Windows, X64]", "successor trusted Windows lane")
    require(serial_successor, "Get-CimInstance Win32_Service", "successor scoped runner service lookup")
    require(serial_successor, "IndexOf($runnerRootResolved", "successor owning runner path binding")
    require(serial_successor, "ownedService", "successor owning service variable")
    require(serial_successor, "startedUtc", "successor exact current-run evidence selection")
    require(serial_successor, "P5_VISUAL_REVIEW_LOCAL_PERSISTED", "successor local visual sidecar persistence")
    forbid(serial_successor, "gradlew", "successor product rebuild")
    forbid(serial_successor, "assemble", "successor product assemble")

    print("P5 EXECUTION LANE POLICY PASS: one serialized heavy owner; exact APK/no rebuild; runtime and final visual acceptance separated")


if __name__ == "__main__":
    main()
