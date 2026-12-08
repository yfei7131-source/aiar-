#!/usr/bin/env python3
"""
Deterministic verification suite for IC01-R1-P-05 (DEC-56):
  - PS1: All 4 Route A/B Option 1/2 95-line BOMs & cash ledgers, Lab/AXI separation,
         anti-double-counting (dropped ¥71.11 mutually exclusive R1-L levers incl. K-CD-02),
         ¥240 consumables intact, unrealized ¥178 RFQ excluded, QTY=5 strictly separated,
         honest A0 <= ¥3,000 budget gate FAIL across all 4 bundles, 0% SUPPLIER_QUOTE
  - PS2: Exact orderable MPN audit (MCP6567T-E/MF INVALID -> BLOCKED; TLV9002IDSGR PASS;
         BAS16DW triple/1.10mm CONDITIONAL; TPS3808G12DRVR SBVS050 12..28ms & CLOSES prior
         2.2nF C0G 0201 defect by deletion; 184k E192 & 15M 0201 retained; Push-Pull != Open-Drain)
  - PS3: Honest BLOCKED/WAIT_SEND RFQ-01..05 (0/0/0), zero private CAD, zero email leaks,
         CD-ECO-02 candidate only, CD-ECO-03 prohibited
  - Governance: 48/95 UNDER_REWORK hard locks on all 4 bundles (ProcurementGovernanceError on strict PO),
         strict 11-key SIGNOFF.json, FIXED_INPUT_INDEX 7/7 verified blobs
"""

from __future__ import annotations

import csv
import re
import sys
import unittest
from pathlib import Path

R1P_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1P_DIR.parent
REPO_DIR = SOURCING_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))
sys.path.insert(0, str(R1P_DIR))

from tools.bom_cost_engine import (  # noqa: E402
    ProcurementGovernanceError,
    export_procurement_readiness,
    load_bom_csv,
    load_json,
)
from tools.scm02_r1g_recompute import R1G_BOM_PATH  # noqa: E402
from scm02_r1p_recompute import (  # noqa: E402
    ALLOWED_R1P_STATUSES,
    AUDIT_DATE,
    CENTRAL_R1O_REVIEW_COMMIT,
    CENTRAL_R1P_MAIN,
    FIXED_R1P_INPUT_SHA256,
    MASTER_R1O_COMMIT,
    PRIOR_SCM_R1O_HEAD,
    PROMPT_QA_COMMIT,
    _clone_bom_for_r1p,
    build_r1p_catalog,
    run_r1p_all,
)


