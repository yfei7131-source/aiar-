#!/usr/bin/env python3
"""Deterministic unit & governance verification suite for ZYD HALO SCM-02 (R5-R6-R3 + IC01)."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import sys
import unittest
import zipfile
from pathlib import Path

SOURCING_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = SOURCING_DIR.parent
sys.path.insert(0, str(SOURCING_DIR))

from tools.bom_cost_engine import (  # noqa: E402
    ProcurementGovernanceError,
    ScenarioConfig,
    evaluate_reference_baseline,
    evaluate_scenario,
    export_procurement_readiness,
    load_bom_csv,
    load_json,
)
from tools.scm02_r3_engine import (  # noqa: E402
    build_ic01_r6r3_catalog,
    build_r3_merged_catalog,
    build_r3_mfg_profiles,
    run_all_and_export,
)


class TestSCM02R3Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = run_all_and_export()
        cls.r6r2_bom = load_bom_csv(SOURCING_DIR / "data" / "baseline_r6r2_bom_readonly.csv")
        cls.r6r3_bom = load_bom_csv(SOURCING_DIR / "data" / "baseline_r6r3_eco_staging_bom_readonly.csv")
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        cls.cat = build_r3_merged_catalog(cls.base_cat)
        cls.cat_ic01 = build_ic01_r6r3_catalog(cls.base_cat)
        cls.base_mfg = load_json(SOURCING_DIR / "data" / "mfg_profiles.json")
        cls.r3_mfg = load_json(SOURCING_DIR / "data" / "mfg_profiles_r3.json")
        cls.mfg_merged = build_r3_mfg_profiles(cls.base_mfg, cls.r3_mfg)

    def test_01_r6r2_master_zip_and_bom_hashes(self) -> None:
        zpath = REPO_DIR / "research" / "INT-02" / "CR01-R5-R6-R2" / "ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
        self.assertTrue(zpath.exists())
        raw = zpath.read_bytes()
        self.assertEqual(len(raw), 3358738)
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(),
            "9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df",
        )
        bom_raw = (SOURCING_DIR / "data" / "baseline_r6r2_bom_readonly.csv").read_bytes()
        self.assertEqual(
            hashlib.sha256(bom_raw).hexdigest(),
            "896fd37c851f95705db2500d609d0adf2eedc299ffa2b5cc4721fe6f1207e789",
        )
        ref = evaluate_reference_baseline(self.r6r2_bom)
        self.assertEqual(ref["line_count"], 60)
        self.assertAlmostEqual(ref["qty1_moq_cash_cny"], 2736.72, places=2)
        self.assertAlmostEqual(ref["mass_g"], 40.136, places=3)

    def test_02_historical_266p78_headroom_invalidated_and_no_free_pofv(self) -> None:
        self.assertFalse(self.summary["historical_266p78_headroom_valid"])
        self.assertFalse(self.summary["master_r6r3_2766p62_valid_as_real_cash"])
        s0 = self.summary["scenarios"]["R3-S0-HIST-INVALID"]
        self.assertFalse(s0["r3_process_meta"]["valid_for_r3_baseline"])
        s1 = self.summary["scenarios"]["R3-S1-AUDITED-TH-DEFAULT"]
        self.assertTrue(s1["r3_process_meta"]["valid_for_r3_baseline"])
        self.assertGreater(s1["r3_process_meta"]["pcb_rigid_cny"], 500.0)
        self.assertFalse(s1["totals"]["under_3000_cap"])
        self.assertGreater(s1["totals"]["per_set_cash_cny"], 3500.0)

    def test_03_hdi_backup_study_proves_budget_violation(self) -> None:
        hdi = self.summary["scenarios"]["R3-HDI-1STEP-BACKUP"]
        self.assertFalse(hdi["r3_process_meta"]["valid_for_r3_baseline"])
        self.assertFalse(hdi["totals"]["under_3000_cap"])
        self.assertGreater(hdi["totals"]["per_set_cash_cny"], 6500.0)

    def test_04_executable_r3_through_hole_paths_and_honest_zero_formal_quotes(self) -> None:
        s2b = self.summary["scenarios"]["R3-S2B-EXEC-WITH-ME01-ADOPTED"]
        s2c = self.summary["scenarios"]["R3-S2C-EXEC-LAB-SELF-ASM"]
        s3 = self.summary["scenarios"]["R3-S3-POST-RFQ-ASSUMPTION"]
        s5 = self.summary["scenarios"]["R3-S5-PILOT-QTY5-AMORTIZED"]

        self.assertTrue(s2b["totals"]["under_3000_cap"])
        self.assertTrue(s2c["totals"]["under_3000_cap"])
        self.assertFalse(s3["totals"]["reached_2000_target"])
        self.assertTrue(s5["totals"]["reached_2000_target"])
        self.assertEqual(s5["build_sets"], 5)

        for sid, sc in self.summary["scenarios"].items():
            self.assertEqual(
                sc["by_price_type_cny"]["SUPPLIER_QUOTE"],
                0.0,
                f"Scenario {sid} fabricated formal SUPPLIER_QUOTE!",
            )

    def test_05_under_rework_items_hard_locked_from_po_and_scenarios(self) -> None:
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.r6r2_bom, self.cat, strict_po_export=True)
        with self.assertRaises(ProcurementGovernanceError):
            bad_cfg = ScenarioConfig(
                scenario_id="BAD",
                name="Illegal UNDER_REWORK apply",
                description="Must raise",
                apply_candidates=["CAND-20"],
                allow_post_rework_simulation=False,
            )
            evaluate_scenario(self.r6r2_bom, self.cat, self.mfg_merged, bad_cfg)

    def test_06_sourcing_candidates_csv_contract_completeness(self) -> None:
        p = SOURCING_DIR / "SOURCING_CANDIDATES.csv"
        with p.open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        required_cols = {
            "候选ID", "版本", "审批状态", "BOM行号", "MPN", "MOQ",
            "含税单价(CNY)", "交期(工作日)", "证据索引", "查询日期",
        }
        self.assertTrue(required_cols.issubset(set(rows[0].keys())))
        self.assertEqual(len(rows), 40)
        by_id = {r["候选ID"]: r for r in rows}
        for must_have in (
            "CAND-01", "CAND-06", "CAND-14", "CAND-15", "CAND-25-WARN", "CAND-26-WARN",
            "CAND-27", "CAND-31", "CAND-32-WARN", "CAND-33",
            "CAND-34", "CAND-35", "CAND-36", "CAND-37", "CAND-38", "CAND-39", "CAND-40",
        ):
            self.assertIn(must_have, by_id)
        # Verify CAND-06 retracted due to active XO defect
        self.assertEqual(by_id["CAND-06"]["审批状态"], "REJECTED_P0_ACTIVE_XO_NOT_PASSIVE_XTAL")
        self.assertEqual(by_id["CAND-34"]["MPN"], "7D040000E01")
        self.assertEqual(by_id["CAND-36"]["MPN"], "NTS4101PT1G")
        for r in rows:
            for col in ("候选ID", "版本", "审批状态", "MPN", "交期(工作日)", "证据索引"):
                self.assertTrue(str(r[col]).strip(), f"Empty {col} in {r['候选ID']}")

    def test_07_r6r2_real_pcb_via_in_pad_audit_matches_matrix(self) -> None:
        matrix = load_json(SOURCING_DIR / "data" / "pcb_process_matrix_r3.json")
        zpath = REPO_DIR / "research" / "INT-02" / "CR01-R5-R6-R2" / "ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
        total_vias = 0
        total_in_pad = 0
        with zipfile.ZipFile(zpath) as zf:
            for pcb in (
                "06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project/PCB1_Right_Main_r6r2.kicad_pcb",
                "06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb",
                "06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project/PCB3_Right_Tail_USBC_r6r2.kicad_pcb",
            ):
                txt = zf.read(pcb).decode("utf-8", errors="replace")
                vias = [(float(x), float(y), float(s), float(d)) for x, y, s, d in re.findall(r'\(via\s+\(at\s+([-0-9.]+)\s+([-0-9.]+)\)\s+\(size\s+([0-9.]+)\)\s*\(drill\s+([0-9.]+)\)', txt)]
                fps = re.split(r'\r?\n[ \t]+\(footprint\s+', txt)
                pads = []
                for chunk in fps[1:]:
                    m_at = re.search(r'\(at\s+([-0-9.]+)\s+([-0-9.]+)(?:\s+([-0-9.]+))?\)', chunk)
                    if not m_at:
                        continue
                    fx, fy, frot = float(m_at.group(1)), float(m_at.group(2)), float(m_at.group(3) or 0.0)
                    a = math.radians(frot)
                    for pm in re.finditer(r'\(pad\s+"[^"]*"\s+smd\s+\S+\s+\(at\s+([-0-9.]+)\s+([-0-9.]+)(?:\s+[-0-9.]+)?\)\s+\(size\s+([0-9.]+)\s+([0-9.]+)\)', chunk):
                        px, py, pw, ph = float(pm.group(1)), float(pm.group(2)), float(pm.group(3)), float(pm.group(4))
                        wx = fx + px * math.cos(a) + py * math.sin(a)
                        wy = fy - px * math.sin(a) + py * math.cos(a)
                        pads.append((wx, wy, pw, ph))
                total_vias += len(vias)
                for vx, vy, vs, vd in vias:
                    if any(abs(vx - wx) <= pw / 2.0 + vd / 2.0 and abs(vy - wy) <= ph / 2.0 + vd / 2.0 for wx, wy, pw, ph in pads):
                        total_in_pad += 1
        self.assertEqual(total_vias, matrix["r6r2_measured_pcb_via_audit"]["total_vias"])
        self.assertEqual(total_in_pad, matrix["r6r2_measured_pcb_via_audit"]["total_vias_drill_inside_smd_pad"])

    def test_08_ic01_r6r3_36parts_bom_hash_and_master_reconciliation(self) -> None:
        r6r3_raw = (SOURCING_DIR / "data" / "baseline_r6r3_eco_staging_bom_readonly.csv").read_bytes()
        self.assertEqual(
            hashlib.sha256(r6r3_raw).hexdigest(),
            "409970c7ce636b8b413f48d2824c5081827d43b74dab8b8dac4a37dae4bc97c9",
        )
        ref3 = evaluate_reference_baseline(self.r6r3_bom)
        self.assertEqual(ref3["line_count"], 63)
        self.assertAlmostEqual(ref3["qty1_moq_cash_cny"], 2766.62, places=2)
        self.assertAlmostEqual(ref3["mass_g"], 40.168, places=3)

        added_qty = sum(int(r["qty_unit"]) for r in self.r6r3_bom if r["id"] in ("U5-05J", "U5-05K", "U5-05L"))
        self.assertEqual(added_qty, 36)

        wf = self.summary["master_vs_scm_waterfall"]
        self.assertAlmostEqual(wf["master_nominal_r6r3_cny"], 2766.62, places=2)
        self.assertAlmostEqual(wf["scm_audited_ic01_s1_cny"], 3617.96, places=2)
        self.assertAlmostEqual(wf["total_understatement_cny"], 851.34, places=2)
        self.assertAlmostEqual(wf["total_understatement_cny"], wf["waterfall_check_sum_cny"], places=2)

        ic = self.summary["ic01_r6r3_scenarios"]
        self.assertFalse(ic["IC01-S1-AUDITED-TH-DEFAULT"]["totals"]["under_3000_cap"])
        self.assertTrue(ic["IC01-S2B-EXEC-WITH-ME02-ADOPTED"]["totals"]["under_3000_cap"])
        self.assertTrue(ic["IC01-S2C-EXEC-LAB-SELF-ASM"]["totals"]["under_3000_cap"])
        self.assertLessEqual(self.summary["ic01_pack149_per_set_cash_cny"]["IC01-S2B-EXEC-WITH-ME02-ADOPTED"], 3000.0)
        self.assertFalse(ic["IC01-S3-POST-RFQ-ASSUMPTION"]["totals"]["reached_2000_target"])
        self.assertFalse(ic["IC01-HDI-1STEP-BACKUP"]["totals"]["under_3000_cap"])
        self.assertTrue(ic["IC01-S5-PILOT-QTY5-AMORTIZED"]["totals"]["reached_2000_target"])

        # Every IC01 scenario MUST honestly report 0.0% formal vendor quotes
        for sid, sc in ic.items():
            self.assertEqual(
                sc["by_price_type_cny"]["SUPPLIER_QUOTE"],
                0.0,
                f"IC01 scenario {sid} fabricated formal SUPPLIER_QUOTE!",
            )

    def test_09_ic01_18_under_rework_items_hard_locked_on_r6r3(self) -> None:
        po = export_procurement_readiness(self.r6r3_bom, self.cat_ic01, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["total_bom_lines"], 63)
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 18)
        for added_id in ("U5-05J", "U5-05K", "U5-05L", "U5-05A", "U5-05B"):
            self.assertIn(added_id, po["summary"]["under_rework_ids"])
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.r6r3_bom, self.cat_ic01, strict_po_export=True)

    def test_10_ic01_lf_line_endings_and_no_crlf_in_authored_files(self) -> None:
        text_exts = {".md", ".csv", ".json", ".py", ".txt", ".gitattributes"}
        crlf_offenders = []
        for p in sorted(SOURCING_DIR.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(SOURCING_DIR).as_posix()
            if "__pycache__" in rel or rel.endswith(".pyc"):
                continue
            # Upstream read-only BOM CSVs preserve exact external bytes
            if rel.startswith("data/baseline_") and rel.endswith("_readonly.csv"):
                continue
            if p.suffix.lower() in text_exts or p.name == ".gitattributes":
                if b"\r\n" in p.read_bytes():
                    crlf_offenders.append(rel)
        self.assertEqual(
            crlf_offenders,
            [],
            f"Found CRLF line endings in authored sourcing files: {crlf_offenders}",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
