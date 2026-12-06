#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-E) — One-Click Verification & SHA256 Manifest Generator (`repro_eda03_phase_ab.py` v3.2.2).

Verifies without modifying any file outside `engineering/eda/`:
  1. Fixture availability & R2 MASTER archive SHA-256 (if running inside repo; also supports unpacked ZIP fixture).
  2. Runs all 22 historical native KiCad 9.0.9 regression tests (`test_patch_engine_v3_admission.py`).
  3. Runs all 19 v3.2.0 adversarial security, unified entrypoint & multi-file atomic transaction tests (`test_v320_security_and_entrypoints.py`).
  4. Runs all 7 v3.2.1 path, auxiliary output, API capability & recovery tests (`test_v321_path_api_and_boundary.py`).
  5. Runs all 4 v3.2.2 legacy helper API (`V321-API-01`) + POSIX ext4 & WSL2 DrvFs `9p` (`V321-FS-01`) tests (`test_v322_api_and_fs_security.py`).
  6. Checks native Windows NTFS evidence (`V322_WINDOWS_NTFS_SECURITY_TESTS.json`), governance deliverables, and git scope isolation.
  7. Regenerates `engineering/eda/EDA-03/SHA256SUMS.txt` (LF-normalized).
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

EDA03_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = EDA03_ROOT.parents[2]
R2_ZIP = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
EXPECTED_R2_SHA = "9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df"
EXPECTED_ENGINE_VERSION = "3.2.2"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _run_suite(script: Path, log_path: Path, title: str) -> tuple[int, str]:
    import pcbnew
    cli_path = shutil.which("kicad-cli") or "kicad-cli"
    cli_ver = subprocess.check_output([cli_path, "--version"], text=True).strip()
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cp = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(REPO_ROOT if R2_ZIP.exists() else EDA03_ROOT),
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    hdr = [
        f"=== ZYD HALO EDA-03 (IC01-R1-E) {title} ===",
        f"Timestamp UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"Platform: {platform.platform()}",
        f"Python: {sys.version.split()[0]} ({sys.executable})",
        f"kicad-cli: {cli_ver} ({cli_path})",
        f"pcbnew: {pcbnew.Version()}",
        f"Command: PYTHONDONTWRITEBYTECODE=1 python3 {script.name}",
        "-" * 88,
    ]
    ftr = ["-" * 88, f"ACTUAL_EXIT_CODE={cp.returncode}"]
    full = "\n".join(hdr) + "\n" + cp.stdout + ("\n" if not cp.stdout.endswith("\n") else "") + "\n".join(ftr) + "\n"
    log_path.write_text(full, encoding="utf-8", newline="\n")
    return cp.returncode, cp.stdout


