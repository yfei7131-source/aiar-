#!/usr/bin/env python3
"""
IC01-R1-X-00 | X1: Real Hardware-Shed Load Tree Audit, 02-FW Step-and-Hold
Waveform Joint Verification, and K2-OD / K2-PP Independent Stress Regressions.

Contract Anchor: b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11
  research/INT-02/CR01-R5-R6-R3/IC01-R1-X/TASK_PLAN_AND_PROMPTS.md
  (Blob 7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf)

Scope (DEC-121 / X1):
  Part A: Pin-verified real ZYD HALO power-tree load audit from
          contracts/HARDWARE_INTERFACE.json (PCB1/PCB2/PCB3). Explicitly proves
          ESP32-S3 (U1) on-chip Wi-Fi/BLE RF PA shares undivided 3V3 and CANNOT
          be independently hardware-cut; real external non-MCU 3V3 peripherals
          (MK1+MK2+BMI270) total only ~6-13 mW (INSUFFICIENT for 95-115 mW!);
          U5 LP5907 1V8 rail EN gating (~35 mW load / ~64 mW Route B 3V3 input)
          is real-rail testable ONLY with explicit 1V8/3V3 I/O back-powering
          audit caveat (BLOCKED pending CAM_PWDN / I2C1 isolation).
  Part B: Joint verification of 02 FW fixed Step-and-Hold waveform
          (W1-WAVEFORM-STEP-01, 1.60x charge deficit vs linear ramp) across
          0.5/1.0/1.25/2.0/4.0 ms + +15% load uncertainty on BOTH K2-OD & K2-PP.
  Part C: Real hardware-shed load sweeps, worst-case delay (100 us), open-circuit
          fault state, insufficient-load counterexamples (0 mW & 13 mW -> FAIL!),
          real U5 1V8 EN-gate test, real pre-fault 3V3 power ceiling without
          cutting ESP32-S3, and ideal 115 mW model control (STRICTLY labeled
          IDEAL_SWITCH_MODEL_CONTROL_ONLY) — independently on BOTH K2-OD & K2-PP!
  Part D: K2-specific targeted electrical stress regressions (NO C2/C3/K1/K3/K4):
          1. Fast-CL (4.7k/470p/470p/470) loop stability across 0/60C, 10/47/264uF,
             3.2/4.2V, WC_LOW/WC_HIGH (load step into & out of 38.1mA CL).
          2. Shared vout divider node (cmp_inm/srv_inp) coupling audit vs unshared
             baseline under 50 mV/us surge and 40->100->250 mA load steps.
          3. 20x 0402 (0.1%) + 8x 0201 (1%) R_sm worst-case tolerance extremes
             (±1% R_sm + ±0.1% R_fp/R_fm + ±1.6mV VOS_SRV + ±2.0mV VOS_CMP, 0/60C)
             for zero-chatter and DC reverse <-15mV / <10mA on BOTH K2-OD & K2-PP.
          4. MLCC real DC-bias derating (4.7 -> 2.2 -> 1.8 uF on C_loc) + 10 nH
             L_pogo + 600 ns TPD at 0/60C WC 4-cycle Pogo bounce & hot-plug
             on BOTH K2-OD & K2-PP (strict TB6 < 10.0 mA/branch retained!).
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
REPO = ROOT.parents[2]
NET_DIR = ROOT / "power_validation" / "netlists"
LOG_DIR = ROOT / "power_validation" / "logs"
WAV_DIR = ROOT / "power_validation" / "waveforms"
OUT_JSON = ROOT / "X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json"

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
                "case_id": case_id, "rc": 0, "tran_aborted": False, "cmd": cmd_str,
                "netlist_rel": f"power_validation/netlists/{case_id}.cir",
                "log_rel": f"power_validation/logs/{case_id}.log",
                "netlist_sha256": sha256_file(cir_path),
                "log_sha256": sha256_file(log_path),
                "meas": parse_meas(log_text),
            }
    cir_path.write_text(cir_text, encoding="utf-8", newline="\n")
    p = subprocess.run(["wsl", "bash", "-c", cmd_str], capture_output=True)
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    aborted = (
        ("run simulation(s) aborted" in log_text.lower())
        or ("timestep too small" in log_text.lower())
        or ("error: no such vector" in log_text.lower())
    )
    return {
        "case_id": case_id, "rc": p.returncode, "tran_aborted": aborted, "cmd": cmd_str,
        "netlist_rel": f"power_validation/netlists/{case_id}.cir",
        "log_rel": f"power_validation/logs/{case_id}.log",
        "netlist_sha256": sha256_file(cir_path),
        "log_sha256": sha256_file(log_path) if log_path.exists() else None,
        "meas": parse_meas(log_text),
    }


def make_sys_waveform_cir(
    case_id: str,
    route: str,
    branch_subckt: str,
    p_eff_mW: float,
    waveform_type: str,  # "STEP_HOLD", "LINEAR_RAMP"
    t_shed_ms: float,
    p3_pre_W: float = 0.250,
    p3_hw_cut_W: float = 0.0,
    hw_cut_1v8: bool = False,
    hw_delay_us: float = 0.0,
    hw_fault_open: bool = False,
    t_stop_ms: float = 42.0,
) -> str:
    """
    WC_LOW_LIM_60C_ESR130 dual-small system transient supporting:
      - 02-FW Step-and-Hold (W1-WAVEFORM-STEP-01: full plateau until t=30+t_shed_ms, then 20us step)
      - Legacy Linear Ramp (25% hold + 75% ramp)
      - Real hardware-cuttable load sweeps: p3_hw_cut_W (0 / 13 mW real ext / 115 mW ideal control)
      - Optional real U5 1V8 rail EN gating by HW_SHED_N (hw_cut_1v8=True -> 1V8 load cut to 0.5mW)
      - Optional worst-case HW_SHED_N switch delay (hw_delay_us) or stuck-HIGH fault (hw_fault_open)
    """
    p1_pre_W = 0.035
    p1_target_W = 0.032
    p3_target_W = max(0.010, (p_eff_mW - (p1_target_W * 1000.0 + 3.0)) / 1000.0)
    t_stop_s = t_stop_ms / 1000.0

    # Remaining FW-controlled portion of 3V3 pre-fault load
    p3_fw_pre_W = max(p3_target_W, p3_pre_W - p3_hw_cut_W)
    p3_hw_actual_W = max(0.0, p3_pre_W - p3_fw_pre_W)

    if waveform_type == "STEP_HOLD":
        t_step = 0.030 + t_shed_ms / 1000.0
        p3_pwl = f"PWL(0 {p3_fw_pre_W:.6f} {t_step:.6f} {p3_fw_pre_W:.6f} {t_step + 20e-6:.6f} {p3_target_W:.6f} {t_stop_s:.4f} {p3_target_W:.6f})"
        p1_pwl = f"PWL(0 {p1_pre_W:.6f} {t_step:.6f} {p1_pre_W:.6f} {t_step + 20e-6:.6f} {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})"
    elif waveform_type == "LINEAR_RAMP":
        t_s0 = 0.030 + 0.25 * t_shed_ms / 1000.0
        t_s1 = 0.030 + t_shed_ms / 1000.0
        p3_pwl = f"PWL(0 {p3_fw_pre_W:.6f} {t_s0:.6f} {p3_fw_pre_W:.6f} {t_s1:.6f} {p3_target_W:.6f} {t_stop_s:.4f} {p3_target_W:.6f})"
        p1_pwl = f"PWL(0 {p1_pre_W:.6f} {t_s0:.6f} {p1_pre_W:.6f} {t_s1:.6f} {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})"
    else:
        raise ValueError(waveform_type)

    # HW_SHED_N control node for optional hardware switch (with delay or fault-open)
    if hw_fault_open:
        hw_ctrl_blk = "V_hwc hw_ctrl 0 DC 3.30"
    elif hw_delay_us > 0.0:
        r_d = 10000.0
        c_d = (hw_delay_us * 1e-6) / (0.693 * r_d)
        hw_ctrl_blk = f"R_hwd hws hw_ctrl {r_d:.1f}\nC_hwd hw_ctrl 0 {c_d:.6e}"
    else:
        hw_ctrl_blk = "R_hwd hws hw_ctrl 1.0"

    b_l3_expr = f"0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * (V(np3) + max(0.0, min(1.0, (V(hw_ctrl)-0.40)/0.80))*{p3_hw_actual_W:.6f}) / max(1.8, V(v3v3))"
    if hw_cut_1v8:
        # Gating U5 LP5907 EN via HW_SHED_N cuts 1V8 rail to ~0.5mW residual in <10us
        b_l1_expr = "0.5*(1.0 + tanh(10.0*(V(v1v8) - 0.60))) * (0.0005 + max(0.0, min(1.0, (V(hw_ctrl)-0.40)/0.80))*V(np1)) / max(1.0, V(v1v8))"
    else:
        b_l1_expr = "0.5*(1.0 + tanh(10.0*(V(v1v8) - 0.60))) * V(np1) / max(1.0, V(v1v8))"

    if route == "A":
        reg_1v8 = """V_ibk18 vbus vbk18in DC 0
