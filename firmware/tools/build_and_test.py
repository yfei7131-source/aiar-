#!/usr/bin/env python3
"""
ZYD HALO FW-02 Unified Local Build & Verification Entrypoint.
Auto-detects native gcc/make (Linux/macOS/MinGW) or WSL2 gcc/make on Windows.
Clearly separates Host Mock / Simulation Verification (PASS) from Target MCU Cross-Build
and Real Hardware Board Testing (BLOCKED while ESP-IDF / EVT board / HW freeze are absent).

Runs:
  1. Strict C11 firmware core build (-std=c11 -Wall -Wextra -Werror -Wpedantic)
  2. C11 host unit & fault-injection test suite (11/11 tests including I2C router, BMI270 guard, 4-bat observability, DFU SHA-256)
  3. C11 compiled firmware binary cross-verification against ALL 18 shared protocol vectors (TV-01..TV-18)
  4. Python simulated glasses device schema + 18 shared vectors + Wi-Fi media & DFU E2E suite
  5. Cross-window E2E regression with unmodified SW-01 (commit d53a5c2cc2) against live FW-02 v1.1.0 simulator
  6. Honest target MCU cross-build probe (ESP-IDF / xtensa-esp32s3-elf-gcc) & real board gate check
  7. Writes structured JSON evidence report to firmware/evidence/local_verification_report.json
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
SW01_E2E_TESTS = FW_DIR / "tests" / "run_sw01_e2e_compat.py"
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


def _probe_esp32s3_toolchain(tc: Dict[str, Any]) -> Dict[str, Any]:
    idf_host = shutil.which("idf.py")
    xtensa_host = shutil.which("xtensa-esp32s3-elf-gcc")
    idf_wsl = ""
    xtensa_wsl = ""
    if tc["mode"] == "wsl":
        _, out1, _ = _run(_wsl_prefix(tc) + ["bash", "-lc", "command -v idf.py || true"])
        _, out2, _ = _run(_wsl_prefix(tc) + ["bash", "-lc", "command -v xtensa-esp32s3-elf-gcc || true"])
        idf_wsl = out1.strip()
        xtensa_wsl = out2.strip()
    available = bool(idf_host or xtensa_host or idf_wsl or xtensa_wsl)
    return {
        "status": "NOT_RUN" if available else "BLOCKED",
        "idf_py_found": bool(idf_host or idf_wsl),
        "xtensa_esp32s3_gcc_found": bool(xtensa_host or xtensa_wsl),
        "blocking_reasons": [] if available else [
            "ESP-IDF (idf.py) and xtensa-esp32s3-elf-gcc are NOT installed on this host or WSL2 environment.",
            "WAIT_contracts_HARDWARE_INTERFACE: MCU candidate (ESP32-S3FH4R2 vs PICO-1-N8R2/N8R8), pinout, and I2C topology are NOT FROZEN.",
        ],
    }


def main() -> int:
    tc = _detect_toolchain()
    report: Dict[str, Any] = {
        "round": "INT-02-CR01-R5-R6-R3",
        "window": "02_FW (FW-02)",
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host_os": f"{platform.system()} {platform.release()}",
        "python_version": platform.python_version(),
        "toolchain": tc,
        "governance_status": "NOT_FROZEN_NOT_FOR_FAB",
        "usbc_physical_transport_verified": False,
        "verification_tiers": {},
        "steps": {},
    }

    # 1. Build C11 firmware core + host tests + C11 simulator CLI
    if tc["mode"] == "native":
        build_cmd_str = "make clean all"
        rc, out, err = _run(["make", "clean", "all"], cwd=FW_DIR)
        host_test_cmd = [str(FW_DIR / "build" / "zyd_halo_host_tests")]
        c11_sim_cmd = [str(FW_DIR / "build" / "zyd_halo_fw_sim")]
    else:
        wsl_fw = _win_to_wsl_path(FW_DIR)
        build_cmd_str = f"wsl -d {tc.get('distro') or 'default'} -- bash -lc \"cd '{wsl_fw}' && make clean all\""
        rc, out, err = _run(_wsl_prefix(tc) + ["bash", "-lc", f"cd '{wsl_fw}' && make clean all"])
        host_test_cmd = _wsl_prefix(tc) + ["bash", "-lc", f"cd '{wsl_fw}' && ./build/zyd_halo_host_tests"]
        c11_sim_cmd = _wsl_prefix(tc) + [f"{wsl_fw}/build/zyd_halo_fw_sim"]

    report["steps"]["c11_build"] = {
        "status": "PASS" if rc == 0 else "FAIL",
        "command": build_cmd_str,
        "exit_code": rc,
        "stdout": out.strip(),
        "stderr": err.strip(),
    }
    if rc != 0:
        print("C11 BUILD FAILED:\n", out, err, file=sys.stderr)
        return rc

    # 2. Run C11 host unit + fault-injection tests
    rc, out, err = _run(host_test_cmd)
    report["steps"]["c11_host_and_fault_injection_tests"] = {
        "status": "PASS" if rc == 0 else "FAIL",
        "command": " ".join(host_test_cmd),
        "exit_code": rc,
        "stdout": out.strip(),
        "stderr": err.strip(),
    }
    if rc != 0:
        print("C11 HOST TESTS FAILED:\n", out, err, file=sys.stderr)
        return rc

    # 3. Cross-verify compiled C11 binary against all 18 shared protocol test vectors
    c11_vec_cmd = [
        sys.executable,
        str(FW_DIR / "tests" / "run_c11_protocol_vectors.py"),
        "--vectors", str(VECTORS_PATH),
        "--sim-cmd-json", json.dumps(c11_sim_cmd),
    ]
    rc, out, err = _run(c11_vec_cmd)
    report["steps"]["c11_shared_protocol_vectors"] = {
        "status": "PASS" if rc == 0 else "FAIL",
        "command": "python3 firmware/tests/run_c11_protocol_vectors.py --vectors interfaces/device_protocol/test_vectors/protocol_vectors.json",
        "exit_code": rc,
        "result": json.loads(out) if rc == 0 and out.strip().startswith("{") else out.strip(),
        "stderr": err.strip(),
    }
    if rc != 0:
        print("C11 PROTOCOL VECTOR TESTS FAILED:\n", out, err, file=sys.stderr)
        return rc

    # 4. Run Python simulated glasses device end-to-end protocol + Wi-Fi media + DFU tests
    rc, out, err = _run([sys.executable, str(PY_PROTO_TESTS)])
    report["steps"]["python_mock_device_protocol_suite"] = {
        "status": "PASS" if rc == 0 else "FAIL",
        "command": "python3 interfaces/device_protocol/tests/run_protocol_tests.py",
        "exit_code": rc,
        "result": json.loads(out) if rc == 0 and out.strip().startswith("{") else out.strip(),
        "stderr": err.strip(),
    }
    if rc != 0:
        print("PYTHON PROTOCOL SUITE FAILED:\n", out, err, file=sys.stderr)
        return rc

    # 5. Cross-window E2E regression: unmodified SW-01 (v1.0.0) against live FW-02 (v1.1.0) simulator
    rc, out, err = _run([sys.executable, str(SW01_E2E_TESTS)])
    report["steps"]["cross_window_sw01_e2e_compat"] = {
        "status": "PASS" if rc == 0 else "FAIL",
        "command": "python3 firmware/tests/run_sw01_e2e_compat.py",
        "exit_code": rc,
        "result": json.loads(out) if rc == 0 and out.strip().startswith("{") else out.strip(),
        "stderr": err.strip(),
    }
    if rc != 0:
        print("SW-01 CROSS-WINDOW E2E FAILED:\n", out, err, file=sys.stderr)
        return rc

    # 6. Target MCU cross-build probe & Real Hardware Board test (honest BLOCKED reporting)
    mcu_probe = _probe_esp32s3_toolchain(tc)
    report["steps"]["target_mcu_esp32s3_cross_build"] = mcu_probe
    report["steps"]["real_hardware_board_and_usbc_physical_test"] = {
        "status": "BLOCKED",
        "blocking_reasons": [
            "No EVT physical board exists (NOT FROZEN / NOT FOR FAB).",
            "WAIT_contracts_HARDWARE_INTERFACE: pins_frozen=false, I2C dual-bus vs TCA9543A unconfirmed, BMI270 1.8V/3.3V ECO pending, TUSB320L J_TAIL_3 I2C ECO pending.",
            "USB-C physical CDC/DFU transport is NOT verified (usbc_physical_transport_verified=false).",
        ],
    }

    report["verification_tiers"] = {
        "host_c11_unit_and_fault_injection": "PASS",
        "host_c11_and_python_shared_vectors_18_of_18": "PASS",
        "cross_window_sw01_v100_e2e_compat": "PASS",
        "target_mcu_esp32s3_cross_build": mcu_probe["status"],
        "real_hardware_board_and_usbc_physical_test": "BLOCKED",
    }
    report["overall_host_simulation_status"] = "PASS"
    report["overall_hardware_bringup_status"] = "BLOCKED"

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    out_file = EVIDENCE_DIR / "local_verification_report.json"
    out_file.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"HOST SIMULATION & CROSS-WINDOW E2E PASSED; TARGET MCU & REAL BOARD HONESTLY MARKED BLOCKED. Report: {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
