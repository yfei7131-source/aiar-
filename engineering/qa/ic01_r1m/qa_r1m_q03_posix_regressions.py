#!/usr/bin/env python3
"""
Q03 Independent Unmodified POSIX/WSL2 Regression Runner (v3.2.4, v3.2.5, v3.2.6, v3.2.7)
========================================================================================
Runs unmodified 06 test suites strictly on the isolated ext4 copy `/tmp/qa_r1m_work/repo_v327`,
preserving exact raw exit codes (36/38 overall with Windows 8/8), AND separately verifies
the 2 hardcoded version-literal assertions (`"3.2.6"` and `"3.2.5"` vs `"3.2.7"`) in a
QA-isolated copy without mutating the original test scripts.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path("/tmp/qa_r1m_work/repo_v327")
TESTS_DIR = REPO / "engineering/eda/EDA-03/tests"
OUT_JSON = Path("/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_m_verify/q03_posix_regressions.json")

SUITES = [
    ("v327_proof_atomicity_matrix", "test_v327_proof_atomicity_and_recovery_matrix.py"),
    ("v326_dirfsync_regression_unmodified", "test_v326_dirfsync_durability_matrix.py"),
    ("v325_checkpoint_regression_unmodified", "test_v325_checkpoint_continuity_matrix.py"),
    ("v324_ledger_qa_regression_unmodified", "test_v324_ledger_and_qa_root_matrix.py"),
]


def run_suite(script_path: Path) -> dict:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    t0 = time.time()
    cp = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        env=env,
        timeout=300,
    )
    el = round(time.time() - t0, 2)
    return {
        "script": script_path.name,
        "cmd": f"PYTHONDONTWRITEBYTECODE=1 python3 {script_path.relative_to(REPO)}",
        "raw_exit_code": cp.returncode,
        "elapsed_s": el,
        "stdout_tail": cp.stdout[-3000:],
        "stderr_tail": cp.stderr[-1500:],
    }


def main() -> int:
    res: dict = {"platform": "POSIX_WSL2_KICAD_9_0_9", "unmodified_suites": {}, "qa_semantic_equivalence_version_audit": {}}

    for label, fname in SUITES:
        sp = TESTS_DIR / fname
        print(f"Running {label} ({fname})...", flush=True)
        r = run_suite(sp)
        res["unmodified_suites"][label] = r
        print(f"  -> rc={r['raw_exit_code']} elapsed={r['elapsed_s']}s", flush=True)

    # Now inspect the EXACT 2 failing assertions in unmodified v3.2.6 (SEC-J11) & v3.2.5 (SEC-I06)
    # and run a QA-isolated version-aware copy ONLY on the exact literal string comparison!
    v326_src = (TESTS_DIR / "test_v326_dirfsync_durability_matrix.py").read_text(encoding="utf-8")
    v325_src = (TESTS_DIR / "test_v325_checkpoint_continuity_matrix.py").read_text(encoding="utf-8")

    # Find exact lines with "3.2.6" / "3.2.5" assertions
    v326_ver_lines = [(i + 1, ln.strip()) for i, ln in enumerate(v326_src.splitlines()) if '"3.2.6"' in ln]
    v325_ver_lines = [(i + 1, ln.strip()) for i, ln in enumerate(v325_src.splitlines()) if '"3.2.5"' in ln]
    res["qa_semantic_equivalence_version_audit"]["exact_hardcoded_lines_v326"] = v326_ver_lines
    res["qa_semantic_equivalence_version_audit"]["exact_hardcoded_lines_v325"] = v325_ver_lines

    # Run QA-isolated semantic copies (in /tmp, NOT touching original tests!) replacing ONLY the literal engine version assertion
    with tempfile.TemporaryDirectory(prefix="qa_sem_equiv_") as td:
        tdp = Path(td)
        # Copy repo_v327 lightweightly or run scripts that resolve REPO_ROOT via parents -> symlink repo structure in temp copy!
        iso_repo = tdp / "repo"
        shutil.copytree(REPO, iso_repo)
        iso_tests = iso_repo / "engineering/eda/EDA-03/tests"

        p326 = iso_tests / "test_v326_dirfsync_durability_matrix.py"
        p326.write_text(v326_src.replace('== "3.2.6"', '== htc.ENGINE_VERSION'), encoding="utf-8")
        print("Running QA-isolated semantic-equivalence copy of v326...", flush=True)
        r326_sem = subprocess.run(
            [sys.executable, str(p326)],
            cwd=str(iso_repo),
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            timeout=300,
        )

        p325 = iso_tests / "test_v325_checkpoint_continuity_matrix.py"
        p325.write_text(v325_src.replace('== "3.2.5"', '== htc.ENGINE_VERSION'), encoding="utf-8")
        print("Running QA-isolated semantic-equivalence copy of v325...", flush=True)
        r325_sem = subprocess.run(
            [sys.executable, str(p325)],
            cwd=str(iso_repo),
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            timeout=300,
        )

        res["qa_semantic_equivalence_version_audit"]["v326_qa_copy_version_aware"] = {
            "substitution": '== "3.2.6" -> == htc.ENGINE_VERSION (QA isolated copy only; original test UNMODIFIED)',
            "rc": r326_sem.returncode,
            "stdout_tail": r326_sem.stdout[-1200:],
        }
        res["qa_semantic_equivalence_version_audit"]["v325_qa_copy_version_aware"] = {
            "substitution": '== "3.2.5" -> == htc.ENGINE_VERSION (QA isolated copy only; original test UNMODIFIED)',
            "rc": r325_sem.returncode,
            "stdout_tail": r325_sem.stdout[-1200:],
        }

    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Q03 DONE! SAVED:", OUT_JSON, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
