#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3 — One-Shot Native ngspice 42 Runner for All 14 R6-R3 Testbenches + PZ3-opt + Strict Verifier.
Records exact tool version, command lines, exit codes, elapsed times, and SHA256 hashes.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
NET_DIR = BASE_DIR / "netlists"
RAW_DIR = BASE_DIR / "raw_outputs"
SCRIPTS_DIR = BASE_DIR / "scripts"

NETLISTS = [
    "mod1_r6r3_ideal_diode.cir",
    "tb1_r6r3_repeated_hotswap.cir",
    "tb3a_r6r3_exact_r5r5_stimulus.cir",
    "tb3b_r6r3_overload_and_true_recovery.cir",
    "tb3b_r6r3_step_halved.cir",
    "tb3c_r6r3_pz3_extreme_corners.cir",
    "tb5_r6r3_lowsoc_power_balanced.cir",
    "tb5_r6r3_step_halved.cir",
    "tb5_r6r3_legacy_inductor_sens.cir",
    "tb6_r6r3_reverse_quantified.cir",
    "tb6_r6r3_step_halved.cir",
    "tb6_r6r3_reverse_all4_branches.cir",
    "tb7_r6r3_cmp_uvlo_and_powerloss.cir",
    "tb7_r6r3_step_halved.cir",
]


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(cmd_linux: str, cwd: Path, use_wsl: bool):
    t0 = time.time()
    if use_wsl:
        cwd_wsl = win_to_wsl(cwd)
        full_cmd = ["wsl", "-d", "Ubuntu-24.04", "-e", "bash", "-lc", f'cd "{cwd_wsl}" && {cmd_linux}']
        proc = subprocess.run(full_cmd, capture_output=True)
    else:
        proc = subprocess.run(["bash", "-lc", cmd_linux], cwd=str(cwd), capture_output=True)
    dt = time.time() - t0
    return proc.returncode, proc.stdout.decode("utf-8", errors="replace"), proc.stderr.decode("utf-8", errors="replace"), dt


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    native_ng = shutil.which("ngspice")
    use_wsl = (native_ng is None and os.name == "nt")

    rc_v, out_v, _, _ = run_cmd("ngspice --version | head -n 2", NET_DIR, use_wsl)
    ng_ver = " ".join(out_v.strip().splitlines()) if rc_v == 0 else "UNKNOWN"
    print(f"Engine: {ng_ver} (use_wsl={use_wsl})")

    run_records = []
    all_ok = True
    for name in NETLISTS:
        cir_p = NET_DIR / name
        stem = cir_p.stem
        log_p = RAW_DIR / f"{stem}.log"
        txt_p = RAW_DIR / f"{stem}.txt"
        cmd_str = f"ngspice -b {name}"
        rc, stdout_s, stderr_s, dt = run_cmd(cmd_str, NET_DIR, use_wsl)
        log_p.write_text(stdout_s, encoding="utf-8")
        ok = (rc == 0) and txt_p.exists() and txt_p.stat().st_size > 100
        if not ok:
            all_ok = False
        rec = {
            "netlist": name,
            "netlist_sha256": sha256_file(cir_p),
            "command": cmd_str,
            "exit_code": rc,
            "elapsed_s": round(dt, 3),
            "log_file": log_p.name,
            "log_sha256": sha256_file(log_p),
            "waveform_file": txt_p.name if txt_p.exists() else None,
            "waveform_bytes": txt_p.stat().st_size if txt_p.exists() else 0,
            "ok": ok,
        }
        run_records.append(rec)
        print(f"  [{'OK' if ok else 'FAIL'}] {name:42s} rc={rc} dt={dt:.2f}s wav={rec['waveform_bytes']}B")

    # Run 10-corner PZ3-opt solver (strict no-zero-default)
    print("\nRunning 10-corner PZ3-opt strict solver + step-halving...")
    t0 = time.time()
    p_pz3 = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "solve_pz3_opt_corners_r6r3.py"), str(RAW_DIR / "r6r3_pz3_opt_corners_solved.json")],
        capture_output=True, text=True,
    )
    dt_pz3 = time.time() - t0
    print(p_pz3.stdout.strip())
    if p_pz3.stderr.strip():
        print("PZ3 stderr:", p_pz3.stderr.strip())

    # Run strict verifier
    print("\nRunning T02 R6-R3 strict verifier...")
    t0 = time.time()
    p_ver = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "verify_t02_r6r3_strict.py"), str(RAW_DIR)],
        capture_output=True, text=True,
    )
    dt_ver = time.time() - t0
    print(p_ver.stdout.strip())
    if p_ver.stderr.strip():
        print("Verifier stderr:", p_ver.stderr.strip())

    exec_log = {
        "tool": "ngspice",
        "tool_version": ng_ver,
        "execution_host": "WSL2 Ubuntu-24.04" if use_wsl else "Native Linux",
        "lib_file": "lib/halo_real_devices_r6r3.lib",
        "lib_sha256": sha256_file(BASE_DIR / "lib" / "halo_real_devices_r6r3.lib"),
        "netlists_all_ok": all_ok,
        "netlist_runs": run_records,
        "pz3_solver_exit_code": p_pz3.returncode,
        "pz3_solver_elapsed_s": round(dt_pz3, 3),
        "strict_verifier_exit_code": p_ver.returncode,
        "strict_verifier_elapsed_s": round(dt_ver, 3),
    }
    (RAW_DIR / "SPICE_EXECUTION_LOG.json").write_text(json.dumps(exec_log, indent=2), encoding="utf-8")
    return 0 if (all_ok and p_pz3.returncode == 0 and p_ver.returncode == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