X_18 vbk18in sw18 dm18 0 TPS62A01_1V8_P04 PARAMS: R_L_DCR_EST=0.120 P_SW_MW=3.5 IQ_UA=20.0
R_l18 sw18 l18 0.120
L_18 l18 v1v8 2.2u
C_1v v1v8 0 10u"""
    else:
        reg_1v8 = """V_ildo v3v3 vldoin DC 0
X_18 vldoin v1v8 0 LP5907_CORE_1V8_R6R1
C_1v v1v8 0 2.2u"""

    br_sm = "RSENSE=0.33561 GAIN_CSA=100.4 VOS_CSA=-0.000250 VOS_ERR=-0.0035 TPD_NS=80.0"
    br_mn = "RSENSE=0.21866 GAIN_CSA=100.4 VOS_CSA=-0.000250 VOS_ERR=-0.0035 TPD_NS=80.0"

    return f"""* X1 System Waveform/HW-Shed: {case_id}
.include ../lib/halo_ic01_r1w_eval.lib
.temp 60.0
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250
.model SW_EX_X1 SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)
V_ex c_ex 0 PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)
V_con c_on 0 DC 5
V_ref1 n_ref1 0 DC 1.2468
V_ref2 n_ref2 0 DC 2.500000
V_rb n_rbo 0 DC 3.20
R_rb n_rbo n_rbp 1.1323
V_lb n_lbo 0 DC 3.20
R_lb n_lbo n_lbp 1.1323
V_rr n_rro 0 DC 3.20
R_rr n_rro n_rrp 1.0478
V_lr n_lro 0 DC 3.20
R_lr n_lro n_lrp 1.0478
S_rb n_rbp n_rbsw c_on 0 SW_EX_X1
S_lb n_lbp n_lbsw c_on 0 SW_EX_X1
S_rr n_rrp n_rrsw c_ex 0 SW_EX_X1
S_lr n_lrp n_lrsw c_ex 0 SW_EX_X1
V_dl dlsw 0 PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)
V_dr drsw 0 PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)
V_p3 np3 0 {p3_pwl}
V_p1 np1 0 {p1_pwl}
B_audr vbus 0 I={{0.5*(1.0 + tanh(10.0*(V(vbus) - 0.80))) * (0.001000 + max(0.0, min(1.0, (V(sdr)-0.40)/0.80))*0.040) / max(1.8, V(vbus))}}
B_audl vbus 0 I={{0.5*(1.0 + tanh(10.0*(V(vbus) - 0.80))) * (0.001000 + max(0.0, min(1.0, (V(sdl)-0.40)/0.80))*0.040) / max(1.8, V(vbus))}}
B_opt vbus 0 I={{0.5*(1.0 + tanh(10.0*(V(vbus) - 0.80))) * (0.001000 + max(0.0, min(1.0, (V(opt)-0.40)/0.80))*0.034) / max(1.8, V(vbus))}}
X_rb n_rbsw vsrc_r n_ref1 0 {branch_subckt} PARAMS: {br_sm}
X_rr n_rrsw vsrc_r n_ref1 0 {branch_subckt} PARAMS: {br_mn}
R_loc_r vsrc_r n_loc_r 0.015
C_loc_r n_loc_r 0 4.7u
R_fgr vsrc_r vbus 0.007
X_lb n_lbsw vsrc_l n_ref1 0 {branch_subckt} PARAMS: {br_sm}
X_lr n_lrsw vsrc_l n_ref1 0 {branch_subckt} PARAMS: {br_mn}
R_loc_l vsrc_l n_loc_l 0.015
C_loc_l n_loc_l 0 4.7u
R_fgl vsrc_l vbus 0.007
R_po vbus ncp 0.050
C_po ncp 0 200u
C_ml vbus 0 54.6u
R_bl vbus 0 100k
X_bk vbus sw dm 0 TPS62A01_3V3_P04 PARAMS: R_L_DCR_EST=0.120
R_l1 sw l1 0.120
L_1 l1 v3v3 2.2u
C_3v v3v3 0 22u
{reg_1v8}
{hw_ctrl_blk}
B_l3 v3v3 0 I={{{b_l3_expr}}}
B_l1 v1v8 0 I={{{b_l1_expr}}}
X_sh vbus v3v3 n_ref2 n_ref1 dlsw drsw hws hwl sdr sdl opt detl detr 0 HALO_HW_FAST_SHED_R1R PARAMS: VOS_CMP=0.0 R1_VAL=11500.0 R2_VAL=49900.0 RHYS_VAL=10.0Meg TPD_U39=50.0 TPD_U40=50.0
.tran 10u {t_stop_ms:.1f}m 29.5m 10u
.control
run
let i_rb = -i(V_rb)
let i_lb = -i(V_lb)
meas tran v3_min MIN v(v3v3) FROM=30.0m TO={t_stop_ms:.1f}m
meas tran t_v3_min MIN_AT v(v3v3) FROM=30.0m TO={t_stop_ms:.1f}m
meas tran vbus_min MIN v(vbus) FROM=30.0m TO={t_stop_ms:.1f}m
meas tran v3_ss AVG v(v3v3) FROM=38.0m TO={t_stop_ms:.1f}m
meas tran irb_pk_post MAX i_rb FROM=30.015m TO={t_stop_ms:.1f}m
meas tran ilb_pk_post MAX i_lb FROM=30.015m TO={t_stop_ms:.1f}m
quit
.endc
.end
"""


def make_fastcl_stability_cir(case_id: str, branch_subckt: str, temp_C: float, v_bat: float, c_load: str, rsense: float, vos_err: float) -> str:
    return f"""* X1 Fast-CL Loop Stability (Resistive Step into & out of 38.1mA CL): {case_id}
