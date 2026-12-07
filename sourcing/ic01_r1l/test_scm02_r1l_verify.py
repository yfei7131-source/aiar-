#!/usr/bin/env python3
"""Deterministic verification suite for IC01-R1-L-05 (K02-B/K03-D same-version BOM & cash cost, phantom MCP6566 credit audit, WSON/USON/DSBGA mfg, tiered cost-down roadmap, honest WAIT_SEND RFQ-01..05, unified SIGNOFF.json)."""

from __future__ import annotations

import csv
import re
import sys
import unittest
from pathlib import Path

R1L_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1L_DIR.parent
REPO_DIR = SOURCING_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))
sys.path.insert(0, str(R1L_DIR))

from tools.bom_cost_engine import (  # noqa: E402
    ProcurementGovernanceError,
    export_procurement_readiness,
    load_bom_csv,
    load_json,
)
from tools.scm02_r1e_recompute import ALLOWED_STATUSES  # noqa: E402
from tools.scm02_r1g_recompute import R1G_BOM_PATH  # noqa: E402
from scm02_r1l_recompute import (  # noqa: E402
    CENTRAL_R1K_REVIEW,
    CENTRAL_R1L_MAIN,
    FIXED_R1L_INPUT_SHA256,
    MASTER_R1L_COMMIT,
    PRIOR_SCM_R1I_HEAD,
    _clone_bom_for_k02b_k03d,
    build_k02b_k03d_catalog,
    run_r1l_all,
)


