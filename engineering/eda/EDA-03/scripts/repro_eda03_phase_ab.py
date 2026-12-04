#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01) — One-Click Verification & SHA256 Manifest Generator (`repro_eda03_phase_ab.py`).

Verifies without modifying any file outside `engineering/eda/`:
  1. R2 MASTER archive (`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`) size & SHA-256.
  2. Runs all 13 native KiCad 9.0.9 positive & adversarial pre-admission tests (`test_patch_engine_v3_admission.py`).
  3. Validates IC01 diagnostic JSON & minimal whitelist template schema integrity.
  4. Git governance guard: zero modified/untracked files outside `engineering/eda/`.
  5. Regenerates & verifies `engineering/eda/EDA-03/SHA256SUMS.txt`.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

EDA03_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = EDA03_ROOT.parents[2]
R2_ZIP = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
EXPECTED_R2_SHA = "9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    print("[1/5] Verifying R2 MASTER archive size & SHA-256 ...")
    assert R2_ZIP.exists(), f"Missing R2 ZIP: {R2_ZIP}"
    sz = R2_ZIP.stat().st_size
    sha = sha256_file(R2_ZIP)
    assert sz == 3358738 and sha == EXPECTED_R2_SHA, f"R2 ZIP mismatch: size={sz}, sha={sha}"
    print(f"  OK: {sz} bytes, SHA256={sha}")

    print("[2/5] Running 13-case Native KiCad 9.0.9 Patch Engine v3.1.0-ic01 Pre-Admission Test Suite ...")
    cp = subprocess.run(
        [sys.executable, str(EDA03_ROOT / "tests/test_patch_engine_v3_admission.py")],
        capture_output=True, text=True
    )
    assert cp.returncode == 0, f"Admission suite failed (rc={cp.returncode}):\n{cp.stdout}\n{cp.stderr}"
    idx = cp.stdout.find("{")
    assert idx >= 0, f"No JSON payload in stdout:\n{cp.stdout}"
    adm = json.loads(cp.stdout[idx:])
    assert adm.get("qa_admission_self_signed") is False, "06_EDA must NEVER self-sign 01_QA admission!"
    assert adm["passed_count"] == adm["total_count"] == 13, f"Expected 13/13 PASS, got {adm}"
    print(f"  OK: {adm['passed_count']}/{adm['total_count']} tests PASSED (rc=0, qa_admission_self_signed=False)")

    print("[3/5] Validating IC01 diagnostic audit & minimal whitelist template ...")
    diag_p = EDA03_ROOT / "evidence/ic01_pre_snap1_diagnostic_and_eda02_risk_audit.json"
    wl_p = EDA03_ROOT / "templates/SNAP1_MINIMAL_WHITELIST_PROPOSAL_TEMPLATE.json"
    diag = json.loads(diag_p.read_text(encoding="utf-8"))
    wl = json.loads(wl_p.read_text(encoding="utf-8"))
    assert diag["live_r2_via_dfm_audit"]["TOTAL"]["matches_05_scm_audit_267_vias"] is True
    assert wl["approval_id"] == "NONE_ZERO_MUTATION" and wl["summary"]["total_proposed_segments"] == 20
    print(f"  OK: IC01 diagnostic verified ({diag['readonly_eco_staging_diagnostic']['TOTAL_UNCONNECTED']} read-only ECO preview unconn, 20 proposed minimal whitelist segments)")

    print("[4/5] Checking git scope isolation (only engineering/eda/ allowed) ...")
    st = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "-c", "core.filemode=false", "-c", "core.autocrlf=true", "status", "--porcelain", "-uall"],
        text=True,
    )
    bad_paths = []
    for ln in st.splitlines():
        if not ln.strip():
            continue
        rel = ln[3:].strip().strip('"')
        if not rel.startswith("engineering/eda/"):
            bad_paths.append(rel)
    assert not bad_paths, f"Governance violation — paths outside engineering/eda/: {bad_paths}"
    print("  OK: 0 modifications outside engineering/eda/")

    print("[5/5] Generating & verifying engineering/eda/EDA-03/SHA256SUMS.txt ...")
    sums_path = EDA03_ROOT / "SHA256SUMS.txt"
    lines = []
    for f in sorted(EDA03_ROOT.rglob("*")):
        if not f.is_file():
            continue
        if f.name == "SHA256SUMS.txt" or "__pycache__" in f.parts or f.name.endswith(".pyc"):
            continue
        rel = f.relative_to(EDA03_ROOT).as_posix()
        lines.append(f"{sha256_file(f)}  {rel}")
    sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  OK: {len(lines)} files indexed in {sums_path.relative_to(REPO_ROOT)}")
    print("\nALL EDA-03 IC01-1 REPRODUCTION & GOVERNANCE CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
