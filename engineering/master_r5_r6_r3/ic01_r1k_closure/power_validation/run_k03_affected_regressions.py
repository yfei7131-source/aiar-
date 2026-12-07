#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-K-00 | Task 4: Affected Power & Interface Regressions (REAL K02-B Circuit, ZERO 10p Surrogates!)
  1. F03 2-cell DET_L / DET_R 3.5 ms ESR130 WC50 with REAL K02-B (U19 Ch2 + R_H12/C_H12 + U39 20ms + U40 12ms)
  2. High-resolution 10 ns decomposition separating 10 us mechanical DET ramp vs true electrical response
  3. 1-cell 100 mW PASS vs 120 mW FAIL same-methodology regression
  4. H04 new-model 180 mW severe load (strictly separated from M09 historical 2.330011 V, H00-B 0.327858 V, R1-J 0.361824 V!)
"""
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent
NET_DIR = ROOT / "netlists"
LOG_DIR = ROOT / "logs"
WF_DIR = ROOT / "waveforms"
OUT_RAW = ROOT / "k03_regression_raw.json"

for d in (NET_DIR, LOG_DIR, WF_DIR):
    d.mkdir(parents=True, exist_ok=True)


def run_ngspice(cir_path: pathlib.Path, log_path: pathlib.Path):
    cmd = ["ngspice", "-b", str(cir_path)]
    proc = subprocess.run(cmd, cwd=str(NET_DIR), capture_output=True, text=True)
    log_text = proc.stdout + "\n" + proc.stderr
    log_path.write_text(log_text, encoding="utf-8")
    return proc.returncode, " ".join(cmd), log_text


def parse_meas(log_text: str):
    out = {}
    for ln in log_text.splitlines():
        m = re.match(r"^\s*([a-z0-9_]+)\s*=\s*([-+0-9.eE]+)", ln)
        if m:
            out[m.group(1)] = float(m.group(2))
    return out


def parse_version():
    proc = subprocess.run(["ngspice", "-v"], capture_output=True, text=True)
    for ln in (proc.stdout + proc.stderr).splitlines():
        if "ngspice-" in ln:
            return ln.strip()
    return "ngspice"


def build_sys_netlist() -> pathlib.Path:
    cir = NET_DIR / "k03_1_affected_system_regressions.cir"
    wf_path = (WF_DIR / "k03_1_system_regressions.dat").as_posix()

    def make_block(tag: str, mode: str):
        # Event at t0 = 30.00 ms (after U39 20ms & U40 12ms POR & C_H12 99.8% settle!)
        t0 = 30.00e-3
        t_fw = t0 + 3.50e-3
        t_fwe = t_fw + 0.15e-3
        t_end = 47.0e-3

        r_base = 0.8710 if mode != "m09_180mw" else 0.6700
        r_mini = 0.8060 if mode != "m09_180mw" else 0.6200
        vref2 = 2.495915 if mode.startswith("2c_") else 2.500000
        r1 = 11500.0 * (1 - 0.002375) if mode.startswith("2c_") else 11500.0
        r2 = 49900.0 * (1 + 0.002375) if mode.startswith("2c_") else 49900.0
        vos = +0.005036 if mode.startswith("2c_") else 0.0

        L = [f"* Scenario {tag} (mode={mode}, REAL K02-B)"]
        L.append(f"V_ex_{tag} c_ex_{tag} 0 PWL(0 5 {t0-10e-6:.7f} 5 {t0+10e-6:.7f} 0 {t_end:.4f} 0)")
        L.append(f"V_ref1_{tag} n_ref1_{tag} 0 DC 1.250")
        L.append(f"V_ref2_{tag} n_ref2_{tag} 0 DC {vref2:.6f}")
        for b, rv in [("rb", r_base), ("lb", r_base), ("rr", r_mini), ("lr", r_mini)]:
            L.append(f"V_{b}_{tag} n_{b}o_{tag} 0 DC 3.20")
            L.append(f"R_{b}_{tag} n_{b}o_{tag} n_{b}p_{tag} {rv:.4f}")

        if mode == "2c_detl":
            L.append(f"R_ex_rb_{tag} n_rbp_{tag} n_rbsw_{tag} 1m")
            L.append(f"R_ex_rr_{tag} n_rrp_{tag} n_rrsw_{tag} 1m")
            L.append(f"S_ex_lb_{tag} n_lbp_{tag} n_lbsw_{tag} c_ex_{tag} 0 SW_EX_K")
            L.append(f"S_ex_lr_{tag} n_lrp_{tag} n_lrsw_{tag} c_ex_{tag} 0 SW_EX_K")
            L.append(f"V_dl_{tag} dlsw_{tag} 0 PWL(0 3.3 {t0:.7f} 3.3 {t0+10e-6:.7f} 0 {t_end:.4f} 0)")
            L.append(f"V_dr_{tag} drsw_{tag} 0 DC 3.3")
        elif mode == "2c_detr":
            L.append(f"S_ex_rb_{tag} n_rbp_{tag} n_rbsw_{tag} c_ex_{tag} 0 SW_EX_K")
            L.append(f"S_ex_rr_{tag} n_rrp_{tag} n_rrsw_{tag} c_ex_{tag} 0 SW_EX_K")
            L.append(f"R_ex_lb_{tag} n_lbp_{tag} n_lbsw_{tag} 1m")
            L.append(f"R_ex_lr_{tag} n_lrp_{tag} n_lrsw_{tag} 1m")
            L.append(f"V_dl_{tag} dlsw_{tag} 0 DC 3.3")
            L.append(f"V_dr_{tag} drsw_{tag} 0 PWL(0 3.3 {t0:.7f} 3.3 {t0+10e-6:.7f} 0 {t_end:.4f} 0)")
        else:
            L.append(f"R_ex_rb_{tag} n_rbp_{tag} n_rbsw_{tag} 1m")
            L.append(f"S_ex_rr_{tag} n_rrp_{tag} n_rrsw_{tag} c_ex_{tag} 0 SW_EX_K")
            L.append(f"S_ex_lb_{tag} n_lbp_{tag} n_lbsw_{tag} c_ex_{tag} 0 SW_EX_K")
            L.append(f"S_ex_lr_{tag} n_lrp_{tag} n_lrsw_{tag} c_ex_{tag} 0 SW_EX_K")
            L.append(f"V_dl_{tag} dlsw_{tag} 0 PWL(0 3.3 {t0:.7f} 3.3 {t0+10e-6:.7f} 0 {t_end:.4f} 0)")
            L.append(f"V_dr_{tag} drsw_{tag} 0 PWL(0 3.3 {t0:.7f} 3.3 {t0+10e-6:.7f} 0 {t_end:.4f} 0)")

        L.append(f"X_rb_{tag} n_rbsw_{tag} vsrc_r_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330")
        L.append(f"X_rr_{tag} n_rrsw_{tag} vsrc_r_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215")
        L.append(f"R_fgr_{tag} vsrc_r_{tag} vbus_{tag} 0.007")
        L.append(f"X_lb_{tag} n_lbsw_{tag} vsrc_l_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330")
        L.append(f"X_lr_{tag} n_lrsw_{tag} vsrc_l_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215")
        L.append(f"R_fgl_{tag} vsrc_l_{tag} vbus_{tag} 0.007")
        L.append(f"R_po_{tag} vbus_{tag} ncp_{tag} 0.050")
        L.append(f"C_po_{tag} ncp_{tag} 0 200u")
        L.append(f"C_ml_{tag} vbus_{tag} 0 64u")
        L.append(f"R_bl_{tag} vbus_{tag} 0 100k")
        L.append(f"X_bk_{tag} vbus_{tag} sw_{tag} dm_{tag} 0 TPS62A01_CORE_R6R1 PARAMS: R_L_DCR_EST=0.120")
        L.append(f"R_l1_{tag} sw_{tag} l1_{tag} 0.120")
        L.append(f"L_1_{tag} l1_{tag} v3v3_{tag} 2.2u")
        L.append(f"C_3v_{tag} v3v3_{tag} 0 22u")
        L.append(f"X_ld_{tag} v3v3_{tag} v1v8_{tag} 0 LP5907_CORE_1V8_R6R1")
        L.append(f"C_1v_{tag} v1v8_{tag} 0 2.2u")

        if mode.startswith("2c_"):
            L.append(f"V_p3_{tag} np3_{tag} 0 PWL(0 0.050 27.0m 0.050 27.8m 0.250 {t_fw:.6f} 0.250 {t_fwe:.6f} 0.175 {t_end:.4f} 0.175)")
            L.append(f"V_p1_{tag} np1_{tag} 0 PWL(0 0.015 27.0m 0.015 27.8m 0.045 {t_fw:.6f} 0.045 {t_fwe:.6f} 0.040 {t_end:.4f} 0.040)")
        elif mode == "1c_100mw":
            L.append(f"V_p3_{tag} np3_{tag} 0 PWL(0 0.050 27.8m 0.077 {t_end:.4f} 0.077)")
            L.append(f"V_p1_{tag} np1_{tag} 0 PWL(0 0.015 27.8m 0.020 {t_end:.4f} 0.020)")
        elif mode == "1c_120mw":
            L.append(f"V_p3_{tag} np3_{tag} 0 PWL(0 0.050 27.8m 0.097 {t_end:.4f} 0.097)")
            L.append(f"V_p1_{tag} np1_{tag} 0 PWL(0 0.015 27.8m 0.020 {t_end:.4f} 0.020)")
        elif mode == "m09_180mw":
            L.append(f"V_p3_{tag} np3_{tag} 0 PWL(0 0.050 27.8m 0.157 {t_end:.4f} 0.157)")
            L.append(f"V_p1_{tag} np1_{tag} 0 PWL(0 0.015 27.8m 0.020 {t_end:.4f} 0.020)")

        L.append(f"B_l3_{tag} v3v3_{tag} 0 I={{V(np3_{tag}) / max(1.8, V(v3v3_{tag}))}}")
        L.append(f"B_l1_{tag} v1v8_{tag} 0 I={{V(np1_{tag}) / max(1.0, V(v1v8_{tag}))}}")
        L.append(
            f"X_sh_{tag} vbus_{tag} v3v3_{tag} n_ref2_{tag} n_ref1_{tag} dlsw_{tag} drsw_{tag} "
            f"hws_{tag} hwl_{tag} sdr_{tag} sdl_{tag} opt_{tag} detl_{tag} detr_{tag} 0 HALO_HW_FAST_SHED_K02B "
            f"PARAMS: VOS_CMP={vos:.6f} R1_VAL={r1:.4f} R2_VAL={r2:.4f} RHYS_VAL=9830000.0 TPD_U39=50.0 TPD_U40=50.0"
        )
        if mode.startswith("2c_"):
            L.append(f"B_audr_{tag} vbus_{tag} 0 I={{(0.001 + max(0.0, min(1.0, (V(sdr_{tag})-0.16)/0.61))*0.034) / max(1.8, V(vbus_{tag}))}}")
            L.append(f"B_audl_{tag} vbus_{tag} 0 I={{(0.001 + max(0.0, min(1.0, (V(sdl_{tag})-0.16)/1.24))*0.034) / max(1.8, V(vbus_{tag}))}}")
            L.append(f"B_opt_{tag}  vbus_{tag} 0 I={{(0.001 + max(0.0, min(1.0, (V(opt_{tag})-0.40)/0.80))*0.034) / max(1.8, V(vbus_{tag}))}}")
        else:
            L.append(f"B_audr_{tag} vbus_{tag} 0 I={{0.001 / max(1.8, V(vbus_{tag}))}}")
            L.append(f"B_audl_{tag} vbus_{tag} 0 I={{0.001 / max(1.8, V(vbus_{tag}))}}")
            L.append(f"B_opt_{tag}  vbus_{tag} 0 I={{0.001 / max(1.8, V(vbus_{tag}))}}")
        return L

    lines = [
        "* K03-1: Affected System Regressions with REAL K02-B (ZERO 10p Surrogates)",
        ".include ../lib/halo_ic01_r1k_portable.lib",
        ".option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250",
        ".model SW_EX_K SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)",
    ]
    lines += make_block("detl_10us", "2c_detl")
    lines += make_block("detr_10us", "2c_detr")
    lines += make_block("c1_100mw", "1c_100mw")
    lines += make_block("c1_120mw", "1c_120mw")
    lines += make_block("h04_m09", "m09_180mw")
    lines += [
        ".tran 10u 47m 29.5m 10u",
        ".control",
        "run",
        "set wr_vecnames",
        "meas tran detl_v3v3_min MIN v(v3v3_detl_10us) from=30.0m to=46.5m",
        "meas tran detl_thws WHEN v(hws_detl_10us)=0.8 FALL=1 from=29.99m to=31.0m",
        "meas tran detr_v3v3_min MIN v(v3v3_detr_10us) from=30.0m to=46.5m",
        "meas tran detr_thws WHEN v(hws_detr_10us)=0.8 FALL=1 from=29.99m to=31.0m",
        "meas tran c1_100mw_v3v3_min MIN v(v3v3_c1_100mw) from=30.0m to=46.5m",
        "meas tran c1_120mw_v3v3_min MIN v(v3v3_c1_120mw) from=30.0m to=46.5m",
        "meas tran h04_m09_v3v3_min MIN v(v3v3_h04_m09) from=30.0m to=46.5m",
        f"wrdata {wf_path} v(v3v3_detl_10us) v(v3v3_detr_10us) v(v3v3_c1_100mw) v(v3v3_c1_120mw) v(v3v3_h04_m09)",
        "quit",
        ".endc",
        ".end",
    ]
    cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cir


def build_lat_netlist() -> pathlib.Path:
    cir = NET_DIR / "k03_2_latency_decomposition_10ns.cir"
    content = """* K03-2: 10ns Latency Decomposition on REAL K02-B (10us Mech DET Slope vs True Electrical Response)
