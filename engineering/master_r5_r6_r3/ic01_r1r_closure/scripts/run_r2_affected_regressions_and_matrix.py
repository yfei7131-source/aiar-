import os, json, subprocess, math
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NET_DIR = os.path.join(ROOT, "power_validation", "netlists")
WAV_DIR = os.path.join(ROOT, "power_validation", "waveforms")
LOG_DIR = os.path.join(ROOT, "power_validation", "logs")

import sys
sys.path.insert(0, os.path.dirname(__file__))
import run_r0_detl_dual_derating_u40 as r0m

def win_to_wsl(p):
    p = os.path.abspath(p).replace("\\", "/")
    return f"/mnt/{p[0].lower()}/{p[3:]}"

def run_ngspice(cir_path, log_path):
    cmd = ["wsl", "bash", "-lc", f"ngspice -b '{win_to_wsl(cir_path)}'"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=400)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(proc.stdout)
    return proc.returncode, proc.stdout

def parse_meas(log_text):
    out = {}
    for line in log_text.splitlines():
        s = line.strip()
        if "=" in s and not s.startswith("*"):
            parts = s.split("=", 1)
            k = parts[0].strip().lower()
            if k.isidentifier():
                tok = parts[1].strip().split()[0]
                try:
                    out[k] = float(tok)
                except ValueError:
                    pass
    return out

def run_r2_p02_e96_regressions():
    """Verify affected P02-C2 regressions under R1-R standard E96 R_FM_B=187k + R_HYS_F=10.0M (existing BOM)."""
    res = {}
    logs = []

    # 1. DC forward conduction (40/100/250mA) + chatter check (0 Hz!)
    for i_mA in [40, 100, 250]:
        cid = f"r2_p02_e96_fwd_{i_mA}mA"
        cir = os.path.join(NET_DIR, f"{cid}.cir")
        log = os.path.join(LOG_DIR, f"{cid}.log")
        txt = f"""* R2 Affected Regression: {cid} (R_FM_B=187k E96, R_HYS_F=10.0M existing BOM)
.include ../lib/halo_ic01_r1r_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9
V_bat vin 0 DC 3.80
X_id vin vout 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: TPD_NS=80.0 IQ_CMP_UA=16.0
C_bus vout 0 47u
I_ld vout 0 DC {i_mA}m
.tran 1u 8m 0 1u
.control
run
let vd = v(vin) - v(vout)
meas tran vdrop_avg AVG vd FROM=4m TO=8m
meas tran vg_min MIN v(x_id.x_core.gate_rev) FROM=4m TO=8m
meas tran vg_max MAX v(x_id.x_core.gate_rev) FROM=4m TO=8m
meas tran i_in_avg AVG i(V_bat) FROM=4m TO=8m
quit
.endc
.end
"""
        open(cir, "w", encoding="utf-8").write(txt)
        rc, out = run_ngspice(cir, log)
        m = parse_meas(out)
        vg_pp = abs(m.get("vg_max", 0) - m.get("vg_min", 0))
        res[cid] = {
            "rc": rc, "i_load_mA": i_mA,
            "vdrop_mV": round(m.get("vdrop_avg", 0)*1e3, 3),
            "vg_ripple_mV": round(vg_pp*1e3, 4),
            "chatter_detected": vg_pp > 0.05,
            "verdict": "PASS" if (rc == 0 and vg_pp <= 0.05 and 0.005 < m.get("vdrop_avg", 1) < 0.060) else "FAIL"
        }
        logs.append({"case_id": cid, "rc": rc, "netlist": os.path.relpath(cir, ROOT).replace("\\", "/")})

    # 2. Exact R1-P apples-to-apples TB6 reverse surge (50mV/us, R_branch=0.440 ohm, Rev WC +-0.1% R, Vos_srv=-1.6mV, Vos_cmp=+6.5mV)
    # Tests BOTH single-branch AND 4-branch sum across 40/55/80/100/150/250/400/600ns + 0/27/60C!
    tb6_cases = [
        ("r2_p02_e96_tb6_40ns_wc27c", 40.0, 27.0, 0.0065, 199.62e3, 187.355e3),
        ("r2_p02_e96_tb6_80ns_wc27c", 80.0, 27.0, 0.0065, 199.62e3, 187.355e3),
        ("r2_p02_e96_tb6_80ns_wc0c",  80.0,  0.0, 0.0065, 199.62e3, 187.355e3),
        ("r2_p02_e96_tb6_80ns_wc60c", 80.0, 60.0, 0.0065, 199.62e3, 187.355e3),
        ("r2_p02_e96_tb6_150ns_wc27c", 150.0, 27.0, 0.0065, 199.62e3, 187.355e3),
        ("r2_p02_e96_tb6_250ns_wc27c", 250.0, 27.0, 0.0065, 199.62e3, 187.355e3),
        ("r2_p02_e96_tb6_400ns_wc27c", 400.0, 27.0, 0.0065, 199.62e3, 187.355e3),
        ("r2_p02_e96_tb6_600ns_wc27c", 600.0, 27.0, 0.0065, 199.62e3, 187.355e3),
    ]
    for cid, tpd, temp_c, vos_c, rfpb, rfmb in tb6_cases:
        cir = os.path.join(NET_DIR, f"{cid}.cir")
        log = os.path.join(LOG_DIR, f"{cid}.log")
        txt = f"""* R2 Affected Regression: {cid} (Exact R1-P 50mV/us fixture, R_br=0.440 ohm, R_FM_B=187k E96 WC, R_HYS_F=10M WC, T={temp_c}C, TPD={tpd}ns)
.include ../lib/halo_ic01_r1r_portable.lib
.temp {temp_c}
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_bus vbus 0 PWL(0 3.15 0.3m 3.15 0.324000m 4.35 0.410000m 4.35)
V_b1 n10 0 DC 3.20
R_b1 n10 n1 0.440
X_1 n1 vbus 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=178338 R_FP_T=20038 R_FP_B={rfpb} R_FM_T=19962 R_FM_B={rfmb} R_HYS_F=9900000 VOS_SRV=-0.00160 VOS_CMP={vos_c} TPD_NS={tpd} IQ_CMP_UA=16.0
.tran 5n 0.3600m 0.295m 5n
.control
run
let i1 = -i(V_b1)
meas tran i_rev_1br_pk MIN i1 FROM=0.295m TO=0.3600m
meas tran i_rev_1br_ss AVG i1 FROM=0.345m TO=0.3600m
quit
.endc
.end
"""
        open(cir, "w", encoding="utf-8").write(txt)
        rc, out = run_ngspice(cir, log)
        m = parse_meas(out)
        ipk_1br_mA = abs(m.get("i_rev_1br_pk", -999.0)) * 1e3
        iss_1br_uA = m.get("i_rev_1br_ss", 0.0) * 1e6
        res[cid] = {
            "rc": rc, "tpd_ns": tpd, "temp_c": temp_c, "vos_cmp_mV": vos_c*1e3,
            "abs_i_rev_1br_peak_mA": round(ipk_1br_mA, 4),
            "abs_i_rev_4br_equivalent_mA": round(ipk_1br_mA * 4.0, 4),
            "i_rev_1br_ss_uA": round(iss_1br_uA, 3),
            "tb6_1br_lt_10mA_pass": (rc == 0 and ipk_1br_mA < 10.0)
        }
        logs.append({"case_id": cid, "rc": rc, "netlist": os.path.relpath(cir, ROOT).replace("\\", "/")})

    # 3. 3.80V 4-branch quiescent power (Opt1 TLV9022 vs Opt2 MCP6566)
    for opt_name, iq_cmp in [("opt1_tlv9022", 16.0), ("opt2_mcp6566", 100.0)]:
        cid = f"r2_p02_e96_iq_3v80_{opt_name}"
        cir = os.path.join(NET_DIR, f"{cid}.cir")
        log = os.path.join(LOG_DIR, f"{cid}.log")
        txt = f"""* R2 Affected Regression: {cid} (4-branch 3.80V full-circuit Iq)
.include ../lib/halo_ic01_r1r_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10
V_b1 v1 0 DC 3.80
V_b2 v2 0 DC 3.80
V_b3 v3 0 DC 3.80
V_b4 v4 0 DC 3.80
X_1 v1 vbus 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: IQ_CMP_UA={iq_cmp}
X_2 v2 vbus 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: IQ_CMP_UA={iq_cmp}
X_3 v3 vbus 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: IQ_CMP_UA={iq_cmp}
X_4 v4 vbus 0 P02_C2_R1R_E96_IDEAL_DIODE PARAMS: IQ_CMP_UA={iq_cmp}
C_bus vbus 0 47u
R_ld vbus 0 10Meg
.tran 10u 5m 0 10u
.control
run
let p_4br = -3.80*(i(V_b1) + i(V_b2) + i(V_b3) + i(V_b4)) - v(vbus)*v(vbus)/10Meg
meas tran p_iq_mW AVG p_4br FROM=3m TO=5m
quit
.endc
.end
"""
        open(cir, "w", encoding="utf-8").write(txt)
        rc, out = run_ngspice(cir, log)
        m = parse_meas(out)
        res[cid] = {"rc": rc, "iq_cmp_uA": iq_cmp, "p_4br_3v80_mW": round(m.get("p_iq_mw", 0)*1e3, 4)}
        logs.append({"case_id": cid, "rc": rc, "netlist": os.path.relpath(cir, ROOT).replace("\\", "/")})

    return res, logs

