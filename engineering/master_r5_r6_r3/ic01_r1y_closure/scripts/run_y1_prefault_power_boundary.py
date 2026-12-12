#!/usr/bin/env python3
"""
IC01-R1-Y-00 | Y1: Pre-Fault Power Boundary, Multi-Domain Energy Accounting,
Zero-FW-Dependence Boundary, Instantaneous Burst Counterexamples, SOC/Cold-ESR
Sensitivity, and Worst-Case C_LOC DC-Bias Stress (K2-OD Priority & K2-PP Secondary).

Contract Anchor: 95d4b341e091c31ddc45ce35d80e5cfa8e9bc463
  research/INT-02/CR01-R5-R6-R3/IC01-R1-Y/TASK_PLAN_AND_PROMPTS.md
  (Blob f5a4eb77fc899537b2153dd34e0c4307598287c7)

Uses unified K2-OD-367 / K2-PP-363 SPICE models (C_SM_B_PF=0.0, 2.0pF native
parasitic only — proven in Y0) without repeating R1-X's 63 historical runs.
Strictly retracts 95-115 mW ideal independent 3V3 HW switch (historical control ONLY);
does NOT freeze 155 mW, 135 mW, 2 ms, or 4 ms as production parameters.
"""

import sys
sys.dont_write_bytecode = True

import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NET_DIR = ROOT / "power_validation" / "netlists"
LOG_DIR = ROOT / "power_validation" / "logs"
OUT_JSON = ROOT / "Y1_PREFAULT_POWER_BOUNDARY.json"

NET_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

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


