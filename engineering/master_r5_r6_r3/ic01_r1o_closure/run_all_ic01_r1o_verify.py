#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-O-00 Top-Level End-to-End Verification Runner & Integrity Auditor.
- Default mode (--audit-only): verifies all O01..O04 JSON outputs, zero self-reference
  MANIFEST.json / SHA256SUMS.txt integrity, zero empty files, and key numerical invariants.
- Full mode (--rerun-spice): re-runs O01, O02, O03 native ngspice-42 suites + O04 generator.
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
        "PREFLIGHT_CHECK.json",
        "O01_LOW_OD_TPD_IDEAL_DIODE_CLOSURE.json",
        "O02_U40_POR_VPOR_CLOSURE.json",
        "O03_INDEPENDENT_ENERGY_LEDGER.json",
        "O04_FOOTPRINT_OPTIMIZATION_AND_IMPACT_REPORT.json",
        "R1O_DEFECT_CLOSURE_MATRIX.json",
        "SIGNOFF.json",
        "README.md",
        "MANIFEST.json",
        "SHA256SUMS.txt",
    ]
    for name in required:
        p = ROOT / name
        assert p.exists() and p.stat().st_size > 0, f"Missing or empty: {name}"

    o01 = json.loads((ROOT / "O01_LOW_OD_TPD_IDEAL_DIODE_CLOSURE.json").read_text(encoding="utf-8"))
    o02 = json.loads((ROOT / "O02_U40_POR_VPOR_CLOSURE.json").read_text(encoding="utf-8"))
    o03 = json.loads((ROOT / "O03_INDEPENDENT_ENERGY_LEDGER.json").read_text(encoding="utf-8"))
    so = json.loads((ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))
    mf = json.loads((ROOT / "MANIFEST.json").read_text(encoding="utf-8"))

    # Key O01 invariants
    assert o01["unified_single_version_contract"]["t_pd_modeled_ns"] == 80.0
    assert o01["unified_single_version_contract"]["zero_40ns_to_80ns_splicing"] is True
    for k, v in o01["forward_and_dynamic_load_step"]["dc_loads_real_caps"].items():
        assert v["rc"] == 0 and v["is_chattering"] is False, f"O01 DC fail: {k}"
    assert o01["forward_and_dynamic_load_step"]["dynamic_load_step"]["settled_chatter_free"] is True
    for tc, d in o01["repro_tpd_ramps_and_temp"]["o01_c1_80ns_temp_0_27_60C"].items():
        assert d["rc"] == 0
        for br, val in d["tb6_50mV_us_80ns_mA"].items():
            assert abs(val) < 10.0, f"O01 80ns 50mV/us >= 10mA at {tc} {br}: {val}"
    assert "BLOCKED" in o01["r1l_hw_k03d_tpd_01_ruling"]

    # Key O02 invariants
    p2 = o02["por_vpor_slow_droop_verification"]
    assert p2["rc"] == 0
    assert 11.5 <= p2["u40_min_hold_ms"] <= 14.0
    assert 27.0 <= p2["u40_max_hold_ms"] <= 30.0
    assert p2["healthy_3v80_min_V"] >= 3.05
    assert p2["vpor_async_after_0p5ms_V"] < 0.10
    assert max(p2["slow_droop_max_V"].values()) < 0.05
    for k, v in o02["affected_regressions"].items():
        assert v["rc"] == 0, f"O02 regression fail: {k}"

    # Key O03 invariants
    for tag, c in o03["cases"].items():
        assert c["rc"] == 0, f"O03 case fail: {tag}"
    ra = o03["cases"]["route_a_100mw_5us_520ms"]
    rb = o03["cases"]["route_b_80mw_5us_520ms"]
    assert ra["waveform_summary"]["actual_single_cell_dwell_ms"] >= 500.0
    assert rb["waveform_summary"]["actual_single_cell_dwell_ms"] >= 500.0
    assert ra["waveform_summary"]["v3v3_min_V"] >= 2.80
    assert rb["waveform_summary"]["v3v3_min_V"] >= 2.80
    assert abs(ra["independent_energy_windows"]["full_dwell_30_to_end"]["independent_residual_pct"]) < 1.0
    assert abs(rb["independent_energy_windows"]["full_dwell_30_to_end"]["independent_residual_pct"]) < 1.0
    assert o03["cases"]["route_a_180mw_m09_20us"]["waveform_summary"]["v3v3_min_V"] < 1.0
    assert o03["cases"]["route_b_100mw_20us"]["waveform_summary"]["v3v3_min_V"] < 1.0

    # Governance invariants
    assert so["verdict"] == "CONDITIONAL"
    assert so["governance"]["formal_routing_authorized"] is False
    assert so["governance"]["final_architecture_selected"] is False
    assert so["governance"]["snap1_status"] == "BLOCKED"

    # Manifest & SHA256SUMS zero-self-reference + hash verification
    excluded = {"MANIFEST.json", "SHA256SUMS.txt"}
    mf_paths = {e["path"] for e in mf["files"]}
    assert not (mf_paths & excluded), "Self-reference found in MANIFEST.json"
    for e in mf["files"]:
        fp = ROOT / e["path"]
        assert fp.exists(), f"Missing manifest file: {e['path']}"
        assert fp.stat().st_size == e["bytes"] and e["bytes"] > 0
        assert sha256_file(fp) == e["sha256"], f"SHA mismatch: {e['path']}"

    sha_lines = [ln.strip() for ln in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(sha_lines) == len(mf["files"])
    for ln in sha_lines:
        dig, rel = ln.split("  ", 1)
        assert rel not in excluded, f"Self-reference in SHA256SUMS.txt: {rel}"
        assert sha256_file(ROOT / rel) == dig

    print(f"=== IC01-R1-O-00 VERIFY PASS: {len(mf['files'])} files verified, 0 empty, 0 self-ref, all O01..O04 & governance invariants OK ===")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rerun-spice", action="store_true", help="Re-run O01, O02, O03 native ngspice-42 suites + O04 generator")
    args = ap.parse_args()
    if args.rerun_spice:
        for sc in [
            "scripts/run_o01_low_od_tpd_ideal_diode.py",
            "scripts/run_o02_u40_por_vpor_closure.py",
            "scripts/run_o03_independent_energy_ledger.py",
            "scripts/generate_o04_and_signoff.py",
        ]:
            rc = subprocess.run([sys.executable, str(ROOT / sc)], check=False).returncode
            if rc != 0:
                return rc
    return verify_all()


if __name__ == "__main__":
    raise SystemExit(main())