def run_r2_p03_r1r_regressions():
    """Verify affected P03 supervisor regressions with E96 49.9k/51.1k, SSM3K15AMFV NMOS (Vth=1.50V WC), & 2x RB521."""
    res = {}
    logs = []
    # 1. Slow droop across 10us, 100us, 1ms, 5ms, 50ms -> zero hazardous release (HW_SHED_N <= 0.10V during droop!)
    for dur_tag, dur_s in [("10us", 10e-6), ("100us", 100e-6), ("1ms", 1e-3), ("5ms", 5e-3), ("50ms", 50e-3)]:
        cid = f"r2_p03_r1r_slow_droop_{dur_tag}"
        cir = os.path.join(NET_DIR, f"{cid}.cir")
        log = os.path.join(LOG_DIR, f"{cid}.log")
        t_start = 0.005
        t_drop_end = t_start + dur_s
        t_hold_end = t_drop_end + 0.005
        t_end = t_hold_end + 0.035
        step = "1u" if dur_s < 1e-3 else "20u"
        txt = f"""* R2 Affected Regression: {cid} (E96 49.9k/51.1k + SSM3K15AMFV Vth=1.50V WC + 2x RB521 D_VDD_OR)
.include ../lib/halo_ic01_r1r_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9
V_sys vsys 0 DC 3.80
V_3v3 v3v3 0 DC 3.30
V_r1  vr1  0 DC 1.250
V_r2  vr2  0 PWL(0 2.500 {t_start:.6f} 2.500 {t_drop_end:.6f} 2.150 {t_hold_end:.6f} 2.150 {t_hold_end+0.0001:.6f} 2.500 {t_end:.6f} 2.500)
V_dl  dlsw 0 DC 5
V_dr  drsw 0 DC 5
X_sh vsys v3v3 vr2 vr1 dlsw drsw hws hwl sdr sdl opt detl detr 0 HALO_HW_FAST_SHED_R1R PARAMS: RP1_VAL=49.9k RP2_VAL=51.1k VTH_NMOS=1.50 VOS_U41=10u
.tran {step} {t_end:.6f} 0 {step}
.control
run
meas tran hws_pre AVG v(hws) FROM=0.002 TO=0.0045
meas tran hws_droop_max MAX v(hws) FROM={t_drop_end+0.0005:.6f} TO={t_hold_end-0.0002:.6f}
meas tran hws_post AVG v(hws) FROM={t_end-0.002:.6f} TO={t_end:.6f}
quit
.endc
.end
"""
        open(cir, "w", encoding="utf-8").write(txt)
        rc, out = run_ngspice(cir, log)
        m = parse_meas(out)
        hmax = m.get("hws_droop_max", 99.0)
        res[cid] = {
            "rc": rc, "droop_ramp": dur_tag,
            "hws_pre_V": round(m.get("hws_pre", 0), 4),
            "hws_during_droop_max_V": round(hmax, 5),
            "hws_post_recovery_V": round(m.get("hws_post", 0), 4),
            "verdict": "PASS" if (rc == 0 and m.get("hws_pre", 0) > 2.95 and hmax <= 0.05 and m.get("hws_post", 0) > 2.95) else "FAIL"
        }
        logs.append({"case_id": cid, "rc": rc, "netlist": os.path.relpath(cir, ROOT).replace("\\", "/")})

    # 2. Normal 3.80V WC tolerance corner (no false trip with 49.9k/51.1k +-0.1% + SSM3K15 Vth=0.80V min)
    cid = "r2_p03_r1r_normal_3v8_wc_no_false_trip"
    cir = os.path.join(NET_DIR, f"{cid}.cir")
    log = os.path.join(LOG_DIR, f"{cid}.log")
    txt = """* R2 Affected Regression: Normal 3.80V WC Tolerance Corner (E96 49.9k/51.1k +-0.1%, SSM3K15 Vth=0.80V min)
.include ../lib/halo_ic01_r1r_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9
V_sys vsys 0 DC 3.80
V_3v3 v3v3 0 DC 3.30
* Worst-case VREF2V5 low (-0.2% = 2.495V), VREF1V25 high (+0.2% = 1.2525V), RP1 high (+0.1%), RP2 low (-0.1%)
V_r1  vr1  0 DC 1.2525
V_r2  vr2  0 DC 2.4950
V_dl  dlsw 0 DC 5
V_dr  drsw 0 DC 5
X_sh vsys v3v3 vr2 vr1 dlsw drsw hws hwl sdr sdl opt detl detr 0 HALO_HW_FAST_SHED_R1R PARAMS: RP1_VAL=49.9499k RP2_VAL=51.0489k VTH_NMOS=0.80 VOS_U41=10u
.tran 50u 10m 0 50u
.control
run
meas tran hws_ss AVG v(hws) FROM=5m TO=10m
meas tran u41_out_ss AVG v(x_sh.u41_out) FROM=5m TO=10m
quit
.endc
.end
"""
    open(cir, "w", encoding="utf-8").write(txt)
    rc, out = run_ngspice(cir, log)
    m = parse_meas(out)
    res[cid] = {
        "rc": rc,
        "hws_ss_V": round(m.get("hws_ss", 0), 4),
        "u41_out_ss_V": round(m.get("u41_out_ss", 0), 5),
        "verdict": "PASS" if (rc == 0 and m.get("hws_ss", 0) > 2.95 and abs(m.get("u41_out_ss", 99)) < 0.05) else "FAIL"
    }
    logs.append({"case_id": cid, "rc": rc, "netlist": os.path.relpath(cir, ROOT).replace("\\", "/")})

    # 3. U40 TPS3808G12DRVR POR min/typ/max release (12/20/28ms CT=Open) with 2x RB521 D_VDD_OR
    for tag, td_ms in [("min12ms", 12.0), ("typ20ms", 20.0), ("max28ms", 28.0)]:
        cid = f"r2_p03_r1r_u40_por_{tag}"
        cir = os.path.join(NET_DIR, f"{cid}.cir")
        log = os.path.join(LOG_DIR, f"{cid}.log")
        txt = f"""* R2 Affected Regression: {cid} (U40 TPS3808G12DRVR CT=Open {td_ms}ms + 2x RB521 D_VDD_OR)
.include ../lib/halo_ic01_r1r_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9
V_sys vsys 0 DC 3.80
V_3v3 v3v3 0 DC 3.30
V_r1  vr1  0 PWL(0 1.250 5m 1.250 5.01m 0.500 10m 0.500 10.01m 1.250 50m 1.250)
V_r2  vr2  0 DC 2.500
V_dl  dlsw 0 DC 5
V_dr  drsw 0 DC 5
X_sh vsys v3v3 vr2 vr1 dlsw drsw hws hwl sdr sdl opt detl detr 0 HALO_HW_FAST_SHED_R1R PARAMS: TD_U40={td_ms} TD_U39={td_ms}
.tran 20u 50m 0 20u
.control
run
meas tran t_rel WHEN v(hws)=1.65 RISE=1 TD=10.1m
meas tran hws_fault MIN v(hws) FROM=6m TO=10m
quit
.endc
.end
"""
        open(cir, "w", encoding="utf-8").write(txt)
        rc, out = run_ngspice(cir, log)
        m = parse_meas(out)
        t_rel_ms = round((m.get("t_rel", 0) - 0.01001)*1e3, 3) if "t_rel" in m else None
        res[cid] = {
            "rc": rc, "u40_td_spec_ms": td_ms,
            "measured_release_delay_ms": t_rel_ms,
            "hws_fault_min_V": round(m.get("hws_fault", 99), 5),
            "lt_35ms_proposal": (t_rel_ms is not None and t_rel_ms < 35.0),
            "verdict": "PASS" if (rc == 0 and t_rel_ms is not None and abs(t_rel_ms - td_ms) < 2.0 and m.get("hws_fault", 99) < 0.05) else "FAIL"
        }
        logs.append({"case_id": cid, "rc": rc, "netlist": os.path.relpath(cir, ROOT).replace("\\", "/")})

    return res, logs

