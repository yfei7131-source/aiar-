#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-J-00 | T04: Affected Engineering Regressions (REAL T02-B Circuit, ZERO 10p Surrogates!)
Executes native ngspice-42 verification of:
  1. F03 2-cell DET_L / DET_R 3.5 ms ESR130 WC50 with REAL T02-B (U19 Ch2 fixed-ref + U39 TPS3808G25 20ms POR):
     - Historical 10 us mechanical DET PWL ramp (25.00 -> 25.01 ms) -> reproduces ~5.74 us combined time
     - Sharp 100 ns electrical break (25.0000 -> 25.0001 ms) -> decomposes mechanical DET slope vs TRUE electrical
       response latency (HW_SHED_N <= 0.8V, SD_MODE_R <= 0.16V, SD_MODE_L <= 0.16V, OPT_EN <= 0.40V; < 6 us labeled
       strictly as candidate response criterion, NOT a formal frozen gate!)
  2. Single-cell 100 mW PASS vs 120 mW FAIL same-methodology regression (REAL T02-B)
  3. H04 new-model 180 mW severe load (strictly separated from M09 historical 2.330011 V FAIL!)
"""
import json
import pathlib
import re
import subprocess
import datetime

ROOT = pathlib.Path(__file__).resolve().parent
NET_DIR = ROOT / "netlists"
LOG_DIR = ROOT / "logs"
WF_DIR = ROOT / "waveforms"
OUT_SIM_JSON = ROOT / "t04_regression_raw.json"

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


def build_t04_system_netlist() -> pathlib.Path:
    """
    Runs ALL 5 affected system regressions with REAL T02-B circuit (U39 C_REL=100nF 20ms POR settled before t=25ms!).
    ZERO 10p surrogate capacitors!
    """
    cir = NET_DIR / "t04_r1j_affected_system_regressions.cir"
    wf_path = (WF_DIR / "t04_system_regressions.dat").as_posix()

    def make_system_block(tag: str, mode: str, det_ramp_s: float = 10e-6):
        # Event occurs at t0 = 25.00 ms (after U39's real 20 ms POR settles at ~20 ms!)
        # End at t_end = 42.0 ms (17 ms post-unplug window, identical to H04's 3..20 ms!)
        t0 = 25.00e-3
        t_fw = t0 + 3.50e-3   # 3.5 ms FW shed time (28.50 ms)
        t_fwe = t_fw + 0.15e-3
        t_end = 42.0e-3

        r_base = 0.8710 if mode != "m09_180mw" else 0.6700
        r_mini = 0.8060 if mode != "m09_180mw" else 0.6200
        vref2 = 2.495915 if mode.startswith("2c_") else 2.500000
        r1 = 11500.0 * (1 - 0.002375) if mode.startswith("2c_") else 11500.0
        r2 = 49900.0 * (1 + 0.002375) if mode.startswith("2c_") else 49900.0
        vos = +0.005036 if mode.startswith("2c_") else 0.0

        L = [f"* Scenario {tag} (mode={mode}, REAL T02-B U39 20ms POR settled before t0=25.0ms)"]
        L.append(f"V_ex_{tag} c_ex_{tag} 0 PWL(0 5 {t0-10e-6:.7f} 5 {t0+10e-6:.7f} 0 {t_end:.4f} 0)")
        L.append(f"V_ref1_{tag} n_ref1_{tag} 0 DC 1.250")
        L.append(f"V_ref2_{tag} n_ref2_{tag} 0 DC {vref2:.6f}")
        for b, rv in [("rb", r_base), ("lb", r_base), ("rr", r_mini), ("lr", r_mini)]:
            L.append(f"V_{b}_{tag} n_{b}o_{tag} 0 DC 3.20")
            L.append(f"R_{b}_{tag} n_{b}o_{tag} n_{b}p_{tag} {rv:.4f}")

        if mode.startswith("2c_detl"):
            L.append(f"R_ex_rb_{tag} n_rbp_{tag} n_rbsw_{tag} 1m")
            L.append(f"R_ex_rr_{tag} n_rrp_{tag} n_rrsw_{tag} 1m")
            L.append(f"S_ex_lb_{tag} n_lbp_{tag} n_lbsw_{tag} c_ex_{tag} 0 SW_EX_J")
            L.append(f"S_ex_lr_{tag} n_lrp_{tag} n_lrsw_{tag} c_ex_{tag} 0 SW_EX_J")
            L.append(f"V_dl_{tag} dlsw_{tag} 0 PWL(0 3.3 {t0:.7f} 3.3 {t0+det_ramp_s:.7f} 0 {t_end:.4f} 0)")
            L.append(f"V_dr_{tag} drsw_{tag} 0 DC 3.3")
        elif mode.startswith("2c_detr"):
            L.append(f"S_ex_rb_{tag} n_rbp_{tag} n_rbsw_{tag} c_ex_{tag} 0 SW_EX_J")
            L.append(f"S_ex_rr_{tag} n_rrp_{tag} n_rrsw_{tag} c_ex_{tag} 0 SW_EX_J")
            L.append(f"R_ex_lb_{tag} n_lbp_{tag} n_lbsw_{tag} 1m")
            L.append(f"R_ex_lr_{tag} n_lrp_{tag} n_lrsw_{tag} 1m")
            L.append(f"V_dl_{tag} dlsw_{tag} 0 DC 3.3")
            L.append(f"V_dr_{tag} drsw_{tag} 0 PWL(0 3.3 {t0:.7f} 3.3 {t0+det_ramp_s:.7f} 0 {t_end:.4f} 0)")
        else:
            # 1-cell RB survival (LB/RR/LR unplugged simultaneously!)
            L.append(f"R_ex_rb_{tag} n_rbp_{tag} n_rbsw_{tag} 1m")
            L.append(f"S_ex_rr_{tag} n_rrp_{tag} n_rrsw_{tag} c_ex_{tag} 0 SW_EX_J")
            L.append(f"S_ex_lb_{tag} n_lbp_{tag} n_lbsw_{tag} c_ex_{tag} 0 SW_EX_J")
            L.append(f"S_ex_lr_{tag} n_lrp_{tag} n_lrsw_{tag} c_ex_{tag} 0 SW_EX_J")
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
            L.append(f"V_p3_{tag} np3_{tag} 0 PWL(0 0.050 22.0m 0.050 22.8m 0.250 {t_fw:.6f} 0.250 {t_fwe:.6f} 0.175 {t_end:.4f} 0.175)")
            L.append(f"V_p1_{tag} np1_{tag} 0 PWL(0 0.015 22.0m 0.015 22.8m 0.045 {t_fw:.6f} 0.045 {t_fwe:.6f} 0.040 {t_end:.4f} 0.040)")
        elif mode == "1c_100mw":
            L.append(f"V_p3_{tag} np3_{tag} 0 PWL(0 0.050 22.8m 0.077 {t_end:.4f} 0.077)")
            L.append(f"V_p1_{tag} np1_{tag} 0 PWL(0 0.015 22.8m 0.020 {t_end:.4f} 0.020)")
        elif mode == "1c_120mw":
            L.append(f"V_p3_{tag} np3_{tag} 0 PWL(0 0.050 22.8m 0.097 {t_end:.4f} 0.097)")
            L.append(f"V_p1_{tag} np1_{tag} 0 PWL(0 0.015 22.8m 0.020 {t_end:.4f} 0.020)")
        elif mode == "m09_180mw":
            L.append(f"V_p3_{tag} np3_{tag} 0 PWL(0 0.050 22.8m 0.157 {t_end:.4f} 0.157)")
            L.append(f"V_p1_{tag} np1_{tag} 0 PWL(0 0.015 22.8m 0.020 {t_end:.4f} 0.020)")

        L.append(f"B_l3_{tag} v3v3_{tag} 0 I={{V(np3_{tag}) / max(1.8, V(v3v3_{tag}))}}")
        L.append(f"B_l1_{tag} v1v8_{tag} 0 I={{V(np1_{tag}) / max(1.0, V(v1v8_{tag}))}}")
        L.append(
            f"X_sh_{tag} vbus_{tag} v3v3_{tag} n_ref2_{tag} n_ref1_{tag} dlsw_{tag} drsw_{tag} "
            f"hws_{tag} hwl_{tag} sdr_{tag} sdl_{tag} opt_{tag} detl_{tag} detr_{tag} 0 HALO_HW_FAST_SHED_T02B "
            f"PARAMS: VOS_CMP={vos:.6f} R1_VAL={r1:.4f} R2_VAL={r2:.4f} RHYS_VAL=9830000.0"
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
        "* T04: R1-J Affected System Regressions (REAL T02-B Circuit, U39 20ms POR, ZERO 10p Surrogates)",
        ".include ../lib/halo_ic01_r1j_portable.lib",
        ".option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250",
        ".model SW_EX_J SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)",
    ]
    lines += make_system_block("detl_10us", "2c_detl", 10e-6)
    lines += make_system_block("detr_10us", "2c_detr", 10e-6)
    lines += make_system_block("c1_100mw", "1c_100mw", 10e-6)
    lines += make_system_block("c1_120mw", "1c_120mw", 10e-6)
    lines += make_system_block("h04_m09", "m09_180mw", 10e-6)

    lines += [
        ".tran 10u 42m 0 10u",
        ".control",
        "run",
        "meas tran detl_v3v3_min MIN v(v3v3_detl_10us) from=25.0m to=41.5m",
        "meas tran detl_pre_hws AVG v(hws_detl_10us) from=23.5m to=24.8m",
        "meas tran detl_thws WHEN v(hws_detl_10us)=0.8 FALL=1 from=24.99m to=26.0m",
        "meas tran detr_v3v3_min MIN v(v3v3_detr_10us) from=25.0m to=41.5m",
        "meas tran detr_thws WHEN v(hws_detr_10us)=0.8 FALL=1 from=24.99m to=26.0m",
        "meas tran c1_100mw_v3v3_min MIN v(v3v3_c1_100mw) from=25.0m to=41.5m",
        "meas tran c1_120mw_v3v3_min MIN v(v3v3_c1_120mw) from=25.0m to=41.5m",
        "meas tran h04_m09_v3v3_min MIN v(v3v3_h04_m09) from=25.0m to=41.5m",
        f"wrdata {wf_path} v(v3v3_detl_10us) v(v3v3_detr_10us) v(v3v3_c1_100mw) v(v3v3_c1_120mw) v(v3v3_h04_m09)",
        "quit",
        ".endc",
        ".end",
    ]
    cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cir


def build_t04_latency_decomposition_netlist() -> pathlib.Path:
    """High-resolution (10 ns step!) decomposition of historical 5.738 us = mechanical 10 us DET slope + true electrical latency!"""
    cir = NET_DIR / "t04_latency_decomposition_10ns.cir"
    content = """* T04-B: High-Resolution (10ns) Decomposition of 5.738us (10us Mech DET Slope vs True Electrical Response)
