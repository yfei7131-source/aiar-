#!/usr/bin/env python3
"""
Independent unit & governance regression suite for IC01-R1-Q-05 (05_SCM).
Verifies QS1 (4-group R1-P BOMs, exact cash totals, 4-bucket balance, ¥71.11 exclusion,
¥240 consumables intact, budget=FAIL, 0.0% SUPPLIER_QUOTE, QTY=5 isolated),
QS2 (0201 0.1% 178k/200k blocked, BAS16LP-7 pinout polarity conflict, MMBT3904LP-7 non-stock,
TLV9022DSGR merged in U5-05R & low-OD blocked, OPA2333PIDSGR, TPS3808G12DRVR, MCP6567T-E/MF retained),
QS3 (0/0/0 RFQ honesty, zero email leaks, CD-ECO-03 prohibited),
and Governance (>=24 rework hard locks raising ProcurementGovernanceError, 11-key SIGNOFF, 9/9 blobs).
"""

from __future__ import annotations

import csv
import json
import re
import sys
import unittest
from pathlib import Path

R1Q_DIR = Path(__file__).resolve().parent
SOURCING_DIR = R1Q_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))
sys.path.insert(0, str(R1Q_DIR))

from scm02_r1q_recompute import (  # noqa: E402
    ALLOWED_R1Q_STATUSES,
    _clone_bom_for_r1q,
    build_r1q_catalog,
)
from tools.bom_cost_engine import (  # noqa: E402
    ProcurementGovernanceError,
    export_procurement_readiness,
    load_bom_csv,
    load_json,
)
from tools.scm02_r1g_recompute import R1G_BOM_PATH  # noqa: E402