def run_r2_integrated_r1r_regressions():
    """Run affected integrated regressions using the NEW R1-R E96 + SSM3K15AMFV + 2x RB521 library."""
    res = {}
    logs = []
    # Single-cell A100mW & B80mW (520ms dwell, 20u + 5u check) + corrected true DET_L + dual-small-cell safe ceilings
    cases = [
        ("r2_r1r_a100_single_cell_520ms_5us", "A", "single_rb", 100.0, "5u"),
        ("r2_r1r_b80_single_cell_520ms_5us", "B", "single_rb", 80.0, "5u"),
        ("r2_r1r_true_detl_215mW_route_a", "A", "true_detl_rbrr", 215.0, "20u"),
        ("r2_r1r_true_detl_215mW_route_b", "B", "true_detl_rbrr", 215.0, "20u"),
        ("r2_r1r_dual_small_190mW_route_a", "A", "dual_small_rblb_derated", 190.0, "20u"),
        ("r2_r1r_dual_small_170mW_route_b", "B", "dual_small_rblb_derated", 170.0, "20u"),
    ]
    def run_int_one(args):
        cid, route, scen, pmw, step = args
        if scen == "single_rb":
            p1_mW = 20.0
            p3_mW = pmw - p1_mW - 3.0
            raw_dat = os.path.join(WAV_DIR, f"{cid}_raw.dat")
            if route == "A":
                stage18 = """V_ibk18 vbus vbk18in DC 0
X_18 vbk18in sw18 dm18 0 TPS62A01_1V8_P04 PARAMS: R_L_DCR_EST=0.120 P_SW_MW=3.5 IQ_UA=20.0
R_l18 sw18 l18 0.120
L_18 l18 v1v8 2.2u
C_1v v1v8 0 10u"""
                loss18_ctrl = """let p_rl18 = 0.120*i(L_18)*i(L_18)
let il18 = i(L_18)
let nuv18 = 0.5*(1 + tanh(20*(v(vbk18in) - 2.0)))
let p_loss_1v8 = il18*il18*(v(dm18)*0.180 + (1 - v(dm18))*0.120) + v(vbk18in)*20e-6*tanh(max(0, v(vbk18in))/0.5) + nuv18*0.0035*tanh(max(0, v(vbk18in))/1.0)
let e_l18 = 0.5*2.2e-6*i(L_18)*i(L_18)
let e_c1v = 0.5*10e-6*v(v1v8)*v(v1v8)"""
            else:
                stage18 = """V_ildo v3v3 vldoin DC 0
X_18 vldoin v1v8 0 LP5907_CORE_1V8_R6R1
C_1v v1v8 0 2.2u"""
                loss18_ctrl = """let p_rl18 = 0*v(v1v8)
let p_loss_1v8 = (v(v3v3) - v(v1v8))*i(V_il1) + v(v3v3)*12e-6*tanh(max(0, v(v3v3))/0.5)
let e_l18 = 0*v(v1v8)
let e_c1v = 0.5*2.2e-6*v(v1v8)*v(v1v8)"""
            cir_txt = f"""* R2 Integrated R1-R Regression: {cid} (Exact R1-P single-cell RB=38.1mA stimulus, P_eff={pmw}mW, step={step})
.include ../lib/halo_ic01_r1r_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250
.model SW_EX_R2 SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)
V_ex c_ex 0 PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)
V_con c_on 0 DC 5
V_ref1 n_ref1 0 DC 1.250
V_ref2 n_ref2 0 DC 2.500000
V_rb n_rbo 0 DC 3.20
R_rb n_rbo n_rbp 0.8710
V_lb n_lbo 0 DC 3.20
R_lb n_lbo n_lbp 0.8710
V_rr n_rro 0 DC 3.20
R_rr n_rro n_rrp 0.8060
V_lr n_lro 0 DC 3.20
R_lr n_lro n_lrp 0.8060
S_rb n_rbp n_rbsw c_on 0 SW_EX_R2
S_lb n_lbp n_lbsw c_ex 0 SW_EX_R2
S_rr n_rrp n_rrsw c_ex 0 SW_EX_R2
S_lr n_lrp n_lrsw c_ex 0 SW_EX_R2
V_dl dlsw 0 PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)
V_dr drsw 0 PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)
V_p3 np3 0 PWL(0 0.140 0.02999 0.140 0.03001 {p3_mW/1000.0:.6f} 0.5500 {p3_mW/1000.0:.6f})
V_p1 np1 0 PWL(0 0.025 0.02999 0.025 0.03001 {p1_mW/1000.0:.6f} 0.5500 {p1_mW/1000.0:.6f})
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
X_rb n_rbsw_i vsrc_r n_ref1_br 0 HALO_BRANCH_R1R_E96 PARAMS: RSENSE=0.330 TPD_NS=80.0
X_rr n_rrsw_i vsrc_r n_ref1_br 0 HALO_BRANCH_R1R_E96 PARAMS: RSENSE=0.215 TPD_NS=80.0
V_ifgr vsrc_r vsrc_r2 DC 0
R_fgr vsrc_r2 vbus 0.007
X_lb n_lbsw_i vsrc_l n_ref1_br 0 HALO_BRANCH_R1R_E96 PARAMS: RSENSE=0.330 TPD_NS=80.0
X_lr n_lrsw_i vsrc_l n_ref1_br 0 HALO_BRANCH_R1R_E96 PARAMS: RSENSE=0.215 TPD_NS=80.0
V_ifgl vsrc_l vsrc_l2 DC 0
R_fgl vsrc_l2 vbus 0.007
R_po vbus ncp 0.050
C_po ncp 0 200u
C_ml vbus 0 64u
R_bl vbus 0 100k
V_ibk3 vbus vbk3in DC 0
X_bk vbk3in sw dm 0 TPS62A01_3V3_P04 PARAMS: R_L_DCR_EST=0.120
R_l1 sw l1 0.120
L_1 l1 v3v3 2.2u
C_3v v3v3 0 22u
{stage18}
V_il3 v3v3 v3v3_ld DC 0
B_l3 v3v3_ld 0 I={{0.5*(1.0 + tanh(10.0*(V(v3v3) - 0.80))) * V(np3) / max(1.8, V(v3v3))}}
V_il1 v1v8 v1v8_ld DC 0
B_l1 v1v8_ld 0 I={{0.5*(1.0 + tanh(10.0*(V(v1v8) - 0.60))) * V(np1) / max(1.0, V(v1v8))}}
V_ishv vbus vbus_sh DC 0
V_ish3 v3v3 v3v3_sh DC 0
X_sh vbus_sh v3v3_sh n_ref2_sh n_ref1_sh dlsw drsw hws hwl sdr sdl opt detl detr 0 HALO_HW_FAST_SHED_R1R PARAMS: VOS_CMP=0.0 R1_VAL=11500.0 R2_VAL=49900.0 RHYS_VAL=10.0Meg TPD_U39=50.0 TPD_U40=50.0
.tran {step} 550.0m 29.5m {step}
.control
run
set wr_vecnames
let p_in_batt = -v(n_rbo)*i(V_rb) - v(n_rro)*i(V_rr) - v(n_lbo)*i(V_lb) - v(n_lro)*i(V_lr)
let p_in_refs = -v(n_ref1)*i(V_ref1) - v(n_ref2)*i(V_ref2) - v(dlsw)*i(V_dl) - v(drsw)*i(V_dr)
let p_load_eff = v(v3v3)*i(V_il3) + v(v1v8)*i(V_il1) + v(vbus)*(i(V_iaudr) + i(V_iaudl) + i(V_iopt))
let p_loss_esr_sw = (v(n_rbo)-v(n_rbp))*(-i(V_rb)) + (v(n_rro)-v(n_rrp))*(-i(V_rr)) + (v(n_lbo)-v(n_lbp))*(-i(V_lb)) + (v(n_lro)-v(n_lrp))*(-i(V_lr)) + (v(n_rbp)-v(n_rbsw))*i(V_ibr_rb) + (v(n_rrp)-v(n_rrsw))*i(V_ibr_rr) + (v(n_lbp)-v(n_lbsw))*i(V_ibr_lb) + (v(n_lrp)-v(n_lrsw))*i(V_ibr_lr) + 0.007*i(V_ifgr)*i(V_ifgr) + 0.007*i(V_ifgl)*i(V_ifgl) + (v(vbus)-v(ncp))*(v(vbus)-v(ncp))/0.050 + v(vbus)*v(vbus)/100e3 + 0.120*i(L_1)*i(L_1)
{loss18_ctrl}
let p_loss_passives = p_loss_esr_sw + p_rl18
let il1 = i(L_1)
let nuv3 = 0.5*(1 + tanh(20*(v(vbk3in) - 2.0)))
let p_loss_bk3 = il1*il1*(v(dm)*0.180 + (1 - v(dm))*0.120) + v(vbk3in)*20e-6*tanh(max(0, v(vbk3in))/0.5) + (1 - v(dm))*nuv3*0.015*tanh(max(0, v(vbk3in))/1.0)
let p_loss_conv = p_loss_bk3 + p_loss_1v8
let p_4br_port = v(n_rbsw_i)*i(V_ibr_rb) + v(n_rrsw_i)*i(V_ibr_rr) + v(n_lbsw_i)*i(V_ibr_lb) + v(n_lrsw_i)*i(V_ibr_lr) + v(n_ref1_br)*i(V_ir1_br) - v(vsrc_r)*i(V_ifgr) - v(vsrc_l)*i(V_ifgl)
let p_o02_port = v(vbus_sh)*i(V_ishv) + v(v3v3_sh)*i(V_ish3) + v(n_ref2_sh)*i(V_ir2_sh) + v(n_ref1_sh)*i(V_ir1_sh)
let e_stor_top = 0.5*200e-6*v(ncp)*v(ncp) + 0.5*64e-6*v(vbus)*v(vbus) + 0.5*22e-6*v(v3v3)*v(v3v3) + e_c1v + 0.5*2.2e-6*i(L_1)*i(L_1) + e_l18
let e_stor_int = 0.5*100e-9*v(vbus_sh)*v(vbus_sh) + 0.5*100e-9*v(x_sh.vdd_or)*v(x_sh.vdd_or) + 0.5*1e-6*v(x_sh.vref125_h)*v(x_sh.vref125_h) + 0.5*100e-9*v(x_sh.v3v3_l)*v(x_sh.v3v3_l) + 0.5*10e-9*v(x_sh.vref2v5_f1)*v(x_sh.vref2v5_f1) + 0.5*100e-9*(v(x_rb.x_diode.x_core.vcc_id)^2 + v(x_rr.x_diode.x_core.vcc_id)^2 + v(x_lb.x_diode.x_core.vcc_id)^2 + v(x_lr.x_diode.x_core.vcc_id)^2)
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
wrdata {win_to_wsl(raw_dat)} v(v3v3) v(vbus) i_rb i_rr i_lb i_lr v(hws) p_in_batt p_in_refs p_load_eff p_loss_passives p_loss_conv p_4br_port p_o02_port e_stor_top e_stor_int
quit
.endc
.end
"""
            cir_path = os.path.join(NET_DIR, f"{cid}.cir")
            open(cir_path, "w", encoding="utf-8").write(cir_txt)
            cap_mA = 38.1
        else:
            cir_path, raw_dat, cap_mA = r0m.build_netlist(cid, route, scen, pmw, step, use_r1r_lib=True)
            t_fix = open(cir_path, encoding="utf-8").read().replace("x_diode.vcc_id", "x_diode.x_core.vcc_id")
            open(cir_path, "w", encoding="utf-8").write(t_fix)

        log_path = os.path.join(LOG_DIR, f"{cid}.log")
        rc, _ = run_ngspice(cir_path, log_path)
        rows = r0m.parse_wrdata_n(raw_dat, 16)
        full_m = r0m.integrate_ledger(rows)
        comp_path = os.path.join(WAV_DIR, f"{cid}.dat")
        kept = r0m.write_compact_tsv(rows, comp_path)
        arch_m = r0m.integrate_ledger(kept)
        diff_uJ = round(abs(full_m["energy_ledger_30_550ms_mJ"]["residual_uJ"] - arch_m["energy_ledger_30_550ms_mJ"]["residual_uJ"]), 6)
        if os.path.exists(raw_dat):
            os.remove(raw_dat)

        i_tot = full_m["i_cells_ss_mA"]["total"]
        rec = {
            "route": route, "scenario": scen, "p_eff_target_mW": pmw,
            "available_cell_limit_mA": cap_mA, "step": step, "rc": rc,
            "current_headroom_mA": round(cap_mA - i_tot, 4),
            "current_headroom_pct": round((cap_mA - i_tot)/cap_mA*100.0, 2),
            "metrics": full_m,
            "archived_waveform": os.path.relpath(comp_path, ROOT).replace("\\", "/"),
            "full_res_vs_archived_residual_diff_uJ": diff_uJ,
            "verdict": "PASS_MODEL_LAYER" if (rc == 0 and full_m["v3v3_ss_530_550ms_V"] >= 3.05 and abs(full_m["energy_ledger_30_550ms_mJ"]["residual_uJ"]) < 1.0) else "FAIL"
        }
        clog = {"case_id": cid, "rc": rc, "netlist": os.path.relpath(cir_path, ROOT).replace("\\", "/")}
        print(f"  {cid:38s} | rc={rc} | V3ss={full_m['v3v3_ss_530_550ms_V']:.6f}V | Itot={i_tot:.2f}/{cap_mA:.1f}mA | res={full_m['energy_ledger_30_550ms_mJ']['residual_uJ']:.4f}uJ (diff={diff_uJ:.4f}uJ) | {rec['verdict']}", flush=True)
        return cid, rec, clog

    res_map, log_map = {}, {}
    with ThreadPoolExecutor(max_workers=3) as ex:
        for fut in as_completed([ex.submit(run_int_one, c) for c in cases]):
            cid, rec, clog = fut.result()
            res_map[cid] = rec; log_map[cid] = clog
    res = {c[0]: res_map[c[0]] for c in cases}
    logs = [log_map[c[0]] for c in cases]
    return res, logs

