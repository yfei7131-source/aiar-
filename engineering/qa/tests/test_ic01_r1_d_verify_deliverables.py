"""Regression tests verifying IC01-R1-D-VERIFY-01 independent QA deliverables, verdicts, and hash integrity."""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

QA_DIR = Path(__file__).resolve().parents[1]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestIC01R1DVerifyDeliverables(unittest.TestCase):
    def test_pinned_commits_verdicts_and_governance(self) -> None:
        adm = json.loads((QA_DIR / "IC01_R1D_QA_ADMISSION.json").read_text(encoding="utf-8"))
        m01 = json.loads((QA_DIR / "IC01_R1D_M01_HARDWARE_AUDIT.json").read_text(encoding="utf-8"))
        m02 = json.loads((QA_DIR / "IC01_R1D_M02_POWER_SPICE_AUDIT.json").read_text(encoding="utf-8"))
        m03 = json.loads((QA_DIR / "IC01_R1D_M03_EDA_V321_SECURITY_AUDIT.json").read_text(encoding="utf-8"))

        # Exact pinned commits
        self.assertEqual(adm["pinned_inputs"]["central_management_main"], "5598c9f9df619263907b5635363e2d331b556205")
        self.assertEqual(adm["pinned_inputs"]["master_fixed_input"]["commit"], "3d4ce32749dae698642bde1d545bfbd4ad7fc2ce")
        self.assertEqual(adm["pinned_inputs"]["eda_fixed_input"]["commit"], "559e12ecc35332fe2aa43de611537e917a9f1519")
        self.assertEqual(m01["pinned_master_commit"], "3d4ce32749dae698642bde1d545bfbd4ad7fc2ce")
        self.assertEqual(m02["pinned_master_commit"], "3d4ce32749dae698642bde1d545bfbd4ad7fc2ce")
        self.assertEqual(m03["target_under_test"]["pinned_commit"], "559e12ecc35332fe2aa43de611537e917a9f1519")

        # Separate verdicts
        verdicts = adm["explicit_acceptance_verdicts"]
        self.assertEqual(verdicts["hardware_signoff_verdict"], "REWORK")
        self.assertEqual(verdicts["snap1_release_status"], "BLOCKED")
        self.assertEqual(verdicts["power_model_verdict"], "REWORK")
        self.assertEqual(
            verdicts["eda_verdicts"],
            {
                "CODE": "REWORK",
                "ISOLATED_TEST": "CONDITIONAL",
                "DEPLOYMENT": "BLOCKED",
                "QA_ADMISSION": "BLOCKED",
            },
        )
        for k, v in verdicts["eda_verdicts"].items():
            self.assertEqual(m03["separate_verdicts"][k], v)

        # Governance redlines preserved
        gov = adm["governance_preservation"]
        self.assertFalse(gov["modified_master_formal_hardware"])
        self.assertFalse(gov["modified_eda_source_code"])
        self.assertFalse(gov["modified_production_trust_root"])
        self.assertFalse(gov["d08_b_approved"])
        self.assertFalse(gov["t02_closed"])
        self.assertFalse(gov["snap1_released"])
        self.assertFalse(gov["formal_pcb_routing_started"])
        self.assertFalse(gov["design_frozen_or_fab_released"])
        self.assertEqual(
            gov["historical_38_gates_preserved_unmodified"],
            {"total": 38, "PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1},
        )

    def test_cross_file_sha256_bindings(self) -> None:
        adm = json.loads((QA_DIR / "IC01_R1D_QA_ADMISSION.json").read_text(encoding="utf-8"))
        idx = adm["deliverables_index"]
        for fname, rel in [
            ("IC01_R1D_M01_HARDWARE_AUDIT.json", "IC01_R1D_M01_HARDWARE_AUDIT.json"),
            ("IC01_R1D_M02_POWER_SPICE_AUDIT.json", "IC01_R1D_M02_POWER_SPICE_AUDIT.json"),
            ("IC01_R1D_M03_EDA_V321_SECURITY_AUDIT.json", "IC01_R1D_M03_EDA_V321_SECURITY_AUDIT.json"),
            ("IC01_R1D_UNIFIED_DEFECT_MATRIX.json", "IC01_R1D_UNIFIED_DEFECT_MATRIX.json"),
            ("IC01_R1D_VERIFY_01_NATIVE_LOG.txt", "evidence/IC01_R1D_VERIFY_01_NATIVE_LOG.txt"),
        ]:
            p = QA_DIR / rel
            self.assertEqual(_sha256(p), idx[fname]["sha256"], f"SHA-256 mismatch for {fname}")
            self.assertEqual(p.stat().st_size, idx[fname]["bytes"], f"Byte-size mismatch for {fname}")

    def test_m01_m02_m03_evidence_and_unified_defect_matrix(self) -> None:
        m01 = json.loads((QA_DIR / "IC01_R1D_M01_HARDWARE_AUDIT.json").read_text(encoding="utf-8"))
        self.assertEqual(m01["kicad9_native_totals_3d4c"]["footprints"], 330)
        self.assertEqual(m01["kicad9_native_totals_3d4c"]["tracks"], 96)
        self.assertEqual(m01["kicad9_native_totals_3d4c"]["vias"], 3)
        self.assertEqual(m01["kicad9_native_totals_3d4c"]["drc_errors"], 0)
        self.assertEqual(m01["kicad9_native_totals_3d4c"]["drc_warnings"], 188)
        self.assertEqual(m01["kicad9_native_totals_3d4c"]["drc_unconnected"], 796)
        self.assertEqual(m01["copper_diff_forensic_summary_8e0a_to_3d4c"]["tracks_removed_uuid"], 212)
        self.assertEqual(m01["copper_diff_forensic_summary_8e0a_to_3d4c"]["tracks_added_uuid"], 5)
        self.assertEqual(m01["copper_diff_forensic_summary_8e0a_to_3d4c"]["vias_removed_uuid"], 14)
        self.assertEqual(m01["surviving_vias_and_vip_audit"]["center_in_smd_pad_vip_count"], 1)
        self.assertEqual(m01["strict_defect_category_separation"]["isolated_copper_islands"], 0)

        m02 = json.loads((QA_DIR / "IC01_R1D_M02_POWER_SPICE_AUDIT.json").read_text(encoding="utf-8"))
        self.assertEqual(m02["portability_audit"]["hardcoded_host_path_hits"], 0)
        self.assertEqual(m02["delivered_t07_waveform_and_native_repro"]["waveform_rows"], 9362)
        self.assertEqual(m02["delivered_t07_waveform_and_native_repro"]["t07_native_ngspice42_repro"]["returncode"], 0)
        inc02 = m02["qa_independent_incremental_ngspice_verification"]["INC02_true_to_pcb_split_load_counterexample"]["meas"]
        self.assertLess(inc02["split3p0_v3v3_min_V"], 3.0)
        self.assertLess(inc02["split3p5_v3v3_min_V"], 3.0)
        inc03 = m02["qa_independent_incremental_ngspice_verification"]["INC03_u19_comparator_threshold_and_hysteresis"]["meas"]
        self.assertLess(inc03["vsys_trip_fall"], 3.0)
        inc04r = m02["qa_independent_incremental_ngspice_verification"]["INC04R_1cell_100mw_vs_120mw_conflict_resolution"]["meas"]
        self.assertGreater(inc04r["c100_nom_v3v3_min"], 3.0)
        self.assertGreater(inc04r["c100_aged_v3v3_min"], 3.0)
        self.assertLess(inc04r["c120_nom_v3v3_min"], 3.0)
        self.assertLess(inc04r["c120_aged_v3v3_min"], 3.0)

        m03 = json.loads((QA_DIR / "IC01_R1D_M03_EDA_V321_SECURITY_AUDIT.json").read_text(encoding="utf-8"))
        self.assertEqual(m03["delivered_48_test_mapping_and_native_reexecution"]["total_passed"], 48)
        self.assertTrue(
            m03["qa_independent_adversarial_probes_r1d"]["QA_D_04_legacy_helper_api_write_surface"]["evidence"][
                "add_board_aware_inner_planes_and_stitch_mutated_formal_master_pcb"
            ]
        )
        self.assertTrue(
            m03["qa_independent_adversarial_probes_r1d"]["QA_D_05_symlink_parent_swap_race_and_prod_fail_closed"]["evidence"][
                "production_fail_closed_rc3"
            ]
        )
        self.assertTrue(
            m03["qa_independent_adversarial_probes_r1d"]["QA_D_05_symlink_parent_swap_race_and_prod_fail_closed"]["evidence"][
                "symlink_parent_swap_blocked"
            ]
        )

        mx = json.loads((QA_DIR / "IC01_R1D_UNIFIED_DEFECT_MATRIX.json").read_text(encoding="utf-8"))
        req_cols = {
            "defect_id",
            "pinned_input",
            "actual_test_entrypoint",
            "criterion",
            "result",
            "evidence_path",
            "severity",
            "owner",
            "minimal_rework_scope",
        }
        ids = set()
        for row in mx["defects"]:
            self.assertTrue(req_cols.issubset(row.keys()))
            for col in req_cols:
                self.assertTrue(str(row[col]).strip(), f"Empty {col} on {row.get('defect_id')}")
            ids.add(row["defect_id"])
        for must_have in (
            "R1D-HW-SHED-01",
            "R1D-PWR-1C-01",
            "R1D-PWR-GOV-01",
            "HW-DOC-01",
            "R1D-GOV-COPPER-01",
            "V321-API-01",
            "V321-FS-01",
            "V321-DEPLOY-01",
            "HW-PIN-01",
            "HW-PIN-02",
            "HW-PIN-03",
            "HW-PIN-04",
            "HW-PIN-05",
            "HW-DRU-01",
        ):
            self.assertIn(must_have, ids)


if __name__ == "__main__":
    unittest.main()
