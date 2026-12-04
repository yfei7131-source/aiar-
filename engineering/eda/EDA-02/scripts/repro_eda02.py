#!/usr/bin/env python3
"""
ZYD HALO EDA-02 — One-Click Verification & Reproduction Entrypoint.

Reproduces without modifying `research/INT-02/CR01-R5-R6-R2/` or `baseline_locked/`:
  1. Verifies SHA-256 checksums of `baseline_locked/` (PCB1 & arbitrated PCB2).
  2. Re-applies the delivered verified incremental patches (`patches/*_halo_v2_incremental_patch.json`)
     onto temporary copies of `baseline_locked/` and verifies 0 DRC errors, 0 shorts,
     0 locked-copper mutations, and exact unconnected drop (PCB1 116->63, PCB2 72->44, total 188->107).
  3. Runs T03 `eda02_harness.py` (forced ZONE_FILLER refill + KiCad 9.0.9 DRC + QA-01 + Gerber/IPC-D-356).
  4. Re-computes Phase A 6-scenario metrics & T04 100-point scores (`EDA_BENCHMARK.csv`).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

BASE = pathlib.Path(__file__).resolve().parent.parent
LOCKED = BASE / "baseline_locked"
PATCHES = BASE / "patches"
SCRIPTS = BASE / "scripts"
sys.path.insert(0, str(SCRIPTS))


def verify_baseline_sha256() -> None:
    print("[1/4] Verifying baseline_locked/SHA256SUMS.txt ...")
    sums = (LOCKED / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    checked = 0
    for line in sums:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        expected, rel = line.split(None, 1)
        rel = rel.lstrip("*")
        fp = LOCKED / rel
        assert fp.exists(), f"Missing locked baseline file: {fp}"
        actual = hashlib.sha256(fp.read_bytes()).hexdigest()
        assert actual == expected, f"SHA256 mismatch for {rel}: {actual} != {expected}"
        checked += 1
    print(f"  OK: {checked} baseline files verified byte-identical.")


def verify_patch_repro() -> None:
    print("[2/4] Reproducing PCB1 & PCB2 HALO v2 incremental patches onto fresh baseline copies ...")
    import apply_halo_v2_patch as ap2

    totals = {"base": 0, "after": 0, "errs": 0, "lock_mut": 0}
    for bkey, stem, exp_rem in [
        ("PCB1", "PCB1_Right_Main_r6r2", 63),
        ("PCB2", "PCB2_Left_Sub_30mm_r6r2", 44),
    ]:
        pp = PATCHES / f"{stem}_halo_v2_incremental_patch.json"
        with tempfile.TemporaryDirectory(prefix=f"repro_{bkey}_") as td:
            tdp = pathlib.Path(td)
            for ext in (".kicad_pcb", ".kicad_pro", ".kicad_dru", ".kicad_sch"):
                src = LOCKED / f"{stem}{ext}"
                if src.exists():
                    shutil.copy2(src, tdp / f"{stem}{ext}")
            out_p = tdp / f"{stem}_repro.kicad_pcb"
            rep = ap2.apply_patch_v2(tdp / f"{stem}.kicad_pcb", pp, out_p)
            assert rep["passed"] and not rep["rolled_back"], f"{bkey} patch failed: {rep}"
            assert rep["drc_after_err_short_warn_unconn"][0] == 0, f"{bkey} DRC errors != 0"
            assert rep["drc_after_err_short_warn_unconn"][3] == exp_rem, f"{bkey} unconn != {exp_rem}"
            # Run full T03 harness (zone refill + DRC + locked-copper + QA-01 + Gerber/IPC-D-356)
            audit_dir = tdp / "t03"
            subprocess.run(
                [sys.executable, str(SCRIPTS / "eda02_harness.py"), "--base", str(LOCKED / f"{stem}.kicad_pcb"), "--cand", str(out_p), "--out-dir", str(audit_dir)],
                check=True, capture_output=True
            )
            t03 = json.loads((audit_dir / "t03_audit_report.json").read_text(encoding="utf-8"))
            assert t03["locked_copper_audit"]["locked_copper_mutated_count"] == 0
            assert t03["qa01_diff"]["overall_status"] == "PASS"
            assert t03["physical_fab_audit"]["status"] == "PASS"
            totals["base"] += t03["drc_base"]["unconnected"]
            totals["after"] += t03["drc_cand"]["unconnected"]
            totals["errs"] += t03["drc_cand"]["errors"]
            totals["lock_mut"] += t03["locked_copper_audit"]["locked_copper_mutated_count"]
            print(f"  OK {bkey}: unconn {t03['drc_base']['unconnected']}->{t03['drc_cand']['unconnected']}, DRC errs=0, lock_mut=0, QA-01=PASS, FAB=PASS")
    print(f"  TOTAL REPRODUCED: {totals['base']}->{totals['after']} (-{totals['base']-totals['after']}), DRC errs={totals['errs']}, lock_mut={totals['lock_mut']}")


def verify_scoring() -> None:
    print("[3/4] Re-evaluating T02 Phase A 6-scenario metrics ...")
    subprocess.run([sys.executable, str(SCRIPTS / "eval_phase_a_scenarios.py")], check=True)
    print("[4/4] Re-computing T04 automated 100-point benchmark (EDA_BENCHMARK.csv) ...")
    subprocess.run([sys.executable, str(SCRIPTS / "build_t04_benchmark.py")], check=True)


if __name__ == "__main__":
    verify_baseline_sha256()
    verify_patch_repro()
    verify_scoring()
    print("\nALL EDA-02 REPRODUCTION CHECKS PASSED.")
