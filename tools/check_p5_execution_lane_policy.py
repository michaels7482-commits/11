#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAC = ROOT / ".github/workflows/p5-macos-same-apk.yml"
SELF = ROOT / ".github/workflows/p5-self-hosted-same-apk.yml"
KVM = ROOT / ".github/workflows/sos-p5-kvm.yml"
WINDOWS = ROOT / "tools/run_p5_from_p4_windows.ps1"
LEGACY_CHAIN = ROOT / "tools/run_p5_p6_one_click.ps1"
LEGACY_CORE = ROOT / "tools/run_p5_emulator_if_available.ps1"
P5_PREREQS = ROOT / "tools/ensure_local_p5_prereqs.ps1"
P5_EVIDENCE_PERSIST = ROOT / "tools/persist_p5_runtime_evidence.ps1"
P5_PREFLIGHT = ROOT / "tools/run_p5_controller_preflight.ps1"
CANONICAL_ONE_CLICK = ROOT / "SOS_FINISH_P5_P6_ONE_CLICK.cmd"
ROOT_LAUNCHERS = [
    ROOT / "SOS_RUN_NOW.cmd",
    ROOT / "SOS_START_HERE.cmd",
    ROOT / "SOS_FULL_CHAIN.cmd",
    ROOT / "SOS_FINISH_NOW.cmd",
    ROOT / "SOS_P5_P6_ONE_CLICK.cmd",
    ROOT / "SOS_P5_CODESPACES_NOW.cmd",
]

CHECKOUT_PIN = "actions/checkout@d23441a48e516b6c34aea4fa41551a30e30af803"
UPLOAD_PIN = "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02"
EMULATOR_PIN = "reactivecircus/android-emulator-runner@e89f39f1abbbd05b1113a29cf4db69e7540cae5a"


def fail(message: str) -> None:
    raise SystemExit("P5 EXECUTION LANE POLICY FAIL: " + message)


def require(text: str, needle: str, label: str) -> None:
    if needle not in text:
        fail(f"{label}: missing {needle}")


def forbid(text: str, needle: str, label: str) -> None:
    if needle in text:
        fail(f"{label}: forbidden {needle}")