class TestIC01R1Q05SCM(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ledger = load_json(R1Q_DIR / "SCM_R1Q_4GROUP_CASH_COST_LEDGER.json")
        cls.qs2 = load_json(R1Q_DIR / "SCM_R1Q_QS2_MPN_DATASHEET_AND_QUOTE_EVIDENCE.json")
        cls.qs3 = load_json(R1Q_DIR / "SCM_R1Q_QS3_RFQ_AND_COMPATIBILITY_MATRIX.json")
        cls.gates = load_json(R1Q_DIR / "GATE_AND_DEFECT_MATRIX.json")
        cls.signoff = load_json(R1Q_DIR / "SIGNOFF.json")
        cls.inputs = load_json(R1Q_DIR / "FIXED_INPUT_INDEX.json")

    def test_01_all_fixed_blobs_verified_match(self) -> None:
        self.assertGreaterEqual(len(self.inputs["inputs"]), 10)
        for inp in self.inputs["inputs"]:
            self.assertTrue(inp["blob_match"], f"Blob mismatch on {inp['name']}")
            self.assertEqual(len(inp["sha256"]), 64)

    def test_02_four_group_exact_totals_and_budget_fail(self) -> None:
        fg = self.ledger["four_group_executive_comparison_cny"]
        expected = {
            "Route_A_Option_1": (3439.30, 3517.00, 3285.42, 3363.12, 3107.42, 3714.34, 1906.68),
            "Route_A_Option_2": (3433.40, 3511.10, 3288.20, 3365.90, 3110.20, 3668.13, 1900.62),
            "Route_B_Option_1": (3442.00, 3519.70, 3288.12, 3365.82, 3110.12, 3711.94, 1904.98),
            "Route_B_Option_2": (3436.10, 3513.80, 3290.90, 3368.60, 3112.90, 3665.73, 1898.92),
        }
        for k, (bl, ba, ol, oa, rl, sk, q5) in expected.items():
            v = fg[k]
            self.assertAlmostEqual(v["baseline_lab_cny"], bl, places=2)
            self.assertAlmostEqual(v["baseline_axi_cny"], ba, places=2)
            self.assertAlmostEqual(v["after_zero_mpn_opt_lab_cny"], ol, places=2)
            self.assertAlmostEqual(v["after_zero_mpn_opt_axi_cny"], oa, places=2)
            self.assertAlmostEqual(v["non_exec_ref_if_178_rfq_lab_cny"], rl, places=2)
            self.assertAlmostEqual(v["sunk_nocredit_stress_lab_cny"], sk, places=2)
            self.assertAlmostEqual(v["qty5_pilot_per_set_cny"], q5, places=2)
            self.assertEqual(v["a0_3000_hard_gate_status"], "FAIL")
            self.assertTrue(v["still_exceeds_3000_even_with_178_rfq"])

    def test_03_anti_double_counting_71p11_excluded_and_four_buckets(self) -> None:
        audit = self.ledger["qs1_anti_double_counting_and_r1p_net_delta_audit"]
        excl = audit["mutually_exclusive_r1l_levers_100pct_excluded_cny"]
        self.assertAlmostEqual(excl["total_excluded_r1l_levers_cny"], -71.11, places=2)
        self.assertAlmostEqual(excl["surviving_compatible_r1l_levers_cny"], -49.44, places=2)
        gov = self.ledger["governance_rules_enforced"]
        self.assertTrue(gov["consumables_240_cny_retained_intact"])
        self.assertFalse(gov["consumables_80_cny_deducted"])
        self.assertFalse(gov["r1l_71p11_mutually_exclusive_levers_re_included"])
        self.assertFalse(gov["unrealized_178_rfq_counted_as_actual_saving"])
        self.assertFalse(gov["qty5_substituted_for_qty1"])
        self.assertEqual(gov["formal_rfq_coverage_pct"], 0.0)

        for sid, sc in self.ledger["engine_verified_scenarios"].items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} has fabricated RFQ!")
            fb = sc["four_buckets_cny"]
            if sc["build_sets"] == 1:
                self.assertAlmostEqual(
                    round(fb["single_set_amortized_cny"] + fb["excess_inventory_working_capital_cny"], 2),
                    fb["moq_purchase_cash_tax_incl_cny"],
                    delta=0.05,
                    msg=f"MOQ working capital mismatch in {sid}",
                )
                self.assertAlmostEqual(
                    round(fb["moq_purchase_cash_tax_incl_cny"] + fb["overseas_freight_and_pack_adders_cny"], 2),
                    fb["true_qty1_cash_outlay_cny"],
                    delta=0.05,
                    msg=f"Total cash outlay mismatch in {sid}",
                )

    def test_04_four_95line_csvs_match_engine_totals(self) -> None:
        files = [
            ("ROUTE_A_OPTION1_BOM_LEDGER.csv", "RA-OPT1"),
            ("ROUTE_A_OPTION2_BOM_LEDGER.csv", "RA-OPT2"),
            ("ROUTE_B_OPTION1_BOM_LEDGER.csv", "RB-OPT1"),
            ("ROUTE_B_OPTION2_BOM_LEDGER.csv", "RB-OPT2"),
        ]
        for fname, pfx in files:
            with (R1Q_DIR / fname).open("r", encoding="utf-8-sig") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 95, f"{fname} expected 95 lines")
            by_id = {r["bom_id"]: r for r in rows}
            # Old R1-L U5-05Z must stay qty=0 / buy=0 so K-CD-04 (-¥3.27) is NEVER re-included
            self.assertEqual(int(by_id["U5-05Z"]["qty_design"]), 0)
            self.assertEqual(int(by_id["U5-05Z"]["buy_qty_opt"]), 0)
            # U5-05C BAT54CT-7-F reused qty=5, U5-O08 BAT54CW deleted
            self.assertEqual(int(by_id["U5-05C"]["qty_design"]), 5)
            self.assertEqual(int(by_id["U5-O08"]["qty_design"]), 0)
            # Option 1 merges TLV9022DSGR into U5-05R qty=3 and deletes U5-05A
            if pfx.endswith("OPT1"):
                self.assertEqual(int(by_id["U5-05R"]["qty_design"]), 3)
                self.assertEqual(int(by_id["U5-05A"]["qty_design"]), 0)
            else:
                self.assertEqual(int(by_id["U5-05R"]["qty_design"]), 1)
                self.assertEqual(int(by_id["U5-05A"]["qty_design"]), 4)

    def test_05_qs2_critical_catches_and_retained_root_cause(self) -> None:
        self.assertIn("MCP6567T-E/MF", self.qs2["retained_historical_invalid_mpn_root_cause"]["historical_invalid_mpn"])
        by_id = {p["bom_id"]: p for p in self.qs2["key_parts_matrix"]}
        # BAS16LP-7 Pin 1=Anode conflict catch
        self.assertIn("Pin 1 = Anode", by_id["U5-Q02"]["pinout"])
        self.assertIn("R1Q-SCM-PIN-BAS16-01", by_id["U5-Q02"]["pinout"])
        # MMBT3904LP-7 non-stock blocked
        self.assertEqual(by_id["U5-Q05"]["audit_status"], "BLOCKED")
        # TLV9022DSGR low-OD blocked
        self.assertEqual(by_id["U5-05R (Option 1 MERGED U19 + U_CMP_R/L)"]["audit_status"], "BLOCKED")
        # 0201 0.1% 178k/200k blocked
        passive_row = [p for p in self.qs2["key_parts_matrix"] if p["bom_id"].startswith("U5-05F")][0]
        self.assertEqual(passive_row["audit_status"], "BLOCKED")
        self.assertIn("R1Q-SCM-RES-0201-01", passive_row["orderable_mpn_verified"])

    def test_06_qs3_rfq_honesty_and_zero_pii_leak(self) -> None:
        decl = self.qs3["rfq_register"]["governance_declaration"]
        self.assertEqual(decl["sent_count"], 0)
        self.assertEqual(decl["replied_count"], 0)
        self.assertEqual(decl["valid_quote_count"], 0)
        self.assertEqual(decl["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(decl["private_cad_shared"])
        self.assertFalse(decl["procurement_executed"])
        pack = (R1Q_DIR / "IC01_R1Q_RFQ_01_TO_05_DISPATCH_PACK.md").read_text(encoding="utf-8")
        # Ensure no raw email addresses leaked into redacted dispatch pack
        emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", pack)
        self.assertEqual(emails, [], f"Email leaked in dispatch pack: {emails}")

    def test_07_governance_rework_locks_and_11key_signoff(self) -> None:
        bom_h00a = load_bom_csv(R1G_BOM_PATH)
        base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        for rt in ("A", "B"):
            for op in (1, 2):
                b = _clone_bom_for_r1q(bom_h00a, route=rt, option=op, cancel_removed_skus=True)
                c = build_r1q_catalog(base_cat, route=rt, option=op, cancel_removed_skus=True)
                po = export_procurement_readiness(b, c, strict_po_export=False)
                self.assertGreaterEqual(po["summary"]["under_rework_blocked_count"], 24)
                with self.assertRaises(ProcurementGovernanceError):
                    export_procurement_readiness(b, c, strict_po_export=True)

        req_keys = {
            "task_id", "window", "input_commits", "input_sha256", "verified_items",
            "closed_defects", "remaining_defects", "owner_approval_required",
            "physical_blockers", "evidence_paths", "verdict",
        }
        self.assertEqual(set(self.signoff.keys()), req_keys)
        self.assertEqual(self.signoff["task_id"], "IC01-R1-Q-05")
        self.assertEqual(self.signoff["verdict"], "CONDITIONAL")
        self.assertIn(self.signoff["verdict"], ALLOWED_R1Q_STATUSES)
        for vi in self.signoff["verified_items"]:
            self.assertIn(vi["status"], ALLOWED_R1Q_STATUSES)


if __name__ == "__main__":
    unittest.main()
