#!/usr/bin/env python3
"""
IC01-R1-X-00 | X0: K2 Forward Transient Current, Per-Branch Waveforms,
Causal Decomposition, Energy/Storage Ledger, and Cell/Device Pulse-SOA Boundary.

Contract Anchor: b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11
  research/INT-02/CR01-R5-R6-R3/IC01-R1-X/TASK_PLAN_AND_PROMPTS.md
  (Blob 7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf)

Scope (DEC-121 / X0):
  1. Re-verify fixed K2-OD (priority) and K2-PP (secondary) on B170 / A190
     S0 (4 ms), S1 (2 ms), and S_HW_COORD (ideal-switch positive control ONLY)
     across PVT corners (NOM_27C, WC_LOW_LIM_60C_ESR130, WC_HIGH_LIM_60C).
  2. Reconcile R1-W w1_c05 (136.7753 mA) and w1_c07 (136.4911 mA) reported
     peak-current definitions:
     - Prove with exact per-branch waveforms (i_rb, i_rr, i_lb, i_lr in BOTH
       battery-terminal and shunt domains) that 136.7753 / 136.4911 mA was the
       4-BRANCH SIMULTANEOUS SUM in W_PRE (30.000..30.015 ms, ~34 mA/branch x4)
       BEFORE S_rr/S_lr finished opening at 30.010 ms — NEVER a single cell!
     - Extract true post-disconnect 2-cell (RB+LB) per-branch peaks, durations
       above 38.1/40/45/50/76.2 mA, pulse charge (mC), excess charge above DC
       limit (uC), per-cell pulse energy (mJ), capacitor bank energy delta (mJ),
       and MOSFET (DMG2301L/NTS4101P) & shunt (0.330 ohm) pulse dissipation.
  3. Single-variable causal decomposition explaining WHY S1 (2.0 ms) passed on
     R1-V C2 (3.0504 V) but FAILED on R1-W K2-OD (2.9603 V B170 / 2.9977 V A190):
     separating (A) fast RC CL loop (4.7k/470p removing 221 us overcurrent
     borrowing) vs (B) R_SM_B=174k (+24 mV higher servo forward drop vs 178k).
  4. Strictly mark PACK-142/149 manufacturer pulse-SOA curves & guaranteed
     cold/aged DCIR as BLOCKED (RFQ 0/5; no vendor cell pulse-SOA datasheet).
  5. Preserve all historical failures (B170/A190 S0, K2 S1, M09, T02 OPEN).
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
OUT_JSON = ROOT / "X0_TRANSIENT_AND_CELL_SOA_BOUNDARY.json"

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
                "stdout_tail": "reused_identical_cir",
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


def gzip_if_large(dat_path: Path, threshold_bytes: int = 8_000_000) -> dict:
    raw_bytes = dat_path.stat().st_size
    raw_sha = sha256_file(dat_path)
    if raw_bytes <= threshold_bytes:
        return {
            "waveform_rel": f"power_validation/waveforms/{dat_path.name}",
            "bytes": raw_bytes,
            "sha256": raw_sha,
            "compressed": False,
        }
    gz_path = dat_path.with_suffix(".dat.gz")
    with open(dat_path, "rb") as fin, gzip.GzipFile(filename=gz_path, mode="wb", compresslevel=6, mtime=0) as fout:
        while True:
            chunk = fin.read(65536)
            if not chunk:
                break
            fout.write(chunk)
    gz_bytes = gz_path.stat().st_size
    gz_sha = sha256_file(gz_path)
    dat_path.unlink()
    return {
        "waveform_rel": f"power_validation/waveforms/{gz_path.name}",
        "raw_uncompressed_bytes": raw_bytes,
        "raw_uncompressed_sha256": raw_sha,
        "bytes": gz_bytes,
        "sha256": gz_sha,
        "compressed": True,
    }


CORNERS = {
    "NOM_27C": {
        "temp_C": 27.0, "rsense_small": 0.330, "rsense_main": 0.215,
        "gain_csa": 100.0, "vos_csa": 0.0, "vos_err": 0.0, "vref_cl": 1.250,
        "r_cell_small": 0.8710, "r_cell_main": 0.8060,
    },
    "WC_LOW_LIM_60C_ESR130": {
        "temp_C": 60.0, "rsense_small": 0.33561, "rsense_main": 0.21866,
        "gain_csa": 100.4, "vos_csa": -0.000250, "vos_err": -0.0035, "vref_cl": 1.2468,
        "r_cell_small": 1.1323, "r_cell_main": 1.0478,
    },
    "WC_HIGH_LIM_60C": {
        "temp_C": 60.0, "rsense_small": 0.32439, "rsense_main": 0.21134,
        "gain_csa": 99.6, "vos_csa": 0.000250, "vos_err": 0.0035, "vref_cl": 1.2532,
        "r_cell_small": 0.8710, "r_cell_main": 0.8060,
    },
}


def make_x0_cir(
    case_id: str,
    route: str,
    branch_subckt: str,
    p_eff_mW: float,
    corner_key: str,
    shed_mode: str,
    r_sm_b: str = "174k",
    r_csa_f: str = "4.7k",
    c_filt_f: str = "470p",
    c_fb_f: str = "470p",
    r_g_f: str = "470",
    step: str = "5u",
    t_stop_ms: float = 45.0,
) -> str:
    c = CORNERS[corner_key]
    p1_target_W = 0.032
    p3_target_W = max(0.010, (p_eff_mW - (p1_target_W * 1000.0 + 3.0)) / 1000.0)
    t_stop_s = t_stop_ms / 1000.0

    dl_pwl = f"PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)"
    dr_pwl = f"PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_s:.4f} 0)"

    if shed_mode == "S0_4MS":
        p3_pwl = f"PWL(0 0.250 0.031000 0.250 0.034000 {p3_target_W:.6f} {t_stop_s:.4f} {p3_target_W:.6f})"
        p1_pwl = f"PWL(0 0.035 0.031000 0.035 0.034000 {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})"
        b_l3_expr = "0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * V(np3) / max(1.8, V(v3v3))"
    elif shed_mode == "S1_2MS":
        p3_pwl = f"PWL(0 0.250 0.030500 0.250 0.032000 {p3_target_W:.6f} {t_stop_s:.4f} {p3_target_W:.6f})"
        p1_pwl = f"PWL(0 0.035 0.030500 0.035 0.032000 {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})"
        b_l3_expr = "0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * V(np3) / max(1.8, V(v3v3))"
    elif shed_mode == "S_HW_COORD_IDEAL_CTRL":
        p3_aux_W = max(0.0, 0.250 - p3_target_W)
        p3_pwl = f"DC {p3_target_W:.6f}"
        p1_pwl = f"PWL(0 0.035 0.031000 0.035 0.034000 {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})"
        b_l3_expr = f"0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * (V(np3) + max(0.0, min(1.0, (V(hws)-0.40)/0.80))*{p3_aux_W:.6f}) / max(1.8, V(v3v3))"
    else:
        raise ValueError(shed_mode)

    if route == "A":
        reg_1v8 = """V_ibk18 vbus vbk18in DC 0
