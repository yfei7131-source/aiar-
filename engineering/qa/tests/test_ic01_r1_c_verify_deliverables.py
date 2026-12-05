"""Regression tests verifying IC01-R1-C-VERIFY-01 independent QA deliverables, verdicts, and hash integrity."""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

QA_DIR = Path(__file__).resolve().parents[1]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestIC01R1CVerifyDeliverables(unittest.TestCase):
    def test_pinned_commits_verdicts_and_governance(self) -> None:
        adm = json.loads((QA_DIR / "IC01_R1C_QA_ADMISSION.json").read_text(encoding="utf-8"))
        eda = json.loads((QA_DIR / "IC01_R1C_EDA_V320_ADMISSION.json").read_text(encoding="utf-8"))
        hw = json.loads((QA_DIR / "IC01_R1C_MASTER_HARDWARE_AUDIT.json").read_text(encoding="utf-8"))
        pwr = json.loads((QA_DIR / "IC01_R1C_POWER_FOUR_BATTERY_REVIEW.json").read_text(encoding="utf-8"))

        # Exact pinned commits
        self.assertEqual(adm["pinned_inputs"]["central_management_main"], "c07bf949cba802f962a12e9d8d50810e81f4612f")
        self.assertEqual(adm["pinned_inputs"]["master_fixed_input"]["commit"], "8e0a2cee97a2b8948fa9090ac93d2801814a4d3d")
        self.assertEqual(adm["pinned_inputs"]["eda_fixed_input"]["commit"], "31a86f31a53f2a55c82ee5f02b943a0acd9f0c0a")
        self.assertEqual(eda["target_under_test"]["pinned_commit"], "31a86f31a53f2a55c82ee5f02b943a0acd9f0c0a")
        self.assertEqual(hw["pinned_master_commit"], "8e0a2cee97a2b8948fa9090ac93d2801814a4d3d")
        self.assertEqual(pwr["pinned_master_commit"], "8e0a2cee97a2b8948fa9090ac93d2801814a4d3d")

        # Separate explicit verdicts in PASS / REWORK / BLOCKED
        allowed = {"PASS", "REWORK", "BLOCKED"}
        hw_v = adm["explicit_acceptance_verdicts"]["hardware_signoff_verdict"]
        eda_v = adm["explicit_acceptance_verdicts"]["eda_admission_verdict"]
        self.assertIn(hw_v, allowed)
        self.assertIn(eda_v, allowed)
        self.assertEqual(hw_v, "REWORK")
        self.assertEqual(eda_v, "REWORK")
        self.assertEqual(adm["explicit_acceptance_verdicts"]["snap1_release_status"], "BLOCKED")
        self.assertEqual(adm["explicit_acceptance_verdicts"]["eda_production_deployment_status"], "BLOCKED")
        self.assertEqual(eda["eda_admission_verdict"], eda_v)
        self.assertEqual(hw["hardware_signoff_verdict"], hw_v)

        # Governance redlines strictly preserved
        gov = adm["governance_preservation"]
        self.assertFalse(gov["modified_master_formal_hardware"])
        self.assertFalse(gov["modified_eda_source_code"])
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
        adm = json.loads((QA_DIR / "IC01_R1C_QA_ADMISSION.json").read_text(encoding="utf-8"))
        idx = adm["deliverables_index"]
        for fname, rel in [
            ("IC01_R1C_EDA_V320_ADMISSION.json", "IC01_R1C_EDA_V320_ADMISSION.json"),
            ("IC01_R1C_MASTER_HARDWARE_AUDIT.json", "IC01_R1C_MASTER_HARDWARE_AUDIT.json"),
            ("IC01_R1C_POWER_FOUR_BATTERY_REVIEW.json", "IC01_R1C_POWER_FOUR_BATTERY_REVIEW.json"),
            ("IC01_R1C_VERIFY_01_NATIVE_LOG.txt", "evidence/IC01_R1C_VERIFY_01_NATIVE_LOG.txt"),
        ]:
            self.assertEqual(_sha256(QA_DIR / rel), idx[fname]["sha256"], f"SHA-256 mismatch for {fname}")

    def test_eda_v320_hardware_and_spice_evidence_consistency(self) -> None:
        eda = json.loads((QA_DIR / "IC01_R1C_EDA_V320_ADMISSION.json").read_text(encoding="utf-8"))
        self.assertEqual(eda["vendor_41_native_test_reexecution"]["historical_22_suite"]["passed_count"], 22)
        self.assertEqual(eda["vendor_41_native_test_reexecution"]["v320_19_suite"]["passed_count"], 19)
        self.assertFalse(eda["native_environment"]["production_trust_root_present"])
        adv = {t["test_id"]: t for t in eda["independent_adversarial_tests"]}
        self.assertTrue(adv["QA-V320-02_PATH_OMISSION_ESCALATION_OVERWRITES_FORMAL_MASTER_PCB"]["formal_master_pcb_overwritten_in_place"])
        self.assertEqual(adv["QA-V320-02_PATH_OMISSION_ESCALATION_OVERWRITES_FORMAL_MASTER_PCB"]["actual_exit_code"], 0)
        self.assertTrue(adv["QA-V320-03_UNAUTHENTICATED_HARNESS_SIBLING_WT_AND_AUX_OUT_WRITES"]["subchecks"]["eda02_harness_force_refill_on_formal_master_mutated_without_auth"])
        self.assertTrue(adv["QA-V320-03_UNAUTHENTICATED_HARNESS_SIBLING_WT_AND_AUX_OUT_WRITES"]["subchecks"]["freeze_manifest_out_overwrote_contracts_baseline_lock"])
        self.assertTrue(adv["QA-V320-05_MULTIFILE_TRANSACTION_ROLLBACK_AND_CRASH_RECOVERY"]["security_control_passed"])

        hw = json.loads((QA_DIR / "IC01_R1C_MASTER_HARDWARE_AUDIT.json").read_text(encoding="utf-8"))
        self.assertEqual(hw["kicad9_native_totals_8e0a"]["footprints"], 314)
        self.assertEqual(hw["kicad9_native_totals_8e0a"]["tracks"], 303)
        self.assertEqual(hw["kicad9_native_totals_8e0a"]["vias"], 17)
        self.assertEqual(hw["kicad9_native_totals_8e0a"]["drc_errors"], 0)
        self.assertEqual(hw["kicad9_native_totals_8e0a"]["drc_warnings"], 149)
        self.assertEqual(hw["kicad9_native_totals_8e0a"]["drc_unconnected"], 732)
        self.assertEqual(hw["kicad9_native_totals_8e0a"]["erc_errors"], 0)
        self.assertEqual(hw["kicad9_native_totals_8e0a"]["erc_warnings"], 0)
        self.assertEqual(hw["copper_diff_ab28_to_8e0a_forensic_audit"]["totals"]["total_tracks_delta"], -673)
        self.assertEqual(hw["copper_diff_ab28_to_8e0a_forensic_audit"]["totals"]["total_vias_delta"], -100)
        self.assertEqual(hw["surviving_17_vias_vip_and_pofv_audit"]["center_inside_smd_pad_count"], 11)
        defect_ids = {d["defect_id"] for d in hw["confirmed_hardware_defects"]}
        for req in ("HW-PIN-01", "HW-PIN-02", "HW-PIN-03", "HW-PIN-04", "HW-PIN-05", "HW-DRU-01", "HW-DOC-01"):
            self.assertIn(req, defect_ids)

        pwr = json.loads((QA_DIR / "IC01_R1C_POWER_FOUR_BATTERY_REVIEW.json").read_text(encoding="utf-8"))
        self.assertEqual(pwr["portability_audit"]["hardcoded_host_path_hits_in_cir_and_lib"], 0)
        self.assertFalse(pwr["governance_preservation"]["d08_b_approved_by_qa"])
        self.assertAlmostEqual(
            pwr["master_7_netlists_independent_repro"]["t01_orig_m09_tb3a_preserved"]["meas"]["orig_nts4101_vout_rec"],
            2.329902,
            places=5,
        )
        self.assertLess(
            pwr["mw_400_vs_450_conflict_audit"]["key_measurements_reproduced"]["PACK142_4c_450mW_v3v3_min_V"],
            3.0,
        )
        self.assertGreater(
            pwr["mw_400_vs_450_conflict_audit"]["key_measurements_reproduced"]["PACK142_4c_400mW_nom_v3v3_min_V"],
            3.0,
        )


if __name__ == "__main__":
    unittest.main()
