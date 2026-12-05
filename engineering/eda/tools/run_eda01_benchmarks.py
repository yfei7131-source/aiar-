#!/usr/bin/env python3
"""
ZYD HALO EDA-01 — Reproducible End-to-End Benchmark & Verification Orchestrator.

Runs inside WSL KiCad 9.0.9 Python (`python3 run_eda01_benchmarks.py`):
  1. Region A High-Density Local Routing Benchmark (X=5.0..17.5mm) + patch export
  2. Region B Power Connection + hole_clearance Repair Benchmark (X=17.5..31.5mm) + patch export
  3. Combined Region A+B via composable selective `apply-patch` replay + combined patch export
  4. Agent 1 (`zyd_qa diff`) + Native KiCad 9.0.9 DRC + Structural Preservation Diff on all 3 outputs
  5. Mechanical Interface Guard against BOTH R5-R6-R1 CAD AND Agent 4 `MECHANICAL_INTERFACE.json`
  6. Consolidated quantitative benchmark comparison report (`benchmark_comparison_summary.json`)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
EDA_ROOT = TOOLS_DIR.parent
BENCH = EDA_ROOT / "benchmarks"
PATCHES = EDA_ROOT / "patches"
EVIDENCE = BENCH / "evidence"

sys.path.insert(0, str(TOOLS_DIR))

from mechanical_guard import check_board_mechanical
from patch_engine import apply_patch, export_patch
from qa_bridge import verify_before_after
from router_6l_hdi import execute_region_routing


def main() -> int:
    print(json.dumps({
        "status": "FAIL",
        "exit_code": 1,
        "engine_version": "3.2.1",
        "failure_code": "LEGACY_BENCHMARK_MUTATION_DISABLED",
        "detail": (
            "Historical EDA-01 benchmark runner `run_eda01_benchmarks.py` is disabled under HALO v3.2.0 "
            "(`V311-CLI-02`) to prevent unauthenticated direct PCB writes. Historical artifacts are archived read-only."
        ),
    }, indent=2))
    return 1


def _archived_legacy_main() -> int:
    base_pcb = BENCH / "baseline_copy" / "PCB1_Right_Main_r6r1.kicad_pcb"
    reg_a_pcb = BENCH / "kicad9_region_a" / "PCB1_Right_Main_r6r1_regionA.kicad_pcb"
    reg_b_pcb = BENCH / "kicad9_region_b" / "PCB1_Right_Main_r6r1_regionB.kicad_pcb"
    comb_pcb = BENCH / "kicad9_combined_ab" / "PCB1_Right_Main_r6r1_combinedAB.kicad_pcb"

    patch_a = PATCHES / "region_a_high_density_patch.json"
    patch_b = PATCHES / "region_b_power_patch.json"
    patch_ab = PATCHES / "combined_ab_patch.json"

    agent4_spec = Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_halo_me01_repo/mechanical/MECHANICAL_INTERFACE.json")
    has_agent4 = agent4_spec.exists()

    # 1. Region A
    t0 = time.time()
    res_a = execute_region_routing(
        input_pcb=base_pcb,
        output_pcb=reg_a_pcb,
        region=(5.0, 0.0, 17.5, 7.8),
        add_gnd_zone_layers=["In2.Cu"],
        repair_hole_clearance=False,
        max_states=65000,
    )
    res_a["elapsed_sec"] = round(time.time() - t0, 2)
    (BENCH / "kicad9_region_a" / "run_report.json").write_text(json.dumps(res_a, indent=2), encoding="utf-8")
    export_patch(base_pcb, reg_a_pcb, patch_a, patch_name="region_a_high_density_u1_fpc", region=(5.0, 0.0, 17.5, 7.8))
    print(f"[Region A] done in {res_a['elapsed_sec']}s: unconn {res_a['unconnected_total_before']}->{res_a['unconnected_total_after']}, err {res_a['drc_errors_before']}->{res_a['drc_errors_after']}")

    # 2. Region B
    t1 = time.time()
    res_b = execute_region_routing(
        input_pcb=base_pcb,
        output_pcb=reg_b_pcb,
        region=(17.5, 0.0, 31.5, 7.8),
        add_gnd_zone_layers=["In2.Cu"],
        repair_hole_clearance=True,
        max_states=65000,
    )
    res_b["elapsed_sec"] = round(time.time() - t1, 2)
    (BENCH / "kicad9_region_b" / "run_report.json").write_text(json.dumps(res_b, indent=2), encoding="utf-8")
    export_patch(
        base_pcb, reg_b_pcb, patch_b,
        patch_name="region_b_power_and_hole_repair",
        region=(17.5, 0.0, 31.5, 7.8),
        hole_repairs=res_b.get("hole_clearance_repairs", []),
    )
    print(f"[Region B] done in {res_b['elapsed_sec']}s: unconn {res_b['unconnected_total_before']}->{res_b['unconnected_total_after']}, err {res_b['drc_errors_before']}->{res_b['drc_errors_after']}")

    # 3. Combined A+B via composable selective patch replay
    t2 = time.time()
    app_b = apply_patch(base_pcb, patch_b, output_pcb=comb_pcb, dry_run=False, verify_drc=True)
    app_a = apply_patch(comb_pcb, patch_a, output_pcb=comb_pcb, dry_run=False, verify_drc=True)
    comb_elapsed = round(time.time() - t2, 2)
    export_patch(
        base_pcb, comb_pcb, patch_ab,
        patch_name="combined_region_a_and_b",
        region=(5.0, 0.0, 31.5, 7.8),
        hole_repairs=res_b.get("hole_clearance_repairs", []),
    )
    comb_rep = {"elapsed_sec": comb_elapsed, "step1_apply_region_b": app_b, "step2_apply_region_a": app_a}
    (BENCH / "kicad9_combined_ab" / "run_report.json").write_text(json.dumps(comb_rep, indent=2), encoding="utf-8")
    print(f"[Combined A+B patch replay] done in {comb_elapsed}s: step1_pass={app_b['passed']}, step2_pass={app_a['passed']}, final={app_a['drc_after_err_short_unconn']}")

    # 4. QA Bridge (Agent 1 zyd_qa diff + native KiCad 9.0.9 DRC + structural diff)
    qa_a = verify_before_after(base_pcb, reg_a_pcb, BENCH / "kicad9_region_a" / "qa_out", region=(5.0, 0.0, 17.5, 7.8))
    qa_b = verify_before_after(base_pcb, reg_b_pcb, BENCH / "kicad9_region_b" / "qa_out", region=(17.5, 0.0, 31.5, 7.8), allow_track_modifications=6, allow_via_relocations=3)
    qa_ab = verify_before_after(base_pcb, comb_pcb, BENCH / "kicad9_combined_ab" / "qa_out", region=(5.0, 0.0, 31.5, 7.8), allow_track_modifications=6, allow_via_relocations=3)
    for out_p, rep in [
        (BENCH / "kicad9_region_a" / "qa_out" / "qa_diff_report.json", qa_a),
        (BENCH / "kicad9_region_b" / "qa_out" / "qa_diff_report.json", qa_b),
        (BENCH / "kicad9_combined_ab" / "qa_out" / "qa_diff_report.json", qa_ab),
    ]:
        out_p.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    # 5. Mechanical Interface Audits (R6-R1 CAD + Agent 4 ME-01 MECHANICAL_INTERFACE.json)
    mech_results = {}
    for key, pcb_p, reg in [
        ("baseline_full", base_pcb, None),
        ("region_a_full", reg_a_pcb, None),
        ("region_b_full", reg_b_pcb, None),
        ("combined_ab_full", comb_pcb, None),
        ("combined_ab_modified_regions", comb_pcb, (5.0, 0.0, 31.5, 7.8)),
    ]:
        m_r6 = check_board_mechanical(pcb_p, mech_spec_path=None, region=reg)
        (EVIDENCE / f"mech_r6r1_{key}.json").write_text(json.dumps(m_r6, indent=2), encoding="utf-8")
        entry = {"r6r1_cad_passed": m_r6["passed"], "r6r1_violations": m_r6["violation_count"]}
        if has_agent4:
            m_a4 = check_board_mechanical(pcb_p, mech_spec_path=agent4_spec, region=reg)
            (EVIDENCE / f"mech_agent4_{key}.json").write_text(json.dumps(m_a4, indent=2), encoding="utf-8")
            entry["agent4_me01_passed"] = m_a4["passed"]
            entry["agent4_me01_violations"] = m_a4["violation_count"]
            entry["agent4_violation_types"] = sorted(set(v["type"] for v in m_a4["violations"]))
        mech_results[key] = entry

    # Load EasyEDA offline summary if present
    easy_sum_p = BENCH / "easyeda_offline_ctrl" / "easyeda_offline_benchmark_summary.json"
    easy_sum = json.loads(easy_sum_p.read_text(encoding="utf-8-sig")) if easy_sum_p.exists() else None

    summary = {
        "benchmark_date": "2026-12-04",
        "baseline_pcb": str(base_pcb),
        "kicad9_region_a": {
            "elapsed_sec": res_a["elapsed_sec"],
            "routes_committed": res_a["routes_committed"],
            "plane_stitched_vias": res_a["plane_stitched_vias"],
            "zones_added": len(res_a["zones_added"]),
            "region_unconnected_before_after": [qa_a["region_unconnected_before"], qa_a["region_unconnected_after"]],
            "total_unconnected_before_after": [qa_a["drc_before"]["unconnected"], qa_a["drc_after"]["unconnected"]],
            "drc_errors_before_after": [qa_a["drc_before"]["errors"], qa_a["drc_after"]["errors"]],
            "drc_shorts_after": qa_a["drc_after"]["shorts"],
            "tracks_preserved_added_mod": [qa_a["structural_diff"]["tracks"]["preserved"], qa_a["structural_diff"]["tracks"]["added"], qa_a["structural_diff"]["tracks"]["removed_or_modified"]],
            "vias_preserved_added_mod": [qa_a["structural_diff"]["vias"]["preserved"], qa_a["structural_diff"]["vias"]["added"], qa_a["structural_diff"]["vias"]["removed_or_modified"]],
            "rules_identical": [qa_a["structural_diff"]["rules_preserved"]["kicad_dru_identical"], qa_a["structural_diff"]["rules_preserved"]["kicad_pro_identical"]],
            "qa_gate_passed": qa_a["gate_passed"],
            "agent1_zyd_qa_status": qa_a["agent1_diff_invocation"].get("overall_status"),
        },
        "kicad9_region_b": {
            "elapsed_sec": res_b["elapsed_sec"],
            "routes_committed": res_b["routes_committed"],
            "plane_stitched_vias": res_b["plane_stitched_vias"],
            "zones_added": len(res_b["zones_added"]),
            "hole_clearance_repairs": len(res_b["hole_clearance_repairs"]),
            "region_unconnected_before_after": [qa_b["region_unconnected_before"], qa_b["region_unconnected_after"]],
            "total_unconnected_before_after": [qa_b["drc_before"]["unconnected"], qa_b["drc_after"]["unconnected"]],
            "drc_errors_before_after": [qa_b["drc_before"]["errors"], qa_b["drc_after"]["errors"]],
            "drc_shorts_after": qa_b["drc_after"]["shorts"],
            "tracks_preserved_added_mod": [qa_b["structural_diff"]["tracks"]["preserved"], qa_b["structural_diff"]["tracks"]["added"], qa_b["structural_diff"]["tracks"]["removed_or_modified"]],
            "vias_preserved_added_mod": [qa_b["structural_diff"]["vias"]["preserved"], qa_b["structural_diff"]["vias"]["added"], qa_b["structural_diff"]["vias"]["removed_or_modified"]],
            "rules_identical": [qa_b["structural_diff"]["rules_preserved"]["kicad_dru_identical"], qa_b["structural_diff"]["rules_preserved"]["kicad_pro_identical"]],
            "qa_gate_passed": qa_b["gate_passed"],
            "agent1_zyd_qa_status": qa_b["agent1_diff_invocation"].get("overall_status"),
        },
        "kicad9_combined_ab_patch_replay": {
            "elapsed_sec": comb_elapsed,
            "patch_b_passed": app_b["passed"],
            "patch_a_passed": app_a["passed"],
            "region_unconnected_before_after": [qa_ab["region_unconnected_before"], qa_ab["region_unconnected_after"]],
            "total_unconnected_before_after": [qa_ab["drc_before"]["unconnected"], qa_ab["drc_after"]["unconnected"]],
            "drc_errors_before_after": [qa_ab["drc_before"]["errors"], qa_ab["drc_after"]["errors"]],
            "drc_shorts_after": qa_ab["drc_after"]["shorts"],
            "tracks_preserved_added_mod": [qa_ab["structural_diff"]["tracks"]["preserved"], qa_ab["structural_diff"]["tracks"]["added"], qa_ab["structural_diff"]["tracks"]["removed_or_modified"]],
            "vias_preserved_added_mod": [qa_ab["structural_diff"]["vias"]["preserved"], qa_ab["structural_diff"]["vias"]["added"], qa_ab["structural_diff"]["vias"]["removed_or_modified"]],
            "zones_filled": qa_ab["structural_diff"]["zones"]["after_filled"],
            "rules_identical": [qa_ab["structural_diff"]["rules_preserved"]["kicad_dru_identical"], qa_ab["structural_diff"]["rules_preserved"]["kicad_pro_identical"]],
            "qa_gate_passed": qa_ab["gate_passed"],
            "agent1_zyd_qa_status": qa_ab["agent1_diff_invocation"].get("overall_status"),
        },
        "mechanical_audits": mech_results,
        "easyeda_offline_control": (
            {
                "tool": easy_sum.get("tool"),
                "live_editor_control": easy_sum.get("live_editor_control"),
                "copper_persisted_to_pcb": easy_sum.get("copper_persisted_to_pcb"),
                "native_drc_executed": easy_sum.get("native_drc_executed"),
                "region_a": easy_sum.get("region_a"),
                "region_b": easy_sum.get("region_b"),
            }
            if easy_sum else None
        ),
    }
    (EVIDENCE / "benchmark_comparison_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("\n=== CONSOLIDATED SUMMARY ===")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    all_ok = qa_a["gate_passed"] and qa_b["gate_passed"] and qa_ab["gate_passed"] and app_a["passed"] and app_b["passed"]
    return 0 if all_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
