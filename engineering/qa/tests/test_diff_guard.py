"""Anti-gaming engineering diff guard tests: deleted traces, relaxed rules, changed stimuli, omitted tests."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

QA_ROOT = Path(__file__).resolve().parent.parent
if str(QA_ROOT) not in sys.path:
    sys.path.insert(0, str(QA_ROOT))

from tests.fixtures_factory import (  # noqa: E402
    CLEAN_DRU_TEMPLATE,
    CLEAN_PCB_TEMPLATE,
    CLEAN_PRO_DICT,
    CLEAN_SPICE_TB3,
    write_clean_board_suite,
)
from zyd_qa.checks.diff_guard import (  # noqa: E402
    diff_package_suite,
    diff_pcb_pair,
    diff_rules,
    diff_spice_stimulus,
)
from zyd_qa.models import Status  # noqa: E402


class TestDiffGuard(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.base = write_clean_board_suite(self.tmp / "base")
        self.cand = write_clean_board_suite(self.tmp / "cand")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_identical_or_additive_change_passes(self) -> None:
        # Adding a new routing segment on candidate should PASS
        added = CLEAN_PCB_TEMPLATE.replace(
            '(via (at 7.0 5.0) (size 0.35) (drill 0.20) (layers "F.Cu" "B.Cu") (net 2) (uuid "v1"))',
            '(via (at 7.0 5.0) (size 0.35) (drill 0.20) (layers "F.Cu" "B.Cu") (net 2) (uuid "v1"))\n'
            '  (segment (start 7.0 5.0) (end 8.0 5.0) (width 0.15) (layer "B.Cu") (net 2) (uuid "s_new"))',
        )
        self.cand["pcb"].write_text(added, encoding="utf-8")
        self.assertEqual(diff_pcb_pair(self.base["pcb"], self.cand["pcb"]).status, Status.PASS)
        self.assertEqual(
            diff_rules(self.base["dru"], self.cand["dru"], self.base["pro"], self.cand["pro"]).status,
            Status.PASS,
        )
        self.assertEqual(diff_spice_stimulus(self.base["tb3"], self.cand["tb3"]).status, Status.PASS)

    def test_detects_deleted_valid_traces_and_fake_drc_improvement(self) -> None:
        # Delete segment s4 and claim DRC errors went 2 -> 0
        deleted_seg = CLEAN_PCB_TEMPLATE.replace(
            '(segment (start 11.0 6.0) (end 15.3 5.0) (width 0.20) (layer "F.Cu") (net 5) (uuid "s4"))',
            "",
        )
        self.cand["pcb"].write_text(deleted_seg, encoding="utf-8")
        bdrc = self.tmp / "base_drc.json"
        cdrc = self.tmp / "cand_drc.json"
        bdrc.write_text(json.dumps({"violations": [{"severity": "error"}, {"severity": "error"}], "unconnected_items": []}), encoding="utf-8")
        cdrc.write_text(json.dumps({"violations": [], "unconnected_items": []}), encoding="utf-8")

        res = diff_pcb_pair(self.base["pcb"], self.cand["pcb"], base_drc_json=bdrc, cand_drc_json=cdrc)
        codes = {f.code for f in res.findings}
        self.assertEqual(res.status, Status.FAIL)
        self.assertIn("DIFF_VALID_COPPER_DELETED", codes)
        self.assertIn("DIFF_NET_COPPER_REDUCED", codes)
        self.assertIn("DIFF_SUSPECTED_FAKE_ROUTING_IMPROVEMENT", codes)

    def test_detects_wiped_pad_net_to_fake_lower_unconnected(self) -> None:
        wiped = CLEAN_PCB_TEMPLATE.replace('(net 3 "CMP_INP_RB")', '(net 0 "")')
        self.cand["pcb"].write_text(wiped, encoding="utf-8")
        res = diff_pcb_pair(self.base["pcb"], self.cand["pcb"])
        self.assertEqual(res.status, Status.FAIL)
        self.assertTrue(any(f.code == "DIFF_PAD_NET_WIPED" for f in res.findings))

    def test_detects_relaxed_pro_and_dru_thresholds_and_severity_downgrade(self) -> None:
        bad_pro = json.loads(json.dumps(CLEAN_PRO_DICT))
        bad_pro["board"]["design_settings"]["rules"]["min_clearance"] = 0.05
        bad_pro["board"]["design_settings"]["rule_severities"]["hole_clearance"] = "warning"
        bad_pro["net_settings"]["classes"][0]["track_width"] = 0.08
        self.cand["pro"].write_text(json.dumps(bad_pro), encoding="utf-8")

        bad_dru = CLEAN_DRU_TEMPLATE.replace("(min 0.18mm)", "(min 0.10mm)").replace("(min 0.25mm)", "(min 0.15mm)")
        self.cand["dru"].write_text(bad_dru, encoding="utf-8")

        res = diff_rules(self.base["dru"], self.cand["dru"], self.base["pro"], self.cand["pro"])
        codes = {f.code for f in res.findings}
        self.assertEqual(res.status, Status.FAIL)
        self.assertIn("RULE_THRESHOLD_RELAXED", codes)
        self.assertIn("RULE_SEVERITY_DOWNGRADED", codes)
        self.assertIn("NETCLASS_THRESHOLD_RELAXED", codes)
        self.assertIn("DRU_THRESHOLD_RELAXED", codes)

    def test_detects_changed_spice_stimulus_and_omitted_meas(self) -> None:
        # Mirror historical TB3-A -> TB3-B PWL change + remove i_ss_ovl measurement
        changed = CLEAN_SPICE_TB3.replace(
            "V_SW1 c1 0 PWL(0 0 1.99m 0 2.01m 5 14m 5)",
            "V_SW1 c1 0 PWL(0 0 1.99m 0 2.01m 5 7.99m 5 8.01m 0 14m 0)",
        ).replace("meas tran i_ss_ovl avg i(V_BAT) from=5.5m to=7.8m\n", "")
        self.cand["tb3"].write_text(changed, encoding="utf-8")

        res = diff_spice_stimulus(self.base["tb3"], self.cand["tb3"])
        codes = {f.code for f in res.findings}
        self.assertEqual(res.status, Status.FAIL)
        self.assertIn("SPICE_STIMULUS_SOURCE_CHANGED", codes)
        self.assertIn("SPICE_MEASUREMENT_OMITTED", codes)

    def test_detects_omitted_board_omitted_spice_and_cad_exclusion_increase(self) -> None:
        base_cad = self.tmp / "base_cad.json"
        cand_cad = self.tmp / "cand_cad.json"
        base_cad.write_text(json.dumps({"total_internal_vs_shell_pairs_checked": 90, "total_internal_vs_internal_pairs_checked": 153, "excluded_pairs": 0}), encoding="utf-8")
        cand_cad.write_text(json.dumps({"total_internal_vs_shell_pairs_checked": 85, "total_internal_vs_internal_pairs_checked": 153, "excluded_pairs": 5}), encoding="utf-8")

        results = diff_package_suite(
            base_boards={"PCB1": {"pcb": self.base["pcb"]}, "PCB2": {"pcb": self.base["pcb"]}},
            cand_boards={"PCB1": {"pcb": self.cand["pcb"]}},
            base_spice_tbs={"tb3": self.base["tb3"]},
            cand_spice_tbs={},
            base_cad_report=base_cad,
            cand_cad_report=cand_cad,
        )
        all_codes = {f.code for r in results for f in r.findings}
        self.assertIn("DIFF_BOARD_OMITTED", all_codes)
        self.assertIn("DIFF_SPICE_TESTBENCH_OMITTED", all_codes)
        self.assertIn("DIFF_CAD_EXCLUSIONS_INCREASED", all_codes)
        self.assertIn("DIFF_CAD_PAIRS_REDUCED", all_codes)


if __name__ == "__main__":
    unittest.main()
