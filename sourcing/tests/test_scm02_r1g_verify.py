#!/usr/bin/env python3
"""Deterministic verification suite for IC01-R1-G-05 (same-version 69-line 32aa4c89 BOM, TLV9022DSGR + peripherals + 16x legacy U5-05F, DEC-08 <=¥3,000 optimization, WAIT_SEND RFQ-01..05, unified SCM_SIGNOFF)."""

from __future__ import annotations

import csv
import hashlib
import re
import sys
import unittest
from pathlib import Path

SOURCING_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = SOURCING_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))

from tools.bom_cost_engine import ProcurementGovernanceError, export_procurement_readiness, load_bom_csv, load_json  # noqa: E402
from tools.scm02_r1e_recompute import ALLOWED_STATUSES  # noqa: E402
from tools.scm02_r1g_recompute import (  # noqa: E402
    CENTRAL_R1F_REVIEW,
    CENTRAL_R1G_MAIN,
    FIXED_R1G_INPUT_SHA256,
    MASTER_R1G_COMMIT,
    PRIOR_SCM_R1F_HEAD,
    R1G_BOM_PATH,
    R1G_BOM_SHA_EXPECTED,
    build_ic01_r1g_32aa_catalog,
    run_r1g_all,
)


class TestSCM02R1GVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.out = run_r1g_all()
        cls.r1g_bom = load_bom_csv(R1G_BOM_PATH)
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        cls.cat_32aa = build_ic01_r1g_32aa_catalog(cls.base_cat, apply_dec04_lr=True)

    def test_01_item1_tlv9022_peripherals_and_16x_legacy_u5_05f_evidence(self) -> None:
        ev = load_json(SOURCING_DIR / "SCM_R1G_COMPONENT_EVIDENCE.json")
        self.assertEqual(ev["audit_date"], "2026-12-07")
        by_id = {x["bom_id"]: x for x in ev["verified_delta_and_legacy_items"]}
        for req in ("U5-05R", "U5-05Q", "U5-23", "U5-05P", "U5-05A", "U5-05F"):
            self.assertIn(req, by_id)

        # TLV9022DSGR
        u19 = by_id["U5-05R"]
        self.assertEqual(u19["mpn"], "TI TLV9022DSGR")
        self.assertEqual(u19["live_channel_evidence_2026_12_07"]["digikey_1plus_usd_ex_vat"], 1.88)
        self.assertAlmostEqual(u19["live_channel_evidence_2026_12_07"]["audited_cash_cny_tax_incl"], 30.80, places=2)
        self.assertIn("0.80 mm MAX", u19["package_and_max_height_mm"])
        self.assertIn("R1F-HW-CMRR-01", u19["datasheet_guaranteed_specs"]["cmrr_spec_note"])

        # U5-05Q Susumu 20k/13.7k live +¥2.81 catch
        q = by_id["U5-05Q"]
        self.assertAlmostEqual(q["live_channel_evidence_2026_12_07"]["audited_10plus10_cash_cny_tax_incl"], 20.81, places=2)
        self.assertAlmostEqual(q["live_channel_evidence_2026_12_07"]["variance_vs_master_cny"], 2.81, places=2)

        # U5-23 100nF 0201 C49062 (0.33mm MAX, ¥0.00 delta)
        c23 = by_id["U5-23"]
        self.assertIn("CL03A104KP3NNNC", c23["mpn"])
        self.assertIn("0.33 mm MAX", c23["package_and_max_height_mm"])
        self.assertEqual(c23["live_channel_evidence_2026_12_07"]["delta_cash_cny"], 0.0)

        # U5-05P Samsung C23733 (¥3.89, 0.65mm MAX)
        cp = by_id["U5-05P"]
        self.assertIn("CL05A475MP5NRNC", cp["mpn"])
        self.assertAlmostEqual(cp["live_channel_evidence_2026_12_07"]["audited_cash_cny_tax_incl"], 3.89, places=2)
        self.assertIn("0.65 mm MAX", cp["package_and_max_height_mm"])

        # U5-05F 16x legacy dividers REWORK
        f = by_id["U5-05F"]
        self.assertEqual(f["audit_status"], "REWORK")
        self.assertGreaterEqual(len(f["live_channel_evidence_2026_12_07"]["recommended_stocked_option_a_0201_1pct_zero_pcb_change"]), 3)

        # Price drift watch explicitly discloses U5-06D REF3312AIDBZR
        watch_ids = {w["bom_id"] for w in ev["live_market_price_drift_watch_items"]}
        self.assertIn("U5-06D", watch_ids)

    def test_02_items2_and_3_69line_bom_338fp_cash_and_dec08_under_3000(self) -> None:
        self.assertEqual(hashlib.sha256(R1G_BOM_PATH.read_bytes()).hexdigest(), R1G_BOM_SHA_EXPECTED)
        cash = load_json(SOURCING_DIR / "SCM_R1G_CASH_COST.json")

        m = cash["master_69line_bom_arithmetic"]
        self.assertEqual(m["bom_lines_total"], 69)
        self.assertEqual(m["pcb_footprints_total"], 338)
        self.assertAlmostEqual(m["single_set_amortized_sum_cny"], 2593.19, places=2)
        self.assertAlmostEqual(m["moq_purchase_cash_sum_cny"], 3398.91, places=2)
        self.assertAlmostEqual(m["unit_x_moq_sum_cny"], 3398.91, places=2)
        self.assertEqual(m["max_line_rounding_drift_cny"], 0.0)
        self.assertAlmostEqual(m["bom_mass_g"], 40.243, places=3)

        rec = cash["reconciliation_vs_central_provisional_3036p94_cny"]
        self.assertFalse(rec["central_provisional_frozen"])
        self.assertAlmostEqual(rec["central_provisional_estimate_cny"], 3036.94, places=2)
        self.assertAlmostEqual(rec["scm_live_audited_same_version_cash_cny"], 3039.64, places=2)
        self.assertAlmostEqual(rec["variance_audited_vs_central_provisional_cny"], 2.70, places=2)

        gov = cash["governance_rules_enforced"]
        self.assertTrue(gov["consumables_240_cny_retained_intact"])
        self.assertFalse(gov["consumables_80_cny_deducted"])
        self.assertEqual(gov["cd_eco_02_status"], "PENDING_APPROVAL_CANDIDATE_UNADOPTED")
        self.assertEqual(gov["cd_eco_03_status"], "REJECTED_PROHIBITED")
        self.assertFalse(gov["central_3036p94_frozen"])
        self.assertFalse(gov["purchase_authorized"])
        self.assertFalse(gov["cost_gate_passed_claim_permitted"])
        self.assertEqual(gov["formal_rfq_coverage_pct"], 0.0)
        self.assertEqual(gov["under_rework_locked_lines"], 22)

        opt = cash["dec08_evidence_backed_optimization_to_3000_cny"]
        self.assertAlmostEqual(opt["cash_after_dec08_lr04_to_09_cny"], 3005.68, places=2)
        p1 = opt["ranked_paths_to_close_final_gap_under_3000_cny"][0]
        self.assertAlmostEqual(p1["projected_qty1_cash_cny"], 2999.29, places=2)
        self.assertTrue(p1["under_3000_cap"])
        self.assertFalse(p1["requires_cd_eco_02"])
        self.assertFalse(p1["requires_cd_eco_03"])
        self.assertEqual(p1["consumables_deleted_cny"], 0.0)
        self.assertFalse(p1["requires_formal_rfq"])
        self.assertTrue(opt["gap_vs_2000_target_summary"]["qty5_strictly_separated_from_qty1"])

        for sid, sc in cash["engine_verified_scenarios"].items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated RFQ!")
            fb = sc["four_buckets_cny"]
            self.assertAlmostEqual(
                fb["single_set_amortized_cny"] + fb["excess_inventory_working_capital_cny"],
                fb["moq_purchase_cash_tax_incl_cny"],
                places=2,
            )

        # Verify 69 BOM rows + 338 FP bijection CSV
        with (SOURCING_DIR / "SCM_R1G_BOM_RECONCILIATION.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        bom_rows = [r for r in rows if r["row_scope"] == "BOM_LINE"]
        fp_rows = {r["bom_id"]: int(r["qty_design"]) for r in rows if r["row_scope"] == "FP_338_MAPPING"}
        self.assertEqual(len(bom_rows), 69)
        self.assertEqual(sum(fp_rows.values()), 338)
        self.assertEqual(fp_rows["FP-MAP-DNP"], 0)
        for r in rows:
            self.assertIn(r["audit_status"], ALLOWED_STATUSES)

        po = export_procurement_readiness(self.r1g_bom, self.cat_32aa, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 22)
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.r1g_bom, self.cat_32aa, strict_po_export=True)

    def test_03_item4_rfq_wait_send_honesty_and_redacted_pack(self) -> None:
        rfq = load_json(SOURCING_DIR / "SCM_R1G_RFQ_REGISTER.json")
        self.assertEqual(rfq["audit_date"], "2026-12-07")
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
        self.assertEqual(gd["fabricated_sends_count"], 0)
        self.assertEqual(gd["fabricated_quotes_count"], 0)
        for g in rfq["rfq_groups"]:
            self.assertEqual(g["status"], "WAIT_SEND")
            self.assertFalse(g["rfq_sent_externally"])
            self.assertFalse(g["formal_quote_received"])
            self.assertIsNone(g["binding_quote_cny"])

        pack = SOURCING_DIR / "rfq_packages" / "IC01_R1G_RFQ_01_TO_05_DISPATCH_PACK.md"
        self.assertTrue(pack.is_file())
        txt = pack.read_text(encoding="utf-8")
        for needle in ("IC01-R1-G-05", "32aa4c89694ee1cde41ece02cd264523a6ecfe06", "WAIT_SEND", "DCIR", "SOA"):
            self.assertIn(needle, txt)
        self.assertEqual(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", txt), [])

    def test_04_unified_r1g_scm_signoff_strict_schema_and_hashes(self) -> None:
        so = self.out["signoff"]
        so_active = load_json(SOURCING_DIR / "SCM_SIGNOFF.json")
        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(so.keys()), req_keys)
        self.assertEqual(so["task_id"], "IC01-R1-G-05")
        self.assertEqual(so["window"], "05_SCM")
        self.assertEqual(so["input_commits"]["central_r1g_main"], CENTRAL_R1G_MAIN)
        self.assertEqual(so["input_commits"]["central_r1f_review"], CENTRAL_R1F_REVIEW)
        self.assertEqual(so["input_commits"]["master"], MASTER_R1G_COMMIT)
        self.assertEqual(so["input_commits"]["prior_scm_head"], PRIOR_SCM_R1F_HEAD)
        self.assertEqual(so["input_sha256"], FIXED_R1G_INPUT_SHA256)
        self.assertEqual(so["verdict"], "CONDITIONAL")
        self.assertIn(so["verdict"], ALLOWED_STATUSES)
        self.assertEqual(len(so["verified_items"]), 7)
        for item in so["verified_items"]:
            self.assertEqual(set(item.keys()), {"item_id", "expected", "actual", "status", "evidence"})
            self.assertIn(item["status"], ALLOWED_STATUSES)
        for ep in so["evidence_paths"]:
            self.assertTrue((REPO_DIR / ep).is_file(), f"Missing evidence path: {ep}")
        # Active SCM_SIGNOFF.json on disk must also conform strictly to the unified schema
        self.assertEqual(set(so_active.keys()), req_keys)
        self.assertEqual(so_active["window"], "05_SCM")
        self.assertIn(so_active["verdict"], ALLOWED_STATUSES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
