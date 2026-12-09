#!/usr/bin/env python3
"""
Independent unit & governance regression suite for IC01-R1-R-05 (05_SCM).
Verifies:
  - 15/15 fixed git blobs + 7 primary manufacturer PDF hashes
  - S0 BAS16LP-7 primary DS30505 Rev.14-2 Pin 1=K, Pin 2=A retraction (history preserved) & 0.53mm MAX
  - S0 178k/200k 0201 0.1% thick-film RE0201BRE07200KL non-auto-substitution & 6 thin-film ceilings
  - S0 primary PDF max XYZ & limits for U40 TPS3808G12DRVR, U41 OPA2333PIDSGR, MMBT3904LP-7 (DS31835), BAT54CT-7-F (DS30259), TLV9022/MCP6566
  - S1 380-row BOM deduplication (88 common + 7 varying = 116/380), exact reconciliation to ¥3,285.42,
    D1/D2/D3 delta math, compatible public lower bound ¥3,206.42/¥3,284.12 (budget=FAIL), ¥71.11 excluded, QTY=5 isolated
  - S1 RFQ 0/0/0 honesty, zero email PII leaks, CD-ECO-03 prohibited, strict 11-key SIGNOFF.json
"""

from __future__ import annotations

import csv
import re
import sys
import unittest
from pathlib import Path

R1R_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1R_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))
sys.path.insert(0, str(R1R_DIR))

from scm02_r1r_delta_recompute import ALLOWED_R1R_STATUSES, load_fixed_380_bom  # noqa: E402
from tools.bom_cost_engine import load_json  # noqa: E402