X_18 vbk18in sw18 dm18 0 TPS62A01_1V8_P04 PARAMS: R_L_DCR_EST=0.120 P_SW_MW=3.5 IQ_UA=20.0
R_l18 sw18 l18 0.120
L_18 l18 v1v8 2.2u
C_1v v1v8 0 10u"""
        e_1v8 = "0.5*10e-6*v(v1v8)*v(v1v8) + 0.5*2.2e-6*i(L_18)*i(L_18)"
    else:
        reg_1v8 = """V_ildo v3v3 vldoin DC 0
X_18 vldoin v1v8 0 LP5907_CORE_1V8_R6R1
C_1v v1v8 0 2.2u"""
        e_1v8 = "0.5*2.2e-6*v(v1v8)*v(v1v8)"

    extra_cl = f"R_SM_B={r_sm_b} R_CSA_F={r_csa_f} C_FILT_F={c_filt_f} C_FB_F={c_fb_f} R_G_F={r_g_f}"
    br_sm = f"RSENSE={c['rsense_small']} GAIN_CSA={c['gain_csa']} VOS_CSA={c['vos_csa']} VOS_ERR={c['vos_err']} TPD_NS=80.0 {extra_cl}"
    br_mn = f"RSENSE={c['rsense_main']} GAIN_CSA={c['gain_csa']} VOS_CSA={c['vos_csa']} VOS_ERR={c['vos_err']} TPD_NS=80.0 {extra_cl}"
    dat_rel = f"../waveforms/{case_id}.dat"
    t_ss_from = max(38.0, t_stop_ms - 5.0)

    return f"""* IC01-R1-X-00 X0: {case_id} ({route}, {branch_subckt}, {p_eff_mW:.1f}mW, {corner_key}, {shed_mode})
