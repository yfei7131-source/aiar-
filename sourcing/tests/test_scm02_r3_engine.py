#!/usr/bin/env python3
"""Deterministic unit & governance verification suite for ZYD HALO SCM-02 (R5-R6-R3 + IC01-R1)."""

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
    build_ic01_r1b_ab28e60c_catalog,
    build_ic01_r1c_8e0a2cee_catalog,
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
        cls.r6r3_bom = load_bom_csv(SOURCING_DIR / "data" / "baseline_r6r3_ic01_284696a2_bom_readonly.csv")
        cls.ab28_bom = load_bom_csv(SOURCING_DIR / "data" / "baseline_r6r3_ic01r1b_ab28e60c_bom_readonly.csv")
        cls.r1c_bom = load_bom_csv(SOURCING_DIR / "data" / "baseline_r6r3_ic01r1c_8e0a2cee_bom_readonly.csv")
        cls.base_cat = load_json(SOURCING_DIR / "data" / "price_catalog_20261204.json")
        cls.cat = build_r3_merged_catalog(cls.base_cat)
        cls.cat_ic01 = build_ic01_r6r3_catalog(cls.base_cat)
        cls.cat_r1b = build_ic01_r1b_ab28e60c_catalog(cls.base_cat)
        cls.cat_r1c = build_ic01_r1c_8e0a2cee_catalog(cls.base_cat)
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
        self.assertEqual(len(rows), 47)
        by_id = {r["候选ID"]: r for r in rows}
        for must_have in (
            "CAND-01", "CAND-06", "CAND-28", "CAND-34", "CAND-35", "CAND-36",
            "CAND-37", "CAND-38", "CAND-39", "CAND-40", "CAND-41", "CAND-42",
            "CAND-43", "CAND-44", "CAND-45", "CAND-46", "CAND-47",
        ):
            self.assertIn(must_have, by_id)
        self.assertEqual(by_id["CAND-01"]["审批状态"], "REJECTED_TOP_PORT_1P25MM_DOA")
        self.assertEqual(by_id["CAND-06"]["审批状态"], "REJECTED_P0_ACTIVE_XO_NOT_PASSIVE_XTAL")
        self.assertEqual(by_id["CAND-28"]["审批状态"], "REJECTED_BY_MASTER_284696a2_SPICE_TB6")
        self.assertEqual(by_id["CAND-34"]["MPN"], "7D040000E01")
        self.assertEqual(by_id["CAND-36"]["MPN"], "NTS4101PT1G")
        self.assertEqual(by_id["CAND-41"]["MPN"], "DMP2240UW-7")
        self.assertEqual(by_id["CAND-42"]["MPN"], "USB4505-03-0-A")
        self.assertEqual(by_id["CAND-43"]["MPN"], "CSD85301Q2")
        self.assertEqual(by_id["CAND-45"]["MPN"], "DMM-4026-B-I2S-R")
        self.assertEqual(by_id["CAND-46"]["MPN"], "TPD1E10B06DPYR")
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

    def test_08_ic01_r1_284696a2_bom_hash_and_master_reconciliation(self) -> None:
        r6r3_raw = (SOURCING_DIR / "data" / "baseline_r6r3_ic01_284696a2_bom_readonly.csv").read_bytes()
        self.assertEqual(
            hashlib.sha256(r6r3_raw).hexdigest(),
            "e2588ed31d0c9a20bab079ab255cf91d2f98f11afcf87b0f54346c28e91ba29d",
        )
        ref3 = evaluate_reference_baseline(self.r6r3_bom)
        self.assertEqual(ref3["line_count"], 63)
        self.assertAlmostEqual(ref3["qty1_moq_cash_cny"], 2766.62, places=2)
        self.assertAlmostEqual(ref3["mass_g"], 40.168, places=3)

        added_qty = sum(int(r["qty_unit"]) for r in self.r6r3_bom if r["id"] in ("U5-05J", "U5-05K", "U5-05L"))
        self.assertEqual(added_qty, 36)

        wf = self.summary["master_vs_scm_waterfall"]
        self.assertAlmostEqual(wf["master_nominal_r6r3_cny"], 2766.62, places=2)
        self.assertAlmostEqual(wf["scm_audited_ic01_s1_cny"], 3639.66, places=2)
        self.assertAlmostEqual(wf["total_understatement_cny"], 873.04, places=2)
        self.assertAlmostEqual(wf["total_understatement_cny"], wf["waterfall_check_sum_cny"], places=2)

        ic = self.summary["ic01_r6r3_scenarios"]
        self.assertFalse(ic["IC01-S1-AUDITED-TH-DEFAULT"]["totals"]["under_3000_cap"])
        self.assertTrue(ic["IC01-S2B-EXEC-WITH-ME02-ADOPTED"]["totals"]["under_3000_cap"])
        self.assertGreater(self.summary["ic01_pack149_per_set_cash_cny"]["IC01-S2B-EXEC-WITH-ME02-ADOPTED"], 3000.0)
        self.assertTrue(ic["IC01-S2C-EXEC-LAB-SELF-ASM"]["totals"]["under_3000_cap"])
        self.assertLessEqual(self.summary["ic01_pack149_per_set_cash_cny"]["IC01-S2C-EXEC-LAB-SELF-ASM"], 3000.0)
        self.assertFalse(ic["IC01-S3-POST-RFQ-ASSUMPTION"]["totals"]["reached_2000_target"])
        self.assertFalse(ic["IC01-HDI-1STEP-BACKUP"]["totals"]["under_3000_cap"])
        self.assertTrue(ic["IC01-S5-PILOT-QTY5-AMORTIZED"]["totals"]["reached_2000_target"])

        for sid, sc in ic.items():
            self.assertEqual(
                sc["by_price_type_cny"]["SUPPLIER_QUOTE"],
                0.0,
                f"IC01-R1 scenario {sid} fabricated formal SUPPLIER_QUOTE!",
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

    def test_11_ic01_r1_mandatory_deliverables_completeness_and_honesty(self) -> None:
        # 1. BOM_RECONCILIATION.csv (updated to 66 lines on unified 8e0a2cee)
        with (SOURCING_DIR / "BOM_RECONCILIATION.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rec_rows = list(csv.DictReader(fh))
        self.assertEqual(len(rec_rows), 66)
        rec_map = {r["bom_id"]: r for r in rec_rows}
        self.assertEqual(rec_map["U5-16"]["reconciliation_verdict"], "PASS_VERIFIED_IN_8E0A2CEE")
        self.assertEqual(rec_map["U5-19A"]["reconciliation_verdict"], "PASS_VERIFIED_IN_8E0A2CEE")
        self.assertEqual(rec_map["U5-22B"]["change_vs_ab28e60c"], "ADDED_IN_8E0A2CEE")
        self.assertEqual(rec_map["U5-05N"]["change_vs_ab28e60c"], "ADDED_IN_8E0A2CEE")

        # 2. FOOTPRINT_VERIFIED.csv (40 rows on 8e0a2cee)
        with (SOURCING_DIR / "FOOTPRINT_VERIFIED.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            fp_rows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(fp_rows), 40)
        fp_mpns = " ".join(r["mpn_verified"] for r in fp_rows)
        for key_mpn in (
            "USB4505-03-0-A", "DMM-4026-B-I2S-R", "CSD85301Q2", "TPD1E10B06DPYR",
            "NTS4101PT1G", "NST3946DXV6T1G", "FH35C-25S-0.3SHW(50)", "DF40C-10DP-0.4V(51)",
            "BQ25170DSGR", "LP400718", "MAX98357AETE+T",
        ):
            self.assertIn(key_mpn, fp_mpns)

        # 3. QTY1_CASH_COST.csv (anchored to unified 66-line 8e0a2cee BOM)
        with (SOURCING_DIR / "QTY1_CASH_COST.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            cash_rows = {r["bom_id"]: r for r in csv.DictReader(fh)}
        self.assertEqual(cash_rows["GRAND_TOTAL_PACK142"]["S1_r1c_audited_th_cny"], "4083.92")
        self.assertEqual(cash_rows["GRAND_TOTAL_PACK142"]["S2B_exec_th_me02_cny"], "3115.90")
        self.assertEqual(cash_rows["GRAND_TOTAL_PACK149"]["S2B_exec_th_me02_cny"], "3190.90")
        self.assertEqual(cash_rows["GRAND_TOTAL_PACK142"]["S2C_th_lab_self_cny"], "2958.20")
        self.assertEqual(cash_rows["GRAND_TOTAL_PACK149"]["S2C_th_lab_self_cny"], "3033.20")
        self.assertEqual(cash_rows["GRAND_TOTAL_PACK142"]["S2E_min_pofv_lab_cny"], "3018.20")
        self.assertEqual(cash_rows["GRAND_TOTAL_PACK149"]["S2E_min_pofv_lab_cny"], "3093.20")
        self.assertEqual(cash_rows["FORMAL_RFQ_QUOTE_PCT"]["S2C_th_lab_self_cny"], "0.0%")

        # 4. RFQ_STATUS.json
        rfq = load_json(SOURCING_DIR / "RFQ_STATUS.json")
        self.assertEqual(rfq["central_main_anchor"], "c07bf949cba802f962a12e9d8d50810e81f4612f")
        self.assertEqual(rfq["master_bom_anchor"], "8e0a2cee97a2b8948fa9090ac93d2801814a4d3d")
        self.assertEqual(rfq["governance_declaration"]["formal_quotes_closed_count"], 0)
        self.assertEqual(rfq["governance_declaration"]["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(rfq["governance_declaration"]["vendor_contacted_by_agent"])
        self.assertEqual(len(rfq["rfq_groups"]), 5)
        for g in rfq["rfq_groups"]:
            self.assertEqual(g["status"], "OPEN")
            self.assertFalse(g["formal_quote_received"])

        # 5. D09_INTEGRATION_CANDIDATES.csv (all 7 required D09 categories)
        with (SOURCING_DIR / "D09_INTEGRATION_CANDIDATES.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            d09_rows = list(csv.DictReader(fh))
        self.assertEqual(len(d09_rows), 16)
        cats = {r["category"] for r in d09_rows}
        for req_cat in ("SoC", "SiP", "PoP", "HDI", "Micro_FPC", "Passives_01005", "High_Density_Connector"):
            self.assertIn(req_cat, cats)

    def test_12_ic01_r1b_ab28e60c_signoff_process_matrix_and_battery_packs(self) -> None:
        # 1. Verify exact ab28e60c BOM SHA-256 & 19 UNDER_REWORK hard-locked lines (regression preserved)
        ab28_raw = (SOURCING_DIR / "data" / "baseline_r6r3_ic01r1b_ab28e60c_bom_readonly.csv").read_bytes()
        self.assertEqual(
            hashlib.sha256(ab28_raw).hexdigest(),
            "8139cf34afe6986a4807a1d284c5150b51d0df44282fc8a48779b6a16aea6f1c",
        )
        po = export_procurement_readiness(self.ab28_bom, self.cat_r1b, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["total_bom_lines"], 64)
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 19)
        self.assertIn("U5-05M", po["summary"]["under_rework_ids"])
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.ab28_bom, self.cat_r1b, strict_po_export=True)

        # 2. Verify ab28e60c waterfall exact math & 0% formal quotes across all R1B scenarios
        wf = self.summary["master_ab28_vs_scm_waterfall"]
        self.assertAlmostEqual(wf["total_understatement_cny"], wf["waterfall_check_sum_cny"], places=2)
        for sid, sc in self.summary["ic01_r1b_ab28e60c_scenarios"].items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated quote!")

        # 3. Verify PCB_PROCESS_DECISION_MATRIX.csv (8e0a2cee 0 HDI required, TH priority, HDI prohibited)
        with (SOURCING_DIR / "PCB_PROCESS_DECISION_MATRIX.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            pm_rows = list(csv.DictReader(fh))
        tiers = {r["record_id"]: r for r in pm_rows if r["record_type"] == "PROCESS_TIER_COMPARE"}
        for r in pm_rows:
            self.assertEqual(int(r["hdi_physically_required_count"]), 0)
        self.assertEqual(tiers["TIER-01"]["process_verdict"], "RECOMMENDED_A0_DEFAULT_PRIORITY")
        self.assertEqual(tiers["TIER-03"]["process_verdict"], "CONDITIONAL_BACKUP_ONLY_REQUIRES_OWNER_APPROVAL")
        self.assertEqual(tiers["TIER-05"]["process_verdict"], "STRICTLY_PROHIBITED_FOR_A0")

        # 4. Verify BATTERY_PACK_COMPARISON.csv (PACK-142 vs PACK-149)
        with (SOURCING_DIR / "BATTERY_PACK_COMPARISON.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            bp_map = {r["row_id"]: r for r in csv.DictReader(fh)}
        self.assertEqual(bp_map["SYS-142"]["capacity_mah"], "142")
        self.assertEqual(bp_map["SYS-149"]["capacity_mah"], "149")
        self.assertEqual(bp_map["SYS-142"]["qty1_cell_moq_cash_cny"], "355.0")
        self.assertEqual(bp_map["SYS-149"]["qty1_cell_moq_cash_cny"], "430.0")

        # 5. Verify SCM_TEST_RETEST.json intact
        rt = load_json(SOURCING_DIR / "SCM_TEST_RETEST.json")
        self.assertEqual(
            rt["restored_r6r2_input"]["sha256_verified"],
            "9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df",
        )
        self.assertTrue(rt["zero_test_assertion_tampering_on_blocked_tests"])

    def test_13_ic01_r1c_8e0a2cee_66line_bom_vias_and_cash_audit(self) -> None:
        # 1. Verify exact 8e0a2cee 66-line BOM SHA-256 & 20 UNDER_REWORK hard-locked lines
        r1c_raw = (SOURCING_DIR / "data" / "baseline_r6r3_ic01r1c_8e0a2cee_bom_readonly.csv").read_bytes()
        self.assertEqual(
            hashlib.sha256(r1c_raw).hexdigest(),
            "668c76393a0b6d8e41cc6ef3df6a306aaea4c930028c5ef3ce3ded43e5d0053d",
        )
        po = export_procurement_readiness(self.r1c_bom, self.cat_r1c, strict_po_export=False)
        self.assertEqual(po["governance_verdict"], "NOT_AUTHORIZED_FOR_FINAL_PO")
        self.assertEqual(po["summary"]["total_bom_lines"], 66)
        self.assertEqual(po["summary"]["under_rework_blocked_count"], 20)
        self.assertIn("U5-05N", po["summary"]["under_rework_ids"])
        with self.assertRaises(ProcurementGovernanceError):
            export_procurement_readiness(self.r1c_bom, self.cat_r1c, strict_po_export=True)

        # 2. Verify 8e0a2cee waterfall & 0% formal quotes across all R1C scenarios
        wf = self.summary["master_8e0a_vs_scm_waterfall"]
        self.assertAlmostEqual(wf["total_understatement_cny"], wf["waterfall_check_sum_cny"], places=2)
        r1c_sc = self.summary["ic01_r1c_8e0a2cee_scenarios"]
        for sid, sc in r1c_sc.items():
            self.assertEqual(sc["by_price_type_cny"]["SUPPLIER_QUOTE"], 0.0, f"{sid} fabricated quote!")
        self.assertAlmostEqual(r1c_sc["R1C-S1-AUDITED-TH-DEFAULT"]["totals"]["per_set_cash_cny"], 4083.92, places=2)
        self.assertAlmostEqual(r1c_sc["R1C-S2B-EXEC-TH-SELECTIVE-ME02"]["totals"]["per_set_cash_cny"], 3115.90, places=2)
        self.assertAlmostEqual(r1c_sc["R1C-S2C-EXEC-TH-LAB-SELF-ASM"]["totals"]["per_set_cash_cny"], 2958.20, places=2)
        self.assertAlmostEqual(r1c_sc["R1C-S2E-MIN-POFV-PCB12-LAB"]["totals"]["per_set_cash_cny"], 3018.20, places=2)
        self.assertTrue(r1c_sc["R1C-S2C-EXEC-TH-LAB-SELF-ASM"]["totals"]["under_3000_cap"])
        self.assertFalse(r1c_sc["R1C-S2E-MIN-POFV-PCB12-LAB"]["totals"]["under_3000_cap"])
        self.assertFalse(r1c_sc["R1C-HDI-1STEP-BACKUP"]["totals"]["under_3000_cap"])

        # 3. Verify SCM_SIGNOFF.json IC01-R1-C anchors, 17 vias/11 VIPs/0 008004, & governance flags
        so = load_json(SOURCING_DIR / "SCM_SIGNOFF.json")
        self.assertEqual(so["anchors"]["central_main"], "c07bf949cba802f962a12e9d8d50810e81f4612f")
        self.assertEqual(so["anchors"]["sole_master_input"], "8e0a2cee97a2b8948fa9090ac93d2801814a4d3d")
        self.assertEqual(so["anchors"]["master_bom_lines"], 66)
        self.assertEqual(so["pcb_and_smt_audit_8e0a2cee"]["non_compliant_vias_0p35_0p20_count"], 17)
        self.assertEqual(so["pcb_and_smt_audit_8e0a2cee"]["via_in_pad_count"], 11)
        self.assertEqual(so["pcb_and_smt_audit_8e0a2cee"]["vip_on_0201_pads_count"], 9)
        self.assertEqual(so["pcb_and_smt_audit_8e0a2cee"]["hdi_physically_required_count"], 0)
        self.assertEqual(so["pcb_and_smt_audit_8e0a2cee"]["passives_package_counts"]["008004"], 0)
        self.assertTrue(so["pcb_and_smt_audit_8e0a2cee"]["008004_ban_verified"])
        self.assertEqual(so["historical_vs_r1c_independent_cash_reconciliation_cny"]["formal_quote_coverage_pct"], 0.0)
        self.assertFalse(so["governance_declarations"]["procurement_placed"])
        self.assertFalse(so["governance_declarations"]["new_pcb_process_or_whitelist_approved_by_scm"])

        # 4. Verify new IC01-R1-C evidence index & cost-down ECO tables exist and are complete
        with (SOURCING_DIR / "DATASHEET_AND_QUOTE_EVIDENCE_INDEX.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            ev_rows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(ev_rows), 18)
        ev_mpns = " ".join(r["mpn"] for r in ev_rows)
        for mpn in ("DMM-4026-B-I2S-R", "CSD85301Q2", "FH35C-25S-0.3SHW(50)", "DF40C-10DP-0.4V(51)", "USB4505-03-0-A", "BQ27427YZFR", "NST3946DXV6T1G", "TPD1E10B06DPYR"):
            self.assertIn(mpn, ev_mpns)

        with (SOURCING_DIR / "COST_DOWN_ECO_RECOMMENDATIONS.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            cd_rows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(cd_rows), 7)


if __name__ == "__main__":
    unittest.main(verbosity=2)
