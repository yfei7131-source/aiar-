#!/usr/bin/env python3
"""
Deterministic verification suite for IC01-R1-O-05 (DEC-48):
  - OS1: Route A & Route B 89-line same-version BOM & cash cost, anti-double-counting & mutual-exclusivity,
         Lab/AXI separation, ¥240 consumables intact, unrealized ¥178 RFQ excluded, 4-bucket balance, 0% SUPPLIER_QUOTE
  - OS2: Manufacturer datasheet revisions/pages for 10/20mV OD comparators & U40 POR min/max,
         live 2026-12-09 quotes, physical non-existence of 2.2nF C0G 0201 & E192/15M/BAT54CW supply defects
  - OS3: Honest BLOCKED/WAIT_SEND RFQ-01..05 (0/0/0), zero private CAD, zero email leaks,
         compatible cost-down candidates, CD-ECO-02 candidate only, CD-ECO-03 prohibited
  - Governance: >=24 rework BOM locks (42/89), ProcurementGovernanceError on strict_po_export,
         strict 11-key SIGNOFF.json schema, zero edits outside sourcing/ic01_r1o/
"""

from __future__ import annotations

import csv
import re
import sys
import unittest
from pathlib import Path

R1O_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1O_DIR.parent
REPO_DIR = SOURCING_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))
sys.path.insert(0, str(R1O_DIR))

from tools.bom_cost_engine import (  # noqa: E402
    ProcurementGovernanceError,
    export_procurement_readiness,
    load_bom_csv,
    load_json,
)
from tools.scm02_r1e_recompute import ALLOWED_STATUSES  # noqa: E402
from tools.scm02_r1g_recompute import R1G_BOM_PATH  # noqa: E402
from scm02_r1o_recompute import (  # noqa: E402
    AUDIT_DATE,
    CENTRAL_R1N_REVIEW_COMMIT,
    CENTRAL_R1O_MAIN,
    FIXED_R1O_INPUT_SHA256,
    MASTER_R1N_COMMIT,
    PRIOR_SCM_R1L_HEAD,
    _clone_bom_for_route_ab,
    build_route_ab_catalog,
    run_r1o_all,
)


