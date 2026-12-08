"""Regression tests verifying IC01-R1-E-VERIFY-01 QA_SIGNOFF contract, defect matrix, and evidence integrity."""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

QA_DIR = Path(__file__).resolve().parents[1]
ALLOWED_STATUS = {"PASS", "CONDITIONAL", "REWORK", "BLOCKED", "NOT_RUN"}


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class TestIC01R1EVerifyDeliverables(unittest.TestCase):
    def test_qa_signoff_contract_and_enum(self) -> None:
        so = json.loads((QA_DIR / "QA_SIGNOFF.json").read_text(encoding="utf-8"))
        required_top = {
            "task_id",
            "window",
            "input_commits",
            "input_sha256",
            "verified_items",
            "closed_defects",
            "remaining_defects",
            "owner_approval_required",
            "physical_blockers",
            "evidence_paths",
            "verdict",
        }
        self.assertTrue(required_top.issubset(so.keys()))
        self.assertEqual(so["task_id"], "IC01-R1-E-VERIFY-01")
        self.assertEqual(so["window"], "01_QA")
        self.assertIn(so["verdict"], ALLOWED_STATUS)
        self.assertEqual(so["verdict"], "REWORK")

        # Exact pinned commits
        ic = so["input_commits"]
        self.assertEqual(ic["central_main"], "de52b85c692e99032b35f07d925fa1a0b67c61f8")
        self.assertEqual(ic["master_r1e"], "67e2810503ec2b385ebcaf5bdb4c1f163d13fdb4")
        self.assertEqual(ic["master_r1d_compared"], "3d4ce32749dae698642bde1d545bfbd4ad7fc2ce")
        self.assertEqual(ic["eda_v322"], "215e90f86ca5869c6278d7cc8cea434b7d8d9e04")

        # Every verified_item strictly conforms to 5-key contract & allowed enum
        req_item_keys = {"item_id", "expected", "actual", "status", "evidence"}
        self.assertGreaterEqual(len(so["verified_items"]), 10)
        for it in so["verified_items"]:
            self.assertTrue(req_item_keys.issubset(it.keys()))
            self.assertIn(it["status"], ALLOWED_STATUS)
            for k in req_item_keys:
                self.assertTrue(str(it[k]).strip())

        # Four-axis EDA verdicts & governance preservation
        tv = so["track_verdicts"]
        self.assertEqual(tv["eda_v322_code_verification"], "PASS")
        self.assertEqual(tv["eda_v322_isolated_test_tri_fs"], "PASS")
        self.assertEqual(tv["eda_v322_production_deployment"], "BLOCKED")
        self.assertEqual(tv["eda_v322_formal_target_auth_and_qa_admission"], "BLOCKED")
        self.assertEqual(tv["snap1_release"], "BLOCKED")

        gov = so["governance_preservation"]
        self.assertFalse(gov["modified_formal_engineering"])
        self.assertFalse(gov["deployed_production_trust_root"])
        self.assertFalse(gov["d08_b_approved"])
        self.assertFalse(gov["t02_closed"])
        self.assertFalse(gov["snap1_released"])
        self.assertFalse(gov["formal_pcb_routing_started"])
        self.assertEqual(
            gov["historical_38_gates_preserved_unmodified"],
            {"total": 38, "PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1},
        )

    def test_cross_file_sha256_and_19_defect_matrix(self) -> None:
        so = json.loads((QA_DIR / "QA_SIGNOFF.json").read_text(encoding="utf-8"))
        bmap = so["bound_deliverable_sha256"]
        for fname, rel in [
            ("R1E_INDEPENDENT_DEFECT_MATRIX.json", "R1E_INDEPENDENT_DEFECT_MATRIX.json"),
            ("R1E_OWNER_DECISION_RECOMMENDATIONS.json", "R1E_OWNER_DECISION_RECOMMENDATIONS.json"),
            ("IC01_R1E_NATIVE_TEST_LOG.txt", "evidence/ic01_r1e/IC01_R1E_NATIVE_TEST_LOG.txt"),
            ("IC01_R1E_NATIVE_RAW_RESULTS.json", "evidence/ic01_r1e/IC01_R1E_NATIVE_RAW_RESULTS.json"),
            ("IC01_R1E_PCB_COPPER_DIFF_3D4C_TO_67E2.json", "evidence/ic01_r1e/IC01_R1E_PCB_COPPER_DIFF_3D4C_TO_67E2.json"),
        ]:
            p = QA_DIR / rel
            self.assertEqual(_sha256(p), bmap[fname]["sha256"])
            self.assertEqual(p.stat().st_size, bmap[fname]["bytes"])

        mx = json.loads((QA_DIR / "R1E_INDEPENDENT_DEFECT_MATRIX.json").read_text(encoding="utf-8"))
        self.assertEqual(len(mx["defects"]), 19)
        by_id = {d["defect_id"]: d for d in mx["defects"]}
        self.assertEqual(by_id["V321-API-01"]["status"], "PASS")
        self.assertEqual(by_id["V321-FS-01"]["status"], "PASS")
        self.assertEqual(by_id["R1D-PWR-1C-01"]["status"], "PASS")
        self.assertEqual(by_id["R1D-HW-SHED-01"]["status"], "REWORK")
        self.assertEqual(by_id["HW-DOC-01"]["status"], "REWORK")
        self.assertEqual(by_id["R1D-GOV-COPPER-01"]["status"], "REWORK")
        self.assertEqual(by_id["R1D-PWR-GOV-01"]["status"], "BLOCKED")
        self.assertEqual(by_id["V321-DEPLOY-01"]["status"], "BLOCKED")

    def test_m01_m02_m03_key_native_evidence(self) -> None:
        raw = json.loads((QA_DIR / "evidence/ic01_r1e/IC01_R1E_NATIVE_RAW_RESULTS.json").read_text(encoding="utf-8"))
        diff = json.loads((QA_DIR / "evidence/ic01_r1e/IC01_R1E_PCB_COPPER_DIFF_3D4C_TO_67E2.json").read_text(encoding="utf-8"))

        # M01
        self.assertEqual(raw["m01_ngspice42"]["portability_host_hits"], [])
        self.assertFalse(raw["m01_ngspice42"]["e03_uses_uic"])
        self.assertLess(raw["m01_ngspice42"]["e01_key_meas"]["max10_lo_vsys_fall"], 3.05)
        self.assertGreater(raw["m01_ngspice42"]["e01_key_meas"]["max10_hi_vsys_rise"], 3.10)
        self.assertLess(raw["m01_ngspice42"]["qa_stacked_guaranteed_corners_25c"]["rec_gt_end"], 0.1)

        # M02
        self.assertEqual(diff["totals_67e2"]["footprints"], 337)
        self.assertEqual(diff["totals_67e2"]["tracks"], 95)
        self.assertEqual(diff["totals_67e2"]["vias"], 3)
        self.assertEqual(diff["totals_67e2"]["drc_errors"], 0)
        self.assertEqual(diff["totals_67e2"]["drc_warnings"], 196)
        self.assertEqual(diff["totals_67e2"]["drc_unconnected"], 812)
        self.assertEqual(
            diff["xtal_p_deleted_segment_forensics"]["exact_evidence"]["track"]["uuid"],
            "e9140517-3bd9-47d8-b74c-8d4c3526cb41",
        )
        self.assertEqual(
            diff["isolated_dogbone_feasibility_audit"]["master_literal_proposal_pcb1_30p425_0p950_fcu"][
                "drc_after_literal_fcu_stub"
            ]["errors"],
            3,
        )

        # M03 tri-FS
        m03 = raw["m03_eda_v322_tri_fs"]
        self.assertTrue(m03["canonical_git_blob_12_of_12_match_qa_handoff"])
        self.assertEqual(m03["runtime_private_key_static_hits"], [])
        self.assertEqual(m03["fs_1_real_wsl2_ext4"]["verdict"], "PASS")
        self.assertEqual(m03["fs_2_real_wsl2_drvfs"]["verdict"], "PASS")
        self.assertEqual(m03["fs_3_real_native_windows_ntfs"]["verdict"], "PASS")
        self.assertTrue(m03["fs_3_real_native_windows_ntfs"]["win_suite_refuses_posix_substitution_rc3"])


if __name__ == "__main__":
    unittest.main()