.include ../lib/halo_ic01_r1k_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

V_vsys vsys 0 DC 3.20
V_v3v3 v3v3 0 DC 3.30
V_ref2 ref2 0 DC 2.500
V_ref1 ref1 0 DC 1.250
V_dr   dr   0 DC 3.30

V_dl_mech dl_mech 0 PWL(0 3.3 30.0000m 3.3 30.0100m 0.0 31.0m 0.0)
X_mech vsys v3v3 ref2 ref1 dl_mech dr hws_m hwsl_m sdr_m sdl_m opt_m detlm detrm 0 HALO_HW_FAST_SHED_K02B

V_dl_elec dl_elec 0 PWL(0 3.3 30.0000m 3.3 30.0001m 0.0 31.0m 0.0)
X_elec vsys v3v3 ref2 ref1 dl_elec dr hws_e hwsl_e sdr_e sdl_e opt_e detle detre 0 HALO_HW_FAST_SHED_K02B

.tran 20n 30.03m 29.99m 20n
.control
run
meas tran mech_t_det WHEN v(detlm)=1.65 RISE=1 TD=29.995m
meas tran mech_t_hws WHEN v(hws_m)=0.80 FALL=1 TD=29.995m
meas tran mech_t_sdr WHEN v(sdr_m)=0.16 FALL=1 TD=29.995m
meas tran mech_t_sdl WHEN v(sdl_m)=0.16 FALL=1 TD=29.995m
meas tran mech_t_opt WHEN v(opt_m)=0.40 FALL=1 TD=29.995m
meas tran elec_t_det WHEN v(detle)=1.65 RISE=1 TD=29.995m
meas tran elec_t_hws WHEN v(hws_e)=0.80 FALL=1 TD=29.995m
meas tran elec_t_sdr WHEN v(sdr_e)=0.16 FALL=1 TD=29.995m
meas tran elec_t_sdl WHEN v(sdl_e)=0.16 FALL=1 TD=29.995m
meas tran elec_t_opt WHEN v(opt_e)=0.40 FALL=1 TD=29.995m
quit
.endc
.end
"""
    cir.write_text(content, encoding="utf-8")
    return cir


def main():
    ng_ver = parse_version()
    c1 = build_sys_netlist()
    l1 = LOG_DIR / "k03_1_affected_system_regressions.log"
    rc1, cmd1, t1 = run_ngspice(c1, l1)
    m1 = parse_meas(t1)

    c2 = build_lat_netlist()
    l2 = LOG_DIR / "k03_2_latency_decomposition_10ns.log"
    rc2, cmd2, t2 = run_ngspice(c2, l2)
    m2 = parse_meas(t2)

    t0 = 30.00e-3
    out = {
        "tool_version": ng_ver,
        "rc_sys": rc1, "cmd_sys": cmd1,
        "rc_lat": rc2, "cmd_lat": cmd2,
        "system_regressions": {
            "detl_2c_3p5ms_esr130_wc50": {
                "v3v3_min_V": round(m1.get("detl_v3v3_min", -1), 6),
                "t_shed_hws_us": round((m1.get("detl_thws", t0) - t0) * 1e6, 3),
                "pass_v3v3_ge_2p80": m1.get("detl_v3v3_min", 0) >= 2.80,
            },
            "detr_2c_3p5ms_esr130_wc50": {
                "v3v3_min_V": round(m1.get("detr_v3v3_min", -1), 6),
                "t_shed_hws_us": round((m1.get("detr_thws", t0) - t0) * 1e6, 3),
                "pass_v3v3_ge_2p80": m1.get("detr_v3v3_min", 0) >= 2.80,
            },
            "c1_100mw_esr130": {
                "v3v3_min_V": round(m1.get("c1_100mw_v3v3_min", -1), 6),
                "pass_v3v3_ge_2p80": m1.get("c1_100mw_v3v3_min", 0) >= 2.80,
            },
            "c1_120mw_esr130": {
                "v3v3_min_V": round(m1.get("c1_120mw_v3v3_min", -1), 6),
                "expected_fail_below_2p80": m1.get("c1_120mw_v3v3_min", 9.9) < 2.80,
            },
            "h04_r1k_k02b_m09_180mw": {
                "v3v3_min_V": round(m1.get("h04_m09_v3v3_min", -1), 6),
                "expected_fail_below_2p80": m1.get("h04_m09_v3v3_min", 9.9) < 2.80,
            },
        },
        "latency_decomposition_10ns": {
            "mech_10us_ramp_from_t0_us": {
                "det_cross_us": round((m2.get("mech_t_det", t0) - t0) * 1e6, 3),
                "hw_shed_n_le_0v80_us": round((m2.get("mech_t_hws", t0) - t0) * 1e6, 3),
                "sd_mode_r_le_0v16_us": round((m2.get("mech_t_sdr", t0) - t0) * 1e6, 3),
                "sd_mode_l_le_0v16_us": round((m2.get("mech_t_sdl", t0) - t0) * 1e6, 3),
                "opt_en_le_0v40_us": round((m2.get("mech_t_opt", t0) - t0) * 1e6, 3),
            },
            "true_electrical_100ns_break_from_t0_us": {
                "det_cross_us": round((m2.get("elec_t_det", t0) - t0) * 1e6, 3),
                "hw_shed_n_le_0v80_us": round((m2.get("elec_t_hws", t0) - t0) * 1e6, 3),
                "sd_mode_r_le_0v16_us": round((m2.get("elec_t_sdr", t0) - t0) * 1e6, 3),
                "sd_mode_l_le_0v16_us": round((m2.get("elec_t_sdl", t0) - t0) * 1e6, 3),
                "opt_en_le_0v40_us": round((m2.get("elec_t_opt", t0) - t0) * 1e6, 3),
            },
        },
    }
    OUT_RAW.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
