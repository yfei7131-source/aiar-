#!/usr/bin/env python3
"""Deterministic verification suite for IC01-R1-F-05 (M01 component evidence, M02 DEC-04 LR-CD-01..03, M03 honest WAIT_SEND RFQs, M04 cash closure & unified SCM_SIGNOFF)."""

from __future__ import annotations

import hashlib
import re
import sys
import unittest
from pathlib import Path

SOURCING_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = SOURCING_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))

from tools.bom_cost_engine import ProcurementGovernanceError, export_procurement_readiness, load_bom_csv, load_json  # noqa: E402
from tools.scm02_r1e_recompute import ALLOWED_STATUSES, R1E_BOM_PATH, R1E_BOM_SHA_EXPECTED  # noqa: E402
from tools.scm02_r1f_recompute import (  # noqa: E402
    CENTRAL_R1F_MAIN,
    FIXED_INPUT_SHA256,
    MASTER_R1E_COMMIT,
    PRIOR_SCM_R1E_HEAD,
    build_ic01_r1f_lr_catalog,
    run_r1f_all,
)


class TestSCM02R1FVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.out = run_r1f_all()
        cls.r1e_bom = load_bom_csv(R1E_BOM_PATH)
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        cls.cat_lr = build_ic01_r1f_lr_catalog(cls.base_cat)

    def test_01_m01_component_evidence_specs_stock_and_heights(self) -> None:
        m01 = load_json(SOURCING_DIR / "SCM_R1F_COMPONENT_EVIDENCE.json")
        u19 = m01["u19_high_precision_comparator_candidates"]
        p1 = u19["recommended_primary"]
        self.assertEqual(p1["mpn"], "TLV9021IDCKR")
        self.assertIn("Open-Drain", p1["output_topology"])
        self.assertEqual(p1["guaranteed_specs"]["vos_max_25c_mv"], 1.5)
        self.assertEqual(p1["guaranteed_specs"]["vos_max_full_temp_mv"], 2.0)
        self.assertAlmostEqual(p1["mechanical_dimensions_mm"]["max_height_mm"], 1.10, places=2)
        self.assertIn("1.05", p1["mechanical_dimensions_mm"]["me04_height_alert"])

        alt_mpns = {a["mpn"]: a for a in u19["alternatives"]}
        self.assertIn("TPS3700DDCR", alt_mpns)
        self.assertAlmostEqual(alt_mpns["TPS3700DDCR"]["mechanical_dimensions_mm"]["max_height_mm"], 1.00, places=2)
        self.assertIn("TLV4021R1YKAR", alt_mpns)
        self.assertAlmostEqual(alt_mpns["TLV4021R1YKAR"]["mechanical_dimensions_mm"]["max_height_mm"], 0.35, places=2)
        rej = {r["mpn"] for r in u19["explicitly_rejected_candidates"]}
        self.assertIn("TI TLV1811DBVR", rej)

        res = m01["precision_0p1pct_resistor_candidates"]
        parts_0402 = {p["mpn"]: p for p in res["option_a_0402_stocked_102k_and_69p8k_exact_values"]["parts"]}
        self.assertIn("RT0402BRD07102KL", parts_0402)
        self.assertIn("TNPW040269K8BEED", parts_0402)
        self.assertIn("CPF0402B69K8E1", parts_0402)
        self.assertGreaterEqual(len(res["option_a_0402_stocked_102k_and_69p8k_exact_values"]["oos_0402_69k8_mpns_avoided"]), 3)

        cap = m01["cap_0402_4p7uf_10v_x5r_candidates"]
        self.assertEqual(cap["recommended_primary"]["mpn"], "CL05A475MP5NRNC")
        self.assertAlmostEqual(cap["recommended_primary"]["mechanical_dimensions_mm"]["max_height_mm"], 0.65, places=2)
        self.assertIn("0.65 mm", cap["recommended_primary"]["mechanical_dimensions_mm"]["me04_height_alert"])

    def test_02_m02_dec04_lr01_03_and_m04_post_eco_cash_closure(self) -> None:
        self.assertEqual(hashlib.sha256(R1E_BOM_PATH.read_bytes()).hexdigest(), R1E_BOM_SHA_EXPECTED)
        cash = load_json(SOURCING_DIR / "SCM_R1F_CASH_COST.json")
        gov = cash["governance_rules_enforced"]
        self.assertTrue(gov["dec04_lr_cd_01_to_03_approved"])
        self.assertEqual(gov["cd_eco_02_status"], "PENDING_APPROVAL_UNADOPTED")
        self.assertEqual(gov["cd_eco_03_status"], "REJECTED_FOR_DIRECT_ADOPTION")
        self.assertFalse(gov["consumables_80_cny_deducted"])
        self.assertFalse(gov["pre_eco_2999p99_frozen_as_final_budget"])
        self.assertFalse(gov["purchase_authorized"])
        self.assertFalse(gov["cost_gate_passed_claim_permitted"])
        self.assertEqual(gov["a0_hard_cap_cny"], 3000.0)
        self.assertEqual(gov["optimization_target_cny"], 2000.0)
        self.assertEqual(gov["formal_rfq_coverage_pct"], 0.0)

        m02 = cash["m02_dec04_purchase_quantity_optimizations"]
        self.assertAlmostEqual(m02["baseline_before_lr_cny"], 3056.45, places=2)
        self.assertAlmostEqual(m02["total_lr_cd_saving_cny"], -56.46, places=2)
        self.assertAlmostEqual(m02["pre_eco_reference_after_lr_cny"], 2999.99, places=2)
        self.assertEqual([lv["lever_id"] for lv in m02["levers"]], ["LR-CD-01", "LR-CD-02", "LR-CD-03"])
        self.assertAlmostEqual(sum(lv["engine_verified_saving_cny"] for lv in m02["levers"]), -56.46, places=2)

        for sid, sc in cash["engine_verified_pre_eco_scenarios"].items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated RFQ!")
            fb = sc["four_buckets_cny"]
            self.assertAlmostEqual(
                fb["single_set_amortized_cny"] + fb["excess_inventory_working_capital_cny"],
                fb["moq_purchase_cash_tax_incl_cny"],
                places=2,
            )

        m04 = cash["m04_post_r1f_eco_cash_closure_matrix_cny"]
        pa = m04["path_a_recommended_tlv9021_0402_0p1pct_cl05a"]
        self.assertAlmostEqual(pa["m01_eco_net_delta_cny"], 30.52, places=2)
        self.assertAlmostEqual(pa["projected_qty1_cash_cny"], 3030.51, places=2)
        self.assertFalse(pa["under_3000_cap"])
        self.assertFalse(pa["cd_eco_02_included"])
        self.assertFalse(pa["cd_eco_03_included"])
        self.assertEqual(pa["consumables_deleted_cny"], 0.0)

        po = export_procurement_readiness(self.r1e_bom, self.cat_lr, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 20)
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.r1e_bom, self.cat_lr, strict_po_export=True)

    def test_03_m03_formal_rfq_wait_send_honesty_and_dispatch_pack(self) -> None:
        rfq = load_json(SOURCING_DIR / "SCM_R1F_RFQ_REGISTER.json")
        gd = rfq["governance_declaration"]
        self.assertTrue(gd["dec04_rfq_authorized"])
        self.assertFalse(gd["dec04_purchase_authorized"])
        self.assertEqual(gd["total_rfq_groups"], 5)
        self.assertEqual(gd["sent_count"], 0)
        self.assertEqual(gd["wait_send_count"], 5)
        self.assertEqual(gd["formal_quotes_closed_count"], 0)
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
            self.assertTrue(g["critical_technical_questions"])

        pack = SOURCING_DIR / "rfq_packages" / "IC01_R1F_RFQ_01_TO_05_DISPATCH_PACK.md"
        self.assertTrue(pack.is_file())
        txt = pack.read_text(encoding="utf-8")
        for needle in ("WAIT_SEND", "NOT** a Purchase Order", "DCIR", "SOA", "0.40", "GRP220535", "LP400718"):
            self.assertIn(needle, txt)
        # Ensure zero unredacted personal email addresses leaked into public pack
        self.assertEqual(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", txt), [])

    def test_04_unified_r1f_scm_signoff_strict_schema_and_hashes(self) -> None:
        so = self.out["signoff"]
        so_active = load_json(SOURCING_DIR / "SCM_SIGNOFF.json")
        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(so.keys()), req_keys)
        self.assertEqual(so["task_id"], "IC01-R1-F-05")
        self.assertEqual(so["window"], "05_SCM")
        self.assertEqual(so["input_commits"]["central_r1f_main"], CENTRAL_R1F_MAIN)
        self.assertEqual(so["input_commits"]["master"], MASTER_R1E_COMMIT)
        self.assertEqual(so["input_commits"]["prior_scm_head"], PRIOR_SCM_R1E_HEAD)
        self.assertEqual(so["input_sha256"], FIXED_INPUT_SHA256)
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