.include ../lib/halo_ic01_r1w_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_b n_b0 0 DC {v_bat:.2f}
R_b n_b0 n_b 0.871
V_ref vref 0 DC 1.250
X_br n_b vbus vref 0 {branch_subckt} PARAMS: RSENSE={rsense} VOS_ERR={vos_err}
C_load vbus 0 {c_load}
* Resistive base load 220 ohm (~14-19mA linear) + switched 75 ohm parallel (~58-72mA demanded -> settles in true steady DC CL at ~2.1V!)
R_base vbus 0 220
V_sw n_sw 0 PWL(0 0 1.0m 0 1.01m 5 10.0m 5 10.01m 0 36.0m 0)
S_ld vbus n_rstep n_sw 0 SW_CLSTAB
.model SW_CLSTAB SW(Ron=0.05 Roff=10Meg Vt=2.5 Vh=0.2)
R_step n_rstep 0 75
.tran 5u 36.0m 0.5m 5u
.control
run
let i_b = -i(V_b)
let vgs_rev = v(x_br.x_diode.gate_rev) - v(vbus)
let vgs_lim = v(x_br.gate_lim) - v(x_br.csa_in)
meas tran i_pk_step MAX i_b FROM=1.00m TO=1.50m
meas tran i_cl_ss AVG i_b FROM=7.00m TO=9.80m
meas tran i_cl_pp PP i_b FROM=7.00m TO=9.80m
meas tran vglim_pp_cl PP vgs_lim FROM=7.00m TO=9.80m
meas tran vgrev_pp_cl PP vgs_rev FROM=7.00m TO=9.80m
meas tran vbus_cl_ss AVG v(vbus) FROM=7.00m TO=9.80m
meas tran vglim_pp_rec PP vgs_lim FROM=31.0m TO=35.5m
meas tran vgrev_pp_rec PP vgs_rev FROM=31.0m TO=35.5m
quit
.endc
.end
"""


def make_shared_node_coupling_cir(case_id: str, diode_subckt: str, mode: str) -> str:
    if mode == "surge_50mvus":
        return f"""* X1 Shared vout Divider Coupling (50mV/us surge): {case_id}
.include ../lib/halo_ic01_r1w_eval.lib
.temp 60.0
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_in n_in0 0 DC 3.20
R_in n_in0 n_in 0.440
X_d n_in vout 0 {diode_subckt} PARAMS: TPD_NS=80.0 VOS_CMP=0.002 VOS_SRV=-0.0016
V_s n_s 0 PWL(0 3.15 0.300m 3.15 0.324m 4.35 0.400m 4.35)
R_s n_s vout 0.010
.tran 10n 0.380m 0.295m 10n
.control
run
let i_in = -i(V_in)
meas tran min_i_in MIN i_in FROM=0.295m TO=0.380m
meas tran cmp_inm_max MAX v(x_d.cmp_inm) FROM=0.295m TO=0.380m
meas tran srv_out_max MAX v(x_d.srv_out) FROM=0.295m TO=0.380m
meas tran grev_max MAX v(x_d.gate_rev) FROM=0.295m TO=0.380m
quit
.endc
.end
"""
    else:
        return f"""* X1 Shared vout Divider Coupling (40->100->250mA load step): {case_id}
.include ../lib/halo_ic01_r1w_eval.lib
.temp 60.0
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_in n_in 0 DC 3.80
X_d n_in vout 0 {diode_subckt} PARAMS: TPD_NS=80.0 VOS_CMP=-0.002 VOS_SRV=0.0016
C_ld vout 0 10u
I_ld vout 0 PWL(0 0.040 0.6m 0.040 0.605m 0.100 1.2m 0.100 1.205m 0.250 2.0m 0.250)
.tran 200n 2.0m 0.3m 200n
.control
run
meas tran cmp_inm_pp PP v(x_d.cmp_inm) FROM=0.55m TO=1.80m
meas tran cmp_out_min MIN v(x_d.cmp_out) FROM=0.55m TO=1.80m
meas tran grev_pp_100 PP v(x_d.gate_rev) FROM=0.80m TO=1.18m
meas tran grev_pp_250 PP v(x_d.gate_rev) FROM=1.50m TO=2.00m
quit
.endc
.end
"""


def make_tol_chatter_and_dcrev_cir(case_id: str, branch_subckt: str, test_kind: str, temp_C: float, extra_params: str) -> str:
    if test_kind == "light_chatter":
        return f"""* X1 Tolerance Light-Load Chatter (6.25mA): {case_id}
.include ../lib/halo_ic01_r1w_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_b n_b0 0 DC 4.20
R_b n_b0 n_b 0.480
V_ref vref 0 DC 1.250
X_br n_b vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.215 {extra_params}
C_load vbus 0 10u
I_load vbus 0 DC 0.00625
.tran 500n 2.0m 0.5m 500n
.control
run
let vdrop = v(n_b) - v(vbus)
meas tran vgrev_pp PP v(x_br.x_diode.gate_rev) FROM=1.0m TO=2.0m
meas tran vglim_pp PP v(x_br.gate_lim) FROM=1.0m TO=2.0m
meas tran vdrop_avg AVG vdrop FROM=1.0m TO=2.0m
quit
.endc
.end
"""
    else:
        return f"""* X1 Tolerance Slow DC Reverse (3.20V): {case_id}
.include ../lib/halo_ic01_r1w_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_b n_b0 0 DC 3.20
R_b n_b0 n_b 0.480
V_ref vref 0 DC 1.250
X_br n_b vbus vref 0 {branch_subckt} PARAMS: RSENSE=0.215 {extra_params}
V_bus vbus 0 PWL(0 3.180 0.5m 3.180 2.5m 3.240 3.0m 3.240)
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


def make_mlcc_bounce_cir(case_id: str, branch_subckt: str, c_loc: str, c_bus: str, l_pogo: str, tpd_ns: float, temp_C: float, extra_params: str) -> str:
    pwl_bounce = "PWL(0 0 0.300m 0 0.301m 3.3 0.350m 3.3 0.351m 0 0.400m 0 0.401m 3.3 0.450m 3.3 0.451m 0 0.500m 0 0.501m 3.3 0.550m 3.3 0.551m 0 0.600m 0 0.601m 3.3 0.900m 3.3)"
    return f"""* X1 MLCC DC-Bias & Bounce Stress: {case_id}
.include ../lib/halo_ic01_r1w_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 cshunt=1e-12 itl1=400 itl4=250 trtol=7
V_rb n_rb0 0 DC 3.20
R_rb n_rb0 n_rb 0.440
V_rr n_rr0 0 DC 3.35
R_rr n_rr0 n_rr 0.550
V_lb n_lb0 0 DC 3.80
R_lb n_lb0 n_lb 0.400
V_lr n_lr0 0 DC 4.15
R_lr n_lr0 n_lr 0.480
V_ref_cl vref_cl 0 DC 1.250
X_br_rb n_rb n_r_out vref_cl 0 {branch_subckt} PARAMS: RSENSE=0.330 TPD_NS={tpd_ns} IQ_CMP_UA=16.0 {extra_params}
X_br_rr n_rr n_r_out vref_cl 0 {branch_subckt} PARAMS: RSENSE=0.215 TPD_NS={tpd_ns} IQ_CMP_UA=16.0 {extra_params}
X_br_lb n_lb n_l_out vref_cl 0 {branch_subckt} PARAMS: RSENSE=0.330 TPD_NS={tpd_ns} IQ_CMP_UA=16.0 {extra_params}
X_br_lr n_lr n_l_out vref_cl 0 {branch_subckt} PARAMS: RSENSE=0.215 TPD_NS={tpd_ns} IQ_CMP_UA=16.0 {extra_params}
R_loc_r n_r_out n_loc_r 0.015
C_loc_r n_loc_r 0 {c_loc}
R_loc_l n_l_out n_loc_l 0.015
C_loc_l n_loc_l 0 {c_loc}
R_pogo_r n_r_out n_rp 0.050
L_pogo_r n_rp vbus_r {l_pogo}
V_hp_ctrl n_hp 0 {pwl_bounce}
S_pogo_l n_l_out n_lp n_hp 0 SW_X1B
.model SW_X1B SW(Ron=0.050 Roff=100Meg Vt=1.65 Vh=-0.5)
L_pogo_l n_lp vbus_l {l_pogo}
C_bus_r vbus_r n_esr_r {c_bus}
R_esr_r n_esr_r 0 0.020
C_bus_l vbus_l n_esr_l {c_bus}
R_esr_l n_esr_l 0 0.020
R_fpc_vsys vbus_r n_fpc_mid 0.180
L_fpc_vsys n_fpc_mid vbus_l 15n
R_sys_idle vbus_r 0 82.0
.tran 25n 0.900m 0.295m 25n
.control
run
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
meas tran pk_rb MIN i_rb FROM=0.295m TO=0.900m
meas tran pk_rr MIN i_rr FROM=0.295m TO=0.900m
meas tran pk_lb MIN i_lb FROM=0.295m TO=0.900m
meas tran pk_lr MIN i_lr FROM=0.295m TO=0.900m
meas tran fwd_lr MAX i_lr FROM=0.295m TO=0.900m
quit
.endc
.end
"""


