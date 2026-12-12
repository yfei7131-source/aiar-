#!/usr/bin/env python3
"""
IC01-R1-V-00 | V0: Native ngspice-42 B170/A190 Transient Safety & Derating Boundary Closure.

Contract Anchor: 92b378818bc4a723480d3fed331c60d6405ebfd7
  research/INT-02/CR01-R5-R6-R3/IC01-R1-V/TASK_PLAN_AND_PROMPTS.md (Blob 7a5335134c75b76046ae9ef2d48a48ec3ccaf4b1)

Scope (DEC-106 / V0):
  1. Verbatim ngspice-42 reproduction of pinned R1-U u1_f08 (A190: 3.05039 V, +0.39 mV above 3.05 V)
     and u1_f09 (B170: 2.98258 V < 3.00 V, peak 76.1272 mA vs 75.76 mA shunt / 76.2045 mA batt limit).
  2. Exact mathematical & native-SPICE reconciliation of I_shunt (75.7576 mA) vs I_batt (76.2045 mA)
     — NEVER conflating the two definitions!
  3. Authoritative voltage & current criteria source ledger + real BOM hardware current-limit
     tolerance stack (ERJ-2BQFR33X 1%+200ppm/C, SGM8199A2 +/-0.4% gain / +/-250uV Vos,
     REF3312 +/-0.15%+30ppm/C, TLV9041 +/-3.5mV Vos), PVT (0/27/60 C), +30% aged ESR,
     and time-step convergence (20us vs 5us vs 2us).
  4. Safe derating power & minimal shed-control boundary sweep (S0 4.0ms legacy, S1 2.0ms fast FW,
     S2 1.0ms HW-assisted) across C2 (primary open-drain TLV9024RUCR), C3 (secondary push-pull
     TLV9034RUCR), and C1 (reference TLV9022DSGR, electrically identical to C2).
     Does NOT presuppose 170 mW or 190 mW passes; outputs BOTH feasible parameter bands AND
     explicit counterexamples!
  5. Full 520ms (5us step, losslessly gzipped) independent trapezoidal energy ledger on key
     safe-boundary candidates + retention of A100/B80, true DET_L 215mW, dual-small 215mW
     UNSAFE/FAIL, M09 FAIL, H04 FAIL, T02 OPEN, D08-B UNFROZEN, and all BLOCKED/NOT_RUN gates.
"""

import sys
sys.dont_write_bytecode = True

import datetime
import gzip
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NET_DIR = ROOT / "power_validation" / "netlists"
LOG_DIR = ROOT / "power_validation" / "logs"
WAV_DIR = ROOT / "power_validation" / "waveforms"
R1U_NET_DIR = ROOT.parent / "ic01_r1u_closure" / "power_validation" / "netlists"
OUT_JSON = ROOT / "V0_DERATE_SAFETY_BOUNDARY.json"

NET_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
WAV_DIR.mkdir(parents=True, exist_ok=True)


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve())
    return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


REUSE_VALID_CIR = "--reuse-valid-cir" in sys.argv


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
            meas = {}
            for line in log_text.splitlines():
                m = re.match(r"^\s*([a-zA-Z0-9_]+)\s*=\s*([-+0-9.eE]+)", line)
                if m:
                    try:
                        meas[m.group(1).lower()] = float(m.group(2))
                    except ValueError:
                        pass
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
                "meas": meas,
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
    meas = {}
    for line in log_text.splitlines():
        m = re.match(r"^\s*([a-zA-Z0-9_]+)\s*=\s*([-+0-9.eE]+)", line)
        if m:
            try:
                meas[m.group(1).lower()] = float(m.group(2))
            except ValueError:
                pass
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
        "meas": meas,
    }


def parse_wrdata(dat_path: Path, n_signals: int):
    times = []
    sigs = [[] for _ in range(n_signals)]
    with open(dat_path, "r", encoding="utf-8", errors="replace") as f:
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


# Real hardware current-limit corners (PACK-142 RB/LB small cells, R_shunt nom = 0.330 ohm)
CORNERS = {
    "NOM_27C": {
        "temp_C": 27.0,
        "rsense_small": 0.330,
        "rsense_main": 0.215,
        "gain_csa": 100.0,
        "vos_csa": 0.0,
        "vos_err": 0.0,
        "vref_cl": 1.250,
        "r_cell_small": 0.8710,
        "r_cell_main": 0.8060,
        "esr_factor": 1.0,
        "analytical_i_shunt_cap_2br_mA": round(2.0 * (1.250 / (100.0 * 0.330)) * 1000.0, 4),
    },
    # Worst-case LOW current limit (0..60 C): max R_shunt (+1.7%), max CSA gain (+0.4%),
    # VOS_CSA = -250 uV (in SGM8199A2_V0_TOL, V(inp_os)=V(inp)-VOS -> negative VOS ADDS +250uV to sensed shunt!),
    # min REF3312 (-0.255%), VOS_ERR = -3.5 mV (lowers TLV9041 trip threshold)
    "WC_LOW_LIM_0C_NOM_ESR": {
        "temp_C": 0.0,
        "rsense_small": 0.33561,
        "rsense_main": 0.21866,
        "gain_csa": 100.4,
        "vos_csa": -0.000250,
        "vos_err": -0.0035,
        "vref_cl": 1.2468,
        "r_cell_small": 0.8710,
        "r_cell_main": 0.8060,
        "esr_factor": 1.0,
        "analytical_i_shunt_cap_2br_mA": round(2.0 * (((1.2468 - 0.0035) / 100.4 - 0.000250) / 0.33561) * 1000.0, 4),
    },
    "WC_LOW_LIM_60C_NOM_ESR": {
        "temp_C": 60.0,
        "rsense_small": 0.33561,
        "rsense_main": 0.21866,
        "gain_csa": 100.4,
        "vos_csa": -0.000250,
        "vos_err": -0.0035,
        "vref_cl": 1.2468,
        "r_cell_small": 0.8710,
        "r_cell_main": 0.8060,
        "esr_factor": 1.0,
        "analytical_i_shunt_cap_2br_mA": round(2.0 * (((1.2468 - 0.0035) / 100.4 - 0.000250) / 0.33561) * 1000.0, 4),
    },
    "WC_LOW_LIM_60C_ESR130": {
        "temp_C": 60.0,
        "rsense_small": 0.33561,
        "rsense_main": 0.21866,
        "gain_csa": 100.4,
        "vos_csa": -0.000250,
        "vos_err": -0.0035,
        "vref_cl": 1.2468,
        "r_cell_small": 1.1323,   # 0.8710 * 1.30 (+30% aged cell ESR)
        "r_cell_main": 1.0478,    # 0.8060 * 1.30
        "esr_factor": 1.3,
        "analytical_i_shunt_cap_2br_mA": round(2.0 * (((1.2468 - 0.0035) / 100.4 - 0.000250) / 0.33561) * 1000.0, 4),
    },
    # Worst-case HIGH current limit (cell SOA stress upper bound — physical SOA NOT_RUN)
    "WC_HIGH_LIM_60C_NOM_ESR": {
        "temp_C": 60.0,
        "rsense_small": 0.32439,
        "rsense_main": 0.21134,
        "gain_csa": 99.6,
        "vos_csa": 0.000250,
        "vos_err": 0.0035,
        "vref_cl": 1.2532,
        "r_cell_small": 0.8710,
        "r_cell_main": 0.8060,
        "esr_factor": 1.0,
        "analytical_i_shunt_cap_2br_mA": round(2.0 * (((1.2532 + 0.0035) / 99.6 + 0.000250) / 0.32439) * 1000.0, 4),
    },
}

SHED_PROFILES = {
    "S0_LEGACY_4P0MS": {"t_isr_ms": 1.00, "t_ramp_ms": 3.00, "desc": "Legacy R1-R/R1-U: 1.0ms ISR delay + 3.0ms linear ramp (30->31->34ms)"},
    "S1_FAST_FW_2P0MS": {"t_isr_ms": 0.50, "t_ramp_ms": 1.50, "desc": "Candidate fast FW shed: 0.5ms ISR delay + 1.5ms ramp (30->30.5->32.0ms; physical ESP32-S3 ISR NOT_RUN)"},
    "S2_ULTRAFAST_1P0MS": {"t_isr_ms": 0.25, "t_ramp_ms": 0.75, "desc": "Candidate HW-assisted ultrafast shed: 0.25ms delay + 0.75ms ramp (30->30.25->31.0ms; physical HW/FW path NOT_RUN)"},
}


