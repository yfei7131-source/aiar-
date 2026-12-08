#!/usr/bin/env python3
"""
Unit tests verifying ZYD HALO IC01-R1-L-01 independent QA deliverables,
pinned commits/hashes, native ngspice-42 evidence, waveform CSVs, and governance redlines.
"""
from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent


class TestIC01R1LDeliverables(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.signoff = json.loads((BASE / "SIGNOFF.json").read_text(encoding="utf-8"))
        cls.matrix = json.loads((BASE / "R1L_DEFECT_AND_VERIFICATION_MATRIX.json").read_text(encoding="utf-8"))
        cls.evidence = json.loads((BASE / "R1L_VERIFICATION_EVIDENCE.json").read_text(encoding="utf-8"))
        cls.fw = json.loads((BASE / "R1L_FW_POR_AND_INTERFACE_IMPACT.json").read_text(encoding="utf-8"))

    def test_required_files_exist_and_pure_lf(self) -> None:
        required = [
            "SIGNOFF.json",
            "R1L_DEFECT_AND_VERIFICATION_MATRIX.json",
            "R1L_VERIFICATION_EVIDENCE.json",
            "R1L_FW_POR_AND_INTERFACE_IMPACT.json",
            "R1L_NATIVE_TEST_LOG.txt",
            "qa_r1l_run_all_spice.py",
            "test_ic01_r1l_deliverables.py",
            "waveforms/qa_t03_extended_window_200ms.csv",
            "waveforms/qa_t02_k03d_forward_chatter_40mA.csv",
            "waveforms/qa_t02_k03d_forward_chatter_250mA.csv",
            "waveforms/qa_t01_k02b_adversarial_counterexamples.csv",
        ]
        for rel in required:
            p = BASE / rel
            self.assertTrue(p.exists(), f"Missing {rel}")
            raw = p.read_bytes()
            self.assertGreater(len(raw), 100, f"Empty/tiny file {rel}")
            self.assertNotIn(b"\r\n", raw, f"CRLF found in {rel}")

    def test_pinned_commits_and_hashes_consistent(self) -> None:
        self.assertEqual(self.signoff["starting_head"], "cd3b0286058216b677f15274216e540a536da3e2")
        self.assertEqual(self.signoff["pinned_commits"]["master_ic01_r1k_closure"], "1db37ef340f7be0386f54af3e274f8d554732c5b")
        self.assertEqual(self.signoff["pinned_commits"]["central_r1l_task_plan"], "7210a79fcd5a92ff3da5ebae754464e5ee72bc55")
        self.assertEqual(self.signoff["pinned_commits"], self.evidence["pinned_commits"])
        self.assertEqual(self.signoff["pinned_input_hashes"], self.evidence["pinned_input_hashes"])
        self.assertEqual(len(self.signoff["pinned_input_hashes"]), 8)

    def test_governance_baselines_preserved(self) -> None:
        g = self.signoff["governance_baselines_preserved"]
        self.assertEqual(g["formal_gates_total"], 38)
        self.assertEqual(g["formal_gates_breakdown"], {"PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1})
        self.assertEqual(g["ar_readiness_pct"], 40)
        self.assertEqual(g["a0_readiness_pct"], 75)
        self.assertEqual(g["d08_b_status"], "UNAPPROVED")
        self.assertEqual(g["t02_status"], "OPEN")
        self.assertEqual(g["r1f_hw_cmrr_01_status"], "BLOCKED")
        self.assertEqual(g["snap_1_status"], "BLOCKED")
        self.assertFalse(g["final_generated"])
        self.assertFalse(g["formal_routing_authorized"])

    def test_six_new_defects_and_verdicts(self) -> None:
        self.assertEqual(self.signoff["overall_verdict"], "REWORK_REQUIRED_WITH_BLOCKERS")
        self.assertFalse(self.matrix["production_or_formal_eco_approved"])
        ids = {d["defect_id"] for d in self.matrix["new_qa_defects"]}
        self.assertEqual(
            ids,
            {
                "R1L-HW-K03D-CHATTER-01",
                "R1L-HW-K03D-TPD-01",
                "R1L-HW-WINDOW-100MW-01",
                "R1L-HW-K02B-CH2-01",
                "R1L-HW-K02B-POR-01",
                "R1L-HW-K02B-VPOR-01",
            },
        )

    def test_native_t01_t02_t03_counterexample_numbers(self) -> None:
        sp = self.evidence["native_ngspice42_results"]
        # T01: U40 40.04ms POR -> 41.371 ms, Ch2 false trip < 0.1 V, V_POR=0.80V async glitch > 2.8 V
        t01 = sp["qa_t01_adversarial"]
        self.assertGreater(t01["t01a_real_u40_10nf_por_hold_ms"], 40.0)
        self.assertTrue(t01["t01b_ch2_false_trip_at_10mV_vos_and_r_u12_tol"])
        self.assertTrue(t01["t01b_ch2_false_trip_at_5mV_vos_and_u12_0p5pct"])
        self.assertGreater(t01["t01d_async_sub_vpor_glitch_V"], 2.5)

        # T02: K03-D forward chatter + low-overdrive t_PD cliff > 10 mA + pinout verified
        self.assertTrue(self.evidence["datasheet_and_schematic_audits"]["tlv9021idckr_pinout_check"]["matches_mcp6566t_e_lt_and_pcb1_u15"])
        ch = sp["k02_2_split_and_chatter"]["partB_forward_chatter_audit"]["fwd_50d_4v2_real_caps"]
        for load in ("250mA", "100mA", "40mA"):
            self.assertTrue(ch[load]["is_chattering"])
            self.assertGreater(ch[load]["chatter_freq_kHz"], 100.0)
        self.assertLess(sp["qa_t02_step_and_adv"]["tpd_overdrive_sweep"]["peaks_mA"]["rb60_tpd250_pk"], -20.0)
        self.assertLess(sp["qa_t02_step_and_adv"]["ramp_rate_sweep"]["r50p0"]["lb50_pk_mA"], -20.0)

        # T03: Extended 200ms collapses 1c 100mW, 120mW, 180mW; detl/detr settle >= 3.05V
        t03_200 = sp["qa_t03_extended_window"]["extended_200ms_10us"]["analysis"]["cases"]
        self.assertTrue(t03_200["v3v3_detl_10us"]["steady_state_reached"])
        self.assertGreater(t03_200["v3v3_detl_10us"]["v_min_V"], 3.05)
        for col_case in ("v3v3_c1_100mw", "v3v3_c1_120mw", "v3v3_h04_m09"):
            self.assertTrue(t03_200[col_case]["steady_state_reached"])
            self.assertLess(t03_200[col_case]["v_min_V"], 0.0)
            self.assertFalse(t03_200[col_case]["pass_model_ge_2p80V"])

        # Historical M09 records separately preserved
        hist = self.matrix["preserved_blockers_and_historical_records"]["historical_m09_failures_preserved_separately"]
        self.assertAlmostEqual(hist["R6R3_R1A_original_M09_recovery_V"], 2.330011, places=5)
        self.assertAlmostEqual(hist["H00B_1c_180mW_RB_collapse_V"], 0.327858, places=5)
        self.assertAlmostEqual(hist["R1J_1c_180mW_RB_collapse_V"], 0.361824, places=5)
        self.assertAlmostEqual(hist["R1K_orig_30_46p5ms_1c_180mW_V"], 0.36112, places=5)

    def test_fw_impact_readonly_and_waveforms_valid(self) -> None:
        self.assertFalse(self.fw["fw_window_02_started"])
        self.assertFalse(self.fw["fw_files_modified"])
        self.assertGreaterEqual(len(self.fw["fw_interface_impact_items"]), 5)
        with (BASE / "waveforms/qa_t03_extended_window_200ms.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertGreater(len(rows), 200)
        self.assertLess(float(rows[-1]["v3v3_c1_100mw_V"]), 0.0)
        self.assertGreater(float(rows[-1]["v3v3_detl_10us_V"]), 3.10)


if __name__ == "__main__":
    unittest.main()
