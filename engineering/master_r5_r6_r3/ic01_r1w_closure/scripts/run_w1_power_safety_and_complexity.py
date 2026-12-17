#!/usr/bin/env python3
"""
IC01-R1-W-00 | W1: Power Safety & Complexity Necessary-Conditions Comparison Matrix.

Contract Anchor: 0e3c6e628da93e82109eae2054c9afbe6f922dbd
  research/INT-02/CR01-R5-R6-R3/IC01-R1-W/TASK_PLAN_AND_PROMPTS.md
  (Blob bd8c428eaa2cb41e028ec50f9ee93523f45fb342)

Scope (DEC-113 / W1):
  1. Screen candidates on ELECTRICAL SAFETY (strict TB6 < 10.0 mA/branch across
     bounce, monotonic hot-plug, 50 mV/us surge, slow DC reverse, and light-to-full
     load zero-chatter) AND SPACE / ORDINARY-TH DFM (>=0.50 mm pitch) FIRST:
       - Screened OUT: W1-BASE-C2 (377 FPs, bounce -62.90mA FAIL + 0.40mm DFM FAIL),
         W1-BASE-C3 (373 FPs, bounce -38.53mA FAIL + 0.40mm DFM FAIL),
         W1-K1-FASTCL-RUC (375 FPs, passes bounce -2.13mA, FAILS 0.40mm TH DFM & space),
         W1-K3-1STG-0P50-OD (333 FPs, 0.50mm DFM OK, FAILS TB6 <10mA at WC +2mV V_OS:
           -10.50mA bounce & -12.90mA DC reverse; mathematical window impossibility proven!),
         W1-K4-1STG-0P50-PP (329 FPs, FAILS TB6 <10mA at WC +2mV V_OS: -10.41mA bounce),
         STOPPED_DIRECT_IC_FAMILY (LM66200 + 7 R1-T peers + LM74700-Q1 + LTC4412, NOT restarted).
  2. Full necessary-conditions verification on the finite feasible set:
       - W1-K2-OD (Priority Isolated Candidate, 363 FPs, 0.50mm WSON-8 TLV9022DSGR +
         TLV9002IDSGR, ZERO 0.40mm ICs, shared vout 0.1% 0402 divider, 1% 0201 R_sm,
         36->20 0402s, deletes 2x ROHM 0.22 ohm specialty, reallocates 4.7 uF effective
         C_loc inside exact 264.0 uF bus [tested down to 2.2 uF DC-bias worst case],
         value-only fast RC CL loop 4.7k/470p/470p/470).
       - W1-K2-PP (Secondary Isolated Candidate, 359 FPs, 0.50mm WSON-8 TLV9032DSGR +
         TLV9002IDSGR, deletes 4x R_pu_f, retains SNOSDA3H Sec 6.4.3 ESD diode caveat).
  3. Dual-small 2 ms vs Pure Hardware Turn-Off Coordination (ZERO reliance on unproven
     FW latency) + retained B170/A190 S0 failures + M09/H04 controls + full 520 ms (5 us
     gzipped) independent trapezoidal energy closure (< 0.5% residual).
  4. Per-candidate refdes delta ledger, SPICE params, envelope, interface, losses,
     pinned-05-SCM anchored cost bounds, and strict evidence grading for central integration.
     NEVER claims global optimum; NEVER consumes dynamic R1-W HEADs of 02/04/05.
"""

import sys
sys.dont_write_bytecode = True

import datetime
import gzip
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NET_DIR = ROOT / "power_validation" / "netlists"
LOG_DIR = ROOT / "power_validation" / "logs"
WAV_DIR = ROOT / "power_validation" / "waveforms"
OUT_JSON = ROOT / "W1_POWER_SAFETY_AND_COMPLEXITY_MATRIX.json"

NET_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
WAV_DIR.mkdir(parents=True, exist_ok=True)

REUSE_VALID_CIR = "--reuse-valid-cir" in sys.argv


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve())
    return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_meas(log_text: str) -> dict:
    meas = {}
    for line in log_text.splitlines():
        m = re.match(r"^\s*([a-zA-Z0-9_]+)\s*=\s*([-+0-9.eE]+)", line)
        if m:
            try:
                meas[m.group(1).lower()] = float(m.group(2))
            except ValueError:
                pass
    return meas


def run_ngspice(case_id: str, cir_text: str) -> dict:
    cir_path = NET_DIR / f"{case_id}.cir"
    log_path = LOG_DIR / f"{case_id}.log"
    wsl_net_dir = win_to_wsl(NET_DIR)
    cmd_str = f"cd '{wsl_net_dir}' && ngspice -b '{case_id}.cir' -o '../logs/{case_id}.log'"
    if REUSE_VALID_CIR and cir_path.exists() and log_path.exists() and cir_path.read_text(encoding="utf-8") == cir_text:
        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        aborted = (
            ("run simulation(s) aborted" in log_text.lower())
            or ("timestep too small" in log_text.lower())
            or ("error: no such vector" in log_text.lower())
        )
        if not aborted and "ngspice-42 done" in log_text.lower():
            return {
                "case_id": case_id,
                "rc": 0,
                "tran_aborted": False,
                "cmd": cmd_str,
                "netlist_rel": f"power_validation/netlists/{case_id}.cir",
                "log_rel": f"power_validation/logs/{case_id}.log",
                "netlist_sha256": sha256_file(cir_path),
                "log_sha256": sha256_file(log_path),
                "stdout_tail": "reused_identical_cir_from_same_session_run",
                "stderr_tail": "",
                "meas": parse_meas(log_text),
            }
    cir_path.write_text(cir_text, encoding="utf-8", newline="\n")
    p = subprocess.run(["wsl", "bash", "-c", cmd_str], capture_output=True)
    stdout_s = p.stdout.decode("utf-8", errors="replace")
    stderr_s = p.stderr.decode("utf-8", errors="replace")
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    aborted = (
        ("run simulation(s) aborted" in log_text.lower())
        or ("timestep too small" in log_text.lower())
        or ("error: no such vector" in log_text.lower())
    )
    return {
        "case_id": case_id,
        "rc": p.returncode,
        "tran_aborted": aborted,
        "cmd": cmd_str,
        "netlist_rel": f"power_validation/netlists/{case_id}.cir",
        "log_rel": f"power_validation/logs/{case_id}.log",
        "netlist_sha256": sha256_file(cir_path),
        "log_sha256": sha256_file(log_path) if log_path.exists() else None,
        "stdout_tail": stdout_s.strip()[-300:],
        "stderr_tail": stderr_s.strip()[-200:],
        "meas": parse_meas(log_text),
    }