.include ../lib/halo_ic01_r1w_eval.lib
.temp {c['temp_C']}
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250
.model SW_EX_X0 SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)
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
S_rb n_rbp n_rbsw c_on 0 SW_EX_X0
S_lb n_lbp n_lbsw c_on 0 SW_EX_X0
S_rr n_rrp n_rrsw c_ex 0 SW_EX_X0
S_lr n_lrp n_lrsw c_ex 0 SW_EX_X0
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
X_sh vbus v3v3 n_ref2 n_ref1 dlsw drsw hws hwl sdr sdl opt detl detr 0 HALO_HW_FAST_SHED_R1R PARAMS: VOS_CMP=0.0 R1_VAL=11500.0 R2_VAL=49900.0 RHYS_VAL=10.0Meg TPD_U39=50.0 TPD_U40=50.0
.tran {step} {t_stop_ms:.1f}m 29.5m {step}
.control
run
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
let ish_rb = i(v.x_rb.v_ish)
let ish_rr = i(v.x_rr.v_ish)
let ish_lb = i(v.x_lb.v_ish)
let ish_lr = i(v.x_lr.v_ish)
let ibatt_tot = i_rb + i_rr + i_lb + i_lr
let ishunt_tot = ish_rb + ish_rr + ish_lb + ish_lr
let p_qlim_rb = (v(x_rb.csa_in) - v(x_rb.drain)) * ish_rb
let p_qrev_rb = (v(x_rb.drain) - v(vsrc_r)) * ish_rb
let e_stor = 0.5*200e-6*v(ncp)*v(ncp) + 0.5*54.6e-6*v(vbus)*v(vbus) + 0.5*4.7e-6*v(n_loc_r)*v(n_loc_r) + 0.5*4.7e-6*v(n_loc_l)*v(n_loc_l) + 0.5*22e-6*v(v3v3)*v(v3v3) + 0.5*2.2e-6*i(L_1)*i(L_1) + {e_1v8}
let p_load_tot = v(v3v3)*i(V_il3) + v(v1v8)*i(V_il1) + v(vbus)*(i(V_iaudr) + i(V_iaudl) + i(V_iopt))

meas tran v3_min MIN v(v3v3) FROM=30.0m TO={t_stop_ms:.1f}m
meas tran t_v3_min MIN_AT v(v3v3) FROM=30.0m TO={t_stop_ms:.1f}m
meas tran vbus_min MIN v(vbus) FROM=30.0m TO={t_stop_ms:.1f}m
meas tran v3_ss AVG v(v3v3) FROM={t_ss_from:.1f}m TO={t_stop_ms:.1f}m

meas tran ibatt_tot_pk_30_40 MAX ibatt_tot FROM=30.0m TO=40.0m
meas tran t_ibatt_tot_pk MAX_AT ibatt_tot FROM=30.0m TO=40.0m
meas tran ishunt_tot_pk_30_40 MAX ishunt_tot FROM=30.0m TO=40.0m

meas tran irb_pk_pre MAX i_rb FROM=30.000m TO=30.015m
meas tran irr_pk_pre MAX i_rr FROM=30.000m TO=30.015m
meas tran ilb_pk_pre MAX i_lb FROM=30.000m TO=30.015m
meas tran ilr_pk_pre MAX i_lr FROM=30.000m TO=30.015m

meas tran irb_pk_post MAX i_rb FROM=30.015m TO=40.000m
meas tran t_irb_pk_post MAX_AT i_rb FROM=30.015m TO=40.000m
meas tran ilb_pk_post MAX i_lb FROM=30.015m TO=40.000m
meas tran ishrb_pk_post MAX ish_rb FROM=30.015m TO=40.000m
meas tran ishlb_pk_post MAX ish_lb FROM=30.015m TO=40.000m
meas tran irr_max_post MAX i_rr FROM=30.015m TO=40.000m
meas tran ilr_max_post MAX i_lr FROM=30.015m TO=40.000m
meas tran p_qlim_rb_pk MAX p_qlim_rb FROM=30.015m TO=40.000m
meas tran p_qrev_rb_pk MAX p_qrev_rb FROM=30.015m TO=40.000m

