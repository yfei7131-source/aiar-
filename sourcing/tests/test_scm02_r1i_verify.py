#!/usr/bin/env python3
"""Deterministic verification suite for IC01-R1-I-05 (3-version H00-A / H00-B / H00-B+Option C cost separation, REF35250YBHR DSBGA mfg audit, 16x 0402 0.1% + 4x 3M supply, WAIT_SEND RFQ-01..05, unified SCM_SIGNOFF)."""

from __future__ import annotations

import csv
import re
import sys
import unittest
from pathlib import Path

SOURCING_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = SOURCING_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))

from tools.bom_cost_engine import ProcurementGovernanceError, export_procurement_readiness, load_bom_csv, load_json  # noqa: E402
from tools.scm02_r1e_recompute import ALLOWED_STATUSES  # noqa: E402
from tools.scm02_r1g_recompute import R1G_BOM_PATH  # noqa: E402
from tools.scm02_r1i_recompute import (  # noqa: E402
    CENTRAL_R1H_REVIEW,
    CENTRAL_R1I_MAIN,
    FIXED_R1I_INPUT_SHA256,
    H00A_COPPER_COMMIT,
    MASTER_R1I_COMMIT,
    PRIOR_SCM_R1G_HEAD,
    _clone_bom_for_h00b,
    build_h00b_catalog,
    run_r1i_all,
)


