#!/usr/bin/env python3
"""
ZYD HALO FW-01 Unified Local Build & Verification Entrypoint.
Auto-detects native gcc/clang/make (Linux/macOS/MinGW) or WSL2 gcc/make on Windows.
Runs:
  1. Strict C11 firmware core build (-std=c11 -Wall -Wextra -Werror -Wpedantic)
  2. C11 host unit & fault-injection test suite (zyd_halo_host_tests)
  3. C11 compiled firmware binary cross-verification against ALL shared protocol test vectors
  4. Python simulated glasses device end-to-end protocol & Wi-Fi media test suite
  5. Writes structured JSON evidence report to firmware/evidence/local_verification_report.json
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

FW_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = FW_DIR.parent
VECTORS_PATH = REPO_DIR / "interfaces" / "device_protocol" / "test_vectors" / "protocol_vectors.json"
PY_PROTO_TESTS = REPO_DIR / "interfaces" / "device_protocol" / "tests" / "run_protocol_tests.py"
EVIDENCE_DIR = FW_DIR / "evidence"


def _win_to_wsl_path(p: Path) -> str:
    s = str(p.resolve())
    drive = s[0].lower()
    rest = s[2:].replace("\\", "/")
    return f"/mnt/{drive}{rest}"


def _run(cmd: List[str], cwd: Path | None = None) -> Tuple[int, str, str]:
    env = dict(os.environ)
    env["WSL_UTF8"] = "1"
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, env=env)
    out = proc.stdout.decode("utf-8", errors="replace")
    raw_err = proc.stderr
    if b"\x00" in raw_err:
        err = raw_err.decode("utf-16-le", errors="replace")
    else:
        err = raw_err.decode("utf-8", errors="replace")
    return proc.returncode, out, err


def _detect_toolchain() -> Dict[str, Any]:
    native_gcc = shutil.which("gcc")
    native_make = shutil.which("make")
    if native_gcc and native_make:
        rc, out, _ = _run([native_gcc, "--version"])
        return {"mode": "native", "cc": native_gcc, "version": out.splitlines()[0] if out else "unknown"}
    if platform.system() == "Windows" and shutil.which("wsl"):
        rc, out, _ = _run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", "-lc", "gcc --version | head -n 1"])
        if rc == 0 and out.strip():
            return {"mode": "wsl", "distro": "Ubuntu-24.04", "cc": "wsl:gcc", "version": out.strip().splitlines()[-1]}
        rc, out, _ = _run(["wsl", "--", "bash", "-lc", "gcc --version | head -n 1"])
        if rc == 0 and out.strip():
            return {"mode": "wsl", "distro": None, "cc": "wsl:gcc", "version": out.strip().splitlines()[-1]}
    raise RuntimeError("No C11 compiler (native gcc+make or WSL gcc+make) detected in local environment.")


def _wsl_prefix(tc: Dict[str, Any]) -> List[str]:
    if tc.get("distro"):
        return ["wsl", "-d", tc["distro"], "--"]
    return ["wsl", "--"]


def main() -> int:
    tc = _detect_toolchain()
    report: Dict[str, Any] = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host_os": f"{platform.system()} {platform.release()}",
        "python_version": platform.python_version(),
        "toolchain": tc,
        "hardware_status": "NOT_FROZEN_HOST_MOCK_ONLY_NO_REAL_BOARD_CLAIMED",
        "steps": {},
    }

    # 1. Build C11 firmware core + host tests + C11 simulator CLI
    if tc["mode"] == "native":
        rc, out, err = _run(["make", "clean", "all"], cwd=FW_DIR)
        host_test_cmd = [str(FW_DIR / "build" / "zyd_halo_host_tests")]
        c11_sim_cmd = [str(FW_DIR / "build" / "zyd_halo_fw_sim")]
    else:
        wsl_fw = _win_to_wsl_path(FW_DIR)
        rc, out, err = _run(_wsl_prefix(tc) + ["bash", "-lc", f"cd '{wsl_fw}' && make clean all"])
        host_test_cmd = _wsl_prefix(tc) + ["bash", "-lc", f"cd '{wsl_fw}' && ./build/zyd_halo_host_tests"]
        c11_sim_cmd = _wsl_prefix(tc) + [f"{wsl_fw}/build/zyd_halo_fw_sim"]

    report["steps"]["c11_build"] = {"exit_code": rc, "stdout": out.strip(), "stderr": err.strip()}
    if rc != 0:
        print("C11 BUILD FAILED:\n", out, err, file=sys.stderr)
        return rc

    # 2. Run C11 host unit + fault-injection tests
    rc, out, err = _run(host_test_cmd)
    report["steps"]["c11_host_and_fault_injection_tests"] = {"exit_code": rc, "stdout": out.strip(), "stderr": err.strip()}
    if rc != 0:
        print("C11 HOST TESTS FAILED:\n", out, err, file=sys.stderr)
        return rc

    # 3. Cross-verify compiled C11 binary against all shared protocol test vectors
    rc, out, err = _run([
        sys.executable,
        str(FW_DIR / "tests" / "run_c11_protocol_vectors.py"),
        "--vectors", str(VECTORS_PATH),
        "--sim-cmd-json", json.dumps(c11_sim_cmd),
    ])
    report["steps"]["c11_shared_protocol_vectors"] = {
        "exit_code": rc,
        "result": json.loads(out) if rc == 0 and out.strip().startswith("{") else out.strip(),
        "stderr": err.strip(),
    }
    if rc != 0:
        print("C11 PROTOCOL VECTOR TESTS FAILED:\n", out, err, file=sys.stderr)
        return rc

    # 4. Run Python simulated glasses device end-to-end protocol + Wi-Fi media tests
    rc, out, err = _run([sys.executable, str(PY_PROTO_TESTS)])
    report["steps"]["python_mock_device_protocol_suite"] = {
        "exit_code": rc,
        "result": json.loads(out) if rc == 0 and out.strip().startswith("{") else out.strip(),
        "stderr": err.strip(),
    }
    if rc != 0:
        print("PYTHON PROTOCOL SUITE FAILED:\n", out, err, file=sys.stderr)
        return rc

    report["overall_status"] = "PASS"
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out_file = EVIDENCE_DIR / "local_verification_report.json"
    out_file.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"ALL BUILDS & VERIFICATION SUITES PASSED. Evidence saved to: {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
