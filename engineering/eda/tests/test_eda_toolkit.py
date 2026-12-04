#!/usr/bin/env python3
"""
ZYD HALO EDA-01 — Automated Regression Test Suite.

Run via WSL KiCad 9.0.9 Python:
  wsl python3 /mnt/d/AI-AR眼镜/产品设计/AI眼镜/_halo_eda01_repo/engineering/eda/tests/test_eda_toolkit.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EDA_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = EDA_ROOT / "tools"
BENCH_DIR = EDA_ROOT / "benchmarks"
PATCH_DIR = EDA_ROOT / "patches"

sys.path.insert(0, str(TOOLS_DIR))

from mechanical_guard import check_board_mechanical
from patch_engine import apply_patch
from qa_bridge import compute_structural_diff, run_native_kicad_drc, sha256_file


class TestHaloEdaToolkit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.base_pcb = BENCH_DIR / "baseline_copy" / "PCB1_Right_Main_r6r1.kicad_pcb"
        cls.base_dru = BENCH_DIR / "baseline_copy" / "PCB1_Right_Main_r6r1.kicad_dru"
        cls.base_pro = BENCH_DIR / "baseline_copy" / "PCB1_Right_Main_r6r1.kicad_pro"
        cls.base_sch = BENCH_DIR / "baseline_copy" / "PCB1_Right_Main_r6r1.kicad_sch"
        assert cls.base_pcb.exists(), f"Missing baseline PCB: {cls.base_pcb}"

    def test_01_cli_probe_and_inspect(self) -> None:
        r = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "halo_eda_exec.py"), "probe"],
            capture_output=True, text=True, check=True,
        )
        data = json.loads(r.stdout)
        self.assertEqual(data["pcbnew_version"], "9.0.9")
        self.assertTrue(data["capabilities"]["zone_creation_and_fill"])
        self.assertTrue(data["capabilities"]["headless_zero_gui"])

        r2 = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "halo_eda_exec.py"), "inspect", str(self.base_pcb), "--region", "5.0,0.0,17.5,7.8"],
            capture_output=True, text=True, check=True,
        )
        insp = json.loads(r2.stdout)
        self.assertEqual(insp["counts"]["footprints"], 97)
        self.assertEqual(insp["counts"]["tracks"], 1271)
        self.assertEqual(insp["counts"]["vias"], 124)
        self.assertEqual(insp["region_footprints_count"], 17)

    def test_02_mechanical_guard_baseline_and_violation_detection(self) -> None:
        rep = check_board_mechanical(self.base_pcb)
        self.assertTrue(rep["passed"])
        self.assertEqual(rep["violation_count"], 0)
        # Verify transactional `place` rolls back an illegal out-of-bounds move!
        with tempfile.TemporaryDirectory(prefix="test_place_") as td:
            tmp_pcb = Path(td) / "PCB1_Right_Main_r6r1.kicad_pcb"
            for suf in (".kicad_pcb", ".kicad_dru", ".kicad_pro"):
                shutil.copy2(self.base_pcb.with_suffix(suf), tmp_pcb.with_suffix(suf))
            orig_sha = sha256_file(tmp_pcb)
            r = subprocess.run(
                [sys.executable, str(TOOLS_DIR / "halo_eda_exec.py"), "place", str(tmp_pcb),
                 "--ref", "L1", "--x", "41.95", "--y", "7.75"],
                capture_output=True, text=True,
            )
            self.assertNotEqual(r.returncode, 0)
            out = json.loads(r.stdout)
            self.assertTrue(out["rolled_back"])
            self.assertFalse(out["mech_passed"])
            # File must be byte-identical after automatic rollback
            self.assertEqual(sha256_file(tmp_pcb), orig_sha)

    def test_03_region_a_benchmark_invariants(self) -> None:
        reg_a_pcb = BENCH_DIR / "kicad9_region_a" / "PCB1_Right_Main_r6r1_regionA.kicad_pcb"
        self.assertTrue(reg_a_pcb.exists(), "Region A output PCB missing")
        diff = compute_structural_diff(self.base_pcb, reg_a_pcb)
        self.assertTrue(diff["rules_preserved"]["kicad_dru_identical"])
        self.assertTrue(diff["rules_preserved"]["kicad_pro_identical"])
        self.assertEqual(diff["footprints_missing"], [])
        self.assertEqual(diff["pad_net_mismatches"], [])
        self.assertEqual(diff["tracks"]["removed_or_modified"], 0)
        self.assertEqual(diff["vias"]["removed_or_modified"], 0)
        self.assertGreater(diff["tracks"]["added"], 0)
        self.assertGreater(diff["zones"]["after_filled"], 0)
        mech = check_board_mechanical(reg_a_pcb)
        self.assertTrue(mech["passed"], f"Mechanical violations: {mech['violations']}")

    def test_04_region_b_benchmark_and_hole_clearance_reduction(self) -> None:
        reg_b_pcb = BENCH_DIR / "kicad9_region_b" / "PCB1_Right_Main_r6r1_regionB.kicad_pcb"
        self.assertTrue(reg_b_pcb.exists(), "Region B output PCB missing")
        diff = compute_structural_diff(self.base_pcb, reg_b_pcb)
        self.assertTrue(diff["rules_preserved"]["kicad_dru_identical"])
        self.assertTrue(diff["rules_preserved"]["kicad_pro_identical"])
        self.assertEqual(diff["footprints_missing"], [])
        self.assertEqual(diff["pad_net_mismatches"], [])
        with tempfile.TemporaryDirectory(prefix="test_regb_drc_") as td:
            d0 = run_native_kicad_drc(self.base_pcb, Path(td) / "d0.json")
            d1 = run_native_kicad_drc(reg_b_pcb, Path(td) / "d1.json")
            self.assertEqual(d1["shorts"], 0)
            self.assertLess(d1["errors"], d0["errors"], "Expected Region B hole_clearance errors to strictly decrease")
            self.assertLess(d1["unconnected"], d0["unconnected"], "Expected Region B unconnected items to strictly decrease")
        mech = check_board_mechanical(reg_b_pcb)
        self.assertTrue(mech["passed"], f"Mechanical violations: {mech['violations']}")

    def test_05_selective_patch_dry_run_and_apply_replay(self) -> None:
        patch_a = PATCH_DIR / "region_a_high_density_patch.json"
        patch_b = PATCH_DIR / "region_b_power_patch.json"
        self.assertTrue(patch_a.exists() and patch_b.exists())
        with tempfile.TemporaryDirectory(prefix="test_patch_") as td:
            td_p = Path(td)
            cand = td_p / "PCB1_Right_Main_r6r1_replayed.kicad_pcb"
            for suf in (".kicad_pcb", ".kicad_dru", ".kicad_pro"):
                shutil.copy2(self.base_pcb.with_suffix(suf), cand.with_suffix(suf))

            # Dry run must NOT modify file
            sha0 = sha256_file(cand)
            r_dry = apply_patch(cand, patch_b, dry_run=True)
            self.assertTrue(r_dry["passed"])
            self.assertEqual(sha256_file(cand), sha0)

            # Real selective apply of Region B power patch onto clean baseline copy
            r_b = apply_patch(cand, patch_b, dry_run=False, verify_drc=True)
            self.assertTrue(r_b["passed"])
            self.assertFalse(r_b["rolled_back"])
            self.assertEqual(r_b["drc_after_err_short_unconn"][1], 0)
            self.assertLess(r_b["drc_after_err_short_unconn"][0], r_b["drc_before_err_short_unconn"][0])
            self.assertLess(r_b["drc_after_err_short_unconn"][2], r_b["drc_before_err_short_unconn"][2])

            # Composable apply of Region A patch on top of Region B patched board!
            r_a = apply_patch(cand, patch_a, dry_run=False, verify_drc=True)
            self.assertTrue(r_a["passed"])
            self.assertFalse(r_a["rolled_back"])
            self.assertEqual(r_a["drc_after_err_short_unconn"][1], 0)
            self.assertLess(r_a["drc_after_err_short_unconn"][2], r_b["drc_after_err_short_unconn"][2])

    def test_06_schematic_erc_probe(self) -> None:
        r = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "halo_eda_exec.py"), "edit-sch", str(self.base_sch), "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        out = json.loads(r.stdout)
        self.assertEqual(out["erc_before"]["errors"], 22)
        self.assertFalse(out["changed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
