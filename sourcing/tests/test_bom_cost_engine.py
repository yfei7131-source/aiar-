#!/usr/bin/env python3
"""Automated verification tests for ZYD HALO SCM-01 BOM costing, governance, and diff engine."""

from __future__ import annotations

import copy
import csv
import sys
import unittest
from pathlib import Path

SOURCING_DIR = Path(__file__).resolve().parent.parent
if str(SOURCING_DIR.parent) not in sys.path:
    sys.path.insert(0, str(SOURCING_DIR.parent))

from sourcing.tools.bom_cost_engine import (
    ProcurementGovernanceError,
    ScenarioConfig,
    build_standard_scenarios,
    diff_boms,
    evaluate_reference_baseline,
    evaluate_scenario,
    export_procurement_readiness,
    load_bom_csv,
    load_json,
)


class TestBomCostEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data_dir = SOURCING_DIR / "data"
        cls.bom_r6 = load_bom_csv(cls.data_dir / "baseline_r6r1_bom_readonly.csv")
        cls.bom_r4 = load_bom_csv(cls.data_dir / "baseline_r5r4_bom_readonly.csv")
        cls.catalog = load_json(cls.data_dir / "price_catalog_20261204.json")
        cls.mfg = load_json(cls.data_dir / "mfg_profiles.json")
        cls.scenarios = {
            sc.scenario_id: evaluate_scenario(cls.bom_r6, cls.catalog, cls.mfg, sc)
            for sc in build_standard_scenarios()
        }

    def test_01_reference_baseline_exact_reproduction(self) -> None:
        ref = evaluate_reference_baseline(self.bom_r6)
        self.assertEqual(ref["line_count"], 60)
        self.assertAlmostEqual(ref["unit_cost_cny"], 2065.37, places=2)
        self.assertAlmostEqual(ref["qty1_moq_cash_cny"], 2733.22, places=2)
        self.assertAlmostEqual(ref["mass_g"], 40.136, places=3)
        self.assertTrue(ref["under_3000_cap"])
        self.assertAlmostEqual(ref["gap_vs_2000_target_cny"], 733.22, places=2)

    def test_02_complete_three_way_classification(self) -> None:
        base_cat = self.catalog["baseline_items"]
        self.assertEqual(len(base_cat), len(self.bom_r6))
        valid_statuses = {"CONFIRMED", "CANDIDATE", "UNDER_REWORK"}
        counts = {"CONFIRMED": 0, "CANDIDATE": 0, "UNDER_REWORK": 0}
        for row in self.bom_r6:
            bid = row["id"]
            self.assertIn(bid, base_cat, f"Missing catalog entry for {bid}")
            st = base_cat[bid]["engineering_status"]
            self.assertIn(st, valid_statuses)
            counts[st] += 1
        self.assertEqual(counts["CONFIRMED"], 26)
        self.assertEqual(counts["CANDIDATE"], 19)
        self.assertEqual(counts["UNDER_REWORK"], 15)

    def test_03_under_rework_power_items_hard_blocked_from_po(self) -> None:
        po = export_procurement_readiness(self.bom_r6, self.catalog, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 15)
        blocked_ids = {x["bom_id"] for x in po["blocked_under_rework_do_not_procure"]}
        eligible_ids = {x["bom_id"] for x in po["eligible_after_int03_signoff"]}
        self.assertTrue(blocked_ids.isdisjoint(eligible_ids))
        for must_block in ("U5-05A", "U5-05B", "U5-06A", "U5-06B", "U5-06C", "U5-06D", "U5-23A"):
            self.assertIn(must_block, blocked_ids)

        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.bom_r6, self.catalog, strict_po_export=True)

    def test_04_candidate_targeting_under_rework_blocked_by_default(self) -> None:
        cfg = ScenarioConfig(
            scenario_id="TEST_ILLEGAL_REWORK_SWAP",
            name="Should Fail",
            description="Attempt to swap UNDER_REWORK TLV9041 without explicit what-if flag",
            apply_candidates=["CAND-20"],
            allow_post_rework_simulation=False,
        )
        with self.assertRaises(ProcurementGovernanceError):
            evaluate_scenario(self.bom_r6, self.catalog, self.mfg, cfg)

    def test_05_price_type_accounting_and_zero_fabricated_quotes(self) -> None:
        for sid, sdata in self.scenarios.items():
            pt = sdata["by_price_type_cny"]
            self.assertAlmostEqual(
                pt["SUPPLIER_QUOTE"],
                0.0,
                places=2,
                msg=f"{sid} must not fabricate formal supplier quotes",
            )
            pt_sum = round(pt["ACTUAL_PUBLIC"] + pt["SUPPLIER_QUOTE"] + pt["ENGINEERING_ESTIMATE"], 2)
            self.assertAlmostEqual(
                pt_sum,
                sdata["totals"]["grand_total_cash_cny"],
                delta=0.05,
                msg=f"{sid} price-type sum mismatch",
            )

    def test_06_audited_true_cash_exposes_hidden_costs(self) -> None:
        s1 = self.scenarios["S1_AUDITED_TRUE_CASH"]
        t = s1["totals"]
        self.assertGreater(t["added_china_vat_13pct_cny"], 50.0)
        self.assertAlmostEqual(t["overseas_digikey_freight_cny"], 180.0, places=2)
        self.assertGreater(s1["assembly_breakdown_cny"]["total_cny"], 400.0)
        self.assertGreater(t["grand_total_cash_cny"], 3000.0)
        self.assertFalse(t["under_3000_cap"])

    def test_07_verified_optimizations_under_3000_and_honest_gap_vs_2000(self) -> None:
        s1_cash = self.scenarios["S1_AUDITED_TRUE_CASH"]["totals"]["grand_total_cash_cny"]
        s2a = self.scenarios["S2A_VERIFIED_SELECTIVE_SMT"]
        s2b = self.scenarios["S2B_VERIFIED_SELF_ASSEMBLY"]
        s3 = self.scenarios["S3_POST_RFQ_TARGET_ROADMAP"]

        self.assertFalse(s2a["includes_deferred_rework_items"])
        self.assertFalse(s2b["includes_deferred_rework_items"])
        self.assertFalse(s3["includes_deferred_rework_items"])

        self.assertTrue(s2a["totals"]["under_3000_cap"])
        self.assertTrue(s2b["totals"]["under_3000_cap"])
        self.assertTrue(s3["totals"]["under_3000_cap"])

        self.assertLess(s2b["totals"]["grand_total_cash_cny"], s2a["totals"]["grand_total_cash_cny"])
        self.assertLess(s2a["totals"]["grand_total_cash_cny"], s1_cash)
        self.assertLess(s3["totals"]["grand_total_cash_cny"], s2b["totals"]["grand_total_cash_cny"])

        # Honest gap check: none of S2A/S2B/S3 artificially claims <=2000 without unverified assumptions
        self.assertGreater(s2b["totals"]["gap_vs_2000_target_cny"], 0.0)
        self.assertGreater(s3["totals"]["gap_vs_2000_target_cny"], 0.0)

    def test_08_incremental_diff_r5r4_to_r6r1_reuses_cache(self) -> None:
        diff = diff_boms(self.bom_r4, self.bom_r6, self.catalog)
        self.assertEqual(diff["old_line_count"], 51)
        self.assertEqual(diff["new_line_count"], 60)
        self.assertEqual(diff["unchanged_lines_reused_from_cache"], 50)
        self.assertEqual(diff["changed_or_added_or_removed_count"], 11)
        self.assertEqual(diff["requote_required_count"], 0)
        self.assertAlmostEqual(diff["unit_cost_delta_cny"], 19.40, places=2)
        self.assertAlmostEqual(diff["ref_moq_cash_delta_cny"], 45.10, places=2)
        self.assertAlmostEqual(diff["mass_delta_g"], 0.106, places=3)

    def test_09_incremental_diff_flags_only_new_uncataloged_part(self) -> None:
        modified = copy.deepcopy(self.bom_r6)
        # Modify 1 existing qty and append 1 brand-new uncataloged MPN
        for r in modified:
            if r["id"] == "U5-22":
                r["qty_unit"] = "4"
                r["unit_cost_cny"] = "11.2"
        modified.append(
            {
                "id": "U5-99",
                "cat": "Sensor_Audio",
                "sub": "PCB1",
                "mpn": "HYPOTHETICAL-NEW-SENSOR-001",
                "desc": "Synthetic incremental change test part",
                "qty_unit": "1",
                "moq": "5",
                "unit_cny": "6.0",
                "mass_g": "0.05",
                "quote_status": "UNQUOTED",
                "source": "TBD",
                "unit_cost_cny": "6.0",
                "moq_cash_cny": "30.0",
                "pcb_bom_sync_status": "DRAFT",
            }
        )
        diff = diff_boms(self.bom_r6, modified, self.catalog)
        self.assertEqual(diff["unchanged_lines_reused_from_cache"], 59)
        self.assertEqual(diff["changed_or_added_or_removed_count"], 2)
        self.assertEqual(diff["requote_required_ids"], ["U5-99"])

    def test_10_pack149_and_qty5_amortization(self) -> None:
        s2b_142 = self.scenarios["S2B_VERIFIED_SELF_ASSEMBLY"]
        cfg_149 = [sc for sc in build_standard_scenarios() if sc.scenario_id == "S2B_VERIFIED_SELF_ASSEMBLY"][0]
        cfg_149.pack_variant = "PACK-149"
        s2b_149 = evaluate_scenario(self.bom_r6, self.catalog, self.mfg, cfg_149)
        self.assertAlmostEqual(
            s2b_149["totals"]["grand_total_cash_cny"] - s2b_142["totals"]["grand_total_cash_cny"],
            75.0,
            places=2,
        )

        s5 = self.scenarios["S5_PILOT_QTY5_AMORTIZED"]
        self.assertEqual(s5["build_sets"], 5)
        self.assertTrue(s5["totals"]["reached_2000_target"])
        self.assertLess(s5["totals"]["per_set_cash_cny"], 1200.0)

    def test_11_cross_window_deliverables_schema_when_present(self) -> None:
        # Strict RFC-4180 column alignment across ALL deliverables CSVs
        for csv_path in sorted(SOURCING_DIR.glob("*.csv")):
            with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
                raw_rows = list(csv.reader(f))
            self.assertGreater(len(raw_rows), 1, f"{csv_path.name} is empty")
            hdr_len = len(raw_rows[0])
            for idx, r in enumerate(raw_rows[1:], start=2):
                self.assertEqual(
                    len(r),
                    hdr_len,
                    f"{csv_path.name} line {idx} has {len(r)} cols != header {hdr_len}",
                )

        cand_csv = SOURCING_DIR / "SOURCING_CANDIDATES.csv"
        if cand_csv.exists():
            with cand_csv.open("r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertGreaterEqual(len(rows), 15)
            required_cols = [
                "原器件",
                "替代料",
                "型号",
                "封装",
                "数量",
                "采购来源",
                "价格",
                "库存",
                "查询日期",
                "电气差异",
                "机械差异",
                "风险",
            ]
            for col in required_cols:
                self.assertIn(col, rows[0].keys(), f"Missing required Agent 0 column: {col}")
            for r in rows:
                self.assertNotIn("APPROVED", r.get("审批状态", "").replace("UNAPPROVED", ""))
                self.assertEqual(r["查询日期"], "2026-12-04")


if __name__ == "__main__":
    unittest.main(verbosity=2)