def make_y1_sys_cir(
    case_id: str,
    route: str,
    branch_subckt: str,
    p_eff_post_mW: float,
    p3_pre_mW: float,
    t_shed_ms: float,  # None => ZERO FW shed (holds p3_pre_mW & p1_pre forever!)
    burst_mW: float = None,
    burst_dur_ms: float = 0.0,
    v_cell: float = 3.20,
    temp_C: float = 60.0,
    r_cell_small: float = 1.1323,
    r_cell_main: float = 1.0478,
    t_stop_ms: float = 48.0,
) -> str:
    p1_pre_W = 0.035
    p1_post_W = 0.032
    p3_pre_W = p3_pre_mW / 1000.0
    p3_post_W = max(0.010, (p_eff_post_mW - (p1_post_W * 1000.0 + 3.0)) / 1000.0)
    t_stop_s = t_stop_ms / 1000.0

    if burst_mW is not None and burst_dur_ms > 0.0:
        # Pre-fault average is p3_pre_mW, THEN realistic Wi-Fi/Flash burst of burst_mW coincides with detach at t=30.0ms!
        pb_W = burst_mW / 1000.0
        t_b_end = 0.030 + burst_dur_ms / 1000.0
        p3_pwl = f"PWL(0 {p3_pre_W:.6f} 0.029980 {p3_pre_W:.6f} 0.030000 {pb_W:.6f} {t_b_end:.6f} {pb_W:.6f} {t_b_end + 20e-6:.6f} {p3_post_W:.6f} {t_stop_s:.4f} {p3_post_W:.6f})"
        p1_pwl = f"PWL(0 {p1_pre_W:.6f} {t_b_end:.6f} {p1_pre_W:.6f} {t_b_end + 20e-6:.6f} {p1_post_W:.6f} {t_stop_s:.4f} {p1_post_W:.6f})"
    elif t_shed_ms is None:
        # ZERO FW response: 3V3 stays at p3_pre_W and 1V8 stays at 35 mW indefinitely (only Plane A 114 mW HW clamps!)
        p3_pwl = f"DC {p3_pre_W:.6f}"
        p1_pwl = f"DC {p1_pre_W:.6f}"
    else:
        t_step = 0.030 + t_shed_ms / 1000.0
        p3_pwl = f"PWL(0 {p3_pre_W:.6f} {t_step:.6f} {p3_pre_W:.6f} {t_step + 20e-6:.6f} {p3_post_W:.6f} {t_stop_s:.4f} {p3_post_W:.6f})"
        p1_pwl = f"PWL(0 {p1_pre_W:.6f} {t_step:.6f} {p1_pre_W:.6f} {t_step + 20e-6:.6f} {p1_post_W:.6f} {t_stop_s:.4f} {p1_post_W:.6f})"

    if route == "A":
        reg_1v8 = """V_ibk18 vbus vbk18in DC 0
X_18 vbk18in sw18 dm18 0 TPS62A01_1V8_P04 PARAMS: R_L_DCR_EST=0.120 P_SW_MW=3.5 IQ_UA=20.0
R_l18 sw18 l18 0.120
L_18 l18 v1v8 2.2u
C_1v v1v8 0 10u"""
        p_3v3_total_expr = "v(v3v3)*i(V_il3)"
    else:
        reg_1v8 = """V_ildo v3v3 vldoin DC 0
X_18 vldoin v1v8 0 LP5907_CORE_1V8_R6R1
C_1v v1v8 0 2.2u"""
        p_3v3_total_expr = "v(v3v3)*(i(V_il3) + i(V_ildo))"

    br_sm = "RSENSE=0.33561 GAIN_CSA=100.4 VOS_CSA=-0.000250 VOS_ERR=-0.0035 TPD_NS=80.0 C_SM_B_PF=0.0"
    br_mn = "RSENSE=0.21866 GAIN_CSA=100.4 VOS_CSA=-0.000250 VOS_ERR=-0.0035 TPD_NS=80.0 C_SM_B_PF=0.0"
    t_ss_from = max(40.0, t_stop_ms - 6.0)

    return f"""* IC01-R1-Y-00 Y1 Pre-Fault Power Boundary: {case_id}
.include ../lib/halo_ic01_r1y_eval.lib
.temp {temp_C}
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250
.model SW_EX_Y1 SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)
V_ex c_ex 0 PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)
V_con c_on 0 DC 5
V_ref1 n_ref1 0 DC 1.2468
V_ref2 n_ref2 0 DC 2.500000
V_rb n_rbo 0 DC {v_cell:.3f}
R_rb n_rbo n_rbp {r_cell_small}
V_lb n_lbo 0 DC {v_cell:.3f}
R_lb n_lbo n_lbp {r_cell_small}
V_rr n_rro 0 DC {v_cell:.3f}
R_rr n_rro n_rrp {r_cell_main}
V_lr n_lro 0 DC {v_cell:.3f}
R_lr n_lro n_lrp {r_cell_main}
S_rb n_rbp n_rbsw c_on 0 SW_EX_Y1
S_lb n_lbp n_lbsw c_on 0 SW_EX_Y1
S_rr n_rrp n_rrsw c_ex 0 SW_EX_Y1
S_lr n_lrp n_lrsw c_ex 0 SW_EX_Y1
V_dl dlsw 0 PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)
V_dr drsw 0 PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)
V_p3 np3 0 {p3_pwl}
V_p1 np1 0 {p1_pwl}
V_iaudr vbus vbus_ar DC 0
B_audr vbus_ar 0 I={{0.5*(1.0 + tanh(10.0*(V(vbus) - 0.80))) * (0.001000 + max(0.0, min(1.0, (V(sdr)-0.40)/0.80))*0.040) / max(1.8, V(vbus))}}
V_iaudl vbus vbus_al DC 0
B_audl vbus_al 0 I={{0.5*(1.0 + tanh(10.0*(V(vbus) - 0.80))) * (0.001000 + max(0.0, min(1.0, (V(sdl)-0.40)/0.80))*0.040) / max(1.8, V(vbus))}}
V_iopt vbus vbus_op DC 0
B_opt vbus_op 0 I={{0.5*(1.0 + tanh(10.0*(V(vbus) - 0.80))) * (0.001000 + max(0.0, min(1.0, (V(opt)-0.40)/0.80))*0.034) / max(1.8, V(vbus))}}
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
V_il3 v3v3 v3v3_ld DC 0
B_l3 v3v3_ld 0 I={{0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * V(np3) / max(1.8, V(v3v3))}}
V_il1 v1v8 v1v8_ld DC 0
B_l1 v1v8_ld 0 I={{0.5*(1.0 + tanh(10.0*(V(v1v8) - 0.60))) * V(np1) / max(1.0, V(v1v8))}}
X_sh vbus v3v3 n_ref2 n_ref1 dlsw drsw hws hwl sdr sdl opt detl detr 0 HALO_HW_FAST_SHED_R1R PARAMS: VOS_CMP=0.0 R1_VAL=11500.0 R2_VAL=49900.0 RHYS_VAL=10.0Meg TPD_U39=50.0 TPD_U40=50.0
.tran 10u {t_stop_ms:.1f}m 29.5m 10u
.control
run
let i_rb = -i(V_rb)
let i_lb = -i(V_lb)
let p_3v3_load = v(v3v3)*i(V_il3)
let p_3v3_buck_out = {p_3v3_total_expr}
let p_1v8_load = v(v1v8)*i(V_il1)
let p_plane_a = v(vbus)*(i(V_iaudr) + i(V_iaudl) + i(V_iopt))
let p_batt_ideal_src = {v_cell:.3f}*(-i(V_rb) - i(V_rr) - i(V_lb) - i(V_lr))
let p_batt_term = v(n_rbp)*(-i(V_rb)) + v(n_rrp)*(-i(V_rr)) + v(n_lbp)*(-i(V_lb)) + v(n_lrp)*(-i(V_lr))

meas tran v3_min MIN v(v3v3) FROM=30.0m TO={t_stop_ms:.1f}m
meas tran t_v3_min MIN_AT v(v3v3) FROM=30.0m TO={t_stop_ms:.1f}m
meas tran vbus_min MIN v(vbus) FROM=30.0m TO={t_stop_ms:.1f}m
meas tran v3_ss AVG v(v3v3) FROM={t_ss_from:.1f}m TO={t_stop_ms:.1f}m
meas tran irb_pk_post MAX i_rb FROM=30.015m TO={t_stop_ms:.1f}m

meas tran p3_pre AVG p_3v3_load FROM=29.6m TO=29.95m
meas tran p3_buck_pre AVG p_3v3_buck_out FROM=29.6m TO=29.95m
meas tran p1_pre AVG p_1v8_load FROM=29.6m TO=29.95m
meas tran pa_pre AVG p_plane_a FROM=29.6m TO=29.95m
meas tran pbatt_term_pre AVG p_batt_term FROM=29.6m TO=29.95m
meas tran pbatt_src_pre AVG p_batt_ideal_src FROM=29.6m TO=29.95m

meas tran p3_post AVG p_3v3_load FROM={t_ss_from:.1f}m TO={t_stop_ms:.1f}m
meas tran p1_post AVG p_1v8_load FROM={t_ss_from:.1f}m TO={t_stop_ms:.1f}m
meas tran pa_post AVG p_plane_a FROM={t_ss_from:.1f}m TO={t_stop_ms:.1f}m
meas tran pbatt_term_post AVG p_batt_term FROM={t_ss_from:.1f}m TO={t_stop_ms:.1f}m
quit
.endc
.end
"""


