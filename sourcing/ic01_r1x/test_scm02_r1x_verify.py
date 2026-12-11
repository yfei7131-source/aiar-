#!/usr/bin/env python3
"""
Portable verification suite for ZYD HALO | INT-02 / IC01-R1-X-05 (05 SCM).
Works identically inside the git worktree AND inside an isolated extracted ZIP.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def load_json(name: str):
    return json.loads((BASE_DIR / name).read_text(encoding="utf-8"))


class TestIC01R1X05SCM(unittest.TestCase):
    def test_01_required_deliverables_and_5_pdfs_exist(self):
        required = [
            "FIXED_INPUT_INDEX.json",
            "X0_K2_BOM_AND_SUPPLY_LEDGER.json",
            "X0_K2_BOM_AND_SUPPLY_LEDGER.csv",
            "X1_K2_CASH_COST_SCENARIOS.json",
            "X2_RFQ_EVIDENCE.json",
            "IC01_R1X_RFQ_01_TO_05_DISPATCH_PACK.md",
            "GATE_AND_DEFECT_MATRIX.json",
            "SIGNOFF.json",
            "SCM_R1X_EXECUTIVE_REPORT.md",
            "README.md",
            "scm02_r1x_k2_engine.py",
            "test_scm02_r1x_verify.py",
            "evidence_pdfs/TI_TLV9002_SBOS833.pdf",
            "evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
            "evidence_pdfs/TI_OPA2333P_SBOS908A.pdf",
            "evidence_pdfs/TI_TPS3808_SBVS050.pdf",
            "evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
        ]
        for rel in required:
            self.assertTrue((BASE_DIR / rel).exists(), f"Missing deliverable: {rel}")

    def test_02_fixed_input_index_and_5_pdf_hashes(self):
        idx = load_json("FIXED_INPUT_INDEX.json")
        self.assertEqual(idx["task_id"], "IC01-R1-X-05")
        self.assertEqual(idx["central_r1x_commit"], "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11")
        self.assertEqual(idx["fixed_scm_parent_commit"], "3b629ff2eb093cc6fae2e6f43a5cfb91e4f470ab")
        self.assertEqual(idx["fixed_00_r1w_commit"], "f622db77cc5403b9196087eaa0163da0236c3ec5")
        self.assertFalse(idx["dynamic_r1x_00_04_consumed"])
        self.assertFalse(idx["dynamic_main_consumed"])
        self.assertEqual(idx["verified_fixed_inputs_count"], 25)
        self.assertTrue(all(x["blob_match"] for x in idx["verified_fixed_inputs"]))

        self.assertEqual(idx["bundled_primary_pdfs_count"], 5)
        for p in idx["bundled_primary_pdfs"]:
            raw = (BASE_DIR / "evidence_pdfs" / p["filename"]).read_bytes()
            self.assertEqual(len(raw), p["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), p["sha256"])

    def test_03_x0_four_category_counts_and_supply_catches(self):
        x0 = load_json("X0_K2_BOM_AND_SUPPLY_LEDGER.json")
        gl = x0["governance_locks"]
        self.assertFalse(gl["consumed_dynamic_r1x_00_or_04_head"])
        self.assertTrue(gl["base_and_optional_hw_coord_strictly_separated"])
        self.assertFalse(gl["m00_engineering_estimate_used_as_quote"])
        self.assertFalse(gl["k2_pp_assumed_equal_to_k2_od"])

        fc = x0["four_category_count_separation_mandatory"]
        c1 = fc["category_1_research_ledger_pcb_footprints"]
        self.assertEqual(c1["formal_pcb_1db37ef3_untouched"]["total"], 338)
        self.assertEqual(c1["K2_OD_BASE"]["total"], 363)
        self.assertEqual(c1["K2_PP_BASE"]["total"], 359)
        self.assertIn("UNKNOWN", c1["K2_OD_HW_COORD_optional"])
        self.assertIn("UNKNOWN", c1["K2_PP_HW_COORD_optional"])

        c2 = fc["category_2_physical_mounted_electrical_components"]
        self.assertEqual(c2["precision_0402_research_delta_vs_formal"], 20)
        self.assertEqual(c2["precision_0402_whole_board_physical_and_purchasable"], 22)
        self.assertEqual(c2["zero_p40mm_x2qfn_ics_count"], 0)
        self.assertTrue(c2["mandatory_c_u41_vdd_included"])

        v0 = x0["k2_same_version_v0_baselines_before_channel_shifts"]
        self.assertEqual(v0["K2_OD_BASE_363"]["opt_col_plus_180_lab_cny"], 3269.90)
        self.assertEqual(v0["K2_OD_BASE_363"]["opt_digikey_cart_cny"], 599.27)
        self.assertEqual(v0["K2_PP_BASE_359"]["opt_col_plus_180_lab_cny"], 3293.20)
        self.assertEqual(v0["K2_PP_BASE_359"]["delta_vs_k2_od_opt_lab_cny"], 23.30)

        ev = x0["primary_manufacturer_and_supply_verification"]
        self.assertIn("UNVERIFIED", ev["TLV9022DSGR"]["live_supply_2026_12_11"])
        self.assertIn("BLOCKED", ev["TLV9022DSGR"]["low_od_10_20mv_max_tpd"])
        self.assertIn("1GMH", ev["TLV9002IDSGR"]["status_and_marking"])
        self.assertIn("4.0-4.5", ev["C_LOC_MLCC_DC_BIAS_AUDIT"]["actual_x5r_0402_dc_bias_finding"])
        self.assertIn("BLOCKED", ev["BATTERY_4CELL_DCIR_AND_PULSE_SOA"]["dcir_and_3_10ms_50_200ms_pulse_soa_status"])

        with (BASE_DIR / "X0_K2_BOM_AND_SUPPLY_LEDGER.csv").open("r", encoding="utf-8") as f:
            csv_rows = list(csv.DictReader(f))
        self.assertEqual(len(csv_rows), len(x0["delta_bom_mapping_rows"]))

    def test_04_x1_cash_cost_and_cart_floor_rebalance_proof(self):
        x1 = load_json("X1_K2_CASH_COST_SCENARIOS.json")
        g = x1["governance_guards"]
        self.assertTrue(g["full_150_reserve_retained_all_active_scenarios"])
        self.assertTrue(g["mandatory_240_consumables_retained_all_scenarios"])
        self.assertFalse(g["overseas_deletion_and_free_shipping_double_counted"])
        self.assertFalse(g["m00_engineering_estimate_used_as_quote"])
        self.assertFalse(g["global_impossibility_or_optimality_claimed"])

        acc = x1["strict_accounting_layer_separation_k2_od_base_v0_opt_cny"]
        calc = round(
            acc["bom_parts_total_cash_tax_incl_cny"]
            + acc["pcb_fab_u5_29_cny"]
            + acc["fpc_fab_u5_30_cny"]
            + acc["pcba_smt_stencil_excl_60_consumables_cny"]
            + acc["mandatory_consumables_and_val_retained_cny"]
            + acc["overseas_digikey_freight_cny"]
            + acc["domestic_freight_u5_41_cny"]
            + acc["contingency_reserve_u5_42_full_retained_cny"],
            2,
        )
        self.assertEqual(calc, 3269.90)

        # Pairwise disjoint lever BOM IDs
        seen = set()
        for lv in x1["same_version_independent_levers"]:
            for bid in lv["affected_bom_ids"]:
                self.assertNotIn(bid, seen)
                seen.add(bid)

        # Cart-floor rebalance proof
        cf = x1["digikey_300_rmb_cart_floor_audit"]
        self.assertEqual(cf["permanent_digikey_core_6_items_cny"], 237.25)
        self.assertEqual(cf["k2_od_base_s3_unrebalanced_cart_cny"], 298.86)
        self.assertTrue(cf["k2_od_base_s3_violates_300_floor"])
        self.assertEqual(cf["k2_od_base_s3_minimum_penalty_rebalance"]["bom_id"], "U5-O03")
        self.assertEqual(cf["k2_od_base_s3_minimum_penalty_rebalance"]["new_cart_cny"], 303.78)
        self.assertEqual(cf["k2_od_base_s3_minimum_penalty_rebalance"]["penalty_base_cny"], 3.42)

        od = x1["k2_od_base_scenarios"]
        pp = x1["k2_pp_base_scenarios"]
        self.assertEqual(od["K2_OD_BASE_X1_S3_FREIGHT_RETAINED"]["projected_lab_base_cny"], 2520.33)
        self.assertEqual(od["K2_OD_BASE_X1_S3_COND_DDP_REBALANCED"]["projected_lab_base_cny"], 2343.75)
        self.assertEqual(od["K2_OD_BASE_X1_S3_COND_DDP_REBALANCED"]["digikey_remaining_opt_cart_cny"], 303.78)
        self.assertEqual(pp["K2_PP_BASE_X1_S3_FREIGHT_RETAINED"]["projected_lab_base_cny"], 2543.63)
        self.assertEqual(pp["K2_PP_BASE_X1_S3_COND_DDP"]["projected_lab_base_cny"], 2363.63)
        self.assertEqual(pp["K2_PP_BASE_X1_S3_COND_DDP"]["digikey_remaining_opt_cart_cny"], 322.61)

        # Every active scenario keeps reserve/consumables and fails <= ¥2,000 honestly
        for sc in list(od.values()) + list(pp.values()):
            self.assertTrue(sc["full_150_reserve_retained_no_premature_cut"])
            self.assertTrue(sc["consumables_240_retained"])
            self.assertEqual(sc["cost_gate_v2_2000_verdict"], "FAIL")
            self.assertFalse(sc["is_actual_paid_checkout"])
            if sc.get("digikey_freight_assumed_zero_unverified_checkout"):
                self.assertGreaterEqual(sc["digikey_remaining_opt_cart_cny"], 300.00)

        # HW-COORD stays strictly isolated
        hw = x1["optional_hw_coord_isolated_cost_ledger"]
        self.assertIn("UNKNOWN", hw["K2_OD_HW_COORD"]["unverified_additional_hardware_and_validation_cost_cny"])
        self.assertIn("UNPROVEN", hw["K2_PP_HW_COORD"]["electrical_proof_status"])

    def test_05_x2_rfq_honest_zero_counts(self):
        x2 = load_json("X2_RFQ_EVIDENCE.json")
        self.assertEqual(x2["outbound_channel_preflight"]["connected_accounts_count"], 0)
        self.assertEqual(x2["outbound_channel_preflight"]["honest_status"], "BLOCKED / WAIT_SEND")
        cnt = x2["rfq_counts_strict"]
        self.assertEqual(cnt["total_rfq_groups"], 5)
        self.assertEqual(cnt["actually_sent_count"], 0)
        self.assertEqual(cnt["actually_replied_count"], 0)
        self.assertEqual(cnt["valid_formal_quotes_count"], 0)
        self.assertEqual(cnt["private_cad_leaked_count"], 0)
        self.assertEqual(cnt["unverified_discounts_booked_cny"], 0.0)

    def test_06_signoff_11_keys_and_anti_overclaim(self):
        so = load_json("SIGNOFF.json")
        expected_keys = {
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
        self.assertEqual(set(so.keys()), expected_keys)
        self.assertEqual(so["task_id"], "IC01-R1-X-05")
        self.assertEqual(so["verdict"], "CONDITIONAL")
        self.assertFalse(so["input_commits"]["dynamic_r1x_00_04_consumed"])

        rep = (BASE_DIR / "SCM_R1X_EXECUTIVE_REPORT.md").read_text(encoding="utf-8")
        self.assertIn("FAIL", rep)
        self.assertIn("UNKNOWN", rep)
        self.assertIn("WAIT_SEND", rep)
        self.assertNotRegex(rep, r"COST_GATE_V2\.0\s*<=\s*¥?2,?000.*PASS")
        self.assertNotRegex(rep, r"已正式关闭|正式批准换料|已下单付款")

    def test_07_zero_crlf_in_text_files(self):
        text_exts = {".json", ".csv", ".md", ".py", ".txt"}
        for fp in BASE_DIR.rglob("*"):
            if fp.is_file() and fp.suffix.lower() in text_exts:
                self.assertNotIn(b"\r\n", fp.read_bytes(), f"CRLF found in {fp.name}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
