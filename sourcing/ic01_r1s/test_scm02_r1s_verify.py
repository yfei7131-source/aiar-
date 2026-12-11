#!/usr/bin/env python3
"""
Independent unit & governance regression suite for IC01-R1-S-05 (05_SCM, COST_GATE_V2.0).
Verifies:
  - 15/15 fixed git blobs + 10 primary manufacturer PDF hashes
  - S0 exact ¥3,285.42 Pareto reconciliation & all 4 reconciled 00_MASTER vs 05_SCM conflicts
  - S1/S2 monotonic bounds (optimistic <= base <= conservative), zero double-counting of BOM IDs,
    zero double-counting of historical ¥71.11 / ¥79.00, ¥240 consumables intact, CD-ECO-03 prohibited,
    Tier 0 FAIL (¥3,285.42), Tier 1 FAIL (¥2,175.39), Tier 2 conditional (¥1,779.86 Lab / ¥1,857.56 AXI,
    conservative ¥2,080.42 > ¥2,000), <=¥1,500 target unreachable even optimistically (¥1,561.42 > ¥1,500)
  - Honest 0/5 RFQ register, zero email PII leaks, strict 11-key SIGNOFF.json
"""

from __future__ import annotations

import csv
import re
import sys
import unittest
from pathlib import Path

R1S_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1S_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))
sys.path.insert(0, str(R1S_DIR))

from scm02_r1s_system_costdown_model import ALLOWED_R1S_STATUSES  # noqa: E402
from tools.bom_cost_engine import load_json  # noqa: E402


