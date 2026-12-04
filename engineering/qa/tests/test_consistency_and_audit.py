"""Unit & fault-injection tests for schematic/PCB audit, cross-domain consistency, and JLCEDA."""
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
    CLEAN_PCB_TEMPLATE,
    CLEAN_SCH_TEMPLATE,
    write_clean_board_suite,
    write_jlceda_v3_artifacts,
)
from zyd_qa.checks.consistency import (  # noqa: E402
    check_bom_consistency,
    check_jlceda_project,
    check_sch_pcb_consistency,
    check_spice_hw_consistency,
)
from zyd_qa.checks.schematic_pcb_audit import (  # noqa: E402
    audit_dru_coverage,
    audit_pcb,
    audit_schematic,
)
from zyd_qa.models import Status  # noqa: E402
from zyd_qa.parsers import parse_bom_csv, parse_kicad_pcb, parse_kicad_sch, parse_spice_library  # noqa: E402


class TestAuditAndConsistency(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.clean = write_clean_board_suite(self.tmp / "clean")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_clean_suite_all_pass(self) -> None:
        sch = parse_kicad_sch(self.clean["sch"])
        pcb = parse_kicad_pcb(self.clean["pcb"])
        bom = parse_bom_csv(self.clean["bom"])
        lib = parse_spice_library(self.clean["lib"])

        self.assertEqual(audit_schematic(sch).status, Status.PASS)
        self.assertEqual(audit_pcb(pcb).status, Status.PASS)
        self.assertEqual(audit_dru_coverage(pcb, self.clean["dru"]).status, Status.PASS)
        self.assertEqual(check_sch_pcb_consistency(sch, pcb).status, Status.PASS)
        self.assertEqual(check_bom_consistency(bom, [("BoardA", pcb)], [("BoardA", sch)]).status, Status.PASS)
        self.assertEqual(check_spice_hw_consistency(lib, [("BoardA", pcb)], bom=bom).status, Status.PASS)

    def test_fault_empty_and_formal_schematic(self) -> None:
        empty_p = self.tmp / "empty.kicad_sch"
        empty_p.write_text('(kicad_sch (version 20231120) (uuid "u1"))\n', encoding="utf-8")
        res = audit_schematic(empty_p)
        self.assertEqual(res.status, Status.FAIL)
        self.assertTrue(any(f.code == "EMPTY_SCHEMATIC" for f in res.findings))

        # Formal schematic: symbols present, zero wires and zero labels
        formal_txt = CLEAN_SCH_TEMPLATE.split("(wire ")[0] + "\n)\n"
        formal_p = self.tmp / "formal.kicad_sch"
        formal_p.write_text(formal_txt, encoding="utf-8")
        res2 = audit_schematic(formal_p)
        self.assertEqual(res2.status, Status.FAIL)
        self.assertTrue(any(f.code == "FORMAL_UNWIRED_SCHEMATIC" for f in res2.findings))

    def test_fault_dangling_and_detached_labels(self) -> None:
        bad_txt = CLEAN_SCH_TEMPLATE.replace(
            '(global_label "CMP_INP_RB" (at 35.56 53.34 0) (uuid "l4g"))',
            '(label "FLOATING_ORPHAN" (at 5.0 5.0 0) (uuid "l99"))',
        )
        p = self.tmp / "dangling.kicad_sch"
        p.write_text(bad_txt, encoding="utf-8")
        res = audit_schematic(p)
        codes = {f.code for f in res.findings}
        self.assertEqual(res.status, Status.FAIL)
        self.assertIn("LABEL_DETACHED", codes)
        self.assertIn("LABEL_DANGLING", codes)

    def test_fault_wrong_pin_type_and_power_pinout_swap(self) -> None:
        # Degrade all TLV3201 pins to passive
        passive_txt = (
            CLEAN_SCH_TEMPLATE.replace("(pin output ", "(pin passive ")
            .replace("(pin power_in ", "(pin passive ")
            .replace("(pin input ", "(pin passive ")
        )
        p1 = self.tmp / "all_passive.kicad_sch"
        p1.write_text(passive_txt, encoding="utf-8")
        res1 = audit_schematic(p1, strict_pin_types=True)
        self.assertEqual(res1.status, Status.FAIL)
        self.assertTrue(any(f.code == "WRONG_PIN_TYPE_ALL_PASSIVE_IC" for f in res1.findings))

        # Swap TLV3201 pin 1 (OUT) and pin 2 (GND) net names on PCB
        swapped_pcb = CLEAN_PCB_TEMPLATE.replace(
            '(pad "1" smd rect (at -1 -1) (size 0.4 0.4) (layers "F.Cu") (net 1 "CMP_OUT_RB"))',
            '(pad "1" smd rect (at -1 -1) (size 0.4 0.4) (layers "F.Cu") (net 2 "GND"))',
        )
        p2 = self.tmp / "swapped.kicad_pcb"
        p2.write_text(swapped_pcb, encoding="utf-8")
        res2 = audit_pcb(p2)
        self.assertEqual(res2.status, Status.FAIL)
        self.assertTrue(any(f.code == "PCB_POWER_DEVICE_PAD_NET_MISMATCH" for f in res2.findings))

    def test_fault_copperless_net_and_dead_dru_rule(self) -> None:
        # Remove segment s4 on VCC_CMP_RB -> copperless multi-pad critical net
        no_copper_pcb = CLEAN_PCB_TEMPLATE.replace(
            '(segment (start 11.0 6.0) (end 15.3 5.0) (width 0.20) (layer "F.Cu") (net 5) (uuid "s4"))',
            "",
        )
        p = self.tmp / "nocopper.kicad_pcb"
        p.write_text(no_copper_pcb, encoding="utf-8")
        res = audit_pcb(p)
        self.assertEqual(res.status, Status.FAIL)
        self.assertTrue(any(f.code == "NET_NO_COPPER_CRITICAL" and f.net == "VCC_CMP_RB" for f in res.findings))

        # Dead DRU rule targeting VCC_CMP_TRUNK while board has VCC_CMP_RB
        dru_p = self.tmp / "dead.kicad_dru"
        dru_p.write_text(
            '(version 1)\n(rule "DEAD_PWR" (condition "A.NetName == \'VCC_CMP_TRUNK\'") (constraint track_width (min 0.18mm)))\n',
            encoding="utf-8",
        )
        dres = audit_dru_coverage(self.clean["pcb"], dru_p)
        self.assertEqual(dres.status, Status.FAIL)
        self.assertTrue(any(f.code == "DRU_RULE_DEAD_NET_CONDITION" for f in dres.findings))

    def test_fault_sch_pcb_bom_spice_inconsistencies(self) -> None:
        # 1. Missing footprint R2 on PCB + footprint mismatch on R1 + missing pad 5 on U15
        bad_pcb_txt = CLEAN_PCB_TEMPLATE.replace(
            '  (footprint "HALO_R6R1:PASSIVE_0201" (layer "F.Cu") (at 15 5 0) (uuid "fp3")\n'
            '    (property "Reference" "R2" (at 0 0 0))\n'
            '    (property "Value" "150k" (at 0 1 0))\n'
            '    (pad "1" smd rect (at -0.3 0) (size 0.3 0.3) (layers "F.Cu") (net 4 "CMP_INM_RB"))\n'
            '    (pad "2" smd rect (at 0.3 0) (size 0.3 0.3) (layers "F.Cu") (net 5 "VCC_CMP_RB"))\n'
            '  )',
            "",
        ).replace(
            '(footprint "HALO_R6R1:PASSIVE_0201" (layer "F.Cu") (at 5 5 0)',
            '(footprint "HALO_R6R1:PASSIVE_0402" (layer "F.Cu") (at 5 5 0)',
        ).replace(
            '(pad "5" smd rect (at 1 1) (size 0.4 0.4) (layers "F.Cu") (net 5 "VCC_CMP_RB"))',
            "",
        )
        bad_pcb_p = self.tmp / "bad.kicad_pcb"
        bad_pcb_p.write_text(bad_pcb_txt, encoding="utf-8")

        res = check_sch_pcb_consistency(self.clean["sch"], bad_pcb_p)
        codes = {f.code for f in res.findings}
        self.assertEqual(res.status, Status.FAIL)
        self.assertIn("COMPONENT_MISSING_IN_PCB", codes)
        self.assertIn("FOOTPRINT_MISMATCH", codes)
        self.assertIn("PIN_PAD_SET_MISMATCH", codes)

        # 2. BOM consistency catches missing R2 in PCB
        bom_res = check_bom_consistency(self.clean["bom"], [("BoardA", parse_kicad_pcb(bad_pcb_p))])
        self.assertEqual(bom_res.status, Status.FAIL)
        self.assertTrue(any(f.code == "BOM_COMPONENT_MISSING_IN_PCB" and f.component == "R2" for f in bom_res.findings))

        # 3. SPICE behavioral shortcut detection
        bad_lib = self.tmp / "bad.lib"
        bad_lib.write_text(
            ".subckt FAST_IDEAL_DIODE_BAD vin vout gnd\nB_vsup vcc 0 V={max(V(vin), V(vout))}\n.ends\n",
            encoding="utf-8",
        )
        sres = check_spice_hw_consistency(bad_lib, [("BoardA", parse_kicad_pcb(self.clean["pcb"]))])
        self.assertEqual(sres.status, Status.FAIL)
        self.assertTrue(any(f.code == "SPICE_BEHAVIORAL_SHORTCUT_DETECTED" for f in sres.findings))

    def test_jlceda_native_and_json_normal_and_fault(self) -> None:
        # Native .epro2, .eprj3, .eprj2 clean PASS
        arts = write_jlceda_v3_artifacts(self.tmp / "jlc_clean", fault_missing_pcb_comp=False)
        for key in ("eprj3", "epro2", "eprj2"):
            r = check_jlceda_project(arts[key])
            self.assertEqual(r.status, Status.PASS, f"{key} failed: {r.summary}")
            self.assertEqual(r.metrics["sch_components"], 2)  # deleted U_OLD properly dropped!
            self.assertTrue(len(r.unknown_items) >= 1)  # native DRC/ERC absent must be marked unknown!

        # Fault-injected .epro2 missing R1 in PCB
        bad_arts = write_jlceda_v3_artifacts(self.tmp / "jlc_fault", fault_missing_pcb_comp=True)
        r_bad = check_jlceda_project(bad_arts["epro2"])
        self.assertEqual(r_bad.status, Status.FAIL)
        self.assertTrue(any(f.code == "JLCEDA_COMPONENT_MISSING_IN_PCB" and f.component == "R1" for f in r_bad.findings))

        # Agent 6 public JSON export sample (normal)
        sample_json = QA_ROOT / "examples" / "sample_agent6_jlceda_export.json"
        r_json = check_jlceda_project(sample_json)
        self.assertEqual(r_json.status, Status.PASS)

        # Agent 6 JSON export fault-injected (copperless net + DRC errors)
        bad_data = json.loads(sample_json.read_text(encoding="utf-8"))
        bad_data["pcb"]["tracks"] = []
        bad_data["pcb"]["vias"] = []
        bad_data["drc"]["errors"] = 2
        bad_json = self.tmp / "bad_agent6.json"
        bad_json.write_text(json.dumps(bad_data), encoding="utf-8")
        r_jbad = check_jlceda_project(bad_json)
        codes = {f.code for f in r_jbad.findings}
        self.assertEqual(r_jbad.status, Status.FAIL)
        self.assertIn("JLCEDA_NET_NO_COPPER", codes)
        self.assertIn("JLCEDA_NATIVE_DRC_FAIL", codes)


if __name__ == "__main__":
    unittest.main()
