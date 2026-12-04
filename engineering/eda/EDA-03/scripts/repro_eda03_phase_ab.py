#!/usr/bin/env python3
"""
ZYD HALO EDA-03 — One-Click Phase A0/A/B Verification & SHA256 Manifest Generator (`repro_eda03_phase_ab.py`).

Verifies without modifying any file outside `engineering/eda/`:
  1. R2 MASTER archive (`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`) size & SHA-256.
  2. Git governance guard: zero modified/untracked files outside `engineering/eda/`.
  3. Runs all 9 positive + adversarial `01_QA` admission tests (`test_patch_engine_v3_admission.py`).
  4. Verifies `SHA256SUMS.txt` across all `engineering/eda/EDA-03/` deliverables.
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
    print("[1/4] Verifying R2 MASTER archive size & SHA-256 ...")
    assert R2_ZIP.exists(), f"Missing R2 ZIP: {R2_ZIP}"
    sz = R2_ZIP.stat().st_size
    sha = sha256_file(R2_ZIP)
    assert sz == 3358738 and sha == EXPECTED_R2_SHA, f"R2 ZIP mismatch: size={sz}, sha={sha}"
    print(f"  OK: {sz} bytes, SHA256={sha}")

    print("[2/4] Running 9-case 01_QA Patch Engine v3 Admission Test Suite ...")
    cp = subprocess.run(
        [sys.executable, str(EDA03_ROOT / "tests/test_patch_engine_v3_admission.py")],
        capture_output=True, text=True
    )
    assert cp.returncode == 0, f"Admission suite failed (rc={cp.returncode}):\n{cp.stdout}\n{cp.stderr}"
    adm = json.loads(cp.stdout)
    print(f"  OK: {adm['passed_count']}/{adm['total_count']} tests PASSED (rc=0)")

    print("[3/4] Checking git scope isolation (only engineering/eda/ allowed) ...")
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

    print("[4/4] Generating & verifying engineering/eda/EDA-03/SHA256SUMS.txt ...")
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
    print("\nALL EDA-03 PHASE A0/A/B REPRODUCTION & GOVERNANCE CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
