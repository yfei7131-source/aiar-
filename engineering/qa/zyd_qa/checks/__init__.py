"""QA-01 verification checker modules."""
from .schematic_pcb_audit import audit_schematic, audit_pcb, audit_dru_coverage
from .consistency import (
    check_sch_pcb_consistency,
    check_bom_consistency,
    check_spice_hw_consistency,
    check_jlceda_project,
)
from .drc_erc import analyze_drc_json, analyze_erc_json, check_kicad_drc_erc_suite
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
    "diff_pcb_pair",
    "diff_rules",
    "diff_spice_stimulus",
    "diff_package_suite",
    "evaluate_native_kicad",
    "evaluate_native_ngspice",
    "evaluate_native_freecad",
    "evaluate_native_suite",
]
