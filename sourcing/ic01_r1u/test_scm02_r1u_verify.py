#!/usr/bin/env python3
"""
Independent verification test suite for ZYD HALO IC01-R1-U-05 (05 SCM).

Works identically both inside the git worktree (sourcing/ic01_r1u/) and inside an
isolated extracted directory from ZYD_HALO_IC01_R1_U_05_SCM.zip.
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


class TestIC01R1U05SCM(unittest.TestCase):
    def test_01_required_deliverables_and_pdfs_present(self):
        required = [
            "FIXED_INPUT_INDEX.json",
            "U0_DEPENDENCY_COST_LEDGER.json",
            "U1_INDEPENDENT_COST_CANDIDATES.json",
            "U1_INDEPENDENT_COST_CANDIDATES.csv",
            "U1_PRIMARY_SUPPLY_EVIDENCE.json",
            "U2_RFQ_EVIDENCE.json",
            "IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md",
            "GATE_AND_DEFECT_MATRIX.json",
            "SIGNOFF.json",
            "SCM_R1U_EXECUTIVE_REPORT.md",
            "README.md",
            "scm02_r1u_independent_cost_engine.py",
            "test_scm02_r1u_verify.py",
            "evidence_pdfs/TI_BQ25170_SLUSDJ8A.pdf",
            "evidence_pdfs/TI_TPS3808_SBVS050.pdf",
        ]
        for rel in required:
            p = BASE_DIR / rel
            self.assertTrue(p.exists(), f"Missing required deliverable: {rel}")
            self.assertGreater(p.stat().st_size, 0, f"Empty deliverable: {rel}")

        idx = load_json("FIXED_INPUT_INDEX.json")
        self.assertEqual(idx["verified_fixed_inputs_count"], 20)
        self.assertEqual(idx["bundled_primary_pdfs_count"], 2)
        self.assertFalse(idx["dynamic_00_r1u_consumed"])
        for pdf in idx["bundled_primary_pdfs"]:
            p = BASE_DIR / "evidence_pdfs" / pdf["filename"]
            self.assertEqual(sha256_file(p), pdf["sha256"])

    def test_02_u0_baseline_revocation_and_2380p73_exact_math(self):
        u0 = load_json("U0_DEPENDENCY_COST_LEDGER.json")
        base = u0["authoritative_retained_baseline"]
        self.assertEqual(base["row_count"], 95)
        self.assertEqual(base["raw_95_line_subtotal_cny"], 3105.42)
        self.assertEqual(base["overseas_digikey_freight_cny"], 180.00)
        self.assertEqual(base["executable_a0_cash_lab_cny"], 3285.42)
        self.assertEqual(base["executable_a0_cash_axi_cny"], 3363.12)
        self.assertEqual(base["digikey_us_active_parts_subtotal_cny"], 623.94)
        self.assertTrue(base["historical_r1l_71p11_excluded"])
        self.assertTrue(base["historical_r1r_79p00_double_count_prevented"])

        layers = u0["strict_accounting_layer_separation_cny"]
        self.assertEqual(layers["consumables_and_validation_retained_total_cny"], 240.00)
        recomputed = round(
            layers["bom_parts_total_cash_tax_incl_cny"]
            + layers["pcb_fab_u5_29_cny"]
            + layers["fpc_fab_u5_30_cny"]
            + layers["pcba_smt_stencil_excl_60_consumables_cny"]
            + layers["consumables_and_validation_retained_total_cny"]
            + layers["overseas_freight_cny"]
            + layers["domestic_freight_u5_41_cny"]
            + layers["contingency_reserve_u5_42_cny"],
            2,
        )
        self.assertEqual(recomputed, 3285.42)
        self.assertTrue(u0["qty5_never_used_as_qty1_pass"])

        rev = u0["dec97_revocation_and_sensitivity_reconciliation"]
        self.assertEqual(rev["revoked_levers"]["SYS-IC-02-INTEGRATED-LM66200-IDEAL-DIODE"]["revoked_delta_base_cny"], -170.87)
        self.assertEqual(rev["revoked_levers"]["SYS-PCB-02-4L-3IN1-PANEL"]["revoked_delta_base_cny"], -430.00)
        self.assertEqual(round(1779.86 + 170.87 + 430.00, 2), 2380.73)
        self.assertEqual(rev["sensitivity_reference_2380p73_cny"], 2380.73)
        self.assertEqual(rev["sensitivity_reference_classification"], "SENSITIVITY_REFERENCE_ONLY_NOT_NEW_REAL_COST")
        self.assertIn("HISTORICAL_REVOKED_ARCHIVE_ONLY", rev["historical_tier2_archive"]["archive_status"])

    def test_03_u1_scenarios_overlap_mutex_and_digikey_300_rmb_floor(self):
        u1 = load_json("U1_INDEPENDENT_COST_CANDIDATES.json")
        guards = u1["governance_guards"]
        self.assertTrue(guards["independent_of_revoked_lm66200"])
        self.assertFalse(guards["four_layer_pcb_authorized"])
        self.assertFalse(guards["six_layer_panel_authorizes_pcb_edit_or_pofv"])
        self.assertFalse(guards["pdm_migration_authorized"])
        self.assertFalse(guards["consumed_00_dynamic_r1u_head"])
        self.assertFalse(guards["assumed_future_00_validation_passed"])
        self.assertFalse(guards["formal_part_swap_or_eco_executed"])
        self.assertFalse(guards["purchase_payment_waiver_executed"])
        self.assertTrue(guards["consumables_240_retained_all_scenarios"])
        self.assertFalse(guards["qty5_used_as_qty1_pass"])
        self.assertEqual(guards["cd_eco_02_status"], "UNAPPROVED_CANDIDATE_ONLY")
        self.assertEqual(guards["cd_eco_03_status"], "STRICTLY_PROHIBITED")

        lever_map = {lv["lever_id"]: lv for lv in u1["independent_levers"]}
        expected_base_labs = {
            "U0_BASELINE_EXECUTABLE_TODAY": (3285.42, 3285.42, 3285.42, 623.94),
            "U1_S1_ZERO_MPN_ZERO_RFQ_CHANNEL_ONLY": (2928.52, 2944.79, 3008.52, 356.86),
            "U1_S2_ZERO_MPN_FULL_INDEPENDENT_6L_WITH_RFQS": (2295.52, 2397.79, 2638.52, 356.86),
            "U1_S3_INDEPENDENT_6L_PLUS_COMPAT_DISCRETE_FULL_RESERVE": (2209.52, 2319.39, 2578.52, 303.20),
            "U1_S4_INDEPENDENT_6L_COMPAT_DISCRETE_POST_RFQ_60_RESERVE": (2119.52, 2229.39, 2528.52, 303.20),
        }
        for sid, (e_opt, e_base, e_cons, e_cart) in expected_base_labs.items():
            sc = u1["independent_scenarios"][sid]
            self.assertEqual(sc["projected_lab_opt_cny"], e_opt, sid)
            self.assertEqual(sc["projected_lab_base_cny"], e_base, sid)
            self.assertEqual(sc["projected_lab_cons_cny"], e_cons, sid)
            self.assertEqual(sc["digikey_cn_remaining_cart_cny"], e_cart, sid)
            self.assertGreaterEqual(e_cart, 300.00, f"digikey.cn >=300 RMB floor broken in {sid}")
            self.assertEqual(sc["projected_axi_base_cny"], round(e_base + 77.70, 2), sid)
            self.assertEqual(sc["gap_vs_2000_lab_base_cny"], round(e_base - 2000.00, 2), sid)
            self.assertEqual(sc["gap_vs_1500_lab_base_cny"], round(e_base - 1500.00, 2), sid)
            self.assertEqual(sc["cost_gate_v2_verdict"], "FAIL", sid)
            self.assertTrue(sc["consumables_240_retained"], sid)

            # Independently verify BOM non-overlap and mutex
            seen = set()
            for lid in sc["lever_ids"]:
                lv = lever_map[lid]
                for bid in lv["affected_bom_ids"]:
                    self.assertNotIn(bid, seen, f"Duplicate BOM ID {bid} in {sid}")
                    seen.add(bid)
                for mx in lv["mutually_exclusive_with"]:
                    self.assertNotIn(mx, sc["lever_ids"], f"Mutex {lid} vs {mx} in {sid}")

        # Verify CE-01 naive cart-floor violation counterexample math
        ce_map = {c["counterexample_id"]: c for c in u1["explicit_counterexamples_and_coupling_traps"]}
        ce01 = ce_map["CE-01_DIGIKEY_CN_CART_FLOOR_VIOLATION"]
        self.assertEqual(ce01["computed_remaining_digikey_cart_cny"], 237.25)
        self.assertLess(ce01["computed_remaining_digikey_cart_cny"], 300.00)
        self.assertEqual(ce_map["CE-05_CD_ECO_02_CART_FLOOR_EROSION"]["computed_remaining_digikey_cart_cny"], 264.70)

        # Verify CSV matches JSON exactly
        with (BASE_DIR / "U1_INDEPENDENT_COST_CANDIDATES.csv").open("r", encoding="utf-8") as f:
            csv_rows = list(csv.DictReader(f))
        csv_by_id = {r["id"]: r for r in csv_rows}
        for sid, (_, e_base, _, _) in expected_base_labs.items():
            self.assertEqual(float(csv_by_id[sid]["candidate_or_projected_base_lab_cny"]), e_base)
        self.assertEqual(float(csv_by_id["REF_SENSITIVITY_2380P73"]["candidate_or_projected_base_lab_cny"]), 2380.73)

    def test_04_u1_primary_evidence_bq25170_sgm40561_tps3808(self):
        ev = load_json("U1_PRIMARY_SUPPLY_EVIDENCE.json")
        pdfs = {p["part_family"][:15]: p for p in ev["primary_manufacturer_pdfs_verified"]}
        self.assertEqual(len(ev["primary_manufacturer_pdfs_verified"]), 2)
        bq = ev["primary_manufacturer_pdfs_verified"][0]
        self.assertEqual(bq["exact_orderable_mpn"], "BQ25170DSGR")
        self.assertIn("2.10 x 2.10 x 0.80 mm MAX", bq["package_and_max_xyz_mm"])
        self.assertEqual(bq["live_channel_verification_2026_12_10"]["saving_cny"], -8.90)
        tps = ev["primary_manufacturer_pdfs_verified"][1]
        self.assertIn("1.45 mm MAX", tps["package_and_max_xyz_mm"])
        self.assertIn("0.80 mm MAX", tps["package_and_max_xyz_mm"])

        pol = ev["live_distributor_policy_and_supply_audits_2026_12_10"]
        self.assertEqual(pol["digikey_cn_rmb_ddp_policy"]["free_shipping_threshold_cny"], 300.00)
        self.assertEqual(pol["digikey_cn_rmb_ddp_policy"]["shipping_fee_above_threshold_cny"], 0.00)
        self.assertIn("OUT_OF_STOCK", pol["sgm40561_oos_verification"]["stock_status"])

    def test_05_u2_rfq_honest_zero_of_five_and_zero_cad_leak(self):
        u2 = load_json("U2_RFQ_EVIDENCE.json")
        cnt = u2["rfq_counts_strict"]
        self.assertEqual(cnt["total_rfq_groups"], 5)
        self.assertEqual(cnt["actually_sent_count"], 0)
        self.assertEqual(cnt["actually_replied_count"], 0)
        self.assertEqual(cnt["valid_formal_quotes_count"], 0)
        self.assertEqual(cnt["wait_send_blocked_count"], 5)
        self.assertEqual(cnt["private_cad_leaked_count"], 0)
        self.assertEqual(cnt["fabricated_sends_or_quotes_count"], 0)
        self.assertEqual(cnt["unverified_discounts_booked_cny"], 0.00)
        self.assertEqual(u2["outbound_channel_preflight"]["connected_accounts_count"], 0)
        self.assertEqual(u2["outbound_channel_preflight"]["honest_status"], "BLOCKED / WAIT_SEND")
        dispatch_md = (BASE_DIR / "IC01_R1U_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
        for rid in ("RFQ-01", "RFQ-02", "RFQ-03", "RFQ-04", "RFQ-05"):
            self.assertIn(rid, dispatch_md)
        self.assertNotIn("@gmail.com", dispatch_md)
        self.assertNotIn("@163.com", dispatch_md)

    def test_06_signoff_11_keys_cross_file_prose_sync_and_anti_overclaim(self):
        so = load_json("SIGNOFF.json")
        required_keys = {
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
        self.assertEqual(set(so.keys()), required_keys)
        self.assertEqual(so["task_id"], "IC01-R1-U-05")
        self.assertEqual(so["window"], "05_SCM")
        self.assertEqual(so["verdict"], "CONDITIONAL")
        allowed_status = {"PASS", "CONDITIONAL", "REWORK", "BLOCKED", "NOT_RUN"}
        for item in so["verified_items"]:
            self.assertIn(item["status"], allowed_status)

        report_md = (BASE_DIR / "SCM_R1U_EXECUTIVE_REPORT.md").read_text(encoding="utf-8")
        signoff_str = json.dumps(so, ensure_ascii=False)
        for token in (
            "3,285.42",
            "2,380.73",
            "2,944.79",
            "2,397.79",
            "2,319.39",
            "2,229.39",
            "2,119.52",
            "303.20",
            "237.25",
        ):
            self.assertIn(token, report_md, f"Report missing exact number {token}")

        for token_so in ("3,285.42", "2,380.73", "2944.79", "2397.79", "2319.39", "2229.39", "2119.52", "303.20"):
            self.assertIn(token_so, signoff_str, f"SIGNOFF missing exact number {token_so}")

        # Anti-overclaim check (R1S-GPT-SCM-02 permanently enforced!)
        forbidden_patterns = [
            r"structurally unreachable globally",
            r"mathematically impossible globally",
            r"proves .* globally impossible",
            r"全局不可达的严格证明",
            r"已证明.*全局最优",
        ]
        for text in (report_md, signoff_str):
            for pat in forbidden_patterns:
                self.assertIsNone(re.search(pat, text, flags=re.IGNORECASE), f"Forbidden overclaim matched: {pat}")

    def test_07_zero_crlf_in_text_deliverables(self):
        text_exts = {".json", ".csv", ".md", ".py", ".txt"}
        for p in BASE_DIR.rglob("*"):
            if p.is_file() and p.suffix.lower() in text_exts:
                raw = p.read_bytes()
                self.assertNotIn(b"\r\n", raw, f"CRLF found in {p.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    unittest.main()
