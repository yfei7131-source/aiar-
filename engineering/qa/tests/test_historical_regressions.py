"""Historical regression tests for real ZYD HALO R5-R5 -> R5-R6-R1 engineering defects."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

QA_ROOT = Path(__file__).resolve().parent.parent
if str(QA_ROOT) not in sys.path:
    sys.path.insert(0, str(QA_ROOT))

from zyd_qa.checks.consistency import check_bom_consistency, check_sch_pcb_consistency, check_spice_hw_consistency  # noqa: E402
from zyd_qa.checks.diff_guard import diff_pcb_pair, diff_rules, diff_spice_stimulus  # noqa: E402
from zyd_qa.checks.native_results import (  # noqa: E402
    R5R5_UNCONN_BASELINE,
    evaluate_native_freecad,
    evaluate_native_kicad,
    evaluate_native_ngspice,
)
from zyd_qa.checks.schematic_pcb_audit import audit_dru_coverage, audit_pcb, audit_schematic  # noqa: E402
from zyd_qa.models import Status  # noqa: E402
from zyd_qa.parsers import parse_bom_csv, parse_kicad_pcb, parse_kicad_sch, parse_spice_library  # noqa: E402

LOCAL_R6R1_MASTER = Path(r"D:\ZYD-Toolchain\ZYD_HALO_INT-02-CR01-R5-R6-R1_MASTER_Package")
LOCAL_R5R5_EXEC = Path(r"D:\ZYD-Toolchain\r5r5\r5r5_run_8rbjk8_x\executed")


class TestHistoricalRegressions(unittest.TestCase):
    """Verify detection of real historical R5-R5 / R6-R1 issues using portable regression fixtures + local baseline."""

    def test_portable_historical_u29_missing_pad6_and_sequential_pins(self) -> None:
        """Historical R5-R5 bug: PCB2 U29 (SGM8199A2) lacked pad 6 and had wrong sequential net mapping."""
        with tempfile.TemporaryDirectory() as td:
            pcb_p = Path(td) / "hist_u29.kicad_pcb"
            pcb_p.write_text(
                """(kicad_pcb (version 20240108) (generator "hist_reg")
  (layers (0 "F.Cu" signal))
  (net 0 "") (net 1 "VBAT_LB") (net 2 "GND") (net 3 "LB_SENSE") (net 4 "CSA_LB")
  (footprint "HALO_R5R4:SGM8199A2" (layer "F.Cu") (at 10 5 0) (uuid "u29")
    (property "Reference" "U29" (at 0 0 0))
    (property "Value" "SGM8199A2XC6G/TR" (at 0 1 0))
    (pad "1" smd rect (at 0 0) (size 0.3 0.3) (layers "F.Cu") (net 1 "VBAT_LB"))
    (pad "2" smd rect (at 0 1) (size 0.3 0.3) (layers "F.Cu") (net 2 "GND"))
    (pad "3" smd rect (at 0 2) (size 0.3 0.3) (layers "F.Cu") (net 3 "LB_SENSE"))
    (pad "4" smd rect (at 1 0) (size 0.3 0.3) (layers "F.Cu") (net 4 "CSA_LB"))
    (pad "5" smd rect (at 1 1) (size 0.3 0.3) (layers "F.Cu") (net 1 "VBAT_LB"))
  )
)""",
                encoding="utf-8",
            )
            res = audit_pcb(pcb_p)
            codes = {f.code for f in res.findings}
            self.assertEqual(res.status, Status.FAIL)
            self.assertIn("PCB_POWER_DEVICE_PAD_COUNT_MISMATCH", codes)
            self.assertIn("PCB_POWER_DEVICE_MISSING_PAD", codes)
            self.assertIn("PCB_POWER_DEVICE_PAD_NET_MISMATCH", codes)

    @unittest.skipUnless(LOCAL_R6R1_MASTER.exists(), "Local R5-R6-R1 MASTER package not present on this host")
    def test_r6r1_master_exact_native_drc_erc_reproduction(self) -> None:
        """Exact reproduction of R5-R6-R1 MASTER native KiCad 9.0.9 DRC/ERC & probe statistics."""
        kicad_dir = LOCAL_R6R1_MASTER / "LOCAL_RUN_RESULTS_20261204_144304" / "raw_outputs" / "kicad"
        res = evaluate_native_kicad(kicad_dir, board_baselines=R5R5_UNCONN_BASELINE)
        self.assertEqual(res.status, Status.FAIL)

        drc = res.metrics["boards_drc"]
        self.assertEqual(drc["PCB1_Right_Main_r6r1"]["shorts"], 0)
        self.assertEqual(drc["PCB1_Right_Main_r6r1"]["errors"], 10)
        self.assertEqual(drc["PCB1_Right_Main_r6r1"]["warnings"], 150)
        self.assertEqual(drc["PCB1_Right_Main_r6r1"]["unconnected"], 140)
        self.assertEqual(drc["PCB1_Right_Main_r6r1"]["error_types"], ["hole_clearance"])

        self.assertEqual(drc["PCB2_Left_Sub_30mm_r6r1"]["shorts"], 0)
        self.assertEqual(drc["PCB2_Left_Sub_30mm_r6r1"]["errors"], 15)
        self.assertEqual(drc["PCB2_Left_Sub_30mm_r6r1"]["warnings"], 123)
        self.assertEqual(drc["PCB2_Left_Sub_30mm_r6r1"]["unconnected"], 82)
        self.assertEqual(drc["PCB2_Left_Sub_30mm_r6r1"]["error_types"], ["hole_clearance"])

        self.assertEqual(drc["PCB3_Right_Tail_USBC_r6r1"]["shorts"], 0)
        self.assertEqual(drc["PCB3_Right_Tail_USBC_r6r1"]["errors"], 0)
        self.assertEqual(drc["PCB3_Right_Tail_USBC_r6r1"]["warnings"], 39)
        self.assertEqual(drc["PCB3_Right_Tail_USBC_r6r1"]["unconnected"], 27)

        erc = res.metrics["schematics_erc"]
        self.assertEqual(erc["PCB1_Right_Main_r6r1"]["errors"], 22)
        self.assertEqual(erc["PCB1_Right_Main_r6r1"]["warnings"], 194)
        self.assertEqual(erc["PCB2_Left_Sub_30mm_r6r1"]["errors"], 1)
        self.assertEqual(erc["PCB2_Left_Sub_30mm_r6r1"]["warnings"], 172)
        self.assertEqual(erc["PCB3_Right_Tail_USBC_r6r1"]["errors"], 7)
        self.assertEqual(erc["PCB3_Right_Tail_USBC_r6r1"]["warnings"], 14)

        probes = res.metrics["probes"]
        self.assertEqual(probes["positive"]["status"], "PASS")
        self.assertEqual(probes["negative"]["status"], "PASS")
        self.assertEqual(probes["isolated_power_ab"]["status"], "PASS")
        self.assertEqual(probes["isolated_power_ab"]["with_dru_errors"], 2)
        self.assertEqual(probes["isolated_power_ab"]["no_dru_errors"], 0)

    @unittest.skipUnless(LOCAL_R6R1_MASTER.exists(), "Local R5-R6-R1 MASTER package not present on this host")
    def test_r6r1_master_native_spice_and_t03_freecad(self) -> None:
        """Verify R5-R6-R1 native ngspice (16/16 + EXT1 e_sto_end FAIL) and T03 FreeCAD PASS."""
        spice_dir = LOCAL_R6R1_MASTER / "LOCAL_RUN_RESULTS_20261204_144304" / "raw_outputs" / "spice"
        t02 = evaluate_native_ngspice(spice_dir, require_extended=True)
        self.assertEqual(t02.metrics["historical_16_pass"], 16)
        self.assertEqual(t02.metrics["historical_16_fail"], 0)
        # EXT1 must be FAIL due to real `meas tran e_sto_end ... failed!` in tb5 log
        self.assertEqual(t02.status, Status.FAIL)
        ext1 = next(e for e in t02.metrics["extended_checks"] if e["metric_id"] == "EXT1")
        self.assertEqual(ext1["status"], Status.FAIL.value)

        # Failed FreeCAD run inside 144304 (ModuleNotFoundError) -> BLOCKED
        cad_144304 = LOCAL_R6R1_MASTER / "LOCAL_RUN_RESULTS_20261204_144304" / "raw_outputs" / "freecad"
        self.assertEqual(evaluate_native_freecad(cad_144304).status, Status.BLOCKED)

        # Successful standalone T03 CAD run -> PASS
        cad_t03 = LOCAL_R6R1_MASTER / "T03_CAD_20261204_145846"
        t03 = evaluate_native_freecad(cad_t03)
        self.assertEqual(t03.status, Status.PASS)
        self.assertEqual(t03.metrics["total_internal_vs_shell_pairs_checked"], 90)
        self.assertEqual(t03.metrics["total_internal_vs_internal_pairs_checked"], 153)
        self.assertEqual(t03.metrics["r6r1_power_block_envelopes_checked"], 4)

    @unittest.skipUnless(LOCAL_R6R1_MASTER.exists(), "Local R5-R6-R1 MASTER package not present on this host")
    def test_r6r1_master_static_real_defect_detection(self) -> None:
        """Verify QA-01 catches real defects in R5-R6-R1 MASTER (dangling labels, passive IC pins, copperless nets, dead power DRU)."""
        proj = LOCAL_R6R1_MASTER / "01_hardware_kicad" / "kicad_project"
        sch1 = parse_kicad_sch(proj / "PCB1_Right_Main_r6r1.kicad_sch")
        pcb1 = parse_kicad_pcb(proj / "PCB1_Right_Main_r6r1.kicad_pcb")

        # 1:1 SCH<->PCB parity is clean on R6-R1
        self.assertEqual(check_sch_pcb_consistency(sch1, pcb1).status, Status.PASS)

        # Static schematic audit catches exact 22 dangling labels + all-passive active ICs
        sch_audit = audit_schematic(sch1)
        self.assertEqual(sch_audit.status, Status.FAIL)
        self.assertEqual(sch_audit.metrics["single_ended_labels"], 22)
        self.assertGreater(sch_audit.metrics["all_passive_active_ics"], 0)

        # Static PCB audit catches real copperless multi-pad critical nets (24 total on PCB1)
        pcb_audit = audit_pcb(pcb1)
        self.assertEqual(pcb_audit.status, Status.FAIL)
        self.assertEqual(pcb_audit.metrics["copperless_multipad_net_count"], 24)

        # Dead power DRU rule audit catches VBUS_5V_MAIN / VSYS_TRUNK mismatch against VBUS_5V / VSYS!
        dru_audit = audit_dru_coverage(pcb1, proj / "PCB1_Right_Main_r6r1.kicad_dru")
        self.assertEqual(dru_audit.status, Status.FAIL)
        self.assertTrue(any(f.code == "DRU_RULE_DEAD_NET_CONDITION" for f in dru_audit.findings))

        # Integrated BOM vs PCB1/2/3 catches genuine missing U5-22 (3 vs 2) and U5-26 (6 vs 0),
        # while accurately matching U5-05I (48/48) without parenthetical token leakage!
        pcb2 = parse_kicad_pcb(proj / "PCB2_Left_Sub_30mm_r6r1.kicad_pcb")
        pcb3 = parse_kicad_pcb(proj / "PCB3_Right_Tail_USBC_r6r1.kicad_pcb")
        bom = parse_bom_csv(LOCAL_R6R1_MASTER / "04_bom_and_cost" / "BOM_r6r1_master_integrated.csv")
        bom_res = check_bom_consistency(bom, [("PCB1", pcb1), ("PCB2", pcb2), ("PCB3", pcb3)])
        self.assertEqual(bom_res.status, Status.FAIL)
        err_rows = {f.evidence.get("row_id") for f in bom_res.findings if f.code == "BOM_PCB_QTY_MISMATCH"}
        self.assertIn("U5-22", err_rows)
        self.assertIn("U5-26", err_rows)
        self.assertNotIn("U5-05I", err_rows)

    @unittest.skipUnless(
        LOCAL_R6R1_MASTER.exists() and LOCAL_R5R5_EXEC.exists(),
        "Local R5-R5 and R5-R6-R1 packages not both present on this host",
    )
    def test_historical_r5r5_to_r6r1_diffs_and_tb3_stimulus_change(self) -> None:
        """Detect real historical R5-R5 missing power parts and TB3-A vs TB3-B test condition change."""
        tb3_r5r5 = LOCAL_R5R5_EXEC / "t02_power_spice_rectification" / "netlists" / "tb3_r5r5_overload_and_recovery.cir"
        tb3a_r6r1 = LOCAL_R6R1_MASTER / "02_spice_power" / "netlists" / "tb3a_r6r1_exact_r5r5_stimulus.cir"
        tb3b_r6r1 = LOCAL_R6R1_MASTER / "02_spice_power" / "netlists" / "tb3b_r6r1_overload_and_true_recovery.cir"

        # TB3-A keeps exact R5-R5 stimulus (V_SW1 unchanged -> PASS on source diff)
        r_a = diff_spice_stimulus(tb3_r5r5, tb3a_r6r1)
        self.assertFalse(any(f.code == "SPICE_STIMULUS_SOURCE_CHANGED" for f in r_a.findings))

        # TB3-B alters V_SW1 PWL to turn off R_LD1 at 8ms -> MUST BE CAUGHT!
        r_b = diff_spice_stimulus(tb3_r5r5, tb3b_r6r1)
        self.assertEqual(r_b.status, Status.FAIL)
        self.assertTrue(any(f.code == "SPICE_STIMULUS_SOURCE_CHANGED" and f.evidence.get("element") == "v_sw1" for f in r_b.findings))

        # R5-R5 PCB1 lacked R6-R1 power components (e.g. Q_REV_RB, D_SUP_RB, Q_HP_RB, C_BOOT_RB)
        pcb1_r5r5 = LOCAL_R5R5_EXEC / "t01_pcb_short_rectification" / "kicad_project" / "PCB1_Right_Main_r5r5.kicad_pcb"
        pcb1_r6r1 = LOCAL_R6R1_MASTER / "01_hardware_kicad" / "kicad_project" / "PCB1_Right_Main_r6r1.kicad_pcb"
        r5r5_audit = audit_pcb(pcb1_r5r5, required_refdes=["Q_REV_RB", "D_SUP_RB", "Q_HP_RB", "C_BOOT_RB"])
        self.assertEqual(r5r5_audit.status, Status.FAIL)
        self.assertEqual(sum(1 for f in r5r5_audit.findings if f.code == "MISSING_COMPONENT_PCB"), 4)

        # R5-R5 -> R6-R1 PCB1 diff: zero deleted footprints and positive copper addition (+1198 segs, +72 vias)
        pcb_diff = diff_pcb_pair(pcb1_r5r5, pcb1_r6r1, board_name="PCB1")
        self.assertEqual(pcb_diff.metrics["deleted_footprints"], [])
        self.assertEqual(pcb_diff.metrics["segment_delta"], 1198)
        self.assertEqual(pcb_diff.metrics["via_delta"], 72)

        # R5-R5 -> R6-R1 DRU rules: no rule thresholds relaxed
        dru_r5r5 = LOCAL_R5R5_EXEC / "t01_pcb_short_rectification" / "kicad_project" / "PCB1_Right_Main_r5r5.kicad_dru"
        dru_r6r1 = LOCAL_R6R1_MASTER / "01_hardware_kicad" / "kicad_project" / "PCB1_Right_Main_r6r1.kicad_dru"
        pro_r5r5 = LOCAL_R5R5_EXEC / "t01_pcb_short_rectification" / "kicad_project" / "PCB1_Right_Main_r5r5.kicad_pro"
        pro_r6r1 = LOCAL_R6R1_MASTER / "01_hardware_kicad" / "kicad_project" / "PCB1_Right_Main_r6r1.kicad_pro"
        self.assertEqual(diff_rules(dru_r5r5, dru_r6r1, pro_r5r5, pro_r6r1, board_name="PCB1").status, Status.PASS)


if __name__ == "__main__":
    unittest.main()
