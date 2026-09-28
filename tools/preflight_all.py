#!/usr/bin/env python3
import subprocess
import sys

GATES = [
    [sys.executable, "tools/check_python_syntax.py"],
    [sys.executable, "tools/apply_org_config.py"],
    [sys.executable, "tools/apply_home_config.py"],
    [sys.executable, "tools/apply_theme_config.py"],
    [sys.executable, "tools/check_generated_sources_clean.py"],
    [sys.executable, "tools/check_source_tree_clean.py"],
    [sys.executable, "tools/check_org_sync.py"],
    [sys.executable, "tools/check_distribution_contact.py"],
    [sys.executable, "tools/check_support_directory_verification.py"],
    [sys.executable, "tools/check_pwa_update_safety.py"],
    [sys.executable, "tools/check_theme_config.py"],
    [sys.executable, "tools/check_emergency_channels_config.py"],
    [sys.executable, "tools/check_trusted_responders_config.py"],
    [sys.executable, "tools/check_final_visual_rc_boundary.py"],
    [sys.executable, "tools/check_visual_mockup_board.py"],
    [sys.executable, "tools/check_focused_home.py"],
    [sys.executable, "tools/check_widget_contract.py"],
    [sys.executable, "tools/check_entrypoint_security.py"],
    [sys.executable, "tools/check_operator_editability.py"],
    [sys.executable, "tools/check_store_listing.py"],
    [sys.executable, "tools/check_policy_consistency.py"],
    [sys.executable, "tools/check_play_sms_exception.py"],
    [sys.executable, "tools/check_contact_scaling.py"],
    [sys.executable, "tools/check_secure_store_fail_closed.py"],
    [sys.executable, "tools/check_one_press_contract.py"],
    [sys.executable, "tools/check_phone_target_canonicalization.py"],
    [sys.executable, "tools/check_recent_dispatch_guard.py"],
    [sys.executable, "tools/check_sms_receiver_evidence.py"],
    [sys.executable, "tools/check_sms_outcome_ack_durability.py"],
    [sys.executable, "tools/check_sms_payload_budget.py"],
    [sys.executable, "tools/check_dependency_surface.py"],
    [sys.executable, "tools/check_failover_configs.py"],
    [sys.executable, "tools/check_failover_reproducibility.py"],
    [sys.executable, "tools/check_local_windows_p4.py"],
    [sys.executable, "tools/check_full_sha_rc_binding.py"],
    [sys.executable, "tools/check_codespaces_artifact_contract.py"],
    [sys.executable, "tools/test_codespaces_p5_lane.py"],
    [sys.executable, "tools/test_p5_codespaces_launcher.py"],
    [sys.executable, "tools/check_hosted_rc_workflow.py"],
    [sys.executable, "tools/check_p4_research_hardening.py"],
    [sys.executable, "tools/check_buddy_provider_deferred.py"],
    [sys.executable, "tools/check_zero_cost_external_executor_contract.py"],
    [sys.executable, "tools/check_p5_no_real_sms_order.py"],
    [sys.executable, "tools/check_p5_harness_contract.py"],
    [sys.executable, "ci/test_p5_contract_hardening.py"],
    [sys.executable, "tools/check_p5_single_authority.py"],
    [sys.executable, "tools/check_p5_ui_resilience.py"],
    [sys.executable, "tools/check_p5_execution_lane_policy.py"],
    [sys.executable, "tools/check_p5_provenance_assurance.py"],
    [sys.executable, "tools/check_p6_windows_wrapper_contract.py"],
    [sys.executable, "tools/check_p6_handoff_preparation_contract.py"],
    [sys.executable, "tools/test_p6_physical_from_p5.py"],
    [sys.executable, "tools/check_p6_assurance_contract.py"],
    [sys.executable, "tools/test_api36_same_apk_contract.py"],
    [sys.executable, "tools/test_org_human_first_copy_contract.py"],
    [sys.executable, "tools/check_sos_visual_final_lock.py"],
    [sys.executable, "tools/check_sos_brand_copy_visual_package.py"],
    [sys.executable, "tools/test_post_frozen_home_visual_copy_contract.py"],
    [sys.executable, "tools/test_red_human_first_truth_copy_contract.py"],
    [sys.executable, "tools/test_human_first_post_frozen_consistency.py"],
    [sys.executable, "tools/test_android16_static_compat_contract.py"],
    [sys.executable, "tools/release_gate_77.py"],
    [sys.executable, "tools/check_toolchain_contract.py"],
    [sys.executable, "tools/check_android16_ui_readiness.py"],
    [sys.executable, "tools/check_api36_execution_contract.py"],
    [sys.executable, "tools/check_api36_official_behavior_contract.py"],
    [sys.executable, "tools/check_play_future_readiness.py"],
    [sys.executable, "tools/check_release_workflow_contract.py"],
    [sys.executable, "tools/check_release_acceptance_chain_assurance.py"],
]


def main() -> None:
    for gate in GATES:
        print(f"\n==> {' '.join(gate)}", flush=True)
        result = subprocess.run(gate, check=False)
        if result.returncode != 0:
            print(f"\nPREFLIGHT FAIL: {' '.join(gate)}", file=sys.stderr)
            raise SystemExit(result.returncode)
    print("\nPREFLIGHT PASS: all static product/release gates passed")


if __name__ == "__main__":
    main()
