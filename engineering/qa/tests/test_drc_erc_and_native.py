"""Unit & fault-injection tests for DRC/ERC JSON analysis and unified native (KiCad/ngspice/FreeCAD) verdict engine."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

QA_ROOT = Path(__file__).resolve().parent.parent
if str(QA_ROOT) not in sys.path:
    sys.path.insert(0, str(QA_ROOT))

from tests.fixtures_factory import write_clean_native_outputs  # noqa: E402
from zyd_qa.checks.drc_erc import analyze_drc_json, analyze_erc_json  # noqa: E402
from zyd_qa.checks.native_results import (  # noqa: E402
    evaluate_native_freecad,
    evaluate_native_kicad,
    evaluate_native_ngspice,
)
from zyd_qa.models import CheckResult, Status, ValidationReport, rollup_status  # noqa: E402


class TestDrcErcAndNativeResults(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.dirs = write_clean_native_outputs(self.tmp / "native_clean")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_clean_native_suite_pass(self) -> None:
        t01 = evaluate_native_kicad(self.dirs["kicad"])
        t02 = evaluate_native_ngspice(self.dirs["spice"])
        t03 = evaluate_native_freecad(self.dirs["cad"])
        self.assertEqual(t01.status, Status.PASS)
        self.assertEqual(t02.status, Status.PASS)
        self.assertEqual(t03.status, Status.PASS)
        rep = ValidationReport(command="test", checks=[t01, t02, t03])
        self.assertEqual(rep.overall_status, Status.PASS)
        self.assertEqual(rep.exit_code, 0)

    def test_drc_categorization_shorts_rules_warnings_unconnected_coords(self) -> None:
        drc_p = self.tmp / "mixed_drc.json"
        drc_p.write_text(
            json.dumps(
                {
                    "kicad_version": "9.0.9",
                    "violations": [
                        {
                            "type": "shorting_items",
                            "severity": "error",
                            "description": "Items shorting two nets",
                            "items": [
                                {"description": "Pad 1 [VSYS] of U15 on F.Cu", "pos": {"x": 12.34, "y": 5.67}},
                                {"description": "Track [GND] on F.Cu", "pos": {"x": 12.35, "y": 5.68}},
                            ],
                        },
                        {
                            "type": "hole_clearance",
                            "severity": "error",
                            "description": "Hole clearance violation",
                            "items": [{"description": "Pad 2 [VBAT_SW_RB] of Q3 on F.Cu", "pos": {"x": 4.2, "y": 1.1}}],
                        },
                        {
                            "type": "track_dangling",
                            "severity": "warning",
                            "description": "Track has unconnected end",
                            "items": [{"description": "Track [3V3] on F.Cu", "pos": {"x": 1.0, "y": 2.0}}],
                        },
                    ],
                    "unconnected_items": [
                        {
                            "type": "unconnected_items",
                            "severity": "error",
                            "description": "Missing connection",
                            "items": [{"description": "Pad 3 [1V8] of U1 on F.Cu", "pos": {"x": 8.0, "y": 3.0}}],
                        }
                    ],
                    "schematic_parity": [],
                }
            ),
            encoding="utf-8",
        )
        res = analyze_drc_json(drc_p, board_name="TestBoard")
        self.assertEqual(res.status, Status.FAIL)
        self.assertEqual(res.metrics["shorts"], 1)
        self.assertEqual(res.metrics["rule_errors"], 1)
        self.assertEqual(res.metrics["warnings"], 1)
        self.assertEqual(res.metrics["unconnected"], 1)
        self.assertIn("U15", res.metrics["top_components"])
        self.assertIn("VSYS", res.metrics["top_nets"])
        short_f = next(f for f in res.findings if f.category == "short")
        self.assertEqual(short_f.coord, {"x": 12.34, "y": 5.67})

    def test_erc_categorization_errors_and_warnings(self) -> None:
        erc_p = self.tmp / "mixed_erc.json"
        erc_p.write_text(
            json.dumps(
                {
                    "kicad_version": "9.0.9",
                    "sheets": [
                        {
                            "path": "/",
                            "violations": [
                                {
                                    "type": "label_dangling",
                                    "severity": "error",
                                    "description": "Label not connected to anything",
                                    "items": [{"description": "Label 'BAT_RR_N'", "pos": {"x": 1.83, "y": 0.77}}],
                                },
                                {
                                    "type": "lib_symbol_issues",
                                    "severity": "warning",
                                    "description": "Symbol mismatch",
                                    "items": [{"description": "Symbol U13", "pos": {"x": 10.0, "y": 20.0}}],
                                },
                            ],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        res = analyze_erc_json(erc_p, board_name="TestBoard")
        self.assertEqual(res.status, Status.FAIL)
        self.assertEqual(res.metrics["errors"], 1)
        self.assertEqual(res.metrics["warnings"], 1)
        self.assertIn("BAT_RR_N", res.metrics["top_nets"])

    def test_ngspice_failed_meas_is_fail_not_not_run(self) -> None:
        # Reproduce real R5-R6-R1 TB5 failure: meas tran e_sto_end failed!
        tb5 = self.dirs["spice"] / "tb5_r6r1_lowsoc_power_balanced.log"
        tb5.write_text(
            "No. of Data Rows : 524\nvbus_min = 3.15\nv3v3_min = 3.10\nv1v8_min = 1.79\n"
            "e_in_tot = 2.654e-3\ne_out_tot = 2.377e-3\ne_loss_tot = 2.81e-4\ne_sto_start = 1.423e-3\n"
            " meas tran e_sto_end find e_stored at=5.0m failed!\nError: measure e_sto_end find(AT) : out of interval\n",
            encoding="utf-8",
        )
        res = evaluate_native_ngspice(self.dirs["spice"], require_extended=True)
        self.assertEqual(res.status, Status.FAIL)
        ext1 = next(e for e in res.metrics["extended_checks"] if e["metric_id"] == "EXT1")
        self.assertEqual(ext1["status"], Status.FAIL.value)  # MUST be FAIL, NOT NOT_RUN!
        self.assertTrue(any(f.code == "SPICE_MEAS_FAILED" for f in res.findings))

    def test_distinguish_not_run_vs_blocked_vs_fail_vs_unknown(self) -> None:
        empty_dir = self.tmp / "empty_out"
        empty_dir.mkdir()
        # Tool not run (no tool availability error) -> NOT_RUN
        self.assertEqual(evaluate_native_kicad(empty_dir, tool_available=True).status, Status.NOT_RUN)
        self.assertEqual(evaluate_native_ngspice(empty_dir, tool_available=True).status, Status.NOT_RUN)
        self.assertEqual(evaluate_native_freecad(empty_dir, tool_available=True).status, Status.NOT_RUN)

        # Tool unavailable -> BLOCKED
        self.assertEqual(evaluate_native_kicad(empty_dir, tool_available=False).status, Status.BLOCKED)
        self.assertEqual(evaluate_native_ngspice(empty_dir, tool_available=False).status, Status.BLOCKED)
        self.assertEqual(evaluate_native_freecad(empty_dir, tool_available=False).status, Status.BLOCKED)

        # FreeCAD ModuleNotFoundError log -> BLOCKED
        cad_blk = self.tmp / "cad_blocked"
        cad_blk.mkdir()
        (cad_blk / "freecad_r6r1.log").write_text("Traceback:\nModuleNotFoundError: No module named 'FreeCAD'\n", encoding="utf-8")
        self.assertEqual(evaluate_native_freecad(cad_blk).status, Status.BLOCKED)

        # FreeCAD collision -> FAIL
        cad_fail = self.tmp / "cad_fail"
        cad_fail.mkdir()
        bad_cad = json.loads((self.dirs["cad"] / "freecad_r6r1_full90_report.json").read_text(encoding="utf-8"))
        bad_cad["internal_vs_shell_wall_collisions"] = 1
        (cad_fail / "freecad_r6r1_full90_report.json").write_text(json.dumps(bad_cad), encoding="utf-8")
        self.assertEqual(evaluate_native_freecad(cad_fail).status, Status.FAIL)

    def test_strict_rollup_never_emits_pass_on_any_mandatory_non_pass(self) -> None:
        p = CheckResult("C1", "pass", "d", Status.PASS, "ok", mandatory=True)
        for bad_st in (Status.FAIL, Status.BLOCKED, Status.NOT_RUN, Status.UNKNOWN):
            c_bad = CheckResult("C2", "bad", "d", bad_st, "not ok", mandatory=True)
            self.assertEqual(rollup_status([p, c_bad]), bad_st)
            self.assertNotEqual(rollup_status([p, c_bad]), Status.PASS)
        # Empty mandatory checks -> UNKNOWN (never PASS)
        self.assertEqual(rollup_status([]), Status.UNKNOWN)
        # FAIL dominates BLOCKED/NOT_RUN/UNKNOWN
        self.assertEqual(
            rollup_status(
                [
                    CheckResult("C1", "a", "d", Status.NOT_RUN, ""),
                    CheckResult("C2", "b", "d", Status.BLOCKED, ""),
                    CheckResult("C3", "c", "d", Status.FAIL, ""),
                ]
            ),
            Status.FAIL,
        )


if __name__ == "__main__":
    unittest.main()
