"""QA-01 / QA-02 verification checker modules."""
from .schematic_pcb_audit import audit_schematic, audit_pcb, audit_dru_coverage
from .consistency import (
    check_sch_pcb_consistency,
    check_bom_consistency,
    check_spice_hw_consistency,
    check_jlceda_project,
)
from .drc_erc import (
    analyze_drc_json,
    analyze_erc_json,
    check_kicad_drc_erc_suite,
    classify_schematic_parity,
    compare_drc_normalized,
    normalize_drc_violations,
)
from .diff_guard import (
    diff_pcb_pair,
    diff_rules,
    diff_spice_stimulus,
    diff_package_suite,
)
from .native_results import (
    evaluate_native_kicad,
    evaluate_native_ngspice,
    evaluate_native_freecad,
    evaluate_native_suite,
)
from .kicad_native_pipeline import (
    detect_kicad10_readonly,
    inspect_kicad_cli_flags,
    run_kicad9_zone_fill_and_drc,
)
from .patch_admission import (
    admit_patch_atomic,
    audit_board_mutation,
    audit_power_highspeed_and_passive_rules,
    compute_canonical_netlist_sha256,
    compute_target_bundle_hashes,
    verify_patch_manifest_hashes,
)
from .spice_audit_r3 import (
    audit_m09_dual_criterion,
    audit_pz3_corners_report,
    audit_tb5_energy_and_convergence,
    audit_tb7_uvlo,
    audit_waveform_sampling,
)
from .interface_audit import (
    PINNED_COMMITS_IC01,
    PINNED_COMMITS_R3,
    verify_cross_branch_interfaces,
    verify_ic01_cross_branch_contracts,
)

__all__ = [
    "audit_schematic",
    "audit_pcb",
    "audit_dru_coverage",
    "check_sch_pcb_consistency",
    "check_bom_consistency",
    "check_spice_hw_consistency",
    "check_jlceda_project",
    "analyze_drc_json",
    "analyze_erc_json",
    "check_kicad_drc_erc_suite",
    "classify_schematic_parity",
    "normalize_drc_violations",
    "compare_drc_normalized",
    "diff_pcb_pair",
    "diff_rules",
    "diff_spice_stimulus",
    "diff_package_suite",
    "evaluate_native_kicad",
    "evaluate_native_ngspice",
    "evaluate_native_freecad",
    "evaluate_native_suite",
    "inspect_kicad_cli_flags",
    "detect_kicad10_readonly",
    "run_kicad9_zone_fill_and_drc",
    "compute_canonical_netlist_sha256",
    "compute_target_bundle_hashes",
    "verify_patch_manifest_hashes",
    "audit_board_mutation",
    "audit_power_highspeed_and_passive_rules",
    "admit_patch_atomic",
    "audit_m09_dual_criterion",
    "audit_waveform_sampling",
    "audit_pz3_corners_report",
    "audit_tb5_energy_and_convergence",
    "audit_tb7_uvlo",
    "PINNED_COMMITS_R3",
    "PINNED_COMMITS_IC01",
    "verify_cross_branch_interfaces",
    "verify_ic01_cross_branch_contracts",
]