class TestSCM02R1PVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.out = run_r1p_all()
        cls.bom_h00a = load_bom_csv(R1G_BOM_PATH)
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")

    def test_01_ps1_four_group_bom_cash_anti_double_count_and_budget_fail(self) -> None:
        cash = load_json(R1P_DIR / "SCM_R1P_4GROUP_CASH_COST_LEDGER.json")
        hist = cash["historical_r1n_baselines_preserved_cny"]
        self.assertAlmostEqual(hist["Route_A_R1N_MCP6566_lab"], 3364.90, places=2)
        self.assertAlmostEqual(hist["Route_B_R1N_MCP6566_lab"], 3367.60, places=2)

        adc = cash["ps1_anti_double_counting_and_o04_net_delta_audit"]
        drp = adc["mutually_exclusive_r1l_levers_dropped_in_r1p_cny"]
        self.assertAlmostEqual(drp["K_CD_02_U5_05V_TPS3897A_LCSC_NEWLY_DROPPED_BY_O04_CHG05"], -19.82, places=2)
        self.assertAlmostEqual(drp["total_dropped_r1l_levers_cny"], -71.11, places=2)
        self.assertAlmostEqual(drp["surviving_compatible_r1l_levers_cny"], -49.44, places=2)

        fg = cash["four_group_executive_comparison_cny"]
        expected = {
            "Route_A_Option_1": (3361.18, 3438.88, 3237.20, 3314.90, 1846.65, "BLOCKED_INVALID_MCP6567_MF"),
            "Route_A_Option_2": (3371.34, 3449.04, 3248.18, 3325.88, 1859.46, "CONDITIONAL_VALID_MCP6566"),
            "Route_B_Option_1": (3363.88, 3441.58, 3239.90, 3317.60, 1844.95, "BLOCKED_INVALID_MCP6567_MF"),
            "Route_B_Option_2": (3374.04, 3451.74, 3250.88, 3328.58, 1857.76, "CONDITIONAL_VALID_MCP6566"),
        }
        for k, (bl, ba, ol, oa, q5, mpn_gate) in expected.items():
            v = fg[k]
            self.assertEqual(v["orderable_mpn_gate"], mpn_gate)
            self.assertEqual(v["a0_3000_hard_gate_status"], "FAIL")
            self.assertTrue(v["still_exceeds_3000_even_with_178_rfq"])
            self.assertAlmostEqual(v["baseline_lab_cny"], bl, places=2)
            self.assertAlmostEqual(v["baseline_axi_cny"], ba, places=2)
            self.assertAlmostEqual(v["after_zero_mpn_opt_lab_cny"], ol, places=2)
            self.assertAlmostEqual(v["after_zero_mpn_opt_axi_cny"], oa, places=2)
            self.assertAlmostEqual(v["qty5_pilot_per_set_cny"], q5, places=2)

        gov = cash["governance_rules_enforced"]
        self.assertEqual(gov["a0_budget_gate_all_4_groups_status"], "FAIL")
        self.assertTrue(gov["consumables_240_cny_retained_intact"])
        self.assertFalse(gov["consumables_80_cny_deducted"])
        self.assertFalse(gov["unrealized_178_rfq_counted_as_actual_saving"])
        self.assertFalse(gov["qty5_substituted_for_qty1"])
        self.assertEqual(gov["cd_eco_02_status"], "CANDIDATE_ONLY_UNAPPROVED")
        self.assertEqual(gov["cd_eco_03_status"], "PROHIBITED_REJECTED")
        self.assertEqual(gov["formal_rfq_coverage_pct"], 0.0)
        self.assertFalse(gov["purchase_authorized"])
        self.assertFalse(gov["budget_waiver_authorized"])

        for sid, sc in cash["engine_verified_scenarios"].items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated RFQ!")
            fb = sc["four_buckets_cny"]
            self.assertGreaterEqual(fb["overseas_freight_and_pack_adders_cny"], 0.0)
            if sc["build_sets"] == 1:
                self.assertAlmostEqual(fb["single_set_amortized_cny"] + fb["excess_inventory_working_capital_cny"], fb["moq_purchase_cash_tax_incl_cny"], places=2)
                self.assertAlmostEqual(fb["moq_purchase_cash_tax_incl_cny"] + fb["overseas_freight_and_pack_adders_cny"], fb["true_qty1_cash_outlay_cny"], places=2)
            else:
                self.assertAlmostEqual(fb["batch_sets_theoretical_cny"] + fb["excess_inventory_working_capital_cny"], fb["moq_purchase_cash_tax_incl_cny"], places=2)
                self.assertAlmostEqual(fb["moq_purchase_cash_tax_incl_cny"] + fb["overseas_freight_and_pack_adders_cny"], fb["batch_total_cash_outlay_cny"], places=2)

        csv_specs = [
            ("ROUTE_A_OPTION1_BOM_LEDGER.csv", "0", "0", "2"),
            ("ROUTE_A_OPTION2_BOM_LEDGER.csv", "0", "4", "0"),
            ("ROUTE_B_OPTION1_BOM_LEDGER.csv", "1", "0", "2"),
            ("ROUTE_B_OPTION2_BOM_LEDGER.csv", "1", "4", "0"),
        ]
        for fname, u509_q, u505a_q, u5p02_q in csv_specs:
            with (R1P_DIR / fname).open("r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 95)
            by_id = {r["bom_id"]: r for r in rows}
            self.assertEqual(by_id["U5-09"]["qty_design"], u509_q)
            self.assertEqual(by_id["U5-05A"]["qty_design"], u505a_q)
            self.assertEqual(by_id["U5-P02"]["qty_design"], u5p02_q)
            self.assertEqual(by_id["U5-05V"]["qty_design"], "0")
            self.assertEqual(by_id["U5-05X"]["qty_design"], "0")
            self.assertEqual(by_id["U5-O07"]["qty_design"], "0")
            self.assertEqual(by_id["U5-P06"]["qty_design"], "1")

    def test_02_ps2_invalid_mcp6567mf_2p2nf_closure_and_non_substitutability(self) -> None:
        ev = load_json(R1P_DIR / "SCM_R1P_PS2_PART_PACKAGE_PINOUT_AND_QUOTE_EVIDENCE.json")
        self.assertEqual(ev["audit_date"], AUDIT_DATE)
        self.assertEqual(ev["prior_2p2nF_c0g_0201_closure_ruling"]["same_version_status_in_r1p"], "CLOSED_BY_DESIGN_DELETION_IN_ALL_4_O04_BUNDLES")

        by_bid = {x["bom_id"]: x for x in ev["key_parts_matrix"]}
        self.assertEqual(by_bid["U5-P01"]["audit_status"], "PASS")
        self.assertEqual(by_bid["U5-P02 (Option 1 ONLY)"]["audit_status"], "BLOCKED")
        self.assertIn("NON-EXISTENT", by_bid["U5-P02 (Option 1 ONLY)"]["orderable_mpn_verified"])
        self.assertIn("MCP6567T-E/MS", by_bid["U5-P02 (Option 1 ONLY)"]["orderable_mpn_verified"])
        self.assertEqual(by_bid["U5-P03"]["audit_status"], "CONDITIONAL")
        self.assertIn("TRIPLE", by_bid["U5-P03"]["orderable_mpn_verified"])
        self.assertIn("1.10 mm MAX", by_bid["U5-P03"]["package_and_max_dims_mm"])
        self.assertIn("12 ms MIN / 20 ms TYP / 28 ms MAX", by_bid["U5-P06"]["por_vpor_applicable_conditions"])

        pp = {x["mpn"]: x for x in ev["comparator_push_pull_vs_open_drain_non_substitutability_audit"]}
        self.assertIn("PUSH-PULL", pp["ADI MAX9140EXK+T"]["output_type"])
        self.assertIn("TYP column", pp["ADI MAX9140EXK+T"]["low_od_spec_honesty"])
        self.assertIn("PUSH-PULL", pp["TI TLV3201AIDCKR / TLV3201AQDCKRQ1"]["output_type"])
        self.assertIn("55 ns", pp["TI TLV3201AIDCKR / TLV3201AQDCKRQ1"]["low_od_spec_honesty"])

    def test_03_ps3_rfq_blocked_honesty_and_compatibility_matrix(self) -> None:
        ps3 = load_json(R1P_DIR / "SCM_R1P_PS3_RFQ_AND_COMPATIBILITY_MATRIX.json")
        gd = ps3["rfq_register"]["governance_declaration"]
        self.assertEqual(gd["sent_count"], 0)
        self.assertEqual(gd["replied_count"], 0)
        self.assertEqual(gd["valid_quote_count"], 0)
        self.assertEqual(gd["blocked_channel_count"], 5)
        self.assertEqual(gd["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(gd["rfq_sent_externally"])
        self.assertFalse(gd["procurement_executed"])
        self.assertFalse(gd["private_cad_shared"])
        self.assertFalse(gd["unrealized_rfq_counted_in_actual_savings"])

        pack = (R1P_DIR / "IC01_R1P_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
        for needle in ("IC01-R1-P-05", "de4ac840", "Zero Private CAD", "BLOCKED / WAIT_SEND"):
            self.assertIn(needle, pack)
        self.assertEqual(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", pack), [])

        cd = ps3["compatible_cost_down_candidates_not_stacked_with_conflicts"]
        for opt in cd["approval_required_candidates"]:
            self.assertFalse(opt["adopted"])
        prohib = " | ".join(cd["prohibited_options"])
        self.assertIn("CD-ECO-03", prohib)
        self.assertIn("MCP6567T-E/MF", prohib)

    def test_04_governance_locks_fixed_inputs_and_strict_signoff(self) -> None:
        for rt in ("A", "B"):
            for op in (1, 2):
                bom_obj = _clone_bom_for_r1p(self.bom_h00a, route=rt, option=op, cancel_removed_skus=True)
                cat_obj = build_r1p_catalog(self.base_cat, route=rt, option=op, cancel_removed_skus=True, apply_compatible_zero_mpn_opt=False)
                po = export_procurement_readiness(bom_obj, cat_obj, strict_po_export=False)
                self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
                self.assertEqual(po["summary"]["under_rework_blocked_count"], 48)
                with self.assertRaises(ProcurementGovernanceError):
                    export_procurement_readiness(bom_obj, cat_obj, strict_po_export=True)

        idx = load_json(R1P_DIR / "FIXED_INPUT_INDEX.json")
        self.assertEqual(len(idx["inputs"]), 8)
        for rec in idx["inputs"]:
            self.assertTrue(rec["blob_match"])

        so = load_json(R1P_DIR / "SIGNOFF.json")
        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(so.keys()), req_keys)
        self.assertEqual(so["task_id"], "IC01-R1-P-05")
        self.assertEqual(so["window"], "05_SCM")
        self.assertEqual(so["input_commits"]["central_r1p_main"], CENTRAL_R1P_MAIN)
        self.assertEqual(so["input_commits"]["central_r1o_review"], CENTRAL_R1O_REVIEW_COMMIT)
        self.assertEqual(so["input_commits"]["prompt_qa_v1"], PROMPT_QA_COMMIT)
        self.assertEqual(so["input_commits"]["master_r1o"], MASTER_R1O_COMMIT)
        self.assertEqual(so["input_commits"]["prior_scm_r1o_head"], PRIOR_SCM_R1O_HEAD)
        self.assertEqual(so["input_sha256"], FIXED_R1P_INPUT_SHA256)
        self.assertEqual(so["verdict"], "CONDITIONAL")
        self.assertIn(so["verdict"], ALLOWED_R1P_STATUSES)
        items_by_id = {x["item_id"]: x for x in so["verified_items"]}
        self.assertEqual(items_by_id["PS1-FOUR-GROUP-BOM-AND-A0-BUDGET-GATE"]["status"], "FAIL")
        self.assertEqual(items_by_id["PS2-REAL-MPN-PACKAGE-PINOUT-AND-DATASHEET-AUDIT"]["status"], "BLOCKED")
        self.assertEqual(items_by_id["PS3-WRITTEN-RFQ-HONESTY-AND-COST-DOWN"]["status"], "BLOCKED")
        for item in so["verified_items"]:
            self.assertEqual(set(item.keys()), {"item_id", "expected", "actual", "status", "evidence"})
            self.assertIn(item["status"], ALLOWED_R1P_STATUSES)
        for ep in so["evidence_paths"]:
            self.assertTrue((REPO_DIR / ep).is_file(), f"Missing evidence path: {ep}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
