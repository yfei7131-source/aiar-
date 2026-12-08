#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-P-00 Top-Level End-to-End Verification Runner & Integrity Auditor.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_all() -> int:
    required = [
        "FIXED_INPUT_INDEX.json",
        "P01_HIGH_INTEGRATION_ENVELOPE_AND_DELTA.json",
        "P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json",
        "P03_U40_POR_VPOR_SAFETY_REGRESSIONS.json",
        "P04_ENERGY_CONVERGENCE_AND_COLLAPSE_LEDGER.json",
        "P01_P04_SAME_VERSION_INTEGRATED_MATRIX.json",
        "R1P_GATE_AND_DEFECT_MATRIX.json",
        "NATIVE_COMMAND_EXECUTION_LOG.json",
        "SIGNOFF.json",
        "README.md",
        "MANIFEST.json",
        "SHA256SUMS.txt",
    ]
    for name in required:
        p = ROOT / name
        assert p.exists() and p.stat().st_size > 0, f"Missing or empty: {name}"

    fii = json.loads((ROOT / "FIXED_INPUT_INDEX.json").read_text(encoding="utf-8"))
    p02 = json.loads((ROOT / "P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json").read_text(encoding="utf-8"))
    p03 = json.loads((ROOT / "P03_U40_POR_VPOR_SAFETY_REGRESSIONS.json").read_text(encoding="utf-8"))
    p04 = json.loads((ROOT / "P04_ENERGY_CONVERGENCE_AND_COLLAPSE_LEDGER.json").read_text(encoding="utf-8"))
    so = json.loads((ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "MANIFEST.json").read_text(encoding="utf-8"))

    assert fii["all_10_blobs_matched"] is True

    # P02 invariants
    assert p02["unified_single_version_contract"]["t_pd_modeled_ns"] == 80.0
    assert p02["unified_single_version_contract"]["zero_40ns_to_80ns_splicing"] is True
    for k, v in p02["forward_and_dynamic_load_step"]["dc_loads_real_caps"].items():
        assert v["rc"] == 0 and v["is_chattering"] is False, f"P02 DC fail: {k}"
    assert p02["forward_and_dynamic_load_step"]["dynamic_load_step"]["settled_chatter_free"] is True
    for tc, d in p02["repro_tpd_temp_dual_and_iq"]["p02_c2_80ns_temp_0_27_60C"].items():
        assert d["rc"] == 0
        for br, val in d["tb6_50mV_us_80ns_mA"].items():
            assert abs(val) < 10.0, f"P02 80ns 50mV/us >= 10mA at {tc} {br}: {val}"
    assert "BLOCKED" in p02["r1l_hw_k03d_tpd_01_and_r1o_gpt_hw_01_ruling"]

    # P03 invariants
    v3 = p03["por_vpor_det_slow_verification"]
    assert v3["rc"] == 0
    assert v3["det_fast_shed_regression"]["pass_lt_6us"] is True
    assert max(v3["slow_droop_max_V"].values()) < 0.05
    for k, v in p03["affected_regressions"].items():
        assert v["rc"] == 0, f"P03 regression fail: {k}"

    # P04 invariants
    assert p04["r1o_276uJ_root_cause_proof"]["rc"] == 0
    for tag, c in p04["cases"].items():
        assert c["rc"] == 0, f"P04 case fail: {tag}"
    ra5 = p04["cases"]["route_a_100mw_5us_520ms"]
    ra2 = p04["cases"]["diag_route_a_100mw_2us"]
    rb5 = p04["cases"]["route_b_80mw_5us_520ms"]
    rb2 = p04["cases"]["diag_route_b_80mw_2us"]
    assert ra5["waveform_summary"]["actual_single_cell_dwell_ms"] >= 500.0
    assert rb5["waveform_summary"]["actual_single_cell_dwell_ms"] >= 500.0
    assert ra5["waveform_summary"]["v3v3_min_V"] >= 2.80
    assert ra2["waveform_summary"]["v3v3_min_V"] >= 2.80
    assert rb5["waveform_summary"]["v3v3_min_V"] >= 2.80
    assert abs(ra5["independent_energy_windows"]["full_dwell_30_to_end"]["independent_residual_pct"]) < 0.05
    assert abs(ra2["independent_energy_windows"]["full_dwell_30_to_end"]["independent_residual_pct"]) < 0.05
    assert abs(rb5["independent_energy_windows"]["full_dwell_30_to_end"]["independent_residual_pct"]) < 0.05
    assert abs(rb2["independent_energy_windows"]["full_dwell_30_to_end"]["independent_residual_pct"]) < 0.05
    assert p04["cases"]["phys_route_a_180mw_m09"]["waveform_summary"]["v3v3_min_V"] < 1.5
    assert p04["cases"]["phys_route_b_100mw_20us"]["waveform_summary"]["v3v3_min_V"] < 1.5
    assert p04["cases"]["hist_r1o_route_a_180mw"]["waveform_summary"]["v3v3_min_V"] < 0.0

    # Governance invariants
    assert so["verdict"] == "CONDITIONAL"
    assert so["governance"]["formal_routing_authorized"] is False
    assert so["governance"]["final_architecture_selected"] is False
    assert so["governance"]["d08_b_frozen"] is False
    assert so["governance"]["fw_35ms_interface_frozen"] is False
    assert so["governance"]["snap1_status"] == "BLOCKED"

    # Zero self-reference MANIFEST + SHA256SUMS verification
    excluded = {"MANIFEST.json", "SHA256SUMS.txt"}
    mf_paths = {e["path"] for e in mf["files"]}
    assert not (mf_paths & excluded), "Self-reference in MANIFEST.json"
    for e in mf["files"]:
        fp = ROOT / e["path"]
        assert fp.exists() and fp.stat().st_size == e["bytes"] and e["bytes"] > 0
        assert sha256_file(fp) == e["sha256"], f"SHA mismatch: {e['path']}"
    sha_lines = [ln.strip() for ln in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(sha_lines) == len(mf["files"])
    for ln in sha_lines:
        dig, rel = ln.split("  ", 1)
        assert rel not in excluded
        assert sha256_file(ROOT / rel) == dig

    print(f"=== IC01-R1-P-00 VERIFY PASS: {len(mf['files'])} files verified, 0 empty, 0 self-ref, all P01..P04 & governance invariants OK ===")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rerun-spice", action="store_true")
    args = ap.parse_args()
    if args.rerun_spice:
        for sc in [
            "scripts/run_p02_low_od_tpd_iq_closure.py",
            "scripts/run_p03_u40_por_vpor_regressions.py",
            "scripts/run_p04_energy_convergence_and_collapse.py",
            "scripts/generate_p01_and_signoff.py",
        ]:
            rc = subprocess.run([sys.executable, str(ROOT / sc)], check=False).returncode
            if rc != 0:
                return rc
    return verify_all()


if __name__ == "__main__":
    raise SystemExit(main())