.include ../lib/halo_ic01_r1j_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

V_vsys vsys 0 DC 3.20
V_v3v3 v3v3 0 DC 3.30
V_ref2 ref2 0 DC 2.500
V_ref1 ref1 0 DC 1.250
V_dr   dr   0 DC 3.30

* Case 1: Historical 10 us mechanical DET ramp (starts at t=25.0000ms -> 25.0100ms)
V_dl_mech dl_mech 0 PWL(0 3.3 25.0000m 3.3 25.0100m 0.0 26.0m 0.0)
X_mech vsys v3v3 ref2 ref1 dl_mech dr hws_m hwsl_m sdr_m sdl_m opt_m detlm detrm 0 HALO_HW_FAST_SHED_T02B

* Case 2: Sharp 100 ns electrical break (starts at t=25.0000ms -> 25.0001ms)
V_dl_elec dl_elec 0 PWL(0 3.3 25.0000m 3.3 25.0001m 0.0 26.0m 0.0)
X_elec vsys v3v3 ref2 ref1 dl_elec dr hws_e hwsl_e sdr_e sdl_e opt_e detle detre 0 HALO_HW_FAST_SHED_T02B

.tran 20n 25.03m 24.99m 20n
.control
run
meas tran mech_t_det_cross WHEN v(detlm)=1.65 RISE=1 TD=24.995m
meas tran mech_t_hws WHEN v(hws_m)=0.80 FALL=1 TD=24.995m
meas tran mech_t_sdr WHEN v(sdr_m)=0.16 FALL=1 TD=24.995m
meas tran mech_t_sdl WHEN v(sdl_m)=0.16 FALL=1 TD=24.995m
meas tran mech_t_opt WHEN v(opt_m)=0.40 FALL=1 TD=24.995m

