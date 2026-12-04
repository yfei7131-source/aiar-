#!/usr/bin/env python3
"""
One-click deterministic verification runner for ZYD HALO SCM-02 (R5-R6-R3).
Runs:
  1. SCM-02 R3 cost engine export
  2. Inherited SCM-01 unit tests (zero regression)
  3. SCM-02 R3 unit, governance & R6-R2 PCB via-in-pad audit tests
  4. Writes real tool versions, commands, exit codes, logs, and deterministic SHA256SUMS.txt
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

SOURCING_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = SOURCING_DIR.parent
REPORTS_DIR = SOURCING_DIR / "reports"


def _run(cmd: List[str]) -> Tuple[int, str, str]:
    p = subprocess.run(cmd, cwd=str(REPO_DIR), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr


def main() -> int:
    _, git_ver, _ = _run(["git", "--version"])
    steps: List[Dict[str, Any]] = []
    commands = [
        ("scm02_cost_engine_run", [sys.executable, "sourcing/tools/scm02_r3_engine.py"]),
        ("scm01_regression_tests", [sys.executable, "-m", "unittest", "discover", "-s", "sourcing/tests", "-p", "test_bom_cost_engine.py", "-v"]),
        ("scm02_r3_verification_tests", [sys.executable, "-m", "unittest", "discover", "-s", "sourcing/tests", "-p", "test_scm02_r3_engine.py", "-v"]),
    ]
    all_ok = True
    log_lines: List[str] = [
        f"ZYD HALO SCM-02 VERIFICATION LOG ({time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())})",
        f"Host OS: {platform.system()} {platform.release()}",
        f"Python: {platform.python_version()}",
        f"Git: {git_ver.strip()}",
        "",
    ]

    for name, cmd in commands:
        rc, out, err = _run(cmd)
        if rc != 0:
            all_ok = False
        steps.append({
            "step": name,
            "command": " ".join(cmd),
            "exit_code": rc,
            "status": "PASS" if rc == 0 else "FAIL",
            "stdout": out.strip(),
            "stderr": err.strip(),
        })
        log_lines.append(f"=== STEP: {name} (exit={rc}) ===")
        log_lines.append(f"$ {' '.join(cmd)}")
        if out.strip():
            log_lines.append(out.strip())
        if err.strip():
            log_lines.append(err.strip())
        log_lines.append("")

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "suite": "ZYD_HALO_SCM02_R5_R6_R3",
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host_os": f"{platform.system()} {platform.release()}",
        "python_version": platform.python_version(),
        "git_version": git_ver.strip(),
        "overall_status": "PASS" if all_ok else "FAIL",
        "steps": steps,
    }
    (REPORTS_DIR / "scm02_verification_run.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (REPORTS_DIR / "scm02_test_execution_log.txt").write_text("\n".join(log_lines), encoding="utf-8")

    # Generate SHA256SUMS.txt for all tracked/generated files in sourcing/ (excluding SHA256SUMS.txt & __pycache__)
    sha_lines: List[str] = []
    for p in sorted(SOURCING_DIR.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(REPO_DIR).as_posix()
        if "__pycache__" in rel or rel.endswith(".pyc") or rel == "sourcing/SHA256SUMS.txt":
            continue
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        sha_lines.append(f"{h}  {rel}")
    (SOURCING_DIR / "SHA256SUMS.txt").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    print(f"SCM-02 VERIFICATION: {report['overall_status']} ({len(steps)} steps, {len(sha_lines)} files hashed in sourcing/SHA256SUMS.txt)")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