class TestSCM02R1IVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.out = run_r1i_all()
        cls.bom_h00a = load_bom_csv(R1G_BOM_PATH)
        cls.bom_h00b = _clone_bom_for_h00b(cls.bom_h00a, include_option_c=False)
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        cls.cat_h00b = build_h00b_catalog(cls.base_cat, dec08_level="NONE", u38_buy_qty=2, include_option_c=False)

    def test_01_items1_and_4_3version_cost_separation_and_46p57_22p51_deltas(self) -> None:
        cash = load_json(SOURCING_DIR / "SCM_R1I_VERSIONED_CASH_COST.json")
        gov = cash["governance_rules_enforced"]
        self.assertTrue(gov["strict_3_version_separation_enforced"])
        self.assertTrue(gov["cross_version_3068p37_provisional_rejected_as_formal"])
        self.assertFalse(gov["historical_2999p29_formally_adopted"])
        self.assertTrue(gov["consumables_240_cny_retained_intact"])
        self.assertFalse(gov["consumables_80_cny_deducted"])
        self.assertEqual(gov["cd_eco_02_status"], "PENDING_APPROVAL_CANDIDATE_UNADOPTED")
        self.assertEqual(gov["cd_eco_03_status"], "REJECTED_PROHIBITED")
        self.assertFalse(gov["purchase_authorized"])
        self.assertFalse(gov["cost_gate_passed_claim_permitted"])
        self.assertEqual(gov["formal_rfq_coverage_pct"], 0.0)
        self.assertEqual(gov["h00b_under_rework_locked_lines"], 24)

        rec = cash["reconciliation_of_46p57_and_22p51_eco_deltas_cny"]
        self.assertAlmostEqual(rec["v1_h00a_same_version_baseline_cny"], 3039.64, places=2)
        self.assertAlmostEqual(rec["v2_h00b_same_version_baseline_buy2_lab_cny"], 3086.21, places=2)
        self.assertAlmostEqual(rec["verified_h00b_eco_delta_cny"], 46.57, places=2)
        self.assertEqual(rec["h00b_delta_parity_diff_cny"], 0.0)
        self.assertAlmostEqual(rec["v3_h00b_plus_option_c_same_version_baseline_cny"], 3108.72, places=2)
        self.assertAlmostEqual(rec["verified_option_c_eco_delta_cny"], 22.51, places=2)
        self.assertEqual(rec["option_c_delta_parity_diff_cny"], 0.0)
        self.assertAlmostEqual(rec["combined_h00b_plus_option_c_delta_cny"], 69.08, places=2)

        vc = cash["version_comparison_and_under_3000_closure_paths"]
        self.assertFalse(vc["V2_H00B"]["can_reach_3000_without_rfq"])
        self.assertFalse(vc["V3_H00B_PLUS_OPTION_C"]["can_reach_3000_without_rfq"])
        self.assertLessEqual(vc["V2_H00B"]["after_dec08_plus_rfq_targets_axi_smt_not_exec_cny"], 3000.0)
        self.assertLessEqual(vc["V3_H00B_PLUS_OPTION_C"]["after_dec08_plus_rfq_targets_axi_smt_not_exec_cny"], 3000.0)

        for sid, sc in cash["engine_verified_scenarios"].items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated RFQ!")
            fb = sc["four_buckets_cny"]
            self.assertAlmostEqual(
                fb["single_set_amortized_cny"] + fb["excess_inventory_working_capital_cny"],
                fb["moq_purchase_cash_tax_incl_cny"],
                places=2,
            )

        with (SOURCING_DIR / "SCM_R1I_VERSIONED_BOM_DIFF.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 7)
        for r in rows:
            self.assertIn(r["audit_status"], ALLOWED_STATUSES)

        po = export_procurement_readiness(self.bom_h00b, self.cat_h00b, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 24)
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.bom_h00b, self.cat_h00b, strict_po_export=True)

    def test_02_items2_and_3_ref35250_dsbga_and_option_c_supply_evidence(self) -> None:
        ev = load_json(SOURCING_DIR / "SCM_R1I_SUPPLY_AND_MFG_EVIDENCE.json")
        self.assertEqual(ev["audit_date"], "2026-12-07")

        u38 = ev["item2_u38_ref35250ybhr_dsbga_audit"]
        self.assertEqual(u38["mpn"], "TI REF35250YBHR")
        self.assertEqual(u38["package_geometry_verified"]["max_seated_height_mm"], 0.40)
        self.assertEqual(u38["package_geometry_verified"]["ball_pitch_mm"], 0.40)
        self.assertFalse(u38["ordinary_th_pcb_manufacturability"]["requires_via_in_pad_or_pofv"])
        self.assertFalse(u38["ordinary_th_pcb_manufacturability"]["requires_hdi_microvias"])
        self.assertIn("0.656", u38["assembly_stencil_yield_and_cost_audit"]["stencil_area_ratio_calculation"])
        self.assertAlmostEqual(u38["live_supply_and_pricing_2026_12_07"]["buy2_cash_cny_tax_incl"], 42.93, places=2)
        self.assertEqual(u38["backup_only_ref3425idbvr"]["mpn"], "TI REF3425IDBVR")
        self.assertIn("BACKUP_ONLY", u38["backup_only_ref3425idbvr"]["governance_status"])

        r = ev["item3_h00b_and_option_c_resistors_and_passives_audit"]
        self.assertIn("PROHIBITED", r["strict_non_equivalence_rule"])
        optc_mpns = {x["primary_mpn"] for x in r["option_c_16x_0402_0p1pct_and_4x_3m_hysteresis"]}
        for req in ("Yageo RT0402BRD0720KL", "Yageo RT0402BRD07200KL", "Yageo RT0402BRD07187KL", "Yageo RC0201FR-073ML"):
            self.assertIn(req, optc_mpns)
        iq = r["option_c_quiescent_current_budget_impact"]
        self.assertAlmostEqual(iq["iq_increase_uA"], 123.5, places=1)
        self.assertEqual(iq["direct_bom_cost_impact_cny"], 0.0)

    def test_03_item5_rfq_wait_send_honesty_and_redacted_pack(self) -> None:
        rfq = load_json(SOURCING_DIR / "SCM_R1I_RFQ_REGISTER.json")
        gd = rfq["governance_declaration"]
        self.assertTrue(gd["dec04_rfq_authorized"])
        self.assertFalse(gd["dec04_purchase_authorized"])
        self.assertEqual(gd["sent_count"], 0)
        self.assertEqual(gd["replied_count"], 0)
        self.assertEqual(gd["formal_quotes_closed_count"], 0)
        self.assertEqual(gd["wait_send_count"], 5)
        self.assertEqual(gd["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(gd["rfq_sent_externally"])
        self.assertFalse(gd["procurement_executed"])
        for g in rfq["rfq_groups"]:
            self.assertEqual(g["status"], "WAIT_SEND")
            self.assertFalse(g["rfq_sent_externally"])
            self.assertFalse(g["formal_quote_received"])
            self.assertIsNone(g["binding_quote_cny"])

        pack = SOURCING_DIR / "rfq_packages" / "IC01_R1I_RFQ_01_TO_05_DISPATCH_PACK.md"
        self.assertTrue(pack.is_file())
        txt = pack.read_text(encoding="utf-8")
        for needle in ("IC01-R1-I-05", "cd301564", "REF35250YBHR", "AXI", "WAIT_SEND"):
            self.assertIn(needle, txt)
        self.assertEqual(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", txt), [])

    def test_04_unified_r1i_scm_signoff_strict_schema_and_hashes(self) -> None:
        so = self.out["signoff"]
        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(so.keys()), req_keys)
        self.assertEqual(so["task_id"], "IC01-R1-I-05")
        self.assertEqual(so["window"], "05_SCM")
        self.assertEqual(so["input_commits"]["central_r1i_main"], CENTRAL_R1I_MAIN)
        self.assertEqual(so["input_commits"]["central_r1h_review"], CENTRAL_R1H_REVIEW)
        self.assertEqual(so["input_commits"]["master"], MASTER_R1I_COMMIT)
        self.assertEqual(so["input_commits"]["h00a_copper_commit"], H00A_COPPER_COMMIT)
        self.assertEqual(so["input_commits"]["prior_scm_head"], PRIOR_SCM_R1G_HEAD)
        self.assertEqual(so["input_sha256"], FIXED_R1I_INPUT_SHA256)
        self.assertEqual(so["verdict"], "CONDITIONAL")
        self.assertIn(so["verdict"], ALLOWED_STATUSES)
        self.assertEqual(len(so["verified_items"]), 7)
        for item in so["verified_items"]:
            self.assertEqual(set(item.keys()), {"item_id", "expected", "actual", "status", "evidence"})
            self.assertIn(item["status"], ALLOWED_STATUSES)
        for ep in so["evidence_paths"]:
            self.assertTrue((REPO_DIR / ep).is_file(), f"Missing evidence path: {ep}")
        active_so = load_json(SOURCING_DIR / "SCM_SIGNOFF.json")
        self.assertEqual(set(active_so.keys()), req_keys)
        self.assertEqual(active_so["window"], "05_SCM")
        self.assertIn(active_so["verdict"], ALLOWED_STATUSES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