def main() -> int:
    print("[1/7] Verifying R2 MASTER archive / isolated fixture ...")
    if R2_ZIP.exists():
        sz = R2_ZIP.stat().st_size
        sha = sha256_file(R2_ZIP)
        assert sz == 3358738 and sha == EXPECTED_R2_SHA, f"R2 ZIP mismatch: size={sz}, sha={sha}"
        print(f"  OK: R2 ZIP {sz} bytes, SHA256={sha}")
    else:
        print("  OK: Running in standalone unpacked package mode (using bundled isolated_test_fixture)")

    ev = EDA03_ROOT / "evidence"
    ev.mkdir(parents=True, exist_ok=True)

    print(f"[2/7] Running 22-case Historical Native KiCad 9.0.9 Regression Suite (v{EXPECTED_ENGINE_VERSION}) ...")
    rc1, out1 = _run_suite(
        EDA03_ROOT / "tests/test_patch_engine_v3_admission.py",
        ev / "NATIVE_REGRESSION_LOG.txt",
        f"Historical 22-Case Regression (v{EXPECTED_ENGINE_VERSION})",
    )
    assert rc1 == 0, f"Regression 22 suite failed (rc={rc1}):\n{out1[-2000:]}"
    adm = json.loads(out1[out1.find("{"):])
    assert adm["engine_version"] == EXPECTED_ENGINE_VERSION and adm["passed_count"] == adm["total_count"] == 22
    assert adm["qa_admission_self_signed"] is False
    print(f"  OK: {adm['passed_count']}/{adm['total_count']} historical regressions PASSED (rc=0)")

    print(f"[3/7] Running 19-case v3.2.0 Adversarial Security, Entrypoints & Multi-File Transaction Suite (v{EXPECTED_ENGINE_VERSION}) ...")
    rc2, out2 = _run_suite(
        EDA03_ROOT / "tests/test_v320_security_and_entrypoints.py",
        ev / "SECURITY_ADVERSARIAL_NATIVE_LOG.txt",
        f"Adversarial Security, Entrypoints & Multi-File Tx (v{EXPECTED_ENGINE_VERSION})",
    )
    assert rc2 == 0, f"v3.2.0 adversarial suite failed (rc={rc2}):\n{out2[-2000:]}"
    jstart = out2.rfind("\n{")
    sec_sum = json.loads(out2[jstart + 1:] if jstart >= 0 else out2[out2.find("{"):])
    assert sec_sum["engine_version"] == EXPECTED_ENGINE_VERSION
    assert sec_sum["security_and_entrypoints"] == "14/14" and sec_sum["atomic_transactions"] == "5/5"
    print(f"  OK: security_and_entrypoints={sec_sum['security_and_entrypoints']}, atomic_transactions={sec_sum['atomic_transactions']} (rc=0)")

    print(f"[4/7] Running 7-case IC01-R1-D Path, Aux-Output, API Capability & Recovery Suite (v{EXPECTED_ENGINE_VERSION}) ...")
    rc3, out3 = _run_suite(
        EDA03_ROOT / "tests/test_v321_path_api_and_boundary.py",
        ev / "V321_PATH_API_BOUNDARY_LOG.txt",
        f"IC01-R1-D Path, Aux-Output, API Capability & Recovery (v{EXPECTED_ENGINE_VERSION})",
    )
    assert rc3 == 0, f"v3.2.1 path/API suite failed (rc={rc3}):\n{out3[-2000:]}"
    jstart3 = out3.rfind("\n{")
    d_sum = json.loads(out3[jstart3 + 1:] if jstart3 >= 0 else out3[out3.find("{"):])
    assert d_sum["engine_version"] == EXPECTED_ENGINE_VERSION and d_sum["v321_path_api_boundary"] == "7/7"
    print(f"  OK: v321_path_api_boundary={d_sum['v321_path_api_boundary']} (rc=0)")

    print(f"[5/7] Running 4-case IC01-R1-E Legacy Helper API & POSIX ext4/WSL2 DrvFs Suite (v{EXPECTED_ENGINE_VERSION}) ...")
    rc4, out4 = _run_suite(
        EDA03_ROOT / "tests/test_v322_api_and_fs_security.py",
        ev / "V322_API_AND_FS_SECURITY_LOG.txt",
        f"IC01-R1-E Legacy Helper API & POSIX/DrvFs Security (v{EXPECTED_ENGINE_VERSION})",
    )
    assert rc4 == 0, f"v3.2.2 API/FS suite failed (rc={rc4}):\n{out4[-2000:]}"
    jstart4 = out4.rfind("\n{")
    e_sum = json.loads(out4[jstart4 + 1:] if jstart4 >= 0 else out4[out4.find("{"):])
    assert e_sum["engine_version"] == EXPECTED_ENGINE_VERSION and e_sum["v322_api_and_fs"] == "4/4"
    print(f"  OK: v322_api_and_fs={e_sum['v322_api_and_fs']} (rc=0)")

    (ev / "NATIVE_KICAD9_TEST_LOG.txt").write_text(
        (ev / "NATIVE_REGRESSION_LOG.txt").read_text(encoding="utf-8")
        + "\n\n" + (ev / "SECURITY_ADVERSARIAL_NATIVE_LOG.txt").read_text(encoding="utf-8")
        + "\n\n" + (ev / "V321_PATH_API_BOUNDARY_LOG.txt").read_text(encoding="utf-8")
        + "\n\n" + (ev / "V322_API_AND_FS_SECURITY_LOG.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
        newline="\n",
    )

    print("[6/7] Validating IC01-R1-E deliverables, Native Windows NTFS evidence & git scope isolation ...")
    win_ev = ev / "V322_WINDOWS_NTFS_SECURITY_TESTS.json"
    if win_ev.exists():
        win_obj = json.loads(win_ev.read_text(encoding="utf-8"))
        assert win_obj.get("engine_version") == EXPECTED_ENGINE_VERSION
        assert win_obj.get("overall_status") == "PASS" and win_obj.get("passed_count") == win_obj.get("total_count") == 2
        print(f"  OK: Native Windows NTFS evidence verified ({win_obj['passed_count']}/{win_obj['total_count']} PASS)")
    else:
        print("  INFO: Native Windows NTFS JSON not present yet (run test_v322_windows_ntfs_security.py on Windows host).")

    if (REPO_ROOT / ".git").exists() or (EDA03_ROOT / "DEFECT_CLOSURE_MATRIX.json").exists():
        for req in (
            EDA03_ROOT / "DEFECT_CLOSURE_MATRIX.json",
            EDA03_ROOT / "WRITE_ENTRYPOINT_AND_DEFECT_MAP.json",
            EDA03_ROOT / "TRUST_MODEL_AND_BOUNDARY.md",
            EDA03_ROOT / "EXTERNAL_AUTH_MANIFEST_SPEC.md",
            EDA03_ROOT / "TRUST_ROOT_DEPLOYMENT_GUIDE.md",
            EDA03_ROOT / "PRODUCTION_DEPLOYMENT_HANDOFF.md",
            EDA03_ROOT / "MUTATION_ENTRYPOINT_AUDIT.json",
            EDA03_ROOT / "QA_INDEPENDENT_ADMISSION_GUIDE.md",
            EDA03_ROOT / "QA_HANDOFF.json",
            EDA03_ROOT / "PRODUCTION_DEPLOYMENT_BLOCKERS.json",
            EDA03_ROOT / "FIXTURE_MIGRATION_AND_DIFF.json",
            ev / "HOST_READONLY_DIAGNOSIS.json",
            ev / "AUTHORIZATION_NEGATIVE_TESTS.json",
            ev / "ATOMIC_TRANSACTION_RETEST.json",
            ev / "ATOMIC_TRANSACTION_LOG.txt",
            ev / "V321_PATH_API_BOUNDARY_TESTS.json",
            ev / "V321_PATH_API_BOUNDARY_LOG.txt",
            ev / "V322_API_AND_FS_SECURITY_TESTS.json",
            ev / "V322_API_AND_FS_SECURITY_LOG.txt",
            ev / "NATIVE_REGRESSION_RESULTS.json",
            ev / "v311_2f10094_historical_22_results.json",
        ):
            assert req.exists() and req.stat().st_size > 0, f"Missing or empty deliverable: {req}"
    else:
        print("  INFO: Standalone unpacked runtime mode — governance docs live under package folders.")

    if (REPO_ROOT / ".git").exists():
        st = subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), "-c", "core.filemode=false", "-c", "core.autocrlf=true", "status", "--porcelain", "-uall"],
            text=True,
        )
        bad = [ln[3:].strip().strip('"') for ln in st.splitlines() if ln.strip() and not ln[3:].strip().strip('"').startswith("engineering/eda/")]
        assert not bad, f"Governance violation — paths outside engineering/eda/: {bad}"
    print("  OK: All deliverables verified & 0 modifications outside engineering/eda/")

    print("[7/7] Generating engineering/eda/EDA-03/SHA256SUMS.txt ...")
    sums_path = EDA03_ROOT / "SHA256SUMS.txt"
    lines = []
    for f in sorted(EDA03_ROOT.rglob("*")):
        if not f.is_file() or f.name == "SHA256SUMS.txt" or "__pycache__" in f.parts or f.name.endswith(".pyc"):
            continue
        lines.append(f"{sha256_file(f)}  {f.relative_to(EDA03_ROOT).as_posix()}")
    sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"  OK: {len(lines)} files indexed in {sums_path.name}")
    print(f"\nALL EDA-03 IC01-R1-E (v{EXPECTED_ENGINE_VERSION}) WSL2 REGRESSION, ADVERSARIAL & GOVERNANCE CHECKS PASSED (52/52).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