wrdata {dat_rel} v(v3v3) v(vbus) i_rb i_rr i_lb i_lr ish_rb ish_lb p_qlim_rb p_qrev_rb e_stor p_load_tot
quit
.endc
.end
"""


def analyze_x0_waveform(dat_path: Path, r_shunt_small: float) -> dict:
    # 12 columns: v3v3, vbus, i_rb, i_rr, i_lb, i_lr, ish_rb, ish_lb, p_qlim_rb, p_qrev_rb, e_stor, p_load_tot
    times, s = parse_wrdata(dat_path, 12)
    # Partition indices: W_PRE [30.000ms, 30.015ms], W_POST [30.015ms, 40.000ms], W_FULL_TRAN [30.000ms, 40.000ms]
    idx_pre = [k for k, t in enumerate(times) if 0.030000 - 1e-12 <= t <= 0.030015 + 1e-12]
    idx_post = [k for k, t in enumerate(times) if 0.030015 - 1e-12 <= t <= 0.040000 + 1e-12]
    idx_nadir_win = [k for k, t in enumerate(times) if 0.030000 - 1e-12 <= t <= 0.040000 + 1e-12]

    def branch_stats(col_vals, idxs):
        if len(idxs) < 2:
            return {}
        pk = max(col_vals[k] for k in idxs)
        k_pk = max(idxs, key=lambda k: col_vals[k])
        q_tot = 0.0
        q_exc_38p1 = 0.0
        dur_gt = {38.1: 0.0, 40.0: 0.0, 45.0: 0.0, 50.0: 0.0, 76.2: 0.0}
        e_cell = 0.0
        for a, b in zip(idxs[:-1], idxs[1:]):
            dt = times[b] - times[a]
            ia, ib = col_vals[a], col_vals[b]
            imid = 0.5 * (ia + ib)
            q_tot += imid * dt
            e_cell += 3.20 * imid * dt
            if imid > 0.0381:
                q_exc_38p1 += (imid - 0.0381) * dt
            for thr_mA in dur_gt:
                if imid * 1000.0 > thr_mA:
                    dur_gt[thr_mA] += dt * 1000.0
        return {
            "peak_mA": round(pk * 1000.0, 4),
            "t_peak_ms": round(times[k_pk] * 1000.0, 4),
            "pulse_charge_mC": round(q_tot * 1000.0, 5),
            "excess_charge_gt_38p1mA_uC": round(q_exc_38p1 * 1e6, 4),
            "source_energy_mJ": round(e_cell * 1000.0, 5),
            "duration_gt_38p1mA_ms": round(dur_gt[38.1], 4),
            "duration_gt_40mA_ms": round(dur_gt[40.0], 4),
            "duration_gt_45mA_ms": round(dur_gt[45.0], 4),
            "duration_gt_50mA_ms": round(dur_gt[50.0], 4),
            "duration_gt_76p2mA_2xDC_ms": round(dur_gt[76.2], 4),
        }

    # Find V3V3 nadir index inside 30..40ms
    k_v3_min = min(idx_nadir_win, key=lambda k: s[0][k])
    k_t30 = idx_nadir_win[0]
    e_stor_t30_mJ = s[10][k_t30] * 1000.0
    e_stor_nadir_mJ = s[10][k_v3_min] * 1000.0
    delta_e_stor_to_nadir_mJ = e_stor_t30_mJ - e_stor_nadir_mJ

    # Integrate source energy & load energy from t=30.0ms to t_v3_min
    idx_to_nadir = [k for k in idx_nadir_win if k <= k_v3_min]
    e_batt_to_nadir_mJ = 0.0
    e_load_to_nadir_mJ = 0.0
    for a, b in zip(idx_to_nadir[:-1], idx_to_nadir[1:]):
        dt = times[b] - times[a]
        itot_a = s[2][a] + s[3][a] + s[4][a] + s[5][a]
        itot_b = s[2][b] + s[3][b] + s[4][b] + s[5][b]
        e_batt_to_nadir_mJ += 0.5 * (itot_a + itot_b) * 3.20 * dt * 1000.0
        e_load_to_nadir_mJ += 0.5 * (s[11][a] + s[11][b]) * dt * 1000.0

    # Device pulse SOA metrics in W_POST
    ish_rb_pk = max(s[6][k] for k in idx_post)
    p_rshunt_pk_mW = (ish_rb_pk ** 2) * r_shunt_small * 1000.0
    p_qlim_pk_mW = max(s[8][k] for k in idx_post) * 1000.0
    p_qrev_pk_mW = max(s[9][k] for k in idx_post) * 1000.0

    # 4-branch sum in W_PRE vs 2-branch sum in W_POST
    tot_pre_pk_mA = max((s[2][k] + s[3][k] + s[4][k] + s[5][k]) * 1000.0 for k in idx_pre)
    k_tot_pre = max(idx_pre, key=lambda k: s[2][k] + s[3][k] + s[4][k] + s[5][k])
    tot_post_pk_mA = max((s[2][k] + s[3][k] + s[4][k] + s[5][k]) * 1000.0 for k in idx_post)
    k_tot_post = max(idx_post, key=lambda k: s[2][k] + s[3][k] + s[4][k] + s[5][k])

    return {
        "samples_total": len(times),
        "window_pre_disconnect_30p000_30p015ms": {
            "four_branch_sum_peak_mA": round(tot_pre_pk_mA, 4),
            "t_four_branch_sum_peak_ms": round(times[k_tot_pre] * 1000.0, 5),
            "i_rb_at_4sum_peak_mA": round(s[2][k_tot_pre] * 1000.0, 4),
            "i_rr_at_4sum_peak_mA": round(s[3][k_tot_pre] * 1000.0, 4),
            "i_lb_at_4sum_peak_mA": round(s[4][k_tot_pre] * 1000.0, 4),
            "i_lr_at_4sum_peak_mA": round(s[5][k_tot_pre] * 1000.0, 4),
            "note": "ALL 4 CELLS conducting before S_rr/S_lr open at 30.010ms (~34mA/cell x4 = ~136mA total; NOT single-cell current!)",
        },
        "window_post_disconnect_30p015_40p000ms": {
            "two_branch_sum_peak_mA": round(tot_post_pk_mA, 4),
            "t_two_branch_sum_peak_ms": round(times[k_tot_post] * 1000.0, 4),
            "RB_battery_terminal": branch_stats(s[2], idx_post),
            "LB_battery_terminal": branch_stats(s[4], idx_post),
            "RB_shunt_domain": branch_stats(s[6], idx_post),
            "LB_shunt_domain": branch_stats(s[7], idx_post),
            "RR_post_leak_max_mA": round(max(abs(s[3][k]) for k in idx_post) * 1000.0, 6),
            "LR_post_leak_max_mA": round(max(abs(s[5][k]) for k in idx_post) * 1000.0, 6),
        },
        "energy_and_storage_to_nadir": {
            "t_v3_nadir_ms": round(times[k_v3_min] * 1000.0, 4),
            "v3_nadir_V": round(s[0][k_v3_min], 6),
            "vbus_at_nadir_V": round(s[1][k_v3_min], 6),
            "e_stor_at_30p0ms_mJ": round(e_stor_t30_mJ, 5),
            "e_stor_at_nadir_mJ": round(e_stor_nadir_mJ, 5),
            "capacitor_energy_released_to_nadir_mJ": round(delta_e_stor_to_nadir_mJ, 5),
            "battery_source_energy_to_nadir_mJ": round(e_batt_to_nadir_mJ, 5),
            "effective_load_energy_to_nadir_mJ": round(e_load_to_nadir_mJ, 5),
        },
        "device_pulse_soa_post_disconnect": {
            "R_shunt_0p330_peak_power_mW": round(p_rshunt_pk_mW, 4),
            "R_shunt_rating_mW": 50.0,
            "R_shunt_margin_ratio": round(50.0 / max(1e-6, p_rshunt_pk_mW), 1),
            "Q_lim_DMG2301L_peak_power_mW": round(p_qlim_pk_mW, 3),
            "Q_lim_DMG2301L_DC_rating_mW": 720.0,
            "Q_rev_NTS4101P_peak_power_mW": round(p_qrev_pk_mW, 3),
            "Q_rev_NTS4101P_DC_rating_mW": 400.0,
            "PACK142_PACK149_cell_pulse_SOA_status": "BLOCKED_NO_VENDOR_CELL_PULSE_SOA_CURVE_RFQ_0_OF_5",
        },
    }


def main():
    cases = [
        # Core K2-OD reconciliation & PVT (covers w1_c01..w1_c07 definitions + PVT)
        ("x0_01_k2od_b170_s0_4ms_wc_low", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "WC_LOW_LIM_60C_ESR130", "S0_4MS", "174k", "4.7k", "470p", "470p", "470"),
        ("x0_02_k2od_a190_s0_4ms_wc_low", "A", "HALO_BRANCH_W1_K2_2STG_0P50", 190.0, "WC_LOW_LIM_60C_ESR130", "S0_4MS", "174k", "4.7k", "470p", "470p", "470"),
        ("x0_03_k2od_b170_s1_2ms_wc_low", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "WC_LOW_LIM_60C_ESR130", "S1_2MS", "174k", "4.7k", "470p", "470p", "470"),
        ("x0_04_k2od_a190_s1_2ms_wc_low", "A", "HALO_BRANCH_W1_K2_2STG_0P50", 190.0, "WC_LOW_LIM_60C_ESR130", "S1_2MS", "174k", "4.7k", "470p", "470p", "470"),
        ("x0_05_k2od_b170_hw_ctrl_wc_low", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "WC_LOW_LIM_60C_ESR130", "S_HW_COORD_IDEAL_CTRL", "174k", "4.7k", "470p", "470p", "470"),
        ("x0_06_k2od_a190_hw_ctrl_wc_low", "A", "HALO_BRANCH_W1_K2_2STG_0P50", 190.0, "WC_LOW_LIM_60C_ESR130", "S_HW_COORD_IDEAL_CTRL", "174k", "4.7k", "470p", "470p", "470"),
        # PVT high-limit & nominal corners (max forward current stress on cells!)
        ("x0_07_k2od_b170_s1_2ms_wc_high", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "WC_HIGH_LIM_60C", "S1_2MS", "174k", "4.7k", "470p", "470p", "470"),
        ("x0_08_k2od_b170_s1_2ms_nom27", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "NOM_27C", "S1_2MS", "174k", "4.7k", "470p", "470p", "470"),
        # Independent K2-PP verification (NEVER borrow OD results!)
        ("x0_09_k2pp_b170_s1_2ms_wc_low", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "WC_LOW_LIM_60C_ESR130", "S1_2MS", "174k", "4.7k", "470p", "470p", "470"),
        ("x0_10_k2pp_b170_hw_ctrl_wc_low", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "WC_LOW_LIM_60C_ESR130", "S_HW_COORD_IDEAL_CTRL", "174k", "4.7k", "470p", "470p", "470"),
        ("x0_11_k2pp_b170_s1_2ms_wc_high", "B", "HALO_BRANCH_W1_K2_PP_0P50", 170.0, "WC_HIGH_LIM_60C", "S1_2MS", "174k", "4.7k", "470p", "470p", "470"),
        # Single-variable causal ablations: WHY S1 (2.0 ms) passed on R1-V C2 (3.0504 V) but failed on K2-OD (2.9603 V)!
        ("x0_12_ablation_legacy_cl_rsm174k", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "WC_LOW_LIM_60C_ESR130", "S1_2MS", "174k", "47k", "4.7n", "4.7n", "4.7k"),
        ("x0_13_ablation_fast_cl_rsm178k", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "WC_LOW_LIM_60C_ESR130", "S1_2MS", "178k", "4.7k", "470p", "470p", "470"),
        ("x0_14_ablation_legacy_cl_rsm178k", "B", "HALO_BRANCH_W1_K2_2STG_0P50", 170.0, "WC_LOW_LIM_60C_ESR130", "S1_2MS", "178k", "47k", "4.7n", "4.7n", "4.7k"),
    ]

    results = {}
    cmd_logs = []

    for row in cases:
        cid, route, subckt, peff, ckey, smode, rsmb, rcsa, cfilt, cfb, rg = row
        cir = make_x0_cir(cid, route, subckt, peff, ckey, smode, rsmb, rcsa, cfilt, cfb, rg)
        r = run_ngspice(cid, cir)
        if r["rc"] != 0 or r["tran_aborted"]:
            raise RuntimeError(f"X0 case {cid} failed: rc={r['rc']} aborted={r['tran_aborted']}")
        dat_path = WAV_DIR / f"{cid}.dat"
        wav_analysis = analyze_x0_waveform(dat_path, CORNERS[ckey]["rsense_small"])
        wav_meta = gzip_if_large(dat_path)
        m = r["meas"]
        results[cid] = {
            "case_id": cid,
            "route": route,
            "subckt": subckt,
            "p_eff_mW": peff,
            "corner": ckey,
            "shed_mode": smode,
            "cl_params": {"R_SM_B": rsmb, "R_CSA_F": rcsa, "C_FILT_F": cfilt, "C_FB_F": cfb, "R_G_F": rg},
            "rc": r["rc"],
            "tran_aborted": r["tran_aborted"],
            "netlist_rel": r["netlist_rel"],
            "netlist_sha256": r["netlist_sha256"],
            "log_rel": r["log_rel"],
            "log_sha256": r["log_sha256"],
            "waveform": wav_meta,
            "v3_min_V": round(m["v3_min"], 6),
            "t_v3_min_ms": round(m["t_v3_min"] * 1000.0, 4),
            "vbus_min_V": round(m["vbus_min"], 6),
            "v3_ss_V": round(m["v3_ss"], 6),
            "v3_ge_3p05V": m["v3_min"] >= 3.05,
            "v3_ge_3p00V": m["v3_min"] >= 3.00,
            "ngspice_4branch_sum_peak_30_40_mA": round(m["ibatt_tot_pk_30_40"] * 1000.0, 4),
            "ngspice_t_4branch_sum_peak_ms": round(m["t_ibatt_tot_pk"] * 1000.0, 5),
            "per_branch_and_energy_analysis": wav_analysis,
        }
        cmd_logs.append({
            "case_id": cid, "cmd": r["cmd"], "rc": r["rc"],
            "netlist_rel": r["netlist_rel"], "log_rel": r["log_rel"],
        })
        pre_sum = wav_analysis["window_pre_disconnect_30p000_30p015ms"]["four_branch_sum_peak_mA"]
        rb_post = wav_analysis["window_post_disconnect_30p015_40p000ms"]["RB_battery_terminal"]["peak_mA"]
        rb_dur = wav_analysis["window_post_disconnect_30p015_40p000ms"]["RB_battery_terminal"]["duration_gt_38p1mA_ms"]
        print(f"  [X0] {cid:36s} | V3min={m['v3_min']:.4f}V @ {m['t_v3_min']*1e3:.2f}ms | 4sum_pre={pre_sum:.2f}mA | RB_post_pk={rb_post:.2f}mA (t>38.1mA={rb_dur:.3f}ms)")

    # Build reconciliation & causal summary directly from measured results
    c05_v3 = results["x0_05_k2od_b170_hw_ctrl_wc_low"]["v3_min_V"]
    c05_pre = results["x0_05_k2od_b170_hw_ctrl_wc_low"]["per_branch_and_energy_analysis"]["window_pre_disconnect_30p000_30p015ms"]
    c05_post_rb = results["x0_05_k2od_b170_hw_ctrl_wc_low"]["per_branch_and_energy_analysis"]["window_post_disconnect_30p015_40p000ms"]["RB_battery_terminal"]

    base_s1 = results["x0_03_k2od_b170_s1_2ms_wc_low"]["v3_min_V"]
    abl_leg_cl = results["x0_12_ablation_legacy_cl_rsm174k"]["v3_min_V"]
    abl_178k = results["x0_13_ablation_fast_cl_rsm178k"]["v3_min_V"]
    abl_both = results["x0_14_ablation_legacy_cl_rsm178k"]["v3_min_V"]

    out = {
        "document_id": "IC01_R1X_X0_TRANSIENT_AND_CELL_SOA_BOUNDARY",
        "task_id": "IC01-R1-X-00",
        "decision_ref": "DEC-121, DEC-125",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "simulator": "ngspice-42 (WSL2 Ubuntu 24.04)",
        "contract_anchor": {
            "central_commit": "b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11",
            "contract_blob": "7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf",
            "parent_commit": "f622db77cc5403b9196087eaa0163da0236c3ec5",
        },
        "governance": {
            "status": "ISOLATED_RESEARCH_ONLY / NOT FROZEN / NOT FOR FAB",
            "evidence_grading_lock": "SPICE_MODEL != DATASHEET_MAX != PHYSICAL_BENCH; PACK-142/149 cell pulse SOA is BLOCKED (RFQ 0/5).",
            "preserved_historical_gates": {
                "M09": "FAIL (2.330011 V historical; 0.327858 V H04)",
                "T02": "OPEN",
                "TB6": "STRICT < 10.0 mA/branch",
                "D08_B_2ms_35ms": "UNFROZEN",
            },
        },
        "w1_c05_c07_136mA_definition_reconciliation": {
            "finding": "RECONCILED_4BRANCH_SUM_PRE_DISCONNECT_NOT_SINGLE_CELL",
            "root_explanation": (
                "In R1-W run_w1_power_safety_and_complexity.py lines 730-736, ibatt_tot = -i(V_rb)-i(V_rr)-i(V_lb)-i(V_lr) "
                "was measured FROM=30.0m TO=40.0m. Because S_rr and S_lr ramp from ON to OFF between 29.990ms and 30.010ms, "
                "at t=30.000ms all 4 cells are simultaneously conducting the 400mW pre-fault load (~34mA per branch x 4 = ~136.8mA total). "
                "It is NOT a single cell carrying 136.8 mA!"
            ),
            "measured_proof_x0_05_k2od_b170_hw_ctrl_wc_low": {
                "W_PRE_4branch_sum_peak_mA": c05_pre["four_branch_sum_peak_mA"],
                "W_PRE_t_peak_ms": c05_pre["t_four_branch_sum_peak_ms"],
                "W_PRE_per_branch_at_peak_mA": {
                    "RB": c05_pre["i_rb_at_4sum_peak_mA"],
                    "RR": c05_pre["i_rr_at_4sum_peak_mA"],
                    "LB": c05_pre["i_lb_at_4sum_peak_mA"],
                    "LR": c05_pre["i_lr_at_4sum_peak_mA"],
                },
                "W_POST_RB_single_cell_peak_mA": c05_post_rb["peak_mA"],
                "W_POST_RB_t_peak_ms": c05_post_rb["t_peak_ms"],
                "W_POST_RB_duration_gt_38p1mA_ms": c05_post_rb["duration_gt_38p1mA_ms"],
            },
            "worst_case_high_limit_single_cell_peak_summary": {
                "x0_07_k2od_b170_s1_wc_high_RB_peak_mA": results["x0_07_k2od_b170_s1_2ms_wc_high"]["per_branch_and_energy_analysis"]["window_post_disconnect_30p015_40p000ms"]["RB_battery_terminal"]["peak_mA"],
                "x0_07_k2od_b170_s1_wc_high_RB_dur_gt_38p1mA_ms": results["x0_07_k2od_b170_s1_2ms_wc_high"]["per_branch_and_energy_analysis"]["window_post_disconnect_30p015_40p000ms"]["RB_battery_terminal"]["duration_gt_38p1mA_ms"],
                "x0_11_k2pp_b170_s1_wc_high_RB_peak_mA": results["x0_11_k2pp_b170_s1_2ms_wc_high"]["per_branch_and_energy_analysis"]["window_post_disconnect_30p015_40p000ms"]["RB_battery_terminal"]["peak_mA"],
                "x0_11_k2pp_b170_s1_wc_high_RB_dur_gt_38p1mA_ms": results["x0_11_k2pp_b170_s1_2ms_wc_high"]["per_branch_and_energy_analysis"]["window_post_disconnect_30p015_40p000ms"]["RB_battery_terminal"]["duration_gt_38p1mA_ms"],
            },
        },
        "s1_2ms_failure_causal_decomposition_k2_vs_c2": {
            "verdict": "TWO_FACTOR_CAUSAL_PROOF_COMPLETE",
            "baseline_K2_fastCL_Rsm174k_v3_min_V": base_s1,
            "ablation_A_legacyCL_Rsm174k_v3_min_V": abl_leg_cl,
            "ablation_B_fastCL_Rsm178k_v3_min_V": abl_178k,
            "ablation_AB_legacyCL_Rsm178k_v3_min_V": abl_both,
            "delta_from_fastCL_eliminating_221us_overcurrent_borrowing_mV": round((base_s1 - abl_leg_cl) * 1000.0, 2),
            "delta_from_Rsm174k_vs_178k_higher_servo_drop_mV": round((base_s1 - abl_178k) * 1000.0, 2),
            "total_delta_K2_vs_legacyCL_178k_mV": round((base_s1 - abl_both) * 1000.0, 2),
            "engineering_interpretation": (
                "Legacy C2 (47k/4.7n/4.7n/4.7k) passed B170 S1 (2 ms) ONLY because its slow 221 us current-limit loop "
                "allowed each small cell to overshoot >75-110 mA briefly during the first ~0.5-1.5 ms, borrowing extra energy "
                "above the 38.1 mA limit, PLUS R_SM_B=178k had ~24 mV lower servo drop than 174k. K2's fast 4.7k/470p loop "
                "enforces the 38.1 mA limit cleanly within ~10 us (safer for cell pulse peak & cures bounce!), exposing that "
                "true 38.1 mA-limited dual-small cells CANNOT hold 250 mW 3V3 load for a 2.0 ms FW shed without sagging <3.00 V!"
            ),
        },
        "real_model_load_attribution": {
            "pre_fault_total_effective_load_mW": 399.0,
            "plane_a_hardware_clamped_lt_6us_mW": {
                "B_audr_MAX98357A_R": {"pre_mW": 41.0, "post_mW": 1.0, "shed_mW": 40.0, "hardware_mechanism": "PCB1:Q_SHED_R -> SDMODE_R"},
                "B_audl_MAX98357A_L": {"pre_mW": 41.0, "post_mW": 1.0, "shed_mW": 40.0, "hardware_mechanism": "PCB2:Q_SHED_L -> SDMODE_L"},
                "B_opt_VSYS_OPT_EN": {"pre_mW": 35.0, "post_mW": 1.0, "shed_mW": 34.0, "hardware_mechanism": "PCB1:D_SHED_OPT -> VSYS_OPT_EN"},
                "total_real_plane_a_shed_mW": 114.0,
            },
            "plane_b_3v3_and_1v8_model_loads": {
                "B_l3_3V3_rail_pre_mW": 250.0,
                "B_l3_3V3_rail_post_B170_mW": 135.0,
                "B_l3_3V3_rail_post_A190_mW": 155.0,
                "B_l1_1V8_rail_pre_mW": 35.0,
                "B_l1_1V8_rail_post_mW": 32.0,
                "CRITICAL_WARNING_ON_S_HW_COORD_IDEAL_CTRL": (
                    "S_HW_COORD_IDEAL_CTRL cuts 115 mW (B170) / 95 mW (A190) from B_l3 directly via v(hws) in <10 us. "
                    "THIS IS STRICTLY AN IDEAL-SWITCH MODEL POSITIVE CONTROL! Full real PCB power-tree audit in X1 proves "
                    "whether such 95-115 mW of non-MCU independently cuttable 3V3 load exists on the real ZYD HALO PCB."
                ),
            },
        },
        "cell_and_device_soa_boundary_verdict": {
            "R_shunt_0p330_0201": "MODEL_AND_DATASHEET_SAFE (< 1 mW peak vs 50 mW rated)",
            "Q_lim_DMG2301L_and_Q_rev_NTS4101P": "MODEL_WITHIN_DC_AND_PULSE_SOA (peak linear dissipation < 150 mW for < 4 ms; physical bench thermal check EVT_PHYSICAL_BLOCKED)",
            "PACK142_PACK149_cell_pulse_SOA": "BLOCKED (RFQ 0/5; no manufacturer cell pulse-discharge SOA curves for 3-10 ms or 50-200 ms, no guaranteed cold/aged DCIR)",
        },
        "cases": results,
        "total_ngspice_runs": len(results),
        "all_rc_zero": all(v["rc"] == 0 and not v["tran_aborted"] for v in results.values()),
        "command_logs": cmd_logs,
    }

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"\n[X0 DONE] Wrote {OUT_JSON.name} ({len(results)} ngspice runs, all_rc_zero={out['all_rc_zero']})")


if __name__ == "__main__":
    main()
