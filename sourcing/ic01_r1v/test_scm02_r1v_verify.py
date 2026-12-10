#!/usr/bin/env python3
"""
Independent verification test suite for ZYD HALO IC01-R1-V-05 (05 SCM).

Works identically inside the git worktree (sourcing/ic01_r1v/) and inside an
isolated extracted directory from ZYD_HALO_IC01_R1_V_05_SCM.zip.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def load_json(name: str):
    return json.loads((BASE_DIR / name).read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class TestIC01R1V05SCM(unittest.TestCase):
    def test_01_required_deliverables_and_3_primary_pdfs(self):
        required = [
            "FIXED_INPUT_INDEX.json",
            "V0_SAME_VERSION_BOM_LEDGER.json",
            "V0_SAME_VERSION_BOM_LEDGER.csv",
            "V1_CASH_COST_AND_DEPENDENCY_MATRIX.json",
            "V1_PRIMARY_SUPPLY_EVIDENCE.json",
            "V2_RFQ_EVIDENCE.json",
            "IC01_R1V_RFQ_01_TO_05_DISPATCH_PACK.md",
            "GATE_AND_DEFECT_MATRIX.json",
            "SIGNOFF.json",
            "SCM_R1V_EXECUTIVE_REPORT.md",
            "README.md",
            "scm02_r1v_same_version_engine.py",
            "test_scm02_r1v_verify.py",
            "evidence_pdfs/TI_TLV9024_TLV9034_SNOSDA3H.pdf",
            "evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
            "evidence_pdfs/TI_TPS3808_SBVS050.pdf",
        ]
        for rel in required:
            p = BASE_DIR / rel
            self.assertTrue(p.exists(), f"Missing deliverable: {rel}")
            self.assertGreater(p.stat().st_size, 0, f"Empty deliverable: {rel}")

        idx = load_json("FIXED_INPUT_INDEX.json")
        self.assertEqual(idx["verified_fixed_inputs_count"], 23)
        self.assertEqual(idx["bundled_primary_pdfs_count"], 3)
        self.assertFalse(idx["dynamic_00_or_04_r1v_consumed"])
        for pdf in idx["bundled_primary_pdfs"]:
            p = BASE_DIR / "evidence_pdfs" / pdf["filename"]
            self.assertEqual(sha256_file(p), pdf["sha256"])

    def test_02_r1u_gpt_scm_01_closure_and_v0_same_version_math(self):
        v0 = load_json("V0_SAME_VERSION_BOM_LEDGER.json")
        r1u_cls = v0["closes_defect_R1U_GPT_SCM_01"]
        ra = r1u_cls["raw_95_line_route_a_opt1_6d603068"]
        rb = r1u_cls["raw_95_line_route_b_opt1_6d603068"]

        self.assertEqual(ra["unoptimized_base_column_cny"], 3259.30)
        self.assertEqual(ra["optimized_opt_column_cny"], 3105.42)
        self.assertEqual(ra["optimized_opt_digikey_parts_cny"], 623.94)
        self.assertEqual(ra["standalone_overseas_freight_cny"], 180.00)
        self.assertEqual(ra["historical_opt_column_estimate_lab_cny"], 3285.42)
        self.assertFalse(ra["is_actual_paid_checkout"])

        self.assertEqual(rb["unoptimized_base_column_cny"], 3262.00)
        self.assertEqual(rb["optimized_opt_column_cny"], 3108.12)
        self.assertEqual(rb["route_b_opt_column_estimate_lab_cny"], 3288.12)
        self.assertEqual(rb["delta_vs_route_a_cny"], 2.70)
        self.assertFalse(rb["is_actual_paid_checkout"])
        self.assertIn("UNKNOWN", r1u_cls["actual_verified_executed_checkout_cash_cny"])

        c2 = v0["same_version_candidate_baselines"]["C2_U1C2_TLV9024RUCR_ROUTE_B_PRIORITY"]
        c3 = v0["same_version_candidate_baselines"]["C3_U1C3_TLV9034RUCR_ROUTE_B_SECONDARY"]
        self.assertEqual(c2["same_version_base_col_plus_180_lab_cny"], 3513.73)
        self.assertEqual(c2["same_version_opt_col_plus_180_lab_cny"], 3325.52)
        self.assertEqual(c2["delta_vs_historical_ra_opt_3285p42_cny"], 40.10)
        self.assertEqual(c2["same_version_opt_digikey_cart_cny"], 660.44)

        self.assertEqual(c3["same_version_base_col_plus_180_lab_cny"], 3513.28)
        self.assertEqual(c3["same_version_opt_col_plus_180_lab_cny"], 3325.07)
        self.assertEqual(c3["delta_vs_historical_ra_opt_3285p42_cny"], 39.65)
        self.assertEqual(c3["same_version_opt_digikey_cart_cny"], 660.44)

        with (BASE_DIR / "V0_SAME_VERSION_BOM_LEDGER.csv").open("r", encoding="utf-8") as f:
            rows = {r["delta_id"]: r for r in csv.DictReader(f)}
        self.assertEqual(float(rows["SAME-VERSION-C2-TOTAL"]["delta_opt_cny"]), 3325.52)
        self.assertEqual(float(rows["SAME-VERSION-C3-TOTAL"]["delta_opt_cny"]), 3325.07)

    def test_03_v1_scenarios_no_premature_reserve_cut_and_digikey_honesty(self):
        v1 = load_json("V1_CASH_COST_AND_DEPENDENCY_MATRIX.json")
        g = v1["governance_guards"]
        self.assertFalse(g["consumed_00_or_04_dynamic_r1v_head"])
        self.assertFalse(g["2229p39_used_as_c2_c3_same_version_cost"])
        self.assertFalse(g["premature_reserve_deduction_executed"])
        self.assertTrue(g["full_150_reserve_retained_all_active_c2_c3_scenarios"])
        self.assertTrue(g["consumables_240_retained_all_scenarios"])
        self.assertFalse(g["digikey_300_rmb_free_shipping_claimed_as_verified_checkout"])
        self.assertFalse(g["historical_79_or_71p11_or_revoked_170p87_430_double_counted"])
        self.assertFalse(g["four_layer_or_pdm_or_pofv_or_formal_swap_approved"])
        self.assertFalse(g["purchase_order_payment_waiver_executed"])
        self.assertFalse(g["qty5_amortized_used_as_qty1_pass"])

        expected_c2 = {
            "C2_V1_S1_CHANNEL_FREIGHT_RETAINED": (3170.62, 3184.95, 3214.62, 424.17, False),
            "C2_V1_S1_CHANNEL_COND_PUBLIC_DDP": (2990.62, 3004.95, 3064.62, 424.17, True),
            "C2_V1_S2_6L_PANEL_RFQS_FREIGHT_RETAINED": (2537.62, 2637.95, 2844.62, 424.17, False),
            "C2_V1_S2_6L_PANEL_RFQS_COND_DDP": (2357.62, 2457.95, 2694.62, 424.17, True),
            "C2_V1_S3_COMPAT_DISCRETE_FREIGHT_RETAINED": (2425.62, 2535.21, 2761.62, 307.13, False),
            "C2_V1_S3_COMPAT_DISCRETE_COND_DDP": (2245.62, 2355.21, 2611.62, 307.13, True),
        }
        for sid, (eo, eb, ec, edk, efree) in expected_c2.items():
            sc = v1["c2_same_version_scenarios"][sid]
            self.assertEqual(sc["projected_lab_opt_cny"], eo, sid)
            self.assertEqual(sc["projected_lab_base_cny"], eb, sid)
            self.assertEqual(sc["projected_lab_cons_cny"], ec, sid)
            self.assertEqual(sc["digikey_remaining_opt_cart_cny"], edk, sid)
            self.assertEqual(sc["digikey_freight_assumed_zero_unverified_checkout"], efree, sid)
            self.assertTrue(sc["full_150_reserve_retained_no_premature_cut"], sid)
            self.assertTrue(sc["consumables_240_retained"], sid)
            self.assertEqual(sc["cost_gate_v2_2000_verdict"], "FAIL", sid)

        c3_s3 = v1["c3_same_version_scenarios"]["C3_V1_S3_COMPAT_DISCRETE_COND_DDP"]
        self.assertEqual(c3_s3["projected_lab_base_cny"], 2354.76)
        self.assertEqual(c3_s3["projected_lab_opt_cny"], 2245.17)
        self.assertEqual(c3_s3["cost_gate_v2_2000_verdict"], "FAIL")

        # Historical R1-U preserved separately
        hist = v1["preserved_historical_r1u_s1_to_s4_non_same_version"]
        self.assertEqual(hist["r1u_s4_post_rfq_reserve_base_lab_cny"], 2229.39)
        self.assertEqual(hist["revoked_lm66200_and_4l_sensitivity_ref_cny"], 2380.73)

    def test_04_primary_evidence_snosda3h_and_digikey_honesty(self):
        ev = load_json("V1_PRIMARY_SUPPLY_EVIDENCE.json")
        ti = ev["primary_manufacturer_pdfs_verified"][0]
        self.assertIn("TLV9024RUCR", ti["exact_orderable_mpns"])
        self.assertIn("TLV9034RUCR", ti["exact_orderable_mpns"])
        self.assertIn("2.10 x 2.10 x 0.40 mm MAX", ti["package_and_max_xyz_mm"]["RUC0014B_X2QFN_14"])
        self.assertIn("0.100 mm", ti["package_and_max_xyz_mm"]["RUC0014B_land_and_stencil"])
        self.assertIn("BLOCKED", ti["verbatim_electrical_guarantees_and_blockers"]["low_od_tpd_blocker"])
        self.assertIn("Deleted Power-on Reset", ti["verbatim_electrical_guarantees_and_blockers"]["rev_h_por_deletion_p36"])
        self.assertIn("UNKNOWN", ti["live_commercial_supply_2026_12_11"]["lcsc_domestic_status"])
        self.assertIn("UNVERIFIED_LIVE_CHECKOUT_NOT_RUN", ev["digikey_cn_shipping_policy_honest_classification"]["live_checkout_verification_status"])
        self.assertEqual(ev["c2_c3_new_and_changed_passives_supply_2026_12_11"]["precision_0402_thin_film_3_e96_skus"]["total_3sku_lcsc_cash_cny"], 6.14)

    def test_05_v2_rfq_strict_zero_of_five(self):
        v2 = load_json("V2_RFQ_EVIDENCE.json")
        cnt = v2["rfq_counts_strict"]
        self.assertEqual(cnt["total_rfq_groups"], 5)
        self.assertEqual(cnt["actually_sent_count"], 0)
        self.assertEqual(cnt["actually_replied_count"], 0)
        self.assertEqual(cnt["valid_formal_quotes_count"], 0)
        self.assertEqual(cnt["private_cad_leaked_count"], 0)
        self.assertEqual(v2["outbound_channel_preflight"]["connected_accounts_count"], 0)
        self.assertEqual(v2["outbound_channel_preflight"]["honest_status"], "BLOCKED / WAIT_SEND")
        md = (BASE_DIR / "IC01_R1V_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
        for rid in ("RFQ-01", "RFQ-02", "RFQ-03", "RFQ-04", "RFQ-05"):
            self.assertIn(rid, md)
        self.assertIn("X2QFN-14", md)
        self.assertIn("0.100 mm", md)

    def test_06_signoff_11_keys_prose_sync_and_anti_overclaim(self):
        so = load_json("SIGNOFF.json")
        expected_keys = {
            "task_id",
            "window",
            "input_commits",
            "input_sha256",
            "verified_items",
            "closed_defects",
            "remaining_defects",
            "owner_approval_required",
            "physical_blockers",
            "evidence_paths",
            "verdict",
        }
        self.assertEqual(set(so.keys()), expected_keys)
        self.assertEqual(so["task_id"], "IC01-R1-V-05")
        self.assertEqual(so["window"], "05_SCM")
        self.assertEqual(so["verdict"], "CONDITIONAL")

        report = (BASE_DIR / "SCM_R1V_EXECUTIVE_REPORT.md").read_text(encoding="utf-8")
        so_txt = json.dumps(so, ensure_ascii=False)
        for tok in ("3,259.30", "3,105.42", "3,285.42", "3,513.73", "3,325.52", "3,184.95", "3,004.95", "2,535.21", "2,355.21", "2,245.62", "2,354.76", "307.13"):
            self.assertIn(tok, report, f"Report missing exact number {tok}")
        for tok in ("3,259.30", "3,105.42", "3,285.42", "3513.73", "3325.52", "3184.95", "3004.95", "2535.21", "2355.21", "2245.62", "2354.76", "307.13"):
            self.assertIn(tok, so_txt, f"SIGNOFF missing exact number {tok}")

        for pat in (r"structurally unreachable globally", r"mathematically impossible globally", r"全局不可达的严格证明", r"已证明.*全局最优"):
            self.assertIsNone(re.search(pat, report, re.I))
            self.assertIsNone(re.search(pat, so_txt, re.I))

    def test_07_zero_crlf_in_text_files(self):
        for p in BASE_DIR.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".json", ".csv", ".md", ".py", ".txt"}:
                self.assertNotIn(b"\r\n", p.read_bytes(), f"CRLF in {p.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    unittest.main()
