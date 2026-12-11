#!/usr/bin/env python3
"""Deterministic verification suite for IC01-R1-E-VERIFY-05 (M01 BOM/cost, M02 mfg, M03 minimal closure & unified SCM_SIGNOFF)."""

from __future__ import annotations

import csv
import hashlib
import sys
import unittest
from pathlib import Path

SOURCING_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SOURCING_DIR))

from tools.bom_cost_engine import ProcurementGovernanceError, export_procurement_readiness, load_bom_csv, load_json  # noqa: E402
from tools.scm02_r1e_recompute import (  # noqa: E402
    ALLOWED_STATUSES,
    CENTRAL_MAIN,
    MASTER_COMMIT,
    PRIOR_SCM_HEAD,
    R1E_BOM_PATH,
    R1E_BOM_SHA_EXPECTED,
    build_ic01_r1e_audited_catalog,
    run_r1e_all,
)


class TestSCM02R1EVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.out = run_r1e_all()
        cls.r1e_bom = load_bom_csv(R1E_BOM_PATH)
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        cls.cat_r1e = build_ic01_r1e_audited_catalog(cls.base_cat)

    def test_01_m01_67line_bom_337fp_and_3056p45_reconciliation(self) -> None:
        self.assertEqual(hashlib.sha256(R1E_BOM_PATH.read_bytes()).hexdigest(), R1E_BOM_SHA_EXPECTED)
        cash = load_json(SOURCING_DIR / "SCM_CASH_COST_R1E.json")
        m = cash["master_67line_bom_arithmetic"]
        self.assertEqual(m["bom_lines_total"], 67)
        self.assertEqual(m["pcb_footprints_total"], 337)
        self.assertAlmostEqual(m["single_set_amortized_sum_cny"], 2581.68, places=2)
        self.assertAlmostEqual(m["moq_purchase_cash_sum_cny"], 3361.96, places=2)
        self.assertAlmostEqual(m["unit_x_moq_sum_cny"], 3361.96, places=2)
        self.assertEqual(m["max_line_rounding_drift_cny"], 0.0)

        rec = cash["reconciliation_of_3056p45_cny"]
        self.assertAlmostEqual(rec["reconciled_conservative_r1e_s2c_real_exec_cny"], 3056.45, places=2)
        self.assertEqual(rec["reconciliation_diff_cny"], 0.0)
        self.assertAlmostEqual(rec["subtotal_single_count_consumables_u5_39_only_cny"], 2976.45, places=2)

        for sid, sc in cash["scenarios"].items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated RFQ!")
            fb = sc["four_buckets_cny"]
            self.assertAlmostEqual(
                fb["single_set_amortized_cny"] + fb["excess_inventory_working_capital_cny"],
                fb["moq_purchase_cash_tax_incl_cny"],
                places=2,
            )

        with (SOURCING_DIR / "SCM_BOM_RECONCILIATION_R1E.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        bom_rows = [r for r in rows if r["row_scope"] == "BOM_LINE"]
        fp_rows = {r["bom_id"]: int(r["qty_design"]) for r in rows if r["row_scope"] == "FP_337_MAPPING"}
        self.assertEqual(len(bom_rows), 67)
        self.assertEqual(fp_rows["FP-MAP-PURCHASED"] + fp_rows["FP-MAP-SOLDERPAD"] + fp_rows["FP-MAP-VIRTUAL"] + fp_rows["FP-MAP-DNP"], 337)
        self.assertEqual(fp_rows["FP-MAP-DNP"], 0)
        for r in rows:
            self.assertIn(r["audit_status"], ALLOWED_STATUSES)

        po = export_procurement_readiness(self.r1e_bom, self.cat_r1e, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 20)
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.r1e_bom, self.cat_r1e, strict_po_export=True)

    def test_02_m02_manufacturing_3vias_and_01005_readiness(self) -> None:
        mfg = load_json(SOURCING_DIR / "SCM_MANUFACTURING_EVIDENCE_R1E.json")
        v = mfg["surviving_3_historical_vias_summary"]
        self.assertEqual(v["total_vias"], 3)
        self.assertEqual(v["pcb1_vip_count"], 1)
        self.assertEqual(v["bga_vips"], 0)
        self.assertFalse(v["hdi_required"])
        self.assertGreaterEqual(len(mfg["board_fab_capability_and_pricing_evidence"]), 2)
        for fb in mfg["board_fab_capability_and_pricing_evidence"]:
            self.assertEqual(fb["price_type"], "PUBLIC_ESTIMATE_NOT_FORMAL_RFQ")
            self.assertTrue(fb["source_urls"])
        p = mfg["package_01005_and_0201_assembly_readiness"]
        self.assertEqual(p["actual_r1e_board_counts"]["01005"], 0)
        self.assertEqual(p["actual_r1e_board_counts"]["008004"], 0)
        self.assertEqual(p["actual_r1e_board_counts"]["0201_total"], 215)
        self.assertFalse(p["existing_lab_self_assembly_meets_01005"])

    def test_03_m03_minimal_cost_closure_and_rfq_readiness(self) -> None:
        cl = load_json(SOURCING_DIR / "SCM_MINIMAL_COST_CLOSURE_R1E.json")
        mat = cl["pending_approval_baseline_matrix_cny"]
        self.assertAlmostEqual(mat["no_cd_eco_adopted"]["qty1_cash_cny"], 3056.45, places=2)
        self.assertAlmostEqual(mat["cd_eco_02_only"]["qty1_cash_cny"], 3030.23, places=2)
        self.assertAlmostEqual(mat["cd_eco_03_only"]["qty1_cash_cny"], 3028.18, places=2)
        self.assertAlmostEqual(mat["both_cd_eco_02_and_03"]["qty1_cash_cny"], 3001.96, places=2)
        levers = cl["three_low_risk_incremental_levers_to_close_30p23_gap_after_cd02"]
        self.assertLessEqual(len(levers), 3)
        for lv in levers:
            self.assertFalse(lv["adopted_in_formal_bom"])
        rec = cl["recommended_lowest_risk_closure_path"]
        self.assertLessEqual(rec["projected_cash_cd02_plus_lr01_lr02_cny"], 3000.0)
        self.assertLessEqual(rec["projected_cash_cd02_plus_all_3_lr_cny"], 3000.0)
        self.assertEqual(rec["consumables_deleted_cny"], 0.0)

        rfq = load_json(SOURCING_DIR / "RFQ_READINESS_R1E.json")
        self.assertEqual(rfq["governance_declaration"]["formal_quotes_closed_count"], 0)
        self.assertEqual(rfq["governance_declaration"]["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(rfq["governance_declaration"]["rfq_sent_externally"])
        self.assertFalse(rfq["governance_declaration"]["procurement_executed"])
        self.assertEqual(len(rfq["rfq_groups"]), 5)
        for g in rfq["rfq_groups"]:
            self.assertEqual(g["status"], "OPEN")
            self.assertFalse(g["formal_quote_received"])
            for field in ("price_date", "qty", "currency", "vat_status", "freight_cny", "quote_type", "direct_public_source_url"):
                self.assertTrue(str(g.get(field, "")).strip(), f"Missing {field} in {g['rfq_id']}")

    def test_04_unified_scm_signoff_strict_schema_and_statuses(self) -> None:
        so_r1e = self.out["signoff"]
        so_active = load_json(SOURCING_DIR / "SCM_SIGNOFF.json")
        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(so_r1e.keys()), req_keys)
        self.assertEqual(so_r1e["task_id"], "IC01-R1-E-VERIFY-05")
        self.assertEqual(so_r1e["window"], "05_SCM")
        self.assertEqual(so_r1e["input_commits"]["central_main"], CENTRAL_MAIN)
        self.assertEqual(so_r1e["input_commits"]["master"], MASTER_COMMIT)
        self.assertEqual(so_r1e["input_commits"]["prior_scm_head"], PRIOR_SCM_HEAD)
        self.assertEqual(so_r1e["input_sha256"]["master_updated_bom_csv"], R1E_BOM_SHA_EXPECTED)
        self.assertIn(so_r1e["verdict"], ALLOWED_STATUSES)
        self.assertGreaterEqual(len(so_r1e["verified_items"]), 7)
        for item in so_r1e["verified_items"]:
            self.assertEqual(set(item.keys()), {"item_id", "expected", "actual", "status", "evidence"})
            self.assertIn(item["status"], ALLOWED_STATUSES)
        # Active SCM_SIGNOFF.json on disk must also conform strictly to the unified schema
        self.assertEqual(set(so_active.keys()), req_keys)
        self.assertEqual(so_active["window"], "05_SCM")
        self.assertIn(so_active["verdict"], ALLOWED_STATUSES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
