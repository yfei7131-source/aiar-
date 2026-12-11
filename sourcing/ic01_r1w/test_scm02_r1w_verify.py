#!/usr/bin/env python3
"""
Portable verification suite for ZYD HALO | INT-02 / IC01-R1-W-05 (05 SCM).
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


class TestIC01R1W05SCM(unittest.TestCase):
    def test_01_required_deliverables_exist(self):
        required = [
            "FIXED_INPUT_INDEX.json",
            "W0_RECONCILED_BOM_AND_SUPPLY.json",
            "W0_RECONCILED_BOM_AND_SUPPLY.csv",
            "W1_CASH_COST_SCENARIOS.json",
            "W2_RFQ_EVIDENCE.json",
            "IC01_R1W_RFQ_01_TO_05_DISPATCH_PACK.md",
            "GATE_AND_DEFECT_MATRIX.json",
            "SIGNOFF.json",
            "SCM_R1W_EXECUTIVE_REPORT.md",
            "README.md",
            "scm02_r1w_reconciled_engine.py",
            "test_scm02_r1w_verify.py",
            "evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
            "evidence_pdfs/TI_OPA2333P_SBOS908A.pdf",
            "evidence_pdfs/TI_TPS3808_SBVS050.pdf",
            "evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
        ]
        for rel in required:
            self.assertTrue((BASE_DIR / rel).exists(), f"Missing deliverable: {rel}")

    def test_02_fixed_input_index_and_primary_pdfs(self):
        idx = load_json("FIXED_INPUT_INDEX.json")
        self.assertEqual(idx["task_id"], "IC01-R1-W-05")
        self.assertEqual(idx["central_r1w_commit"], "0e3c6e628da93e82109eae2054c9afbe6f922dbd")
        self.assertEqual(idx["fixed_scm_parent_commit"], "b84c55154d53ca21715f01152427df2c389ca3c2")
        self.assertFalse(idx["dynamic_r1w_00_02_04_consumed"])
        self.assertFalse(idx["dynamic_main_consumed"])
        self.assertEqual(idx["verified_fixed_inputs_count"], 25)
        self.assertTrue(all(x["blob_match"] for x in idx["verified_fixed_inputs"]))

        # Verify all 4 bundled primary TI PDFs byte-for-byte
        self.assertEqual(idx["bundled_primary_pdfs_count"], 4)
        for p in idx["bundled_primary_pdfs"]:
            fp = BASE_DIR / "evidence_pdfs" / p["filename"]
            raw = fp.read_bytes()
            self.assertEqual(len(raw), p["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), p["sha256"])

    def test_03_w0_377_373_36x0402_and_primary_envelopes(self):
        w0 = load_json("W0_RECONCILED_BOM_AND_SUPPLY.json")
        self.assertFalse(w0["governance_locks"]["consumed_dynamic_r1w_00_02_04_head"])
        self.assertFalse(w0["governance_locks"]["cross_version_price_splicing_executed"])
        self.assertFalse(w0["governance_locks"]["formal_part_swap_or_eco_approved"])

        ent = w0["true_entity_denominator_reconciliation"]
        self.assertEqual(ent["formal_pcb_1db37ef3_untouched"]["total"], 338)
        self.assertEqual(ent["c2_true_physical_denominator"]["total"], 377)
        self.assertEqual(ent["c3_true_physical_denominator"]["total"], 373)

        r0402 = w0["precision_0402_reconciliation_36x_vs_old_24x"]
        self.assertEqual(r0402["true_delta_vs_formal_338_precision_0402_count"], 36)
        self.assertEqual(r0402["board_breakdown"]["PCB1"], 20)
        self.assertEqual(r0402["board_breakdown"]["PCB2"], 16)
        self.assertEqual(r0402["bom_mapping_exact"]["sum_delta_0402_verified"], 36)
        self.assertEqual(r0402["bom_mapping_exact"]["whole_board_precision_0402_total"], 38)
        self.assertEqual(r0402["scm_cash_impact_of_36x_reconciliation_cny"], 0.0)

        env = w0["primary_manufacturer_envelope_and_thermal_evidence"]
        ruc = env["RUC0014B_TLV9024RUCR_TLV9034RUCR"]
        self.assertEqual(ruc["outer_copper_pad_span_mm"], [2.40, 2.40])
        self.assertEqual(ruc["nsmd_solder_mask_span_mm"], [2.50, 2.50])
        self.assertEqual(ruc["thermal_jedec_table_5p6_p8"]["R_thetaJA_C_per_W"], 215.0)
        self.assertIn("UNKNOWN", ruc["remaining_unknown_or_blocked"]["exact_unit_mass_mg"])
        self.assertIn("BLOCKED", ruc["remaining_unknown_or_blocked"]["low_overdrive_10_20mv_max_tpd"])

        u41 = env["DSG0008A_U41_OPA2333PIDSGR"]
        self.assertEqual(u41["outer_copper_pad_span_mm"], [2.45, 1.75])
        self.assertTrue(u41["confirms_04me_u41_2p40_falsification"])

        u40 = env["DRV0006A_U40_TPS3808G12DRVR"]
        self.assertEqual(u40["outer_copper_pad_span_mm"], [2.40, 1.60])
        self.assertTrue(u40["confirms_04me_u40_2p40_falsification"])

        # CSV matches JSON rows
        with (BASE_DIR / "W0_RECONCILED_BOM_AND_SUPPLY.csv").open("r", encoding="utf-8") as f:
            csv_rows = list(csv.DictReader(f))
        self.assertEqual(len(csv_rows), len(w0["delta_bom_mapping_rows"]))

    def test_04_w1_exact_reverified_costs_and_reserve_guards(self):
        w1 = load_json("W1_CASH_COST_SCENARIOS.json")
        g = w1["governance_guards"]
        self.assertTrue(g["full_150_reserve_retained_all_active_scenarios"])
        self.assertTrue(g["mandatory_240_consumables_retained_all_scenarios"])
        self.assertFalse(g["unrealized_discounts_booked_as_real_cash"])
        self.assertFalse(g["digikey_300_free_ddp_claimed_as_verified_checkout"])
        self.assertFalse(g["global_impossibility_or_optimality_claimed"])

        acc = w1["strict_accounting_layer_separation_c2_opt_baseline_cny"]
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
        self.assertEqual(calc, 3325.52)
        self.assertEqual(acc["reconciled_c2_opt_baseline_lab_cny"], 3325.52)

        # Verify exact pairwise disjointness of levers
        seen = set()
        for lv in w1["same_version_independent_levers"]:
            for bid in lv["affected_bom_ids"]:
                self.assertNotIn(bid, seen, f"Duplicate lever BOM ID: {bid}")
                seen.add(bid)

        c2 = w1["c2_same_version_scenarios"]
        c3 = w1["c3_same_version_scenarios"]
        self.assertEqual(c2["C2_W0_OPT_COL_BASELINE_LAB"]["projected_lab_base_cny"], 3325.52)
        self.assertEqual(c2["C2_W1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED"]["projected_lab_base_cny"], 2535.21)
        self.assertEqual(c2["C2_W1_S3_COMPAT_DISCRETE_COND_DDP"]["projected_lab_base_cny"], 2355.21)
        self.assertEqual(c2["C2_W1_S3_COMPAT_DISCRETE_COND_DDP"]["projected_lab_opt_cny"], 2245.62)
        self.assertEqual(c3["C3_W1_S3_COMPAT_DISCRETE_COND_DDP"]["projected_lab_base_cny"], 2354.76)
        self.assertEqual(c3["C3_W1_S3_COMPAT_DISCRETE_COND_DDP"]["projected_lab_opt_cny"], 2245.17)

        # Every active scenario retains ¥150 reserve, ¥240 consumables, and fails <= ¥2,000 honestly
        for sc in list(c2.values()) + list(c3.values()):
            self.assertTrue(sc["full_150_reserve_retained_no_premature_cut"])
            self.assertTrue(sc["consumables_240_retained"])
            self.assertEqual(sc["cost_gate_v2_2000_verdict"], "FAIL")
            self.assertFalse(sc["is_actual_paid_checkout"])

        # Residual cost pillars sum check
        pillars = w1["structural_gap_decomposition_c2_s3_base_cny"]["residual_cost_pillars_in_2355p21_cny"]
        p_sum = round(sum(v for k, v in pillars.items() if k != "sum_check_cny"), 2)
        self.assertEqual(p_sum, 2355.21)

    def test_05_w2_rfq_honest_zero_counts_and_no_cad_leak(self):
        w2 = load_json("W2_RFQ_EVIDENCE.json")
        self.assertEqual(w2["outbound_channel_preflight"]["connected_accounts_count"], 0)
        self.assertEqual(w2["outbound_channel_preflight"]["honest_status"], "BLOCKED / WAIT_SEND")
        cnt = w2["rfq_counts_strict"]
        self.assertEqual(cnt["total_rfq_groups"], 5)
        self.assertEqual(cnt["actually_sent_count"], 0)
        self.assertEqual(cnt["actually_replied_count"], 0)
        self.assertEqual(cnt["valid_formal_quotes_count"], 0)
        self.assertEqual(cnt["wait_send_blocked_count"], 5)
        self.assertEqual(cnt["private_cad_leaked_count"], 0)
        self.assertEqual(cnt["unverified_discounts_booked_cny"], 0.0)
        self.assertEqual(len(w2["rfq_groups"]), 5)
        for g in w2["rfq_groups"]:
            self.assertFalse(g["rfq_sent_externally"])
            self.assertFalse(g["formal_quote_received"])
            self.assertIsNone(g["binding_quote_cny"])

    def test_06_signoff_11_keys_and_no_overclaim_text(self):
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
        self.assertEqual(so["task_id"], "IC01-R1-W-05")
        self.assertEqual(so["verdict"], "CONDITIONAL")
        self.assertFalse(so["input_commits"]["dynamic_r1w_00_02_04_consumed"])

        # Anti-overclaim regex guard across report & dispatch pack
        report = (BASE_DIR / "SCM_R1W_EXECUTIVE_REPORT.md").read_text(encoding="utf-8")
        self.assertIn("FAIL", report)
        self.assertIn("UNKNOWN", report)
        self.assertIn("WAIT_SEND", report)
        self.assertNotRegex(report, r"COST_GATE_V2\.0\s*<=\s*¥?2,?000.*PASS")
        self.assertNotRegex(report, r"已正式关闭|正式批准换料|已下单付款")

    def test_07_zero_crlf_line_endings_in_text_files(self):
        text_exts = {".json", ".csv", ".md", ".py", ".txt"}
        for fp in BASE_DIR.rglob("*"):
            if fp.is_file() and fp.suffix.lower() in text_exts:
                raw = fp.read_bytes()
                self.assertNotIn(b"\r\n", raw, f"CRLF found in {fp.name}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
