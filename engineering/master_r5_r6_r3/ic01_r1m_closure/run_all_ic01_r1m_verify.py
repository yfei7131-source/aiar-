#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-M-00 — Independent Top-Level Verification Runner
=================================================================
Usage:
  python run_all_ic01_r1m_verify.py             # Audit all generated JSONs, SPICE logs & governance invariants
  python run_all_ic01_r1m_verify.py --run-spice # Re-run M01, M02, M03 natively in ngspice-42 and rebuild M04/SIGNOFF
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-spice", action="store_true", help="Re-execute all M01/M02/M03 ngspice-42 suites from scratch")
    args = ap.parse_args()

    if args.run_spice:
        for script in [
            "run_m01_single_cell_power_ledger.py",
            "run_m02_ideal_diode_chatter_and_tpd.py",
            "run_m03_supervisor_tolerance_por_vpor.py",
            "generate_m04_and_signoff.py",
        ]:
            print(f">>> Running {script} ...")
            rc = subprocess.call([sys.executable, str(SCRIPTS / script)])
            if rc != 0:
                print(f"FAIL: {script} exited with {rc}")
                return rc

    required_jsons = [
        "PREFLIGHT_CHECK.json",
        "M01_SINGLE_CELL_POWER_CLOSURE.json",
        "M02_IDEAL_DIODE_CHATTER_AND_TPD_CLOSURE.json",
        "M03_SUPERVISOR_POR_VPOR_CLOSURE.json",
        "M04_CANDIDATE_EVALUATION_AND_IMPACT_REPORT.json",
        "R1M_DEFECT_CLOSURE_MATRIX.json",
        "SIGNOFF.json",
    ]
    for fn in required_jsons:
        p = ROOT / fn
        assert p.exists() and p.stat().st_size > 100, f"Missing or empty: {fn}"
        json.loads(p.read_text(encoding="utf-8"))

    m01 = json.loads((ROOT / "M01_SINGLE_CELL_POWER_CLOSURE.json").read_text(encoding="utf-8"))
    m02 = json.loads((ROOT / "M02_IDEAL_DIODE_CHATTER_AND_TPD_CLOSURE.json").read_text(encoding="utf-8"))
    m03 = json.loads((ROOT / "M03_SUPERVISOR_POR_VPOR_CLOSURE.json").read_text(encoding="utf-8"))
    sig = json.loads((ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))

    # Core technical & governance assertions
    assert m01["summary_findings"]["qa_200ms_reproduced_exact"] is True
    assert m01["summary_findings"]["candidate_m01_a2_tps62a01_wc83_100mw_500ms_pass"] is True
    assert m01["summary_findings"]["candidate_m01_a1_120mw_and_180mw_honest_fail"] is True
    assert m02["forward_chatter_and_loadstep"]["baseline_k03d_50d"]["dc_loads_real_caps"]["40mA"]["is_chattering"] is True
    assert m02["forward_chatter_and_loadstep"]["m02_b2_servo_tlv9061_max9140"]["dc_loads_real_caps"]["40mA"]["is_chattering"] is False
    assert m02["forward_chatter_and_loadstep"]["m02_b2_servo_tlv9061_max9140"]["dynamic_load_step"]["settled_chatter_free"] is True
    assert abs(m02["reverse_tb6_tpd_ramp_temp"]["tpd_sweep_tb6_24mV_us_tmax5ns"]["peaks_mA"]["m02b_tlv9061_lb50_t40_pk"]) < 10.0
    assert m03["t01_repro_and_m03_closure"]["ch2_m03_extreme_10mV_0p5pct_min_V"] > 3.0
    assert m03["t01_repro_and_m03_closure"]["por_m03_dual_hold_ms"] < 25.0
    assert m03["t01_repro_and_m03_closure"]["vpor_m03_async_after_0p5ms_max_V"] < 0.1
    assert sig["governance_status"] == "NOT FROZEN / NOT FOR FAB"
    assert sig["formal_routing_authorized"] is False
    assert sig["pr_merge_authorized"] is False
    assert sig["verdict"] == "CONDITIONAL"

    print("ALL IC01-R1-M-00 VERIFICATION ASSERTIONS PASSED (verdict=CONDITIONAL, NOT FROZEN / NOT FOR FAB)!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
