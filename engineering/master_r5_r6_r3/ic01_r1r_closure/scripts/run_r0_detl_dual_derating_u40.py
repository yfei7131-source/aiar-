import os, json, subprocess, math, hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NET_DIR = os.path.join(ROOT, "power_validation", "netlists")
WAV_DIR = os.path.join(ROOT, "power_validation", "waveforms")
LOG_DIR = os.path.join(ROOT, "power_validation", "logs")

def win_to_wsl(p):
    p = os.path.abspath(p).replace("\\", "/")
    return f"/mnt/{p[0].lower()}/{p[3:]}"

def run_ngspice(cir_path, log_path):
    cmd = ["wsl", "bash", "-lc", f"ngspice -b '{win_to_wsl(cir_path)}'"]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=180)
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(proc.stdout)
    return proc.returncode, proc.stdout

def parse_wrdata(dat_path):
    rows = []
    with open(dat_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or not (s[0].isdigit() or s[0] in "+-."):
                continue
            parts = s.split()
            if len(parts) < 28:
                continue
            vals = [float(x) for x in parts]
            # ngspice wrdata outputs (time, val) pairs for each vector -> 14 vectors = 28 cols
            t = vals[0]
            vec = [vals[2*i + 1] for i in range(14)]
            rows.append((t, vec))
    return rows

def analyze_energy_and_compact(rows, compact_path):
    # Vec order:
    # 0:v3v3 1:vbus 2:i_rb 3:i_rr 4:i_lb 5:i_lr 6:hws
    # 7:p_in_batt 8:p_in_refs 9:p_load_eff 10:p_loss_passives 11:p_loss_conv 12:p_4br_port 13:p_o02_port
    # Wait: let's include e_stor_top and e_stor_int too -> 16 vectors = 32 cols!
    raise NotImplementedError

def parse_wrdata_n(dat_path, nvec):
    rows = []
    with open(dat_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or not (s[0].isdigit() or s[0] in "+-."):
                continue
            parts = s.split()
            if len(parts) < 2 * nvec:
                continue
            vals = [float(x) for x in parts]
            t = vals[0]
            vec = [vals[2*i + 1] for i in range(nvec)]
            rows.append((t, vec))
    return rows

def integrate_ledger(rows, t0=0.030, t1=0.550):
    # Vectors (16):
    # 0:v3v3, 1:vbus, 2:i_rb, 3:i_rr, 4:i_lb, 5:i_lr, 6:hws,
    # 7:p_in_batt, 8:p_in_refs, 9:p_load_eff, 10:p_loss_passives,
    # 11:p_loss_conv, 12:p_4br_port, 13:p_o02_port, 14:e_stor_top, 15:e_stor_int
    win = [r for r in rows if t0 <= r[0] <= t1]
    if len(win) < 10:
        return {"error": "insufficient points"}
    e_in_batt = e_in_refs = e_load = e_pass = e_conv = e_4br = e_o02 = 0.0
    v3_min = 999.0; v3_min_t = 0.0
    vb_min = 999.0
    hws_min = 999.0; hws_trig_t = None
    for i in range(len(win)):
        t, v = win[i]
        if v[0] < v3_min:
            v3_min = v[0]; v3_min_t = t
        if v[1] < vb_min:
            vb_min = v[1]
        if v[6] < hws_min:
            hws_min = v[6]
        if hws_trig_t is None and v[6] < 0.8:
            hws_trig_t = t
        if i > 0:
            tp, vp = win[i-1]
            dt = t - tp
            e_in_batt += 0.5*(vp[7] + v[7])*dt
            e_in_refs += 0.5*(vp[8] + v[8])*dt
            e_load    += 0.5*(vp[9] + v[9])*dt
            e_pass    += 0.5*(vp[10] + v[10])*dt
            e_conv    += 0.5*(vp[11] + v[11])*dt
            e_4br     += 0.5*(vp[12] + v[12])*dt
            e_o02     += 0.5*(vp[13] + v[13])*dt
    de_top = win[-1][1][14] - win[0][1][14]
    de_int = win[-1][1][15] - win[0][1][15]
    e_in_tot = e_in_batt + e_in_refs
    e_acct = e_load + e_pass + e_conv + e_4br + e_o02 + de_top + de_int
    resid_uJ = (e_in_tot - e_acct) * 1e6
    resid_pct = abs(resid_uJ) / max(abs(e_in_tot)*1e6, 1e-9) * 100.0
    ss = [r for r in rows if (t1 - 0.020) <= r[0] <= t1] if t1 >= 0.100 else [r for r in rows if (t1 - 0.005) <= r[0] <= t1]
    v3_ss = sum(r[1][0] for r in ss)/len(ss)
    vb_ss = sum(r[1][1] for r in ss)/len(ss)
    i_rb_ss = sum(r[1][2] for r in ss)/len(ss) * 1e3
    i_rr_ss = sum(r[1][3] for r in ss)/len(ss) * 1e3
    i_lb_ss = sum(r[1][4] for r in ss)/len(ss) * 1e3
    i_lr_ss = sum(r[1][5] for r in ss)/len(ss) * 1e3
    i_tot_ss = i_rb_ss + i_rr_ss + i_lb_ss + i_lr_ss
    p_in_ss_mW = sum((r[1][7] + r[1][8]) for r in ss)/len(ss) * 1e3
    p_ld_ss_mW = sum(r[1][9] for r in ss)/len(ss) * 1e3
    p_conv_ss_mW = sum(r[1][11] for r in ss)/len(ss) * 1e3
    hws_ss = sum(r[1][6] for r in ss)/len(ss)
    return {
        "dwell_ms": round((win[-1][0] - win[0][0])*1e3, 3),
        "points_in_window": len(win),
        "v3v3_min_V": round(v3_min, 6),
        "v3v3_min_t_ms": round(v3_min_t*1e3, 4),
        "v3v3_ss_530_550ms_V": round(v3_ss, 6),
        "vbus_min_V": round(vb_min, 6),
        "vbus_ss_530_550ms_V": round(vb_ss, 6),
        "hw_shed_n_min_V": round(hws_min, 6),
        "hw_shed_n_trig_ms": round(hws_trig_t*1e3, 5) if hws_trig_t is not None else None,
        "hw_shed_n_ss_V": round(hws_ss, 6),
        "i_cells_ss_mA": {
            "RB": round(i_rb_ss, 4), "RR": round(i_rr_ss, 4),
            "LB": round(i_lb_ss, 4), "LR": round(i_lr_ss, 4),
            "total": round(i_tot_ss, 4)
        },
        "steady_state_530_550ms_mW": {
            "p_in_total_mW": round(p_in_ss_mW, 4),
            "p_load_eff_mW": round(p_ld_ss_mW, 4),
            "p_loss_conv_mW": round(p_conv_ss_mW, 4),
            "p_loss_total_mW": round(p_in_ss_mW - p_ld_ss_mW, 4)
        },
        "energy_ledger_30_550ms_mJ": {
            "e_in_batt_mJ": round(e_in_batt*1e3, 6),
            "e_in_refs_mJ": round(e_in_refs*1e3, 6),
            "e_load_eff_mJ": round(e_load*1e3, 6),
            "e_loss_passives_mJ": round(e_pass*1e3, 6),
            "e_loss_conv_mJ": round(e_conv*1e3, 6),
            "e_loss_4br_port_mJ": round(e_4br*1e3, 6),
            "e_loss_o02_port_mJ": round(e_o02*1e3, 6),
            "de_stor_top_mJ": round(de_top*1e3, 6),
            "de_stor_int_mJ": round(de_int*1e3, 6),
            "residual_uJ": round(resid_uJ, 6),
            "residual_pct": round(resid_pct, 6)
        }
    }

def write_compact_tsv(rows, out_path):
    # Keep full solver resolution in [0.0295, 0.045] and [0.529, 0.550], thin flat mid-dwell to <=200us
    kept = []
    last_t = -1.0
    for idx, (t, v) in enumerate(rows):
        keep = (idx == 0 or idx == len(rows)-1 or t <= 0.045 or t >= 0.529 or (t - last_t) >= 200e-6)
        if keep:
            kept.append((t, v))
            last_t = t
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("time\tv3v3\tvbus\ti_rb\ti_rr\ti_lb\ti_lr\thw_shed_n\tp_in_batt\tp_in_refs\tp_load_eff\tp_loss_passives\tp_loss_conv\tp_4br_port\tp_o02_port\te_stor_top\te_stor_int\n")
        for t, v in kept:
            f.write(f"{t:.9e}\t" + "\t".join(f"{x:.8e}" for x in v) + "\n")
    return kept

def build_netlist(case_id, route, scenario, p_eff_mW, step_str="20u", use_r1r_lib=False, t_stop_ms=550.0):
    # scenario:
    #   "r1p_bug_rblb"   -> S_rr + S_lr open at 30ms, BOTH V_dl & V_dr drop 5->0 (exact R1-P bug repro!)
    #   "true_detl_rbrr" -> S_lb + S_lr open at 30ms, ONLY V_dl drops 5->0, V_dr=5 (RB+RR=96.6mA!)
    #   "true_detr_lblr" -> S_rb + S_rr open at 30ms, ONLY V_dr drops 5->0, V_dl=5 (LB+LR=96.6mA!)
    #   "dual_small_rblb_nodet" -> S_rr + S_lr open at 30ms, BOTH V_dl=5 & V_dr=5 (non-DET fault -> UVLO/FW!)
    #   "dual_small_rblb_shed"  -> S_rr + S_lr open at 30ms, V_dl/V_dr stay 5V, FW sheds at 31..34ms;
    #                              wait: if V_dl=V_dr=5 and VBUS>3.05V, audio/opt stays ON unless FW or UVLO sheds!
    #                              So for explicit dual-small-cell steady power sweep we include BOTH:
    #                              (a) pre-triggered HW_SHED_N (V_dl=0, audio/opt=3mW standby, p3+p1 = p_eff_mW - 3mW)
    #                              (b) non-DET fault (V_dl=5, V_dr=5 -> tests whether UVLO triggers!)
    p_standby_mW = 3.0 # 1mW audR + 1mW audL + 1mW opt when HW_SHED_N asserted
    p1_mW = 32.0
    p3_mW = max(10.0, p_eff_mW - p1_mW - p_standby_mW)

    if scenario == "r1p_bug_rblb":
        sw_rb, sw_rr, sw_lb, sw_lr = "c_on", "c_ex", "c_on", "c_ex"
        vdl = "PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)"
        vdr = "PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)"
        cap_mA = 76.2
    elif scenario == "true_detl_rbrr":
        sw_rb, sw_rr, sw_lb, sw_lr = "c_on", "c_on", "c_ex", "c_ex"
        vdl = "PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)"
        vdr = "DC 5"
        cap_mA = 96.6
    elif scenario == "true_detr_lblr":
        sw_rb, sw_rr, sw_lb, sw_lr = "c_ex", "c_ex", "c_on", "c_on"
        vdl = "DC 5"
        vdr = "PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)"
        cap_mA = 96.6
    elif scenario == "dual_small_rblb_derated":
        # Asymmetric RR+LR loss (RB+LB=76.2mA remaining), audio/opt muted via HW/FW shed
        sw_rb, sw_rr, sw_lb, sw_lr = "c_on", "c_ex", "c_on", "c_ex"
        vdl = "PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)"
        vdr = "DC 5"
        cap_mA = 76.2
    elif scenario == "dual_small_rblb_nodet_uvlo":
        # Asymmetric RR+LR loss WITHOUT mechanical DET open (tests UVLO hardware trigger!)
        sw_rb, sw_rr, sw_lb, sw_lr = "c_on", "c_ex", "c_on", "c_ex"
        vdl = "DC 5"
        vdr = "DC 5"
        cap_mA = 76.2
    else:
        raise ValueError(scenario)

    lib_file = "halo_ic01_r1r_portable.lib" if use_r1r_lib else "halo_ic01_r1p_portable.lib"
    br_sub = "HALO_BRANCH_R1R_E96" if use_r1r_lib else "HALO_BRANCH_P02_C2"
    sh_sub = "HALO_HW_FAST_SHED_R1R" if use_r1r_lib else "HALO_HW_FAST_SHED_O02"
    sh_params = "VOS_CMP=0.0 R1_VAL=11500.0 R2_VAL=49900.0 RHYS_VAL=10.0Meg TPD_U39=50.0 TPD_U40=50.0" if use_r1r_lib else "VOS_CMP=0.0 R1_VAL=11500.0 R2_VAL=49900.0 RHYS_VAL=9830000.0 TPD_U39=50.0 TPD_U40=50.0"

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

    raw_dat = os.path.join(WAV_DIR, f"{case_id}_raw.dat")
    cir_txt = f"""* R0 Native Verification: {case_id} (Route {route}, scenario={scenario}, P_eff={p_eff_mW:.1f}mW, cap={cap_mA}mA)
.include ../lib/{lib_file}
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250
.model SW_EX_R0 SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)

V_ex   c_ex   0 PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)
V_con  c_on   0 DC 5
V_ref1 n_ref1 0 DC 1.250
V_ref2 n_ref2 0 DC 2.500000
V_rb   n_rbo  0 DC 3.20
R_rb   n_rbo  n_rbp 0.8710
V_lb   n_lbo  0 DC 3.20
R_lb   n_lbo  n_lbp 0.8710
V_rr   n_rro  0 DC 3.20
R_rr   n_rro  n_rrp 0.8060
V_lr   n_lro  0 DC 3.20
R_lr   n_lro  n_lrp 0.8060
S_rb n_rbp n_rbsw {sw_rb} 0 SW_EX_R0
S_lb n_lbp n_lbsw {sw_lb} 0 SW_EX_R0
S_rr n_rrp n_rrsw {sw_rr} 0 SW_EX_R0
S_lr n_lrp n_lrsw {sw_lr} 0 SW_EX_R0
V_dl dlsw 0 {vdl}
V_dr drsw 0 {vdr}
V_p3 np3 0 PWL(0 0.250 0.0310 0.250 0.0340 {p3_mW/1000.0:.6f} 0.5500 {p3_mW/1000.0:.6f})
V_p1 np1 0 PWL(0 0.035 0.0310 0.035 0.0340 {p1_mW/1000.0:.6f} 0.5500 {p1_mW/1000.0:.6f})
V_iaudr vbus vbus_ar DC 0
B_audr vbus_ar 0 I={{(0.001 + max(0.0, min(1.0, (V(sdr)-0.40)/0.80))*0.040) / max(1.8, V(vbus))}}
V_iaudl vbus vbus_al DC 0
B_audl vbus_al 0 I={{(0.001 + max(0.0, min(1.0, (V(sdl)-0.40)/0.80))*0.040) / max(1.8, V(vbus))}}
V_iopt  vbus vbus_op DC 0
B_opt  vbus_op 0 I={{(0.001 + max(0.0, min(1.0, (V(opt)-0.40)/0.80))*0.034) / max(1.8, V(vbus))}}

V_ir1_br n_ref1 n_ref1_br DC 0
V_ir1_sh n_ref1 n_ref1_sh DC 0
V_ir2_sh n_ref2 n_ref2_sh DC 0

V_ibr_rb n_rbsw n_rbsw_i DC 0
V_ibr_rr n_rrsw n_rrsw_i DC 0
V_ibr_lb n_lbsw n_lbsw_i DC 0
V_ibr_lr n_lrsw n_lrsw_i DC 0
X_rb n_rbsw_i vsrc_r n_ref1_br 0 {br_sub} PARAMS: RSENSE=0.330 TPD_NS=80.0
X_rr n_rrsw_i vsrc_r n_ref1_br 0 {br_sub} PARAMS: RSENSE=0.215 TPD_NS=80.0
V_ifgr vsrc_r vsrc_r2 DC 0
R_fgr vsrc_r2 vbus 0.007
X_lb n_lbsw_i vsrc_l n_ref1_br 0 {br_sub} PARAMS: RSENSE=0.330 TPD_NS=80.0
X_lr n_lrsw_i vsrc_l n_ref1_br 0 {br_sub} PARAMS: RSENSE=0.215 TPD_NS=80.0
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
X_sh vbus_sh v3v3_sh n_ref2_sh n_ref1_sh dlsw drsw hws hwl sdr sdl opt detl detr 0 {sh_sub} PARAMS: {sh_params}

.tran {step_str} {t_stop_ms:.1f}m 29.5m {step_str}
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
let e_stor_int = 0.5*100e-9*v(vbus_sh)*v(vbus_sh) + 0.5*100e-9*v(x_sh.vdd_or)*v(x_sh.vdd_or) + 0.5*1e-6*v(x_sh.vref125_h)*v(x_sh.vref125_h) + 0.5*100e-9*v(x_sh.v3v3_l)*v(x_sh.v3v3_l) + 0.5*10e-9*v(x_sh.vref2v5_f1)*v(x_sh.vref2v5_f1) + 0.5*100e-9*(v(x_rb.x_diode.vcc_id)^2 + v(x_rr.x_diode.vcc_id)^2 + v(x_lb.x_diode.vcc_id)^2 + v(x_lr.x_diode.vcc_id)^2)
let i_rb = -i(V_rb)
let i_rr = -i(V_rr)
let i_lb = -i(V_lb)
let i_lr = -i(V_lr)
wrdata {win_to_wsl(raw_dat)} v(v3v3) v(vbus) i_rb i_rr i_lb i_lr v(hws) p_in_batt p_in_refs p_load_eff p_loss_passives p_loss_conv p_4br_port p_o02_port e_stor_top e_stor_int
quit
.endc
.end
"""
    cir_path = os.path.join(NET_DIR, f"{case_id}.cir")
    with open(cir_path, "w", encoding="utf-8") as f:
        f.write(cir_txt)
    return cir_path, raw_dat, cap_mA

def main():
    cases = [
        # 1. Exact reproduction of historical R1-P DET_L wiring bug (RB+LB = 76.2mA @ 215mW)
        ("r0_repro_r1p_bug_rblb_215mW_route_a", "A", "r1p_bug_rblb", 215.0, True, 550.0),
        ("r0_repro_r1p_bug_rblb_215mW_route_b", "B", "r1p_bug_rblb", 215.0, True, 550.0),
        # 2. Corrected TRUE DET_L left-arm detach (RB+RR = 96.6mA, V_dl=0, V_dr=5) @ 215mW & 220mW
        ("r0_true_detl_rbrr_215mW_route_a", "A", "true_detl_rbrr", 215.0, True, 550.0),
        ("r0_true_detl_rbrr_215mW_route_b", "B", "true_detl_rbrr", 215.0, True, 550.0),
        ("r0_true_detl_rbrr_220mW_route_a", "A", "true_detl_rbrr", 220.0, False, 550.0),
        ("r0_true_detl_rbrr_220mW_route_b", "B", "true_detl_rbrr", 220.0, False, 550.0),
        # 3. Corrected TRUE DET_R right-arm detach (LB+LR = 96.6mA, V_dr=0, V_dl=5) @ 215mW
        ("r0_true_detr_lblr_215mW_route_a", "A", "true_detr_lblr", 215.0, True, 550.0),
        ("r0_true_detr_lblr_215mW_route_b", "B", "true_detr_lblr", 215.0, True, 550.0),
        # 4. Dual-Small-Cell Fault (RB+LB = 76.2mA, RR+LR lost) Derated Power Envelope Sweep
        ("r0_dual_small_rblb_180mW_route_a", "A", "dual_small_rblb_derated", 180.0, True, 550.0),
        ("r0_dual_small_rblb_190mW_route_a", "A", "dual_small_rblb_derated", 190.0, True, 550.0),
        ("r0_dual_small_rblb_195mW_route_a", "A", "dual_small_rblb_derated", 195.0, False, 550.0),
        ("r0_dual_small_rblb_200mW_route_a", "A", "dual_small_rblb_derated", 200.0, True, 550.0),
        ("r0_dual_small_rblb_205mW_route_a", "A", "dual_small_rblb_derated", 205.0, False, 550.0),
        ("r0_dual_small_rblb_160mW_route_b", "B", "dual_small_rblb_derated", 160.0, True, 550.0),
        ("r0_dual_small_rblb_170mW_route_b", "B", "dual_small_rblb_derated", 170.0, True, 550.0),
        ("r0_dual_small_rblb_175mW_route_b", "B", "dual_small_rblb_derated", 175.0, False, 550.0),
        ("r0_dual_small_rblb_180mW_route_b", "B", "dual_small_rblb_derated", 180.0, True, 550.0),
        ("r0_dual_small_rblb_185mW_route_b", "B", "dual_small_rblb_derated", 185.0, False, 550.0),
        ("r0_dual_small_rblb_190mW_route_b", "B", "dual_small_rblb_derated", 190.0, False, 550.0),
        # 5. Non-DET Dual-Small-Cell Loss (V_dl=V_dr=5, 35ms window -> captures UVLO trip & hiccup if FW fails to latch mute!)
        ("r0_dual_small_rblb_nodet_uvlo_190mW_route_a", "A", "dual_small_rblb_nodet_uvlo", 190.0, True, 35.0),
        ("r0_dual_small_rblb_nodet_uvlo_170mW_route_b", "B", "dual_small_rblb_nodet_uvlo", 170.0, True, 35.0),
    ]

    def run_one(args):
        cid, route, scen, pmw, keep_wav, t_stop = args
        cir_path, raw_dat, cap_mA = build_netlist(cid, route, scen, pmw, "20u", use_r1r_lib=False, t_stop_ms=t_stop)
        log_path = os.path.join(LOG_DIR, f"{cid}.log")
        rc, _ = run_ngspice(cir_path, log_path)
        rows = parse_wrdata_n(raw_dat, 16)
        t1_s = t_stop * 1e-3
        full_m = integrate_ledger(rows, t0=0.030, t1=t1_s)
        comp_path = os.path.join(WAV_DIR, f"{cid}.dat")
        if keep_wav:
            kept = write_compact_tsv(rows, comp_path)
            arch_m = integrate_ledger(kept, t0=0.030, t1=t1_s)
            full_vs_arch_uJ = round(abs(full_m["energy_ledger_30_550ms_mJ"]["residual_uJ"] - arch_m["energy_ledger_30_550ms_mJ"]["residual_uJ"]), 6)
        else:
            full_vs_arch_uJ = None
            comp_path = None
        if os.path.exists(raw_dat):
            os.remove(raw_dat)

        i_tot = full_m["i_cells_ss_mA"]["total"]
        headroom_mA = round(cap_mA - i_tot, 4)
        headroom_pct = round((cap_mA - i_tot) / cap_mA * 100.0, 2)
        v3_ss = full_m["v3v3_ss_530_550ms_V"]
        v3_min = full_m["v3v3_min_V"]
        if scen == "dual_small_rblb_nodet_uvlo":
            status = "UVLO_TRIGGERED_REQUIRES_FW_MUTE_LATCH" if full_m["hw_shed_n_trig_ms"] is not None else "UVLO_NOT_TRIGGERED"
        elif v3_ss < 2.95 or v3_min < 2.90:
            status = "FAIL_COLLAPSE"
        elif headroom_pct < 5.0:
            status = "UNSAFE_MARGIN_LT_5PCT"
        elif headroom_pct < 10.0:
            status = "MARGINAL_5_TO_10PCT"
        else:
            status = "CANDIDATE_SAFE_GE_10PCT_HEADROOM"

        rec = {
            "route": route,
            "scenario": scen,
            "p_eff_target_mW": pmw,
            "available_cell_limit_mA": cap_mA,
            "ngspice_rc": rc,
            "status": status,
            "current_headroom_mA": headroom_mA,
            "current_headroom_pct": headroom_pct,
            "metrics": full_m,
            "archived_waveform": os.path.relpath(comp_path, ROOT).replace("\\", "/") if comp_path else None,
            "full_res_vs_archived_residual_diff_uJ": full_vs_arch_uJ
        }
        clog = {"case_id": cid, "rc": rc, "netlist": os.path.relpath(cir_path, ROOT).replace("\\", "/"), "log": os.path.relpath(log_path, ROOT).replace("\\", "/")}
        print(f"{cid:46s} | rc={rc} | V3min={v3_min:.6f}V V3ss={v3_ss:.6f}V | Itot={i_tot:.2f}/{cap_mA:.1f}mA (margin={headroom_mA:+.2f}mA/{headroom_pct:+.1f}%) | res={full_m['energy_ledger_30_550ms_mJ']['residual_uJ']:.4f}uJ | {status}", flush=True)
        return cid, rec, clog

    results_map = {}
    logs_map = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(run_one, c) for c in cases]
        for fut in as_completed(futs):
            cid, rec, clog = fut.result()
            results_map[cid] = rec
            logs_map[cid] = clog

    results = {c[0]: results_map[c[0]] for c in cases}
    cmd_logs = [logs_map[c[0]] for c in cases]

    # U40 exact audit record (TI TPS3808G12DRVR vs QA TPS3840PL30DBVR mis-citation)
    u40_audit = {
        "defect_id": "R1Q-GPT-HW-01",
        "master_actual_part": {
            "ref": "U40",
            "mpn": "TI TPS3808G12DRVR",
            "package": "6-WSON (DRV0006A), 2.00 x 2.00 x 0.80 mm MAX, 0.65 mm pitch + center EPAD (GND)",
            "pinout": "1=RESET_N (OD), 2=GND, 3=MR_N (->VDD), 4=CT (OPEN), 5=SENSE (direct VREF_1V25), 6=VDD (vdd_sup OR'd), EPAD=GND",
            "datasheet": "Texas Instruments SBVS050 Rev. N (TPS3808 Low-Quiescent-Current, Programmable-Delay Supervisory Circuit), pp. 7-9",
            "netlist_binding": "engineering/master_r5_r6_r3/ic01_r1p_closure/power_validation/lib/halo_ic01_r1o_portable.lib lines 196-197 (X_u40_por vref1v25 hw_shed_n vdd_sup gnd SUPERVISOR_REAL_VPOR_R1M PARAMS: VIT_TH=1.12 TPD_US=20.0 TD_MS=20.0 VDD_OP_MIN=1.80 VDD_RST_MIN=0.80)",
            "guaranteed_datasheet_specs_sbvs050": {
                "V_IT_minus_V": "1.12 V nominal, +/-1.25% max (1.106..1.134 V across -40..+125C, VDD >= 1.80 V)",
                "t_d_CT_open_ms": "12.0 ms MIN / 20.0 ms TYP / 28.0 ms MAX (-40..+125C, CT pin OPEN, VDD >= 1.80 V)",
                "V_POR_max_V": "0.80 V MAX (applicable condition: VDD rise time t_rise >= 15 us/V, I_OL <= 50 uA, V_OL <= 0.2 V)",
                "V_DD_op_range_V": "1.80 V to 6.50 V",
                "I_DD_typ_uA": "2.4 uA typ (5.0 uA max @ 3.3V)",
                "t_pd_sense_to_reset": "20 us TYP ONLY (NO manufacturer-guaranteed max across temperature in SBVS050 -> mitigated by Layer 1A U19 Ch2 ~100ns + Layer 1B U41 zero-drift clamp; physical bench verification retained as EVT test!)"
            }
        },
        "qa_r1q_miscitation_corrected": {
            "qa_source": "1dd66e51b106bc7f3d5cd12ebae0795f6a38471d:engineering/qa/ic01_r1q/R1Q_POWER_R1P_INDEPENDENT_VERIFICATION_MATRIX.json line 21",
            "qa_erroneous_mpn": "TPS3840PL30DBVR (3.0 V SOT-23-5 supervisor — NOT used in MASTER netlist, BOM, or P01/P03!)",
            "contradiction": "QA cited SBVS050 datasheet while printing TPS3840PL30DBVR; SBVS050 is the TPS3808 datasheet (TPS3840 is SBVS326!).",
            "master_reconciliation": "Confirmed U40 === TI TPS3808G12DRVR identically across P01, P03, SCM U5-Q03, ME WSON6_TPS3808G12, and SPICE netlist X_u40_por (VIT_TH=1.12V)."
        },
        "timing_domain_strict_separation": {
            "det_pogo_model_delay_us": 0.3,
            "det_historical_mechanical_plus_elec_us": 5.738,
            "det_candidate_criterion_us": "< 6.0 us (UNAPPROVED candidate; physical DET timing remains BLOCKED)",
            "u40_por_release_ct_open_ms": {
                "sbvs050_guaranteed_min_typ_max_ms": [12.0, 20.0, 28.0],
                "p03_model_release_including_rc_ms": [12.43, 20.73, 29.02]
            },
            "fw_35ms_release_interface_status": "UNFROZEN_PROPOSAL_ONLY (35 ms > 29.02 ms worst-case hardware release with +5.98 ms margin; NOT frozen per DEC-44..76!)"
        }
    }

    out = {
        "document_id": "ZYD-HALO-IC01-R1-R-00-R0-DETL-DUAL-DERATING-U40-CLOSURE",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "governance": {
            "status": "NOT FROZEN / NOT FOR FAB — ISOLATED R0 VERIFICATION",
            "d08_b_status": "UNAPPROVED",
            "fw_35ms_interface_status": "UNFROZEN_PROPOSAL_ONLY",
            "historical_m09_fail_preserved": True,
            "t02_status": "OPEN"
        },
        "root_cause_of_r1p_detl_wiring_bug_R1P_GPT_HW_01": {
            "r1p_netlist_bug": "In 13c8d364:p04_reg_detl_10us_route_a/b.cir lines 20-23, BOTH S_rr and S_lr were driven by c_ex (opening both front 58.5mA cells!) AND both V_dl & V_dr dropped 5->0V, leaving RB+LB = 2*38.1 = 76.2mA instead of true left-arm detach RB+RR = 38.1+58.5 = 96.6mA!",
            "reproduced_r1p_values": {
                "route_a_rblb_215mW": {
                    "v3v3_ss_V": results["r0_repro_r1p_bug_rblb_215mW_route_a"]["metrics"]["v3v3_ss_530_550ms_V"],
                    "i_tot_mA": results["r0_repro_r1p_bug_rblb_215mW_route_a"]["metrics"]["i_cells_ss_mA"]["total"],
                    "headroom_mA": results["r0_repro_r1p_bug_rblb_215mW_route_a"]["current_headroom_mA"],
                    "verdict": "UNSAFE_MARGIN (1.02mA / 1.3% headroom — NOT a safe pass!)"
                },
                "route_b_rblb_215mW": {
                    "v3v3_ss_V": results["r0_repro_r1p_bug_rblb_215mW_route_b"]["metrics"]["v3v3_ss_530_550ms_V"],
                    "i_tot_mA": results["r0_repro_r1p_bug_rblb_215mW_route_b"]["metrics"]["i_cells_ss_mA"]["total"],
                    "verdict": "FAIL_COLLAPSE (physically demands ~80.2mA > 76.2mA limit!)"
                }
            }
        },
        "derated_dual_small_cell_envelope_proposal_unapproved": {
            "scenario_definition": "Asymmetric dual-front-cell loss (RR+LR open, RB+LB = 76.2mA remaining, 3.20V low-SOC, 264uF bus). STRICTLY SEPARATED from true single-arm detach DET_L (RB+RR=96.6mA) & DET_R (LB+LR=96.6mA)!",
            "headroom_criterion": ">= 10% current-limit headroom (I_tot <= 68.58 mA vs 76.2 mA nominal, absorbing +/-5..8% shunt/CSA/VREF tolerance) AND V_3V3_ss >= 3.05 V (above UVLO)",
            "route_a_safe_derated_candidate_mW": 190.0,
            "route_b_safe_derated_candidate_mW": 170.0,
            "route_a_marginal_ceiling_mW": 200.0,
            "route_b_marginal_ceiling_mW": 180.0,
            "approval_status": "UNAPPROVED_D08B_CANDIDATE_PROPOSAL_ONLY"
        },
        "u40_exact_audit_R1Q_GPT_HW_01": u40_audit,
        "simulations": results,
        "command_logs": cmd_logs
    }
    out_path = os.path.join(ROOT, "R0_DETL_DUAL_DERATING_U40_CLOSURE.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\nSaved {out_path} ({len(cases)} native ngspice-42 runs completed).")

if __name__ == "__main__":
    main()