class TestSCM02R1LVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.out = run_r1l_all()
        cls.bom_h00a = load_bom_csv(R1G_BOM_PATH)
        cls.bom_k = _clone_bom_for_k02b_k03d(cls.bom_h00a, cancel_removed_skus=True)
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        cls.cat_k = build_k02b_k03d_catalog(cls.base_cat, cancel_removed_skus=True, tier1_k_opt=False, tier2_dec08_level="NONE")

    def test_01_t01_same_version_cost_phantom_credit_and_governance(self) -> None:
        cash = load_json(R1L_DIR / "SCM_R1L_CASH_COST_LEDGER.json")
        hist = cash["verified_historical_baselines_cny"]
        self.assertAlmostEqual(hist["H00_A_formal_cleanup"], 3039.64, places=2)
        self.assertAlmostEqual(hist["H00_B_isolated_power_eco"], 3086.21, places=2)
        self.assertAlmostEqual(hist["H00_B_plus_Option_C_lab"], 3108.72, places=2)
        self.assertAlmostEqual(hist["H00_B_plus_Option_C_axi_smt"], 3186.42, places=2)

        aud = cash["t01_audit_of_r1k_provisional_and_phantom_mcp6566_credit"]
        self.assertFalse(aud["provisional_adopted_as_formal"])
        ph = aud["critical_audit_finding_phantom_mcp6566_overcredit"]
        self.assertAlmostEqual(ph["actual_u5_05a_cost_in_h00b_optc_baseline_cny"], 26.22, places=2)
        self.assertAlmostEqual(ph["master_claimed_credit_cny"], -54.05, places=2)
        self.assertAlmostEqual(ph["phantom_overcredit_error_cny"], 27.83, places=2)

        pcl = aud["purchase_cancellation_ledger_cny"]
        self.assertEqual(pcl["already_purchased_sunk_cny"], 0.0)
        self.assertEqual(pcl["non_cancellable_committed_cny"], 0.0)
        self.assertAlmostEqual(pcl["unpurchased_pre_po_cancellable_u5_05a_mcp6566_cny"], -26.22, places=2)
        self.assertAlmostEqual(pcl["unpurchased_pre_po_cancellable_3p0M_sku_cny"], -4.64, places=2)
        self.assertAlmostEqual(pcl["total_valid_pre_po_cancellable_credit_cny"], -30.86, places=2)

        s = aud["scm_live_audited_k02b_k03d_summary_cny"]
        self.assertAlmostEqual(s["true_gross_added_before_credits_cny"], 203.59, places=2)
        self.assertAlmostEqual(s["true_valid_pre_po_cancellable_credits_cny"], -30.86, places=2)
        self.assertAlmostEqual(s["true_net_delta_vs_h00b_optc_cny"], 172.73, places=2)
        self.assertAlmostEqual(s["variance_net_delta_vs_master_140p47_cny"], 32.26, places=2)
        self.assertAlmostEqual(s["true_audited_k02b_k03d_lab_cancellable_cny"], 3281.45, places=2)
        self.assertAlmostEqual(s["true_audited_k02b_k03d_axi_cancellable_cny"], 3359.15, places=2)
        self.assertAlmostEqual(s["true_audited_k02b_k03d_lab_sunk_nocredit_cny"], 3312.31, places=2)
        self.assertAlmostEqual(s["true_audited_k02b_k03d_axi_sunk_nocredit_cny"], 3390.01, places=2)

        gov = cash["governance_rules_enforced"]
        self.assertTrue(gov["consumables_240_cny_retained_intact"])
        self.assertFalse(gov["consumables_80_cny_deducted"])
        self.assertEqual(gov["cd_eco_02_status"], "PENDING_APPROVAL_CANDIDATE_UNADOPTED")
        self.assertEqual(gov["cd_eco_03_status"], "REJECTED_PROHIBITED")
        self.assertFalse(gov["historical_2999p29_approved"])
        self.assertFalse(gov["obsolete_r1j_205k_or_3m_mixed"])
        self.assertEqual(gov["formal_rfq_coverage_pct"], 0.0)
        self.assertFalse(gov["purchase_authorized"])
        self.assertFalse(gov["cost_gate_passed_claim_permitted"])
        self.assertEqual(gov["under_rework_locked_lines"], 30)
        self.assertTrue(gov["historical_24_rework_locks_preserved"])

        for sid, sc in cash["engine_verified_scenarios"].items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated RFQ!")
            fb = sc["four_buckets_cny"]
            self.assertGreaterEqual(fb["overseas_freight_and_pack_adders_cny"], 0.0, f"{sid} negative freight bucket!")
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

        with (R1L_DIR / "K02B_K03D_LINE_BY_LINE_BOM_LEDGER.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 77)
        by_id = {r["bom_id"]: r for r in rows}
        self.assertEqual(by_id["U5-05A"]["qty_design"], "0")
        self.assertEqual(float(by_id["U5-05A"]["line_cash_base_cny"]), 0.0)
        self.assertIn("REMOVED_PRE_PO_CANCELLABLE", by_id["U5-05A"]["purchase_status"])
        self.assertIn("ZERO 205k", by_id["U5-05F"]["mpn"])
        self.assertEqual(by_id["U5-05U"]["mpn"], "TI TPS3808G25DRVR")
        self.assertEqual(by_id["U5-05V"]["mpn"], "TI TPS3897ADRYR")
        self.assertEqual(by_id["U5-05Y"]["mpn"], "TI TLV9021IDCKR")

        po = export_procurement_readiness(self.bom_k, self.cat_k, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 30)
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.bom_k, self.cat_k, strict_po_export=True)

    def test_02_t02_live_supply_and_wson_uson_dsbga_manufacturing(self) -> None:
        ev = load_json(R1L_DIR / "SCM_R1L_SUPPLY_AND_MFG_EVIDENCE.json")
        self.assertEqual(ev["audit_date"], "2026-12-08")
        excl = ev["obsolete_r1j_parts_exclusion_verified"]
        self.assertEqual(excl["205k_resistor_count_in_k_bom"], 0)
        self.assertEqual(excl["3p0M_resistor_count_in_k_bom"], 0)

        mpns_blob = " | ".join(item["mpn"] for item in ev["t02_component_supply_audit"])
        for req in (
            "TPS3808G25DRVR",
            "TPS3897ADRYR",
            "TLV9021IDCKR",
            "RT0402BRD0751K1L",
            "GRM0335C1H221JA01D",
            "RC0201FR-0710ML",
            "RC0201FR-07130KL",
        ):
            self.assertIn(req, mpns_blob)

        mfg = ev["t02_wson_uson_dsbga_manufacturing_audit"]
        self.assertIn("NEVER proves assembly pass", mfg["governance_rule"])
        pkgs = {p["package"].split(" ")[0]: p for p in mfg["packages"]}
        self.assertAlmostEqual(pkgs["4-DSBGA"]["stencil_area_ratio_0p08mm"], 0.656, places=3)
        self.assertFalse(pkgs["4-DSBGA"]["ipc7525_ar_ge_0p66_pass"])
        self.assertAlmostEqual(pkgs["6-WSON"]["stencil_area_ratio_0p08mm"], 1.125, places=3)
        self.assertAlmostEqual(pkgs["6-USON"]["stencil_area_ratio_0p08mm"], 0.893, places=3)
        self.assertTrue(any("1.10 mm" in x for x in ev["conditional_mechanical_risks_for_04_me"]))

    def test_03_t03_cost_down_roadmap_gaps_and_qty5_separation(self) -> None:
        rm = load_json(R1L_DIR / "SCM_R1L_COST_DOWN_ROADMAP.json")
        t1 = rm["tier1_k02b_k03d_zero_mpn_qty_and_channel_levers"]
        t2 = rm["tier2_inherited_dec08_and_optc_zero_mpn_levers"]
        t3 = rm["tier3_historical_rfq_target_band_not_executable_today"]
        self.assertAlmostEqual(t1["total_real_saving_cny"], -77.65, places=2)
        self.assertAlmostEqual(t2["incremental_saving_cny"], -42.90, places=2)
        self.assertAlmostEqual(t2["cumulative_t1_plus_t2_real_saving_cny"], -120.55, places=2)
        self.assertAlmostEqual(t2["cash_after_t1_t2_lab_cny"], 3160.90, places=2)
        self.assertAlmostEqual(t2["cash_after_t1_t2_axi_cny"], 3238.60, places=2)
        self.assertAlmostEqual(t2["remaining_gap_to_3000_lab_cny"], 160.90, places=2)
        self.assertAlmostEqual(t2["remaining_gap_to_3000_axi_cny"], 238.60, places=2)
        self.assertAlmostEqual(t2["remaining_gap_to_2000_lab_cny"], 1160.90, places=2)
        self.assertAlmostEqual(t2["remaining_gap_to_2000_axi_cny"], 1238.60, places=2)

        self.assertAlmostEqual(t3["rfq_saving_assumption_cny"], -178.0, places=2)
        self.assertAlmostEqual(t3["projected_lab_cny"], 2982.90, places=2)
        self.assertAlmostEqual(t3["projected_axi_cny"], 3060.60, places=2)
        self.assertTrue(t3["lab_reaches_3000"])
        self.assertFalse(t3["axi_reaches_3000"])
        self.assertAlmostEqual(t3["remaining_gap_to_3000_axi_even_after_178_rfq_cny"], 60.60, places=2)

        for opt in rm["tier4_additional_tech_or_owner_approval_required_options"]:
            self.assertFalse(opt["adopted"])
        prohib = " | ".join(rm["prohibited_options"])
        self.assertIn("CD-ECO-03", prohib)
        self.assertIn("2,999.29", prohib)

        q5 = rm["qty5_pilot_amortization_strictly_separated"]
        self.assertAlmostEqual(q5["qty5_per_set_cny"], 1694.64, places=2)
        self.assertTrue(q5["under_2000_target"])

    def test_04_t04_rfq_wait_send_honesty_and_no_private_cad(self) -> None:
        rfq = load_json(R1L_DIR / "SCM_R1L_RFQ_REGISTER.json")
        gd = rfq["governance_declaration"]
        self.assertTrue(gd["dec04_rfq_authorized"])
        self.assertFalse(gd["dec04_purchase_authorized"])
        self.assertEqual(gd["sent_count"], 0)
        self.assertEqual(gd["replied_count"], 0)
        self.assertEqual(gd["valid_quote_count"], 0)
        self.assertEqual(gd["wait_send_count"], 5)
        self.assertEqual(gd["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(gd["rfq_sent_externally"])
        self.assertFalse(gd["procurement_executed"])
        self.assertFalse(gd["private_cad_shared"])
        for g in rfq["rfq_groups"]:
            self.assertEqual(g["status"], "WAIT_SEND")
            self.assertFalse(g["rfq_sent_externally"])
            self.assertFalse(g["formal_quote_received"])
            self.assertIsNone(g["binding_quote_cny"])

        pack = R1L_DIR / "IC01_R1L_RFQ_01_TO_05_DISPATCH_PACK.md"
        self.assertTrue(pack.is_file())
        txt = pack.read_text(encoding="utf-8")
        for needle in ("IC01-R1-L-05", "1db37ef3", "Zero Private CAD", "AXI", "WAIT_SEND"):
            self.assertIn(needle, txt)
        self.assertEqual(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", txt), [])

    def test_05_t05_unified_signoff_strict_schema_and_sync(self) -> None:
        so_r1l = load_json(R1L_DIR / "SIGNOFF.json")
        so_top = load_json(SOURCING_DIR / "SCM_SIGNOFF.json")
        self.assertEqual(so_r1l, so_top)
        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(so_r1l.keys()), req_keys)
        self.assertEqual(so_r1l["task_id"], "IC01-R1-L-05")
        self.assertEqual(so_r1l["window"], "05_SCM")
        self.assertEqual(so_r1l["input_commits"]["central_r1l_main"], CENTRAL_R1L_MAIN)
        self.assertEqual(so_r1l["input_commits"]["central_r1k_review"], CENTRAL_R1K_REVIEW)
        self.assertEqual(so_r1l["input_commits"]["master"], MASTER_R1L_COMMIT)
        self.assertEqual(so_r1l["input_commits"]["prior_scm_head"], PRIOR_SCM_R1I_HEAD)
        self.assertEqual(so_r1l["input_sha256"], FIXED_R1L_INPUT_SHA256)
        self.assertEqual(so_r1l["verdict"], "CONDITIONAL")
        self.assertIn(so_r1l["verdict"], ALLOWED_STATUSES)
        self.assertEqual(len(so_r1l["verified_items"]), 6)
        for item in so_r1l["verified_items"]:
            self.assertEqual(set(item.keys()), {"item_id", "expected", "actual", "status", "evidence"})
            self.assertIn(item["status"], ALLOWED_STATUSES)
        for ep in so_r1l["evidence_paths"]:
            self.assertTrue((REPO_DIR / ep).is_file(), f"Missing evidence path: {ep}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
