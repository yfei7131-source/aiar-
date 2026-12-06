#!/usr/bin/env python3
"""Targeted IC01-R1-G-01 (01_QA) deliverable integrity & governance regression tests."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent


class TestIC01R1GDeliverables(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.signoff = json.loads((BASE / "SIGNOFF.json").read_text(encoding="utf-8"))
        cls.defects = json.loads((BASE / "R1G_DEFECT_MATRIX.json").read_text(encoding="utf-8"))
        cls.copper = json.loads((BASE / "R1G_COPPER_WHITELIST_APPROVAL_MATRIX.json").read_text(encoding="utf-8"))
        cls.evidence = json.loads((BASE / "R1G_VERIFICATION_EVIDENCE.json").read_text(encoding="utf-8"))

    def test_01_signoff_and_pinned_inputs(self) -> None:
        self.assertEqual(self.signoff["task_id"], "IC01-R1-G-01")
        self.assertEqual(self.signoff["window"], "01_QA")
        self.assertEqual(self.signoff["verdict"], "REWORK_REQUIRED_SNAP1_REMAINS_BLOCKED")
        ic = self.signoff["input_commits"]
        self.assertEqual(ic["central_task_plan"], "416883f0c920d648fd0afc3ff4f391437473041a")
        self.assertEqual(ic["fixed_master"], "32aa4c89694ee1cde41ece02cd264523a6ecfe06")
        self.assertEqual(ic["fixed_fw"], "329b4a60ae3851d9345cb4744887153e38ed91ac")
        self.assertEqual(ic["qa_starting_head"], "bbb89bd6053854618cdcb22d39d3e9f0dfaeba95")
        for p in self.signoff["evidence_paths"]:
            self.assertTrue((BASE / Path(p).name).exists(), f"Missing evidence file {p}")

    def test_02_track1_cmrr_counterexample_not_passed(self) -> None:
        by_id = {d["defect_id"]: d for d in self.defects["defects"]}
        cmrr = by_id["R1F-HW-CMRR-01"]
        self.assertEqual(cmrr["verdict"], "REWORK")
        t1 = self.evidence["track1_r1f_hw_cmrr_01"]
        self.assertGreater(t1["master_repro"]["f01_key_meas"]["stress_cmrr_hi_vsys_rise"], 3.10)
        self.assertLess(t1["qa_high_gain_5e5_artifact_audit"]["gain_5e5_results"]["stress_cmrr_lo"]["vsys_fall_V"], 3.05)
        self.assertGreater(t1["qa_high_gain_5e5_artifact_audit"]["gain_5e5_results"]["stress_cmrr_hi"]["vsys_rise_V"], 3.10)
        # Verify 3.12V release still passes and historical baselines preserved
        self.assertTrue(t1["qa_independent_cmrr_sweep"]["corners"]["qa_c4_cmrr50_1v8_hi"]["release_3p12_pass"])
        hist = t1["preserved_f03_and_historical_baselines"]
        self.assertAlmostEqual(hist["original_m09_recovery_V"], 2.330011, places=6)
        self.assertEqual(hist["t02_status"], "OPEN_PRESERVED")
        self.assertEqual(hist["d08b_status"], "UNAPPROVED_PRESERVED")

    def test_03_track2_copper_whitelist_12obj_and_zero_formal_edit(self) -> None:
        self.assertFalse(self.copper["formal_copper_integrity"]["formal_pcbs_modified_by_qa"])
        self.assertTrue(self.copper["formal_copper_integrity"]["formal_pcb_sha256_verified_identical"])
        self.assertEqual(self.copper["formal_copper_integrity"]["totals"], {"footprints": 338, "tracks": 95, "vias": 3})
        objs = self.copper["per_object_approval_matrix"]
        self.assertEqual(len(objs), 12)
        self.assertEqual(sum(1 for o in objs if o["object_type"] == "PCB_VIA"), 3)
        self.assertEqual(sum(1 for o in objs if o["object_type"] == "PCB_TRACK"), 9)
        self.assertTrue(all(o["sha256_verified_against_master_whitelist"] and o["locked"] is False for o in objs))
        for bn in ("PCB1", "PCB2"):
            zd = self.copper["isolated_copy_before_after_drc"][bn]["zero_drift_non_whitelisted"]
            self.assertTrue(zd["footprints_identical"])
            self.assertTrue(zd["non_whitelisted_tracks_identical"])
            self.assertTrue(zd["non_whitelisted_vias_identical"])
            self.assertEqual(zd["remaining_vias_count"], 0)
            self.assertEqual(self.copper["isolated_copy_before_after_drc"][bn]["drc_after"]["errors"], 0)
        self.assertEqual(self.copper["negative_counterexample_3via_only_deletion"]["PCB1"]["drc_after_dangling_tracks"], 2)
        self.assertEqual(self.copper["negative_counterexample_3via_only_deletion"]["PCB2"]["drc_after_dangling_tracks"], 5)
        self.assertEqual(self.copper["prohibited_and_historical_governance_records"]["dogbone_30p425_0p950"]["status"], "PROHIBITED_PERMANENTLY")
        self.assertEqual(
            self.copper["prohibited_and_historical_governance_records"]["historical_xtal_p_e9140517"]["governance_ruling"],
            "RECORDED_HISTORICAL_UNAUTHORIZED_DELETION_NO_RETROACTIVE_AUTHORIZATION",
        )

    def test_04_track3_fw_counterexamples_and_rework(self) -> None:
        by_id = {d["defect_id"]: d for d in self.defects["defects"]}
        for did in ("R1G-FW-OCV-01", "R1G-FW-OCV-02", "R1G-FW-PERSIST-01", "R1G-FW-DOC-01"):
            self.assertEqual(by_id[did]["verdict"], "REWORK")
        t3 = self.evidence["track3_fw_bq27427_ocv_and_persist"]
        self.assertEqual(t3["fw_r1f_affected_test_repro"]["run_rc"], 0)
        self.assertEqual(t3["qa_adversarial_counterexamples"]["run_rc"], 0)
        self.assertIn("QA_R1G_TRACK3_COUNTEREXAMPLES_REPRODUCED: 6/6", t3["qa_adversarial_counterexamples"]["stdout"])
        self.assertFalse(t3["esp32s3_real_persist_driver_binding_present"])

    def test_05_governance_redlines_preserved(self) -> None:
        gov = self.signoff["preserved_formal_governance_baseline"]
        self.assertEqual(gov["snap1_status"], "BLOCKED")
        self.assertEqual(gov["release_guard"], "NOT FROZEN / NOT FOR FAB")
        self.assertIn("6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED", gov["formal_38_gates"])
        self.assertEqual(self.signoff["defect_verdicts"]["DEC-06-FORMAL-COPPER-CLEANUP-EXECUTION"], "BLOCKED")
        self.assertEqual(self.signoff["defect_verdicts"]["PHYSICAL-AND-GOVERNANCE-BLOCKERS"], "BLOCKED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