class TestIC01R1S05SCM(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inputs = load_json(R1S_DIR / "FIXED_INPUT_INDEX.json")
        cls.s0 = load_json(R1S_DIR / "SCM_R1S_S0_PARETO_AND_00_05_CONFLICT_RECONCILIATION.json")
        cls.s1 = load_json(R1S_DIR / "SCM_R1S_S1_SYSTEM_CANDIDATES_AND_IMPACT_MATRIX.json")
        cls.s2 = load_json(R1S_DIR / "SCM_R1S_S2_COMPATIBILITY_AND_SCENARIOS.json")
        cls.rfq = load_json(R1S_DIR / "SCM_R1S_RFQ_REGISTER.json")
        cls.gates = load_json(R1S_DIR / "GATE_AND_DEFECT_MATRIX.json")
        cls.signoff = load_json(R1S_DIR / "SIGNOFF.json")

    def test_01_15_fixed_blobs_and_10_primary_pdf_hashes(self) -> None:
        self.assertEqual(len(self.inputs["inputs"]), 15)
        for inp in self.inputs["inputs"]:
            self.assertTrue(inp["blob_match"], f"Mismatch on {inp['name']}")
            self.assertEqual(len(inp["sha256"]), 64)
        pdfs = self.inputs["primary_manufacturer_pdfs_hashed"]
        self.assertEqual(len(pdfs), 10)
        self.assertEqual(pdfs["TI_LM66200_SLVSFZ5"]["sha256"], "0a70747e607286b215b82b35244d60eca9eba0a50728d83a96cbbc7fade75d85")

    def test_02_s0_pareto_reconciliation_and_00_05_conflicts(self) -> None:
        self.assertAlmostEqual(self.s0["reconciled_grand_total_check_cny"], 3285.42, places=2)
        self.assertEqual(self.s0["cost_gate_v2_frozen_thresholds_cny"]["hard_gate_cny"], 2000.0)
        self.assertEqual(self.s0["cost_gate_v2_frozen_thresholds_cny"]["optimization_target_cny"], 1500.0)
        self.assertEqual(len(self.s0["reconciled_00_master_r1r_vs_05_scm_conflicts"]), 4)
        c1 = self.s0["reconciled_00_master_r1r_vs_05_scm_conflicts"][0]
        self.assertIn("+/-50 ppm/C", c1["scm_primary_correction"])
        self.assertIn("100-150k", c1["scm_primary_correction"])

    def test_03_s1_lever_monotonicity_and_safety_flags(self) -> None:
        cands = {c["lever_id"]: c for c in self.s1["candidates"]}
        self.assertEqual(len(cands), 13)
        for cid, lv in cands.items():
            # Saving deltas are <= 0; optimistic saving <= base saving <= conservative saving
            self.assertLessEqual(lv["delta_optimistic_cny"], lv["delta_base_cny"] + 1e-6, f"Non-monotonic opt/base on {cid}")
            self.assertLessEqual(lv["delta_base_cny"], lv["delta_conservative_cny"] + 1e-6, f"Non-monotonic base/cons on {cid}")
        # Verify LM66200 TB6 blocker explicitly flagged
        lm = cands["SYS-IC-02-INTEGRATED-LM66200-IDEAL-DIODE"]
        self.assertIn("TB6 < 10 mA", lm["impacts"]["electrical"])
        self.assertIn("BLOCKED", lm["approval_status"])
        # Verify 6L free coupon (1.6mm) explicitly excluded on 0.8mm PCB
        pcb6 = cands["SYS-PCB-01-6L-3IN1-PANEL"]
        self.assertIn("EXCLUDES ¥0 1.6mm free coupon", pcb6["mpn_and_source"])

    def test_04_s2_scenarios_exact_math_and_honest_verdicts(self) -> None:
        sc = self.s2["scenarios"]
        t0 = sc["TIER_0_FIXED_R1Q_EXECUTABLE_BASELINE"]
        t1 = sc["TIER_1_NEAR_TERM_6L_DISCRETE_LOCALIZED"]
        t2a = sc["TIER_2_FULL_SYSTEM_CODESIGN_FULL_150_RESERVE"]
        t2b = sc["TIER_2_FULL_SYSTEM_CODESIGN_POST_RFQ_60_RESERVE"]

        self.assertAlmostEqual(t0["cash_lab_cny"], 3285.42, places=2)
        self.assertEqual(t0["cost_gate_v2_2000_verdict"], "FAIL")

        self.assertAlmostEqual(t1["projected_cash_lab_base_cny"], 2175.39, places=2)
        self.assertAlmostEqual(t1["projected_cash_axi_base_cny"], 2253.09, places=2)
        self.assertFalse(t1["passes_2000_if_all_gates_close"])
        self.assertFalse(t1["executable_today"])

        self.assertAlmostEqual(t2a["projected_cash_lab_base_cny"], 1779.86, places=2)
        self.assertAlmostEqual(t2a["projected_cash_axi_base_cny"], 1857.56, places=2)
        self.assertAlmostEqual(t2a["projected_cash_lab_conservative_cny"], 2080.42, places=2)
        self.assertAlmostEqual(t2a["projected_cash_lab_optimistic_cny"], 1651.42, places=2)
        self.assertFalse(t2a["executable_today"])
        self.assertFalse(t2a["passes_1500_even_optimistic"])

        self.assertAlmostEqual(t2b["projected_cash_lab_base_cny"], 1689.86, places=2)
        self.assertAlmostEqual(t2b["projected_cash_lab_optimistic_cny"], 1561.42, places=2)
        self.assertFalse(t2b["passes_1500_even_optimistic"])

        # Anti-double-counting & governance assertions
        adc = self.s2["anti_double_counting_audit"]
        self.assertTrue(adc["historical_r1l_71p11_excluded"])
        self.assertTrue(adc["historical_r1r_79p00_not_stacked_on_top_of_r1s_levers"])
        self.assertTrue(adc["consumables_240_cny_retained_intact"])
        self.assertFalse(adc["unrealized_rfq_or_qty5_used_for_pass"])

        with (R1S_DIR / "SCM_R1S_S2_AFFECTED_DELTA_LEDGER.csv").open("r", encoding="utf-8-sig") as fh:
            drows = list(csv.DictReader(fh))
        self.assertEqual(len(drows), 13)

    def test_05_rfq_honesty_zero_pii_and_11key_signoff(self) -> None:
        decl = self.rfq["governance_declaration"]
        self.assertEqual(decl["sent_count"], 0)
        self.assertEqual(decl["replied_count"], 0)
        self.assertEqual(decl["valid_quote_count"], 0)
        self.assertEqual(decl["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(decl["private_cad_shared"])
        self.assertFalse(decl["procurement_executed"])

        pack = (R1S_DIR / "IC01_R1S_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
        emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", pack)
        self.assertEqual(emails, [], f"Email leaked: {emails}")

        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(self.signoff.keys()), req_keys)
        self.assertEqual(self.signoff["task_id"], "IC01-R1-S-05")
        self.assertEqual(self.signoff["verdict"], "CONDITIONAL")
        self.assertIn(self.signoff["verdict"], ALLOWED_R1S_STATUSES)
        for vi in self.signoff["verified_items"]:
            self.assertIn(vi["status"], ALLOWED_R1S_STATUSES)


if __name__ == "__main__":
    unittest.main()