class TestSCM02R1OVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.out = run_r1o_all()
        cls.bom_h00a = load_bom_csv(R1G_BOM_PATH)
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        cls.bom_a = _clone_bom_for_route_ab(cls.bom_h00a, route="A", comparator="MCP6566", cancel_removed_skus=True)
        cls.cat_a = build_route_ab_catalog(cls.base_cat, route="A", comparator="MCP6566", cancel_removed_skus=True, apply_compatible_zero_mpn_opt=False)
        cls.bom_b = _clone_bom_for_route_ab(cls.bom_h00a, route="B", comparator="MCP6566", cancel_removed_skus=True)
        cls.cat_b = build_route_ab_catalog(cls.base_cat, route="B", comparator="MCP6566", cancel_removed_skus=True, apply_compatible_zero_mpn_opt=False)

    def test_01_os1_route_ab_same_version_cash_and_anti_double_counting(self) -> None:
        cash = load_json(R1O_DIR / "SCM_R1O_ROUTE_AB_CASH_COST_LEDGER.json")
        r1l = cash["r1l_verified_77line_baselines_cny"]
        self.assertAlmostEqual(r1l["r1l_baseline_lab_cny"], 3281.45, places=2)
        self.assertAlmostEqual(r1l["r1l_baseline_axi_cny"], 3359.15, places=2)
        self.assertAlmostEqual(r1l["r1l_zero_mpn_opt_candidate_saving_cny"], -120.55, places=2)
        self.assertAlmostEqual(r1l["r1l_zero_mpn_opt_candidate_lab_cny"], 3160.90, places=2)
        self.assertAlmostEqual(r1l["r1l_zero_mpn_opt_candidate_axi_cny"], 3238.60, places=2)

        adc = cash["os1_anti_double_counting_and_mutual_exclusivity_audit"]
        self.assertAlmostEqual(adc["r1l_removed_skus_pre_po_cancellable_credits_vs_3281p45_cny"]["route_a_total_credit_cny"], -129.63, places=2)
        self.assertAlmostEqual(adc["r1l_removed_skus_pre_po_cancellable_credits_vs_3281p45_cny"]["route_b_total_credit_cny"], -124.53, places=2)
        self.assertAlmostEqual(adc["mutually_exclusive_r1l_levers_explicitly_dropped_cny"]["total_dropped_to_prevent_double_counting_cny"], -51.29, places=2)
        self.assertAlmostEqual(adc["route_a_vs_route_b_m01a2_reconciliation_cny"]["route_a_minus_route_b_qty1_cash_cny"], -2.70, places=2)
        self.assertAlmostEqual(adc["route_a_vs_route_b_m01a2_reconciliation_cny"]["route_a_minus_route_b_amortized_bom_cny"], 0.75, places=2)

        comp = cash["route_ab_executive_comparison_cny"]
        ra = comp["Route_A_MCP6566"]
        rb = comp["Route_B_MCP6566"]
        self.assertAlmostEqual(ra["baseline_lab_cny"], 3364.90, places=2)
        self.assertAlmostEqual(ra["baseline_axi_cny"], 3442.60, places=2)
        self.assertAlmostEqual(ra["after_zero_mpn_opt_lab_cny"], 3235.60, places=2)
        self.assertAlmostEqual(ra["after_zero_mpn_opt_axi_cny"], 3313.30, places=2)
        self.assertAlmostEqual(rb["baseline_lab_cny"], 3367.60, places=2)
        self.assertAlmostEqual(rb["baseline_axi_cny"], 3445.30, places=2)
        self.assertAlmostEqual(rb["after_zero_mpn_opt_lab_cny"], 3238.30, places=2)
        self.assertAlmostEqual(rb["after_zero_mpn_opt_axi_cny"], 3316.00, places=2)
        self.assertGreater(ra["non_exec_ref_if_178_rfq_lab_cny"], 3000.0)
        self.assertGreater(rb["non_exec_ref_if_178_rfq_lab_cny"], 3000.0)
        self.assertAlmostEqual(ra["qty5_pilot_per_set_cny"], 1861.50, places=2)
        self.assertAlmostEqual(rb["qty5_pilot_per_set_cny"], 1859.80, places=2)

        gov = cash["governance_rules_enforced"]
        self.assertTrue(gov["consumables_240_cny_retained_intact"])
        self.assertFalse(gov["consumables_80_cny_deducted"])
        self.assertFalse(gov["unrealized_178_rfq_counted_as_actual_saving"])
        self.assertEqual(gov["cd_eco_02_status"], "CANDIDATE_ONLY_UNAPPROVED")
        self.assertEqual(gov["cd_eco_03_status"], "PROHIBITED_REJECTED")
        self.assertEqual(gov["formal_rfq_coverage_pct"], 0.0)
        self.assertFalse(gov["purchase_authorized"])
        self.assertFalse(gov["formal_bom_frozen"])
        self.assertFalse(gov["budget_pass_claimed"])
        self.assertEqual(gov["route_a_under_rework_locked_lines"], 42)
        self.assertEqual(gov["route_b_under_rework_locked_lines"], 42)

        for sid, sc in cash["engine_verified_scenarios"].items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated RFQ!")
            fb = sc["four_buckets_cny"]
            self.assertGreaterEqual(fb["overseas_freight_and_pack_adders_cny"], 0.0)
            if sc["build_sets"] == 1:
                self.assertAlmostEqual(
                    fb["single_set_amortized_cny"] + fb["excess_inventory_working_capital_cny"],
                    fb["moq_purchase_cash_tax_incl_cny"],
                    places=2,
                )
                self.assertAlmostEqual(
                    fb["moq_purchase_cash_tax_incl_cny"] + fb["overseas_freight_and_pack_adders_cny"],
                    fb["true_qty1_cash_outlay_cny"],
                    places=2,
                )
            else:
                self.assertAlmostEqual(
                    fb["batch_sets_theoretical_cny"] + fb["excess_inventory_working_capital_cny"],
                    fb["moq_purchase_cash_tax_incl_cny"],
                    places=2,
                )
                self.assertAlmostEqual(
                    fb["moq_purchase_cash_tax_incl_cny"] + fb["overseas_freight_and_pack_adders_cny"],
                    fb["batch_total_cash_outlay_cny"],
                    places=2,
                )

        for csv_name, expect_u509_qty in (("ROUTE_A_LINE_BY_LINE_BOM_LEDGER.csv", "0"), ("ROUTE_B_LINE_BY_LINE_BOM_LEDGER.csv", "1")):
            with (R1O_DIR / csv_name).open("r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 89)
            by_id = {r["bom_id"]: r for r in rows}
            self.assertEqual(by_id["U5-09"]["qty_design"], expect_u509_qty)
            self.assertEqual(by_id["U5-05Y"]["qty_design"], "0")
            self.assertEqual(float(by_id["U5-05Y"]["line_cash_base_cny"]), 0.0)
            self.assertEqual(by_id["U5-05Z"]["qty_design"], "0")
            self.assertEqual(by_id["U5-05W"]["qty_design"], "0")
            self.assertEqual(by_id["U5-05A"]["qty_design"], "4")
            self.assertEqual(by_id["U5-05F"]["qty_design"], "32")

    def test_02_os2_datasheets_low_od_u40_por_and_supply_defects(self) -> None:
        ev = load_json(R1O_DIR / "SCM_R1O_OS2_DATASHEET_AND_QUOTE_EVIDENCE.json")
        self.assertEqual(ev["audit_date"], AUDIT_DATE)
        self.assertIn("does NOT select circuit architecture", ev["role_boundary_declaration"])

        cmps = {x["mpn"]: x for x in ev["comparator_low_overdrive_10_20mV_guaranteed_spec_audit"]}
        self.assertIn("DS20002143", cmps["Microchip MCP6566T-E/LT"]["datasheet_document"])
        self.assertIn("BLOCKED", cmps["Microchip MCP6566T-E/LT"]["tpd_20mV_od_guaranteed_max"])
        self.assertIn("NCS2252/D", cmps["onsemi NCS2252SQ2T2G"]["datasheet_document"])
        self.assertIn("TYPICAL ONLY", cmps["onsemi NCS2252SQ2T2G"]["tpd_20mV_od_guaranteed_max"])
        self.assertIn("TYP column", cmps["ADI MAX9140EXK+T"]["tpd_10mV_od_guaranteed_max"])
        self.assertIn("SBOS561", cmps["TI TLV3201AIDCKR (and Automotive TLV3201AQDCKRQ1)"]["datasheet_document"])
        self.assertIn("55 ns MAX", cmps["TI TLV3201AIDCKR (and Automotive TLV3201AQDCKRQ1)"]["tpd_20mV_od_guaranteed_max"])
        self.assertIn("20 ns MAX", cmps["TI LMV7219M7X/NOPB (SC70-5) / LMV7219M5/NOPB (SOT-23-5)"]["tpd_20mV_od_guaranteed_max"])

        sups = {x["mpn"]: x for x in ev["u40_por_min_max_and_supervisor_alternatives_audit"]}
        self.assertIn("SLVSB08", sups["TI TPS3897ADRYR"]["datasheet_document"])
        self.assertIn("BLOCKED", sups["TI TPS3897ADRYR"]["por_delay_min_max_guaranteed"])
        self.assertIn("12 ms MIN / 20 ms TYP / 28 ms MAX", sups["TI TPS3808G01DRVR (WSON-6) / TPS3808G01DBVR (SOT-23-6)"]["por_delay_min_max_guaranteed"])

        quotes = {x["bom_id"]: x for x in ev["new_n02_n03_m01a2_live_quotes_and_supply_defects_2026_12_09"]}
        self.assertEqual(quotes["U5-O07 (2.2nF C0G)"]["supply_status"], "BLOCKED_0201_PHYSICAL_NONEXISTENT")
        self.assertEqual(quotes["U5-O04"]["supply_status"], "BLOCKED_NON_STANDARD_0201")
        self.assertEqual(quotes["U5-O08"]["supply_status"], "CONDITIONAL_PACKAGE_MISMATCH")
        self.assertEqual(quotes["U5-O11 (49.3k/50.5k)"]["supply_status"], "RISK_E192_LEADTIME")

    def test_03_os3_rfq_blocked_honesty_and_compatible_cost_down(self) -> None:
        os3 = load_json(R1O_DIR / "SCM_R1O_RFQ_AND_COST_DOWN_MATRIX.json")
        gd = os3["rfq_register"]["governance_declaration"]
        self.assertEqual(gd["sent_count"], 0)
        self.assertEqual(gd["replied_count"], 0)
        self.assertEqual(gd["valid_quote_count"], 0)
        self.assertEqual(gd["blocked_channel_count"], 5)
        self.assertEqual(gd["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(gd["rfq_sent_externally"])
        self.assertFalse(gd["procurement_executed"])
        self.assertFalse(gd["private_cad_shared"])
        self.assertFalse(gd["historical_178_cny_rfq_target_counted_as_actual_saving"])
        for g in os3["rfq_register"]["rfq_groups"]:
            self.assertEqual(g["status"], "BLOCKED_WAIT_SEND")
            self.assertIsNone(g["binding_quote_cny"])

        pack = (R1O_DIR / "IC01_R1O_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
        for needle in ("IC01-R1-O-05", "4fae4ff9", "Zero Private CAD", "BLOCKED / WAIT_SEND"):
            self.assertIn(needle, pack)
        self.assertEqual(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", pack), [])

        cd = os3["compatible_cost_down_candidates_not_stacked_with_conflicts"]
        for opt in cd["additional_compatible_candidates_requiring_approval"]:
            self.assertFalse(opt["adopted"])
        prohib = " | ".join(cd["prohibited_options"])
        self.assertIn("CD-ECO-03", prohib)
        self.assertIn("178", prohib)

    def test_04_governance_rework_locks_and_strict_signoff(self) -> None:
        for bom_obj, cat_obj in ((self.bom_a, self.cat_a), (self.bom_b, self.cat_b)):
            po = export_procurement_readiness(bom_obj, cat_obj, strict_po_export=False)
            self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
            self.assertEqual(po["summary"]["under_rework_blocked_count"], 42)
            with self.assertRaises(ProcurementGovernanceError):
                export_procurement_readiness(bom_obj, cat_obj, strict_po_export=True)

        so = load_json(R1O_DIR / "SIGNOFF.json")
        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(so.keys()), req_keys)
        self.assertEqual(so["task_id"], "IC01-R1-O-05")
        self.assertEqual(so["window"], "05_SCM")
        self.assertEqual(so["input_commits"]["central_r1o_main"], CENTRAL_R1O_MAIN)
        self.assertEqual(so["input_commits"]["central_r1n_review"], CENTRAL_R1N_REVIEW_COMMIT)
        self.assertEqual(so["input_commits"]["master_r1n"], MASTER_R1N_COMMIT)
        self.assertEqual(so["input_commits"]["prior_scm_r1l_head"], PRIOR_SCM_R1L_HEAD)
        self.assertEqual(so["input_sha256"], FIXED_R1O_INPUT_SHA256)
        self.assertEqual(so["verdict"], "CONDITIONAL")
        self.assertIn(so["verdict"], ALLOWED_STATUSES)
        for item in so["verified_items"]:
            self.assertEqual(set(item.keys()), {"item_id", "expected", "actual", "status", "evidence"})
            self.assertIn(item["status"], ALLOWED_STATUSES)
        for ep in so["evidence_paths"]:
            self.assertTrue((REPO_DIR / ep).is_file(), f"Missing evidence path: {ep}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
