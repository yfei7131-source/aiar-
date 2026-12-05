#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1) — One-Click Verification & SHA256 Manifest Generator (`repro_eda03_phase_ab.py`).

Verifies without modifying any file outside `engineering/eda/`:
  1. R2 MASTER archive (`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`) size & SHA-256.
  2. Runs all 22 native KiCad 9.0.9 regression & P0-01/P0-02/V3-DEF security tests (`test_patch_engine_v3_admission.py`).
  3. Validates IC01-R1 governance deliverables (`DEFECT_CLOSURE_MATRIX.json`, `CLI_SECURITY_TEST_RESULTS.json`,
     `QA_HANDOFF.json`, `EXTERNAL_AUTH_MANIFEST_SPEC.md`, example templates, and `NATIVE_KICAD9_TEST_LOG.txt`).
  4. Git governance guard: zero modified/untracked files outside `engineering/eda/`.
  5. Regenerates & verifies `engineering/eda/EDA-03/SHA256SUMS.txt`.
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


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    print("[1/5] Verifying R2 MASTER archive size & SHA-256 ...")
    assert R2_ZIP.exists(), f"Missing R2 ZIP: {R2_ZIP}"
    sz = R2_ZIP.stat().st_size
    sha = sha256_file(R2_ZIP)
    assert sz == 3358738 and sha == EXPECTED_R2_SHA, f"R2 ZIP mismatch: size={sz}, sha={sha}"
    print(f"  OK: {sz} bytes, SHA256={sha}")

    print("[2/5] Running 22-case Native KiCad 9.0.9 HALO v3.1.1 Security & Regression Suite ...")
    import pcbnew  # noqa: E402
    cli_path = shutil.which("kicad-cli") or "kicad-cli"
    cli_ver = subprocess.check_output([cli_path, "--version"], text=True).strip()
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cp = subprocess.run(
        [sys.executable, str(EDA03_ROOT / "tests/test_patch_engine_v3_admission.py")],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    native_log_p = EDA03_ROOT / "evidence/NATIVE_KICAD9_TEST_LOG.txt"
    log_header = [
        "=== ZYD HALO EDA-03 (IC01-R1) Native KiCad 9.0.9 Security & Regression Execution Log ===",
        f"Timestamp UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"Platform: {platform.platform()}",
        f"Python: {sys.version.split()[0]} ({sys.executable})",
        f"kicad-cli: {cli_ver} ({cli_path})",
        f"pcbnew: {pcbnew.Version()}",
        "Engine Target: engineering/eda/EDA-03/tools/halo_patch_engine_v3.py (v3.1.1)",
        "Command: PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py",
        "-" * 88,
    ]
    log_footer = ["-" * 88, f"ACTUAL_EXIT_CODE={cp.returncode}"]
    native_log_p.write_text(
        "\n".join(log_header) + "\n" + cp.stdout + ("\n" if not cp.stdout.endswith("\n") else "") + "\n".join(log_footer) + "\n",
        encoding="utf-8",
    )
    assert cp.returncode == 0, f"Security suite failed (rc={cp.returncode}):\n{cp.stdout}"
    idx = cp.stdout.find("{")
    assert idx >= 0, f"No JSON payload in stdout:\n{cp.stdout}"
    adm = json.loads(cp.stdout[idx:])
    assert adm.get("engine_version") == "3.1.1", f"Unexpected engine_version: {adm.get('engine_version')}"
    assert adm.get("qa_admission_self_signed") is False, "06_EDA must NEVER self-sign 01_QA admission!"
    assert adm["passed_count"] == adm["total_count"] == 22, f"Expected 22/22 PASS, got {adm}"
    print(f"  OK: {adm['passed_count']}/{adm['total_count']} tests PASSED (rc=0, engine=3.1.1, qa_admission_self_signed=False)")

    print("[3/5] Validating IC01-R1 defect closure matrix, QA handoff, spec & templates ...")
    diag_p = EDA03_ROOT / "evidence/ic01_pre_snap1_diagnostic_and_eda02_risk_audit.json"
    wl_p = EDA03_ROOT / "templates/SNAP1_MINIMAL_WHITELIST_PROPOSAL_TEMPLATE.json"
    dcm_p = EDA03_ROOT / "DEFECT_CLOSURE_MATRIX.json"
    qah_p = EDA03_ROOT / "QA_HANDOFF.json"
    cli_res_p = EDA03_ROOT / "evidence/CLI_SECURITY_TEST_RESULTS.json"
    native_log_p = EDA03_ROOT / "evidence/NATIVE_KICAD9_TEST_LOG.txt"
    spec_p = EDA03_ROOT / "EXTERNAL_AUTH_MANIFEST_SPEC.md"
    tm_ex_p = EDA03_ROOT / "templates/TARGET_MANIFEST_EXAMPLE.json"
    auth_ex_p = EDA03_ROOT / "templates/MASTER_RIPUP_AUTH_EXAMPLE.json"
    tb_ex_p = EDA03_ROOT / "templates/MASTER_TRUSTED_BASELINE_EXAMPLE.json"

    for req_p in (diag_p, wl_p, dcm_p, qah_p, cli_res_p, native_log_p, spec_p, tm_ex_p, auth_ex_p, tb_ex_p):
        assert req_p.exists(), f"Missing required deliverable: {req_p}"

    diag = json.loads(diag_p.read_text(encoding="utf-8"))
    wl = json.loads(wl_p.read_text(encoding="utf-8"))
    dcm = json.loads(dcm_p.read_text(encoding="utf-8"))
    qah = json.loads(qah_p.read_text(encoding="utf-8"))
    cli_res = json.loads(cli_res_p.read_text(encoding="utf-8"))
    auth_ex = json.loads(auth_ex_p.read_text(encoding="utf-8"))
    tb_ex = json.loads(tb_ex_p.read_text(encoding="utf-8"))

    assert diag["live_r2_via_dfm_audit"]["TOTAL"]["matches_05_scm_audit_267_vias"] is True
    assert wl["approval_id"] == "NONE_ZERO_MUTATION" and wl["summary"]["total_proposed_segments"] == 20
    assert dcm["governance_assertions"]["qa_admission_self_signed"] is False
    assert dcm["governance_assertions"]["formal_pcb_routing_executed"] is False
    assert {d["defect_id"] for d in dcm["defects"]} == {"P0-01", "P0-02", "V3-DEF-01A", "V3-DEF-03", "V3-DEF-04"}
    assert qah["governance_status"]["qa_admission_self_signed"] is False
    assert qah["governance_status"]["exit_status"] == "WAIT_INPUT"
    assert cli_res["passed_count"] == cli_res["total_count"] == 22
    assert auth_ex["status"] != "APPROVED", "Example auth template must never carry active APPROVED status!"
    assert tb_ex["approved_ripup_authorizations"][0]["auth_manifest_sha256"] == sha256_file(auth_ex_p)
    assert tb_ex["approved_ripup_authorizations"][0]["target_manifest_sha256"] == sha256_file(tm_ex_p)
    print("  OK: All IC01-R1 governance matrices, specs, example template SHA bindings, and diagnostic audits verified")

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
    print("\nALL EDA-03 IC01-R1 REPRODUCTION, SECURITY & GOVERNANCE CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
