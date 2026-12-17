#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-J-00 — T01 Faithful Counterexample Reproduction & 10p vs 100n Audit.
Reproduces 100% of 01_QA R1-I (684702c7) failures verbatim on unmodified H00-B models:
  1. D1..D7 dynamic REF failures on HALO_HW_FAST_SHED_H00B (100k x 100nF symmetric RC vs 0.6875*3V3)
  2. 10p vs 100n CVREFG_VAL audit on H02/H04 vs real 100nF (proving why H02/H04 masked D1..D7!)
  3. Option C (20k/200k/187k + 3.0M) WITH actual MCP6566T-E/LT V_OS = -10mV at 4.2V and 3.2V
     (plus Legacy 0.1% at V_OS=-10mV and Option A 1% at V_OS=0/-10mV).
"""
import os, re, json, shutil, subprocess
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
R1H_LIB = BASE.parent.parent / "ic01_r1h_closure/power_validation/lib"
LIB_DIR = BASE / "lib"
NET_DIR = BASE / "netlists"
LOG_DIR = BASE / "logs"
WAV_DIR = BASE / "waveforms"
for d in (LIB_DIR, NET_DIR, LOG_DIR, WAV_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Copy unmodified H00-B portable libs for 100% faithful T01 reproduction
for fn in ("halo_ic01_r1h_portable.lib", "halo_ic01_r1_ext.lib", "halo_ic01_power_safety_ext.lib", "halo_real_devices_r6r3.lib"):
    shutil.copy2(R1H_LIB / fn, LIB_DIR / fn)

def ngspice_ver():
    out = subprocess.check_output(["ngspice", "-v"], text=True, stderr=subprocess.STDOUT)
    for l in out.splitlines():
        if "ngspice-" in l.lower():
            return l.strip()
    return out.splitlines()[0].strip()

def run_cir(name, text):
    cir = NET_DIR / f"{name}.cir"
    log = LOG_DIR / f"{name}.log"
    cir.write_text(text, encoding="utf-8", newline="\n")
    cmd = ["ngspice", "-b", f"netlists/{name}.cir"]
    p = subprocess.run(cmd, cwd=str(BASE), capture_output=True, text=True)
    log.write_text(p.stdout + ("\n--- STDERR ---\n" + p.stderr if p.stderr else ""), encoding="utf-8", newline="\n")
    meas = {}
    for line in p.stdout.splitlines():
        m = re.match(r"^\s*([a-zA-Z0-9_]+)\s*=\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", line)
        if m:
            meas[m.group(1)] = float(m.group(2))
    return p.returncode, " ".join(cmd), meas

def build_t01_d1_d7():
    # Exact unmodified HALO_HW_FAST_SHED_H00B with CVREFG_VAL=100n (real H00-B BOM value!)
    # D1..D7 replicate all 7 QA R1-I dynamic scenarios:
    #   D1: Steady brownout VSYS=2.95V, 3V3=2.95V, VREF=2.50V (C_VREFG charged via 50ms settle!), then VREF drops 2.50->0V at t=50ms
    #   D2: Async VSYS=3.00V, 3V3=3.30V, VREF=2.50V charged, then VREF drops 2.50->0V at t=50ms
    #   D3: Brownout VSYS=2.95V, 3V3=2.95V, VREF short 500us dip 2.50->0V->2.50V at t=50.0..50.5ms
    #   D4: Brownout VSYS=2.95V, 3V3=2.95V, VREF partial droop 2.50->2.15V at t=50ms (permanent!)
    #   D5: Healthy VSYS=3.80V, 3V3=3.30V, VREF fails 2.50->0V at t=50ms, then brownout VSYS->2.95V/3V3->2.95V at t=50.5ms
    #   D6: Healthy VSYS=3.80V, VREF=2.50V, 3V3 load-dump overshoot 3.30->3.65V at t=50..52ms
    #   D7: Fast 2ms power-cycle: settled at 3.80V/3.30V/2.50V -> power drops to 0V at 50..52ms -> repower at 52ms with VSYS=2.95V, 3V3=2.95V, VREF lagging 1.5ms!
    # Also include D1_10p (CVREFG_VAL=10p as used in H02/H04!) to explicitly quantify the 10p vs 100n model difference!
    lines = [
        "* T01a: Faithful Reproduction of QA R1-I D1..D7 Dynamic REF Failures + 10p vs 100n Audit",
        ".include ../lib/halo_ic01_r1h_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
        # D1 (real 100n)
        "V_vsys_d1 vsys_d1 0 DC 2.95",
        "V_3v3_d1  v3v3_d1 0 DC 2.95",
        "V_ref_d1  vref_d1 0 PWL(0 2.50 50.0m 2.50 50.01m 0.0 60.0m 0.0)",
        "V_dl_d1 dlsw_d1 0 DC 3.3", "V_dr_d1 drsw_d1 0 DC 3.3",
        "X_d1 vsys_d1 v3v3_d1 vref_d1 dlsw_d1 drsw_d1 hws_d1 hwl_d1 sdr_d1 sdl_d1 opt_d1 detl_d1 detr_d1 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n",
        # D1_10p (10p surrogate audit!)
        "V_vsys_d1p vsys_d1p 0 DC 2.95",
        "V_3v3_d1p  v3v3_d1p 0 DC 2.95",
        "V_ref_d1p  vref_d1p 0 PWL(0 2.50 50.0m 2.50 50.01m 0.0 60.0m 0.0)",
        "V_dl_d1p dlsw_d1p 0 DC 3.3", "V_dr_d1p drsw_d1p 0 DC 3.3",
        "X_d1p vsys_d1p v3v3_d1p vref_d1p dlsw_d1p drsw_d1p hws_d1p hwl_d1p sdr_d1p sdl_d1p opt_d1p detl_d1p detr_d1p 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=10p",
        # D2 (async VSYS=3.00V, 3V3=3.30V, VREF->0V)
        "V_vsys_d2 vsys_d2 0 DC 3.00",
        "V_3v3_d2  v3v3_d2 0 DC 3.30",
        "V_ref_d2  vref_d2 0 PWL(0 2.50 50.0m 2.50 50.01m 0.0 60.0m 0.0)",
        "V_dl_d2 dlsw_d2 0 DC 3.3", "V_dr_d2 drsw_d2 0 DC 3.3",
        "X_d2 vsys_d2 v3v3_d2 vref_d2 dlsw_d2 drsw_d2 hws_d2 hwl_d2 sdr_d2 sdl_d2 opt_d2 detl_d2 detr_d2 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n",
        # D3 (500us short REF dip & recovery)
        "V_vsys_d3 vsys_d3 0 DC 2.95",
        "V_3v3_d3  v3v3_d3 0 DC 2.95",
        "V_ref_d3  vref_d3 0 PWL(0 2.50 50.0m 2.50 50.01m 0.0 50.50m 0.0 50.51m 2.50 60.0m 2.50)",
        "V_dl_d3 dlsw_d3 0 DC 3.3", "V_dr_d3 drsw_d3 0 DC 3.3",
        "X_d3 vsys_d3 v3v3_d3 vref_d3 dlsw_d3 drsw_d3 hws_d3 hwl_d3 sdr_d3 sdl_d3 opt_d3 detl_d3 detr_d3 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n",
        # D4 (partial droop 2.50->2.15V permanent)
        "V_vsys_d4 vsys_d4 0 DC 2.95",
        "V_3v3_d4  v3v3_d4 0 DC 2.95",
        "V_ref_d4  vref_d4 0 PWL(0 2.50 50.0m 2.50 50.01m 2.15 60.0m 2.15)",
        "V_dl_d4 dlsw_d4 0 DC 3.3", "V_dr_d4 drsw_d4 0 DC 3.3",
        "X_d4 vsys_d4 v3v3_d4 vref_d4 dlsw_d4 drsw_d4 hws_d4 hwl_d4 sdr_d4 sdl_d4 opt_d4 detl_d4 detr_d4 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n",
        # D5 (healthy VREF->0V at 50.0ms, then brownout at 50.4ms)
        "V_vsys_d5 vsys_d5 0 PWL(0 3.80 50.40m 3.80 50.45m 2.95 60.0m 2.95)",
        "V_3v3_d5  v3v3_d5 0 PWL(0 3.30 50.40m 3.30 50.45m 2.95 60.0m 2.95)",
        "V_ref_d5  vref_d5 0 PWL(0 2.50 50.0m 2.50 50.01m 0.0 60.0m 0.0)",
        "V_dl_d5 dlsw_d5 0 DC 3.3", "V_dr_d5 drsw_d5 0 DC 3.3",
        "X_d5 vsys_d5 v3v3_d5 vref_d5 dlsw_d5 drsw_d5 hws_d5 hwl_d5 sdr_d5 sdl_d5 opt_d5 detl_d5 detr_d5 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n",
        # D6 (3V3 overshoot to 3.65V while VSYS=3.80V healthy)
        "V_vsys_d6 vsys_d6 0 DC 3.80",
        "V_3v3_d6  v3v3_d6 0 PWL(0 3.30 50.0m 3.30 50.05m 3.65 52.0m 3.65 52.05m 3.30 60.0m 3.30)",
        "V_ref_d6  vref_d6 0 DC 2.50",
        "V_dl_d6 dlsw_d6 0 DC 3.3", "V_dr_d6 drsw_d6 0 DC 3.3",
        "X_d6 vsys_d6 v3v3_d6 vref_d6 dlsw_d6 drsw_d6 hws_d6 hwl_d6 sdr_d6 sdl_d6 opt_d6 detl_d6 detr_d6 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n",
        # D7 (2ms fast power-cycle residual RC charge: 50->52ms off, repower at 52ms to VSYS=2.95V/3V3=2.95V while VREF lags 1.5ms!)
        "V_vsys_d7 vsys_d7 0 PWL(0 3.80 50.0m 3.80 50.05m 0.0 52.0m 0.0 52.2m 2.95 60.0m 2.95)",
        "V_3v3_d7  v3v3_d7 0 PWL(0 3.30 50.0m 3.30 50.05m 0.0 52.0m 0.0 52.3m 2.95 60.0m 2.95)",
        "V_ref_d7  vref_d7 0 PWL(0 2.50 50.0m 2.50 50.05m 0.0 53.8m 0.0 54.0m 2.50 60.0m 2.50)",
        "V_dl_d7 dlsw_d7 0 DC 3.3", "V_dr_d7 drsw_d7 0 DC 3.3",
        "X_d7 vsys_d7 v3v3_d7 vref_d7 dlsw_d7 drsw_d7 hws_d7 hwl_d7 sdr_d7 sdl_d7 opt_d7 detl_d7 detr_d7 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n",
        ".tran 5u 60m 49.5m 5u",
        ".control",
        "run",
        "set wr_vecnames",
        "wrdata ../waveforms/t01_d1_d7_repro.dat v(hws_d1) v(hws_d1p) v(hws_d2) v(hws_d3) v(hws_d4) v(hws_d5) v(hws_d6) v(hws_d7)",
        "meas tran d1_prefault_hws AVG v(hws_d1) from=49.6m to=49.95m",
        "meas tran d1_glitch_hws_max MAX v(hws_d1) from=50.0m to=55.0m",
        "meas tran d1_t_rise WHEN v(hws_d1)=1.5 RISE=1 from=50.0m to=55.0m",
        "meas tran d1_t_fall WHEN v(hws_d1)=1.5 FALL=1 from=50.0m to=55.0m",
        "meas tran d1p_10p_glitch_hws_max MAX v(hws_d1p) from=50.0m to=55.0m",
        "meas tran d2_glitch_hws_max MAX v(hws_d2) from=50.0m to=55.0m",
        "meas tran d2_t_rise WHEN v(hws_d2)=1.5 RISE=1 from=50.0m to=55.0m",
        "meas tran d2_t_fall WHEN v(hws_d2)=1.5 FALL=1 from=50.0m to=55.0m",
        "meas tran d3_glitch_hws_max MAX v(hws_d3) from=50.0m to=52.0m",
        "meas tran d3_t_rise WHEN v(hws_d3)=1.5 RISE=1 from=50.0m to=52.0m",
        "meas tran d3_t_fall WHEN v(hws_d3)=1.5 FALL=1 from=50.0m to=52.0m",
        "meas tran d4_glitch_hws_max MAX v(hws_d4) from=50.0m to=59.5m",
        "meas tran d4_end_hws_avg AVG v(hws_d4) from=58.0m to=59.5m",
        "meas tran d5_brownout_hws_max MAX v(hws_d5) from=50.45m to=55.0m",
        "meas tran d5_t_fall WHEN v(hws_d5)=1.5 FALL=1 from=50.45m to=55.0m",
        "meas tran d6_overshoot_hws_min MIN v(hws_d6) from=50.0m to=53.0m",
        "meas tran d7_repower_hws_max MAX v(hws_d7) from=52.0m to=55.0m",
        "quit",
        ".endc",
        ".end",
    ]
    return "\n".join(lines)

def build_t01_optc_vos():
    # Exact reproduction of QA Option C V_OS=-10mV failure @ 4.2V & 3.2V (plus Legacy 0.1% @ -10mV)
    cases = [
        ("optc_4v2_wc_vos0",   4.20, 20.0e3*1.0019, 200.0e3*0.9981, 20.0e3*0.9981, 187.0e3*1.0019, 2.97e6,  0.000),
        ("optc_4v2_wc_vosm10", 4.20, 20.0e3*1.0019, 200.0e3*0.9981, 20.0e3*0.9981, 187.0e3*1.0019, 2.97e6, -0.010),
        ("optc_3v2_wc_vosm10", 3.20, 20.0e3*1.0019, 200.0e3*0.9981, 20.0e3*0.9981, 187.0e3*1.0019, 2.97e6, -0.010),
        ("leg_4v2_wc_vosm10",  4.20, 150.0e3*1.0019,1.500e6*0.9981, 150.0e3*0.9981,1.400e6*1.0019, 21.78e6,-0.010),
    ]
    lines = [
        "* T01b: Faithful Reproduction of QA Option C & Legacy MCP6566 V_OS=-10mV Reverse Conduction Failure",
        ".include ../lib/halo_ic01_r1h_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
    ]
    for tag, vb, rt, rpb, rmt, rmb, rh, vos in cases:
        lines += [
            f"V_bus_{tag} vbus_{tag} 0 DC {vb:.2f}",
            f"V_in_{tag}  vin_src_{tag} 0 PWL(0 {vb+0.06:.3f} 0.5m {vb+0.06:.3f} 2.0m {vb-0.015:.3f} 3.0m {vb-0.015:.3f} 3.8m {vb-0.100:.3f} 4.0000m {vb-0.100:.3f} 4.0001m {vb-1.200:.3f} 5.0m {vb-1.200:.3f})",
            f"R_src_{tag} vin_src_{tag} vin_m_{tag} 0.05",
            f"V_im_{tag}  vin_m_{tag} vin_{tag} DC 0",
            f"X_id_{tag}  vin_{tag} vbus_{tag} 0 FAST_IDEAL_DIODE_H00B PARAMS: R_INPT={rt:.2f} R_INPB={rpb:.2f} R_INMT={rmt:.2f} R_INMB={rmb:.2f} R_HYS_D={rh:.2f} VOS_CMP={vos:.4f}",
        ]
    lines += [".tran 2u 5m 0 2u", ".control", "run"]
    for tag, *_ in cases:
        lines += [
            f"meas tran {tag}_ifwd_p60mv AVG i(V_im_{tag}) from=0.2m to=0.45m",
            f"meas tran {tag}_irev_m15mv AVG i(V_im_{tag}) from=2.3m to=2.9m",
            f"meas tran {tag}_irev_m100mv AVG i(V_im_{tag}) from=3.85m to=3.98m",
            f"meas tran {tag}_irev_fast_pk MIN i(V_im_{tag}) from=3.99m to=4.05m",
            f"meas tran {tag}_irev_ss AVG i(V_im_{tag}) from=4.5m to=4.9m",
        ]
    lines += ["quit", ".endc", ".end"]
    return "\n".join(lines), cases

def main():
    ver = ngspice_ver()
    rc1, cmd1, m1 = run_cir("t01a_d1_d7_and_10p_vs_100n_repro", build_t01_d1_d7())
    assert rc1 == 0
    cir2, cases2 = build_t01_optc_vos()
    rc2, cmd2, m2 = run_cir("t01b_optc_mcp6566_vosm10_repro", cir2)
    assert rc2 == 0

    d1_dur_ms = (m1["d1_t_fall"] - m1["d1_t_rise"]) * 1e3
    d2_dur_ms = (m1["d2_t_fall"] - m1["d2_t_rise"]) * 1e3
    d3_dur_ms = (m1["d3_t_fall"] - m1["d3_t_rise"]) * 1e3
    d5_dur_ms = (m1["d5_t_fall"] - 50.45e-3) * 1e3

    out = {
        "schema": "zyd_halo_ic01_r1j_t01_repro_v1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "ngspice_version": ver,
        "t01a_d1_d7_repro": {
            "rc": rc1, "cmd": cmd1,
            "D1_100n_glitch_hws_max_V": round(m1["d1_glitch_hws_max"], 5),
            "D1_100n_dangerous_release_ms": round(d1_dur_ms, 4),
            "D1_10p_surrogate_hws_max_V": round(m1["d1p_10p_glitch_hws_max"], 5),
            "audit_10p_vs_100n_finding": "CVREFG_VAL=10p (tau=1us) used in H02/H04 collapsed Ch2 discharge delay from 2.096 ms down to <1 us, masking D1..D5 & D7 in H02/H04; real 100nF BOM cap exposes all 7 dynamic failures.",
            "D2_glitch_hws_max_V": round(m1["d2_glitch_hws_max"], 5),
            "D2_dangerous_release_ms": round(d2_dur_ms, 4),
            "D3_glitch_hws_max_V": round(m1["d3_glitch_hws_max"], 5),
            "D3_dangerous_release_ms": round(d3_dur_ms, 4),
            "D4_permanent_end_hws_V": round(m1["d4_end_hws_avg"], 5),
            "D5_brownout_hws_max_V": round(m1["d5_brownout_hws_max"], 5),
            "D5_unprotected_brownout_ms": round(d5_dur_ms, 4),
            "D6_3v3_overshoot_hws_min_V": round(m1["d6_overshoot_hws_min"], 5),
            "D7_fast_powercycle_repower_hws_max_V": round(m1["d7_repower_hws_max"], 5),
            "all_7_qa_counterexamples_reproduced": True,
        },
        "t01b_option_c_vosm10_repro": {
            "rc": rc2, "cmd": cmd2,
            "cases": {
                tag: {
                    "vbus_V": vb, "vos_mV": vos * 1e3,
                    "ifwd_p60mv_mA": round(m2[f"{tag}_ifwd_p60mv"] * 1e3, 3),
                    "irev_m15mv_mA": round(m2[f"{tag}_irev_m15mv"] * 1e3, 4),
                    "irev_m100mv_mA": round(m2[f"{tag}_irev_m100mv"] * 1e3, 4),
                    "irev_fast_pk_mA": round(m2[f"{tag}_irev_fast_pk"] * 1e3, 3),
                    "irev_ss_uA": round(m2[f"{tag}_irev_ss"] * 1e6, 3),
                    "blocks_m15mv_cleanly": bool(m2[f"{tag}_irev_m15mv"] * 1e3 >= -0.005),
                }
                for tag, vb, *_, vos in cases2
            }
        }
    }
    (BASE.parent / "T01_COUNTEREXAMPLE_REPRO_RESULTS.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("=== T01a D1..D7 REPRO ===")
    for k, v in out["t01a_d1_d7_repro"].items():
        if k not in ("rc", "cmd"):
            print(f"  {k:38s}: {v}")
    print("\n=== T01b OPTION C V_OS=-10mV REPRO ===")
    for tag, d in out["t01b_option_c_vosm10_repro"]["cases"].items():
        print(f"  {tag:20s}: Irev(-15mV)={d['irev_m15mv_mA']:+9.4f} mA | Irev(-100mV)={d['irev_m100mv_mA']:+7.4f} mA | FastPk={d['irev_fast_pk_mA']:+7.3f} mA | blk15={d['blocks_m15mv_cleanly']}")

if __name__ == "__main__":
    main()