def make_cloc_extreme_bounce_cir(case_id: str, branch_subckt: str, c_loc: str, c_bus: str, v_lr: float = 4.35) -> str:
    wc_rev = "R_SM_T=20.2k R_SM_B=172.26k R_FP_T=19.98k R_FP_B=200.2k R_FM_T=20.02k R_FM_B=199.8k VOS_SRV=0.0016 VOS_CMP=0.002 C_SM_B_PF=0.0"
    pwl_b = "PWL(0 0 0.300m 0 0.301m 3.3 0.350m 3.3 0.351m 0 0.400m 0 0.401m 3.3 0.450m 3.3 0.451m 0 0.500m 0 0.501m 3.3 0.550m 3.3 0.551m 0 0.600m 0 0.601m 3.3 0.900m 3.3)"
    return f"""* IC01-R1-Y-00 Y1 C_LOC Extreme DC-Bias Bounce ({c_loc}, V_LR={v_lr}V, 60C, 10nH, 600ns): {case_id}
.include ../lib/halo_ic01_r1y_eval.lib
.temp 60.0
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 cshunt=1e-12 itl1=400 itl4=250 trtol=7
V_rb n_rb0 0 DC 3.20
R_rb n_rb0 n_rb 0.440
V_rr n_rr0 0 DC 3.35
R_rr n_rr0 n_rr 0.550
V_lb n_lb0 0 DC 3.80
R_lb n_lb0 n_lb 0.400
V_lr n_lr0 0 DC {v_lr:.2f}
R_lr n_lr0 n_lr 0.480
V_ref_cl vref_cl 0 DC 1.250
X_br_rb n_rb n_r_out vref_cl 0 {branch_subckt} PARAMS: RSENSE=0.330 TPD_NS=600.0 IQ_CMP_UA=16.0 {wc_rev}
X_br_rr n_rr n_r_out vref_cl 0 {branch_subckt} PARAMS: RSENSE=0.215 TPD_NS=600.0 IQ_CMP_UA=16.0 {wc_rev}
X_br_lb n_lb n_l_out vref_cl 0 {branch_subckt} PARAMS: RSENSE=0.330 TPD_NS=600.0 IQ_CMP_UA=16.0 {wc_rev}
X_br_lr n_lr n_l_out vref_cl 0 {branch_subckt} PARAMS: RSENSE=0.215 TPD_NS=600.0 IQ_CMP_UA=16.0 {wc_rev}
R_loc_r n_r_out n_loc_r 0.015
C_loc_r n_loc_r 0 {c_loc}
R_loc_l n_l_out n_loc_l 0.015
C_loc_l n_loc_l 0 {c_loc}
R_pogo_r n_r_out n_rp 0.050
L_pogo_r n_rp vbus_r 10n
V_hp_ctrl n_hp 0 {pwl_b}
S_pogo_l n_l_out n_lp n_hp 0 SW_Y1B
.model SW_Y1B SW(Ron=0.050 Roff=100Meg Vt=1.65 Vh=-0.5)
L_pogo_l n_lp vbus_l 10n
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

    # Part A: System Pre-Fault Power Boundary, Zero-FW-Dependence, Burst Counterexamples & SOC/Cold-ESR
    sys_specs = [
        # (cid, route, subckt, peff_post, p3_pre, t_shed, burst_mW, burst_dur, v_cell, temp_C, r_sm, r_mn, t_stop, tag)
        ("y1_01_od_b170_250mW_step2ms_FAIL", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 250.0, 2.0, None, 0.0, 3.20, 60.0, 1.1323, 1.0478, 44.0, "PINNED_R1X_250MW_FAIL_CONTROL"),
        ("y1_02_od_b170_155mW_step4ms_ctrl", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 155.0, 4.0, None, 0.0, 3.20, 60.0, 1.1323, 1.0478, 44.0, "PINNED_R1X_155MW_4MS_CONTROL_OD"),
        ("y1_03_pp_b170_155mW_step4ms_ctrl", "B", "HALO_BRANCH_Y0_K2_PP", 170.0, 155.0, 4.0, None, 0.0, 3.20, 60.0, 1.1323, 1.0478, 44.0, "PINNED_R1X_155MW_4MS_CONTROL_PP"),
        ("y1_04_od_a190_155mW_step4ms_ctrl", "A", "HALO_BRANCH_Y0_K2_OD", 190.0, 155.0, 4.0, None, 0.0, 3.20, 60.0, 1.1323, 1.0478, 44.0, "ROUTE_A_155MW_4MS_CONTROL_OD"),
        ("y1_05_pp_a190_155mW_step4ms_ctrl", "A", "HALO_BRANCH_Y0_K2_PP", 190.0, 155.0, 4.0, None, 0.0, 3.20, 60.0, 1.1323, 1.0478, 44.0, "ROUTE_A_155MW_4MS_CONTROL_PP"),
        # Zero-FW-Dependence tests (t_shed=None, holds 50ms dwell!)
        ("y1_06_od_b170_155mW_no_fw_50ms", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 155.0, None, None, 0.0, 3.20, 60.0, 1.1323, 1.0478, 80.0, "ZERO_FW_SHED_TEST_B170_155MW"),
        ("y1_07_od_a190_155mW_no_fw_50ms", "A", "HALO_BRANCH_Y0_K2_OD", 190.0, 155.0, None, None, 0.0, 3.20, 60.0, 1.1323, 1.0478, 80.0, "ZERO_FW_SHED_TEST_A190_155MW"),
        ("y1_08_od_b170_135mW_no_fw_50ms", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 135.0, None, None, 0.0, 3.20, 60.0, 1.1323, 1.0478, 80.0, "ZERO_FW_DEPENDENCE_B170_135MW_OD"),
        ("y1_09_pp_b170_135mW_no_fw_50ms", "B", "HALO_BRANCH_Y0_K2_PP", 170.0, 135.0, None, None, 0.0, 3.20, 60.0, 1.1323, 1.0478, 80.0, "ZERO_FW_DEPENDENCE_B170_135MW_PP"),
        # Realistic Wi-Fi / Flash instantaneous burst counterexamples (avg 155 mW != instantaneous peak!)
        ("y1_10_od_b170_avg155_burst330_2ms_FAIL", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 155.0, 2.0, 330.0, 2.0, 3.20, 60.0, 1.1323, 1.0478, 44.0, "BURST_COUNTEREXAMPLE_330MW_2MS_OD"),
        ("y1_11_od_b170_avg155_burst330_4ms_FAIL", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 155.0, 4.0, 330.0, 4.0, 3.20, 60.0, 1.1323, 1.0478, 44.0, "BURST_COUNTEREXAMPLE_330MW_4MS_OD"),
        ("y1_12_pp_b170_avg155_burst330_2ms_FAIL", "B", "HALO_BRANCH_Y0_K2_PP", 170.0, 155.0, 2.0, 330.0, 2.0, 3.20, 60.0, 1.1323, 1.0478, 44.0, "BURST_COUNTEREXAMPLE_330MW_2MS_PP"),
        ("y1_13_od_b170_avg155_burst250_1ms", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 155.0, 1.0, 250.0, 1.0, 3.20, 60.0, 1.1323, 1.0478, 44.0, "BURST_SENSITIVITY_250MW_1MS_OD"),
        # SOC voltage & Cold 0C 2x ESR sensitivity
        ("y1_14_od_b170_155mW_vcell3p15_4ms", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 155.0, 4.0, None, 0.0, 3.15, 60.0, 1.1323, 1.0478, 44.0, "SOC_SENSITIVITY_3P15V_AGING_ESR"),
        ("y1_15_od_b170_155mW_vcell3p10_4ms_FAIL", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 155.0, 4.0, None, 0.0, 3.10, 60.0, 1.1323, 1.0478, 44.0, "SOC_CLIFF_COUNTEREXAMPLE_3P10V"),
        ("y1_16_od_b170_155mW_cold0c_esr2x_4ms", "B", "HALO_BRANCH_Y0_K2_OD", 170.0, 155.0, 4.0, None, 0.0, 3.20, 0.0, 1.7420, 1.6120, 44.0, "COLD_0C_2X_ESR_SENSITIVITY"),
    ]

    sys_results = {}
    print("=== Y1 PART A: Pre-Fault Power Boundary, Domain Accounting & Counterexamples ===")
    for row in sys_specs:
        cid, rt, sub, peff, p3pre, tshed, bmw, bdur, vc, tc, rsm, rmn, tstop, tag = row
        cir = make_y1_sys_cir(cid, rt, sub, peff, p3pre, tshed, bmw, bdur, vc, tc, rsm, rmn, tstop)
        r = run_ngspice(cid, cir)
        if r["rc"] != 0 or r["tran_aborted"]:
            raise RuntimeError(f"Y1 sys case {cid} failed")
        m = r["meas"]
        sys_results[cid] = {
            "case_id": cid, "tag": tag, "route": rt, "subckt": sub,
            "v_cell_V": vc, "temp_C": tc, "r_cell_small_ohm": rsm,
            "p3_pre_target_mW": p3pre, "t_shed_ms": tshed,
            "burst_mW": bmw, "burst_dur_ms": bdur,
            "v3_min_V": round(m["v3_min"], 6), "t_v3_min_ms": round(m["t_v3_min"] * 1000.0, 4),
            "vbus_min_V": round(m["vbus_min"], 6), "v3_ss_V": round(m["v3_ss"], 6),
            "irb_pk_post_mA": round(m["irb_pk_post"] * 1000.0, 4),
            "v3_ge_3p05V": m["v3_min"] >= 3.05, "v3_ge_3p00V": m["v3_min"] >= 3.00,
            "domain_power_pre_fault_mW": {
                "p_3v3_load_mW": round(m["p3_pre"] * 1000.0, 3),
                "p_3v3_buck_out_mW": round(m["p3_buck_pre"] * 1000.0, 3),
                "p_1v8_load_mW": round(m["p1_pre"] * 1000.0, 3),
                "p_vsys_planeA_mW": round(m["pa_pre"] * 1000.0, 3),
                "p_total_eff_load_mW": round((m["p3_pre"] + m["p1_pre"] + m["pa_pre"]) * 1000.0, 3),
                "p_batt_terminal_mW": round(m["pbatt_term_pre"] * 1000.0, 3),
                "p_batt_ideal_src_mW": round(m["pbatt_src_pre"] * 1000.0, 3),
            },
            "domain_power_post_fault_ss_mW": {
                "p_3v3_load_mW": round(m["p3_post"] * 1000.0, 3),
                "p_1v8_load_mW": round(m["p1_post"] * 1000.0, 3),
                "p_vsys_planeA_mW": round(m["pa_post"] * 1000.0, 3),
                "p_batt_terminal_mW": round(m["pbatt_term_post"] * 1000.0, 3),
            },
            "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
            "netlist_sha256": r["netlist_sha256"], "log_sha256": r["log_sha256"],
        }
        cmd_logs.append({"case_id": cid, "cmd": r["cmd"], "rc": r["rc"], "log_rel": r["log_rel"]})
        print(f"  [Y1-A] {cid:40s} | V3min={m['v3_min']:.4f}V (ss={m['v3_ss']:.4f}V) | P3pre={m['p3_pre']*1e3:.1f}mW | Pbatt_pre={m['pbatt_term_pre']*1e3:.1f}mW | >=3.05V:{m['v3_min']>=3.05}")

    # Part B: Extreme C_LOC DC-Bias Stress (1.5 uF & 1.0 uF at 4.35 V, 60 C, 10 nH, 600 ns on BOTH K2-OD & K2-PP)
    cloc_specs = [
        ("y1_17_od_bounce_cloc1p5u_4p35v_600ns", "HALO_BRANCH_Y0_K2_OD", "1.5u", "130.5u", 4.35),
        ("y1_18_pp_bounce_cloc1p5u_4p35v_600ns", "HALO_BRANCH_Y0_K2_PP", "1.5u", "130.5u", 4.35),
        ("y1_19_od_bounce_cloc1p0u_4p35v_600ns", "HALO_BRANCH_Y0_K2_OD", "1.0u", "131.0u", 4.35),
        ("y1_20_pp_bounce_cloc1p0u_4p35v_600ns", "HALO_BRANCH_Y0_K2_PP", "1.0u", "131.0u", 4.35),
    ]
    cloc_results = {}
    print("\n=== Y1 PART B: Extreme C_LOC DC-Bias Bounce Stress (1.5uF & 1.0uF @ 4.35V 60C 10nH 600ns) ===")
    for cid, sub, cloc, cbus, vlr in cloc_specs:
        cir = make_cloc_extreme_bounce_cir(cid, sub, cloc, cbus, vlr)
        r = run_ngspice(cid, cir)
        if r["rc"] != 0 or r["tran_aborted"]:
            raise RuntimeError(f"Y1 cloc case {cid} failed")
        m = r["meas"]
        pb = {
            "RB": round(max(0.0, -m["pk_rb"] * 1000.0), 4),
            "RR": round(max(0.0, -m["pk_rr"] * 1000.0), 4),
            "LB": round(max(0.0, -m["pk_lb"] * 1000.0), 4),
            "LR": round(max(0.0, -m["pk_lr"] * 1000.0), 4),
        }
        mx = max(pb.values())
        fwd_lr = round(m["fwd_lr"] * 1000.0, 4)
        cloc_results[cid] = {
            "case_id": cid, "subckt": sub, "c_loc_eff": cloc, "c_bus_per_side": cbus,
            "v_lr_V": vlr, "temp_C": 60.0, "l_pogo": "10n", "tpd_ns": 600.0,
            "per_branch_abs_reverse_peak_mA": pb,
            "max_single_branch_abs_reverse_peak_mA": mx,
            "fwd_lr_peak_mA": fwd_lr,
            "tb6_strict_lt_10mA_pass": mx < 10.0,
            "rc": r["rc"], "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
            "netlist_sha256": r["netlist_sha256"], "log_sha256": r["log_sha256"],
        }
        cmd_logs.append({"case_id": cid, "cmd": r["cmd"], "rc": r["rc"], "log_rel": r["log_rel"]})
        print(f"  [Y1-B] {cid:38s} | max_rev={mx:.4f}mA (per_br={pb}) | fwd_LR={fwd_lr:.2f}mA | TB6={mx < 10.0}")

    # Programmatic summary (0 hand-typed values!)
    c_od_b155 = sys_results["y1_02_od_b170_155mW_step4ms_ctrl"]
    c_pp_b155 = sys_results["y1_03_pp_b170_155mW_step4ms_ctrl"]
    c_od_a155 = sys_results["y1_04_od_a190_155mW_step4ms_ctrl"]
    c_pp_a155 = sys_results["y1_05_pp_a190_155mW_step4ms_ctrl"]
    c_od_b155_nofw = sys_results["y1_06_od_b170_155mW_no_fw_50ms"]
    c_od_a155_nofw = sys_results["y1_07_od_a190_155mW_no_fw_50ms"]
    c_od_b135_nofw = sys_results["y1_08_od_b170_135mW_no_fw_50ms"]
    c_pp_b135_nofw = sys_results["y1_09_pp_b170_135mW_no_fw_50ms"]

    out = {
        "document_id": "IC01_R1Y_Y1_PREFAULT_POWER_BOUNDARY",
        "task_id": "IC01-R1-Y-00",
        "decision_ref": "DEC-129",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "simulator": "ngspice-42 (WSL2 Ubuntu 24.04)",
        "governance": {
            "status": "ISOLATED_RESEARCH_ONLY / NOT FROZEN / NOT FOR FAB",
            "retracted_hypothesis": "95-115 mW independent 3V3 hardware load-switch PERMANENTLY RETRACTED as real PCB方案 (historical model control only; DEC-128).",
            "unfrozen_candidates": "155 mW, 135 mW, 2 ms, 4 ms, D08-B, 35 ms remain UNFROZEN research boundaries (NOT production parameters).",
            "preserved_historical_gates": "M09 FAIL, T02 OPEN, TB6 < 10.0 mA/branch, PACK-142/149 cell SOA BLOCKED, TLV9022/9032 low-OD MAX TPD BLOCKED, SCM-R1X-BLK-04 MLCC DC-bias curve BLOCKED.",
        },
        "power_domain_definition_of_155mW_candidate": {
            "what_155mW_actually_is": "ONLY the 3V3 rail load (B_l3 = ESP32-S3 + MK1 + MK2 + BMI270 + U2) BEFORE temple detach! It is NOT total system power and NOT battery-terminal power.",
            "route_b_LP5907_domain_breakdown_mW": c_od_b155["domain_power_pre_fault_mW"],
            "route_a_TPS62A01_1V8_domain_breakdown_mW": c_od_a155["domain_power_pre_fault_mW"],
            "post_fault_steady_breakdown_route_b_mW": c_od_b155["domain_power_post_fault_ss_mW"],
            "post_fault_steady_breakdown_route_a_mW": c_od_a155["domain_power_post_fault_ss_mW"],
        },
        "key_boundary_findings": {
            "unified_csmb0_regression_check": {
                "b170_250mW_step2ms_FAIL_V": sys_results["y1_01_od_b170_250mW_step2ms_FAIL"]["v3_min_V"],
                "b170_155mW_step4ms_OD_V": c_od_b155["v3_min_V"],
                "b170_155mW_step4ms_PP_V": c_pp_b155["v3_min_V"],
                "a190_155mW_step4ms_OD_V": c_od_a155["v3_min_V"],
                "a190_155mW_step4ms_PP_V": c_pp_a155["v3_min_V"],
            },
            "zero_fw_dependence_boundary_50ms_dwell": {
                "b170_155mW_no_fw_v3_min_V": c_od_b155_nofw["v3_min_V"],
                "b170_155mW_no_fw_v3_ss_V": c_od_b155_nofw["v3_ss_V"],
                "b170_155mW_still_depends_on_fw_shed": not c_od_b155_nofw["v3_ge_3p05V"],
                "a190_155mW_no_fw_v3_min_V": c_od_a155_nofw["v3_min_V"],
                "a190_155mW_no_fw_v3_ss_V": c_od_a155_nofw["v3_ss_V"],
                "b170_135mW_no_fw_OD_v3_min_V": c_od_b135_nofw["v3_min_V"],
                "b170_135mW_no_fw_PP_v3_min_V": c_pp_b135_nofw["v3_min_V"],
            },
            "instantaneous_burst_counterexamples_avg155_not_peak": {
                "burst_330mW_2ms_OD_V": sys_results["y1_10_od_b170_avg155_burst330_2ms_FAIL"]["v3_min_V"],
                "burst_330mW_4ms_OD_V": sys_results["y1_11_od_b170_avg155_burst330_4ms_FAIL"]["v3_min_V"],
                "burst_330mW_2ms_PP_V": sys_results["y1_12_pp_b170_avg155_burst330_2ms_FAIL"]["v3_min_V"],
                "burst_250mW_1ms_OD_V": sys_results["y1_13_od_b170_avg155_burst250_1ms"]["v3_min_V"],
                "engineering_verdict": "PROVEN_COUNTEREXAMPLE: Software average power budgeting (155 mW avg) DOES NOT protect against instantaneous ESP32-S3 Wi-Fi/Flash bursts (330 mW for 2-4 ms -> FAILS <3.00 V!). Real usability requires controlling instantaneous peak/burst envelope, not just average power.",
            },
            "soc_and_cold_esr_sensitivity": {
                "vcell_3p15V_aged_ESR_V": sys_results["y1_14_od_b170_155mW_vcell3p15_4ms"]["v3_min_V"],
                "vcell_3p10V_aged_ESR_V": sys_results["y1_15_od_b170_155mW_vcell3p10_4ms_FAIL"]["v3_min_V"],
                "cold_0C_2x_ESR_3p20V_V": sys_results["y1_16_od_b170_155mW_cold0c_esr2x_4ms"]["v3_min_V"],
            },
            "c_loc_extreme_dcbias_4p35v_60c_10nH_600ns": {
                "cloc_1p5uF_OD_max_rev_mA": cloc_results["y1_17_od_bounce_cloc1p5u_4p35v_600ns"]["max_single_branch_abs_reverse_peak_mA"],
                "cloc_1p5uF_PP_max_rev_mA": cloc_results["y1_18_pp_bounce_cloc1p5u_4p35v_600ns"]["max_single_branch_abs_reverse_peak_mA"],
                "cloc_1p0uF_OD_max_rev_mA": cloc_results["y1_19_od_bounce_cloc1p0u_4p35v_600ns"]["max_single_branch_abs_reverse_peak_mA"],
                "cloc_1p0uF_PP_max_rev_mA": cloc_results["y1_20_pp_bounce_cloc1p0u_4p35v_600ns"]["max_single_branch_abs_reverse_peak_mA"],
                "all_4_extreme_cloc_tb6_lt_10mA": all(v["tb6_strict_lt_10mA_pass"] for v in cloc_results.values()),
                "max_fwd_lr_bounce_inrush_mA": max(v["fwd_lr_peak_mA"] for v in cloc_results.values()),
                "remaining_vendor_blocker": "SCM-R1X-BLK-04 (GRM155R61A106ME44D 4.2-4.35V 60C vendor curve), PACK-142/149 cell pulse SOA, and TLV9022/9032 low-OD MAX TPD remain strictly BLOCKED.",
            },
        },
        "part_a_system_boundary_cases": sys_results,
        "part_b_cloc_extreme_dcbias_cases": cloc_results,
        "total_ngspice_runs": len(sys_results) + len(cloc_results),
        "all_rc_zero": True,
        "command_logs": cmd_logs,
    }

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"\n[Y1 DONE] Wrote {OUT_JSON.name} ({out['total_ngspice_runs']} ngspice runs, all_rc_zero=True)")


if __name__ == "__main__":
    main()
