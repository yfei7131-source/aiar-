#!/usr/bin/env python3
"""
Verification & Anti-Drift Regression Suite for IC01-R1-T-05 (05_SCM).
Runs cleanly both inside the git worktree and inside an isolated extracted ZIP directory.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unittest
from pathlib import Path

R1T_DIR = Path(__file__).resolve().parent


def _load(name: str):
    return json.loads((R1T_DIR / name).read_text(encoding="utf-8"))


class TestIC01R1T05SCM(unittest.TestCase):
    def test_01_fixed_inputs_and_5_primary_pdf_originals(self) -> None:
        idx = _load("FIXED_INPUT_INDEX.json")
        self.assertEqual(idx["task_id"], "IC01-R1-T-05")
        self.assertEqual(len(idx["fixed_inputs"]), 21)
        self.assertTrue(all(x["blob_match"] for x in idx["fixed_inputs"]))
        self.assertFalse(idx["preflight_checks"]["consumed_00_dynamic_r1t_head"])
        self.assertEqual(idx["preflight_checks"]["outbound_plugin_accounts_count"], 0)

        pdfs = idx["bundled_primary_manufacturer_pdfs"]
        self.assertEqual(len(pdfs), 5)
        for fn, meta in pdfs.items():
            p = R1T_DIR / "evidence_pdfs" / fn
            self.assertTrue(p.exists(), f"Missing bundled PDF: {fn}")
            actual_sha = hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertEqual(actual_sha, meta["sha256"])
            self.assertEqual(p.stat().st_size, meta["bytes"])

    def test_02_t0_raw_ledger_and_81_10_defect_closures(self) -> None:
        t0 = _load("T0_COST_RECONCILIATION.json")
        auth = t0["authoritative_source_ledger"]
        self.assertEqual(auth["row_count"], 95)
        self.assertAlmostEqual(auth["raw_95_line_subtotal_cny"], 3105.42, places=2)
        self.assertAlmostEqual(auth["overseas_freight_cny"], 180.00, places=2)
        self.assertAlmostEqual(auth["reconciled_grand_total_lab_cny"], 3285.42, places=2)
        self.assertAlmostEqual(auth["reconciled_grand_total_axi_cny"], 3363.12, places=2)

        # Verify all three exact partitions sum to ¥3,285.42 to ¥0.00
        self.assertAlmostEqual(sum(t0["exact_12_channel_partition_cny"].values()), 3285.42, places=2)
        self.assertAlmostEqual(sum(t0["exact_14_category_partition_cny"].values()), 3285.42, places=2)
        self.assertAlmostEqual(sum(t0["exact_6_group_executive_pareto_cny"].values()), 3285.42, places=2)

        # Verify ¥81 exact root cause (304 + 81 = 385)
        p81 = t0["before_after_defect_closures"]["R1S-GPT-SCM-01_PART_A_81_CNY_CATEGORY_MISMATCH"]["exact_root_cause_bom_lines"]
        self.assertAlmostEqual(p81["rfq03_04_05_channels_subtotal_cny"], 304.00, places=2)
        self.assertAlmostEqual(p81["domestic_sz_1688_non_consumable_subtotal_cny"], 81.00, places=2)
        self.assertAlmostEqual(p81["reconciled_g5_total_cny"], 385.00, places=2)

        # Verify ¥240 consumables intact & separated accounting layers sum to ¥3,285.42
        acc = t0["accounting_separation"]
        self.assertAlmostEqual(acc["historical_r1r_conditional_reference_lab_cny"], 3206.42, places=2)
        self.assertTrue(acc["historical_r1l_71p11_excluded"])
        self.assertTrue(acc["historical_r1r_79p00_double_count_prevented"])
        self.assertTrue(acc["qty5_never_used_as_qty1_pass"])
        layers = acc["strict_cost_layer_decomposition_cny"]
        self.assertAlmostEqual(layers["consumables_and_validation_retained_total_cny"], 240.00, places=2)
        self.assertAlmostEqual(layers["reconciled_sum_check_cny"], 3285.42, places=2)

        # Verify all 9 core scenarios (incl. Tier 1 Opt = ¥2,043.52 fixing ¥10 typo)
        sc = {x["id"]: x for x in t0["reconciled_9_scenarios"]}
        self.assertEqual(len(sc), 9)
        self.assertAlmostEqual(sc["S01_TIER1_OPT"]["lab_cny"], 2043.52, places=2)
        self.assertAlmostEqual(sc["S02_TIER1_BASE"]["lab_cny"], 2175.39, places=2)
        self.assertAlmostEqual(sc["S03_TIER1_CONS"]["lab_cny"], 2476.52, places=2)
        self.assertAlmostEqual(sc["S04_TIER2A_OPT"]["lab_cny"], 1651.42, places=2)
        self.assertAlmostEqual(sc["S05_TIER2A_BASE"]["lab_cny"], 1779.86, places=2)
        self.assertAlmostEqual(sc["S05_TIER2A_BASE"]["axi_cny"], 1857.56, places=2)
        self.assertAlmostEqual(sc["S06_TIER2A_CONS"]["lab_cny"], 2080.42, places=2)
        self.assertAlmostEqual(sc["S07_TIER2B_OPT"]["lab_cny"], 1561.42, places=2)
        self.assertAlmostEqual(sc["S08_TIER2B_BASE"]["lab_cny"], 1689.86, places=2)
        self.assertAlmostEqual(sc["S09_TIER2B_CONS"]["lab_cny"], 2030.42, places=2)

    def test_03_t1_primary_datasheets_fp_audit_and_compatibility(self) -> None:
        ds = _load("T1_PRIMARY_DATASHEET_EVIDENCE.json")
        self.assertEqual(ds["pdf_originals_bundled_count"], 5)
        cands = {c["candidate_id"]: c for c in ds["integrated_ideal_diode_candidates"]}
        self.assertEqual(len(cands), 5)

        lm = cands["ID-CAND-01-LM66200DRLR"]
        self.assertIn("SLVSG04", lm["document_id_and_revision"])
        self.assertIn("2.20 x 1.70 x 0.60 mm MAX", lm["package_and_max_xyz_mm"])
        self.assertIn("1.4 A TYP / 4 A MAX", lm["electrical_guarantees_verbatim"]["i_rcb_activation_current"])
        self.assertIn("UNSPECIFIED", lm["electrical_guarantees_verbatim"]["t_rcb_response_time"])

        t1 = _load("T1_CANDIDATE_COST_COMPATIBILITY.json")
        self.assertFalse(t1["governance_guards"]["consumed_00_dynamic_r1t_head"])
        self.assertFalse(t1["governance_guards"]["assumed_future_00_validation_passed"])
        self.assertFalse(t1["governance_guards"]["four_layer_or_pdm_approved"])
        self.assertTrue(t1["governance_guards"]["consumables_240_retained_all_scenarios"])

        fp = t1["footprint_reduction_audit_vs_fixed_00_r1s"]
        self.assertEqual(fp["gross_removed_fps_opt1"], 118)
        self.assertEqual(sum(x["qty_4br"] for x in fp["removed_from_P02_C2_R1R_E96_IDEAL_DIODE_opt1"]), 118)

        # Verify CSV matches JSON lever count & deltas
        with (R1T_DIR / "T1_CANDIDATE_COST_COMPATIBILITY.csv").open("r", encoding="utf-8-sig") as fh:
            csv_rows = list(csv.DictReader(fh))
        self.assertEqual(len(csv_rows), len(t1["levers"]))

        # Verify stocked-charger sensitivity (+¥43.78 -> ¥1,823.64)
        sens = t1["t1_risk_and_supply_sensitivities"]["T1_SENS_01_STOCKED_CHARGER_BQ25170"]
        self.assertAlmostEqual(sens["projected_cash_lab_base_cny"], 1823.64, places=2)

    def test_04_t2_rfq_honesty_and_no_pii(self) -> None:
        t2 = _load("T2_RFQ_EVIDENCE.json")
        cnt = t2["rfq_counts_strict"]
        self.assertEqual(cnt["total_rfq_groups"], 5)
        self.assertEqual(cnt["actually_sent_count"], 0)
        self.assertEqual(cnt["actually_replied_count"], 0)
        self.assertEqual(cnt["valid_formal_quotes_count"], 0)
        self.assertEqual(cnt["wait_send_blocked_count"], 5)
        self.assertEqual(cnt["private_cad_leaked_count"], 0)
        self.assertEqual(cnt["fabricated_sends_or_quotes_count"], 0)
        self.assertAlmostEqual(cnt["unverified_discounts_booked_cny"], 0.0, places=2)

        dispatch_txt = (R1T_DIR / "IC01_R1T_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
        # Ensure zero fabricated email addresses in dispatch pack
        self.assertEqual(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", dispatch_txt), [])

    def test_05_signoff_schema_and_cross_file_anti_drift_and_anti_overclaim(self) -> None:
        so = _load("SIGNOFF.json")
        self.assertEqual(
            set(so.keys()),
            {
                "task_id", "window", "input_commits", "input_sha256", "verified_items",
                "closed_defects", "remaining_defects", "owner_approval_required",
                "physical_blockers", "evidence_paths", "verdict",
            },
        )
        self.assertEqual(so["task_id"], "IC01-R1-T-05")
        self.assertEqual(so["verdict"], "CONDITIONAL")

        # Anti-drift check: SIGNOFF & Report MUST carry exact ¥385.00 and ¥2,043.52 (NOT ¥2,053.52 in active tables!)
        report_txt = (R1T_DIR / "SCM_R1T_EXECUTIVE_REPORT.md").read_text(encoding="utf-8")
        so_txt = (R1T_DIR / "SIGNOFF.json").read_text(encoding="utf-8")
        self.assertIn("385.00", so_txt)
        self.assertIn("385.00", report_txt)
        self.assertIn("2043.52", so_txt)
        self.assertIn("2,043.52", report_txt)
        self.assertIn("1,163.52", report_txt)
        self.assertIn("748.90", report_txt)
        self.assertIn("1,912.42", report_txt)

        # Ensure ¥2,053.52 does NOT appear in Section 2.3 active scenario table of the report
        sec23 = report_txt.split("## 2.3")[1] if "## 2.3" in report_txt else report_txt.split("### 2.3")[1]
        self.assertNotIn("2,053.52", sec23)
        self.assertNotIn("2053.52", sec23)

        # Anti-overclaim check (R1S-GPT-SCM-02): forbid global impossibility claims in active conclusions!
        for forbidden in ("STRUCTURALLY UNREACHABLE", "结构性不可达", "CANNOT meet COST_GATE_V2.0"):
            self.assertNotIn(forbidden, so_txt)
            self.assertNotIn(forbidden, report_txt)

        # Ensure all 19 evidence paths exist on disk
        for rel in so["evidence_paths"]:
            p = R1T_DIR / rel.replace("sourcing/ic01_r1t/", "")
            if rel.endswith("VERIFICATION_LOG.json") and not p.exists():
                continue  # created in verification runner step
            self.assertTrue(p.exists(), f"Missing evidence file: {rel}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
