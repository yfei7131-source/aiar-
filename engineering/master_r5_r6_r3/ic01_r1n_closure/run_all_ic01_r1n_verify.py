#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-N-00 — Independent Top-Level Verification Runner
=================================================================
Usage:
  python run_all_ic01_r1n_verify.py             # Verify all JSONs, internal MANIFEST/SHA256SUMS & assertions
  python run_all_ic01_r1n_verify.py --run-spice # Re-run N02, N03, N01 natively in ngspice-42 and rebuild N04/SIGNOFF
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-spice", action="store_true", help="Re-execute N02, N03, N01 natively in ngspice-42")
    args = ap.parse_args()

    if args.run_spice:
        for s in [
            "run_n02_low_iq_ideal_diode.py",
            "run_n03_slow_droop_por_vpor.py",
            "run_n01_integrated_power_ledger.py",
            "generate_n04_and_signoff.py",
        ]:
            print(f">>> Running {s} ...")
            rc = subprocess.call([sys.executable, str(SCRIPTS / s)])
            if rc != 0:
                return rc

    n01 = json.loads((ROOT / "N01_INTEGRATED_POWER_LEDGER.json").read_text(encoding="utf-8"))
    n02 = json.loads((ROOT / "N02_LOW_IQ_IDEAL_DIODE_CLOSURE.json").read_text(encoding="utf-8"))
    n03 = json.loads((ROOT / "N03_SLOW_DROOP_POR_VPOR_CLOSURE.json").read_text(encoding="utf-8"))
    sig = json.loads((ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))
    man = json.loads((ROOT / "MANIFEST.json").read_text(encoding="utf-8"))

    # 1) Technical assertions
    assert n01["simulation_timing_contract"]["actual_single_cell_dwell_ms"] >= 500.0
    assert n01["summary_findings"]["route_a_100mw_n02c1_n03_520ms_pass"] is True
    assert n01["summary_findings"]["route_a_100mw_fine5us_full520ms_pass"] is True
    assert n01["summary_findings"]["route_b_80mw_n02c1_n03_520ms_pass"] is True
    assert n01["summary_findings"]["route_b_80mw_fine5us_full520ms_pass"] is True
    assert n01["summary_findings"]["all_120mw_and_180mw_honest_fail"] is True
    assert n02["forward_and_dynamic_load_step"]["n02_c1_unified_189k_80ns"]["dc_loads_real_caps"]["40mA"]["is_chattering"] is False
    assert n02["forward_and_dynamic_load_step"]["n02_c1_unified_189k_80ns"]["dynamic_load_step"]["settled_chatter_free"] is True
    assert abs(n02["reverse_tpd_ramp_temp_and_iq"]["tpd_sweep_24mV_us_tmax5ns"]["peaks_mA"]["n02c1_t80_pk"]) < 10.0
    assert abs(n02["reverse_tpd_ramp_temp_and_iq"]["ramp_rate_sweep_2_to_50_mV_us"]["r50p0"]["peaks_mA"]["n02c1_40n_pk"]) < 10.0
    sd = n03["slow_droop_repro_and_closure"]["meas"]
    for k in ["n03_10u_max", "n03_100u_max", "n03_1m_max", "n03_5m_max", "n03_50m_max", "n03_dc_max"]:
        assert sd[k] < 0.05, f"Slow droop failed {k}={sd[k]}"
    assert n03["t01_and_full_regressions"]["t01_healthy_por_vpor"]["healthy_3v80_ext_min_V"] > 3.0

    # 2) Governance assertions
    assert sig["governance_status"] == "NOT FROZEN / NOT FOR FAB"
    assert sig["formal_routing_authorized"] is False
    assert sig["final_architecture_selected"] is False
    assert sig["pr_merge_authorized"] is False
    assert sig["verdict"] == "CONDITIONAL"

    # 3) Internal MANIFEST & SHA256SUMS zero-self-reference verification
    sha_lines = [ln.strip() for ln in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(man["files"]) == len(sha_lines)
    for e, ln in zip(man["files"], sha_lines):
        assert e["path"] not in ("MANIFEST.json", "SHA256SUMS.txt")
        h_line, p_line = ln.split("  ", 1)
        assert p_line == e["path"] and h_line == e["sha256"]
        actual = hashlib.sha256((ROOT / e["path"]).read_bytes()).hexdigest()
        assert actual == e["sha256"], f"SHA mismatch on {e['path']}"

    print(f"ALL IC01-R1-N-00 VERIFICATION ASSERTIONS & {len(sha_lines)} INTERNAL SHA256 CHECKS PASSED (verdict=CONDITIONAL)!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