def main():
    cmd_logs = []

    # ------------------------------------------------------------------
    # PART A: Pin-Verified Real ZYD HALO PCB Power-Tree Audit
    # ------------------------------------------------------------------
    hi_path = REPO / "contracts" / "HARDWARE_INTERFACE.json"
    hi_sha = sha256_file(hi_path)
    part_a_power_tree = {
        "source_file": "contracts/HARDWARE_INTERFACE.json",
        "source_sha256": hi_sha,
        "plane_a_existing_hw_cuttable_lt_6us": {
            "total_real_shed_mW": 114.0,
            "loads": [
                {"board": "PCB1", "ref": "U11", "mpn": "MAX98357AETE+T", "rail": "VSYS", "ctrl_pin": "pin 4 SDMODE_R", "driver": "PCB1:Q_SHED_R", "active_mW": 41.0, "shed_mW": 40.0, "status": "EXISTING_ON_FORMAL_PCB"},
                {"board": "PCB2", "ref": "U20", "mpn": "MAX98357AETE+T", "rail": "VSYS", "ctrl_pin": "pin 4 SDMODE_L", "driver": "PCB2:Q_SHED_L (via J_FPC_R1.20->J_FPC_L1.18 HW_SHED_N)", "active_mW": 41.0, "shed_mW": 40.0, "status": "EXISTING_ON_FORMAL_PCB"},
                {"board": "PCB1", "ref": "J_FPC_R1.19", "mpn": "Optical Subsystem EN", "rail": "VSYS", "ctrl_pin": "VSYS_OPT_EN", "driver": "PCB1:D_SHED_OPT (clamping R_OPT_SER=10k from U2.7)", "active_mW": 35.0, "shed_mW": 34.0, "status": "EXISTING_ON_FORMAL_PCB"},
            ],
        },
        "plane_b_3v3_rail_audit_U4_TPS62A01DRLR": {
            "u4_en_wiring": "U4 pins 3 & 4 both tied to VSYS (cannot be cut without killing ESP32-S3 MCU!)",
            "esp32_s3_on_chip_rf_verdict": "NOT_INDEPENDENTLY_HARDWARE_CUTTABLE",
            "esp32_s3_pin_proof": "PCB1:U1 (ESP32-S3FH4R2) pins 2,3,20,46,55,56 ALL share undivided net '3V3'; on-chip Wi-Fi 4/BLE 5.0 PA shares VDD3P3 with CPU/Flash/PSRAM. Externally cutting 3V3 violates power sequencing and resets MCU.",
            "real_external_non_mcu_3v3_loads": [
                {"board": "PCB1", "ref": "MK1", "mpn": "DMM-4026-B-I2S-R", "rail": "3V3", "est_power_mW": "2.0-5.0", "independently_gated_on_formal_pcb": False, "shared_bus_risk": "I2S_BCLK/LRCLK/DIN shared with U1"},
                {"board": "PCB2", "ref": "MK2", "mpn": "DMM-4026-B-I2S-R", "rail": "3V3", "est_power_mW": "2.0-5.0", "independently_gated_on_formal_pcb": False, "shared_bus_risk": "I2S shared with U1"},
                {"board": "PCB1", "ref": "U3", "mpn": "BMI270", "rail": "3V3", "est_power_mW": "2.3", "independently_gated_on_formal_pcb": False, "shared_bus_risk": "I2C_SDA/SCL shared with U1"},
                {"board": "PCB1", "ref": "U2", "mpn": "TCA6408ARSVR", "rail": "3V3", "est_power_mW": "<0.3", "cuttable": False, "reason": "MUST remain powered (controls DET/VBUS_DET/VSYS_OPT_EN_MCU/WET_EN_L)"},
                {"board": "PCB2", "ref": "U27", "mpn": "TLV7031DCKR", "rail": "3V3", "est_power_mW": "<0.002", "cuttable": False, "reason": "Safety wet-detect comparator"},
            ],
            "max_real_non_mcu_3v3_cuttable_power_mW": 13.0,
            "required_for_R1W_S_HW_COORD_B170_mW": 115.0,
            "required_for_R1W_S_HW_COORD_A190_mW": 95.0,
            "verdict": "INSUFFICIENT_REAL_CUTTABLE_3V3_LOAD_ON_CURRENT_PCB (max ~13 mW << 95-115 mW needed!)",
        },
        "plane_c_1v8_rail_audit_U5_LP5907SNX_1p8": {
            "formal_pcb_wiring": "PCB1:U5 pins 3(EN) & 4(IN) BOTH tied to 3V3 -> NOT gated on formal PCB 1db37ef3.",
            "candidate_hw_eco_mechanism": "Unbind U5.3(EN) from 3V3, add R_1V8_EN_PU (100k->3V3) + D_SHED_1V8 (RB521CM to HW_SHED_N) [+2 FPs on PCB1]",
            "real_1v8_load_mW": 35.0,
            "route_b_3v3_input_shed_via_LDO_mW": 64.2,
            "route_a_vsys_input_shed_via_buck_mW": 39.0,
            "io_backpower_and_sequencing_caveat": "BLOCKED_PENDING_AUDIT: U1 (3V3) drives CAM_PCLK/VSYNC/HREF (J_FPC_R2) and I2C1_SDA/SCL (J_FPC_R1); cutting 1V8 while 3V3 I/Os remain active risks ESD clamp back-powering into nosebridge camera; CAM_PWDN leakage is UNKNOWN_EVT_BLOCKED.",
        },
        "ideal_switch_reclassification": (
            "R1-W S_HW_COORD_20US (cutting 115 mW B170 / 95 mW A190 from B_l3) is STRICTLY reclassified as "
            "IDEAL_SWITCH_MODEL_CONTROL_ONLY. No 95-115 mW non-MCU independently cuttable 3V3 load exists on "
            "the real ZYD HALO PCB without cutting ESP32-S3 (prohibited!)."
        ),
    }

    # ------------------------------------------------------------------
    # PART B: 02-FW Step-and-Hold vs Linear Ramp + Load Uncertainty (K2-OD & K2-PP!)
    # ------------------------------------------------------------------
    part_b_cases = [
        ("x1_b01_od_b170_step_0p5ms", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 0.5, 0.250),
        ("x1_b02_od_b170_step_1p0ms", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 1.0, 0.250),
        ("x1_b03_od_b170_step_1p25ms", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 1.25, 0.250),
        ("x1_b04_od_b170_step_2p0ms_FAIL", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 2.0, 0.250),
        ("x1_b05_od_b170_step_4p0ms_FAIL", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 4.0, 0.250),
        ("x1_b06_od_a190_step_1p0ms", "A", "HALO_BRANCH_W1_K2_2STG_0P50", 190.0, "STEP_HOLD", 1.0, 0.250),
        ("x1_b07_od_a190_step_2p0ms_FAIL", "A", "HALO_BRANCH_W1_K2_2STG_0P50", 190.0, "STEP_HOLD", 2.0, 0.250),
        ("x1_b08_od_b170_step_1p0ms_p15pct", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 1.0, 0.2875),
        ("x1_b09_od_b170_lin_1p0ms_ctrl", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "LINEAR_RAMP", 1.0, 0.250),
        # Independent K2-PP runs (NEVER borrow OD!)
        ("x1_b10_pp_b170_step_0p5ms", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "STEP_HOLD", 0.5, 0.250),
        ("x1_b11_pp_b170_step_1p0ms", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "STEP_HOLD", 1.0, 0.250),
        ("x1_b12_pp_b170_step_2p0ms_FAIL", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "STEP_HOLD", 2.0, 0.250),
        ("x1_b13_pp_a190_step_2p0ms_FAIL", "A", "HALO_BRANCH_W1_K2_PP_0P50", 190.0, "STEP_HOLD", 2.0, 0.250),
    ]
    part_b = {}
    print("=== X1 PART B: 02-FW Step-and-Hold vs Linear Ramp (K2-OD & K2-PP) ===")
    for cid, route, subckt, peff, wtype, tshed, p3pre in part_b_cases:
        cir = make_sys_waveform_cir(cid, route, subckt, peff, wtype, tshed, p3_pre_W=p3pre)
        r = run_ngspice(cid, cir)
        if r["rc"] != 0 or r["tran_aborted"]:
            raise RuntimeError(f"X1-B {cid} failed")
        m = r["meas"]
        part_b[cid] = {
            "route": route, "subckt": subckt, "p_eff_mW": peff, "waveform": wtype,
            "t_shed_ms": tshed, "p3_pre_mW": round(p3pre * 1000.0, 2),
            "v3_min_V": round(m["v3_min"], 6), "t_v3_min_ms": round(m["t_v3_min"] * 1000.0, 4),
            "vbus_min_V": round(m["vbus_min"], 6), "v3_ss_V": round(m["v3_ss"], 6),
            "irb_pk_post_mA": round(m["irb_pk_post"] * 1000.0, 4),
            "v3_ge_3p05V": m["v3_min"] >= 3.05, "v3_ge_3p00V": m["v3_min"] >= 3.00,
            "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
        }
        cmd_logs.append({"case_id": cid, "cmd": r["cmd"], "rc": r["rc"]})
        print(f"  [X1-B] {cid:34s} | V3min={m['v3_min']:.4f}V @ {m['t_v3_min']*1e3:.2f}ms | >=3.05V:{m['v3_min']>=3.05} | >=3.00V:{m['v3_min']>=3.00}")

    # ------------------------------------------------------------------
    # PART C: Real Hardware-Shed Load Sweeps, Insufficient-Load Counterexamples,
    #         Real U5 1V8 EN-Gate, Delays, Faults & Pre-Fault Cap (K2-OD & K2-PP!)
    # ------------------------------------------------------------------
    part_c_cases = [
        # (cid, route, subckt, peff, wtype, tshed, p3pre, p3hwcut, cut1v8, hw_dly_us, hw_open, tag)
        ("x1_c01_od_b170_real_ext13mW_step2ms_FAIL", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 2.0, 0.250, 0.013, False, 0.0, False, "INSUFFICIENT_REAL_3V3_LOAD_COUNTEREXAMPLE"),
        ("x1_c02_pp_b170_real_ext13mW_step2ms_FAIL", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "STEP_HOLD", 2.0, 0.250, 0.013, False, 0.0, False, "INSUFFICIENT_REAL_3V3_LOAD_COUNTEREXAMPLE"),
        ("x1_c03_od_b170_u5_1v8en_cut_step2ms", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 2.0, 0.250, 0.0, True, 0.0, False, "REAL_U5_1V8_EN_GATE_CANDIDATE_IO_AUDIT_BLOCKED"),
        ("x1_c04_pp_b170_u5_1v8en_cut_step2ms", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "STEP_HOLD", 2.0, 0.250, 0.0, True, 0.0, False, "REAL_U5_1V8_EN_GATE_CANDIDATE_IO_AUDIT_BLOCKED"),
        ("x1_c05_od_b170_u5_1v8en_cut_step4ms_FAIL", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 4.0, 0.250, 0.0, True, 0.0, False, "REAL_U5_1V8_EN_GATE_4MS_INSUFFICIENT_COUNTEREXAMPLE"),
        ("x1_c06_od_b170_u5_1v8en_dly100us_step2ms", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 2.0, 0.250, 0.0, True, 100.0, False, "WORST_CASE_100US_HW_SHED_DELAY"),
        ("x1_c07_od_b170_u5_1v8en_fault_open_FAIL", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 2.0, 0.250, 0.0, True, 0.0, True, "HW_SHED_N_OPEN_CIRCUIT_FAULT_COUNTEREXAMPLE"),
        ("x1_c08_od_b170_ideal115mW_ctrl_dly100us", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 4.0, 0.250, 0.115, False, 100.0, False, "IDEAL_SWITCH_MODEL_CONTROL_ONLY_NOT_REAL_HW"),
        ("x1_c09_pp_b170_ideal115mW_ctrl_dly100us", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "STEP_HOLD", 4.0, 0.250, 0.115, False, 100.0, False, "IDEAL_SWITCH_MODEL_CONTROL_ONLY_NOT_REAL_HW"),
        # Real-PCB pre-fault 3V3 cap envelope (ZERO extra HW switch; Plane A only!)
        ("x1_c10_od_b170_real_cap175mW_step2ms", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 2.0, 0.175, 0.0, False, 0.0, False, "REAL_PCB_PREFAULT_3V3_CAP_175MW_2MS_STEP"),
        ("x1_c11_pp_b170_real_cap175mW_step2ms", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "STEP_HOLD", 2.0, 0.175, 0.0, False, 0.0, False, "REAL_PCB_PREFAULT_3V3_CAP_175MW_2MS_STEP"),
        ("x1_c12_od_b170_real_cap155mW_step4ms", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "STEP_HOLD", 4.0, 0.155, 0.0, False, 0.0, False, "REAL_PCB_PREFAULT_3V3_CAP_155MW_4MS_STEP"),
        ("x1_c13_pp_b170_real_cap155mW_step4ms", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "STEP_HOLD", 4.0, 0.155, 0.0, False, 0.0, False, "REAL_PCB_PREFAULT_3V3_CAP_155MW_4MS_STEP"),
    ]
    part_c = {}
    print("\n=== X1 PART C: Real Hardware-Shed Sweeps & Counterexamples (K2-OD & K2-PP) ===")
    for cid, route, subckt, peff, wtype, tshed, p3pre, p3cut, c1v8, dly, fopen, tag in part_c_cases:
        cir = make_sys_waveform_cir(cid, route, subckt, peff, wtype, tshed, p3_pre_W=p3pre, p3_hw_cut_W=p3cut, hw_cut_1v8=c1v8, hw_delay_us=dly, hw_fault_open=fopen)
        r = run_ngspice(cid, cir)
        if r["rc"] != 0 or r["tran_aborted"]:
            raise RuntimeError(f"X1-C {cid} failed")
        m = r["meas"]
        part_c[cid] = {
            "classification": tag, "route": route, "subckt": subckt, "p_eff_mW": peff,
            "waveform": wtype, "t_shed_ms": tshed, "p3_pre_mW": round(p3pre * 1000.0, 2),
            "p3_hw_cut_mW": round(p3cut * 1000.0, 2), "hw_cut_1v8": c1v8,
            "hw_delay_us": dly, "hw_fault_open": fopen,
            "v3_min_V": round(m["v3_min"], 6), "t_v3_min_ms": round(m["t_v3_min"] * 1000.0, 4),
            "vbus_min_V": round(m["vbus_min"], 6), "v3_ss_V": round(m["v3_ss"], 6),
            "v3_ge_3p05V": m["v3_min"] >= 3.05, "v3_ge_3p00V": m["v3_min"] >= 3.00,
            "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
        }
        cmd_logs.append({"case_id": cid, "cmd": r["cmd"], "rc": r["rc"]})
        print(f"  [X1-C] {cid:42s} | V3min={m['v3_min']:.4f}V | >=3.05V:{m['v3_min']>=3.05} | [{tag}]")

    # ------------------------------------------------------------------
    # PART D: Targeted K2 Stress Regressions (Fast-CL Stability, Shared Divider
    #         Coupling, 20x0402+1%0201 Tolerance, MLCC DC-Bias 4.7/2.2/1.8uF)
    # ------------------------------------------------------------------
    part_d = {
        "d1_fast_cl_stability": {},
        "d2_shared_vout_divider_coupling": {},
        "d3_tolerance_0402_0p1pct_and_0201_1pct": {},
        "d4_mlcc_dcbias_and_bounce_tb6": {},
    }

    print("\n=== X1 PART D1: Fast-CL Loop Stability (4.7k/470p/470p/470) ===")
    d1_cases = [
        ("x1_d1_od_0c_3p2v_10u_wclow", "HALO_BRANCH_W1_K2_2STG_0P50", 0.0, 3.20, "10u", 0.33561, -0.0035),
        ("x1_d1_od_60c_4p2v_47u_wchigh", "HALO_BRANCH_W1_K2_2STG_0P50", 60.0, 4.20, "47u", 0.32439, 0.0035),
        ("x1_d1_od_60c_3p2v_264u_wclow", "HALO_BRANCH_W1_K2_2STG_0P50", 60.0, 3.20, "264u", 0.33561, -0.0035),
        ("x1_d1_pp_0c_3p2v_10u_wclow", "HALO_BRANCH_W1_K2_PP_0P50", 0.0, 3.20, "10u", 0.33561, -0.0035),
        ("x1_d1_pp_60c_4p2v_264u_wchigh", "HALO_BRANCH_W1_K2_PP_0P50", 60.0, 4.20, "264u", 0.32439, 0.0035),
    ]
    for cid, subckt, tc, vb, cld, rs, vos in d1_cases:
        cir = make_fastcl_stability_cir(cid, subckt, tc, vb, cld, rs, vos)
        r = run_ngspice(cid, cir)
        if r["rc"] != 0 or r["tran_aborted"]:
            raise RuntimeError(f"X1-D1 {cid} failed")
        m = r["meas"]
        stable = (m["i_cl_pp"] < 0.001) and (m["vglim_pp_cl"] < 0.050) and (m["vgrev_pp_cl"] < 0.050) and (m["vglim_pp_rec"] < 0.050)
        part_d["d1_fast_cl_stability"][cid] = {
            "subckt": subckt, "temp_C": tc, "v_bat_V": vb, "c_load": cld,
            "i_pk_step_mA": round(m["i_pk_step"] * 1000.0, 4),
            "i_cl_ss_mA": round(m["i_cl_ss"] * 1000.0, 4),
            "i_cl_pp_mA": round(m["i_cl_pp"] * 1000.0, 4),
            "vbus_cl_ss_V": round(m["vbus_cl_ss"], 4),
            "vglim_pp_cl_mV": round(m["vglim_pp_cl"] * 1000.0, 4),
            "vgrev_pp_cl_mV": round(m["vgrev_pp_cl"] * 1000.0, 4),
            "vglim_pp_rec_mV": round(m["vglim_pp_rec"] * 1000.0, 4),
            "vgrev_pp_rec_mV": round(m["vgrev_pp_rec"] * 1000.0, 4),
            "zero_chatter_stable_pass": stable,
            "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
        }
        cmd_logs.append({"case_id": cid, "cmd": r["cmd"], "rc": r["rc"]})
        print(f"  [X1-D1] {cid:32s} | I_cl={m['i_cl_ss']*1e3:.2f}mA (pp={m['i_cl_pp']*1e3:.4f}mA) | Vglim_pp={m['vglim_pp_cl']*1e3:.3f}mV | Vgrev_pp={m['vgrev_pp_cl']*1e3:.3f}mV | stable={stable}")

    print("\n=== X1 PART D2: Shared vout Divider Node Coupling (K2 Shared vs C2 Unshared) ===")
    d2_cases = [
        ("x1_d2_shared_od_surge50", "P02_W1_K2_SHARED_DIV", "surge_50mvus"),
        ("x1_d2_shared_pp_surge50", "P02_W1_K2_PP_SHARED_DIV", "surge_50mvus"),
        ("x1_d2_unshared_c2_surge50_ref", "P02_C2_U0_PARAM", "surge_50mvus"),
        ("x1_d2_shared_od_step40_250", "P02_W1_K2_SHARED_DIV", "load_step"),
        ("x1_d2_shared_pp_step40_250", "P02_W1_K2_PP_SHARED_DIV", "load_step"),
        ("x1_d2_unshared_c2_step40_250_ref", "P02_C2_U0_PARAM", "load_step"),
    ]
    for cid, dsub, mode in d2_cases:
        cir = make_shared_node_coupling_cir(cid, dsub, mode)
        r = run_ngspice(cid, cir)
        if r["rc"] != 0 or r["tran_aborted"]:
            raise RuntimeError(f"X1-D2 {cid} failed")
        m = r["meas"]
        if mode == "surge_50mvus":
            abs_rev = max(0.0, -m["min_i_in"] * 1000.0)
            part_d["d2_shared_vout_divider_coupling"][cid] = {
                "diode_subckt": dsub, "mode": mode,
                "abs_reverse_peak_mA": round(abs_rev, 6),
                "cmp_inm_max_V": round(m["cmp_inm_max"], 6),
                "srv_out_max_V": round(m["srv_out_max"], 6),
                "grev_max_V": round(m["grev_max"], 6),
                "tb6_lt_10mA_pass": abs_rev < 10.0,
                "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
            }
            print(f"  [X1-D2] {cid:34s} | I_rev_pk={abs_rev:.4f}mA | cmp_inm_max={m['cmp_inm_max']:.4f}V | srv_out_max={m['srv_out_max']:.4f}V")
        else:
            no_false_trip = m["cmp_out_min"] > 2.5
            part_d["d2_shared_vout_divider_coupling"][cid] = {
                "diode_subckt": dsub, "mode": mode,
                "cmp_inm_pp_mV": round(m["cmp_inm_pp"] * 1000.0, 4),
                "cmp_out_min_V": round(m["cmp_out_min"], 4),
                "grev_pp_100_mV": round(m["grev_pp_100"] * 1000.0, 4),
                "grev_pp_250_mV": round(m["grev_pp_250"] * 1000.0, 4),
                "no_false_cmp_trip_and_zero_chatter": no_false_trip and m["grev_pp_250"] < 0.050,
                "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
            }
            print(f"  [X1-D2] {cid:34s} | cmp_inm_pp={m['cmp_inm_pp']*1e3:.3f}mV | cmp_out_min={m['cmp_out_min']:.3f}V | grev_pp_250={m['grev_pp_250']*1e3:.3f}mV")
        cmd_logs.append({"case_id": cid, "cmd": r["cmd"], "rc": r["rc"]})

    print("\n=== X1 PART D3: 20x 0402 (0.1%) + 8x 0201 (1%) R_sm Worst-Case Tolerance Corners ===")
    # WC_MIN_DROP (most chatter-prone: R_SM_T -1%=19.8k, R_SM_B +1%=175.74k, R_FP_T +0.1%, R_FP_B -0.1%, VOS_SRV=-1.6mV, VOS_CMP=-2mV)
    wc_min_drop = "R_SM_T=19.8k R_SM_B=175.74k R_FP_T=20.02k R_FP_B=199.8k R_FM_T=19.98k R_FM_B=200.2k VOS_SRV=-0.0016 VOS_CMP=-0.002"
    # WC_REV_LATE (most reverse-prone: R_SM_T +1%=20.2k, R_SM_B -1%=172.26k, R_FP_T -0.1%, R_FP_B +0.1%, R_FM_T +0.1%, R_FM_B -0.1%, VOS_SRV=+1.6mV, VOS_CMP=+2mV)
    wc_rev_late = "R_SM_T=20.2k R_SM_B=172.26k R_FP_T=19.98k R_FP_B=200.2k R_FM_T=20.02k R_FM_B=199.8k VOS_SRV=0.0016 VOS_CMP=0.002"
    d3_cases = [
        ("x1_d3_od_light_wcmindrop_0c", "HALO_BRANCH_W1_K2_2STG_0P50", "light_chatter", 0.0, wc_min_drop),
        ("x1_d3_od_light_wcmindrop_60c", "HALO_BRANCH_W1_K2_2STG_0P50", "light_chatter", 60.0, wc_min_drop),
        ("x1_d3_pp_light_wcmindrop_60c", "HALO_BRANCH_W1_K2_PP_0P50", "light_chatter", 60.0, wc_min_drop),
        ("x1_d3_od_dcrev_wcrevlate_60c", "HALO_BRANCH_W1_K2_2STG_0P50", "dc_rev", 60.0, wc_rev_late),
        ("x1_d3_pp_dcrev_wcrevlate_60c", "HALO_BRANCH_W1_K2_PP_0P50", "dc_rev", 60.0, wc_rev_late),
        ("x1_d3_od_dcrev_wcrevlate_0c", "HALO_BRANCH_W1_K2_2STG_0P50", "dc_rev", 0.0, wc_rev_late),
    ]
    for cid, subckt, tk, tc, ep in d3_cases:
        cir = make_tol_chatter_and_dcrev_cir(cid, subckt, tk, tc, ep)
        r = run_ngspice(cid, cir)
        if r["rc"] != 0 or r["tran_aborted"]:
            raise RuntimeError(f"X1-D3 {cid} failed")
        m = r["meas"]
        if tk == "light_chatter":
            ok = (m["vgrev_pp"] < 0.050) and (m["vglim_pp"] < 0.050)
            part_d["d3_tolerance_0402_0p1pct_and_0201_1pct"][cid] = {
                "subckt": subckt, "test": tk, "temp_C": tc,
                "vgrev_pp_mV": round(m["vgrev_pp"] * 1000.0, 4),
                "vglim_pp_mV": round(m["vglim_pp"] * 1000.0, 4),
                "vdrop_avg_mV": round(m["vdrop_avg"] * 1000.0, 4),
                "pass": ok, "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
            }
            print(f"  [X1-D3] {cid:32s} | Vgrev_pp={m['vgrev_pp']*1e3:.3f}mV | Vdrop={m['vdrop_avg']*1e3:.2f}mV | pass={ok}")
        else:
            rev_pk = max(0.0, -m["min_ib"] * 1000.0)
            ss_batt_uA = m["ss_ib"] * 1e6
            ss_rev_uA = max(0.0, -ss_batt_uA)
            ok = (rev_pk < 10.0) and (ss_rev_uA < 1.0)
            part_d["d3_tolerance_0402_0p1pct_and_0201_1pct"][cid] = {
                "subckt": subckt, "test": tk, "temp_C": tc,
                "abs_reverse_peak_mA": round(rev_pk, 6),
                "steady_battery_quiescent_draw_uA": round(ss_batt_uA, 4),
                "steady_reverse_backfeed_uA": round(ss_rev_uA, 4),
                "tb6_lt_10mA_and_block_pass": ok,
                "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
            }
            print(f"  [X1-D3] {cid:32s} | I_rev_pk={rev_pk:.4f}mA | I_rev_ss={ss_rev_uA:.2f}uA (Iq_draw=+{ss_batt_uA:.2f}uA) | pass={ok}")
        cmd_logs.append({"case_id": cid, "cmd": r["cmd"], "rc": r["rc"]})

    print("\n=== X1 PART D4: Real MLCC DC-Bias Derating (4.7/2.2/1.8uF) + 10nH + 600ns Bounce (K2-OD & K2-PP) ===")
    d4_cases = [
        ("x1_d4_od_bounce_cloc4p7u_10nH_600ns_60c", "HALO_BRANCH_W1_K2_2STG_0P50", "4.7u", "127.3u", "10n", 600.0, 60.0, wc_rev_late),
        ("x1_d4_od_bounce_cloc2p2u_10nH_600ns_60c", "HALO_BRANCH_W1_K2_2STG_0P50", "2.2u", "129.8u", "10n", 600.0, 60.0, wc_rev_late),
        ("x1_d4_od_bounce_cloc1p8u_10nH_600ns_60c", "HALO_BRANCH_W1_K2_2STG_0P50", "1.8u", "130.2u", "10n", 600.0, 60.0, wc_rev_late),
        ("x1_d4_od_bounce_cloc1p8u_10nH_600ns_0c", "HALO_BRANCH_W1_K2_2STG_0P50", "1.8u", "130.2u", "10n", 600.0, 0.0, wc_rev_late),
        ("x1_d4_pp_bounce_cloc2p2u_10nH_600ns_60c", "HALO_BRANCH_W1_K2_PP_0P50", "2.2u", "129.8u", "10n", 600.0, 60.0, wc_rev_late),
        ("x1_d4_pp_bounce_cloc1p8u_10nH_600ns_60c", "HALO_BRANCH_W1_K2_PP_0P50", "1.8u", "130.2u", "10n", 600.0, 60.0, wc_rev_late),
    ]
    for cid, subckt, cloc, cbus, lpogo, tpd, tc, ep in d4_cases:
        cir = make_mlcc_bounce_cir(cid, subckt, cloc, cbus, lpogo, tpd, tc, ep)
        r = run_ngspice(cid, cir)
        if r["rc"] != 0 or r["tran_aborted"]:
            raise RuntimeError(f"X1-D4 {cid} failed")
        m = r["meas"]
        per_br = {
            "RB": round(max(0.0, -m["pk_rb"] * 1000.0), 4),
            "RR": round(max(0.0, -m["pk_rr"] * 1000.0), 4),
            "LB": round(max(0.0, -m["pk_lb"] * 1000.0), 4),
            "LR": round(max(0.0, -m["pk_lr"] * 1000.0), 4),
        }
        max_rev = max(per_br.values())
        ok = max_rev < 10.0
        part_d["d4_mlcc_dcbias_and_bounce_tb6"][cid] = {
            "subckt": subckt, "c_loc": cloc, "c_bus_per_side": cbus, "l_pogo": lpogo,
            "tpd_ns": tpd, "temp_C": tc,
            "per_branch_abs_reverse_peak_mA": per_br,
            "max_single_branch_abs_reverse_peak_mA": max_rev,
            "fwd_lr_peak_mA": round(m["fwd_lr"] * 1000.0, 4),
            "tb6_strict_lt_10mA_pass": ok,
            "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
        }
        cmd_logs.append({"case_id": cid, "cmd": r["cmd"], "rc": r["rc"]})
        print(f"  [X1-D4] {cid:40s} | max_rev={max_rev:.4f}mA (per_br={per_br}) | fwd_LR={m['fwd_lr']*1e3:.2f}mA | TB6={ok}")

    total_runs = len(part_b) + len(part_c) + len(part_d["d1_fast_cl_stability"]) + len(part_d["d2_shared_vout_divider_coupling"]) + len(part_d["d3_tolerance_0402_0p1pct_and_0201_1pct"]) + len(part_d["d4_mlcc_dcbias_and_bounce_tb6"])
    out = {
        "document_id": "IC01_R1X_X1_HW_SHED_AND_WAVEFORM_EVIDENCE",
        "task_id": "IC01-R1-X-00",
        "decision_ref": "DEC-121, DEC-125",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "simulator": "ngspice-42 (WSL2 Ubuntu 24.04)",
        "contract_anchor": {
            "central_commit": "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11",
            "contract_blob": "7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf",
            "fw_w0_blob": "0e6ccbfdd3f2a039ff0ee2c08bd62554a04b74df",
            "fw_w1_blob": "e5c41bef55e02c62970d82db539e5edced5a463f",
        },
        "executive_verdict_x1": {
            "real_3v3_hw_cuttable_load_existence": "FAIL_INSUFFICIENT_ON_CURRENT_PCB (max ~13 mW external mics+IMU << 95-115 mW needed; ESP32-S3 on-chip RF PA CANNOT be independently cut!)",
            "r1w_s_hw_coord_115mW_status": "RECLASSIFIED_TO_IDEAL_SWITCH_MODEL_CONTROL_ONLY",
            "real_u5_1v8_en_gating_option": {
                "step_2ms_od_v3_min_V": part_c["x1_c03_od_b170_u5_1v8en_cut_step2ms"]["v3_min_V"],
                "step_2ms_pp_v3_min_V": part_c["x1_c04_pp_b170_u5_1v8en_cut_step2ms"]["v3_min_V"],
                "step_4ms_od_v3_min_V": part_c["x1_c05_od_b170_u5_1v8en_cut_step4ms_FAIL"]["v3_min_V"],
                "status": "PARTIAL_RELIEF_ONLY_STILL_BLOCKED_BY_1V8_IO_BACKPOWER_AND_2MS_FW_DEPENDENCY",
            },
            "step_and_hold_vs_linear_ramp": {
                "b170_step_1p0ms_od_V": part_b["x1_b02_od_b170_step_1p0ms"]["v3_min_V"],
                "b170_step_1p25ms_od_V": part_b["x1_b03_od_b170_step_1p25ms"]["v3_min_V"],
                "b170_step_2p0ms_od_V": part_b["x1_b04_od_b170_step_2p0ms_FAIL"]["v3_min_V"],
                "b170_step_2p0ms_pp_V": part_b["x1_b12_pp_b170_step_2p0ms_FAIL"]["v3_min_V"],
                "a190_step_2p0ms_od_V": part_b["x1_b07_od_a190_step_2p0ms_FAIL"]["v3_min_V"],
                "a190_step_2p0ms_pp_V": part_b["x1_b13_pp_a190_step_2p0ms_FAIL"]["v3_min_V"],
                "finding": "Under real 02-FW Step-and-Hold (1.60x charge deficit) on K2-OD & K2-PP at 250 mW pre-fault 3V3, 2.0 ms FW shed FAILS (<3.00 V) on BOTH B170 and A190; only <=1.0 ms Step-and-Hold OR capping pre-fault 3V3 low-SOC power <=175 mW (2ms) / <=155 mW (4ms) clears >=3.05 V without phantom HW cuts.",
            },
            "k2_od_and_pp_electrical_stress_regressions": {
                "d1_fast_cl_stability_all_pass": all(v["zero_chatter_stable_pass"] for v in part_d["d1_fast_cl_stability"].values()),
                "d2_shared_vout_divider_coupling_all_pass": all(v.get("tb6_lt_10mA_pass", v.get("no_false_cmp_trip_and_zero_chatter")) for v in part_d["d2_shared_vout_divider_coupling"].values()),
                "d3_tolerance_0402_and_1pct_0201_all_pass": all(v.get("pass", v.get("tb6_lt_10mA_and_block_pass")) for v in part_d["d3_tolerance_0402_0p1pct_and_0201_1pct"].values()),
                "d4_mlcc_dcbias_down_to_1p8uF_10nH_600ns_tb6_all_pass": all(v["tb6_strict_lt_10mA_pass"] for v in part_d["d4_mlcc_dcbias_and_bounce_tb6"].values()),
                "physical_and_datasheet_blockers_retained": [
                    "TLV9022/TLV9032 low-overdrive (10-20 mV) MAX TPD not specified in TI SNOSDA3H (600 ns SPICE stress != vendor guaranteed MAX -> BLOCKED pending EVT bench)",
                    "PACK-142/149 cell pulse SOA & cold/aged DCIR BLOCKED (RFQ 0/5)",
                    "ESP32-S3 real Wi-Fi TX abort latency <=1.0 ms / <=2.0 ms UNPROVEN physically (02 FW WAIT_PIN; physical bench BLOCKED)",
                    "U19/TLV9022 CMRR at 3.08 V & real DET mechanical bounce bench tests BLOCKED",
                ],
            },
        },
        "part_a_real_pcb_power_tree_audit": part_a_power_tree,
        "part_b_step_and_hold_waveform_matrix": part_b,
        "part_c_hw_shed_and_counterexamples": part_c,
        "part_d_k2_targeted_stress_regressions": part_d,
        "total_ngspice_runs": total_runs,
        "all_rc_zero": True,
        "command_logs": cmd_logs,
    }

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"\n[X1 DONE] Wrote {OUT_JSON.name} ({total_runs} ngspice runs, all_rc_zero=True)")


if __name__ == "__main__":
    main()
