"""QA-02 isolated /tmp fault-injection, patch admission, normalized DRC diff, KiCad 9/10 & SPICE R3 tests."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

QA_ROOT = Path(__file__).resolve().parent.parent
if str(QA_ROOT) not in sys.path:
    sys.path.insert(0, str(QA_ROOT))

from tests.fixtures_factory import CLEAN_PCB_TEMPLATE, write_clean_board_suite  # noqa: E402
from zyd_qa.checks.drc_erc import classify_schematic_parity, compare_drc_normalized  # noqa: E402
from zyd_qa.checks.kicad_native_pipeline import detect_kicad10_readonly, inspect_kicad_cli_flags, run_kicad9_zone_fill_and_drc  # noqa: E402
from zyd_qa.checks.patch_admission import (  # noqa: E402
    admit_patch_atomic,
    audit_board_mutation,
    compute_target_bundle_hashes,
    verify_patch_manifest_hashes,
)
from zyd_qa.checks.spice_audit_r3 import (  # noqa: E402
    audit_m09_dual_criterion,
    audit_pz3_corners_report,
    audit_tb5_energy_and_convergence,
    audit_waveform_sampling,
)
from zyd_qa.models import Status, ValidationReport  # noqa: E402
from zyd_qa.runner import _decode_output, detect_tools  # noqa: E402


class TestQA02AdmissionAndFaultInjection(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="zyd_qa02_fi_")
        self.tmp = Path(self._tmp.name)
        self.clean = write_clean_board_suite(self.tmp / "base")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _drc_file(self, name: str, payload: dict) -> Path:
        p = self.tmp / name
        p.write_text(json.dumps(payload), encoding="utf-8")
        return p

    def test_fault_wrong_sha_rejects_atomically_with_zero_write(self) -> None:
        """Fault injection #1: Wrong base PCB or DRU SHA rejects BEFORE writing output."""
        hashes = compute_target_bundle_hashes(self.clean["pcb"])
        bad_expected = dict(hashes)
        bad_expected["pcb_sha256"] = "deadbeef" * 8
        out_pcb = self.tmp / "should_not_exist.kicad_pcb"

        checks, meta = admit_patch_atomic(
            base_pcb=self.clean["pcb"],
            candidate_pcb_or_builder=self.clean["pcb"],
            final_output_pcb=out_pcb,
            expected_hashes=bad_expected,
            board_name="BoardA",
        )
        self.assertFalse(meta["admitted"])
        self.assertFalse(meta["atomic_wrote_output"])
        self.assertFalse(out_pcb.exists(), "Atomic fail MUST NOT write output PCB to disk!")
        self.assertTrue(any(f.code == "BASE_SHA_MISMATCH" for c in checks for f in c.findings))

        # Also check DRU/PRO hash mismatch
        bad_dru_exp = dict(hashes)
        bad_dru_exp["dru_sha256"] = "11" * 32
        chk_dru = verify_patch_manifest_hashes(hashes, bad_dru_exp, board_name="BoardA")
        self.assertEqual(chk_dru.status, Status.FAIL)
        self.assertTrue(any(f.code == "TARGET_HASH_MISMATCH_DRU_SHA256" for f in chk_dru.findings))

    def test_fault_drc_error_short_exclusion_warning_unconnected_degradation(self) -> None:
        """Fault injection #2: Normalized violation ID diff catches same-total swap, shorts, exclusions, warnings, unconnected."""
        base_drc = self._drc_file(
            "base_drc.json",
            {
                "kicad_version": "9.0.9",
                "violations": [
                    {
                        "type": "hole_clearance",
                        "severity": "error",
                        "description": "Hole clearance",
                        "items": [{"description": "Pad 1 [GND] of U15", "pos": {"x": 1.0, "y": 2.0}}],
                    },
                    {
                        "type": "track_dangling",
                        "severity": "warning",
                        "description": "Dangling track",
                        "items": [{"description": "Track [GND]", "pos": {"x": 3.0, "y": 4.0}}],
                    },
                ],
                "unconnected_items": [
                    {"type": "unconnected_items", "severity": "error", "description": "Missing", "items": [{"description": "Pad 3 [CMP_INP_RB] of U15", "pos": {"x": 9.0, "y": 6.0}}]}
                ],
                "schematic_parity": [],
            },
        )
        # Same total errors=1, BUT swapped to a NEW error at a different location + added short + added exclusion + added warning + extra unconnected!
        bad_cand_drc = self._drc_file(
            "cand_drc.json",
            {
                "kicad_version": "9.0.9",
                "violations": [
                    {
                        "type": "clearance",
                        "severity": "error",
                        "description": "Brand new clearance error",
                        "items": [{"description": "Track [VCC_CMP_RB]", "pos": {"x": 15.0, "y": 5.0}}],
                    },
                    {
                        "type": "shorting_items",
                        "severity": "error",
                        "description": "Short between VCC_CMP_RB and GND",
                        "items": [{"description": "Track [VCC_CMP_RB]", "pos": {"x": 14.0, "y": 5.0}}],
                    },
                    {
                        "type": "hole_clearance",
                        "severity": "exclusion",
                        "description": "Hidden excluded error",
                        "items": [{"description": "Pad 1 [GND] of U15", "pos": {"x": 1.0, "y": 2.0}}],
                    },
                    {
                        "type": "track_dangling",
                        "severity": "warning",
                        "description": "Dangling track",
                        "items": [{"description": "Track [GND]", "pos": {"x": 3.0, "y": 4.0}}],
                    },
                    {
                        "type": "track_dangling",
                        "severity": "warning",
                        "description": "New dangling track",
                        "items": [{"description": "Track [VCC_CMP_RB]", "pos": {"x": 15.2, "y": 5.1}}],
                    },
                ],
                "unconnected_items": [
                    {"type": "unconnected_items", "severity": "error", "description": "Missing", "items": [{"description": "Pad 3 [CMP_INP_RB] of U15", "pos": {"x": 9.0, "y": 6.0}}]},
                    {"type": "unconnected_items", "severity": "error", "description": "New unconn", "items": [{"description": "Pad 2 [GND] of U15", "pos": {"x": 9.0, "y": 5.0}}]},
                ],
                "schematic_parity": [],
            },
        )
        res = compare_drc_normalized(base_drc, bad_cand_drc, board_name="BoardA")
        codes = {f.code for f in res.findings}
        self.assertEqual(res.status, Status.FAIL)
        self.assertIn("NEW_SHORT_INTRODUCED", codes)
        self.assertIn("NEW_DRC_ERROR_INTRODUCED", codes)
        self.assertIn("DRC_EXCLUSION_INCREASED", codes)
        self.assertIn("DRC_WARNING_INCREASED", codes)
        self.assertIn("DRC_UNCONNECTED_DEGRADED", codes)

    def test_fault_locked_copper_whitelist_keepout_coord_and_netlist_tampering(self) -> None:
        """Fault injection #3 & #4: Locked copper delete, out-of-whitelist net, keepout edit, moved component, netlist mutation."""
        cand_txt = (
            CLEAN_PCB_TEMPLATE
            # Delete locked segment s2 on GND
            .replace('(segment (start 4.7 5.0) (end 9.0 5.0) (width 0.15) (layer "F.Cu") (net 2) (uuid "s2"))', "")
            # Add track on out-of-whitelist net CMP_INM_RB (net 4)
            .replace(
                '(via (at 7.0 5.0) (size 0.35) (drill 0.20) (layers "F.Cu" "B.Cu") (net 2) (uuid "v1"))',
                '(via (at 7.0 5.0) (size 0.35) (drill 0.20) (layers "F.Cu" "B.Cu") (net 2) (uuid "v1"))\n'
                '  (segment (start 11.0 4.0) (end 12.0 4.0) (width 0.12) (layer "F.Cu") (net 4) (uuid "s_bad"))\n'
                '  (zone (net 0) (net_name "") (layer "F.Cu") (uuid "ko1") (keepout (tracks not_allowed) (vias not_allowed)) (polygon (pts (xy 0 0) (xy 2 0) (xy 2 2) (xy 0 2))))',
            )
            # Move component R1 from (5 5) to (5.5 5)
            .replace('(footprint "HALO_R6R1:PASSIVE_0201" (layer "F.Cu") (at 5 5 0)', '(footprint "HALO_R6R1:PASSIVE_0201" (layer "F.Cu") (at 5.5 5 0)')
            # Mutate pad 3 net of U15 (netlist change!)
            .replace('(pad "3" smd rect (at -1 1) (size 0.4 0.4) (layers "F.Cu") (net 3 "CMP_INP_RB"))', '(pad "3" smd rect (at -1 1) (size 0.4 0.4) (layers "F.Cu") (net 2 "GND"))')
        )
        cand_p = self.tmp / "tampered.kicad_pcb"
        cand_p.write_text(cand_txt, encoding="utf-8")

        res = audit_board_mutation(
            self.clean["pcb"],
            cand_p,
            board_name="BoardA",
            whitelist_nets=["VCC_CMP_RB"],
            locked_copper_nets=["GND"],
        )
        codes = {f.code for f in res.findings}
        self.assertEqual(res.status, Status.FAIL)
        self.assertIn("EXISTING_COPPER_DELETED", codes)
        self.assertIn("LOCKED_COPPER_VIOLATION", codes)
        self.assertIn("OUT_OF_WHITELIST_NET", codes)
        self.assertIn("KEEPOUT_MODIFIED", codes)
        self.assertIn("COMPONENT_COORDINATE_CHANGED", codes)
        self.assertIn("NETLIST_MODIFIED", codes)

    def test_fault_script_rc0_does_not_pass_engineering_gate_and_atomic_success(self) -> None:
        """Fault injection #5: A rogue builder exiting rc=0 while violating whitelist MUST FAIL with zero output write."""
        out_bad = self.tmp / "rogue_out.kicad_pcb"

        def rogue_builder_rc0(base_p: Path, cand_p: Path) -> int:
            # Sneakily deletes GND segment while returning exit code 0!
            txt = base_p.read_text(encoding="utf-8").replace(
                '(segment (start 4.7 5.0) (end 9.0 5.0) (width 0.15) (layer "F.Cu") (net 2) (uuid "s2"))', ""
            )
            cand_p.write_text(txt, encoding="utf-8")
            return 0  # Script claims success!

        checks, meta = admit_patch_atomic(
            base_pcb=self.clean["pcb"],
            candidate_pcb_or_builder=rogue_builder_rc0,
            final_output_pcb=out_bad,
            expected_hashes=compute_target_bundle_hashes(self.clean["pcb"]),
            locked_copper_nets=["GND"],
            board_name="BoardA",
        )
        self.assertEqual(meta["external_builder_rc"], 0)
        self.assertFalse(meta["admitted"])
        self.assertFalse(out_bad.exists(), "Failed engineering gate must NEVER write output even when builder rc==0!")
        rep = ValidationReport(command="admit-patch", checks=checks)
        self.assertEqual(rep.overall_status, Status.FAIL)

        # Now verify a CLEAN additive patch on whitelisted net VCC_CMP_RB ADMITS atomically!
        out_ok = self.tmp / "clean_promoted.kicad_pcb"

        def clean_builder(base_p: Path, cand_p: Path) -> int:
            txt = base_p.read_text(encoding="utf-8").replace(
                '(via (at 7.0 5.0) (size 0.35) (drill 0.20) (layers "F.Cu" "B.Cu") (net 2) (uuid "v1"))',
                '(via (at 7.0 5.0) (size 0.35) (drill 0.20) (layers "F.Cu" "B.Cu") (net 2) (uuid "v1"))\n'
                '  (segment (start 11.0 6.0) (end 12.0 6.0) (width 0.20) (layer "B.Cu") (net 5) (uuid "s_add"))',
            )
            cand_p.write_text(txt, encoding="utf-8")
            return 0

        checks_ok, meta_ok = admit_patch_atomic(
            base_pcb=self.clean["pcb"],
            candidate_pcb_or_builder=clean_builder,
            final_output_pcb=out_ok,
            expected_hashes=compute_target_bundle_hashes(self.clean["pcb"]),
            whitelist_nets=["VCC_CMP_RB"],
            locked_copper_nets=["GND"],
            board_name="BoardA",
        )
        self.assertTrue(meta_ok["admitted"])
        self.assertTrue(meta_ok["atomic_wrote_output"])
        self.assertTrue(out_ok.exists())
        self.assertEqual(ValidationReport(command="admit-patch", checks=checks_ok).overall_status, Status.PASS)

    def test_fault_spice_missing_log_nan_low_sampling_and_unproven_default_zero(self) -> None:
        """Fault injection #6: Missing log/wf, NaN sample, incomplete window, low switching density, default 0.0 -> FAIL."""
        # Missing waveform
        r_miss = audit_waveform_sampling(self.tmp / "no_wf.txt", 5.5e-3, 7.8e-3, reported_std=0.0)
        self.assertEqual(r_miss.status, Status.FAIL)
        self.assertTrue(any(f.code == "SPICE_WAVEFORM_MISSING" for f in r_miss.findings))

        # NaN sample + short time window
        wf_nan = self.tmp / "nan_wf.txt"
        wf_nan.write_text("time val\n0.0 1.0\n5.5e-3 NaN\n6.0e-3 1.0\n", encoding="utf-8")
        r_nan = audit_waveform_sampling(wf_nan, 5.5e-3, 7.8e-3, min_samples=10, reported_std=0.0)
        codes = {f.code for f in r_nan.findings}
        self.assertEqual(r_nan.status, Status.FAIL)
        self.assertIn("SPICE_NON_FINITE_SAMPLE", codes)
        self.assertIn("SPICE_WINDOW_NOT_COVERED", codes)
        self.assertIn("SPICE_INSUFFICIENT_SAMPLES", codes)

        # Low switching cycle density (< 50 pts/cycle) + unproven 0.0 reported_std contradicting actual std
        wf_low = self.tmp / "low_density.txt"
        lines = ["time val"] + [f"{i * 1e-4:.6e} {0.058 + (0.002 if i % 2 else -0.002):.6e}" for i in range(90)]
        wf_low.write_text("\n".join(lines), encoding="utf-8")
        r_low = audit_waveform_sampling(
            wf_low, 5.5e-3, 7.8e-3, min_samples=10, switching_period_s=5e-4, min_pts_per_cycle=50, reported_std=0.0
        )
        codes2 = {f.code for f in r_low.findings}
        self.assertEqual(r_low.status, Status.FAIL)
        self.assertIn("SPICE_LOW_SWITCHING_CYCLE_DENSITY", codes2)
        self.assertIn("SPICE_UNPROVEN_ZERO", codes2)

        # PZ3 corners JSON with default 0.0 ripple & no sample_count -> FAIL
        pz3_p = self.tmp / "pz3.json"
        pz3_p.write_text(json.dumps({"corners": [{"corner": "01_Nom", "tail_std_mA": 0.0, "pass": True}]}), encoding="utf-8")
        r_pz3 = audit_pz3_corners_report(pz3_p)
        self.assertEqual(r_pz3.status, Status.FAIL)
        self.assertTrue(any(f.code == "SPICE_UNPROVEN_ZERO_DEFAULT" for f in r_pz3.findings))

    def test_m09_dual_criterion_refuses_unapproved_d08b_pass(self) -> None:
        """M09 original FAIL + TB3-B PASS must remain FAIL while D08-B is unapproved, and catch self-promoted PASS."""
        sp = self.tmp / "spice_m09"
        sp.mkdir()
        (sp / "tb3a_r6r1_exact_r5r5_stimulus.log").write_text("No. of Data Rows : 100\nvout_rec = 2.335712\nngspice-42 done\n", encoding="utf-8")
        (sp / "tb3b_r6r1_overload_and_true_recovery.log").write_text("No. of Data Rows : 100\nvout_rec = 4.188848\nngspice-42 done\n", encoding="utf-8")
        (sp / "T02_spice_16metrics_verification_summary.json").write_text(json.dumps({"overall_status": "PASS"}), encoding="utf-8")

        r_unapp = audit_m09_dual_criterion(sp, d08b_approved=False)
        self.assertEqual(r_unapp.status, Status.FAIL)
        codes = {f.code for f in r_unapp.findings}
        self.assertIn("M09_HISTORICAL_TB3A_FAIL", codes)
        self.assertIn("UNAPPROVED_THRESHOLD_SELF_PROMOTION", codes)

        # With explicit owner D08-B approval flag, proposed TB3-B governs
        r_app = audit_m09_dual_criterion(sp, d08b_approved=True)
        self.assertEqual(r_app.status, Status.PASS)

    def test_mixed_utf16le_prefix_and_utf8_stderr_decode(self) -> None:
        mixed = "wsl: localhost notice\r\n".encode("utf-16-le") + b"usage: apply_halo_v2_patch.py: error: --target required\n"
        dec = _decode_output(mixed)
        self.assertIn("localhost", dec)
        self.assertIn("--target required", dec)

    def test_schematic_parity_classifier(self) -> None:
        items = [
            {"type": "net_conflict", "description": "Pad net (GND) doesn't match net given by schematic (/GND)."},
            {"type": "net_conflict", "description": "Pad missing net given by schematic (unconnected-(D2-P5-Pad5))."},
            {"type": "net_conflict", "description": "Pad net (VSYS) doesn't match net given by schematic (/GND)."},
            {"type": "footprint_symbol_field_mismatch", "description": "Field differs"},
        ]
        cl = classify_schematic_parity(items)
        self.assertEqual(cl["leading_slash_prefix_mismatch"], 1)
        self.assertEqual(cl["unconnected_pad_label_mismatch"], 1)
        self.assertEqual(cl["true_net_or_part_mismatch"], 1)
        self.assertEqual(cl["footprint_symbol_field_mismatch"], 1)

    def test_kicad9_cli_flags_and_missing_sch_blocks_schematic_parity(self) -> None:
        tools = detect_tools()
        k9 = tools.get("kicad_cli")
        if not k9 or not k9.available:
            self.skipTest("KiCad 9 kicad-cli unavailable on host")
        caps9 = inspect_kicad_cli_flags(k9, subcmd="drc")
        self.assertTrue(caps9["supports_schematic_parity"])
        self.assertFalse(caps9["supports_refill_zones"], "KiCad 9 must NOT be assumed to support KiCad 10 --refill-zones!")

        # Copy PCB WITHOUT matching .kicad_sch -> require_schematic_parity=True MUST return BLOCKED (never plain DRC PASS!)
        iso = self.tmp / "pcb_only"
        iso.mkdir()
        pcb_only = iso / "SoloBoard.kicad_pcb"
        shutil.copy2(self.clean["pcb"], pcb_only)
        shutil.copy2(self.clean["pro"], iso / "SoloBoard.kicad_pro")
        shutil.copy2(self.clean["dru"], iso / "SoloBoard.kicad_dru")

        res = run_kicad9_zone_fill_and_drc(
            pcb_only,
            self.tmp / "k9_out",
            board_name="SoloBoard",
            require_schematic_parity=True,
        )
        self.assertEqual(res.status, Status.BLOCKED)
        self.assertEqual(res.metrics["schematic_parity_status"], "BLOCKED")
        self.assertTrue(any(f.code == "SCHEMATIC_PARITY_BLOCKED" for f in res.findings))

        k10 = detect_kicad10_readonly()
        if k10.available:
            caps10 = inspect_kicad_cli_flags(k10, subcmd="drc")
            self.assertTrue(caps10["supports_refill_zones"])

    def test_fault_forbidden_008004_and_narrow_power_and_cli_subcommands(self) -> None:
        """Fault injection #7: Forbidden 008004 passive & narrow power rail + CLI exit code checks."""
        from zyd_qa.checks import audit_power_highspeed_and_passive_rules
        from zyd_qa.cli import main as cli_main
        from zyd_qa.provenance import sha256_file

        bad_pcb = self.tmp / "bad_008004.kicad_pcb"
        txt = self.clean["pcb"].read_text(encoding="utf-8").replace("HALO_R6R1:PASSIVE_0201", "HALO_R6R1:PASSIVE_008004", 1)
        bad_pcb.write_text(txt, encoding="utf-8")

        res = audit_power_highspeed_and_passive_rules(bad_pcb, board_name="TestBoard", strict_power_width=True)
        self.assertEqual(res.status, Status.FAIL)
        codes = {f.code for f in res.findings}
        self.assertIn("FORBIDDEN_PASSIVE_PACKAGE", codes)
        self.assertIn("POWER_TRACE_BELOW_MIN_WIDTH", codes)

        # CLI admit-patch rejects forbidden 008004 candidate with exit code 1 and ZERO output write!
        out_pcb = self.tmp / "cli_promoted.kicad_pcb"
        rep_out = self.tmp / "cli_admit_report.json"
        rc = cli_main([
            "admit-patch",
            "--base-pcb", str(self.clean["pcb"]),
            "--cand-pcb", str(bad_pcb),
            "--base-sha256", sha256_file(self.clean["pcb"]),
            "--promote-out", str(out_pcb),
            "--out", str(rep_out),
            "--quiet",
        ])
        self.assertEqual(rc, 1)
        self.assertFalse(out_pcb.exists(), "CLI admit-patch must NOT write output on rejection!")
        rep = json.loads(rep_out.read_text(encoding="utf-8"))
        self.assertEqual(rep["schema_version"], "2.0.0")
        self.assertEqual(rep["overall_status"], "FAIL")

        # CLI drc-diff returns 0 on identical DRC and 1 on added short
        d1 = self.tmp / "cli_d1.json"
        d2 = self.tmp / "cli_d2.json"
        d1.write_text(json.dumps({"violations": [], "unconnected_items": [], "schematic_parity": []}), encoding="utf-8")
        d2.write_text(json.dumps({"violations": [{"type": "shorting_items", "severity": "error", "description": "Short", "items": [{"pos": {"x": 1, "y": 1}, "description": "Track"}]}], "unconnected_items": [], "schematic_parity": []}), encoding="utf-8")
        self.assertEqual(cli_main(["drc-diff", "--base-drc", str(d1), "--cand-drc", str(d1), "--quiet"]), 0)
        self.assertEqual(cli_main(["drc-diff", "--base-drc", str(d1), "--cand-drc", str(d2), "--quiet"]), 1)

    def test_ic01_cross_branch_pins_and_missing_repo_handling(self) -> None:
        """Verify IC01 pinned commit registry matches AGENT_INDEX.json (81b03afa) and fails closed on empty git dir."""
        from zyd_qa.checks.interface_audit import PINNED_COMMITS_IC01, verify_ic01_cross_branch_contracts

        self.assertEqual(PINNED_COMMITS_IC01["mgmt_anchor"], "81b03afa7c0262f8b7ad2db6edc483978b0614c8")
        self.assertEqual(PINNED_COMMITS_IC01["00_MASTER"], "79af0b682544151acf443e313ee51a359d41c285")
        self.assertEqual(PINNED_COMMITS_IC01["06_EDA"], "b7574026d975a7edf1d95a07ec4011dcab1c63a5")
        checks, waits = verify_ic01_cross_branch_contracts(self.tmp, require_downstream_handoffs=True)
        # On a non-git temp dir, contract checks fail closed (FAIL) and downstream handoffs are BLOCKED
        self.assertTrue(any(c.status == Status.FAIL for c in checks))
        self.assertTrue(any(w["wait_id"] == "WAIT_06_V3_SECURITY_FIX" for w in waits))
        self.assertTrue(any(w["wait_id"] == "WAIT_00_SNAP_1" for w in waits))


if __name__ == "__main__":
    unittest.main()