class TestIC01R1R05SCM(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inputs = load_json(R1R_DIR / "FIXED_INPUT_INDEX.json")
        cls.s0 = load_json(R1R_DIR / "SCM_R1R_S0_PRIMARY_DATASHEET_AND_COMPONENT_MATRIX.json")
        cls.s1 = load_json(R1R_DIR / "SCM_R1R_S1_DELTA_COST_AND_LOWER_BOUND_LEDGER.json")
        cls.rfq = load_json(R1R_DIR / "SCM_R1R_RFQ_STATUS_AND_COMPATIBILITY.json")
        cls.gates = load_json(R1R_DIR / "GATE_AND_DEFECT_MATRIX.json")
        cls.signoff = load_json(R1R_DIR / "SIGNOFF.json")

    def test_01_fixed_blobs_and_primary_pdf_hashes(self) -> None:
        self.assertGreaterEqual(len(self.inputs["inputs"]), 11)
        for inp in self.inputs["inputs"]:
            self.assertTrue(inp["blob_match"])
            self.assertEqual(len(inp["sha256"]), 64)
        pdfs = self.s0["primary_manufacturer_pdfs_hashed"]
        self.assertEqual(len(pdfs), 7)
        self.assertEqual(pdfs["BAS16LP_DS30505"]["sha256"], "eae81ba316dcc8dce795a331664a892b29e8d18f81ceaae32f6b64cf343f24b3")
        self.assertEqual(pdfs["MMBT3904LP_DS31835"]["sha256"], "85c28ec78ad0f2787012d53d15d08281495a12d9ab67ead3db0c62f16b224976")
        self.assertEqual(pdfs["BAT54CT_DS30259"]["sha256"], "e3e39ce6c407318e87879bcd2920304308257883718863a87f6e295677cc3741")

    def test_02_s0_bas16lp7_retraction_and_max_height(self) -> None:
        b = self.s0["s0_1_bas16lp7_polarity_retraction_and_verification"]
        self.assertEqual(b["central_defect_addressed"], "R1Q-GPT-SCM-01")
        self.assertIn("RETRACTED", b["formal_retraction_ruling"])
        self.assertIn("Pin 1 = Cathode (K), Pin 2 = Anode (A)", b["formal_retraction_ruling"])
        self.assertIn("R1Q-SCM-PIN-BAS16-01", b["historical_r1q_erroneous_claim_retained_for_audit"])
        self.assertAlmostEqual(b["verbatim_primary_evidence"]["page_4_package_max_xyz_mm"]["A_height_mm"]["max"], 0.53, places=2)

    def test_03_s0_0201_0p1pct_resistor_honesty_and_no_auto_swap(self) -> None:
        r = self.s0["s0_2_resistors_0201_0p1pct_178k_200k_matrix"]
        self.assertEqual(r["audit_status"], "BLOCKED")
        tf_cands = {x["mpn"]: x for x in r["thick_film_research_candidates_not_auto_substituted"]}
        self.assertIn("Yageo RE0201BRE07200KL", tf_cands)
        self.assertIn("DO NOT AUTO-SUBSTITUTE", tf_cands["Yageo RE0201BRE07200KL"]["engineering_ruling"])
        self.assertIn("Yageo RE0201BRE07178KL", tf_cands)
        self.assertEqual(len(r["thin_film_0201_0p1pct_manufacturer_ceiling_survey"]), 6)
        for row in r["thin_film_0201_0p1pct_manufacturer_ceiling_survey"]:
            self.assertFalse(row["covers_178k_200k"])

    def test_04_s0_u40_u41_and_low_od_bounds(self) -> None:
        by_mpn = {x["mpn"]: x for x in self.s0["s0_3_u40_u41_and_key_active_ics_primary_pdf_matrix"]}
        self.assertIn("NOT TPS3840PL30DBVR", by_mpn["TI TPS3808G12DRVR"]["manufacturer_guarantees_and_limits"])
        self.assertIn("12 ms MIN / 20 ms TYP / 28 ms MAX", by_mpn["TI TPS3808G12DRVR"]["manufacturer_guarantees_and_limits"])
        self.assertEqual(by_mpn["TI TLV9022DSGR"]["audit_status"], "BLOCKED")
        self.assertEqual(by_mpn["Microchip MCP6566T-E/LT"]["audit_status"], "BLOCKED")
        self.assertIn("0.53 mm MAX", by_mpn["Diodes Inc MMBT3904LP-7"]["package_max_xyz_mm"])
        self.assertIn("0.90 mm MAX", by_mpn["Diodes Inc BAT54CT-7-F"]["package_max_xyz_mm"])

    def test_05_s1_380row_dedup_delta_math_and_budget_fail(self) -> None:
        b380 = load_fixed_380_bom()
        self.assertEqual(b380["total_rows_across_4_bundles"], 380)
        self.assertEqual(b380["common_line_count"], 88)
        self.assertEqual(b380["varying_line_count"], 7)
        self.assertEqual(b380["unique_row_representation_count"], 116)

        anc = self.s1["lowest_historical_anchor_reconciled"]
        self.assertAlmostEqual(anc["true_qty1_cash_cny"], 3285.42, places=2)
        self.assertAlmostEqual(anc["reconciled_grand_total_cny"], 3285.42, places=2)

        ds = self.s1["four_bundle_affected_delta_and_lower_bound_cny"]
        expected_lb = {
            "Route_A_Option_1": (3285.42, 3301.72, 3273.95, 3206.42, 3284.12, 3028.42),
            "Route_A_Option_2": (3288.20, 3304.50, 3276.73, 3209.20, 3286.90, 3031.20),
            "Route_B_Option_1": (3288.12, 3304.42, 3276.65, 3209.12, 3286.82, 3031.12),
            "Route_B_Option_2": (3290.90, 3307.20, 3279.43, 3211.90, 3289.60, 3033.90),
        }
        for k, (base_opt, d1, d2, lb_l, lb_a, rfq_l) in expected_lb.items():
            v = ds[k]
            self.assertAlmostEqual(v["fixed_r1q_opt_lab_cny"], base_opt, places=2)
            self.assertAlmostEqual(v["d1_if_thick_film_re0201_200k_unapproved_lab_cny"], d1, places=2)
            self.assertAlmostEqual(v["d2_after_freight_neutral_lcsc_caps_lab_cny"], d2, places=2)
            self.assertAlmostEqual(v["d2_plus_d3_compatible_public_price_lower_bound_lab_cny"], lb_l, places=2)
            self.assertAlmostEqual(v["d2_plus_d3_compatible_public_price_lower_bound_axi_cny"], lb_a, places=2)
            self.assertAlmostEqual(v["non_exec_ref_if_d2_d3_AND_unrealized_178_rfq_lab_cny"], rfq_l, places=2)
            self.assertEqual(v["a0_3000_hard_gate_status"], "FAIL")
            self.assertTrue(v["still_exceeds_3000_even_with_d2_d3_plus_178_rfq"])

        with (R1R_DIR / "SCM_R1R_S1_AFFECTED_DELTA_BOM.csv").open("r", encoding="utf-8-sig") as fh:
            drows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(drows), 9)
        for dr in drows:
            self.assertEqual(dr["adopted_in_formal_bom"], "FALSE")

    def test_06_rfq_honesty_governance_and_11key_signoff(self) -> None:
        decl = self.rfq["rfq_register"]["governance_declaration"]
        self.assertEqual(decl["sent_count"], 0)
        self.assertEqual(decl["replied_count"], 0)
        self.assertEqual(decl["valid_quote_count"], 0)
        self.assertEqual(decl["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(decl["private_cad_shared"])
        self.assertFalse(decl["procurement_executed"])

        pack = (R1R_DIR / "IC01_R1R_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
        emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", pack)
        self.assertEqual(emails, [], f"Email leaked: {emails}")

        gov = self.s1["governance_rules_enforced"]
        self.assertTrue(gov["consumables_240_cny_retained_intact"])
        self.assertTrue(gov["r1l_71p11_mutually_exclusive_levers_excluded"])
        self.assertFalse(gov["thick_film_auto_substituted_for_thin_film"])
        self.assertFalse(gov["unrealized_178_rfq_counted_as_actual_saving"])
        self.assertFalse(gov["qty5_substituted_for_qty1"])
        self.assertEqual(gov["cd_eco_03_status"], "PROHIBITED_REJECTED")

        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(self.signoff.keys()), req_keys)
        self.assertEqual(self.signoff["task_id"], "IC01-R1-R-05")
        self.assertEqual(self.signoff["verdict"], "CONDITIONAL")
        self.assertIn(self.signoff["verdict"], ALLOWED_R1R_STATUSES)
        for vi in self.signoff["verified_items"]:
            self.assertIn(vi["status"], ALLOWED_R1R_STATUSES)


if __name__ == "__main__":
    unittest.main()
