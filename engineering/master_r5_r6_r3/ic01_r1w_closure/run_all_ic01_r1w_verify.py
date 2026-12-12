#!/usr/bin/env python3
"""
IC01-R1-W-00 | Standalone Zero-Dependency Delivery & Evidence Verifier.
Verifies:
  1. Hygiene (0 empty files, 0 __pycache__/.pyc, 0 nested ZIPs).
  2. MANIFEST.json self-exclusion & 100% file-set + SHA-256 recomputation match.
  3. SHA256SUMS.txt self-exclusion & 100% file-set + SHA-256 recomputation match.
  4. Core JSON integrity: W0 (15/15 ngspice-42 rc=0), W1 (100% ngspice-42 rc=0,
     all 520ms energy residuals <0.5%), W2 (HW-01/02/03 100% PASS), FIXED_INPUT_INDEX (24/24 Blobs).
  5. Live standalone boundary check on R1U-GPT-HW-01 validator (10**400, 10**5000, span-overflow, legal -1e9).
  6. Governance & standing invariants (NOT FROZEN / NOT FOR FAB, SNAP-1 BLOCKED,
     formal PCB unmodified, model != physical, real failures retained).
"""

import sys
sys.dont_write_bytecode = True

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    checks = []

    # 1. Hygiene
    all_files = sorted(p for p in ROOT.rglob("*") if p.is_file())
    empty = [p.relative_to(ROOT).as_posix() for p in all_files if p.stat().st_size == 0]
    pyc = [p.relative_to(ROOT).as_posix() for p in all_files if p.suffix == ".pyc" or "__pycache__" in p.parts]
    zips = [p.relative_to(ROOT).as_posix() for p in all_files if p.suffix.lower() == ".zip"]
    assert not empty, f"Empty files found: {empty}"
    assert not pyc, f"Bytecode files found: {pyc}"
    assert not zips, f"Nested ZIP files found: {zips}"
    checks.append(f"HYGIENE_PASS ({len(all_files)} files, 0 empty, 0 bytecode, 0 nested zips)")

    # 2. MANIFEST.json
    manifest = json.loads((ROOT / "MANIFEST.json").read_text(encoding="utf-8"))
    man_map = {e["path"]: (e["bytes"], e["sha256"]) for e in manifest["files"]}
    assert "MANIFEST.json" not in man_map and "SHA256SUMS.txt" not in man_map
    disk_for_man = {p.relative_to(ROOT).as_posix(): p for p in all_files if p.relative_to(ROOT).as_posix() not in {"MANIFEST.json", "SHA256SUMS.txt"}}
    assert set(man_map.keys()) == set(disk_for_man.keys()), f"Manifest mismatch: {set(man_map)^set(disk_for_man)}"
    for rel, p in disk_for_man.items():
        eb, es = man_map[rel]
        assert p.stat().st_size == eb and sha256_file(p) == es, f"Manifest hash/size mismatch on {rel}"
    checks.append(f"MANIFEST_PASS ({len(man_map)}/{len(man_map)} verified)")

    # 3. SHA256SUMS.txt
    sum_lines = [ln.strip() for ln in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    sum_map = {}
    for ln in sum_lines:
        h, rel = ln.split("  ", 1)
        sum_map[rel] = h
    assert "SHA256SUMS.txt" not in sum_map and "MANIFEST.json" in sum_map
    disk_for_sum = {p.relative_to(ROOT).as_posix(): p for p in all_files if p.relative_to(ROOT).as_posix() != "SHA256SUMS.txt"}
    assert set(sum_map.keys()) == set(disk_for_sum.keys()), f"SHA256SUMS mismatch: {set(sum_map)^set(disk_for_sum)}"
    for rel, p in disk_for_sum.items():
        assert sha256_file(p) == sum_map[rel], f"SHA256SUMS hash mismatch on {rel}"
    checks.append(f"SHA256SUMS_PASS ({len(sum_map)}/{len(sum_map)} verified)")

    # 4. Core W0, W1, W2 JSON & evidence integrity
    w0 = json.loads((ROOT / "W0_BOUNCE_ROOT_CAUSE.json").read_text(encoding="utf-8"))
    w1 = json.loads((ROOT / "W1_POWER_SAFETY_AND_COMPLEXITY_MATRIX.json").read_text(encoding="utf-8"))
    w2 = json.loads((ROOT / "W2_AFFECTED_REGRESSION.json").read_text(encoding="utf-8"))
    fidx = json.loads((ROOT / "FIXED_INPUT_INDEX.json").read_text(encoding="utf-8"))
    signoff = json.loads((ROOT / "SIGNOFF.json").read_text(encoding="utf-8"))

    assert w0["all_rc_zero"] is True and len(w0["command_logs"]) == 15
    assert w1["all_rc_zero"] is True and len(w1["command_logs"]) >= 45
    assert all(
        v["energy_520ms"]["energy_closure_lt_0p5pct_pass"]
        for v in w1["part_c_dual_small_hw_coordination_and_520ms_energy"].values()
        if "energy_520ms" in v
    )
    assert w2["overall_w2_regression_pass"] is True
    assert fidx["preflight_verified"]["all_24_pinned_blobs_verified"] is True
    checks.append(f"CORE_JSON_EVIDENCE_PASS (W0={len(w0['command_logs'])}/{len(w0['command_logs'])}, W1={len(w1['command_logs'])}/{len(w1['command_logs'])}, W2=PASS, Blobs=24/24)")

    # 5. Live boundary smoke check on standalone W2 validator
    sys.path.insert(0, str(ROOT / "scripts"))
    import run_w2_affected_regression as w2mod
    ok1, e1 = w2mod.validate_geometry_inputs_r1w((0, 0, 10**400, 10), [], [("X", 1, 1)], 0.0, 10.0)
    assert (not ok1) and e1["error_code"] == "NUMERIC_OVERFLOW_INT_TOO_LARGE_FOR_FLOAT"
    ok2, e2 = w2mod.validate_geometry_inputs_r1w((-1e308, 0, 1e308, 1), [], [("X", 1, 1)], 0.0, 10.0)
    assert (not ok2) and e2["error_code"] == "NUMERIC_SPAN_OVERFLOW_NON_FINITE"
    ok3, e3 = w2mod.validate_geometry_inputs_r1w((0, 0, 1, 1), [], [("X", 1, 10**5000)], 0.0, 10.0)
    assert (not ok3) and e3["error_code"] == "NUMERIC_OVERFLOW_INT_TOO_LARGE_FOR_FLOAT"
    ok4, _ = w2mod.validate_geometry_inputs_r1w((0, 0, 1, 1), [(-10**9, 0, 0.05, 1)], [("X", 0.95, 1.0)], 0.0, 10.0)
    assert ok4 is True
    checks.append("LIVE_W2_BOUNDARY_VALIDATOR_PASS (10**400, 10**5000, span-overflow, legal -1e9)")

    # 6. Governance invariants
    ga = signoff["governance_assertions"]
    assert ga["not_frozen_not_for_fab"] is True
    assert ga["snap1_blocked"] is True
    assert ga["final_not_generated"] is True
    assert ga["formal_pcb_1db37ef3_unmodified"] is True
    assert ga["model_pass_equated_to_physical_pass"] is False
    assert ga["typ_equated_to_max"] is False
    assert ga["global_optimum_claimed"] is False
    assert ga["real_failures_honestly_reported_without_relaxing_gates"] is True
    checks.append("GOVERNANCE_INVARIANTS_PASS")

    for c in checks:
        print(f"  [OK] {c}")
    print(f"[IC01-R1-W-00 VERIFY] ALL {len(checks)}/{len(checks)} CHECKS PASSED (rc=0).")


if __name__ == "__main__":
    main()
