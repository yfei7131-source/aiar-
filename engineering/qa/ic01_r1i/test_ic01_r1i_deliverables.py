import hashlib
import json
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class TestIC01R1IDeliverables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.signoff = json.loads((BASE_DIR / "SIGNOFF.json").read_text(encoding="utf-8"))
        cls.matrix = json.loads((BASE_DIR / "R1I_DEFECT_MATRIX.json").read_text(encoding="utf-8"))
        cls.copper = json.loads((BASE_DIR / "R1I_DEC06_R1_COPPER_FINAL_SIGNOFF.json").read_text(encoding="utf-8"))
        cls.evidence = json.loads((BASE_DIR / "R1I_VERIFICATION_EVIDENCE.json").read_text(encoding="utf-8"))
        cls.log_text = (BASE_DIR / "R1I_NATIVE_TEST_LOG.txt").read_text(encoding="utf-8")

    def test_01_all_deliverable_files_present_and_lf(self):
        expected = [
            "SIGNOFF.json",
            "R1I_DEFECT_MATRIX.json",
            "R1I_DEC06_R1_COPPER_FINAL_SIGNOFF.json",
            "R1I_VERIFICATION_EVIDENCE.json",
            "R1I_NATIVE_TEST_LOG.txt",
            "qa_r1i_fw_edge_cases.c",
            "test_ic01_r1i_deliverables.py",
        ]
        for fname in expected:
            p = BASE_DIR / fname
            self.assertTrue(p.exists(), f"Missing deliverable: {fname}")
            raw = p.read_bytes()
            self.assertNotIn(b"\r\n", raw, f"CRLF detected in {fname}; must be pure LF")

    def test_02_pinned_commit_anchors_exact(self):
        p = self.signoff["pinned_inputs"]
        self.assertEqual(self.signoff["task_id"], "IC01-R1-I-01")
        self.assertEqual(self.signoff["window"], "01_QA")
        self.assertEqual(self.signoff["branch"], "agent/qa-02")
        self.assertEqual(self.signoff["starting_head"], "3d1cf2ff1334ef8740366ea6d895a715c7082e5d")
        self.assertEqual(p["central_r1i_commit"], "a3cd3c00b1f10217879705b7ecb4e20b319eb08a")
        self.assertEqual(p["master_pre_cleanup_r1f_commit"], "32aa4c89694ee1cde41ece02cd264523a6ecfe06")
        self.assertEqual(p["master_formal_copper_h00a_commit"], "bbb4ee3d46d0f6fe2199a4b716148a5e0646220f")
        self.assertEqual(p["master_final_r1h_commit"], "cd3015648d24e9dcad156cdf813907c7d0162c7d")
        self.assertEqual(p["fw_r1h_commit"], "0ca5e6a92f374685f47fc159b5b1de563b187904")

    def test_03_track_a_dec06_r1_copper_final_signoff(self):
        self.assertEqual(self.copper["verdict"], "PASS_SCOPED")
        self.assertTrue(self.copper["formal_copper_cleanup_signed_off"])
        self.assertTrue(self.signoff["explicit_decisions"]["dec06_r1_formal_copper_cleanup_final_signoff_granted"])
        self.assertTrue(self.copper["dual_anchor_integrity"]["bbb4_eq_cd30_all_formal_kicad_files"])
        self.assertTrue(self.copper["dual_anchor_integrity"]["pcb3_byte_identical_pre_to_post"])
        self.assertTrue(self.copper["dual_anchor_integrity"]["h00b_isolated_strictly_separate_from_formal"])
        obj = self.copper["object_level_verification"]
        self.assertTrue(obj["exact_12_whitelist_deleted_and_zero_other_changes"])
        self.assertEqual(obj["deleted_count"], 12)
        self.assertEqual(obj["deleted_vias"], 3)
        self.assertEqual(obj["deleted_stub_segments"], 9)
        self.assertEqual(obj["added_count"], 0)
        self.assertEqual(obj["totals_post"], {"footprints": 338, "tracks": 86, "vias": 0})
        k9 = self.copper["kicad9_independent_verification"]["post_cd30_totals"]
        self.assertEqual(k9["drc_errors"], 0)
        self.assertEqual(k9["drc_warnings"], 189)
        self.assertEqual(k9["unconnected_total"], 815)
        self.assertEqual(k9["shorts"], 0)
        self.assertEqual(k9["dangling_tracks"], 0)
        self.assertEqual(k9["dangling_vias"], 0)
        self.assertEqual(k9["erc_errors"], 0)
        self.assertEqual(k9["erc_warnings"], 0)
        self.assertTrue(self.copper["kicad9_independent_verification"]["all_3_boards_netlist_electrically_identical"])
        inv = self.copper["historical_and_governance_invariants"]
        self.assertEqual(inv["dog_bone_30p425_0p950_status"], "PROHIBITED_PER_DEC06_R1")
        self.assertTrue(inv["historical_xtal_p_unauthorized_fact_preserved"])
        self.assertFalse(inv["retroactive_authorization_granted"])

    def test_04_track_b_power_and_ref_dynamic_01_rework(self):
        tb = self.evidence["track_b_power"]
        self.assertEqual(tb["verdict"], "REWORK")
        self.assertFalse(tb["isolated_h00b_ready_for_formal_eco_approval"])
        self.assertFalse(self.signoff["explicit_decisions"]["isolated_h00b_ready_for_formal_eco_approval"])
        self.assertFalse(tb["datasheet_verification"]["tlv9022_snosda3h"]["cmrr_3p08v_factory_guaranteed_spec_exists"])
        dyn = tb["qa_r1h_hw_ref_dynamic_01"]
        self.assertTrue(dyn["D1_brownout_2v95_ref_to_0v"]["dangerous_release_detected"])
        self.assertGreater(dyn["D1_brownout_2v95_ref_to_0v"]["dangerous_release_duration_ms"], 2.0)
        self.assertTrue(dyn["D2_async_vsys3v00_3v3_3v30_ref_to_0v"]["dangerous_release_detected"])
        self.assertTrue(dyn["D3_short_500us_ref_dip_and_recovery"]["dangerous_release_detected"])
        self.assertTrue(dyn["D4_partial_ref_droop_2v15_permanent"]["permanent_dangerous_release"])
        self.assertTrue(dyn["D5_healthy_ref_fail_then_brownout"]["dangerous_release_detected"])
        self.assertTrue(dyn["D6_3v3_overshoot_3v65_false_trip"]["false_trip_during_healthy_vsys"])
        self.assertTrue(dyn["D7_fast_power_cycle_residual_rc"]["residual_rc_glitch_detected"])
        # Verify M09 two-model distinction preserved
        m09 = tb["m09_two_model_distinction"]
        self.assertAlmostEqual(m09["historical_m09_original_recovery_v_min"], 2.330011, places=5)
        self.assertAlmostEqual(m09["new_h04_1c_180mw_rb_collapse_v_min"], 0.327858, places=5)
        self.assertEqual(m09["d08_b_status"], "UNAPPROVED")
        self.assertEqual(m09["t02_status"], "OPEN")

    def test_05_track_c_option_c_electrical_only_and_vos_failure(self):
        tc = self.evidence["track_c_option_c"]
        self.assertEqual(tc["verdict"], "REWORK")
        self.assertTrue(tc["electrical_review_only"])
        self.assertFalse(tc["pcb_pass_granted"])
        self.assertFalse(self.signoff["explicit_decisions"]["option_c_pcb_pass_granted"])
        cases = tc["qa_optc_full_tolerance_with_mcp6566_vos"]["cases"]
        self.assertTrue(cases["optc_4v2_wc_vos0"]["blocks_m15mv_cleanly"])
        self.assertFalse(cases["optc_4v2_wc_vos_m10"]["blocks_m15mv_cleanly"])
        self.assertLess(cases["optc_4v2_wc_vos_m10"]["irev_m15mv_mA"], -100.0)
        self.assertFalse(cases["optc_3v2_wc_vos_m10"]["blocks_m15mv_cleanly"])
        self.assertLess(cases["optc_3v2_wc_vos_m10"]["irev_m15mv_mA"], -100.0)

    def test_06_track_d_firmware_host_pass_and_esp_idf_blocked(self):
        td = self.evidence["track_d_firmware"]
        self.assertEqual(td["verdict"], "PASS_SCOPED")
        self.assertEqual(td["unmodified_r1g_6_counterexamples"]["reproduced_count"], 0)
        self.assertEqual(td["unmodified_r1g_6_counterexamples"]["total_checked"], 6)
        self.assertEqual(td["fw_r1h_remediation_suite"]["returncode"], 0)
        self.assertEqual(td["fw_r1e_regression_suite"]["returncode"], 0)
        self.assertEqual(td["qa_r1i_10_edge_cases"]["returncode"], 0)
        self.assertEqual(td["qa_r1i_10_edge_cases"]["passed"], "10/10")
        self.assertTrue(td["contracts_audit"]["device_protocol_v1_1_0_byte_identical"])
        self.assertTrue(td["contracts_audit"]["gpio_pinmap_i2c_fast_shed_unchanged"])
        sdk = td["esp_idf_sdk_audit"]
        self.assertFalse(sdk["esp_idf_sdk_present"])
        self.assertFalse(sdk["core_elf_is_full_esp_idf_flashable_image"])
        self.assertEqual(sdk["esp_platform_target_build_verdict"], "BLOCKED")
        self.assertEqual(sdk["physical_evt_verdict"], "BLOCKED")
        self.assertEqual(
            hashlib.sha256((BASE_DIR / "qa_r1i_fw_edge_cases.c").read_bytes()).hexdigest(),
            td["qa_r1i_edge_c_sha256"],
        )

    def test_07_defect_matrix_counts_and_governance_preserved(self):
        counts = {"PASS_SCOPED": 0, "REWORK": 0, "BLOCKED": 0, "DEFERRED_NOT_WAITED": 0}
        for item in self.matrix["items"]:
            counts[item["verdict"]] += 1
        self.assertEqual(counts, self.matrix["summary_counts"])
        gov = self.signoff["preserved_governance"]
        self.assertEqual(gov["formal_gates_total"], 38)
        self.assertEqual(
            gov["formal_gates_breakdown"],
            {"PASS": 6, "OPEN": 29, "CONDITIONAL": 1, "FAIL": 1, "BLOCKED": 1},
        )
        self.assertFalse(gov["formal_gates_modified_by_qa"])
        self.assertEqual(gov["snap1_status"], "BLOCKED")
        self.assertEqual(gov["manufacturing_release_status"], "NOT FROZEN / NOT FOR FAB")
        self.assertIn("QA_R1G_TRACK3_COUNTEREXAMPLES_REPRODUCED: 0/6", self.log_text)
        self.assertIn("SUMMARY: run=10 pass=10 fail=0", self.log_text)


if __name__ == "__main__":
    unittest.main()