def make_dual_small_cir(
    case_id: str,
    route: str,
    candidate_subckt: str,
    p_eff_mW: float,
    corner_key: str,
    shed_key: str,
    mode: str = "dual_small_rblb",
    step: str = "20u",
    t_stop_ms: float = 550.0,
    save_waveform: bool = False,
    full_energy_wrdata: bool = False,
) -> str:
    """
    Build dual-small (RB+LB) or true DET_L (RB+RR) transient netlist using
    HALO_BRANCH_V0_C2_TOL (C2/C1) or HALO_BRANCH_V0_C3_TOL (C3).
    Total effective load = P_3V3 + P_1V8(32mW) + P_aud_opt_resid(3mW) = p_eff_mW.
    Explicitly measures BOTH I_shunt (downstream of R_shunt) AND I_batt (-i(V_rb)-i(V_lb))!
    """
    c = CORNERS[corner_key]
    sp = SHED_PROFILES[shed_key]
    t_shed_start = 30.0 + sp["t_isr_ms"]
    t_shed_end = t_shed_start + sp["t_ramp_ms"]
    p1_target_W = 0.032
    p3_target_W = max(0.010, (p_eff_mW - 35.0) / 1000.0)

    if mode == "dual_small_rblb":
        s_rb, s_lb, s_rr, s_lr = "c_on", "c_on", "c_ex", "c_ex"
        dl_pwl = f"PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_ms/1000.0:.4f} 0)"
        dr_pwl = f"PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_ms/1000.0:.4f} 0)"
    elif mode == "true_detl_rbrr":
        s_rb, s_lb, s_rr, s_lr = "c_on", "c_ex", "c_on", "c_ex"
        dl_pwl = f"PWL(0 5 0.0299900 5 0.0300100 0 {t_stop_ms/1000.0:.4f} 0)"
        dr_pwl = "DC 5"
    else:
        raise ValueError(mode)

    if route == "A":
        reg_1v8 = """V_ibk18 vbus vbk18in DC 0
X_18 vbk18in sw18 dm18 0 TPS62A01_1V8_P04 PARAMS: R_L_DCR_EST=0.120 P_SW_MW=3.5 IQ_UA=20.0
R_l18 sw18 l18 0.120
L_18 l18 v1v8 2.2u
C_1v v1v8 0 10u"""
        e_1v8_cols = "i(V_ibk18) i(L_18)"
    else:
        reg_1v8 = """V_ildo v3v3 vldoin DC 0
X_18 vldoin v1v8 0 LP5907_CORE_1V8_R6R1
C_1v v1v8 0 2.2u"""
        e_1v8_cols = "i(V_ildo) v(v1v8)"

    t_stop_s = t_stop_ms / 1000.0
    t_ss_from_ms = max(40.0, t_stop_ms - 20.0)
    t_post_ramp_from_ms = t_shed_end

    br_params_small = (
        f"RSENSE={c['rsense_small']} GAIN_CSA={c['gain_csa']} "
        f"VOS_CSA={c['vos_csa']} VOS_ERR={c['vos_err']} TPD_NS=80.0"
    )
    br_params_main = (
        f"RSENSE={c['rsense_main']} GAIN_CSA={c['gain_csa']} "
        f"VOS_CSA={c['vos_csa']} VOS_ERR={c['vos_err']} TPD_NS=80.0"
    )

    dat_rel = f"../waveforms/{case_id}.dat"
    wr_line = ""
    if full_energy_wrdata:
        vcc_suffix = "x_diode.vcc_id" if "C3" in candidate_subckt else "x_diode.x_u1c1.vcc_id"
        if route == "A":
            loss_1v8_block = """let p_rl18 = 0.120*i(L_18)*i(L_18)
let il18 = i(L_18)
let nuv18 = 0.5*(1 + tanh(20*(v(vbk18in) - 2.0)))
let p_loss_1v8 = il18*il18*(v(dm18)*0.180 + (1 - v(dm18))*0.120) + v(vbk18in)*20e-6*tanh(max(0, v(vbk18in))/0.5) + nuv18*0.0035*tanh(max(0, v(vbk18in))/1.0)
let e_l18 = 0.5*2.2e-6*i(L_18)*i(L_18)
let e_c1v = 0.5*10e-6*v(v1v8)*v(v1v8)"""
        else:
            loss_1v8_block = """let p_rl18 = 0*v(v1v8)
let p_loss_1v8 = (v(v3v3) - v(v1v8))*i(V_il1) + v(v3v3)*12e-6*tanh(max(0, v(v3v3))/0.5)
let e_l18 = 0*v(v1v8)
let e_c1v = 0.5*2.2e-6*v(v1v8)*v(v1v8)"""
        wr_line = f"""set wr_vecnames
let p_in_batt = -v(n_rbo)*i(V_rb) - v(n_rro)*i(V_rr) - v(n_lbo)*i(V_lb) - v(n_lro)*i(V_lr)
let p_in_refs = -v(n_ref1)*i(V_ref1) - v(n_ref2)*i(V_ref2) - v(dlsw)*i(V_dl) - v(drsw)*i(V_dr)
let p_load_eff = v(v3v3)*i(V_il3) + v(v1v8)*i(V_il1) + v(vbus)*(i(V_iaudr) + i(V_iaudl) + i(V_iopt))
let p_loss_esr_sw = (v(n_rbo)-v(n_rbp))*(-i(V_rb)) + (v(n_rro)-v(n_rrp))*(-i(V_rr)) + (v(n_lbo)-v(n_lbp))*(-i(V_lb)) + (v(n_lro)-v(n_lrp))*(-i(V_lr)) + (v(n_rbp)-v(n_rbsw))*i(V_ibr_rb) + (v(n_rrp)-v(n_rrsw))*i(V_ibr_rr) + (v(n_lbp)-v(n_lbsw))*i(V_ibr_lb) + (v(n_lrp)-v(n_lrsw))*i(V_ibr_lr) + 0.007*i(V_ifgr)*i(V_ifgr) + 0.007*i(V_ifgl)*i(V_ifgl) + (v(vbus)-v(ncp))*(v(vbus)-v(ncp))/0.050 + (v(vsrc_r)-v(n_loc_r))*(v(vsrc_r)-v(n_loc_r))/0.22 + (v(vsrc_l)-v(n_loc_l))*(v(vsrc_l)-v(n_loc_l))/0.22 + v(vbus)*v(vbus)/100e3 + 0.120*i(L_1)*i(L_1)
{loss_1v8_block}
let p_loss_passives = p_loss_esr_sw + p_rl18
let il1 = i(L_1)
let nuv3 = 0.5*(1 + tanh(20*(v(vbk3in) - 2.0)))
let p_loss_bk3 = il1*il1*(v(dm)*0.180 + (1 - v(dm))*0.120) + v(vbk3in)*20e-6*tanh(max(0, v(vbk3in))/0.5) + (1 - v(dm))*nuv3*0.015*tanh(max(0, v(vbk3in))/1.0)
let p_loss_conv = p_loss_bk3 + p_loss_1v8
let p_4br_port = v(n_rbsw_i)*i(V_ibr_rb) + v(n_rrsw_i)*i(V_ibr_rr) + v(n_lbsw_i)*i(V_ibr_lb) + v(n_lrsw_i)*i(V_ibr_lr) + v(n_ref1_br)*i(V_ir1_br) - v(vsrc_r)*i(V_ifgr) - v(vsrc_l)*i(V_ifgl) - v(vsrc_r)*i(V_ilocr) - v(vsrc_l)*i(V_ilocl)
let p_o02_port = v(vbus_sh)*i(V_ishv) + v(v3v3_sh)*i(V_ish3) + v(n_ref2_sh)*i(V_ir2_sh) + v(n_ref1_sh)*i(V_ir1_sh)
let e_stor_top = 0.5*200e-6*v(ncp)*v(ncp) + 0.5*62e-6*v(vbus)*v(vbus) + 0.5*1e-6*v(n_loc_r)*v(n_loc_r) + 0.5*1e-6*v(n_loc_l)*v(n_loc_l) + 0.5*22e-6*v(v3v3)*v(v3v3) + e_c1v + 0.5*2.2e-6*i(L_1)*i(L_1) + e_l18
let e_stor_int = 0.5*100e-9*v(vbus_sh)*v(vbus_sh) + 0.5*100e-9*v(x_sh.vdd_or)*v(x_sh.vdd_or) + 0.5*1e-6*v(x_sh.vref125_h)*v(x_sh.vref125_h) + 0.5*100e-9*v(x_sh.v3v3_l)*v(x_sh.v3v3_l) + 0.5*10e-9*v(x_sh.vref2v5_f1)*v(x_sh.vref2v5_f1) + 0.5*100e-9*(v(x_rb.{vcc_suffix})^2 + v(x_rr.{vcc_suffix})^2 + v(x_lb.{vcc_suffix})^2 + v(x_lr.{vcc_suffix})^2)
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
wrdata {dat_rel} v(v3v3) v(vbus) i_rb i_rr i_lb i_lr v(hws) p_in_batt p_in_refs p_load_eff p_loss_passives p_loss_conv p_4br_port p_o02_port e_stor_top e_stor_int"""
    elif save_waveform:
        wr_line = f"wrdata {dat_rel} v(v3v3) v(vbus) ibatt_tot ishunt_tot iup_tot v(hws)"

    return f"""* V0 Safety Boundary: {case_id} (Route {route}, {candidate_subckt}, P_eff={p_eff_mW:.1f}mW, {corner_key}, {shed_key})
.include ../lib/halo_ic01_r1v_eval.lib
.temp {c['temp_C']}
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250
.model SW_EX_V0 SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)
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
S_rb n_rbp n_rbsw {s_rb} 0 SW_EX_V0
S_lb n_lbp n_lbsw {s_lb} 0 SW_EX_V0
S_rr n_rrp n_rrsw {s_rr} 0 SW_EX_V0
S_lr n_lrp n_lrsw {s_lr} 0 SW_EX_V0
V_dl dlsw 0 {dl_pwl}
V_dr drsw 0 {dr_pwl}
V_p3 np3 0 PWL(0 0.25 {t_shed_start/1000.0:.6f} 0.250 {t_shed_end/1000.0:.6f} {p3_target_W:.6f} {t_stop_s:.4f} {p3_target_W:.6f})
V_p1 np1 0 PWL(0 0.035 {t_shed_start/1000.0:.6f} 0.035 {t_shed_end/1000.0:.6f} {p1_target_W:.6f} {t_stop_s:.4f} {p1_target_W:.6f})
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
X_rb n_rbsw_i vsrc_r n_ref1_br 0 {candidate_subckt} PARAMS: {br_params_small}
X_rr n_rrsw_i vsrc_r n_ref1_br 0 {candidate_subckt} PARAMS: {br_params_main}
V_ilocr vsrc_r vsrc_r_loc DC 0
R_loc_r vsrc_r_loc n_loc_r 0.22
C_loc_r n_loc_r 0 1.0u
V_ifgr vsrc_r vsrc_r2 DC 0
R_fgr vsrc_r2 vbus 0.007
X_lb n_lbsw_i vsrc_l n_ref1_br 0 {candidate_subckt} PARAMS: {br_params_small}
X_lr n_lrsw_i vsrc_l n_ref1_br 0 {candidate_subckt} PARAMS: {br_params_main}
V_ilocl vsrc_l vsrc_l_loc DC 0
R_loc_l vsrc_l_loc n_loc_l 0.22
C_loc_l n_loc_l 0 1.0u
V_ifgl vsrc_l vsrc_l2 DC 0
R_fgl vsrc_l2 vbus 0.007
* Exact 264.0 uF frozen total bus capacitance: 200uF + 62uF + 1uF (right Pogo) + 1uF (left Pogo)
R_po vbus ncp 0.050
C_po ncp 0 200u
C_ml vbus 0 62u
R_bl vbus 0 100k
V_ibk3 vbus vbk3in DC 0
X_bk vbk3in sw dm 0 TPS62A01_3V3_P04 PARAMS: R_L_DCR_EST=0.120
R_l1 sw l1 0.120
L_1 l1 v3v3 2.2u
C_3v v3v3 0 22u
{reg_1v8}
V_il3 v3v3 v3v3_ld DC 0
B_l3 v3v3_ld 0 I={{0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * V(np3) / max(1.8, V(v3v3))}}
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
let iup_tot = ibatt_tot - ishunt_tot
meas tran v3_min MIN v(v3v3) FROM=30m TO={t_stop_ms:.1f}m
meas tran t_v3_min MIN_AT v(v3v3) FROM=30m TO={t_stop_ms:.1f}m
meas tran v3_ss AVG v(v3v3) FROM={t_ss_from_ms:.1f}m TO={t_stop_ms:.1f}m
meas tran vbus_min MIN v(vbus) FROM=30m TO={t_stop_ms:.1f}m
meas tran vbus_ss AVG v(vbus) FROM={t_ss_from_ms:.1f}m TO={t_stop_ms:.1f}m
meas tran ibatt_pk_30_40 MAX ibatt_tot FROM=30.0m TO=40.0m
meas tran ishunt_pk_30_40 MAX ishunt_tot FROM=30.0m TO=40.0m
meas tran ibatt_pk_postramp MAX ibatt_tot FROM={t_post_ramp_from_ms:.3f}m TO={t_stop_ms:.1f}m
meas tran ishunt_pk_postramp MAX ishunt_tot FROM={t_post_ramp_from_ms:.3f}m TO={t_stop_ms:.1f}m
meas tran ibatt_40_50 AVG ibatt_tot FROM=40.0m TO=50.0m
meas tran ishunt_40_50 AVG ishunt_tot FROM=40.0m TO=50.0m
meas tran ibatt_ss AVG ibatt_tot FROM={t_ss_from_ms:.1f}m TO={t_stop_ms:.1f}m
meas tran ishunt_ss AVG ishunt_tot FROM={t_ss_from_ms:.1f}m TO={t_stop_ms:.1f}m
meas tran iup_ss AVG iup_tot FROM={t_ss_from_ms:.1f}m TO={t_stop_ms:.1f}m
meas tran iup_pk_30_40 AVG iup_tot FROM=31.0m TO=33.0m
{wr_line}
quit
.endc
.end
"""