def main() -> None:
    mac = MAC.read_text(encoding="utf-8")
    self_hosted = SELF.read_text(encoding="utf-8")
    kvm = KVM.read_text(encoding="utf-8")
    windows = WINDOWS.read_text(encoding="utf-8")
    legacy_chain = LEGACY_CHAIN.read_text(encoding="utf-8")
    legacy_core = LEGACY_CORE.read_text(encoding="utf-8")
    root_launchers = [(p, p.read_text(encoding="utf-8")) for p in ROOT_LAUNCHERS]
    p5_prereqs = P5_PREREQS.read_text(encoding="utf-8")
    p5_evidence_persist = P5_EVIDENCE_PERSIST.read_text(encoding="utf-8")
    p5_preflight = P5_PREFLIGHT.read_text(encoding="utf-8")
    canonical_one_click = CANONICAL_ONE_CLICK.read_text(encoding="utf-8")

    # GitHub-hosted P5 already failed before runner allocation on Linux and macOS.
    # Keep both lanes manual-only until a recorded capability/account delta exists.
    require(mac, "workflow_dispatch:", "macOS manual gate")
    forbid(mac, "  push:", "macOS blind automatic retry")
    require(kvm, "workflow_dispatch:", "Linux KVM manual gate")
    forbid(kvm, "  push:", "Linux KVM blind automatic retry")

    # If the macOS lane is deliberately reopened, all third-party actions remain
    # immutable and missing evidence fails closed.
    require(mac, CHECKOUT_PIN, "macOS checkout pin")
    require(mac, UPLOAD_PIN, "macOS upload pin")
    require(mac, EMULATOR_PIN, "macOS emulator runner pin")
    require(mac, "if-no-files-found: error", "macOS missing evidence rejection")

    # The self-hosted lane is frozen/manual-only once a canonical P5 controller
    # has been selected. Candidate-branch maintenance must never auto-supersede
    # or cancel an admissible queued/running P5 job.
    require(self_hosted, "workflow_dispatch:", "self-hosted manual trigger")
    forbid(self_hosted, "  push:", "self-hosted automatic push trigger")
    require(self_hosted, "cancel-in-progress: false", "self-hosted no-auto-cancel policy")
    require(self_hosted, CHECKOUT_PIN, "self-hosted checkout pin")
    require(self_hosted, "persist-credentials: false", "self-hosted credential isolation")
    require(self_hosted, UPLOAD_PIN, "self-hosted upload pin")
    require(self_hosted, "if-no-files-found: error", "self-hosted missing evidence rejection")
    require(self_hosted, "ci/p5_emulator_from_p4.sh", "self-hosted harness trigger")
    require(self_hosted, "ci/p5_receipt_contract_check.sh", "self-hosted visual contract trigger")
    require(self_hosted, "ci/p5_input_contract_check.py", "self-hosted canonical input trigger")
    require(self_hosted, "tools/run_p5_controller_preflight.ps1", "self-hosted shared controller preflight trigger")
    require(p5_preflight, "System.Management.Automation.Language.Parser", "shared preflight PowerShell AST parse")
    require(p5_preflight, "check_p5_harness_structure.py", "shared preflight harness structure oracle")
    require(p5_preflight, "check_p5_execution_lane_policy.py", "shared preflight execution-lane policy")
    require(p5_preflight, "-n (Join-Path $RepoRoot 'ci\\p5_emulator_from_p4.sh')", "shared preflight bash syntax check")
    require(p5_preflight, "P5_CONTROLLER_PREFLIGHT_PASS=1", "shared preflight pass marker")

    # Self-hosted evidence must be from the current workflow run only; never
    # upload an arbitrary "latest" directory from previous executions.
    require(self_hosted, "ref: ${{ github.sha }}", "self-hosted immutable event controller ref")
    forbid(self_hosted, "ref: candidate/sos-integrated-2026-09-12", "self-hosted mutable controller ref")
    require(self_hosted, "git rev-parse HEAD", "self-hosted checked-out controller proof")
    require(self_hosted, "SOS_P5_CONTROLLER_SHA", "self-hosted controller evidence")
    require(self_hosted, "CONTROLLER_COMMIT.txt", "self-hosted persisted controller evidence")
    require(self_hosted, "SOS_P5_RUN_STARTED_UTC", "self-hosted current-run timestamp")
    require(self_hosted, "Expected exactly one current-run P5 evidence directory", "self-hosted stale evidence rejection")
    require(self_hosted, "CreationTimeUtc -ge $started.AddSeconds(-5)", "self-hosted current-run evidence window")
    forbid(self_hosted, "Sort-Object LastWriteTime -Descending | Select-Object -First 1", "self-hosted arbitrary latest evidence")

    require(windows, "p5_input_contract_check.py", "Windows canonical RC/receipt/APK input gate")

    # The canonical Bash harness requires python3, while common Windows Python
    # installations expose only python.exe. The direct local critical path must
    # validate Python 3 and bridge it ephemerally, without machine-wide installs.
    require(windows, "sys.version_info.major == 3", "Windows executable Python 3 proof")
    require(windows, "sos-p5-python3-$PID", "Windows per-run python3 bridge")
    require(windows, "Using an ephemeral python3 bridge", "Windows bridge evidence")
    require(windows, "Remove-Item -LiteralPath $PythonShimDir", "Windows bridge cleanup")
    require(windows, "$PythonPathPrefix", "Windows bridge injection into canonical harness")
    forbid(windows, "winget install Python", "Windows machine-wide Python mutation")

    # powershell.exe is Windows PowerShell 5.1: Set-Content -Encoding UTF8 adds
    # a BOM, which Python json.load(..., encoding='utf-8') rejects. APK bytes
    # must also use cmd.exe redirection without C-style backslash quoting.
    require(windows, "function GitTextUtf8NoBom", "Windows BOM-free evidence extraction")
    require(windows, "[Text.UTF8Encoding]::new($false)", "Windows UTF-8 without BOM")
    require(windows, "$command='git show \"{0}\" > \"{1}\"' -f", "Windows binary redirect quoting")
    forbid(windows, "| Set-Content -LiteralPath $Receipt -Encoding UTF8", "Windows BOM-producing receipt")
    forbid(windows, 'cmd.exe /d /s /c "git show \\"', "Windows C-style quote escape")

    # Android Studio may install versioned cmdline-tools directories without a
    # literal "latest" alias. Both SDK tools must resolve through the same
    # fail-closed latest-or-versioned discovery strategy.
    require(windows, "function Resolve-CommandLineTool", "Windows shared command-line-tools resolver")
    require(windows, "Sort-Object Version,LastWriteTimeUtc -Descending", "Windows newest versioned command-line-tools fallback")
    require(windows, "cmdline-tools\\sos-current-15859902\\bin", "Windows pinned current command-line-tools resolver priority")
    require(windows, "return Resolve-CommandLineTool $Sdk 'sdkmanager.bat'", "Windows resolved sdkmanager use")
    require(windows, "return Resolve-CommandLineTool $Sdk 'avdmanager.bat'", "Windows resolved avdmanager use")
    require(windows, "$AvdManager=Resolve-AvdManager $Sdk", "Windows resolved avdmanager call")
    forbid(windows, "$AvdManager=Join-Path $Sdk 'cmdline-tools\\latest\\bin\\avdmanager.bat'", "Windows latest-only avdmanager")

    # sdkmanager needs a Java runtime even though P5 performs no product build.
    # Reuse PATH Java or Android Studio's bundled JBR; never turn this into a
    # Gradle/JDK build prerequisite.
    require(windows, "function Resolve-SdkJava", "Windows sdkmanager Java resolver")
    require(windows, "function Test-Java17Plus", "Windows Java 17+ validator")
    require(windows, "PATH_JAVA17_PLUS", "Windows PATH Java version proof")
    require(windows, "Test-Java17Plus $_", "Windows Android Studio JBR version proof")
    require(windows, "Android\\Android Studio\\jbr\\bin\\java.exe", "Windows Android Studio JBR fallback")
    require(windows, "java_source=", "Windows Java provenance evidence")
    require(windows, "--list 2>&1", "Windows sdkmanager package visibility probe")
    require(windows, "package_visible=", "Windows sdkmanager package visibility evidence")
    require(windows, "google_repo_http=", "Windows Google repository reachability evidence")
    require(windows, "--verbose 'platform-tools' 'emulator' $PackageId", "Windows verbose SDK repair evidence")
    require(windows, "function Install-P5CurrentCommandLineTools", "Windows isolated current command-line-tools fallback")
    require(windows, "commandlinetools-win-15859902_latest.zip", "Windows current official command-line-tools artifact")
    require(windows, "90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a", "Windows current command-line-tools SHA256 pin")
    require(windows, "cmdline-tools\\sos-current-15859902", "Windows isolated current command-line-tools destination")
    require(windows, "license_policy=existing android-sdk-license only", "Windows existing-license-only fallback")
    require(windows, "function Install-P5PortableJava17", "Windows portable Java fallback")
    require(windows, "function Resolve-P5AndroidCli", "Windows Android CLI resolver")
    require(windows, "function Install-P5AndroidCliLocal", "Windows Android CLI local installer")
    require(windows, "function Try-P5AndroidCliSdkRepair", "Windows Android CLI SDK repair")
    require(windows, "https://dl.google.com/android/cli/latest/windows_x86_64/install.cmd", "Windows official Android CLI installer source")
    require(windows, "sdk install 'platform-tools' 'emulator' $SystemImagePackage", "Windows Android CLI SDK package repair intent")
    require(windows, "--sdk=$Sdk", "Windows Android CLI explicit SDK root")
    require(windows, "--no-metrics", "Windows Android CLI metrics disabled")
    require(windows, "'N' | & $cli", "Windows Android CLI no automatic license acceptance")
    require(windows, "if(-not (Test-Path $LicenseFile))", "Windows Android CLI requires existing SDK license state")
    forbid(windows, "android emulator start", "Windows Android CLI emulator path is unsupported")
    if windows.find("Try-P5AndroidCliSdkRepair $Sdk $P5") > windows.find("$SdkJava=Resolve-SdkJava"):
        fail("Windows Android CLI SDK repair must precede Java/sdkmanager fallback")
    require(windows, "microsoft-jdk-17-windows-x64.zip", "Windows Microsoft OpenJDK 17 portable artifact")
    require(windows, ".sha256sum.txt", "Windows portable Java checksum source")
    require(windows, "MICROSOFT_OPENJDK17_PORTABLE", "Windows portable Java provenance")
    forbid(windows, "--licenses", "Windows automatic SDK license acceptance")


    # Failed pre-emulator runs are still evidence-bearing runs. The canonical
    # one-click must persist current-run diagnostics before returning the real
    # P5 exit code, and wildcard copies must use -Path rather than -LiteralPath.
    require(canonical_one_click, "persist_p5_runtime_evidence.ps1", "canonical failed-run evidence persistence")
    require(canonical_one_click, "-EvidenceDir \"%P5_PRECHECK_DIR%\\p5\"", "canonical prerequisite evidence destination")
    require(canonical_one_click, "Persisting prerequisite diagnostics before exit", "canonical prerequisite failure persistence")
    require(canonical_one_click, "-RunStartedUtc \"%P5_RUN_STARTED_UTC%\" -ExitCode 30", "canonical prerequisite exit-code evidence binding")
    require(p5_prereqs, "LOCAL_PREREQ_RESULT.txt", "P5 prerequisite durable result evidence")
    require(p5_prereqs, "Write-PrereqEvidence 'FAIL'", "P5 prerequisite failure evidence")
    require(p5_prereqs, "Write-PrereqEvidence 'PASS'", "P5 prerequisite success evidence")
    forbid(p5_evidence_persist, "Copy-Item -LiteralPath (Join-Path $src '*')", "P5 wildcard LiteralPath evidence loss")
    require(p5_evidence_persist, "P5_EVIDENCE_PERSISTED_BRANCH=", "P5 evidence branch proof")
    require(p5_evidence_persist, "P5_EVIDENCE_PERSISTED_COMMIT=", "P5 evidence commit proof")
    require(p5_evidence_persist, "localP5ExitCode", "P5 exit-code binding")
    require(p5_evidence_persist, "P5_DURABLE_PASS_EVIDENCE=1", "P5 durable PASS marker")
    require(p5_evidence_persist, "p5_receipt_contract_check.sh", "P5 durable PASS canonical receipt validation")
    require(p5_evidence_persist, "p5ReceiptSha256", "P5 durable receipt hash binding")
    require(p5_evidence_persist, "DurablePassRequired", "P5 PASS persistence fail-closed mode")
    require(windows, "P5_FAILURE.txt", "Windows exact failure reason evidence")
    require(windows, "P5_WINDOWS_TRANSCRIPT.log", "Windows execution transcript evidence")
    require(windows, "exit_code=$Code", "Windows failure exit-code record")
    require(windows, "message=$Message", "Windows failure reason record")
    require(p5_evidence_persist, "P5_SOURCE_INVENTORY.txt", "P5 explicit source inventory evidence")
    require(p5_evidence_persist, "Get-ChildItem -LiteralPath $src -Recurse -File", "P5 explicit recursive evidence enumeration")
    require(p5_evidence_persist, "Copy-Item -LiteralPath $file.FullName", "P5 explicit per-file evidence copy")
    forbid(p5_evidence_persist, "Copy-Item -Path (Join-Path $src '*')", "P5 wildcard evidence transport")

    # Legacy orchestration must delegate to the single canonical root entrypoint;
    # it must not carry an independently drifting prerequisite/P5/P6 implementation.
    require(legacy_chain, "SOS_FINISH_P5_P6_ONE_CLICK.cmd", "legacy chain canonical delegation")
    require(legacy_chain, "Delegating to canonical SOS P5->P6 one-click entrypoint.", "legacy chain delegation evidence")
    forbid(legacy_chain, "Resolve-AndroidHome", "legacy chain duplicate Android prerequisite logic")
    forbid(legacy_chain, "run_p5_from_p4_windows.ps1", "legacy chain duplicate P5 orchestration")

    # Legacy automated-core entrypoint is retired; all local P5 paths must converge
    # on run_p5_from_p4_windows.ps1 and the schema-v1 receipt contract.
    require(legacy_core, "run_p5_from_p4_windows.ps1", "legacy core canonical delegation")
    require(legacy_core, "Legacy P5 automated-core entrypoint retired", "legacy core retirement evidence")
    forbid(legacy_core, "P5_AUTOMATED_CORE_PASS", "legacy core partial-pass authority")

    # P5 consumes an already-promoted APK and must not depend on P4 build
    # prerequisites such as Gradle/platform 36/Build Tools 36 or a separately
    # installed build JDK. Existing Java/JBR may be reused solely by sdkmanager.
    forbid(canonical_one_click, "setup_self_hosted_runner.ps1", "canonical one-click must not revive a runner before local P5")
    require(canonical_one_click, "Checking for an already-active trusted self-hosted runner", "canonical passive runner ownership probe")
    require(canonical_one_click, "Get-CimInstance Win32_Process", "canonical active runner process probe")
    require(canonical_one_click, "actions.runner.*sos-ci-*", "canonical SOS runner service probe")
    require(canonical_one_click, "Canonical GitHub P5 owns the heavy lane; local duplicate forbidden.", "canonical heavy-lane ownership boundary")
    require(canonical_one_click, "No active SOS runner detected. Continuing with direct local P5 only.", "canonical local fallback boundary")
    require(canonical_one_click, "exit /b 41", "canonical active-runner duplicate prevention exit")
    forbid(canonical_one_click, "-RunnerToken", "canonical one-click must never require first-time runner registration")

    require(canonical_one_click, "tools\\ensure_local_p5_prereqs.ps1", "canonical P5-only prerequisite self-heal")
    require(canonical_one_click, "tools\\run_p5_controller_preflight.ps1", "canonical local shared controller preflight")
    require(canonical_one_click, "-ExitCode 39", "canonical local preflight failure evidence binding")
    require(canonical_one_click, "-ExitCode 0", "canonical successful P5 durable evidence persistence")
    require(canonical_one_click, "P6 and API36 remain locked. No downstream acceptance was started.", "canonical no-downstream-on-persistence-failure")
    require(canonical_one_click, "P5 PASS confirmed and persisted.", "canonical durable PASS before P6 handoff")
    require(p5_preflight, "P5_CONTROLLER_PREFLIGHT.txt", "shared preflight durable evidence")
    forbid(canonical_one_click, "tools\\ensure_local_p4_prereqs.ps1", "canonical one-click P4 build prerequisite")
    require(p5_prereqs, "P5_PREREQS_PASS=1", "P5 prerequisite completion marker")
    require(p5_prereqs, "performs no product build", "P5 no-build prerequisite boundary")
    forbid(p5_prereqs, "Ensure-Java17", "P5 Java build prerequisite")
    forbid(p5_prereqs, "platforms;android-36", "P5 Android 36 build prerequisite")
    forbid(p5_prereqs, "build-tools;36.0.0", "P5 build-tools prerequisite")
    forbid(p5_prereqs, "gradle", "P5 Gradle build prerequisite")

    # The outer one-click must never unlock a stale P6 handoff after the current
    # P5 invocation. Bind launcher discovery to the current-run time window.
    require(canonical_one_click, "P5_RUN_STARTED_UTC", "current-run P6 handoff window")
    require(canonical_one_click, "Where-Object { $_.LastWriteTimeUtc -ge $s.AddSeconds(-5) }", "stale P5 directory rejection")
    require(canonical_one_click, "(Get-Item $p).LastWriteTimeUtc -ge $s.AddSeconds(-5)", "stale P6 launcher rejection")
    require(canonical_one_click, "Stale handoffs are rejected.", "stale handoff fail-closed evidence")

    # Every human-facing root launcher must converge on the one current P5->P6
    # entrypoint. P4 is closed and must not be reopened by a stale bootstrap.
    for path, launcher in root_launchers:
        require(launcher, "SOS_FINISH_P5_P6_ONE_CLICK.cmd", f"{path.name} canonical delegation")
        forbid(launcher, "local_p4_windows.ps1", f"{path.name} P4 reopen")
        forbid(launcher, "codespaces.new", f"{path.name} Codespaces reopen")
        forbid(launcher, "git clean -ffd", f"{path.name} destructive legacy sync")

    # Dedicated AVD identity must be proven. A stale user AVD with the same name
    # must never silently become P5 evidence for a different API/image.
    require(windows, "$ExpectedImageToken='system-images\\android-35\\google_apis_playstore\\x86_64'", "Windows exact P5 AVD image token")
    require(windows, "$EffectiveAvdName", "Windows isolated AVD fallback")
    require(windows, "Prepared AVD is not bound to $ExpectedImageToken", "Windows AVD identity fail-closed")

    # Repeated software-emulated/no-KVM Android attempts are already a known
    # non-viable lane. The local controller must require acceleration and stop
    # immediately instead of spending another long run on -accel off.
    require(windows, "Hardware virtualization is unavailable.", "Windows acceleration fail-closed")
    require(windows, "WINDOWS_VIRTUALIZATION_STATE.txt", "Windows virtualization diagnostic evidence")
    require(windows, "Get-CimInstance Win32_Processor", "Windows CPU virtualization probe")
    require(windows, "Get-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform", "Windows WHPX state probe")
    require(windows, "EMULATOR_ACCEL_CHECK.txt", "Windows emulator acceleration evidence")
    require(windows, "Software-emulated Android is a rejected P5 lane", "Windows known-failed lane classification")
    forbid(windows, "@('-accel','off')", "Windows blind no-KVM retry")

    # Final local controller must re-check the stronger current P5 receipt, not
    # only result/hash/P6Eligible.
    require(windows, "$p5r.checks.permissionDeniedFallbackExactTargetMessage -ne 'PASS'", "Windows exact fallback identity final gate")
    require(windows, "$p5r.checks.realSmsSent -ne $false", "Windows no-real-SMS final gate")
    require(windows, "$p5r.p4ApkSha256 -ne $ApkSha", "Windows P4/APK final binding")

    print(
        "P5 EXECUTION LANE POLICY PASS: hosted lanes are manual-only after repeated "
        "pre-runner failures; self-hosted is frozen/manual-only and cannot auto-cancel; active actions "
        "are pinned and missing evidence fails closed; direct Windows execution "
        "supports versioned Android command-line tools and provides a validated "
        "ephemeral python3 bridge plus BOM-free evidence extraction"
    )


if __name__ == "__main__":
    main()
