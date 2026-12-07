#!/usr/bin/env python3
"""
ZYD HALO EDA-03 — Phase A/B Isolated Experiments & Historical SNAP-0 Migration Runner.

Strictly read-only with respect to `research/INT-02/CR01-R5-R6-R2/`.
Executes:
  1. Manifest-locked `halo_eda_patch_v3` historical migration patches for `00_MASTER` `SNAP-0`
     (covering PCB1 `d43736d9`, PCB2 Variant A `7bb422ea`, AND rebuilt PCB2 Variant B `f2d4b2dc`
     so zero SHA bypass is ever needed regardless of 00/01 A0 adjudication).
  2. Isolated Phase A/B `HALO v3 SI/PI-Disciplined` routing experiments on PCB1 & PCB2 (zero
     legacy copper mutation, default 0.35/0.20mm through-vias, NO blind outer pours, NO thin
     power/ground daisy-chains) + full Blocker Map & Local Whitelist Proposal extraction.
  3. Isolated Sandbox What-If Local Whitelist experiment on PCB1 around `USB_DP/DM` & `XTAL_P/N`
     to quantify exact unlock gain for `00_MASTER` review.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

EDA03_ROOT = Path(__file__).resolve().parent.parent
EDA_ROOT = EDA03_ROOT.parent
REPO_ROOT = EDA03_ROOT.parents[2]
R2_ZIP = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"

sys.path.insert(0, str(EDA_ROOT / "tools"))
sys.path.insert(0, str(EDA_ROOT / "EDA-02" / "scripts"))
sys.path.insert(0, str(EDA03_ROOT / "tools"))

import halo_patch_engine_v3 as hp3  # noqa: E402
import halo_v3_sipi_router as hv3  # noqa: E402
import sipi_return_current_audit as sipi  # noqa: E402


def main() -> int:
    print(json.dumps({
        "status": "FAIL",
        "exit_code": 1,
        "engine_version": "3.2.2",
        "failure_code": "LEGACY_EXPERIMENT_RUNNER_DISABLED",
        "detail": (
            "Historical Phase A/B experiment runner `run_phase_ab_isolated_experiments.py` is disabled under "
            "HALO v3.2.0 (`V311-CLI-02`). Use governed `halo_patch_engine_v3.py` / `halo_v3_sipi_router.py` v3.2.0."
        ),
    }, indent=2))
    return 1


def _archived_phase_ab_main() -> int:
    snap0_dir = EDA03_ROOT / "candidates_snap0_historical_migration"
    exp_dir = EDA03_ROOT / "isolated_experiments"
    evid_dir = EDA03_ROOT / "evidence"
    snap0_dir.mkdir(parents=True, exist_ok=True)
    exp_dir.mkdir(parents=True, exist_ok=True)
    evid_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="eda03_ab_run_") as td:
        tdp = Path(td)
        with zipfile.ZipFile(R2_ZIP, "r") as zf:
            zf.extractall(tdp / "r2")

        hw_root = tdp / "r2/01_hardware_kicad"
        kproj = hw_root / "kicad_project"
        exec_kproj = tdp / "r2/06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project"

        pcb1_src = kproj / "PCB1_Right_Main_r6r2.kicad_pcb"
        pcb2_b_src = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"  # Variant B (f2d4b2dc)

        # Prepare separate clean project trees for Variant A and Variant B so sidecars & libs match 100%
        tree_a = tdp / "tree_var_a/01_hardware_kicad"
        shutil.copytree(hw_root, tree_a)
        shutil.copy2(exec_kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb", tree_a / "kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb")
        pcb1_a = tree_a / "kicad_project/PCB1_Right_Main_r6r2.kicad_pcb"
        pcb2_a = tree_a / "kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"

        # ---------------------------------------------------------------------
        # PART 1: Upgrade EDA-02 Historical Patches -> Manifest-Locked v3 for SNAP-0
        # ---------------------------------------------------------------------
        print("[1/4] Building & verifying manifest-locked v3 historical SNAP-0 migration patches ...")
        eda02_patches = EDA_ROOT / "EDA-02/patches"
        snap0_summary = {}

        for label, base_pcb, lib_r, v2_patch_name, out_patch_name in [
            ("PCB1_d43736d9", pcb1_a, tree_a, "PCB1_Right_Main_r6r2_halo_v2_incremental_patch.json", "PCB1_Right_Main_r6r2_snap0_migration_v3.json"),
            ("PCB2_VariantA_7bb422ea", pcb2_a, tree_a, "PCB2_Left_Sub_30mm_r6r2_halo_v2_incremental_patch.json", "PCB2_VariantA_7bb422ea_snap0_migration_v3.json"),
        ]:
            tmp_applied = tdp / f"{label}_v2_applied.kicad_pcb"
            # Apply legacy EDA-02 patch via v3 atomic engine, then re-export as full manifest-locked v3!
            r_v2 = hp3.apply_patch_v3(base_pcb, eda02_patches / v2_patch_name, tmp_applied, explicit_lib_root=lib_r)
            assert r_v2["status"] == "PASS", f"EDA-02 patch failed v3 gate on {label}: {r_v2}"
            v3_patch_p = snap0_dir / out_patch_name
            hp3.export_patch_v3(base_pcb, tmp_applied, v3_patch_p, f"SNAP0_HIST_MIGRATION_{label}", explicit_lib_root=lib_r)
            # Round-trip verify exported v3 patch!
            tmp_rt = tdp / f"{label}_v3_rt.kicad_pcb"
            r_v3 = hp3.apply_patch_v3(base_pcb, v3_patch_p, tmp_rt, explicit_lib_root=lib_r)
            assert r_v3["status"] == "PASS", f"Exported v3 patch failed round-trip on {label}: {r_v3}"
            # Also audit SI/PI of the historical EDA-02 patch honestly!
            drc_j = tdp / f"{label}_hist_drc.json"
            st_p = hp3.stage_isolated_project(tmp_rt, tdp / f"st_{label}", lib_r)
            hp3.run_native_drc_with_parity(st_p, hp3.probe_kicad_cli(), drc_j)
            sipi_h = sipi.audit_sipi_and_blockers("PCB1" if "PCB1" in label else "PCB2", base_pcb, tmp_rt, drc_j)
            snap0_summary[label] = {
                "patch_file": out_patch_name,
                "patch_sha256": hp3.sha256_file(v3_patch_p),
                "target_pcb_sha256": r_v3["hashes"]["target_pcb_sha256"],
                "drc_before_err_short_warn_unconn": r_v3["drc_before_err_short_warn_unconn"],
                "drc_after_err_short_warn_unconn": r_v3["drc_after_err_short_warn_unconn"],
                "refill_hashes": {
                    "pre": r_v3["hashes"]["cand_pre_refill_sha256"],
                    "post": r_v3["hashes"]["cand_post_refill_sha256"],
                },
                "honest_sipi_audit_note": {
                    "plane_discipline_status": sipi_h["plane_and_stackup_audit"]["status"],
                    "thin_power_daisy_violations": sipi_h["power_integrity_audit"]["thin_power_daisy_chain_violations"],
                    "high_speed_status": sipi_h["high_speed_and_rf_audit"]["status"],
                },
            }
            print(f"  OK {label}: {r_v3['drc_before_err_short_warn_unconn']} -> {r_v3['drc_after_err_short_warn_unconn']}")

        # ---------------------------------------------------------------------
        # PART 2: Run Isolated HALO v3 SI/PI-Disciplined Router on PCB1, PCB2-A, AND PCB2-B
        # ---------------------------------------------------------------------
        print("[2/4] Running isolated Phase A/B HALO v3 SI/PI-Disciplined Router (0 legacy mutations, TH via only) ...")
        exp_e1_summary = {}
        blocker_bundle = {}

        for label, bkey, src_pcb, lib_r in [
            ("PCB1_d43736d9", "PCB1", pcb1_a, tree_a),
            ("PCB2_VariantA_7bb422ea", "PCB2", pcb2_a, tree_a),
            ("PCB2_VariantB_f2d4b2dc", "PCB2", pcb2_b_src, hw_root),
        ]:
            wdir = tdp / f"run_v3_{label}"
            out_pcb = exp_dir / f"{label}_v3_sipi_isolated.kicad_pcb"
            saved_rep_p = exp_dir / f"{label}_v3_sipi_report.json"
            saved_patch_p = exp_dir / f"{label}_v3_sipi_isolated_patch.json"
            if out_pcb.exists() and saved_rep_p.exists() and saved_patch_p.exists():
                rep = json.loads(saved_rep_p.read_text(encoding="utf-8"))
                rep["candidate_patch_path"] = str(saved_patch_p)
                print(f"  [cached PASS] {label}")
            else:
                rep = hv3.run_halo_v3_sipi(bkey, src_pcb, out_pcb, wdir, fastroute_time_s=60, whitelist_path=None, explicit_lib_root=lib_r)
                assert rep["atomic_7gate_verification"]["status"] == "PASS", f"v3 failed gate on {label}: {rep['atomic_7gate_verification']}"
                shutil.copy2(rep["candidate_patch_path"], saved_patch_p)
                saved_rep_p.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

            # If this is PCB2 Variant B, also save its manifest-locked v3 patch into `candidates_snap0_historical_migration/`!
            if label == "PCB2_VariantB_f2d4b2dc":
                vb_patch_dst = snap0_dir / "PCB2_VariantB_f2d4b2dc_snap0_migration_v3.json"
                shutil.copy2(rep["candidate_patch_path"], vb_patch_dst)
                snap0_summary[label] = {
                    "patch_file": vb_patch_dst.name,
                    "patch_sha256": hp3.sha256_file(vb_patch_dst),
                    "target_pcb_sha256": rep["atomic_7gate_verification"]["hashes"]["target_pcb_sha256"],
                    "drc_before_err_short_warn_unconn": rep["atomic_7gate_verification"]["drc_before_err_short_warn_unconn"],
                    "drc_after_err_short_warn_unconn": rep["atomic_7gate_verification"]["drc_after_err_short_warn_unconn"],
                    "refill_hashes": rep["refill_hashes"],
                    "honest_sipi_audit_note": {
                        "plane_discipline_status": rep["sipi_and_blocker_audit"]["plane_and_stackup_audit"]["status"],
                        "thin_power_daisy_violations": rep["sipi_and_blocker_audit"]["power_integrity_audit"]["thin_power_daisy_chain_violations"],
                        "high_speed_status": rep["sipi_and_blocker_audit"]["high_speed_and_rf_audit"]["status"],
                    },
                }

            # (Already saved isolated experiment patch & full report JSON above)

            exp_e1_summary[label] = {
                "board": bkey,
                "target_pcb_sha256": rep["atomic_7gate_verification"]["hashes"]["target_pcb_sha256"],
                "output_pcb_sha256": rep["atomic_7gate_verification"]["hashes"]["committed_output_sha256"],
                "pre_refill_sha256": rep["refill_hashes"]["pre_refill_sha256"],
                "post_refill_sha256": rep["refill_hashes"]["post_refill_sha256"],
                "elapsed_s": rep["total_elapsed_s"],
                "drc_before_err_short_warn_unconn": rep["atomic_7gate_verification"]["drc_before_err_short_warn_unconn"],
                "drc_after_err_short_warn_unconn": rep["atomic_7gate_verification"]["drc_after_err_short_warn_unconn"],
                "applied": rep["atomic_7gate_verification"]["applied"],
                "plane_audit_status": rep["sipi_and_blocker_audit"]["plane_and_stackup_audit"]["status"],
                "thin_power_daisy_chain_violations": rep["sipi_and_blocker_audit"]["power_integrity_audit"]["thin_power_daisy_chain_violations"],
                "high_speed_and_rf": rep["sipi_and_blocker_audit"]["high_speed_and_rf_audit"],
                "unconnected_remaining_by_net": rep["sipi_and_blocker_audit"]["blocker_summary"]["unconnected_by_net"],
            }
            blocker_bundle[label] = rep["sipi_and_blocker_audit"]["blocker_summary"]
            print(
                f"  OK {label}: {rep['atomic_7gate_verification']['drc_before_err_short_warn_unconn']} -> "
                f"{rep['atomic_7gate_verification']['drc_after_err_short_warn_unconn']} | "
                f"plane={rep['sipi_and_blocker_audit']['plane_and_stackup_audit']['status']} | "
                f"thin_pwr_viol={len(rep['sipi_and_blocker_audit']['power_integrity_audit']['thin_power_daisy_chain_violations'])}"
            )

        # ---------------------------------------------------------------------
        # PART 3: Isolated Sandbox What-If Local Whitelist Test on PCB1 (USB/XTAL blockers)
        # ---------------------------------------------------------------------
        print("[3/4] Running isolated What-If local rip-up whitelist sandbox around USB/XTAL on PCB1 ...")
        usb_xtal_wl_tracks = [
            x for x in blocker_bundle["PCB1_d43736d9"]["proposed_local_ripup_whitelist"]
            if any(t in ("USB_DP", "USB_DM", "XTAL_P", "XTAL_N") for t in x["unlocks_priority_nets"])
        ][:12]
        whatif_summary = {"tested_whitelist_tracks": len(usb_xtal_wl_tracks), "tracks": usb_xtal_wl_tracks}
        if usb_xtal_wl_tracks:
            wl_json = tdp / "sandbox_whatif_wl.json"
            wl_json.write_text(json.dumps({
                "approval_id": "SANDBOX_WHATIF_EXP_E2_NOT_FOR_MASTER",
                "approved_by": "ISOLATED_EXPERIMENT_ONLY",
                "authorized_tracks": usb_xtal_wl_tracks,
                "authorized_vias": [],
            }, indent=2), encoding="utf-8")
            # Run quick priority A* on USB/XTAL after removing only those blocking segments to test if track rip-up alone suffices or if via wall / pinout ECO is also required!
            sb_stage = hp3.stage_isolated_project(pcb1_a, tdp / "sb_whatif", tree_a)
            pb = sb_stage.with_suffix(".kicad_pro").read_bytes()
            db = sb_stage.with_suffix(".kicad_dru").read_bytes()
            hv3.apply_authorized_whitelist_ripup(sb_stage, wl_json, pb, db)
            r_hs = hv3.route_selected_signal_nets_astar(
                sb_stage, "PCB1",
                allowed_nets={"USB_DP", "USB_DM", "XTAL_P", "XTAL_N"},
                forbidden_nets=hv3.PLANE_ONLY_RAILS,
                pro_bytes=pb, dru_bytes=db, max_states=150000,
            )
            whatif_summary["priority_hs_routed_after_track_ripup"] = r_hs["routed_nets"]
            whatif_summary["priority_hs_still_blocked_by_via_or_pad_wall"] = r_hs["failed_nets"]
            print("  What-If result:", whatif_summary["priority_hs_routed_after_track_ripup"], "still blocked:", whatif_summary["priority_hs_still_blocked_by_via_or_pad_wall"])

        # Save all structured evidence JSONs
        (evid_dir / "snap0_historical_migration_verification.json").write_text(json.dumps(snap0_summary, indent=2, ensure_ascii=False), encoding="utf-8")
        (evid_dir / "phase_ab_v3_sipi_isolated_summary.json").write_text(json.dumps(exp_e1_summary, indent=2, ensure_ascii=False), encoding="utf-8")
        (evid_dir / "phase_ab_blocker_map_and_whitelist_proposal.json").write_text(json.dumps({"blockers": blocker_bundle, "whatif_usb_xtal_sandbox": whatif_summary}, indent=2, ensure_ascii=False), encoding="utf-8")
        print("[4/4] Saved all Phase A/B isolated experiment & blocker map evidence JSONs.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
