#!/usr/bin/env python3
"""Deterministic verification suite for IC01-R1-D-VERIFY-05 (M01 BOM/330FP, M02 4-bucket cost, M03 D09-W01)."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import unittest
from pathlib import Path

SOURCING_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SOURCING_DIR))

from tools.bom_cost_engine import ProcurementGovernanceError, export_procurement_readiness, load_bom_csv, load_json  # noqa: E402
from tools.scm02_r1d_recompute import (  # noqa: E402
    R1D_BOM_PATH,
    R1D_BOM_SHA256_EXPECTED,
    build_ic01_r1d_audited_catalog,
    run_r1d_recomputation,
)


class TestSCM02R1DVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = run_r1d_recomputation()
        cls.r1d_bom = load_bom_csv(R1D_BOM_PATH)
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        cls.cat_audited = build_ic01_r1d_audited_catalog(cls.base_cat)

    def test_01_m01_r1d_66line_bom_hash_zero_drift_and_330fp_bijection(self) -> None:
        self.assertEqual(hashlib.sha256(R1D_BOM_PATH.read_bytes()).hexdigest(), R1D_BOM_SHA256_EXPECTED)
        m = self.summary["master_66line_bom_arithmetic"]
        self.assertEqual(m["line_count"], 66)
        self.assertAlmostEqual(m["moq_cash_sum_cny"], 3343.41, places=2)
        self.assertAlmostEqual(m["unit_x_moq_sum_cny"], 3343.41, places=2)
        self.assertAlmostEqual(m["single_set_amortized_sum_cny"], 2574.01, places=2)
        self.assertAlmostEqual(m["excess_moq_working_capital_nominal_cny"], 769.40, places=2)
        self.assertEqual(m["max_line_rounding_drift_cny"], 0.0)

        po = export_procurement_readiness(self.r1d_bom, self.cat_audited, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 20)
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.r1d_bom, self.cat_audited, strict_po_export=True)

        with (SOURCING_DIR / "IC01_R1D_INCREMENTAL_BOM_AND_FP_MAPPING.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(rows), 15)
        ids = {r["item_id"] for r in rows}
        for req in ("M01-01", "M01-05", "M01-06", "M01-07", "M01-08", "M01-10", "MAP-01", "MAP-02", "MAP-03", "MAP-04", "MAP-05"):
            self.assertIn(req, ids)

    def test_02_m02_four_bucket_parity_and_honest_executable_corrections(self) -> None:
        sc = self.summary["scenarios"]
        # Exact reproduction of prompt-cited parity numbers
        self.assertAlmostEqual(sc["R1D-S2C-PARITY-TH-LAB"]["totals"]["per_set_cash_cny"], 2960.60, places=2)
        self.assertAlmostEqual(sc["R1D-S2C-PARITY-TH-LAB"]["totals"]["headroom_vs_3000_cny"], 39.40, places=2)
        self.assertAlmostEqual(sc["R1D-S2E-PARITY-POFV-LAB"]["totals"]["per_set_cash_cny"], 3020.60, places=2)
        self.assertAlmostEqual(sc["R1D-S2C-PACK149-PARITY"]["totals"]["per_set_cash_cny"], 3035.60, places=2)

        # Honest SCM audit corrections (omitted 4.7uF reel + U5-05A spare + ¥80 mandatory lab consumables)
        self.assertAlmostEqual(sc["R1D-S2C-BOM-AUDITED-TH-LAB"]["totals"]["per_set_cash_cny"], 2972.05, places=2)
        self.assertAlmostEqual(sc["R1D-S2C-REAL-EXEC-TH-LAB"]["totals"]["per_set_cash_cny"], 3052.05, places=2)
        self.assertFalse(sc["R1D-S2C-REAL-EXEC-TH-LAB"]["totals"]["under_3000_cap"])
        self.assertAlmostEqual(sc["R1D-S2E-REAL-EXEC-POFV-LAB"]["totals"]["per_set_cash_cny"], 3112.05, places=2)
        self.assertAlmostEqual(sc["R1D-S2C-PACK149-REAL-EXEC"]["totals"]["per_set_cash_cny"], 3127.05, places=2)
        self.assertFalse(sc["R1D-HDI-1STEP-PROHIBITED"]["totals"]["under_3000_cap"])

        # Zero double-counting check & zero fabricated formal quotes across ALL scenarios
        for sid, r in sc.items():
            self.assertEqual(r["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated formal RFQ!")
            fb = r["four_buckets_cny"]
            self.assertAlmostEqual(
                fb["single_set_amortized_cny"] + fb["excess_inventory_working_capital_cny"],
                fb["moq_purchase_cash_tax_incl_cny"],
                places=2,
            )

    def test_03_m03_d09_w01_weight_reduction_honesty_and_unknown_markers(self) -> None:
        with (SOURCING_DIR / "D09_W01_WEIGHT_REDUCTION_SUPPLY.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        by_id = {r["cand_id"]: r for r in rows}
        self.assertGreaterEqual(len(rows), 10)
        for req in ("D09W-S01", "D09W-S02", "D09W-S03", "D09W-S04", "D09W-S05", "D09W-S06-BOUNDARY", "D09W-B01", "D09W-B02", "D09W-B03", "D09W-B04"):
            self.assertIn(req, by_id)
        # Missing manufacturer ESR/SOA MUST be honestly flagged UNKNOWN / BLOCKED
        self.assertIn("UNKNOWN / BLOCKED", by_id["D09W-B02"]["esr_dcir_transient_soa_status"])
        self.assertIn("UNKNOWN / BLOCKED", by_id["D09W-B03"]["esr_dcir_transient_soa_status"])
        self.assertIn("UNKNOWN / BLOCKED", by_id["D09W-B04"]["esr_dcir_transient_soa_status"])
        self.assertIn("EXCLUDED", by_id["D09W-S06-BOUNDARY"]["net_mass_delta_g"])

    def test_04_scm_signoff_r1d_anchors_3vias_1vip_and_governance(self) -> None:
        so = load_json(SOURCING_DIR / "SCM_SIGNOFF.json")
        self.assertEqual(so["task_id"], "IC01-R1-D-VERIFY-05")
        self.assertEqual(so["anchors"]["central_main"], "5598c9f9df619263907b5635363e2d331b556205")
        self.assertEqual(so["anchors"]["sole_master_input"], "3d4ce32749dae698642bde1d545bfbd4ad7fc2ce")
        self.assertEqual(so["anchors"]["d09_w01_freeze"], "af25bfe334c0956e6bb05fea59387adff6a54eff")
        self.assertEqual(so["footprint_330_to_bom_66_bijection"]["total_pcb_footprints"], 330)
        self.assertEqual(so["footprint_330_to_bom_66_bijection"]["purchased_on_board_smd_th"], 320)
        self.assertEqual(so["footprint_330_to_bom_66_bijection"]["non_solid_virtual_copper_and_npth"], 6)
        self.assertEqual(so["footprint_330_to_bom_66_bijection"]["dnp_footprints"], 0)
        self.assertEqual(so["pcb_and_smt_audit_3d4ce327"]["non_compliant_vias_0p35_0p20_count"], 3)
        self.assertEqual(so["pcb_and_smt_audit_3d4ce327"]["via_in_pad_count"], 1)
        self.assertEqual(so["pcb_and_smt_audit_3d4ce327"]["hdi_physically_required_count"], 0)
        self.assertEqual(so["pcb_and_smt_audit_3d4ce327"]["passives_package_counts"]["008004"], 0)
        self.assertFalse(so["m02_qty1_cash_4bucket_and_audit_corrections_cny"]["cost_gate_claim_permitted"])
        self.assertFalse(so["governance_declarations"]["procurement_placed"])
        self.assertFalse(so["governance_declarations"]["rfq_sent_without_approval"])
        self.assertFalse(so["m03_d09_w01_weight_reduction_summary"]["added_to_master_bom"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