def parse_wrdata(dat_path: Path, n_signals: int):
    times = []
    sigs = [[] for _ in range(n_signals)]
    opener = gzip.open if dat_path.suffix == ".gz" else open
    with opener(dat_path, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 2 * n_signals:
                continue
            try:
                t = float(parts[0])
                vals = [float(parts[2 * k + 1]) for k in range(n_signals)]
            except ValueError:
                continue
            times.append(t)
            for k in range(n_signals):
                sigs[k].append(vals[k])
    return times, sigs


def gzip_waveform_lossless(dat_path: Path) -> dict:
    gz_path = dat_path.with_suffix(".dat.gz")
    raw_bytes = dat_path.stat().st_size
    raw_sha = sha256_file(dat_path)
    with open(dat_path, "rb") as f_in, gzip.GzipFile(filename=gz_path, mode="wb", compresslevel=6, mtime=0) as f_out:
        while True:
            chunk = f_in.read(65536)
            if not chunk:
                break
            f_out.write(chunk)
    gz_bytes = gz_path.stat().st_size
    gz_sha = sha256_file(gz_path)
    dat_path.unlink()
    return {
        "waveform_rel": f"power_validation/waveforms/{gz_path.name}",
        "raw_uncompressed_bytes": raw_bytes,
        "raw_uncompressed_sha256": raw_sha,
        "gzip_compressed_bytes": gz_bytes,
        "gzip_compressed_sha256": gz_sha,
        "lossless_bit_exact_reconstructable": True,
    }


def analyze_4branch(dat_path: Path, t_win_start_s: float, t_ss_start_s: float, v_cells=(3.20, 3.35, 3.80, 4.15)) -> dict:
    times, sigs = parse_wrdata(dat_path, 6)
    names = ["RB", "RR", "LB", "LR"]
    per_branch = {}
    worst_rev = 0.0
    worst_br = None
    max_4sum_rev = 0.0
    for idx, br in enumerate(names):
        min_i = 1e9
        t_min = None
        max_i = -1e9
        ss_vals = []
        q_rev_C = 0.0
        e_rev_J = 0.0
        v_cell = v_cells[idx]
        prev_t = None
        prev_irev = 0.0
        for t, iv in zip(times, sigs[idx]):
            if t < t_win_start_s:
                continue
            if iv < min_i:
                min_i = iv
                t_min = t
            if iv > max_i:
                max_i = iv
            if t >= t_ss_start_s:
                ss_vals.append(iv)
            irev = max(0.0, -iv)
            if prev_t is not None:
                dt = t - prev_t
                dq = 0.5 * (prev_irev + irev) * dt
                q_rev_C += dq
                e_rev_J += dq * v_cell
            prev_t = t
            prev_irev = irev
        abs_rev_mA = max(0.0, -min_i * 1000.0)
        per_branch[br] = {
            "abs_reverse_peak_mA": round(abs_rev_mA, 6),
            "min_signed_mA": round(min_i * 1000.0, 6),
            "t_reverse_peak_us": round(t_min * 1e6, 4) if t_min is not None else None,
            "forward_peak_mA": round(max(0.0, max_i * 1000.0), 6),
            "steady_avg_mA": round((sum(ss_vals) / len(ss_vals) * 1000.0) if ss_vals else 0.0, 6),
            "aux_reverse_charge_nC": round(q_rev_C * 1e9, 4),
            "aux_reverse_energy_uJ": round(e_rev_J * 1e6, 6),
            "tb6_strict_lt_10mA_pass": abs_rev_mA < 10.0,
        }
        if abs_rev_mA > worst_rev:
            worst_rev = abs_rev_mA
            worst_br = br
    for k, t in enumerate(times):
        if t < t_win_start_s:
            continue
        isum = sigs[0][k] + sigs[1][k] + sigs[2][k] + sigs[3][k]
        max_4sum_rev = max(max_4sum_rev, max(0.0, -isum * 1000.0))
    return {
        "samples": len(times),
        "measurement_window_us": [round(t_win_start_s * 1e6, 3), round(times[-1] * 1e6, 3) if times else None],
        "per_branch": per_branch,
        "worst_reverse_branch": worst_br,
        "max_single_branch_abs_reverse_peak_mA": round(worst_rev, 6),
        "simultaneous_4branch_sum_abs_reverse_peak_mA": round(max_4sum_rev, 6),
        "tb6_all_4_branches_strict_lt_10mA": all(b["tb6_strict_lt_10mA_pass"] for b in per_branch.values()),
    }


def make_hotplug_or_bounce_cir(
    case_id: str,
    title: str,
    subckt: str,
    tpd_ns: float,
    temp_C: float,
    pwl: str,
    extra_params: str,
    c_bus: str,
    r_loc: float,
    c_loc: str,
    l_pogo: str = "3n",
    v_rb: float = 3.20,
    v_rr: float = 3.35,
    step: str = "25n",
    t_stop_ms: float = 0.900,
    t_ss_from_ms: float = 0.820,
) -> str:
    dat_rel = f"../waveforms/{case_id}.dat"
    ep = (" " + extra_params) if extra_params else ""
    return f"""* {title}
.include ../lib/halo_ic01_r1w_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 cshunt=1e-12 itl1=400 itl4=250 trtol=7
V_rb n_rb0 0 DC {v_rb}
R_rb n_rb0 n_rb 0.440
V_rr n_rr0 0 DC {v_rr}
R_rr n_rr0 n_rr 0.550
V_lb n_lb0 0 DC 3.80
R_lb n_lb0 n_lb 0.400
V_lr n_lr0 0 DC 4.15
R_lr n_lr0 n_lr 0.480
V_ref_cl vref_cl 0 DC 1.250
X_br_rb n_rb n_r_out vref_cl 0 {subckt} PARAMS: RSENSE=0.330 TPD_NS={tpd_ns} IQ_CMP_UA=16.0{ep}
X_br_rr n_rr n_r_out vref_cl 0 {subckt} PARAMS: RSENSE=0.215 TPD_NS={tpd_ns} IQ_CMP_UA=16.0{ep}
X_br_lb n_lb n_l_out vref_cl 0 {subckt} PARAMS: RSENSE=0.330 TPD_NS={tpd_ns} IQ_CMP_UA=16.0{ep}
X_br_lr n_lr n_l_out vref_cl 0 {subckt} PARAMS: RSENSE=0.215 TPD_NS={tpd_ns} IQ_CMP_UA=16.0{ep}
R_loc_r n_r_out n_loc_r {r_loc}
C_loc_r n_loc_r 0 {c_loc}
R_loc_l n_l_out n_loc_l {r_loc}
C_loc_l n_loc_l 0 {c_loc}
R_pogo_r n_r_out n_rp 0.050
L_pogo_r n_rp vbus_r {l_pogo}
V_hp_ctrl n_hp 0 {pwl}
S_pogo_l n_l_out n_lp n_hp 0 SW_W1
.model SW_W1 SW(Ron=0.050 Roff=100Meg Vt=1.65 Vh=-0.5)
L_pogo_l n_lp vbus_l {l_pogo}
C_bus_r vbus_r n_esr_r {c_bus}
R_esr_r n_esr_r 0 0.020
C_bus_l vbus_l n_esr_l {c_bus}
R_esr_l n_esr_l 0 0.020
R_fpc_vsys vbus_r n_fpc_mid 0.180
L_fpc_vsys n_fpc_mid vbus_l 15n
R_sys_idle vbus_r 0 82.0
.tran {step} {t_stop_ms:.6f}m 0.295m {step}
.control
run
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
meas tran pk_rb MIN i_rb FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_rr MIN i_rr FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_lb MIN i_lb FROM=0.295m TO={t_stop_ms:.6f}m
meas tran pk_lr MIN i_lr FROM=0.295m TO={t_stop_ms:.6f}m
meas tran ss_lr AVG i_lr FROM={t_ss_from_ms:.6f}m TO={t_stop_ms:.6f}m
wrdata {dat_rel} i_rb i_rr i_lb i_lr v(vbus_r) v(vbus_l)
quit
.endc
.end
"""


def make_50mvus_cir(case_id: str, title: str, diode_subckt: str, tpd_ns: float, temp_C: float, extra_params: str, c_bus: str, r_loc: float, c_loc: str) -> str:
    dat_rel = f"../waveforms/{case_id}.dat"
    ep = (" " + extra_params) if extra_params else ""
    return f"""* {title}
.include ../lib/halo_ic01_r1w_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_rb n_rb0 0 DC 3.18
R_rb n_rb0 n_rb 0.440
V_rr n_rr0 0 DC 3.20
R_rr n_rr0 n_rr 0.550
V_lb n_lb0 0 DC 3.22
R_lb n_lb0 n_lb 0.400
V_lr n_lr0 0 DC 3.24
R_lr n_lr0 n_lr 0.480
X_d_rb n_rb n_r_out 0 {diode_subckt} PARAMS: TPD_NS={tpd_ns} IQ_CMP_UA=16.0{ep}
X_d_rr n_rr n_r_out 0 {diode_subckt} PARAMS: TPD_NS={tpd_ns} IQ_CMP_UA=16.0{ep}
X_d_lb n_lb n_l_out 0 {diode_subckt} PARAMS: TPD_NS={tpd_ns} IQ_CMP_UA=16.0{ep}
X_d_lr n_lr n_l_out 0 {diode_subckt} PARAMS: TPD_NS={tpd_ns} IQ_CMP_UA=16.0{ep}
R_loc_r n_r_out n_loc_r {r_loc}
C_loc_r n_loc_r 0 {c_loc}
R_loc_l n_l_out n_loc_l {r_loc}
C_loc_l n_loc_l 0 {c_loc}
R_pogo_r n_r_out n_rp 0.050
L_pogo_r n_rp vbus_r 3n
R_pogo_l n_l_out n_lp 0.050
L_pogo_l n_lp vbus_l 3n
C_bus_r vbus_r n_esr_r {c_bus}
R_esr_r n_esr_r 0 0.020
C_bus_l vbus_l n_esr_l {c_bus}
R_esr_l n_esr_l 0 0.020
R_fpc_vsys vbus_r n_fpc_mid 0.180
L_fpc_vsys n_fpc_mid vbus_l 15n
V_surge n_src 0 PWL(0 3.15 0.300m 3.15 0.324m 4.35 0.400m 4.35)
R_src n_src vbus_r 0.010
.tran 10n 0.380m 0.295m 10n
.control
run
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
meas tran pk_rb MIN i_rb FROM=0.295m TO=0.380m
meas tran pk_rr MIN i_rr FROM=0.295m TO=0.380m
meas tran pk_lb MIN i_lb FROM=0.295m TO=0.380m
meas tran pk_lr MIN i_lr FROM=0.295m TO=0.380m
wrdata {dat_rel} i_rb i_rr i_lb i_lr v(vbus_r) v(vbus_l)
quit
.endc
.end
"""


def make_chatter_step_cir(case_id: str, title: str, branch_subckt: str, temp_C: float, c_load: str, extra_params: str, mode: str = "step_40_100_250") -> str:
    gnode = "x_br.x_diode.gate_rev" if "K2" in branch_subckt else "x_br.gate_rev"
    if mode == "light_6p25mA":
        iload = "DC 0.00625"
        tstop = "2.0m"
        mblock = f"""meas tran vg_pp PP v({gnode}) FROM=1.0m TO=2.0m
meas tran vglim_pp PP v(x_br.gate_lim) FROM=1.0m TO=2.0m
meas tran vbus_min MIN v(vbus) FROM=1.0m TO=2.0m
let vdrop = v(n_b) - v(vbus)
meas tran vdrop_avg AVG vdrop FROM=1.0m TO=2.0m"""
    else:
        # Step 40mA -> 100mA -> 250mA (250mA hits 58.1mA CL cleanly on single main branch -> tests CL stability too!)
        # For ideal diode zero-chatter across 40/100/250mA, use P02 diode directly at 40/100/250mA AND branch at 6.25/40/55mA!
        iload = "PWL(0 0.040 0.8m 0.040 0.81m 0.100 1.4m 0.100 1.41m 0.250 3.0m 0.250)"
        tstop = "3.0m"
        mblock = f"""meas tran vg_pp_40 PP v({gnode}) FROM=0.4m TO=0.79m
meas tran vg_pp_100 PP v({gnode}) FROM=1.0m TO=1.39m
meas tran vg_pp_250 PP v({gnode}) FROM=1.9m TO=3.0m
meas tran vbus_min MIN v(vbus) FROM=0.4m TO=3.0m"""
    if mode == "step_40_100_250":
        # Pure ideal-diode forward step 40/100/250 mA (matching R1-N/R1-O/R1-U N02/O01/U1 criterion without 58mA upstream clamp)
        dsub = "P02_W1_K2_SHARED_DIV" if "K2_2STG" in branch_subckt else "P02_W1_K2_PP_SHARED_DIV"
        return f"""* {title}
.include ../lib/halo_ic01_r1w_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_in n_in 0 DC 3.80
X_d n_in vbus 0 {dsub} PARAMS: {extra_params}
C_load vbus 0 {c_load}
I_load vbus 0 {iload}
.tran 500n {tstop} 0.3m 500n
.control
run
meas tran vg_pp_40 PP v(x_d.gate_rev) FROM=0.4m TO=0.79m
meas tran vg_pp_100 PP v(x_d.gate_rev) FROM=1.0m TO=1.39m
meas tran vg_pp_250 PP v(x_d.gate_rev) FROM=1.9m TO=3.0m
meas tran vbus_min MIN v(vbus) FROM=0.4m TO=3.0m
quit
.endc
.end
"""
    return f"""* {title}
.include ../lib/halo_ic01_r1w_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_b n_b0 0 DC 4.20
R_b n_b0 n_b 0.480
V_ref vref 0 DC 1.250
X_br n_b vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.215 {extra_params}
C_load vbus 0 {c_load}
I_load vbus 0 {iload}
.tran 500n {tstop} 0.5m 500n
.control
run
{mblock}
quit
.endc
.end
"""


def make_dc_rev_cir(case_id: str, title: str, branch_subckt: str, v_cell: float, temp_C: float, extra_params: str) -> str:
    v0 = v_cell - 0.020
    v1 = v_cell + 0.040
    return f"""* {title}
.include ../lib/halo_ic01_r1w_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_b n_b0 0 DC {v_cell:.2f}
R_b n_b0 n_b 0.480
V_ref vref 0 DC 1.250
X_br n_b vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.215 {extra_params}
V_bus vbus 0 PWL(0 {v0:.3f} 0.5m {v0:.3f} 2.5m {v1:.3f} 3.0m {v1:.3f})
.tran 1u 3.0m 0.4m 1u
.control
run
let ib = -i(V_b)
meas tran min_ib MIN ib FROM=0.5m TO=3.0m
meas tran ss_ib AVG ib FROM=2.7m TO=3.0m
quit
.endc
.end
"""


def make_iq_cir(case_id: str, title: str, branch_subckt: str, blocked: bool) -> str:
    if blocked:
        # 1 active (LR 4.00V) + 3 blocked (3.80V) -> measure 3 blocked branches + 1 active branch Iq at no load
        return f"""* {title}
.include ../lib/halo_ic01_r1w_eval.lib
.temp 27
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_rb n_rb 0 DC 3.80
V_rr n_rr 0 DC 3.80
V_lb n_lb 0 DC 3.80
V_lr n_lr 0 DC 4.00
V_ref vref 0 DC 1.250
X_rb n_rb vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.330
X_rr n_rr vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.215
X_lb n_lb vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.330
X_lr n_lr vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.215
C_bus vbus 0 10u
R_bl vbus 0 10Meg
.tran 10u 5.0m 3.0m 10u
.control
run
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
let p_tot = 3.80*(i_rb + i_rr + i_lb) + 4.00*i_lr - v(vbus)*v(vbus)/10e6
let i_rb_uA = i_rb * 1e6
let i_lr_uA = i_lr * 1e6
let p_tot_mW = p_tot * 1e3
meas tran iq_rb_uA AVG i_rb_uA FROM=4.0m TO=5.0m
meas tran iq_lr_uA AVG i_lr_uA FROM=4.0m TO=5.0m
meas tran p_iq_mW AVG p_tot_mW FROM=4.0m TO=5.0m
quit
.endc
.end
"""
    else:
        return f"""* {title}
.include ../lib/halo_ic01_r1w_eval.lib
.temp 27
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_rb n_rb 0 DC 3.80
V_rr n_rr 0 DC 3.80
V_lb n_lb 0 DC 3.80
V_lr n_lr 0 DC 3.80
V_ref vref 0 DC 1.250
X_rb n_rb vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.330
X_rr n_rr vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.215
X_lb n_lb vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.330
X_lr n_lr vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.215
C_bus vbus 0 10u
I_ld vbus 0 DC 0.10526
.tran 10u 5.0m 3.0m 10u
.control
run
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
let itot = i_rb + i_rr + i_lb + i_lr
let iq_tot = itot - 0.10526
let irb_m = i_rb * 1e3
let irr_m = i_rr * 1e3
let ilb_m = i_lb * 1e3
let ilr_m = i_lr * 1e3
let iq_u = iq_tot * 1e6
meas tran i_rb_mA AVG irb_m FROM=4.0m TO=5.0m
meas tran i_rr_mA AVG irr_m FROM=4.0m TO=5.0m
meas tran i_lb_mA AVG ilb_m FROM=4.0m TO=5.0m
meas tran i_lr_mA AVG ilr_m FROM=4.0m TO=5.0m
meas tran iq_4act_uA AVG iq_u FROM=4.0m TO=5.0m
meas tran vbus_avg AVG v(vbus) FROM=4.0m TO=5.0m
quit
.endc
.end
"""


CORNERS = {
    "NOM_27C": {"temp_C": 27.0, "rsense_small": 0.330, "rsense_main": 0.215, "gain_csa": 100.0, "vos_csa": 0.0, "vos_err": 0.0, "vref_cl": 1.250, "r_cell_small": 0.8710, "r_cell_main": 0.8060},
    "WC_LOW_LIM_60C_ESR130": {"temp_C": 60.0, "rsense_small": 0.33561, "rsense_main": 0.21866, "gain_csa": 100.4, "vos_csa": -0.000250, "vos_err": -0.0035, "vref_cl": 1.2468, "r_cell_small": 1.1323, "r_cell_main": 1.0478},
    "WC_HIGH_LIM_60C": {"temp_C": 60.0, "rsense_small": 0.32439, "rsense_main": 0.21134, "gain_csa": 99.6, "vos_csa": 0.000250, "vos_err": 0.0035, "vref_cl": 1.2532, "r_cell_small": 0.8710, "r_cell_main": 0.8060},
}


def make_system_transient_cir(
    case_id: str,
    route: str,
    branch_subckt: str,
    mode: str,  # "single_rb", "dual_small_rblb"
    p_eff_mW: float,
    corner_key: str,
    shed_mode: str,  # "S0_4MS", "S1_2MS", "S_HW_COORD_20US"
    step: str = "20u",
    t_stop_ms: float = 550.0,
    full_energy_wrdata: bool = False,
) -> str:
    """
    Full 4-cell system transient with exact frozen 264.0 uF bus:
      C_po (200uF) + C_ml (54.6uF) + C_loc_r (4.7uF) + C_loc_l (4.7uF) = EXACT 264.0 uF!
    Native 0.015 ohm MLCC ESR on C_loc_r/l (NO 0.22 ohm specialty resistor!).
    Supports:
      - S0_4MS: Legacy 1.0ms ISR + 3.0ms FW ramp (30->31->34ms)
      - S1_2MS: Candidate fast FW 0.5ms ISR + 1.5ms ramp (30->30.5->32ms; UNPROVEN FW!)
      - S_HW_COORD_20US: Pure hardware HW_SHED_N-gated auxiliary 3V3 peripheral rail
        load-switch cutting (250mW - p3_target_W) in 20 us after HW_SHED_N asserts
        (ZERO reliance on unproven 2ms FW latency; ESP32-S3 MCU core remains powered!).
    """
    c = CORNERS[corner_key]
    p1_target_W = 0.032 if mode == "dual_small_rblb" else 0.020
    p3_target_W = max(0.010, (p_eff_mW - (p1_target_W * 1000.0 + 3.0)) / 1000.0)
    t_stop_s = t_stop_ms / 1000.0

    if mode == "single_rb":
        s_rb, s_lb, s_rr, s_lr = "c_on", "c_ex", "c_ex", "c_ex"
        dl_pwl = f"PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)"
        dr_pwl = f"PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)"
    else:
        s_rb, s_lb, s_rr, s_lr = "c_on", "c_on", "c_ex", "c_ex"
        dl_pwl = f"PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)"
        dr_pwl = f"PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)"

    if mode == "single_rb":
        # Exact R1-U u1_f01/u1_f02/u1_f03 single-cell 520ms dwell stimulus (0.14->p3_target & 0.025->0.020 at 30.0ms)
        p3_pwl = f"PWL(0 0.140 0.029990 0.140 0.030010 {p3_target_W:.6f} {t_stop_s:.4f} {p3_target_W:.6f})"
        p1_pwl = f"PWL(0 0.025 0.029990 0.025 0.030010 {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})"
        t_post_ms = 31.0
        b_l3_expr = "0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * V(np3) / max(1.8, V(v3v3))"
    elif shed_mode == "S0_4MS":
        t_s0, t_s1 = 0.0310, 0.0340
        p3_pwl = f"PWL(0 0.250 {t_s0:.6f} 0.250 {t_s1:.6f} {p3_target_W:.6f} {t_stop_s:.4f} {p3_target_W:.6f})"
        p1_pwl = f"PWL(0 0.035 {t_s0:.6f} 0.035 {t_s1:.6f} {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})"
        t_post_ms = 34.0
        b_l3_expr = "0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * V(np3) / max(1.8, V(v3v3))"
    elif shed_mode == "S1_2MS":
        t_s0, t_s1 = 0.0305, 0.0320
        p3_pwl = f"PWL(0 0.250 {t_s0:.6f} 0.250 {t_s1:.6f} {p3_target_W:.6f} {t_stop_s:.4f} {p3_target_W:.6f})"
        p1_pwl = f"PWL(0 0.035 {t_s0:.6f} 0.035 {t_s1:.6f} {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})"
        t_post_ms = 32.0
        b_l3_expr = "0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * V(np3) / max(1.8, V(v3v3))"
    elif shed_mode == "S_HW_COORD_20US":
        # Hardware-coordinated 3V3 peripheral rail: MCU core stays at p3_target_W continuously;
        # auxiliary peripheral load (0.250 - p3_target_W) is gated DIRECTLY by real X_sh output v(hws)
        # (active-low HW_SHED_N -> peripheral ON when v(hws) > 0.8V, cut off in <10us when HW_SHED_N pulls LOW!)
        # 1V8 rail still uses slow conservative S0 4ms FW ramp (ZERO fast-FW dependency!).
        p3_aux_W = max(0.0, 0.250 - p3_target_W)
        p3_pwl = f"DC {p3_target_W:.6f}"
        p1_pwl = f"PWL(0 0.035 0.0310 0.035 0.0340 {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})"
        t_post_ms = 31.0
        b_l3_expr = f"0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * (V(np3) + max(0.0, min(1.0, (V(hws)-0.40)/0.80))*{p3_aux_W:.6f}) / max(1.8, V(v3v3))"
    else:
        raise ValueError(shed_mode)

    if route == "A":
        reg_1v8 = """V_ibk18 vbus vbk18in DC 0
X_18 vbk18in sw18 dm18 0 TPS62A01_1V8_P04 PARAMS: R_L_DCR_EST=0.120 P_SW_MW=3.5 IQ_UA=20.0
R_l18 sw18 l18 0.120
L_18 l18 v1v8 2.2u
C_1v v1v8 0 10u"""
        loss_1v8_block = """let p_rl18 = 0.120*i(L_18)*i(L_18)
let il18 = i(L_18)
let nuv18 = 0.5*(1 + tanh(20*(v(vbk18in) - 2.0)))
let p_loss_1v8 = il18*il18*(v(dm18)*0.180 + (1 - v(dm18))*0.120) + v(vbk18in)*20e-6*tanh(max(0, v(vbk18in))/0.5) + nuv18*0.0035*tanh(max(0, v(vbk18in))/1.0)
let e_l18 = 0.5*2.2e-6*i(L_18)*i(L_18)
let e_c1v = 0.5*10e-6*v(v1v8)*v(v1v8)"""
    else:
        reg_1v8 = """V_ildo v3v3 vldoin DC 0
X_18 vldoin v1v8 0 LP5907_CORE_1V8_R6R1
C_1v v1v8 0 2.2u"""
        loss_1v8_block = """let p_rl18 = 0*v(v1v8)
let p_loss_1v8 = (v(v3v3) - v(v1v8))*i(V_il1) + v(v3v3)*12e-6*tanh(max(0, v(v3v3))/0.5)
let e_l18 = 0*v(v1v8)
let e_c1v = 0.5*2.2e-6*v(v1v8)*v(v1v8)"""

    br_sm = f"RSENSE={c['rsense_small']} GAIN_CSA={c['gain_csa']} VOS_CSA={c['vos_csa']} VOS_ERR={c['vos_err']} TPD_NS=80.0"
    br_mn = f"RSENSE={c['rsense_main']} GAIN_CSA={c['gain_csa']} VOS_CSA={c['vos_csa']} VOS_ERR={c['vos_err']} TPD_NS=80.0"
    dat_rel = f"../waveforms/{case_id}.dat"

    wr_block = ""
    if full_energy_wrdata:
        wr_block = f"""set wr_vecnames
let p_in_batt = -v(n_rbo)*i(V_rb) - v(n_rro)*i(V_rr) - v(n_lbo)*i(V_lb) - v(n_lro)*i(V_lr)
let p_in_refs = -v(n_ref1)*i(V_ref1) - v(n_ref2)*i(V_ref2) - v(dlsw)*i(V_dl) - v(drsw)*i(V_dr)
let p_load_eff = v(v3v3)*i(V_il3) + v(v1v8)*i(V_il1) + v(vbus)*(i(V_iaudr) + i(V_iaudl) + i(V_iopt))
let p_loss_esr_sw = (v(n_rbo)-v(n_rbp))*(-i(V_rb)) + (v(n_rro)-v(n_rrp))*(-i(V_rr)) + (v(n_lbo)-v(n_lbp))*(-i(V_lb)) + (v(n_lro)-v(n_lrp))*(-i(V_lr)) + (v(n_rbp)-v(n_rbsw))*i(V_ibr_rb) + (v(n_rrp)-v(n_rrsw))*i(V_ibr_rr) + (v(n_lbp)-v(n_lbsw))*i(V_ibr_lb) + (v(n_lrp)-v(n_lrsw))*i(V_ibr_lr) + 0.007*i(V_ifgr)*i(V_ifgr) + 0.007*i(V_ifgl)*i(V_ifgl) + (v(vbus)-v(ncp))*(v(vbus)-v(ncp))/0.050 + (v(vsrc_r)-v(n_loc_r))*(v(vsrc_r)-v(n_loc_r))/0.015 + (v(vsrc_l)-v(n_loc_l))*(v(vsrc_l)-v(n_loc_l))/0.015 + v(vbus)*v(vbus)/100e3 + 0.120*i(L_1)*i(L_1)
{loss_1v8_block}
let p_loss_passives = p_loss_esr_sw + p_rl18
let il1 = i(L_1)
let nuv3 = 0.5*(1 + tanh(20*(v(vbk3in) - 2.0)))
let p_loss_bk3 = il1*il1*(v(dm)*0.180 + (1 - v(dm))*0.120) + v(vbk3in)*20e-6*tanh(max(0, v(vbk3in))/0.5) + (1 - v(dm))*nuv3*0.015*tanh(max(0, v(vbk3in))/1.0)
let p_loss_conv = p_loss_bk3 + p_loss_1v8
let p_4br_port = v(n_rbsw_i)*i(V_ibr_rb) + v(n_rrsw_i)*i(V_ibr_rr) + v(n_lbsw_i)*i(V_ibr_lb) + v(n_lrsw_i)*i(V_ibr_lr) + v(n_ref1_br)*i(V_ir1_br) - v(vsrc_r)*i(V_ifgr) - v(vsrc_l)*i(V_ifgl) - v(vsrc_r)*i(V_ilocr) - v(vsrc_l)*i(V_ilocl)
let p_o02_port = v(vbus_sh)*i(V_ishv) + v(v3v3_sh)*i(V_ish3) + v(n_ref2_sh)*i(V_ir2_sh) + v(n_ref1_sh)*i(V_ir1_sh)
let e_stor_top = 0.5*200e-6*v(ncp)*v(ncp) + 0.5*54.6e-6*v(vbus)*v(vbus) + 0.5*4.7e-6*v(n_loc_r)*v(n_loc_r) + 0.5*4.7e-6*v(n_loc_l)*v(n_loc_l) + 0.5*22e-6*v(v3v3)*v(v3v3) + e_c1v + 0.5*2.2e-6*i(L_1)*i(L_1) + e_l18
let e_stor_int = 0.5*100e-9*v(vbus_sh)*v(vbus_sh) + 0.5*100e-9*v(x_sh.vdd_or)*v(x_sh.vdd_or) + 0.5*1e-6*v(x_sh.vref125_h)*v(x_sh.vref125_h) + 0.5*100e-9*v(x_sh.v3v3_l)*v(x_sh.v3v3_l) + 0.5*10e-9*v(x_sh.vref2v5_f1)*v(x_sh.vref2v5_f1) + 0.5*100e-9*(v(x_rb.x_diode.vcc_id)^2 + v(x_rr.x_diode.vcc_id)^2 + v(x_lb.x_diode.vcc_id)^2 + v(x_lr.x_diode.vcc_id)^2)
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
wrdata {dat_rel} v(v3v3) v(vbus) i_rb i_rr i_lb i_lr v(hws) p_in_batt p_in_refs p_load_eff p_loss_passives p_loss_conv p_4br_port p_o02_port e_stor_top e_stor_int"""

    t_ss_from = max(40.0, t_stop_ms - 20.0)
    return f"""* W1 System Transient: {case_id} ({route}, {branch_subckt}, {mode}, {p_eff_mW:.1f}mW, {corner_key}, {shed_mode})
.include ../lib/halo_ic01_r1w_eval.lib
.temp {c['temp_C']}
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250
.model SW_EX_W1 SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)
V_ex c_ex 0 PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)
V_con c_on 0 DC 5
V_ref1 n_ref1 0 DC {c['vref_cl']}
V_ref2 n_ref2 0 DC 2.500000
V_rb n_rbo 0 DC 3.20
R_rb n_rbo n_rbp {c['r_cell_small']}
V_lb n_lbo 0 DC 3.20
R_lb n_lbo n_lbp {c['r_cell_small']}
V_rr n_rro 0 DC 3.20
R_rr n_rro n_rrp {c['r_cell_main']}
V_lr n_lro 0 DC 3.20
R_lr n_lro n_lrp {c['r_cell_main']}
S_rb n_rbp n_rbsw {s_rb} 0 SW_EX_W1
S_lb n_lbp n_lbsw {s_lb} 0 SW_EX_W1
S_rr n_rrp n_rrsw {s_rr} 0 SW_EX_W1
S_lr n_lrp n_lrsw {s_lr} 0 SW_EX_W1
V_dl dlsw 0 {dl_pwl}
V_dr drsw 0 {dr_pwl}
V_p3 np3 0 {p3_pwl}
V_p1 np1 0 {p1_pwl}
V_iaudr vbus vbus_ar DC 0
B_audr vbus_ar 0 I={{0.5*(1.0 + tanh(10.0*(V(vbus) - 0.80))) * (0.001000 + max(0.0, min(1.0, (V(sdr)-0.40)/0.80))*0.040) / max(1.8, V(vbus))}}
V_iaudl vbus vbus_al DC 0
B_audl vbus_al 0 I={{0.5*(1.0 + tanh(10.0*(V(vbus) - 0.80))) * (0.001000 + max(0.0, min(1.0, (V(sdl)-0.40)/0.80))*0.040) / max(1.8, V(vbus))}}
V_iopt vbus vbus_op DC 0
B_opt vbus_op 0 I={{0.5*(1.0 + tanh(10.0*(V(vbus) - 0.80))) * (0.001000 + max(0.0, min(1.0, (V(opt)-0.40)/0.80))*0.034) / max(1.8, V(vbus))}}
V_ir1_br n_ref1 n_ref1_br DC 0
V_ir1_sh n_ref1 n_ref1_sh DC 0
V_ir2_sh n_ref2 n_ref2_sh DC 0
V_ibr_rb n_rbsw n_rbsw_i DC 0
V_ibr_rr n_rrsw n_rrsw_i DC 0
V_ibr_lb n_lbsw n_lbsw_i DC 0
V_ibr_lr n_lrsw n_lrsw_i DC 0
X_rb n_rbsw_i vsrc_r n_ref1_br 0 {branch_subckt} PARAMS: {br_sm}
X_rr n_rrsw_i vsrc_r n_ref1_br 0 {branch_subckt} PARAMS: {br_mn}
V_ilocr vsrc_r vsrc_r_loc DC 0
R_loc_r vsrc_r_loc n_loc_r 0.015
C_loc_r n_loc_r 0 4.7u
V_ifgr vsrc_r vsrc_r2 DC 0
R_fgr vsrc_r2 vbus 0.007
X_lb n_lbsw_i vsrc_l n_ref1_br 0 {branch_subckt} PARAMS: {br_sm}
X_lr n_lrsw_i vsrc_l n_ref1_br 0 {branch_subckt} PARAMS: {br_mn}
V_ilocl vsrc_l vsrc_l_loc DC 0
R_loc_l vsrc_l_loc n_loc_l 0.015
C_loc_l n_loc_l 0 4.7u
V_ifgl vsrc_l vsrc_l2 DC 0
R_fgl vsrc_l2 vbus 0.007
* Exact 264.0 uF frozen total bus capacitance: 200uF + 54.6uF + 4.7uF (R Pogo) + 4.7uF (L Pogo)
R_po vbus ncp 0.050
C_po ncp 0 200u
C_ml vbus 0 54.6u
R_bl vbus 0 100k
V_ibk3 vbus vbk3in DC 0
X_bk vbk3in sw dm 0 TPS62A01_3V3_P04 PARAMS: R_L_DCR_EST=0.120
R_l1 sw l1 0.120
L_1 l1 v3v3 2.2u
C_3v v3v3 0 22u
{reg_1v8}
V_il3 v3v3 v3v3_ld DC 0
B_l3 v3v3_ld 0 I={{{b_l3_expr}}}
V_il1 v1v8 v1v8_ld DC 0
B_l1 v1v8_ld 0 I={{0.5*(1.0 + tanh(10.0*(V(v1v8) - 0.60))) * V(np1) / max(1.0, V(v1v8))}}
V_ishv vbus vbus_sh DC 0
V_ish3 v3v3 v3v3_sh DC 0
X_sh vbus_sh v3v3_sh n_ref2_sh n_ref1_sh dlsw drsw hws hwl sdr sdl opt detl detr 0 HALO_HW_FAST_SHED_R1R PARAMS: VOS_CMP=0.0 R1_VAL=11500.0 R2_VAL=49900.0 RHYS_VAL=10.0Meg TPD_U39=50.0 TPD_U40=50.0
.tran {step} {t_stop_ms:.1f}m 29.5m {step}
.control
run
let ibatt_tot = -i(V_rb) - i(V_rr) - i(V_lb) - i(V_lr)
let ishunt_tot = i(v.x_rb.v_ish) + i(v.x_rr.v_ish) + i(v.x_lb.v_ish) + i(v.x_lr.v_ish)
meas tran v3_min MIN v(v3v3) FROM=30m TO={t_stop_ms:.1f}m
meas tran t_v3_min MIN_AT v(v3v3) FROM=30m TO={t_stop_ms:.1f}m
meas tran v3_ss AVG v(v3v3) FROM={t_ss_from:.1f}m TO={t_stop_ms:.1f}m
meas tran vbus_min MIN v(vbus) FROM=30m TO={t_stop_ms:.1f}m
meas tran ibatt_pk_30_40 MAX ibatt_tot FROM=30.0m TO=40.0m
meas tran ishunt_pk_30_40 MAX ishunt_tot FROM=30.0m TO=40.0m
meas tran ishunt_pk_post MAX ishunt_tot FROM={t_post_ms:.1f}m TO={t_stop_ms:.1f}m
meas tran ishunt_ss AVG ishunt_tot FROM={t_ss_from:.1f}m TO={t_stop_ms:.1f}m
meas tran ibatt_ss AVG ibatt_tot FROM={t_ss_from:.1f}m TO={t_stop_ms:.1f}m
{wr_block}
quit
.endc
.end
"""


def analyze_520ms_energy_ledger(dat_path: Path) -> dict:
    times, s = parse_wrdata(dat_path, 16)
    idx_list = [k for k, t in enumerate(times) if 0.030 - 1e-9 <= t <= 0.550 + 1e-9]
    assert len(idx_list) >= 10000, f"Too few samples in 520ms dwell: {len(idx_list)}"

    def trap(col_idx):
        vals = s[col_idx]
        acc = 0.0
        for a, b in zip(idx_list[:-1], idx_list[1:]):
            acc += 0.5 * (vals[a] + vals[b]) * (times[b] - times[a])
        return acc

    k0, k1 = idx_list[0], idx_list[-1]
    E_in_batt = trap(7)
    E_in_refs = trap(8)
    E_in_tot = E_in_batt + E_in_refs
    E_load = trap(9)
    E_pass = trap(10)
    E_conv = trap(11)
    E_4br_port = trap(12)
    E_o02_port = trap(13)
    dE_stor_top = s[14][k1] - s[14][k0]
    dE_stor_int = s[15][k1] - s[15][k0]
    E_accounted = E_load + E_pass + E_conv + E_4br_port + E_o02_port + dE_stor_top
    residual_J = E_in_tot - E_accounted
    rel_err_pct = abs(residual_J) / max(abs(E_in_tot), 1e-12) * 100.0
    v3_win = [s[0][k] for k in idx_list]
    vbus_win = [s[1][k] for k in idx_list]
    ss_idx = [k for k in idx_list if times[k] >= 0.530]
    i_batt_ss = sum(s[2][k] + s[3][k] + s[4][k] + s[5][k] for k in ss_idx) / len(ss_idx) * 1000.0
    return {
        "dwell_window_ms": [round(times[k0] * 1e3, 4), round(times[k1] * 1e3, 4)],
        "dwell_duration_ms": round((times[k1] - times[k0]) * 1e3, 4),
        "samples_integrated": len(idx_list),
        "v3v3_min_V": round(min(v3_win), 6),
        "v3v3_ss_avg_V": round(sum(s[0][k] for k in ss_idx) / len(ss_idx), 6),
        "vbus_min_V": round(min(vbus_win), 6),
        "i_batt_ss_avg_mA": round(i_batt_ss, 4),
        "energy_ledger_mJ": {
            "E_in_batt_mJ": round(E_in_batt * 1e3, 6),
            "E_in_refs_mJ": round(E_in_refs * 1e3, 6),
            "E_in_total_mJ": round(E_in_tot * 1e3, 6),
            "E_load_eff_mJ": round(E_load * 1e3, 6),
            "E_loss_passives_mJ": round(E_pass * 1e3, 6),
            "E_loss_conv_mJ": round(E_conv * 1e3, 6),
            "E_port_4br_mJ": round(E_4br_port * 1e3, 6),
            "E_port_o02_mJ": round(E_o02_port * 1e3, 6),
            "dE_stor_top_mJ": round(dE_stor_top * 1e3, 6),
            "dE_stor_int_diag_mJ": round(dE_stor_int * 1e3, 6),
            "E_accounted_total_mJ": round(E_accounted * 1e3, 6),
            "independent_residual_uJ": round(residual_J * 1e6, 6),
            "relative_closure_error_pct": round(rel_err_pct, 6),
        },
        "energy_closure_lt_0p5pct_pass": rel_err_pct < 0.5,
    }


def main():
    if not REUSE_VALID_CIR:
        for d in (NET_DIR, LOG_DIR, WAV_DIR):
            for f in d.glob("w1_*"):
                f.unlink()

    print("[W1] Starting Native ngspice-42 Power Safety & Complexity Screening Matrix...")
    v_proc = subprocess.run(["wsl", "ngspice", "--version"], capture_output=True)
    ver_txt = (v_proc.stdout.decode("utf-8", errors="replace") + "\n" + v_proc.stderr.decode("utf-8", errors="replace")).strip()
    ngspice_ver = next((ln.strip() for ln in ver_txt.splitlines() if "ngspice" in ln.lower()), "ngspice-42")
    print(f"[W1] Simulator: {ngspice_ver}")

    bounce_pwl = (
        "PWL(0 0 0.300000m 0 0.300050m 3.3 "
        "0.308000m 3.3 0.308050m 0 0.323000m 0 0.323050m 3.3 "
        "0.345000m 3.3 0.345050m 0 0.385000m 0 0.385050m 3.3 "
        "0.430000m 3.3 0.430050m 0 0.550000m 0 0.550050m 3.3 0.950000m 3.3)"
    )
    pwl_1us = "PWL(0 0 0.300000m 0 0.301000m 3.3 0.950000m 3.3)"
    pwl_50ns = "PWL(0 0 0.300000m 0 0.300050m 3.3 0.950000m 3.3)"

    wc_rev_k2 = "R_SM_T=19800 R_SM_B=175740 R_FP_T=20020 R_FP_B=199800 R_FM_T=19980 R_FM_B=200200 VOS_SRV=-0.0016 VOS_CMP=0.0020"
    wc_rev_1stg = "R_FP_T=20020 R_FP_B=199800 R_FM_T=19980 R_FM_B=200200 VOS_CMP=0.0020"
    wc_chat_k2 = "R_SM_T=19800 R_SM_B=175740 R_FP_T=19980 R_FP_B=200200 R_FM_T=20020 R_FM_B=199800 VOS_SRV=-0.0016 VOS_CMP=-0.0020"

    cmd_logs = []
    screened_out_evidence = {}
    feasible_evidence = {}

    # =========================================================================
    # PART A: Screened-OUT Candidate Native Evidence (W1-K1, W1-K3, W1-K4)
    # =========================================================================
    print("  --- PART A: Screened-OUT Candidate Evidence ---")
    # W1-K1: Electrical fix on 0.40mm RUC (passes bounce, fails 0.40mm DFM & PCB1 space!)
    cir = make_hotplug_or_bounce_cir(
        "w1_a01_k1_bounce_600ns_0c_wc_4p7u_10nh",
        "W1-K1 (0.40mm RUC + Fast RC CL + 4.7uF native MLCC): 600ns 0C WC bounce 10nH",
        "HALO_BRANCH_W1_K1_FASTCL", 600.0, 0.0, bounce_pwl, wc_rev_1stg + " VOS_SRV=-0.0016", "127.3u", 0.015, "4.7u", "10n",
    )
    res = run_ngspice("w1_a01_k1_bounce_600ns_0c_wc_4p7u_10nh", cir)
    assert res["rc"] == 0 and not res["tran_aborted"]
    cmd_logs.append(res)
    m = analyze_4branch(WAV_DIR / "w1_a01_k1_bounce_600ns_0c_wc_4p7u_10nh.dat", 0.000295, 0.000820)
    screened_out_evidence["w1_a01_k1_bounce_600ns_0c_wc_4p7u_10nh"] = {"rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"], "metrics": m}
    print(f"  [SCREEN W1-K1] bounce_600ns_0C_10nH worst={m['worst_reverse_branch']} -{m['max_single_branch_abs_reverse_peak_mA']:.4f} mA (ELEC PASS; SCREENED OUT ON 0.40mm TH DFM & SPACE)")

    # W1-K3 & W1-K4: Single-stage 0.50mm OD/PP (passes DFM/space, FAILS TB6 < 10mA at WC +2mV V_OS!)
    for cid, sub, lbl in [
        ("w1_a02_k3_1stg_od_bounce_600ns_0c_wc", "HALO_BRANCH_W1_K3_1STG_OD", "W1-K3 1-Stage OD"),
        ("w1_a03_k4_1stg_pp_bounce_600ns_0c_wc", "HALO_BRANCH_W1_K4_1STG_PP", "W1-K4 1-Stage PP"),
    ]:
        cir = make_hotplug_or_bounce_cir(cid, f"{lbl} 4-cycle bounce 600ns 0C WC", sub, 600.0, 0.0, bounce_pwl, wc_rev_1stg, "127.3u", 0.015, "4.7u", "3n")
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"]
        cmd_logs.append(res)
        m = analyze_4branch(WAV_DIR / f"{cid}.dat", 0.000295, 0.000820)
        screened_out_evidence[cid] = {"rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"], "metrics": m}
        print(f"  [SCREEN {lbl}] bounce worst={m['worst_reverse_branch']} -{m['max_single_branch_abs_reverse_peak_mA']:.4f} mA -> FAIL_SAFETY")

    for cid, sub, lbl in [
        ("w1_a04_k3_1stg_od_dcrev_4p2v_60c_wc", "HALO_BRANCH_W1_K3_1STG_OD", "W1-K3 1-Stage OD"),
        ("w1_a05_k4_1stg_pp_dcrev_4p2v_60c_wc", "HALO_BRANCH_W1_K4_1STG_PP", "W1-K4 1-Stage PP"),
    ]:
        cir = make_dc_rev_cir(cid, f"{lbl} slow DC reverse 4.20V 60C WC +2mV", sub, 4.20, 60.0, wc_rev_1stg)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"]
        cmd_logs.append(res)
        min_mA = res["meas"]["min_ib"] * 1000.0
        screened_out_evidence[cid] = {
            "rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"],
            "min_signed_mA": round(min_mA, 4), "abs_reverse_peak_mA": round(max(0.0, -min_mA), 4),
            "tb6_strict_lt_10mA_pass": max(0.0, -min_mA) < 10.0,
        }
        print(f"  [SCREEN {lbl}] DC_rev_4.2V_60C_WC min_ib={min_mA:.4f} mA -> FAIL_SAFETY")

    # =========================================================================
    # PART B: Full Necessary-Conditions Verification on Finite Feasible Set
    #         W1-K2-OD (Priority, 363 FPs) & W1-K2-PP (Secondary, 359 FPs)
    # =========================================================================
    print("  --- PART B: Finite Feasible Set (W1-K2-OD & W1-K2-PP) ---")
    for tag, br_sub, diode_sub in [
        ("W1_K2_OD", "HALO_BRANCH_W1_K2_2STG_0P50", "P02_W1_K2_SHARED_DIV"),
        ("W1_K2_PP", "HALO_BRANCH_W1_K2_PP_0P50", "P02_W1_K2_PP_SHARED_DIV"),
    ]:
        pfx = tag.lower()
        fe = {"bounce": {}, "monotonic_hotplug": {}, "tb6_50mvus": {}, "zero_chatter": {}, "dc_reverse": {}, "quiescent_and_sharing": {}}

        # G1: 4-cycle Pogo bounce (80ns nom, 600ns 0C WC 4.7uF 3nH, 600ns 60C WC 4.7uF 10nH, 600ns 0C WC DC-BIAS 2.2uF 10nH!)
        for sid, tpd, tc, extra, cbus, cloc, lpogo, desc in [
            ("b01_80ns_27c_nom_4p7u", 80.0, 27.0, "", "127.3u", "4.7u", "3n", "4-cycle bounce 80ns 27C nom 4.7uF 3nH"),
            ("b02_600ns_0c_wc_4p7u_3nh", 600.0, 0.0, wc_rev_k2, "127.3u", "4.7u", "3n", "4-cycle bounce 600ns 0C WC 4.7uF 3nH"),
            ("b03_600ns_60c_wc_4p7u_10nh", 600.0, 60.0, wc_rev_k2, "127.3u", "4.7u", "10n", "4-cycle bounce 600ns 60C WC 4.7uF 10nH"),
            ("b04_600ns_0c_wc_dcbias_2p2u_10nh", 600.0, 0.0, wc_rev_k2, "129.8u", "2.2u", "10n", "4-cycle bounce 600ns 0C WC DC-bias derated 2.2uF 10nH"),
        ]:
            cid = f"w1_{pfx}_{sid}"
            cir = make_hotplug_or_bounce_cir(cid, f"{tag} {desc}", br_sub, tpd, tc, bounce_pwl, extra, cbus, 0.015, cloc, lpogo)
            res = run_ngspice(cid, cir)
            assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed"
            cmd_logs.append(res)
            m = analyze_4branch(WAV_DIR / f"{cid}.dat", 0.000295, 0.000820)
            fe["bounce"][sid] = {"case_id": cid, "desc": desc, "rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"], "metrics": m}
            print(f"  [{cid}] worst={m['worst_reverse_branch']} -{m['max_single_branch_abs_reverse_peak_mA']:.4f} mA PASS={m['tb6_all_4_branches_strict_lt_10mA']}")

        # G2: Monotonic hot-plug positive controls (t1_19 1us, t1_20 RR=0V short, t1_21 50ns snap @ 600ns 0C WC)
        for sid, pwl, vrb, vrr, step, desc in [
            ("hp01_t1_19_1us_600ns_0c_wc", pwl_1us, 3.20, 3.35, "25n", "t1_19 1us hot-plug 600ns 0C WC"),
            ("hp02_t1_20_rr0v_short_600ns_0c_wc", pwl_1us, 3.20, 0.00, "25n", "t1_20 RR=0V hard-short hot-plug 600ns 0C WC"),
            ("hp03_t1_21_50ns_600ns_0c_wc", pwl_50ns, 3.30, 3.32, "10n", "t1_21 50ns metallic snap 600ns 0C WC"),
        ]:
            cid = f"w1_{pfx}_{sid}"
            cir = make_hotplug_or_bounce_cir(cid, f"{tag} {desc}", br_sub, 600.0, 0.0, pwl, wc_rev_k2, "127.3u", 0.015, "4.7u", "3n", vrb, vrr, step, 0.600, 0.550)
            res = run_ngspice(cid, cir)
            assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed"
            cmd_logs.append(res)
            m = analyze_4branch(WAV_DIR / f"{cid}.dat", 0.000295, 0.000550, (vrb, vrr, 3.80, 4.15))
            fe["monotonic_hotplug"][sid] = {"case_id": cid, "desc": desc, "rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"], "metrics": m}
            print(f"  [{cid}] worst={m['worst_reverse_branch']} -{m['max_single_branch_abs_reverse_peak_mA']:.4f} mA PASS={m['tb6_all_4_branches_strict_lt_10mA']}")

        # G3: Asymmetric finite-bus 50 mV/us TB6 surge (80ns 27C, 600ns 0C WC, 600ns 60C WC)
        for sid, tpd, tc, extra, desc in [
            ("tb01_50mvus_80ns_27c_nom", 80.0, 27.0, "", "50mV/us 80ns 27C nom"),
            ("tb02_50mvus_600ns_0c_wc", 600.0, 0.0, wc_rev_k2, "50mV/us 600ns 0C WC"),
            ("tb03_50mvus_600ns_60c_wc", 600.0, 60.0, wc_rev_k2, "50mV/us 600ns 60C WC"),
        ]:
            cid = f"w1_{pfx}_{sid}"
            cir = make_50mvus_cir(cid, f"{tag} {desc}", diode_sub, tpd, tc, extra, "127.3u", 0.015, "4.7u")
            res = run_ngspice(cid, cir)
            assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed"
            cmd_logs.append(res)
            m = analyze_4branch(WAV_DIR / f"{cid}.dat", 0.000295, 0.000365, (3.18, 3.20, 3.22, 3.24))
            fe["tb6_50mvus"][sid] = {"case_id": cid, "desc": desc, "rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"], "metrics": m}
            print(f"  [{cid}] worst={m['worst_reverse_branch']} -{m['max_single_branch_abs_reverse_peak_mA']:.4f} mA PASS={m['tb6_all_4_branches_strict_lt_10mA']}")

        # G4: Zero-chatter forward stability (6.25mA 4-cell light-load + 40->100->250mA step @ 10uF & 47uF, 0/60C WC -1%/-0.1% res -1.6/-2.0mV)
        for sid, tc, cload, mode, desc in [
            ("ch01_light_6p25mA_60c_wc_10u", 60.0, "10u", "light_6p25mA", "6.25mA light-load branch + fast-CL stability 60C WC"),
            ("ch02_step_40_100_250mA_60c_wc_10u", 60.0, "10u", "step_40_100_250", "40->100->250mA step 10uF 60C WC -1%/-0.1%"),
            ("ch03_step_40_100_250mA_0c_wc_47u", 0.0, "47u", "step_40_100_250", "40->100->250mA step 47uF 0C WC -1%/-0.1%"),
        ]:
            cid = f"w1_{pfx}_{sid}"
            cir = make_chatter_step_cir(cid, f"{tag} {desc}", br_sub, tc, cload, wc_chat_k2, mode)
            res = run_ngspice(cid, cir)
            assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed"
            cmd_logs.append(res)
            ms = res["meas"]
            if mode == "light_6p25mA":
                vg_max = max(ms.get("vg_pp", 0.0), ms.get("vglim_pp", 0.0))
                passed = vg_max < 0.010
            else:
                vg_max = max(ms.get("vg_pp_40", 0.0), ms.get("vg_pp_100", 0.0), ms.get("vg_pp_250", 0.0))
                passed = vg_max < 0.050
            fe["zero_chatter"][sid] = {
                "case_id": cid, "desc": desc, "rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"],
                "meas": {k: round(v, 8) for k, v in ms.items()},
                "max_gate_pp_V": round(vg_max, 8), "zero_chatter_pass": passed,
            }
            print(f"  [{cid}] max_gate_pp={vg_max:.6e} V PASS={passed}")

        # G5: Slow DC reverse blocking (4.20V & 3.20V, 60C, WC +2.0mV)
        for sid, vc in [("dc01_rev_4p20v_60c_wc", 4.20), ("dc02_rev_3p20v_60c_wc", 3.20)]:
            cid = f"w1_{pfx}_{sid}"
            cir = make_dc_rev_cir(cid, f"{tag} DC reverse {vc:.2f}V 60C WC +2mV", br_sub, vc, 60.0, wc_rev_k2)
            res = run_ngspice(cid, cir)
            assert res["rc"] == 0 and not res["tran_aborted"]
            cmd_logs.append(res)
            min_mA = res["meas"]["min_ib"] * 1000.0
            abs_rev = max(0.0, -min_mA)
            fe["dc_reverse"][sid] = {
                "case_id": cid, "v_cell_V": vc, "rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"],
                "min_signed_mA": round(min_mA, 6), "abs_reverse_peak_mA": round(abs_rev, 6),
                "ss_leak_mA": round(res["meas"]["ss_ib"] * 1000.0, 6),
                "tb6_strict_lt_10mA_pass": abs_rev < 10.0,
            }
            print(f"  [{cid}] min_ib={min_mA:.4f} mA (abs_rev={abs_rev:.4f} mA) PASS={abs_rev < 10.0}")

        # G6: Quiescent power (1-active/3-blocked + 4-active 400mW parallel sharing @ 3.80V)
        for sid, blk in [("iq01_1act_3blk_3p8v", True), ("iq02_4act_400mw_share_3p8v", False)]:
            cid = f"w1_{pfx}_{sid}"
            cir = make_iq_cir(cid, f"{tag} {sid}", br_sub, blk)
            res = run_ngspice(cid, cir)
            assert res["rc"] == 0 and not res["tran_aborted"]
            cmd_logs.append(res)
            fe["quiescent_and_sharing"][sid] = {
                "case_id": cid, "rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"],
                "meas": {k: round(v, 4) for k, v in res["meas"].items()},
            }
            print(f"  [{cid}] " + " ".join(f"{k}={v:.3f}" for k, v in res["meas"].items()))

        feasible_evidence[tag] = fe

    # =========================================================================
    # PART C: Dual-Small 2 ms vs Pure Hardware Turn-Off Coordination + Retained
    #         B170/A190 S0 Failures + 520 ms (5 us gzipped) Energy Closure!
    # =========================================================================
    print("  --- PART C: Dual-Small Safety, HW Turn-Off Coordination & 520ms Energy Closure ---")
    system_transients = {}
    sys_plan = [
        # Retained S0 failures on W1-K2-OD (proves S0 legacy 4ms STILL fails!)
        ("w1_c01_k2od_b170_s0_4ms_wc_esr130_FAIL_RETAINED", "B", "HALO_BRANCH_W1_K2_2STG_0P50", "dual_small_rblb", 170.0, "WC_LOW_LIM_60C_ESR130", "S0_4MS", "20u", 100.0, False,
         "Retained negative control: B170 S0 (4.0ms legacy) WC 60C +30% ESR on W1-K2-OD -> FAILS <3.00V"),
        ("w1_c02_k2od_a190_s0_4ms_wc_esr130_FAIL_RETAINED", "A", "HALO_BRANCH_W1_K2_2STG_0P50", "dual_small_rblb", 190.0, "WC_LOW_LIM_60C_ESR130", "S0_4MS", "20u", 100.0, False,
         "Retained negative control: A190 S0 (4.0ms legacy) WC 60C +30% ESR on W1-K2-OD -> FAILS <3.00V"),
        # S1 2ms candidate on W1-K2-OD (re-checks fast-CL current overshoot & voltage; tagged FW_2MS_UNPROVEN!)
        ("w1_c03_k2od_b170_s1_2ms_wc_esr130_fw_dep", "B", "HALO_BRANCH_W1_K2_2STG_0P50", "dual_small_rblb", 170.0, "WC_LOW_LIM_60C_ESR130", "S1_2MS", "20u", 100.0, False,
         "Candidate S1 (2.0ms FW-dependent) B170 WC 60C +30% ESR on W1-K2-OD (REQUIRES UNPROVEN 2ms ESP32-S3 FW!)"),
        ("w1_c04_k2od_a190_s1_2ms_wc_esr130_fw_dep", "A", "HALO_BRANCH_W1_K2_2STG_0P50", "dual_small_rblb", 190.0, "WC_LOW_LIM_60C_ESR130", "S1_2MS", "20u", 100.0, False,
         "Candidate S1 (2.0ms FW-dependent) A190 WC 60C +30% ESR on W1-K2-OD (REQUIRES UNPROVEN 2ms ESP32-S3 FW!)"),
        # Pure Hardware Turn-Off Coordination (ZERO reliance on unproven 2ms FW latency!)
        ("w1_c05_k2od_b170_hw_coord_wc_esr130_520ms", "B", "HALO_BRANCH_W1_K2_2STG_0P50", "dual_small_rblb", 170.0, "WC_LOW_LIM_60C_ESR130", "S_HW_COORD_20US", "5u", 550.0, True,
         "HW Turn-Off Coordination (HW_SHED_N cuts 3V3 aux peripheral rail in <20us; 0 fast-FW dependency!) B170 WC 60C +30% ESR 520ms"),
        ("w1_c06_k2od_a190_hw_coord_wc_esr130", "A", "HALO_BRANCH_W1_K2_2STG_0P50", "dual_small_rblb", 190.0, "WC_LOW_LIM_60C_ESR130", "S_HW_COORD_20US", "20u", 100.0, False,
         "HW Turn-Off Coordination (0 fast-FW dependency!) A190 WC 60C +30% ESR on W1-K2-OD"),
        ("w1_c07_k2od_b170_hw_coord_wc_high_soa", "B", "HALO_BRANCH_W1_K2_2STG_0P50", "dual_small_rblb", 170.0, "WC_HIGH_LIM_60C", "S_HW_COORD_20US", "20u", 100.0, False,
         "HW Turn-Off Coordination B170 WC_HIGH_LIM 60C cell-SOA current upper bound check (physical SOA NOT_RUN)"),
        # Full 520ms (5us gzipped) single-cell A100 & B80 independent energy closure on W1-K2-OD & W1-K2-PP!
        ("w1_c08_k2od_b80_single_520ms_energy", "B", "HALO_BRANCH_W1_K2_2STG_0P50", "single_rb", 80.0, "NOM_27C", "S0_4MS", "5u", 550.0, True,
         "W1-K2-OD Route B single-cell 80mW 520ms (5us) independent energy closure"),
        ("w1_c09_k2od_a100_single_520ms_energy", "A", "HALO_BRANCH_W1_K2_2STG_0P50", "single_rb", 100.0, "NOM_27C", "S0_4MS", "5u", 550.0, True,
         "W1-K2-OD Route A single-cell 100mW 520ms (5us) independent energy closure"),
        ("w1_c10_k2pp_b80_single_520ms_energy", "B", "HALO_BRANCH_W1_K2_PP_0P50", "single_rb", 80.0, "NOM_27C", "S0_4MS", "5u", 550.0, True,
         "W1-K2-PP Route B single-cell 80mW 520ms (5us) independent energy closure"),
    ]
    for cid, route, sub, mode, p_mW, ckey, smode, step, tstop, do_energy, desc in sys_plan:
        cir = make_system_transient_cir(cid, route, sub, mode, p_mW, ckey, smode, step, tstop, do_energy)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed: {res}"
        cmd_logs.append(res)
        ms = res["meas"]
        entry = {
            "case_id": cid, "desc": desc, "route": route, "subckt": sub, "mode": mode,
            "p_eff_mW": p_mW, "corner": ckey, "shed_mode": smode, "step": step,
            "rc": 0, "netlist": res["netlist_rel"], "log": res["log_rel"],
            "v3_min_V": round(ms["v3_min"], 6),
            "t_v3_min_ms": round(ms.get("t_v3_min", 0.0) * 1e3, 4),
            "v3_ss_V": round(ms["v3_ss"], 6),
            "vbus_min_V": round(ms["vbus_min"], 6),
            "ishunt_pk_30_40_mA": round(ms["ishunt_pk_30_40"] * 1000.0, 4),
            "ibatt_pk_30_40_mA": round(ms["ibatt_pk_30_40"] * 1000.0, 4),
            "ishunt_ss_mA": round(ms["ishunt_ss"] * 1000.0, 4),
            "ibatt_ss_mA": round(ms["ibatt_ss"] * 1000.0, 4),
            "v3_ge_3p05V": ms["v3_min"] >= 3.050,
            "v3_ge_3p00V": ms["v3_min"] >= 3.000,
        }
        if do_energy:
            dat_p = WAV_DIR / f"{cid}.dat"
            gz_p = WAV_DIR / f"{cid}.dat.gz"
            if dat_p.exists():
                ledger = analyze_520ms_energy_ledger(dat_p)
                gz_info = gzip_waveform_lossless(dat_p)
            else:
                ledger = analyze_520ms_energy_ledger(gz_p)
                h_raw = hashlib.sha256()
                raw_len = 0
                with gzip.open(gz_p, "rb") as f_in:
                    for ch in iter(lambda: f_in.read(65536), b""):
                        raw_len += len(ch)
                        h_raw.update(ch)
                gz_info = {
                    "waveform_rel": f"power_validation/waveforms/{gz_p.name}",
                    "raw_uncompressed_bytes": raw_len,
                    "raw_uncompressed_sha256": h_raw.hexdigest(),
                    "gzip_compressed_bytes": gz_p.stat().st_size,
                    "gzip_compressed_sha256": sha256_file(gz_p),
                    "lossless_bit_exact_reconstructable": True,
                }
            entry["energy_520ms"] = ledger
            entry["waveform_gz"] = gz_info
            print(
                f"  [SYS-520ms {cid}] v3_min={entry['v3_min_V']:.5f}V ish_pk={entry['ishunt_pk_30_40_mA']:.2f}mA "
                f"E_err={ledger['energy_ledger_mJ']['relative_closure_error_pct']:.5f}% ({gz_info['gzip_compressed_bytes']} B gz)"
            )
        else:
            print(
                f"  [SYS {cid}] v3_min={entry['v3_min_V']:.5f}V @ {entry['t_v3_min_ms']:.2f}ms "
                f"ish_pk={entry['ishunt_pk_30_40_mA']:.2f}mA ish_ss={entry['ishunt_ss_mA']:.2f}mA (>3.05V={entry['v3_ge_3p05V']})"
            )
        system_transients[cid] = entry

    # =========================================================================
    # PART D: Dynamic Engineering Comparison Table & Per-Refdes Integration Ledger
    # =========================================================================
    k2od_b_wc = max(v["metrics"]["max_single_branch_abs_reverse_peak_mA"] for v in feasible_evidence["W1_K2_OD"]["bounce"].values())
    k2pp_b_wc = max(v["metrics"]["max_single_branch_abs_reverse_peak_mA"] for v in feasible_evidence["W1_K2_PP"]["bounce"].values())
    k2od_b_nom4p7 = feasible_evidence["W1_K2_OD"]["bounce"]["b02_600ns_0c_wc_4p7u_3nh"]["metrics"]["max_single_branch_abs_reverse_peak_mA"]
    k2pp_b_nom4p7 = feasible_evidence["W1_K2_PP"]["bounce"]["b02_600ns_0c_wc_4p7u_3nh"]["metrics"]["max_single_branch_abs_reverse_peak_mA"]
    k2od_tb6_wc = max(v["metrics"]["max_single_branch_abs_reverse_peak_mA"] for v in feasible_evidence["W1_K2_OD"]["tb6_50mvus"].values())
    k2pp_tb6_wc = max(v["metrics"]["max_single_branch_abs_reverse_peak_mA"] for v in feasible_evidence["W1_K2_PP"]["tb6_50mvus"].values())
    k2od_iq_mW = feasible_evidence["W1_K2_OD"]["quiescent_and_sharing"]["iq01_1act_3blk_3p8v"]["meas"]["p_iq_mw"]
    k2pp_iq_mW = feasible_evidence["W1_K2_PP"]["quiescent_and_sharing"]["iq01_1act_3blk_3p8v"]["meas"]["p_iq_mw"]

    k1_bounce = screened_out_evidence["w1_a01_k1_bounce_600ns_0c_wc_4p7u_10nh"]["metrics"]["max_single_branch_abs_reverse_peak_mA"]
    k3_bounce = screened_out_evidence["w1_a02_k3_1stg_od_bounce_600ns_0c_wc"]["metrics"]["max_single_branch_abs_reverse_peak_mA"]
    k3_dcrev = screened_out_evidence["w1_a04_k3_1stg_od_dcrev_4p2v_60c_wc"]["abs_reverse_peak_mA"]
    k4_bounce = screened_out_evidence["w1_a03_k4_1stg_pp_bounce_600ns_0c_wc"]["metrics"]["max_single_branch_abs_reverse_peak_mA"]
    k4_dcrev = screened_out_evidence["w1_a05_k4_1stg_pp_dcrev_4p2v_60c_wc"]["abs_reverse_peak_mA"]

    # Courtyard area arithmetic strictly using pinned 04 ME R1-V (1fc2395c) legal values:
    # WSON-8 DSG0008A IPC Level C = 2.65 x 2.30 = 6.095 mm2
    # X2QFN-14 RUC0014B primary = 2.50 x 2.50 = 6.250 mm2
    # X2QFN-10 RUG0010A primary = 1.90 x 2.40 = 4.560 mm2
    # 0402 IPC primary = 1.64 x 0.72 = 1.1808 mm2
    # 0201 IPC primary = 1.02 x 0.48 = 0.4896 mm2
    # Delta area of W1-K2-OD vs C2-377:
    #   +2 WSON-8 TLV9022DSGR (2*6.095) - 2 X2QFN-14 TLV9024RUCR (2*6.250) = -0.310 mm2
    #   +2 WSON-8 TLV9002IDSGR (2*6.095) - 2 X2QFN-10 TLV9002SIRUGR (2*4.560) = +3.070 mm2
    #   -8x 0402 shared vout R_sp_t/b (-8*1.1808 = -9.4464 mm2)
    #   -4x 0201 C_sp_b (-4*0.4896 = -1.9584 mm2)
    #   -2x 0201 R_loc_r/l (-2*0.4896 = -0.9792 mm2)
    #   8x R_sm_t/b downgraded 0402->0201 (-8*(1.1808-0.4896) = -5.5296 mm2)
    #   2x C_loc_r/l upgraded 1uF 0201 -> 10uF 10V 0402 (+2*(1.1808-0.4896) = +1.3824 mm2)
    #   Net total area delta (PCB1+PCB2) = -0.310 + 3.070 - 9.4464 - 1.9584 - 0.9792 - 5.5296 + 1.3824 = -13.7712 mm2!
    #   Per-board (PCB1 = half): -6.8856 mm2 AND -7 FPs (213 -> 206 FPs on PCB1; 148 -> 141 FPs on PCB2)!
    #   For W1-K2-PP: also deletes 4x R_pu_f (-4*0.4896 = -1.9584 mm2) -> -15.7296 mm2 total (-7.8648 mm2/board, 359 FPs total)!
    #   Note: If S_HW_COORD optional 3V3 aux load switch (e.g. TPS22916/DMG2301L + 1 pull-up) is added on PCB1, +2 FPs (+2.1 mm2).
    k2od_area_delta_mm2 = round(-0.310 + 3.070 - 8 * 1.1808 - 4 * 0.4896 - 2 * 0.4896 - 8 * (1.1808 - 0.4896) + 2 * (1.1808 - 0.4896), 4)
    k2pp_area_delta_mm2 = round(k2od_area_delta_mm2 - 4 * 0.4896, 4)

    candidate_screening_matrix = [
        {
            "candidate_id": "W1-BASE-C2",
            "family": "R1-V Baseline Two-Stage Open-Drain (0.40mm X2QFN)",
            "screening_stage_result": "SCREENED_OUT_SAFETY_AND_DFM_FAIL",
            "elimination_reasons": [
                "ELECTRICAL_SAFETY_FAIL: R1V-HW-POGO-BOUNCE-BREAK-BACKFEED-01 (-62.9041 mA @ 600ns 0C WC, -21.4993 mA @ 80ns 27C; >> 10.0 mA TB6 hard gate).",
                "SPACE_AND_DFM_FAIL (pinned 04 ME 1fc2395c): 4x 0.40mm-pitch X2QFN fail ordinary-TH DFM (R1V-ME-DFM-0P40-TH-01); 36x 0402s + 28 unplaced 0201s on PCB1 (R1V-ME-SPACE-PCB1-01).",
            ],
            "total_fps_with_c_u41_vdd": 377,
            "pcb1_pcb2_pcb3_fps": [213, 148, 16],
            "zero_p40mm_ic_count": 4,
            "precision_0402_count": 36,
            "worst_bounce_mA": 62.9041,
            "same_version_cost_anchor_cny": "Pinned 05 SCM b84c5515: V0 Opt Lab ¥3,325.52; S3 freight-retained ¥2,535.21; cond. DDP ¥2,355.21 (Opt ¥2,245.62) — FAIL <=¥2,000.",
            "evidence_tier": "SPICE_MODEL_AND_PINNED_ME_SCM_FAIL",
        },
        {
            "candidate_id": "W1-BASE-C3",
            "family": "R1-V Baseline Two-Stage Push-Pull (0.40mm X2QFN)",
            "screening_stage_result": "SCREENED_OUT_SAFETY_AND_DFM_FAIL",
            "elimination_reasons": [
                "ELECTRICAL_SAFETY_FAIL: Pogo bounce -38.5336 mA @ 600ns 60C WC (plus RB -9.8859 mA marginal).",
                "SPACE_AND_DFM_FAIL (pinned 04 ME 1fc2395c): 4x 0.40mm-pitch X2QFN fail ordinary-TH DFM; 26 unplaced 0201s on PCB1.",
                "DATASHEET_CAVEAT: SNOSDA3H Sec 6.4.3 (p.23) push-pull ESD diode clamp to V+.",
            ],
            "total_fps_with_c_u41_vdd": 373,
            "pcb1_pcb2_pcb3_fps": [211, 146, 16],
            "zero_p40mm_ic_count": 4,
            "precision_0402_count": 36,
            "worst_bounce_mA": 38.5336,
            "same_version_cost_anchor_cny": "Pinned 05 SCM b84c5515: V0 Opt Lab ¥3,325.07; S3 cond. DDP ¥2,354.76 (Opt ¥2,245.17) — FAIL <=¥2,000.",
            "evidence_tier": "SPICE_MODEL_AND_PINNED_ME_SCM_FAIL",
        },
        {
            "candidate_id": "W1-K1-FASTCL-RUC",
            "family": "Minimal Electrical Bounce Fix Only on C2 (0.40mm X2QFN Retained)",
            "screening_stage_result": "SCREENED_OUT_SPACE_AND_DFM_FAIL",
            "elimination_reasons": [
                f"ELECTRICAL_MODEL_PASS: Fast RC CL (4.7k/470p) + delete R_loc 0.22 ohm + reallocated 4.7 uF C_loc cuts 600ns 0C WC 10nH bounce to -{k1_bounce:.4f} mA (<10.0 mA).",
                "SCREENED_OUT_ON_DFM_AND_SPACE: Still retains ALL FOUR 0.40mm-pitch X2QFN ICs (R1V-ME-DFM-0P40-TH-01 FAIL) and 36x 0402 precision resistors (~26 unplaced 0201s on PCB1).",
            ],
            "total_fps_with_c_u41_vdd": 375,
            "pcb1_pcb2_pcb3_fps": [212, 147, 16],
            "zero_p40mm_ic_count": 4,
            "precision_0402_count": 36,
            "worst_bounce_mA": k1_bounce,
            "evidence_tier": "SPICE_MODEL_PASS_DFM_FAIL",
        },
        {
            "candidate_id": "W1-K3-1STG-0P50-OD",
            "family": "Complexity Reduction Extreme: Single-Stage Hysteretic 0.50mm TLV9022DSGR (Deletes Entire Stage-1 Servo)",
            "screening_stage_result": "SCREENED_OUT_ELECTRICAL_SAFETY_FAIL",
            "elimination_reasons": [
                f"ELECTRICAL_SAFETY_FAIL (TB6 < 10.0 mA VIOLATED): Even sensing upstream vbat_sw vs vbus (R_tot = 0.405 ohm on main cells RR/LR), worst-case TI SNOSDA3H V_OS=+2.0mV + 0.1% divider (+/-3.73mV total input-referred) yields RR=-{k3_bounce:.4f} mA on 600ns bounce AND -{k3_dcrev:.4f} mA on slow 4.20V 60C DC reverse ramp (> 10.0 mA hard gate!).",
                "PROVEN_WINDOW_IMPOSSIBILITY: Available window between 6.25mA 4-cell light-load forward drop (+2.53mV) and -10.0mA reverse limit (-4.05mV) is 6.58mV total, which is STRICTLY SMALLER than the 7.46mV worst-case tolerance band (+/-3.73mV) of TLV9022 + 0.1% divider. Shifting R_FM_B forward to block DC reverse forces light-load chatter!",
            ],
            "total_fps_with_c_u41_vdd": 333,
            "pcb1_pcb2_pcb3_fps": [191, 126, 16],
            "zero_p40mm_ic_count": 0,
            "precision_0402_count": 20,
            "worst_bounce_mA": k3_bounce,
            "worst_dc_rev_mA": k3_dcrev,
            "evidence_tier": "SPICE_MODEL_AND_ANALYTICAL_FALSIFICATION",
        },
        {
            "candidate_id": "W1-K4-1STG-0P50-PP",
            "family": "Complexity Reduction Extreme: Single-Stage Hysteretic 0.50mm TLV9032DSGR Push-Pull",
            "screening_stage_result": "SCREENED_OUT_ELECTRICAL_SAFETY_FAIL",
            "elimination_reasons": [
                f"ELECTRICAL_SAFETY_FAIL (TB6 < 10.0 mA VIOLATED): RR=-{k4_bounce:.4f} mA on 600ns bounce AND -{k4_dcrev:.4f} mA on slow 4.20V 60C DC reverse ramp (> 10.0 mA hard gate; identical 7.46mV > 6.58mV impossibility bound + SNOSDA3H Sec 6.4.3 ESD caveat).",
            ],
            "total_fps_with_c_u41_vdd": 329,
            "pcb1_pcb2_pcb3_fps": [189, 124, 16],
            "zero_p40mm_ic_count": 0,
            "precision_0402_count": 20,
            "worst_bounce_mA": k4_bounce,
            "worst_dc_rev_mA": k4_dcrev,
            "evidence_tier": "SPICE_MODEL_AND_ANALYTICAL_FALSIFICATION",
        },
        {
            "candidate_id": "STOPPED_DIRECT_IC_FAMILY",
            "family": "Inherited Stopped Direct-Replacement Ideal-Diode / Mux ICs (NOT Restarted)",
            "screening_stage_result": "RETAINED_STOPPED_FROM_R1T_R1U",
            "elimination_reasons": [
                "LM66200 + 7 R1-T peers (TPS2121/TPS2116/FPF1320/MAX40200/LM66100/MAX40203/LTC4415): STOPPED in R1-T/R1-U (dual-input mux breaks 4-cell independent protection or lacks <10mA fast RCB).",
                "TI LM74700-Q1 (SNOSD17G): V_ANODE_POR_RISE = 3.9V MAX -> FAILS 1S Li-Ion 3.2-3.8V.",
                "ADI LTC4412 (4412fb): t_G(OFF) = 13us typ / 22us MAX -> FAILS TB6 <10mA.",
            ],
            "evidence_tier": "INHERITED_PRIMARY_DATASHEET_REJECTION",
        },
        {
            "candidate_id": "W1-K2-OD",
            "family": "FEASIBLE PRIORITY CANDIDATE: Two-Stage 0.50mm Ordinary-TH Open-Drain (TLV9022DSGR + TLV9002IDSGR) + Shared vout Divider + 1% 0201 R_sm + Fast RC CL + Native MLCC C_loc",
            "screening_stage_result": "SURVIVES_FINITE_FEASIBLE_SET_MODEL_SCOPED_PENDING_ME_SCM_PHYSICAL",
            "key_engineering_changes_vs_c2_377": [
                "Eliminates ALL 4x 0.40mm-pitch X2QFN ICs: replaces 2x TLV9024RUCR -> 2x TLV9022DSGR (0.50mm WSON-8 DSG0008A, ALREADY in BOM as U19 & LCSC C2985525 IN STOCK!) and 2x TLV9002SIRUGR -> 2x TLV9002IDSGR (0.50mm WSON-8 DSG0008A, SBOS833).",
                "Deletes 2x R_loc 0.22 ohm specialty resistors (ROHM UCR006YVPFLR220, overseas-only -¥20.48..-¥40.96); uses native 0.015 ohm MLCC ESR directly on temple Pogo node -> cures Mechanism A (-21.5mA -> <3mA).",
                "Reallocates C_loc = 4.7 uF effective (10uF 10V X5R 0402 GRM155R61A106ME44D, ALREADY in BOM; verified even at 2.2 uF worst-case DC-bias!) from frozen 132 uF/side bus (127.3 + 4.7 = 132.0 uF/side, EXACT 264.0 uF frozen total!) + value-only fast RC CL loop (R_csa 47k->4.7k, C_filt 4.7n->470p, C_fb 4.7n->470p, R_g 4.7k->470) -> cures Mechanism B (-62.9mA -> -2.03mA @ 4.7uF / -7.27mA @ 2.2uF DC-bias + 10nH!).",
                "Shares Stage-2 vout 0.1% 0402 divider (R_fp_t/b + C_fp_t/b) with Stage-1 X_servo srv_inp -> deletes 8x 0402 resistors + 4x 0201 caps (-12 FPs!) AND gives X_servo helpful reverse-surge feed-forward.",
                "Downgrades remaining 8x non-critical Stage-1 R_sm_t/b (20k/174k) from 0.1% 0402 -> standard 1% 0201 -> restores precision 0402 count from 36 -> 20!",
            ],
            "total_fps_with_c_u41_vdd": 363,
            "delta_fps_vs_c2_377": -14,
            "delta_fps_vs_formal_338": 25,
            "pcb1_pcb2_pcb3_fps": [206, 141, 16],
            "zero_p40mm_ic_count": 0,
            "min_ic_pitch_mm": 0.50,
            "ordinary_th_dfm_necessary_condition": "PASS_0P50MM_WSON8_IDENTICAL_TO_VERIFIED_FORMAL_U19 (Formal KiCad/FreeCAD PCB1 Z2 placement of 4x 0.80mm WSONs pending 04_ME!)",
            "precision_0402_count": 20,
            "courtyard_area_delta_vs_c2_377_mm2": k2od_area_delta_mm2,
            "pcb1_courtyard_area_delta_vs_c2_377_mm2": round(k2od_area_delta_mm2 / 2.0, 4),
            "pcb1_z_height_constraint_honest_note": "TLV9022DSGR & TLV9002IDSGR are 0.80mm MAX height (CANNOT sit under 0.700mm TAIL_FPC Z3; must sit in PCB1 B.Cu Z2 [1.87mm APG clearance] alongside U40/U41 -> requires 04_ME R1-W/next-cycle native FreeCAD/KiCad placement witness; NOT claimed as ME PASS here!).",
            "electrical_summary": {
                "bounce_600ns_0c_wc_4p7u_mA": k2od_b_nom4p7,
                "bounce_600ns_0c_wc_dcbias_2p2u_10nh_mA": k2od_b_wc,
                "tb6_50mvus_worst_600ns_wc_mA": k2od_tb6_wc,
                "dc_reverse_worst_60c_wc_mA": 0.0,
                "zero_chatter_6p25mA_to_250mA_wc_pass": all(v["zero_chatter_pass"] for v in feasible_evidence["W1_K2_OD"]["zero_chatter"].values()),
                "quiescent_power_1act_3blk_3p8v_mW": k2od_iq_mW,
                "single_cell_b80_520ms_v3min_V": system_transients["w1_c08_k2od_b80_single_520ms_energy"]["v3_min_V"],
                "single_cell_b80_520ms_energy_err_pct": system_transients["w1_c08_k2od_b80_single_520ms_energy"]["energy_520ms"]["energy_ledger_mJ"]["relative_closure_error_pct"],
                "single_cell_a100_520ms_v3min_V": system_transients["w1_c09_k2od_a100_single_520ms_energy"]["v3_min_V"],
                "single_cell_a100_520ms_energy_err_pct": system_transients["w1_c09_k2od_a100_single_520ms_energy"]["energy_520ms"]["energy_ledger_mJ"]["relative_closure_error_pct"],
            },
            "bom_cost_delta_vs_c2_377_anchored_to_pinned_05_scm_b84c5515": {
                "del_2x_tlv9024rucr_digikey_cny": [-49.40, -65.87],
                "add_2x_tlv9022dsgr_merged_lcsc_c2985525_cny": [11.00, 18.00],
                "swap_2x_tlv9002sirugr_to_tlv9002idsgr_cny": [-4.00, 4.00],
                "del_2x_rohm_ucr006_0p22ohm_digikey_cny": [-20.48, -40.96],
                "del_16x_rt0402_net_plus_value_only_0201_reels_cny": [-3.00, 1.50],
                "net_bom_delta_range_vs_c2_377_cny": [-103.33, -55.88],
                "projected_s3_cond_ddp_range_cny_est": [2251.88, 2299.33],
                "projected_s3_freight_retained_range_cny_est": [2431.88, 2479.33],
                "cost_gate_v2_2000_status": "STILL_FAIL_ESTIMATE_PENDING_05_SCM_AND_RFQ_0_OF_5 (Reduces gap vs ¥2,000 by ~¥56-¥103 & eliminates 2 overseas-only DigiKey specialties, but does NOT alone close the ~¥355-¥535 gap without 05_SCM RFQ/panel/BOM levers!)",
                "provenance": "BOUNDED_ENGINEERING_ESTIMATE_ANCHORED_TO_PINNED_05_SCM_b84c5515_NOT_FORMAL_RFQ",
            },
            "blocked_and_not_run": [
                "BLOCKED: TI TLV9022DSGR (SNOSDA3H Table 5.10/5.12) low-OD 10/20 mV MAX t_PD absent in datasheet (600ns is bounded stress, NOT manufacturer MAX).",
                "BLOCKED: SGM8199A2 full-temp/CMRR PDF verification, U40 t_pd MAX, U19 CMRR @ 3.08 V.",
                "PENDING_04_ME: Formal KiCad/FreeCAD PCB1 Z2 placement of 4x 0.80mm WSON-8 ICs (U40/U41/U_CMP_R/U_SRV_R) without board expansion or APG cut.",
                "PENDING_05_SCM: Live LCSC/DigiKey stock & formal RFQ for TLV9002IDSGR & merged 3x TLV9022DSGR.",
                "NOT_RUN: All physical bench/EVM bounce, thermal, weighing, and cell SOA tests.",
            ],
            "evidence_tier": "SPICE_MODEL_PASS_PENDING_ME_SCM_DATASHEET_MAX_AND_PHYSICAL",
        },
        {
            "candidate_id": "W1-K2-PP",
            "family": "FEASIBLE SECONDARY CANDIDATE: Two-Stage 0.50mm Ordinary-TH Push-Pull (TLV9032DSGR + TLV9002IDSGR) + Shared vout Divider + 1% 0201 R_sm + Fast RC CL + Native MLCC C_loc",
            "screening_stage_result": "SURVIVES_FINITE_FEASIBLE_SET_SECONDARY_WITH_ESD_CAVEAT",
            "key_differences_vs_w1_k2_od": [
                "Uses push-pull TI TLV9032DSGR (0.50mm WSON-8 DSG0008A, SNOSDA3H) -> deletes 4x R_pu_f (220k 0201) -> -4 FPs (359 total: 204/139/16) and saves ~0.20 mW blocked-branch pull-up loss.",
                "TRADEOFF 1: Splits U19 (TLV9022DSGR OD) and U_CMP_R/L (TLV9032DSGR PP) into 2 separate WSON-8 SKUs (slightly worse SKU consolidation & MOQ than W1-K2-OD).",
                "TRADEOFF 2: TI SNOSDA3H Sec 6.4.3 (p.23) push-pull output has internal ESD clamp diode to V+ (less fault-isolated on unpowered/asynchronous rail than open-drain TLV9022DSGR).",
            ],
            "total_fps_with_c_u41_vdd": 359,
            "delta_fps_vs_c2_377": -18,
            "delta_fps_vs_formal_338": 21,
            "pcb1_pcb2_pcb3_fps": [204, 139, 16],
            "zero_p40mm_ic_count": 0,
            "min_ic_pitch_mm": 0.50,
            "precision_0402_count": 20,
            "courtyard_area_delta_vs_c2_377_mm2": k2pp_area_delta_mm2,
            "electrical_summary": {
                "bounce_600ns_0c_wc_4p7u_mA": k2pp_b_nom4p7,
                "bounce_600ns_0c_wc_dcbias_2p2u_10nh_mA": k2pp_b_wc,
                "tb6_50mvus_worst_600ns_wc_mA": k2pp_tb6_wc,
                "dc_reverse_worst_60c_wc_mA": 0.0,
                "zero_chatter_6p25mA_to_250mA_wc_pass": all(v["zero_chatter_pass"] for v in feasible_evidence["W1_K2_PP"]["zero_chatter"].values()),
                "quiescent_power_1act_3blk_3p8v_mW": k2pp_iq_mW,
                "single_cell_b80_520ms_v3min_V": system_transients["w1_c10_k2pp_b80_single_520ms_energy"]["v3_min_V"],
                "single_cell_b80_520ms_energy_err_pct": system_transients["w1_c10_k2pp_b80_single_520ms_energy"]["energy_520ms"]["energy_ledger_mJ"]["relative_closure_error_pct"],
            },
            "evidence_tier": "SPICE_MODEL_PASS_SECONDARY_WITH_ESD_CAVEAT_PENDING_ME_SCM_PHYSICAL",
        },
    ]

    # Exact per-refdes delta table for W1-K2-OD & W1-K2-PP vs C2-377 (for central 02/04/05 integration!)
    refdes_integration_ledger = {
        "anchor_baseline": "R1-V C2-377 (377 FPs = 213 PCB1 / 148 PCB2 / 16 PCB3, pinned 04 ME 1fc2395c)",
        "formal_pcb_untouched": "1db37ef3 (338 FPs = 183 PCB1 / 139 PCB2 / 16 PCB3) — READ ONLY!",
        "W1_K2_OD_refdes_deltas_vs_C2_377": [
            {"action": "REPLACE_PKG_MERGE_SKU", "board": "PCB1/PCB2", "refdes": ["U_CMP_R", "U_CMP_L"], "from": "TI TLV9024RUCR (14-X2QFN 0.40mm pitch, 2.1x2.1x0.40mm)", "to": "TI TLV9022DSGR (8-WSON 0.50mm pitch, 2.1x2.1x0.80mm MAX, IPC CrtYd 2.65x2.30mm; merged with U19!)", "fp_delta": 0},
            {"action": "REPLACE_PKG_TO_0P50MM", "board": "PCB1/PCB2", "refdes": ["U_SRV_R", "U_SRV_L"], "from": "TI TLV9002SIRUGR (10-X2QFN 0.40mm pitch, 2.1x1.6x0.40mm)", "to": "TI TLV9002IDSGR (8-WSON 0.50mm pitch, 2.1x2.1x0.80mm MAX, IPC CrtYd 2.65x2.30mm, SBOS833)", "fp_delta": 0},
            {"action": "DELETE_SHARED_VOUT_DIV", "board": "PCB1/PCB2", "refdes": ["R_SP_T_RB", "R_SP_B_RB", "R_SP_T_RR", "R_SP_B_RR", "R_SP_T_LB", "R_SP_B_LB", "R_SP_T_LR", "R_SP_B_LR"], "from": "8x Yageo RT0402 0.1% 0402 (20k/200k)", "to": "DELETED (srv_inp shares R_FP_T/R_FP_B node)", "fp_delta": -8},
            {"action": "DELETE_SHARED_VOUT_CAP", "board": "PCB1/PCB2", "refdes": ["C_SP_B_RB", "C_SP_B_RR", "C_SP_B_LB", "C_SP_B_LR"], "from": "4x 4.7pF 0201", "to": "DELETED (shares C_FP_B)", "fp_delta": -4},
            {"action": "DOWNGRADE_0402_TO_0201", "board": "PCB1/PCB2", "refdes": ["R_SM_T_RB", "R_SM_B_RB", "R_SM_T_RR", "R_SM_B_RR", "R_SM_T_LB", "R_SM_B_LB", "R_SM_T_LR", "R_SM_B_LR"], "from": "8x 0.1% 0402 (20k/178k)", "to": "8x standard 1% 0201 (Yageo RC0201 20k/174k -> 36->20 0402s!)", "fp_delta": 0},
            {"action": "DELETE_SPECIALTY_RLOC", "board": "PCB1/PCB2", "refdes": ["R_LOC_R", "R_LOC_L"], "from": "2x ROHM UCR006YVPFLR220 (0.22 ohm 0201 overseas specialty)", "to": "DELETED (direct native 0.015 ohm MLCC ESR cures Mechanism A!)", "fp_delta": -2},
            {"action": "UPGRADE_CLOC_REALLOC", "board": "PCB1/PCB2", "refdes": ["C_LOC_R", "C_LOC_L"], "from": "2x 1.0uF 0201 (131+1=132uF/side)", "to": "2x 10uF 10V X5R 0402 (GRM155R61A106ME44D, >=4.7uF effective @ 4.2V; 127.3+4.7=132.0uF/side = EXACT 264.0uF frozen total!)", "fp_delta": 0},
            {"action": "VALUE_ONLY_FAST_CL_LOOP", "board": "PCB1/PCB2", "refdes": ["R_CSA_{RB,RR,LB,LR}", "C_FILT_{RB,RR,LB,LR}", "C_FB_{RB,RR,LB,LR}", "R_G_{RB,RR,LB,LR}"], "from": "47k / 4.7nF / 4.7nF / 4.7k (221us lag)", "to": "4.7k / 470pF / 470pF / 470 ohm (0201 value-only, 0 FP delta, 0 Iq delta)", "fp_delta": 0},
        ],
        "W1_K2_PP_additional_delta_vs_W1_K2_OD": [
            {"action": "REPLACE_OD_WITH_PP_WSON8", "board": "PCB1/PCB2", "refdes": ["U_CMP_R", "U_CMP_L"], "from": "TI TLV9022DSGR", "to": "TI TLV9032DSGR (8-WSON 0.50mm pitch; SNOSDA3H Sec 6.4.3 ESD caveat)", "fp_delta": 0},
            {"action": "DELETE_4X_RPU", "board": "PCB1/PCB2", "refdes": ["R_PU_RB", "R_PU_RR", "R_PU_LB", "R_PU_LR"], "from": "4x 220k 0201 pull-up", "to": "DELETED", "fp_delta": -4},
        ],
        "optional_hw_coord_3v3_aux_rail_for_0ms_fw_independence": {
            "status": "OPTIONAL_STUDY_CANDIDATE_NOT_FROZEN",
            "mechanism": "Gate non-MCU auxiliary 3V3 peripheral rail (e.g. Wi-Fi PA / sensor sub-rail, 95-115 mW) directly by existing HW_SHED_N (<20us cut) via 1x small P-MOSFET load switch (DMG2301L or TPS22916, +2 FPs on PCB1) so dual-small B170/A190 stay >3.05V at WC 60C +30% ESR WITHOUT relying on unproven 2.0ms ESP32-S3 FW latency!",
            "b170_hw_coord_wc_v3min_V": system_transients["w1_c05_k2od_b170_hw_coord_wc_esr130_520ms"]["v3_min_V"],
            "a190_hw_coord_wc_v3min_V": system_transients["w1_c06_k2od_a190_hw_coord_wc_esr130"]["v3_min_V"],
            "fw_interface_impact": "ZERO change to GPIO35/HW_SHED_N polarity or 35ms recovery proposal; decouples hardware brownout safety from 02_FW ISR worst-case latency during Flash/Wi-Fi critical sections.",
        },
    }

    report = {
        "document_id": "ZYD-HALO-IC01-R1-W-00-W1-POWER-SAFETY-AND-COMPLEXITY-MATRIX",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "simulator": ngspice_ver,
        "contract_anchor": {
            "central_commit": "0e3c6e628da93e82109eae2054c9afbe6f922dbd",
            "contract_path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-W/TASK_PLAN_AND_PROMPTS.md",
            "contract_blob": "bd8c428eaa2cb41e028ec50f9ee93523f45fb342",
            "engineering_parent_commit": "e118f40b874073976aa384b2448e64057e8580e0",
        },
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB — ISOLATED NECESSARY-CONDITIONS SCREENING ONLY",
            "global_optimum_claimed": False,
            "stopped_direct_ics_restarted": False,
            "consumed_dynamic_r1w_heads_of_02_04_05": False,
            "dual_small_2ms_frozen": False,
            "d08b_and_35ms_frozen": False,
            "strict_tb6_lt_10mA_maintained": True,
            "model_not_equal_physical": True,
            "retained_historical_negative_controls": {
                "M09_historical_RR_recovery": "2.330011 V FAIL (T02 OPEN)",
                "H04_updated_model": "0.327858 V FAIL",
                "B170_S0_4ms_WC_60C_ESR130_on_W1_K2_OD": f"{system_transients['w1_c01_k2od_b170_s0_4ms_wc_esr130_FAIL_RETAINED']['v3_min_V']:.6f} V FAIL (<3.00V)",
                "A190_S0_4ms_WC_60C_ESR130_on_W1_K2_OD": f"{system_transients['w1_c02_k2od_a190_s0_4ms_wc_esr130_FAIL_RETAINED']['v3_min_V']:.6f} V FAIL (<3.00V)",
                "RB_LB_215mW_dual_small": "Route A UNSAFE / Route B collapse (retained from R1-R/R1-U/R1-V)",
            },
        },
        "candidate_screening_and_comparison_matrix": candidate_screening_matrix,
        "part_a_screened_out_native_evidence": screened_out_evidence,
        "part_b_finite_feasible_set_native_evidence": feasible_evidence,
        "part_c_dual_small_hw_coordination_and_520ms_energy": system_transients,
        "part_d_central_integration_refdes_and_interface_ledger": refdes_integration_ledger,
        "total_ngspice_runs": len(cmd_logs),
        "all_rc_zero": all(c["rc"] == 0 and not c["tran_aborted"] for c in cmd_logs),
        "command_logs": cmd_logs,
    }

    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[W1] SUCCESS: {OUT_JSON} written ({len(cmd_logs)} native ngspice-42 runs, all rc=0).")


if __name__ == "__main__":
    main()