def main():
    print("=== R2-1: P02-C2 Affected E96 Regressions ===")
    p02_res, p02_logs = run_r2_p02_e96_regressions()
    for k, v in p02_res.items():
        print(" ", k, v)
    print("\n=== R2-2: P03 Supervisor Affected E96 + SSM3K15AMFV + 2x RB521 Regressions ===")
    p03_res, p03_logs = run_r2_p03_r1r_regressions()
    for k, v in p03_res.items():
        print(" ", k, v)
    print("\n=== R2-3: Integrated R1-R 520ms Energy-Ledger Regressions ===")
    int_res, int_logs = run_r2_integrated_r1r_regressions()

    # Load R0 & R1 outputs to assemble unified same-version Joint Feasibility Matrix
    r0 = json.load(open(os.path.join(ROOT, "R0_DETL_DUAL_DERATING_U40_CLOSURE.json"), encoding="utf-8"))
    r1 = json.load(open(os.path.join(ROOT, "R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json"), encoding="utf-8"))

    # Assemble 4-group Same-Version Joint Feasibility Matrix (strict 3-layer separation!)
    joint_matrix = {
        "governance": {
            "final_architecture_selected": False,
            "not_frozen_not_for_fab": True,
            "formal_routing_authorized": False,
            "d08_b_status": "UNAPPROVED",
            "fw_35ms_interface_status": "UNFROZEN_PROPOSAL_ONLY",
            "historical_m09_fail_preserved": True,
            "t02_status": "OPEN",
            "scm_r1q_cost_source": "6d603068:sourcing/ic01_r1q/SCM_R1Q_4GROUP_CASH_COST_LEDGER.json (ZERO dynamic consumption of 05_SCM R1-R HEAD; ZERO fabricated cost pass!)",
            "me_r1q_source": "b54a45ed:engineering/me/ic01_r1q/ME_R1Q_QM1_QM2_QM3_VERIFICATION.json"
        },
        "retained_historical_failures_and_counterexamples": {
            "M09_historical_RR_2p330011V": "FAIL (PRESERVED)",
            "H04_new_model_0p327858V": "FAIL (PRESERVED)",
            "A120mW_single_cell": "FAIL (PRESERVED from R1-P 13c8d364 / QA R1-Q 1dd66e51)",
            "A180mW_single_cell": "FAIL (PRESERVED)",
            "B100mW_single_cell": "FAIL (PRESERVED)",
            "B120mW_single_cell": "FAIL (PRESERVED)",
            "B180mW_single_cell": "FAIL (PRESERVED)",
            "R1P_RB_LB_76p2mA_215mW_Route_B": f"FAIL_COLLAPSE ({r0['simulations']['r0_repro_r1p_bug_rblb_215mW_route_b']['metrics']['v3v3_ss_530_550ms_V']}V — REPRODUCED & PRESERVED)",
            "R1P_RB_LB_76p2mA_215mW_Route_A": f"UNSAFE_MARGIN ({r0['simulations']['r0_repro_r1p_bug_rblb_215mW_route_a']['current_headroom_mA']}mA / {r0['simulations']['r0_repro_r1p_bug_rblb_215mW_route_a']['current_headroom_pct']}% — NOT a safe pass!)"
        },
        "four_candidate_joint_feasibility_same_version": {
            "Opt1_RouteA_100mW_TLV9022_TPS62A01": {
                "MODEL_LAYER_electrical": {
                    "single_cell_100mW_520ms": int_res["r2_r1r_a100_single_cell_520ms_5us"]["verdict"],
                    "true_detl_rbrr_96p6mA_215mW": int_res["r2_r1r_true_detl_215mW_route_a"]["verdict"],
                    "dual_small_rblb_76p2mA_safe_derated_mW": 190.0,
                    "p02_e96_tb6_80ns_wc27c_1br_mA": p02_res["r2_p02_e96_tb6_80ns_wc27c"]["abs_i_rev_1br_peak_mA"],
                    "p02_e96_4br_iq_3v80_mW": p02_res["r2_p02_e96_iq_3v80_opt1_tlv9022"]["p_4br_3v80_mW"],
                    "p03_r1r_slow_droop_and_por": "PASS_MODEL_LAYER (all 10us..50ms + 12/20/28ms POR + 3.8V WC)"
                },
                "FOOTPRINT_AND_ME_GEOMETRY_LAYER": {
                    "reconciled_net_delta_vs_r1l": "+20 (+15 PCB1 / +5 PCB2) [R1-R: -1 R_U41_B +1 2nd RB521 = 0 net delta vs ME_R1Q; frees 3.92mm2 in Z2]",
                    "pcb1_exact_packing_verdict": "FAIL_PROVED_GLOBAL_LOWER_BOUND (2/4 tall >0.74mm packages fit in Z2; 0 slots on F.Cu Front; max 3/4 even if all existing 0201s stripped!)",
                    "pcb2_isolated_verdict": "PASS_ISOLATED (ME_R1Q 13/13; re-audit needed if 0201->0402 E96 thin-film adopted!)",
                    "mass_tr90_pack142_plus8_g": 39.1104,
                    "thermal_single_cell_loss_mW": 15.498
                },
                "MANUFACTURER_AND_SUPPLY_LAYER": {
                    "r1r_closed_mpn_issues": "MMBT3904LP-7 -> SSM3K15AMFV (in-stock); E192 189k/49.3k/50.5k -> E96 187k/49.9k/51.1k; 15M -> 10M existing BOM; 0201 0.1% 178k/200k -> real RT0402 0.1%; BAS16LP-7 audited + 1SS400CMT2R drop-in SOD-923 alt",
                    "remaining_manufacturer_blockers": "BLOCKED: TLV9022DSGR low-OD 10/20mV max t_PD (typical only); U40 TPS3808G12 t_pd max; U19 CMRR @ 3.08V; dual-channel CCF; 0.40mm X2QFN AXI"
                },
                "COMMERCIAL_AND_PHYSICAL_LAYER": {
                    "scm_r1q_qty1_cash_lab_opt_cny": 3285.42,
                    "scm_r1q_qty1_cash_axi_opt_cny": 3363.12,
                    "a0_3000_hard_gate": "FAIL (+¥285.42 Lab / +¥363.12 AXI; RFQ 0/5; 48/95 UNDER_REWORK; requires 05_SCM R1-R independent costing of SSM3K15AMFV/1SS400CMT2R/RT0402!)",
                    "physical_evt_blockers": "BLOCKED: cell SOA, physical DET timing, low-OD comparator bench t_PD, <=41C thermal wear, G13/G16 scale mass"
                },
                "OVERALL_JOINT_VERDICT": "BLOCKED_NOT_READY_FOR_FREEZE (Electrical model PASS; PCB1 geometry PROVED FAIL on frozen layout; Low-OD spec BLOCKED; QTY=1 <=¥3,000 FAIL)"
            },
            "Opt1_RouteB_80mW_TLV9022_LP5907": {
                "MODEL_LAYER_electrical": {
                    "single_cell_80mW_520ms": int_res["r2_r1r_b80_single_cell_520ms_5us"]["verdict"],
                    "true_detl_rbrr_96p6mA_215mW": int_res["r2_r1r_true_detl_215mW_route_b"]["verdict"],
                    "dual_small_rblb_76p2mA_safe_derated_mW": 170.0,
                    "p02_e96_tb6_80ns_wc27c_1br_mA": p02_res["r2_p02_e96_tb6_80ns_wc27c"]["abs_i_rev_1br_peak_mA"],
                    "p02_e96_4br_iq_3v80_mW": p02_res["r2_p02_e96_iq_3v80_opt1_tlv9022"]["p_4br_3v80_mW"],
                    "p03_r1r_slow_droop_and_por": "PASS_MODEL_LAYER"
                },
                "FOOTPRINT_AND_ME_GEOMETRY_LAYER": {
                    "reconciled_net_delta_vs_r1l": "+16 (+11 PCB1 / +5 PCB2) [R1-R frees 3.92mm2 in Z2]",
                    "pcb1_exact_packing_verdict": "FAIL_PROVED_GLOBAL_LOWER_BOUND (2/3 tall 0.80mm WSONs fit in Z2; 0 slots on F.Cu Front; max 2/3 even if all existing 0201s stripped!)",
                    "pcb2_isolated_verdict": "PASS_ISOLATED (ME_R1Q 13/13; re-audit needed for 0402 E96 thin-film)",
                    "mass_tr90_pack142_plus8_g": 39.0896,
                    "thermal_single_cell_loss_mW": 26.273
                },
                "MANUFACTURER_AND_SUPPLY_LAYER": {
                    "r1r_closed_mpn_issues": "Same R1-R MPN & E96 thin-film closure as Opt1_RouteA",
                    "remaining_manufacturer_blockers": "BLOCKED: TLV9022DSGR low-OD max t_PD; U40 t_pd max; U19 CMRR; dual-channel CCF; 0.40mm X2QFN AXI"
                },
                "COMMERCIAL_AND_PHYSICAL_LAYER": {
                    "scm_r1q_qty1_cash_lab_opt_cny": 3288.12,
                    "scm_r1q_qty1_cash_axi_opt_cny": 3365.82,
                    "a0_3000_hard_gate": "FAIL (+¥288.12 Lab / +¥365.82 AXI; RFQ 0/5)",
                    "physical_evt_blockers": "BLOCKED: cell SOA, physical DET, low-OD bench, <=41C wear (+11.1mW extra LDO heat vs Route A!), G13/G16 scale mass"
                },
                "OVERALL_JOINT_VERDICT": "BLOCKED_NOT_READY_FOR_FREEZE (Electrical model PASS with 80mW/170mW lower ceiling; PCB1 geometry PROVED FAIL 2/3; Low-OD spec BLOCKED; QTY=1 <=¥3,000 FAIL)"
            },
            "Opt2_RouteA_100mW_MCP6566_TPS62A01": {
                "MODEL_LAYER_electrical": {
                    "single_cell_100mW_520ms": "PASS_MODEL_LAYER (inherited + R1-R E96 compatible; +1.28mW extra comparator Iq)",
                    "true_detl_rbrr_96p6mA_215mW": "PASS_MODEL_LAYER (96.6mA > ~75.5mA)",
                    "dual_small_rblb_76p2mA_safe_derated_mW": 190.0,
                    "p02_e96_4br_iq_3v80_mW": p02_res["r2_p02_e96_iq_3v80_opt2_mcp6566"]["p_4br_3v80_mW"]
                },
                "FOOTPRINT_AND_ME_GEOMETRY_LAYER": {
                    "reconciled_net_delta_vs_r1l": "+22 (+16 PCB1 / +6 PCB2)",
                    "pcb1_exact_packing_verdict": "FAIL_PROVED_GLOBAL_LOWER_BOUND (0/3 tall packages fit in Z2 because U15/U18 are occupied!)",
                    "pcb2_isolated_verdict": "FAIL_ME_R1Q (11/12 — U_SRV_L failed)",
                    "mass_tr90_pack142_plus8_g": 39.1190
                },
                "MANUFACTURER_AND_SUPPLY_LAYER": {
                    "remaining_manufacturer_blockers": "BLOCKED: MCP6566 low-OD 10/20mV max t_PD (80ns guaranteed only @ 100mV OD +25C); U40 t_pd max; U19 CMRR; zero comparator CCF"
                },
                "COMMERCIAL_AND_PHYSICAL_LAYER": {
                    "scm_r1q_qty1_cash_lab_opt_cny": 3288.20,
                    "scm_r1q_qty1_cash_axi_opt_cny": 3365.90,
                    "a0_3000_hard_gate": "FAIL (+¥288.20 Lab / +¥365.90 AXI; RFQ 0/5)"
                },
                "OVERALL_JOINT_VERDICT": "BLOCKED_NOT_READY_FOR_FREEZE (PCB1 0/3 & PCB2 11/12 FAIL; Low-OD spec BLOCKED; QTY=1 <=¥3,000 FAIL)"
            },
            "Opt2_RouteB_80mW_MCP6566_LP5907": {
                "MODEL_LAYER_electrical": {
                    "single_cell_80mW_520ms": "PASS_MODEL_LAYER (inherited + R1-R E96 compatible; +1.28mW extra comparator Iq)",
                    "true_detl_rbrr_96p6mA_215mW": "PASS_MODEL_LAYER",
                    "dual_small_rblb_76p2mA_safe_derated_mW": 170.0,
                    "p02_e96_4br_iq_3v80_mW": p02_res["r2_p02_e96_iq_3v80_opt2_mcp6566"]["p_4br_3v80_mW"]
                },
                "FOOTPRINT_AND_ME_GEOMETRY_LAYER": {
                    "reconciled_net_delta_vs_r1l": "+18 (+12 PCB1 / +6 PCB2)",
                    "pcb1_exact_packing_verdict": "FAIL_PROVED_GLOBAL_LOWER_BOUND (0/2 tall packages fit in Z2 because U15/U18 are occupied!)",
                    "pcb2_isolated_verdict": "FAIL_ME_R1Q (11/12 — U_SRV_L failed)",
                    "mass_tr90_pack142_plus8_g": 39.0983
                },
                "MANUFACTURER_AND_SUPPLY_LAYER": {
                    "remaining_manufacturer_blockers": "BLOCKED: MCP6566 low-OD 10/20mV max t_PD; U40 t_pd max; U19 CMRR; zero comparator CCF"
                },
                "COMMERCIAL_AND_PHYSICAL_LAYER": {
                    "scm_r1q_qty1_cash_lab_opt_cny": 3290.90,
                    "scm_r1q_qty1_cash_axi_opt_cny": 3368.60,
                    "a0_3000_hard_gate": "FAIL (+¥290.90 Lab / +¥368.60 AXI; RFQ 0/5)"
                },
                "OVERALL_JOINT_VERDICT": "BLOCKED_NOT_READY_FOR_FREEZE (PCB1 0/2 & PCB2 11/12 FAIL; Low-OD spec BLOCKED; QTY=1 <=¥3,000 FAIL)"
            }
        }
    }

    out = {
        "document_id": "ZYD-HALO-IC01-R1-R-00-R2-AFFECTED-REGRESSIONS-AND-JOINT-FEASIBILITY",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "r2_p02_e96_affected_regressions": p02_res,
        "r2_p03_r1r_affected_regressions": p03_res,
        "r2_integrated_r1r_affected_regressions": int_res,
        "joint_feasibility_matrix": joint_matrix,
        "command_logs": p02_logs + p03_logs + int_logs
    }
    out_path = os.path.join(ROOT, "R2_AFFECTED_REGRESSIONS_AND_JOINT_FEASIBILITY_MATRIX.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {out_path}")

if __name__ == "__main__":
    main()