meas tran elec_t_det_cross WHEN v(detle)=1.65 RISE=1 TD=24.995m
meas tran elec_t_hws WHEN v(hws_e)=0.80 FALL=1 TD=24.995m
meas tran elec_t_sdr WHEN v(sdr_e)=0.16 FALL=1 TD=24.995m
meas tran elec_t_sdl WHEN v(sdl_e)=0.16 FALL=1 TD=24.995m
meas tran elec_t_opt WHEN v(opt_e)=0.40 FALL=1 TD=24.995m
quit
.endc
.end
"""
    cir.write_text(content, encoding="utf-8")
    return cir


def main():
    ng_ver = parse_version()
    c_sys = build_t04_system_netlist()
    l_sys = LOG_DIR / "t04_r1j_affected_system_regressions.log"
    rc_sys, cmd_sys, t_sys = run_ngspice(c_sys, l_sys)
    m_sys = parse_meas(t_sys)

    c_lat = build_t04_latency_decomposition_netlist()
    l_lat = LOG_DIR / "t04_latency_decomposition_10ns.log"
    rc_lat, cmd_lat, t_lat = run_ngspice(c_lat, l_lat)
    m_lat = parse_meas(t_lat)

    t0 = 25.00e-3
    out = {
        "tool_version": ng_ver,
        "rc_sys": rc_sys,
        "cmd_sys": cmd_sys,
        "rc_lat": rc_lat,
        "cmd_lat": cmd_lat,
        "system_regressions": {
            "detl_2c_3p5ms_esr130_wc50": {
                "pre_unplug_hws_V": round(m_sys.get("detl_pre_hws", -1), 4),
                "v3v3_min_V": round(m_sys.get("detl_v3v3_min", -1), 6),
                "t_shed_hws_us": round((m_sys.get("detl_thws", t0) - t0) * 1e6, 3),
                "pass_v3v3_ge_2p80": m_sys.get("detl_v3v3_min", 0) >= 2.80,
            },
            "detr_2c_3p5ms_esr130_wc50": {
                "v3v3_min_V": round(m_sys.get("detr_v3v3_min", -1), 6),
                "t_shed_hws_us": round((m_sys.get("detr_thws", t0) - t0) * 1e6, 3),
                "pass_v3v3_ge_2p80": m_sys.get("detr_v3v3_min", 0) >= 2.80,
            },
            "c1_100mw_esr130": {
                "v3v3_min_V": round(m_sys.get("c1_100mw_v3v3_min", -1), 6),
                "pass_v3v3_ge_2p80": m_sys.get("c1_100mw_v3v3_min", 0) >= 2.80,
            },
            "c1_120mw_esr130": {
                "v3v3_min_V": round(m_sys.get("c1_120mw_v3v3_min", -1), 6),
                "expected_fail_below_2p80": m_sys.get("c1_120mw_v3v3_min", 9.9) < 2.80,
            },
            "h04_new_model_m09_180mw": {
                "v3v3_min_V": round(m_sys.get("h04_m09_v3v3_min", -1), 6),
                "expected_fail_below_2p80": m_sys.get("h04_m09_v3v3_min", 9.9) < 2.80,
                "strict_separation_note": "New-model H04 severe 1-cell 180mW result (strictly separated from historical original-topology M09 = 2.330011 V FAIL and original 2.329825 V FAIL!)."
            }
        },
        "latency_decomposition_10ns": {
            "mech_10us_ramp_from_t0_us": {
                "det_cross_us": round((m_lat.get("mech_t_det_cross", t0) - t0) * 1e6, 3),
                "hw_shed_n_le_0v80_us": round((m_lat.get("mech_t_hws", t0) - t0) * 1e6, 3),
                "sd_mode_r_le_0v16_us": round((m_lat.get("mech_t_sdr", t0) - t0) * 1e6, 3),
                "sd_mode_l_le_0v16_us": round((m_lat.get("mech_t_sdl", t0) - t0) * 1e6, 3),
                "opt_en_le_0v40_us": round((m_lat.get("mech_t_opt", t0) - t0) * 1e6, 3),
            },
            "true_electrical_100ns_break_from_t0_us": {
                "det_cross_us": round((m_lat.get("elec_t_det_cross", t0) - t0) * 1e6, 3),
                "hw_shed_n_le_0v80_us": round((m_lat.get("elec_t_hws", t0) - t0) * 1e6, 3),
                "sd_mode_r_le_0v16_us": round((m_lat.get("elec_t_sdr", t0) - t0) * 1e6, 3),
                "sd_mode_l_le_0v16_us": round((m_lat.get("elec_t_sdl", t0) - t0) * 1e6, 3),
                "opt_en_le_0v40_us": round((m_lat.get("elec_t_opt", t0) - t0) * 1e6, 3),
            },
            "candidate_response_criterion_note": "< 6 us is strictly a candidate engineering response criterion; physical contact bounce, pogo-pin break dynamics, and PCB parasitics remain BLOCKED until physical EVT hardware measurement."
        }
    }
    OUT_SIM_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