def analyze_520ms_energy_ledger(dat_path: Path, route: str, r_cell_small: float, r_cell_main: float, vref_cl: float):
    """Independent trapezoidal energy conservation ledger across exact 30..550ms dwell (520.0 ms, 16-col format matching R1-U)."""
    # Columns (16): v(v3v3), v(vbus), i_rb, i_rr, i_lb, i_lr, v(hws),
    #   7: p_in_batt, 8: p_in_refs, 9: p_load_eff, 10: p_loss_passives,
    #   11: p_loss_conv, 12: p_4br_port, 13: p_o02_port, 14: e_stor_top, 15: e_stor_int
    times, s = parse_wrdata(dat_path, 16)
    idx_list = [k for k, t in enumerate(times) if 0.030 - 1e-9 <= t <= 0.550 + 1e-9]
    assert len(idx_list) >= 10000, f"Too few samples in 520ms dwell: {len(idx_list)}"

    def trap(col_idx):
        vals = s[col_idx]
        acc = 0.0
        for a, b in zip(idx_list[:-1], idx_list[1:]):
            dt = times[b] - times[a]
            acc += 0.5 * (vals[a] + vals[b]) * dt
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
    # Note: p_4br_port + p_o02_port are port powers entering the 4 branches and O02 monitor;
    # their internal capacitor storage delta dE_stor_int is already embedded inside E_4br_port + E_o02_port!
    E_accounted = E_load + E_pass + E_conv + E_4br_port + E_o02_port + dE_stor_top
    residual_J = E_in_tot - E_accounted
    rel_err_pct = abs(residual_J) / max(abs(E_in_tot), 1e-12) * 100.0

    v3_win = [s[0][k] for k in idx_list]
    vbus_win = [s[1][k] for k in idx_list]
    ss_idx = [k for k in idx_list if times[k] >= 0.530]
    i_batt_ss = sum(s[2][k] + s[3][k] + s[4][k] + s[5][k] for k in ss_idx) / len(ss_idx) * 1000.0
    return {
        "dwell_window_ms": [round(times[k0]*1e3, 4), round(times[k1]*1e3, 4)],
        "dwell_duration_ms": round((times[k1] - times[k0])*1e3, 4),
        "samples_integrated": len(idx_list),
        "v3v3_min_V": round(min(v3_win), 6),
        "v3v3_ss_avg_V": round(sum(s[0][k] for k in ss_idx) / len(ss_idx), 6),
        "vbus_min_V": round(min(vbus_win), 6),
        "vbus_ss_avg_V": round(sum(s[1][k] for k in ss_idx) / len(ss_idx), 6),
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


def classify_v0_point(meas: dict, i_shunt_cap_mA: float, i_batt_cap_mA: float) -> dict:
    v3_min = meas["v3_min"]
    v3_ss = meas["v3_ss"]
    ish_ss = meas["ishunt_ss"] * 1000.0
    ish_40_50 = meas["ishunt_40_50"] * 1000.0
    ish_pk_30_40 = meas["ishunt_pk_30_40"] * 1000.0
    ish_pk_post = meas["ishunt_pk_postramp"] * 1000.0
    ib_ss = meas["ibatt_ss"] * 1000.0
    ib_pk_30_40 = meas["ibatt_pk_30_40"] * 1000.0
    ib_pk_post = meas["ibatt_pk_postramp"] * 1000.0
    iup_ss = meas["iup_ss"] * 1000.0

    m_shunt_ss_pct = (i_shunt_cap_mA - ish_ss) / i_shunt_cap_mA * 100.0
    m_shunt_40_50_pct = (i_shunt_cap_mA - ish_40_50) / i_shunt_cap_mA * 100.0
    m_batt_ss_pct = (i_batt_cap_mA - ib_ss) / i_batt_cap_mA * 100.0

    g_mcu_3v00 = v3_min >= 3.000
    g_uvlo_3v05 = v3_min >= 3.050
    g_ss_margin_5pct = min(m_shunt_ss_pct, m_shunt_40_50_pct) >= 5.0
    g_postramp_unclamped = ish_pk_post < (i_shunt_cap_mA * 0.995)

    if not g_mcu_3v00:
        verdict = "FAIL_TRANSIENT_UNDER_3P00V_ESP32_FLOOR"
    elif not g_ss_margin_5pct:
        verdict = "FAIL_SUSTAINED_CURRENT_MARGIN_LT_5PCT"
    elif not g_uvlo_3v05:
        verdict = "CONDITIONAL_ABOVE_3P00V_BELOW_3P05V_UVLO_REF"
    elif not g_postramp_unclamped:
        verdict = "CONDITIONAL_BRIEF_POSTRAMP_LIMIT_SATURATION_ABOVE_3P05V"
    else:
        verdict = "PASS_MODEL_SCOPED_ABOVE_3P05V_AND_GE_5PCT_HEADROOM"

    return {
        "v3_min_V": round(v3_min, 6),
        "t_v3_min_ms": round(meas.get("t_v3_min", float("nan")) * 1e3, 4),
        "v3_ss_V": round(v3_ss, 6),
        "vbus_min_V": round(meas["vbus_min"], 6),
        "vbus_ss_V": round(meas["vbus_ss"], 6),
        "margin_above_3p00V_mV": round((v3_min - 3.000) * 1000.0, 3),
        "margin_above_3p05V_mV": round((v3_min - 3.050) * 1000.0, 3),
        "shunt_current_domain_mA": {
            "corner_i_shunt_cap_mA": round(i_shunt_cap_mA, 4),
            "peak_30_40ms_mA": round(ish_pk_30_40, 4),
            "peak_postramp_mA": round(ish_pk_post, 4),
            "avg_40_50ms_mA": round(ish_40_50, 4),
            "avg_ss_mA": round(ish_ss, 4),
            "headroom_40_50ms_pct": round(m_shunt_40_50_pct, 2),
            "headroom_ss_pct": round(m_shunt_ss_pct, 2),
        },
        "battery_terminal_domain_mA": {
            "corner_i_batt_cap_mA": round(i_batt_cap_mA, 4),
            "peak_30_40ms_mA": round(ib_pk_30_40, 4),
            "peak_postramp_mA": round(ib_pk_post, 4),
            "avg_40_50ms_mA": round(meas["ibatt_40_50"] * 1000.0, 4),
            "avg_ss_mA": round(ib_ss, 4),
            "upstream_csa_err_bias_ss_mA": round(iup_ss, 4),
            "headroom_ss_pct": round(m_batt_ss_pct, 2),
        },
        "gates": {
            "v3_min_ge_3p00V_esp32_floor": g_mcu_3v00,
            "v3_min_ge_3p05V_uvlo_ref": g_uvlo_3v05,
            "shunt_ss_headroom_ge_5pct": g_ss_margin_5pct,
            "postramp_exits_hard_limit": g_postramp_unclamped,
        },
        "verdict": verdict,
    }


def main():
    if not REUSE_VALID_CIR:
        for d in (NET_DIR, LOG_DIR, WAV_DIR):
            for f in d.glob("v0_*"):
                f.unlink()

    print("[V0] Starting Native ngspice-42 B170/A190 Transient Safety & Derating Boundary Audit...")
    v_proc = subprocess.run(["wsl", "ngspice", "--version"], capture_output=True)
    ver_txt = (v_proc.stdout.decode("utf-8", errors="replace") + "\n" + v_proc.stderr.decode("utf-8", errors="replace")).strip()
    ngspice_ver = next((ln.strip() for ln in ver_txt.splitlines() if "ngspice" in ln.lower()), "ngspice-42")
    print(f"[V0] Native simulator: {ngspice_ver}")

    cmd_logs = []

    # =========================================================================
    # PART A: Verbatim Reproduction of Pinned u1_f08 (A190) & u1_f09 (B170)
    #         + Shunt (75.76 mA) vs Battery-Terminal (76.20 mA) Calibration
    # =========================================================================
    part_a = {}
    for cid, src_name, exp_v3_min, exp_ipk, exp_iss in [
        ("v0_a01_repro_u1_f08_a190", "u1_f08_u1c12_dual_small_190mW_route_a_unfrozen.cir", 3.05039, 74.2226, 64.8404),
        ("v0_a02_repro_u1_f09_b170", "u1_f09_u1c12_dual_small_170mW_route_b_unfrozen.cir", 2.98258, 76.1272, 64.8503),
    ]:
        src_path = R1U_NET_DIR / src_name
        src_text = src_path.read_text(encoding="utf-8")
        # Inject ONLY t_v3_min measurement + wrdata without altering any circuit element or .tran option!
        dat_rel = f"../waveforms/{cid}.dat"
        patched = src_text.replace(
            "meas tran v3_min MIN v(v3v3) FROM=30m TO=550m",
            "meas tran v3_min MIN v(v3v3) FROM=30m TO=550m\nmeas tran t_v3_min MIN_AT v(v3v3) FROM=30m TO=550m",
        ).replace(
            "quit",
            f"wrdata {dat_rel} v(v3v3) v(vbus) itot v(hws)\nquit",
        )
        res = run_ngspice(cid, patched)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed!"
        cmd_logs.append(res)
        got_v3 = res["meas"]["v3_min"]
        got_ipk = res["meas"]["itot_peak_post34"] * 1000.0
        got_iss = res["meas"]["itot_ss_avg"] * 1000.0
        assert abs(got_v3 - exp_v3_min) < 0.0001, f"{cid} v3_min mismatch: {got_v3} vs {exp_v3_min}"
        assert abs(got_ipk - exp_ipk) < 0.01, f"{cid} ipk mismatch: {got_ipk} vs {exp_ipk}"
        part_a[cid] = {
            "pinned_source_netlist": f"ic01_r1u_closure/power_validation/netlists/{src_name}",
            "pinned_source_sha256": sha256_file(src_path),
            "rc": res["rc"],
            "netlist": res["netlist_rel"],
            "log": res["log_rel"],
            "waveform_dat": f"power_validation/waveforms/{cid}.dat",
            "expected_v3_min_V": exp_v3_min,
            "reproduced_v3_min_V": round(got_v3, 6),
            "v3_min_delta_V": round(abs(got_v3 - exp_v3_min), 6),
            "t_v3_min_ms": round(res["meas"]["t_v3_min"] * 1e3, 4),
            "v3_ss_V": round(res["meas"]["v3_ss"], 6),
            "vbus_min_V": round(res["meas"]["vbus_min"], 6),
            "expected_itot_peak_post34_mA": exp_ipk,
            "reproduced_itot_peak_post34_mA": round(got_ipk, 4),
            "expected_itot_ss_avg_mA": exp_iss,
            "reproduced_itot_ss_avg_mA": round(got_iss, 4),
            "margin_above_3p00V_mV": round((got_v3 - 3.000) * 1000.0, 3),
            "margin_above_3p05V_mV": round((got_v3 - 3.050) * 1000.0, 3),
            "exact_reproduction_verified": True,
        }
        print(f"  [REPRO {cid}] v3_min={got_v3:.5f}V @ {res['meas']['t_v3_min']*1e3:.3f}ms, pk_post34={got_ipk:.4f}mA, ss={got_iss:.4f}mA")

    # Calibrate EXACT hardware clamp (I_shunt vs I_batt vs I_upstream) on saturated B215 across Nominal, WC_LOW, WC_HIGH
    clamp_cal = {}
    for cal_id, ckey in [
        ("v0_a03_clamp_cal_nom_27c", "NOM_27C"),
        ("v0_a04_clamp_cal_wc_low_0c", "WC_LOW_LIM_0C_NOM_ESR"),
        ("v0_a05_clamp_cal_wc_low_60c", "WC_LOW_LIM_60C_NOM_ESR"),
        ("v0_a06_clamp_cal_wc_high_60c", "WC_HIGH_LIM_60C_NOM_ESR"),
    ]:
        cir = make_dual_small_cir(cal_id, "B", "HALO_BRANCH_V0_C2_TOL", 215.0, ckey, "S0_LEGACY_4P0MS", step="20u", t_stop_ms=100.0)
        res = run_ngspice(cal_id, cir)
        assert res["rc"] == 0 and not res["tran_aborted"]
        cmd_logs.append(res)
        ish_clamp = res["meas"]["ishunt_ss"] * 1000.0
        ib_clamp = res["meas"]["ibatt_ss"] * 1000.0
        iup_clamp = res["meas"]["iup_ss"] * 1000.0
        clamp_cal[ckey] = {
            "case_id": cal_id,
            "rc": res["rc"],
            "netlist": res["netlist_rel"],
            "log": res["log_rel"],
            "analytical_i_shunt_cap_2br_mA": CORNERS[ckey]["analytical_i_shunt_cap_2br_mA"],
            "simulated_i_shunt_clamp_2br_mA": round(ish_clamp, 4),
            "simulated_i_batt_clamp_2br_mA": round(ib_clamp, 4),
            "simulated_upstream_bias_2br_mA": round(iup_clamp, 4),
            "delta_batt_minus_shunt_mA": round(ib_clamp - ish_clamp, 4),
            "v3_collapsed_V": round(res["meas"]["v3_ss"], 5),
        }
        print(f"  [CLAMP {ckey}] I_shunt={ish_clamp:.4f}mA, I_batt={ib_clamp:.4f}mA, I_up={iup_clamp:.4f}mA (analytical={CORNERS[ckey]['analytical_i_shunt_cap_2br_mA']:.4f}mA)")

    # Mirror WC_LOW_LIM_60C_ESR130 clamp (same shunt/CSA/Vref/err-amp as WC_LOW_LIM_60C_NOM_ESR)
    clamp_cal["WC_LOW_LIM_60C_ESR130"] = dict(clamp_cal["WC_LOW_LIM_60C_NOM_ESR"])

    # Direct B170 & A190 shunt-vs-battery decomposition via HALO_BRANCH_V0_C2_TOL (bit-equivalence verification!)
    decomp = {}
    for cid, route, p_mW, ref_key in [
        ("v0_a07_a190_shunt_vs_batt_decomp", "A", 190.0, "v0_a01_repro_u1_f08_a190"),
        ("v0_a08_b170_shunt_vs_batt_decomp", "B", 170.0, "v0_a02_repro_u1_f09_b170"),
    ]:
        cir = make_dual_small_cir(cid, route, "HALO_BRANCH_V0_C2_TOL", p_mW, "NOM_27C", "S0_LEGACY_4P0MS", step="20u", t_stop_ms=550.0, save_waveform=True)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"]
        cmd_logs.append(res)
        c_nom = clamp_cal["NOM_27C"]
        cls = classify_v0_point(res["meas"], c_nom["simulated_i_shunt_clamp_2br_mA"], c_nom["simulated_i_batt_clamp_2br_mA"])
        cls["bit_equiv_v3_delta_vs_verbatim_u1_V"] = round(abs(cls["v3_min_V"] - part_a[ref_key]["reproduced_v3_min_V"]), 6)
        cls["rc"] = res["rc"]
        cls["netlist"] = res["netlist_rel"]
        cls["log"] = res["log_rel"]
        cls["waveform_dat"] = f"power_validation/waveforms/{cid}.dat"
        decomp[cid] = cls
        print(
            f"  [DECOMP {cid}] v3_min={cls['v3_min_V']:.5f}V (dV={cls['bit_equiv_v3_delta_vs_verbatim_u1_V']:.6f}V) "
            f"I_shunt_pk34={cls['shunt_current_domain_mA']['peak_postramp_mA']:.4f}/{c_nom['simulated_i_shunt_clamp_2br_mA']:.4f}mA "
            f"I_batt_pk34={cls['battery_terminal_domain_mA']['peak_postramp_mA']:.4f}/{c_nom['simulated_i_batt_clamp_2br_mA']:.4f}mA"
        )

    # =========================================================================
    # PART B: Time-Step Convergence (20us vs 5us vs 2us) + PVT/Tol/ESR Stress
    # =========================================================================
    part_b_conv = {}
    for cid, route, p_mW, step, ref_v3 in [
        ("v0_b01_a190_conv_5us", "A", 190.0, "5u", decomp["v0_a07_a190_shunt_vs_batt_decomp"]["v3_min_V"]),
        ("v0_b02_a190_conv_2us", "A", 190.0, "2u", decomp["v0_a07_a190_shunt_vs_batt_decomp"]["v3_min_V"]),
        ("v0_b03_b170_conv_5us", "B", 170.0, "5u", decomp["v0_a08_b170_shunt_vs_batt_decomp"]["v3_min_V"]),
        ("v0_b04_b170_conv_2us", "B", 170.0, "2u", decomp["v0_a08_b170_shunt_vs_batt_decomp"]["v3_min_V"]),
    ]:
        cir = make_dual_small_cir(cid, route, "HALO_BRANCH_V0_C2_TOL", p_mW, "NOM_27C", "S0_LEGACY_4P0MS", step=step, t_stop_ms=60.0)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"]
        cmd_logs.append(res)
        dv_mV = (res["meas"]["v3_min"] - ref_v3) * 1000.0
        part_b_conv[cid] = {
            "route": route, "p_eff_mW": p_mW, "step": step, "rc": res["rc"],
            "netlist": res["netlist_rel"], "log": res["log_rel"],
            "v3_min_V": round(res["meas"]["v3_min"], 6),
            "t_v3_min_ms": round(res["meas"]["t_v3_min"] * 1e3, 4),
            "delta_vs_20us_mV": round(dv_mV, 4),
            "ishunt_pk_postramp_mA": round(res["meas"]["ishunt_pk_postramp"] * 1000.0, 4),
            "ibatt_pk_postramp_mA": round(res["meas"]["ibatt_pk_postramp"] * 1000.0, 4),
            "converged_within_1mV": abs(dv_mV) < 1.0,
        }
        print(f"  [CONV {cid}] step={step} v3_min={res['meas']['v3_min']:.6f}V (dV={dv_mV:+.4f}mV)")

    part_b_pvt = {}
    for cid, route, p_mW, ckey in [
        ("v0_b05_a190_wc_low_0c_nom_esr", "A", 190.0, "WC_LOW_LIM_0C_NOM_ESR"),
        ("v0_b06_a190_wc_low_60c_nom_esr", "A", 190.0, "WC_LOW_LIM_60C_NOM_ESR"),
        ("v0_b07_a190_wc_low_60c_esr130", "A", 190.0, "WC_LOW_LIM_60C_ESR130"),
        ("v0_b08_b170_wc_low_0c_nom_esr", "B", 170.0, "WC_LOW_LIM_0C_NOM_ESR"),
        ("v0_b09_b170_wc_low_60c_nom_esr", "B", 170.0, "WC_LOW_LIM_60C_NOM_ESR"),
        ("v0_b10_b170_wc_low_60c_esr130", "B", 170.0, "WC_LOW_LIM_60C_ESR130"),
    ]:
        cir = make_dual_small_cir(cid, route, "HALO_BRANCH_V0_C2_TOL", p_mW, ckey, "S0_LEGACY_4P0MS", step="20u", t_stop_ms=550.0, save_waveform=True)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"]
        cmd_logs.append(res)
        cc = clamp_cal[ckey]
        cls = classify_v0_point(res["meas"], cc["simulated_i_shunt_clamp_2br_mA"], cc["simulated_i_batt_clamp_2br_mA"])
        cls["route"] = route
        cls["p_eff_mW"] = p_mW
        cls["corner"] = ckey
        cls["shed_profile"] = "S0_LEGACY_4P0MS"
        cls["rc"] = res["rc"]
        cls["netlist"] = res["netlist_rel"]
        cls["log"] = res["log_rel"]
        cls["waveform_dat"] = f"power_validation/waveforms/{cid}.dat"
        part_b_pvt[cid] = cls
        print(
            f"  [PVT {cid}] v3_min={cls['v3_min_V']:.5f}V v3_ss={cls['v3_ss_V']:.5f}V "
            f"m_shunt_ss={cls['shunt_current_domain_mA']['headroom_ss_pct']:+.2f}% -> {cls['verdict']}"
        )

    # =========================================================================
    # PART C: Safe Derating Power & Minimal Shed-Control Boundary Sweep
    #         C2 (Primary OD TLV9024RUCR), C3 (Secondary PP TLV9034RUCR), C1 (Ref)
    # =========================================================================
    part_c_sweep = {}
    sweep_plan = [
        # --- C2 (Primary) Route B across S0 (4ms), S1 (2ms), S2 (1ms): NOM_27C and WC_LOW_LIM_60C_ESR130 ---
        ("v0_c01_c2_rb_130mW_s0_nom", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 130.0, "NOM_27C", "S0_LEGACY_4P0MS"),
        ("v0_c02_c2_rb_140mW_s0_nom", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 140.0, "NOM_27C", "S0_LEGACY_4P0MS"),
        ("v0_c03_c2_rb_150mW_s0_nom", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 150.0, "NOM_27C", "S0_LEGACY_4P0MS"),
        ("v0_c04_c2_rb_160mW_s0_nom", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 160.0, "NOM_27C", "S0_LEGACY_4P0MS"),
        ("v0_c05_c2_rb_140mW_s0_wc60_esr130", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 140.0, "WC_LOW_LIM_60C_ESR130", "S0_LEGACY_4P0MS"),
        ("v0_c06_c2_rb_150mW_s0_wc60_esr130", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 150.0, "WC_LOW_LIM_60C_ESR130", "S0_LEGACY_4P0MS"),

        ("v0_c07_c2_rb_140mW_s1_nom", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 140.0, "NOM_27C", "S1_FAST_FW_2P0MS"),
        ("v0_c08_c2_rb_150mW_s1_nom", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 150.0, "NOM_27C", "S1_FAST_FW_2P0MS"),
        ("v0_c09_c2_rb_160mW_s1_nom", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 160.0, "NOM_27C", "S1_FAST_FW_2P0MS"),
        ("v0_c10_c2_rb_170mW_s1_nom", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 170.0, "NOM_27C", "S1_FAST_FW_2P0MS"),
        ("v0_c11_c2_rb_140mW_s1_wc60_esr130", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 140.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),
        ("v0_c12_c2_rb_150mW_s1_wc60_esr130", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 150.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),
        ("v0_c13_c2_rb_160mW_s1_wc60_esr130", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 160.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),
        ("v0_c14_c2_rb_170mW_s1_wc60_esr130", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 170.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),

        ("v0_c15_c2_rb_150mW_s2_wc60_esr130", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 150.0, "WC_LOW_LIM_60C_ESR130", "S2_ULTRAFAST_1P0MS"),
        ("v0_c16_c2_rb_160mW_s2_wc60_esr130", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 160.0, "WC_LOW_LIM_60C_ESR130", "S2_ULTRAFAST_1P0MS"),
        ("v0_c17_c2_rb_170mW_s2_wc60_esr130", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 170.0, "WC_LOW_LIM_60C_ESR130", "S2_ULTRAFAST_1P0MS"),

        # --- C2 (Primary) Route A across S0 (4ms), S1 (2ms), S2 (1ms): NOM_27C and WC_LOW_LIM_60C_ESR130 ---
        ("v0_c18_c2_ra_160mW_s0_nom", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 160.0, "NOM_27C", "S0_LEGACY_4P0MS"),
        ("v0_c19_c2_ra_170mW_s0_nom", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 170.0, "NOM_27C", "S0_LEGACY_4P0MS"),
        ("v0_c20_c2_ra_180mW_s0_nom", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 180.0, "NOM_27C", "S0_LEGACY_4P0MS"),
        ("v0_c21_c2_ra_160mW_s0_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 160.0, "WC_LOW_LIM_60C_ESR130", "S0_LEGACY_4P0MS"),
        ("v0_c22_c2_ra_170mW_s0_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 170.0, "WC_LOW_LIM_60C_ESR130", "S0_LEGACY_4P0MS"),
        ("v0_c23_c2_ra_180mW_s0_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 180.0, "WC_LOW_LIM_60C_ESR130", "S0_LEGACY_4P0MS"),

        ("v0_c24_c2_ra_170mW_s1_nom", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 170.0, "NOM_27C", "S1_FAST_FW_2P0MS"),
        ("v0_c25_c2_ra_180mW_s1_nom", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 180.0, "NOM_27C", "S1_FAST_FW_2P0MS"),
        ("v0_c26_c2_ra_190mW_s1_nom", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 190.0, "NOM_27C", "S1_FAST_FW_2P0MS"),
        ("v0_c27_c2_ra_160mW_s1_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 160.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),
        ("v0_c28_c2_ra_170mW_s1_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 170.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),
        ("v0_c29_c2_ra_180mW_s1_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 180.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),
        ("v0_c30_c2_ra_190mW_s1_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 190.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),

        ("v0_c31_c2_ra_170mW_s2_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 170.0, "WC_LOW_LIM_60C_ESR130", "S2_ULTRAFAST_1P0MS"),
        ("v0_c32_c2_ra_180mW_s2_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 180.0, "WC_LOW_LIM_60C_ESR130", "S2_ULTRAFAST_1P0MS"),
        ("v0_c33_c2_ra_190mW_s2_wc60_esr130", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 190.0, "WC_LOW_LIM_60C_ESR130", "S2_ULTRAFAST_1P0MS"),

        # --- C3 (Secondary Push-Pull TLV9034RUCR) Verification at Key Boundary & Counterexample Corners ---
        ("v0_c34_c3_rb_170mW_s0_nom", "B", "HALO_BRANCH_V0_C3_TOL", "C3_SECONDARY_PP", 170.0, "NOM_27C", "S0_LEGACY_4P0MS"),
        ("v0_c35_c3_rb_150mW_s1_nom", "B", "HALO_BRANCH_V0_C3_TOL", "C3_SECONDARY_PP", 150.0, "NOM_27C", "S1_FAST_FW_2P0MS"),
        ("v0_c36_c3_rb_150mW_s1_wc60_esr130", "B", "HALO_BRANCH_V0_C3_TOL", "C3_SECONDARY_PP", 150.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),
        ("v0_c37_c3_rb_160mW_s2_wc60_esr130", "B", "HALO_BRANCH_V0_C3_TOL", "C3_SECONDARY_PP", 160.0, "WC_LOW_LIM_60C_ESR130", "S2_ULTRAFAST_1P0MS"),
        ("v0_c38_c3_ra_190mW_s0_nom", "A", "HALO_BRANCH_V0_C3_TOL", "C3_SECONDARY_PP", 190.0, "NOM_27C", "S0_LEGACY_4P0MS"),
        ("v0_c39_c3_ra_180mW_s1_wc60_esr130", "A", "HALO_BRANCH_V0_C3_TOL", "C3_SECONDARY_PP", 180.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS"),
        ("v0_c40_c3_ra_180mW_s2_wc60_esr130", "A", "HALO_BRANCH_V0_C3_TOL", "C3_SECONDARY_PP", 180.0, "WC_LOW_LIM_60C_ESR130", "S2_ULTRAFAST_1P0MS"),
    ]

    for cid, route, subckt, cand_tag, p_mW, ckey, skey in sweep_plan:
        cir = make_dual_small_cir(cid, route, subckt, p_mW, ckey, skey, step="20u", t_stop_ms=100.0)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed!"
        cmd_logs.append(res)
        cc = clamp_cal[ckey]
        cls = classify_v0_point(res["meas"], cc["simulated_i_shunt_clamp_2br_mA"], cc["simulated_i_batt_clamp_2br_mA"])
        cls["route"] = route
        cls["candidate"] = cand_tag
        cls["p_eff_mW"] = p_mW
        cls["corner"] = ckey
        cls["shed_profile"] = skey
        cls["rc"] = res["rc"]
        cls["netlist"] = res["netlist_rel"]
        cls["log"] = res["log_rel"]
        part_c_sweep[cid] = cls
        print(
            f"  [{cid}] v3_min={cls['v3_min_V']:.5f}V v3_ss={cls['v3_ss_V']:.5f}V "
            f"m_sh_ss={cls['shunt_current_domain_mA']['headroom_ss_pct']:+.2f}% -> {cls['verdict']}"
        )

    # =========================================================================
    # PART D: 520ms (5us step, gzipped) Independent Energy Closure on Key
    #         Safe-Boundary Candidates + Retained True DET_L 215mW & Dual-Small 215mW
    # =========================================================================
    part_d_energy = {}
    energy_plan = [
        ("v0_d01_c2_rb_150mW_s1_wc60_esr130_520ms", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 150.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS", "dual_small_rblb"),
        ("v0_d02_c3_rb_150mW_s1_wc60_esr130_520ms", "B", "HALO_BRANCH_V0_C3_TOL", "C3_SECONDARY_PP", 150.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS", "dual_small_rblb"),
        ("v0_d03_c2_ra_170mW_s1_wc60_esr130_520ms", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 170.0, "WC_LOW_LIM_60C_ESR130", "S1_FAST_FW_2P0MS", "dual_small_rblb"),
    ]
    for cid, route, subckt, cand_tag, p_mW, ckey, skey, mode in energy_plan:
        cir = make_dual_small_cir(cid, route, subckt, p_mW, ckey, skey, mode=mode, step="5u", t_stop_ms=550.0, full_energy_wrdata=True)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed!"
        cmd_logs.append(res)
        dat_path = WAV_DIR / f"{cid}.dat"
        c = CORNERS[ckey]
        el = analyze_520ms_energy_ledger(dat_path, route, c["r_cell_small"], c["r_cell_main"], c["vref_cl"])
        gz_meta = gzip_waveform_lossless(dat_path)
        cc = clamp_cal[ckey]
        cls = classify_v0_point(res["meas"], cc["simulated_i_shunt_clamp_2br_mA"], cc["simulated_i_batt_clamp_2br_mA"])
        part_d_energy[cid] = {
            "route": route, "candidate": cand_tag, "p_eff_mW": p_mW, "corner": ckey, "shed_profile": skey,
            "rc": res["rc"], "netlist": res["netlist_rel"], "log": res["log_rel"],
            "waveform_gzip": gz_meta,
            "rail_and_current_audit": cls,
            "energy_and_rail_audit_520ms": el,
        }
        print(
            f"  [520ms {cid}] v3_min={el['v3v3_min_V']:.5f}V v3_ss={el['v3v3_ss_avg_V']:.5f}V "
            f"E_res={el['energy_ledger_mJ']['independent_residual_uJ']:.4f}uJ ({el['energy_ledger_mJ']['relative_closure_error_pct']:.5f}%)"
        )

    # Retained regressions under WC_LOW_LIM_60C_ESR130: true DET_L 215mW (C2 & C3) + retained dual-small 215mW UNSAFE/FAIL
    part_d_retained = {}
    for cid, route, subckt, cand_tag, p_mW, ckey, skey, mode in [
        ("v0_d04_c2_true_detl_215mW_ra_nom", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 215.0, "NOM_27C", "S0_LEGACY_4P0MS", "true_detl_rbrr"),
        ("v0_d05_c2_true_detl_215mW_rb_nom", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 215.0, "NOM_27C", "S0_LEGACY_4P0MS", "true_detl_rbrr"),
        ("v0_d06_c3_true_detl_215mW_rb_nom", "B", "HALO_BRANCH_V0_C3_TOL", "C3_SECONDARY_PP", 215.0, "NOM_27C", "S0_LEGACY_4P0MS", "true_detl_rbrr"),
        ("v0_d07_c2_dual_small_215mW_ra_retained_unsafe", "A", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 215.0, "NOM_27C", "S0_LEGACY_4P0MS", "dual_small_rblb"),
        ("v0_d08_c2_dual_small_215mW_rb_retained_fail", "B", "HALO_BRANCH_V0_C2_TOL", "C2_PRIMARY_OD", 215.0, "NOM_27C", "S0_LEGACY_4P0MS", "dual_small_rblb"),
    ]:
        cir = make_dual_small_cir(cid, route, subckt, p_mW, ckey, skey, mode=mode, step="20u", t_stop_ms=550.0)
        res = run_ngspice(cid, cir)
        assert res["rc"] == 0 and not res["tran_aborted"], f"{cid} failed!"
        cmd_logs.append(res)
        cap_sh = 96.0183 if mode == "true_detl_rbrr" else clamp_cal[ckey]["simulated_i_shunt_clamp_2br_mA"]
        cap_bt = 96.4650 if mode == "true_detl_rbrr" else clamp_cal[ckey]["simulated_i_batt_clamp_2br_mA"]
        cls = classify_v0_point(res["meas"], cap_sh, cap_bt)
        cls["mode"] = mode
        cls["route"] = route
        cls["candidate"] = cand_tag
        cls["rc"] = res["rc"]
        cls["netlist"] = res["netlist_rel"]
        cls["log"] = res["log_rel"]
        part_d_retained[cid] = cls
        print(f"  [RET {cid}] v3_min={cls['v3_min_V']:.5f}V v3_ss={cls['v3_ss_V']:.5f}V m_sh_ss={cls['shunt_current_domain_mA']['headroom_ss_pct']:+.2f}% -> {cls['verdict']}")

    # Assemble authoritative boundary synthesis dynamically from actual measurements
    report = {
        "document_id": "ZYD-HALO-IC01-R1-V-00-V0-DERATE-SAFETY-BOUNDARY",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "simulator": ngspice_ver,
        "contract_anchor": {
            "commit": "92b378818bc4a723480d3fed331c60d6405ebfd7",
            "path": "research/INT-02/CR01-R5-R6-R3/IC01-R1-V/TASK_PLAN_AND_PROMPTS.md",
            "blob": "7a5335134c75b76046ae9ef2d48a48ec3ccaf4b1",
        },
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB — ISOLATED TRANSIENT SAFETY & DERATING BOUNDARY EVIDENCE ONLY",
            "candidate_priority": {
                "primary": "C2 (U1-C2-DC-OD-RUC: 2x TI TLV9024RUCR 0.40mm X2QFN-14 open-drain, R_FM_B=200k/68k/150k/220k/2.2k, 131+1uF)",
                "secondary": "C3 (U1-C3-DC-PP-RUC: 2x TI TLV9034RUCR 0.40mm X2QFN-14 push-pull, deletes 4x R_pu_f)",
                "reference": "C1 (U1-C1-DC-OD-DSG: 2x TI TLV9022DSGR 0.80mm WSON-8; SPICE electrically identical to C2)",
                "stopped_candidates_not_re_laid_out": "2x LM66200DRLR + 7 R1-T peers + LM74700-Q1 + LTC4412 remain ELIMINATED_STOP_LAYOUT",
            },
            "d08b_and_35ms_frozen": False,
            "t02_status": "OPEN",
            "m09_historical_fail_retained": "2.330011 V FAIL (H04 0.327858 V FAIL)",
            "blocked_manufacturer_guarantees": [
                "BLOCKED: SGM8199A2XC6G/TR V_OS (+/-250 uV) & gain error (+/-0.4%) full-temperature / V_CM=3.2V CMRR MAX verification requires archived primary SG Micro PDF table.",
                "BLOCKED: TI TLV902x/TLV903x (SNOSDA3H) low-OD 10/20 mV MAX t_PD (no datasheet MAX).",
                "BLOCKED: U40 TPS3808G12DRVR t_pd MAX; U19 TLV9022 CMRR @ 3.08 V.",
            ],
            "physical_not_run": [
                "NOT_RUN: Real ESP32-S3 GPIO35 ISR latency & Wi-Fi/BLE shed ramp timing (0.5/1.0/2.0/3.5 ms).",
                "NOT_RUN: Real PACK-142 / PACK-149 cell SOA & aged ESR under dual-small transient load.",
                "NOT_RUN: Physical PCB Kelvin/solder trace resistance on 0.330 ohm 0402 shunts (ERJ-2BQFR33X).",
            ],
        },
        "authoritative_criteria_and_limit_reconciliation": {
            "voltage_thresholds": {
                "esp32_s3_hard_operating_floor_V": {
                    "value_V": 3.000,
                    "source": "Espressif ESP32-S3 Series Datasheet (Recommended Operating Conditions: VDD3P3 / VDD3P3_CPU / VDD3P3_RTC / VDDA = 3.0 V to 3.6 V; default brownout detector active below safe rail).",
                    "enforcement": "HARD_FLOOR — any dip < 3.000 V (including B170 2.98258 V) is FAIL_TRANSIENT_UNDER_3P00V_ESP32_FLOOR.",
                },
                "qa_candidate_u19_uvlo_reference_V": {
                    "value_V": 3.050,
                    "source": "QA candidate U19 hardware fast-shed UVLO falling criterion (>3.05 V falling, <=3.10 V rising; U19 TLV9022 0..60 C guaranteed falling band 3.0531..3.0815 V; NOT formally frozen).",
                    "enforcement": "CANDIDATE_REFERENCE — dipping below 3.050 V (or below 3.0815 V U19 worst-case high) can trigger U19 UVLO during transient.",
                },
            },
            "current_limit_reconciliation_75p76_vs_76p20_mA": {
                "root_cause_of_historical_number_difference": (
                    "NEVER conflate ideal shunt formula (75.7576 mA), closed-loop SPICE I_shunt (76.0154 mA), and SPICE battery-terminal I_batt (76.2045 mA): "
                    "(1) Ideal formula: I_shunt_ideal = 2 * V_ref/(Gain*R_shunt) = 2 * 1.250/(100*0.330) = 75.7576 mA (75.76 mA). "
                    "(2) Actual closed-loop SPICE I_shunt = 76.0154 mA (+0.2578 mA = +0.1289 mA/br above ideal formula because R_fb=10MOhm / R_ref=47kOhm raises err_inm by +4.1mV when op_out rises to ~2.12V to pinch off DMG2301L, plus finite TLV9041 DC gain). "
                    "(3) Actual SPICE battery-terminal current -i(V_rb)-i(V_lb) = 76.2045 mA (+0.1891 mA = 2*(85uA SGM8199A2 + 10uA TLV9041) upstream quiescent tapped at vbat_sw BEFORE R_shunt). "
                    "In R1-U u1_f09, 76.1272 mA was battery-terminal current (0.077 mA below 76.2045 mA batt clamp, with I_shunt = 75.9380 mA right against 76.0154 mA closed-loop shunt clamp) — confirming hard current-limit saturation during 30..34+ ms, NOT a 0.367 mA violation above the physical limiter."
                ),
                "simulated_clamp_calibration_table": clamp_cal,
                "real_bom_tolerance_stack_0_to_60C": {
                    "R_shunt_ERJ_2BQFR33X": "+/-1.0% initial + +/-200 ppm/C * 35C (+/-0.70%) = +/-1.70% (0.32439..0.33561 ohm); PCB/solder parasitics physical NOT_RUN.",
                    "U13_U29_SGM8199A2": "+/-0.4% MAX gain error, +/-250 uV MAX Vos (+/-2.00% of 12.5mV full-scale shunt drop); V_CM=3.2V CMRR & full-temp PDF table BLOCKED.",
                    "U12_U26_REF3312AIDBZR": "TI SBOS392: 1.250V +/-0.15% initial + +/-30 ppm/C * 35C (+/-0.105%) = +/-0.255% (1.2468..1.2532 V).",
                    "U14_U30_TLV9041IDCKR": "TI SBOS836: +/-2.25 mV (25C) / +/-3.5 mV (-40..125C) MAX Vos (+/-0.28% of 1.250 V).",
                    "worst_case_low_i_shunt_2br_mA": clamp_cal["WC_LOW_LIM_60C_NOM_ESR"]["simulated_i_shunt_clamp_2br_mA"],
                    "worst_case_low_shift_vs_nom_pct": round((clamp_cal["WC_LOW_LIM_60C_NOM_ESR"]["simulated_i_shunt_clamp_2br_mA"] - clamp_cal["NOM_27C"]["simulated_i_shunt_clamp_2br_mA"]) / clamp_cal["NOM_27C"]["simulated_i_shunt_clamp_2br_mA"] * 100.0, 2),
                    "worst_case_high_i_shunt_2br_mA": clamp_cal["WC_HIGH_LIM_60C_NOM_ESR"]["simulated_i_shunt_clamp_2br_mA"],
                    "worst_case_high_shift_vs_nom_pct": round((clamp_cal["WC_HIGH_LIM_60C_NOM_ESR"]["simulated_i_shunt_clamp_2br_mA"] - clamp_cal["NOM_27C"]["simulated_i_shunt_clamp_2br_mA"]) / clamp_cal["NOM_27C"]["simulated_i_shunt_clamp_2br_mA"] * 100.0, 2),
                },
            },
            "sustained_vs_transient_window_rules": {
                "transient_window_30_to_40ms": "Pre-event load (250mW 3V3 + 35mW 1V8) exceeds dual-small 72.3..75.8mA hardware limit until shed completes. Brief hardware current limiting is physically unavoidable during the shed ramp; safety requires V_3V3_min >= 3.000 V (hard ESP32-S3 floor) and preferably >= 3.050 V (above U19 UVLO reference), monotonic recovery without latch, and cell SOA compliance (physical NOT_RUN).",
                "sustained_window_40_to_50ms_and_530_to_550ms": "Must exit current-limit saturation and maintain >= 5.0% steady-state shunt headroom below THAT CORNER'S real worst-case low limit (72.31 mA at WC_LOW_LIM_60C, NOT nominal 75.76 mA!) and V_3V3_ss >= 3.050 V.",
            },
        },
        "part_a_verbatim_f08_f09_reproduction_and_decomposition": {
            "verbatim_reproductions": part_a,
            "shunt_vs_batt_decomposition": decomp,
        },
        "part_b_timestep_convergence_and_pvt_stress_on_a190_b170": {
            "timestep_convergence_20us_vs_5us_vs_2us": part_b_conv,
            "pvt_tolerance_aged_esr_stress_s0_4ms": part_b_pvt,
        },
        "part_c_derating_and_shed_control_boundary_sweep": {
            "shed_profiles_defined": SHED_PROFILES,
            "corners_defined": CORNERS,
            "results": part_c_sweep,
        },
        "part_d_520ms_energy_ledger_and_retained_regressions": {
            "energy_ledger_520ms_5us_gzipped": part_d_energy,
            "retained_system_regressions": part_d_retained,
            "inherited_r1u_verified_regressions_unchanged_topology": {
                "note": "Topology of C2/C3/C1 branches is UNCHANGED from pinned R1-U c556216f (Blob cdb7f49d); A100/B80 520ms, TB6 24/50 mV/us, and quiescent power are directly inherited AND re-cross-checked in V1.",
                "a100_c12_u1_f01": {"v3v3_min_V": 3.108040, "v3v3_ss_V": 3.108040, "residual_uJ": 0.078358, "source": "ic01_r1u_closure/U1_POWER_CANDIDATE_NECESSARY_GATES.json"},
                "b80_c12_u1_f02": {"v3v3_min_V": 3.110562, "v3v3_ss_V": 3.110562, "residual_uJ": 0.066592, "source": "ic01_r1u_closure/U1_POWER_CANDIDATE_NECESSARY_GATES.json"},
                "b80_c3_u1_f03": {"v3v3_min_V": 3.110620, "v3v3_ss_V": 3.110620, "residual_uJ": 0.066252, "source": "ic01_r1u_closure/U1_POWER_CANDIDATE_NECESSARY_GATES.json"},
                "quiescent_c2_u1_e01": {"four_act_mW": 2.5923, "one_act_3blk_mW": 2.9360},
                "quiescent_c3_u1_e02": {"four_act_mW": 2.5923, "one_act_3blk_mW": 2.7394},
                "tb6_c2_worst_600ns_u1_c07": {"worst_branch": "LR", "abs_rev_mA": 7.312966, "gate_lt_10mA": True},
                "tb6_c3_worst_600ns_u1_c09": {"worst_branch": "LR", "abs_rev_mA": 7.465847, "gate_lt_10mA": True},
            },
        },
        "command_logs": cmd_logs,
    }

    # Build concise boundary summary purely from measured dicts above
    def summarize_band(route_code: str, skey: str, ckey: str):
        pts = [
            (v["p_eff_mW"], v)
            for v in part_c_sweep.values()
            if v["candidate"] == "C2_PRIMARY_OD" and v["route"] == route_code and v["shed_profile"] == skey and v["corner"] == ckey
        ]
        # Also include part_b_pvt / decomp for S0 170/190
        if skey == "S0_LEGACY_4P0MS":
            if ckey == "NOM_27C":
                k_extra = "v0_a07_a190_shunt_vs_batt_decomp" if route_code == "A" else "v0_a08_b170_shunt_vs_batt_decomp"
                pts.append((190.0 if route_code == "A" else 170.0, decomp[k_extra]))
            elif ckey == "WC_LOW_LIM_60C_ESR130":
                k_extra = "v0_b07_a190_wc_low_60c_esr130" if route_code == "A" else "v0_b10_b170_wc_low_60c_esr130"
                pts.append((190.0 if route_code == "A" else 170.0, part_b_pvt[k_extra]))
        pts.sort(key=lambda x: x[0])
        pass_3p05 = [p for p, v in pts if v["gates"]["v3_min_ge_3p05V_uvlo_ref"] and v["gates"]["shunt_ss_headroom_ge_5pct"]]
        pass_3p00 = [p for p, v in pts if v["gates"]["v3_min_ge_3p00V_esp32_floor"] and v["gates"]["shunt_ss_headroom_ge_5pct"]]
        fails_3p00 = [{"p_eff_mW": p, "v3_min_V": v["v3_min_V"], "m_sh_ss_pct": v["shunt_current_domain_mA"]["headroom_ss_pct"]} for p, v in pts if not (v["gates"]["v3_min_ge_3p00V_esp32_floor"] and v["gates"]["shunt_ss_headroom_ge_5pct"])]
        return {
            "tested_powers_mW": [p for p, _ in pts],
            "max_pass_v3_ge_3p05V_and_5pct_mW": max(pass_3p05) if pass_3p05 else None,
            "max_pass_v3_ge_3p00V_and_5pct_mW": max(pass_3p00) if pass_3p00 else None,
            "counterexamples_failing_3p00V_or_5pct": fails_3p00,
        }

    rb_s0_nom = summarize_band("B", "S0_LEGACY_4P0MS", "NOM_27C")
    rb_s0_wc = summarize_band("B", "S0_LEGACY_4P0MS", "WC_LOW_LIM_60C_ESR130")
    rb_s1_wc = summarize_band("B", "S1_FAST_FW_2P0MS", "WC_LOW_LIM_60C_ESR130")
    ra_s0_wc = summarize_band("A", "S0_LEGACY_4P0MS", "WC_LOW_LIM_60C_ESR130")
    ra_s1_wc = summarize_band("A", "S1_FAST_FW_2P0MS", "WC_LOW_LIM_60C_ESR130")
    report["safe_derating_boundary_synthesis"] = {
        "B170_verdict_under_legacy_S0_4ms_NOM": decomp["v0_a08_b170_shunt_vs_batt_decomp"]["verdict"],
        "B170_verdict_under_legacy_S0_4ms_WC60C_ESR130": part_b_pvt["v0_b10_b170_wc_low_60c_esr130"]["verdict"],
        "A190_verdict_under_legacy_S0_4ms_NOM": decomp["v0_a07_a190_shunt_vs_batt_decomp"]["verdict"],
        "A190_verdict_under_legacy_S0_4ms_WC60C_ESR130": part_b_pvt["v0_b07_a190_wc_low_60c_esr130"]["verdict"],
        "route_b_dual_small_boundaries_c2": {
            "S0_4ms_NOM_27C": rb_s0_nom,
            "S0_4ms_WC60C_ESR130": rb_s0_wc,
            "S1_2ms_NOM_27C": summarize_band("B", "S1_FAST_FW_2P0MS", "NOM_27C"),
            "S1_2ms_WC60C_ESR130": rb_s1_wc,
            "S2_1ms_WC60C_ESR130": summarize_band("B", "S2_ULTRAFAST_1P0MS", "WC_LOW_LIM_60C_ESR130"),
        },
        "route_a_dual_small_boundaries_c2": {
            "S0_4ms_NOM_27C": summarize_band("A", "S0_LEGACY_4P0MS", "NOM_27C"),
            "S0_4ms_WC60C_ESR130": ra_s0_wc,
            "S1_2ms_NOM_27C": summarize_band("A", "S1_FAST_FW_2P0MS", "NOM_27C"),
            "S1_2ms_WC60C_ESR130": ra_s1_wc,
            "S2_1ms_WC60C_ESR130": summarize_band("A", "S2_ULTRAFAST_1P0MS", "WC_LOW_LIM_60C_ESR130"),
        },
        "physical_and_approval_caveat": (
            f"S1 (2.0 ms) and S2 (1.0 ms) fast-shed profiles require 02_FW ESP32-S3 GPIO35 ISR/ramp latency "
            f"or hardware-assisted RF/load shedding NOT yet verified on physical hardware (NOT_RUN). "
            f"Measured S0 (4.0 ms) Route B max passing >=3.00V/5% = {rb_s0_nom['max_pass_v3_ge_3p00V_and_5pct_mW']} mW (NOM) / "
            f"{rb_s0_wc['max_pass_v3_ge_3p00V_and_5pct_mW']} mW (WC60C+ESR130); "
            f"S1 (2.0 ms) WC60C+ESR130 max passing >=3.05V/5% = Route B {rb_s1_wc['max_pass_v3_ge_3p05V_and_5pct_mW']} mW / "
            f"Route A {ra_s1_wc['max_pass_v3_ge_3p05V_and_5pct_mW']} mW (and >=3.00V/5%: Route B {rb_s1_wc['max_pass_v3_ge_3p00V_and_5pct_mW']} mW / "
            f"Route A {ra_s1_wc['max_pass_v3_ge_3p00V_and_5pct_mW']} mW). D08-B remains UNAPPROVED / UNFROZEN."
        ),
    }

    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[V0] SUCCESS: {OUT_JSON} written ({len(cmd_logs)} native ngspice-42 runs, all rc=0).")


if __name__ == "__main__":
    main()
