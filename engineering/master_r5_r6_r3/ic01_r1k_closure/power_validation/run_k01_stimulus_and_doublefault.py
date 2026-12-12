#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-K-00 | Task 1 (R1J-HW-STIMULUS-01) & Task 2 (R1J-HW-DOUBLEFAULT-01)
Executes 4 native ngspice-42 verification suites:
  1. Standalone supervisor t_PD calibration (proves EXACT 20 us / 16 us typ & 50 us WC — zero 1.34 us shortcut!)
  2. EXACT byte-for-byte original QA R1-I D1..D7 stimuli (50.0ms start, D3 500us pulse+recovery,
     D5 400us REF-first then brownout, D6 3.65V overshoot, D7 repower) comparing H00-B vs K02-B side-by-side!
  3. Comprehensive R1J-HW-DOUBLEFAULT-01 matrix (simultaneous, U38-first, U12-first 25us/500us/5ms, recovery,
     cold-boot) under REAL 20/16 us typ AND 50/50 us WC t_PD with STRICT 0.000000 ms (> 0.8 V) criterion
     (NO unapproved 25 us window!).
  4. Normal Ch1 threshold/release ledger across 60/54/50 dB stress bands (retaining R1F-HW-CMRR-01 BLOCKED).
"""
import datetime
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent
NET_DIR = ROOT / "netlists"
LOG_DIR = ROOT / "logs"
WF_DIR = ROOT / "waveforms"
OUT_JSON = ROOT.parent / "K01_STIMULUS_AND_DOUBLEFAULT_CLOSURE.json"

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


def build_suite1_tpd_calibration() -> pathlib.Path:
    cir = NET_DIR / "k01_1_supervisor_tpd_calibration.cir"
    content = """* K01-1: Standalone Calibration of SUPERVISOR_EXACT_TPD_R1K (Proves TRUE 20us / 16us / 50us t_PD!)
.include ../lib/halo_ic01_r1k_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

V_vdd vdd 0 DC 3.30
* Step sense 2.50 -> 2.00 V at t = 30.000ms (after 20ms POR settled!)
V_s25 s25 0 PWL(0 2.50 30.0000m 2.50 30.0001m 2.00 35.0m 2.00)
* Step sense 0.54 -> 0.40 V at t = 30.000ms (for TPS3897 0.50V threshold!)
V_s05 s05 0 PWL(0 0.54 30.0000m 0.54 30.0001m 0.40 35.0m 0.40)

R_pu1 vdd rst_20u 10k
X_u39_typ s25 rst_20u vdd 0 SUPERVISOR_EXACT_TPD_R1K PARAMS: VIT_TH=2.33 TPD_US=20.0 TD_MS=20.0

R_pu2 vdd rst_16u 10k
X_u40_typ s05 rst_16u vdd 0 SUPERVISOR_EXACT_TPD_R1K PARAMS: VIT_TH=0.50 TPD_US=16.0 TD_MS=12.0

R_pu3 vdd rst_50u 10k
X_u39_wc  s25 rst_50u vdd 0 SUPERVISOR_EXACT_TPD_R1K PARAMS: VIT_TH=2.33 TPD_US=50.0 TD_MS=20.0

.tran 0.2u 30.2m 29.9m 0.5u
.control
run
meas tran tpd_u39_typ_20u WHEN v(rst_20u)=1.65 FALL=1 TD=29.99m
meas tran tpd_u40_typ_16u WHEN v(rst_16u)=1.65 FALL=1 TD=29.99m
meas tran tpd_u39_wc_50u  WHEN v(rst_50u)=1.65 FALL=1 TD=29.99m
quit
.endc
.end
"""
    cir.write_text(content, encoding="utf-8")
    return cir


def build_suite2_original_d1_d7_parity() -> pathlib.Path:
    """EXACT byte-for-byte original QA R1-I D1..D7 stimuli (t0=50.0ms, D3 500us pulse+recovery, D5 400us REF-first)!"""
    cir = NET_DIR / "k01_2_original_d1_d7_exact_parity.cir"
    wf_path = (WF_DIR / "k01_2_original_d1_d7_parity.dat").as_posix()
    content = f"""* K01-2: EXACT Original QA R1-I D1..D7 Stimuli Parity (H00-B Baseline vs R1-K Candidate K02-B)
* Identical PWL stimuli, initial states, slopes, and 49.5..60.0ms window to t01a_d1_d7_and_10p_vs_100n_repro.cir!
* K02-B is stressed at 50us WC supervisor t_PD AND 50dB Ch2 WC VOS (+-10mV)!
.include ../lib/halo_ic01_r1k_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

V_r125_nom r125_nom 0 DC 1.250
V_dl_hi dl_hi 0 DC 3.3
V_dr_hi dr_hi 0 DC 3.3

* --- D1: VSYS=2.95V, 3V3=2.95V, VREF 2.50->0V @ 50.00..50.01ms ---
V_vsys_d1 vsys_d1 0 DC 2.95
V_3v3_d1  v3v3_d1 0 DC 2.95
V_ref_d1  vref_d1 0 PWL(0 2.50 50.0m 2.50 50.01m 0.0 60.0m 0.0)
X_h00b_d1 vsys_d1 v3v3_d1 vref_d1 dl_hi dr_hi h00b_d1 hwl_h1 sdr_h1 sdl_h1 opt_h1 dl_h1 dr_h1 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n
X_k02b_d1 vsys_d1 v3v3_d1 vref_d1 r125_nom dl_hi dr_hi k02b_d1 hwl_k1 sdr_k1 sdl_k1 opt_k1 dl_k1 dr_k1 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* --- D2: VSYS=3.00V, 3V3=3.30V, VREF 2.50->0V @ 50.00..50.01ms ---
V_vsys_d2 vsys_d2 0 DC 3.00
V_3v3_d2  v3v3_d2 0 DC 3.30
V_ref_d2  vref_d2 0 PWL(0 2.50 50.0m 2.50 50.01m 0.0 60.0m 0.0)
X_h00b_d2 vsys_d2 v3v3_d2 vref_d2 dl_hi dr_hi h00b_d2 hwl_h2 sdr_h2 sdl_h2 opt_h2 dl_h2 dr_h2 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n
X_k02b_d2 vsys_d2 v3v3_d2 vref_d2 r125_nom dl_hi dr_hi k02b_d2 hwl_k2 sdr_k2 sdl_k2 opt_k2 dl_k2 dr_k2 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* --- D3 (EXACT ORIGINAL!): VSYS=2.95V, 3V3=2.95V, VREF 500us pulse drop (50.00->50.01ms) THEN RECOVER (50.50->50.51ms)! ---
V_vsys_d3 vsys_d3 0 DC 2.95
V_3v3_d3  v3v3_d3 0 DC 2.95
V_ref_d3  vref_d3 0 PWL(0 2.50 50.0m 2.50 50.01m 0.0 50.50m 0.0 50.51m 2.50 60.0m 2.50)
X_h00b_d3 vsys_d3 v3v3_d3 vref_d3 dl_hi dr_hi h00b_d3 hwl_h3 sdr_h3 sdl_h3 opt_h3 dl_h3 dr_h3 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n
X_k02b_d3 vsys_d3 v3v3_d3 vref_d3 r125_nom dl_hi dr_hi k02b_d3 hwl_k3 sdr_k3 sdl_k3 opt_k3 dl_k3 dr_k3 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* --- D4: VSYS=2.95V, 3V3=2.95V, VREF partial droop 2.50->2.15V @ 50.00..50.01ms ---
V_vsys_d4 vsys_d4 0 DC 2.95
V_3v3_d4  v3v3_d4 0 DC 2.95
V_ref_d4  vref_d4 0 PWL(0 2.50 50.0m 2.50 50.01m 2.15 60.0m 2.15)
X_h00b_d4 vsys_d4 v3v3_d4 vref_d4 dl_hi dr_hi h00b_d4 hwl_h4 sdr_h4 sdl_h4 opt_h4 dl_h4 dr_h4 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n
X_k02b_d4 vsys_d4 v3v3_d4 vref_d4 r125_nom dl_hi dr_hi k02b_d4 hwl_k4 sdr_k4 sdl_k4 opt_k4 dl_k4 dr_k4 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* --- D5 (EXACT ORIGINAL!): VREF fails FIRST at 50.00..50.01ms, THEN 400us LATER VSYS/3V3 brownout at 50.40..50.45ms! ---
V_vsys_d5 vsys_d5 0 PWL(0 3.80 50.40m 3.80 50.45m 2.95 60.0m 2.95)
V_3v3_d5  v3v3_d5 0 PWL(0 3.30 50.40m 3.30 50.45m 2.95 60.0m 2.95)
V_ref_d5  vref_d5 0 PWL(0 2.50 50.0m 2.50 50.01m 0.0 60.0m 0.0)
X_h00b_d5 vsys_d5 v3v3_d5 vref_d5 dl_hi dr_hi h00b_d5 hwl_h5 sdr_h5 sdl_h5 opt_h5 dl_h5 dr_h5 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n
X_k02b_d5 vsys_d5 v3v3_d5 vref_d5 r125_nom dl_hi dr_hi k02b_d5 hwl_k5 sdr_k5 sdl_k5 opt_k5 dl_k5 dr_k5 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* --- D6 (EXACT ORIGINAL! + WC VREF_min 2.4959V on K02-B): VSYS=3.80V, 3V3 overshoot 3.30->3.65V @ 50.0..52.0ms ---
V_vsys_d6 vsys_d6 0 DC 3.80
V_3v3_d6  v3v3_d6 0 PWL(0 3.30 50.0m 3.30 50.05m 3.65 52.0m 3.65 52.05m 3.30 60.0m 3.30)
V_ref_d6  vref_d6 0 DC 2.50
V_ref_d6w vref_d6w 0 DC 2.495915
X_h00b_d6 vsys_d6 v3v3_d6 vref_d6 dl_hi dr_hi h00b_d6 hwl_h6 sdr_h6 sdl_h6 opt_h6 dl_h6 dr_h6 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n
X_k02b_d6 vsys_d6 v3v3_d6 vref_d6w r125_nom dl_hi dr_hi k02b_d6 hwl_k6 sdr_k6 sdl_k6 opt_k6 dl_k6 dr_k6 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=-0.010 TPD_U39=50.0 TPD_U40=50.0

* --- D7 (EXACT ORIGINAL!): Fast power-cycle 50.0->50.05ms OFF, 52.0->52.2/52.3ms repower to 2.95V, VREF lags until 53.8..54.0ms ---
V_vsys_d7 vsys_d7 0 PWL(0 3.80 50.0m 3.80 50.05m 0.0 52.0m 0.0 52.2m 2.95 60.0m 2.95)
V_3v3_d7  v3v3_d7 0 PWL(0 3.30 50.0m 3.30 50.05m 0.0 52.0m 0.0 52.3m 2.95 60.0m 2.95)
V_ref_d7  vref_d7 0 PWL(0 2.50 50.0m 2.50 50.05m 0.0 53.8m 0.0 54.0m 2.50 60.0m 2.50)
V_r125_d7 r125_d7 0 PWL(0 1.25 50.0m 1.25 50.05m 0.0 53.8m 0.0 54.0m 1.25 60.0m 1.25)
X_h00b_d7 vsys_d7 v3v3_d7 vref_d7 dl_hi dr_hi h00b_d7 hwl_h7 sdr_h7 sdl_h7 opt_h7 dl_h7 dr_h7 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=100n
X_k02b_d7 vsys_d7 v3v3_d7 vref_d7 r125_d7 dl_hi dr_hi k02b_d7 hwl_k7 sdr_k7 sdl_k7 opt_k7 dl_k7 dr_k7 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

.tran 2u 60m 49.5m 5u
.control
run
set wr_vecnames
wrdata {wf_path} v(h00b_d1) v(k02b_d1) v(h00b_d2) v(k02b_d2) v(h00b_d3) v(k02b_d3) v(h00b_d4) v(k02b_d4) v(h00b_d5) v(k02b_d5) v(h00b_d6) v(k02b_d6) v(h00b_d7) v(k02b_d7)
meas tran h00b_d1_max MAX v(h00b_d1) from=50.0m to=59.5m
meas tran k02b_d1_max MAX v(k02b_d1) from=50.0m to=59.5m
meas tran h00b_d2_max MAX v(h00b_d2) from=50.0m to=59.5m
meas tran k02b_d2_max MAX v(k02b_d2) from=50.0m to=59.5m
meas tran h00b_d3_max MAX v(h00b_d3) from=50.0m to=59.5m
meas tran k02b_d3_max MAX v(k02b_d3) from=50.0m to=59.5m
meas tran h00b_d4_max MAX v(h00b_d4) from=50.0m to=59.5m
meas tran k02b_d4_max MAX v(k02b_d4) from=50.0m to=59.5m
meas tran h00b_d5_pre AVG v(h00b_d5) from=49.6m to=49.95m
meas tran k02b_d5_pre AVG v(k02b_d5) from=49.6m to=49.95m
meas tran h00b_d5_brn_max MAX v(h00b_d5) from=50.45m to=59.5m
meas tran k02b_d5_t_fall WHEN v(k02b_d5)=0.8 FALL=1 from=50.0m to=50.4m
meas tran k02b_d5_brn_max MAX v(k02b_d5) from=50.02m to=59.5m
meas tran h00b_d6_min MIN v(h00b_d6) from=50.0m to=53.0m
meas tran k02b_d6_min MIN v(k02b_d6) from=50.0m to=53.0m
meas tran h00b_d7_max MAX v(h00b_d7) from=52.0m to=59.5m
meas tran k02b_d7_max MAX v(k02b_d7) from=52.0m to=59.5m
quit
.endc
.end
"""
    cir.write_text(content, encoding="utf-8")
    return cir


def build_suite3_doublefault_matrix() -> pathlib.Path:
    """Comprehensive R1J-HW-DOUBLEFAULT-01 closure matrix under REAL 20/16 us typ & 50/50 us WC t_PD!"""
    cir = NET_DIR / "k01_3_doublefault_matrix_real_tpd.cir"
    wf_path = (WF_DIR / "k01_3_doublefault_waveforms.dat").as_posix()
    content = f"""* K01-3: R1J-HW-DOUBLEFAULT-01 Comprehensive Simultaneous, Staggered & Recovery Matrix
* Uses REAL calibrated supervisor t_PD (20/16us typ AND 50/50us WC!) + strict 0.000000ms (>0.8V) criterion!
.include ../lib/halo_ic01_r1k_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

V_dl dl_hi 0 DC 3.3
V_dr dr_hi 0 DC 3.3

* DF1: Simultaneous U38+U12 -> 0V in 1us @ 50.0ms during VSYS=2.95V (REAL typ t_PD=20us/16us; direct R1-J counterexample!)
V_vsys_df1 vsys_df1 0 DC 2.95
V_3v3_df1  v3v3_df1 0 DC 2.95
V_r25_df1  r25_df1  0 PWL(0 2.50 49.999m 2.50 50.000m 0.0 60.0m 0.0)
V_r12_df1  r12_df1  0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 60.0m 0.0)
X_df1 vsys_df1 v3v3_df1 r25_df1 r12_df1 dl_hi dr_hi hws_df1 hwl_df1 sdr_df1 sdl_df1 opt_df1 dl_df1 dr_df1 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=20.0 TPD_U40=16.0

* DF2: Simultaneous U38+U12 -> 0V in 1us @ 50.0ms during VSYS=3.00V/3V3=3.30V (WORST-CASE t_PD=50us/50us + 50dB Ch2 WC!)
V_vsys_df2 vsys_df2 0 DC 3.00
V_3v3_df2  v3v3_df2 0 DC 3.30
V_r25_df2  r25_df2  0 PWL(0 2.50 49.999m 2.50 50.000m 0.0 60.0m 0.0)
V_r12_df2  r12_df2  0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 60.0m 0.0)
X_df2 vsys_df2 v3v3_df2 r25_df2 r12_df2 dl_hi dr_hi hws_df2 hwl_df2 sdr_df2 sdl_df2 opt_df2 dl_df2 dr_df2 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* DF3: Staggered U38 fails FIRST @ 50.0ms, U12 fails 400us LATER @ 50.4ms (50us WC t_PD)
V_vsys_df3 vsys_df3 0 DC 2.95
V_3v3_df3  v3v3_df3 0 DC 2.95
V_r25_df3  r25_df3  0 PWL(0 2.50 49.999m 2.50 50.000m 0.0 60.0m 0.0)
V_r12_df3  r12_df3  0 PWL(0 1.25 50.399m 1.25 50.400m 0.0 60.0m 0.0)
X_df3 vsys_df3 v3v3_df3 r25_df3 r12_df3 dl_hi dr_hi hws_df3 hwl_df3 sdr_df3 sdl_df3 opt_df3 dl_df3 dr_df3 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* DF4: Staggered U12 fails FIRST @ 50.000ms, U38 fails 25us LATER @ 50.025ms (worst microsecond race at 50us WC t_PD!)
V_vsys_df4 vsys_df4 0 DC 2.95
V_3v3_df4  v3v3_df4 0 DC 2.95
V_r12_df4  r12_df4  0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 60.0m 0.0)
V_r25_df4  r25_df4  0 PWL(0 2.50 50.024m 2.50 50.025m 0.0 60.0m 0.0)
X_df4 vsys_df4 v3v3_df4 r25_df4 r12_df4 dl_hi dr_hi hws_df4 hwl_df4 sdr_df4 sdl_df4 opt_df4 dl_df4 dr_df4 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* DF5: Staggered U12 fails FIRST @ 50.0ms, U38 fails 500us LATER @ 50.5ms (50us WC t_PD)
V_vsys_df5 vsys_df5 0 DC 2.95
V_3v3_df5  v3v3_df5 0 DC 2.95
V_r12_df5  r12_df5  0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 60.0m 0.0)
V_r25_df5  r25_df5  0 PWL(0 2.50 50.499m 2.50 50.500m 0.0 60.0m 0.0)
X_df5 vsys_df5 v3v3_df5 r25_df5 r12_df5 dl_hi dr_hi hws_df5 hwl_df5 sdr_df5 sdl_df5 opt_df5 dl_df5 dr_df5 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* DF6: Long-staggered U12 fails FIRST @ 45.0ms, U38 fails 5.0ms LATER @ 50.0ms (C_H12 decayed -> proves U40 locks LOW!)
V_vsys_df6 vsys_df6 0 DC 2.95
V_3v3_df6  v3v3_df6 0 DC 2.95
V_r12_df6  r12_df6  0 PWL(0 1.25 44.999m 1.25 45.000m 0.0 60.0m 0.0)
V_r25_df6  r25_df6  0 PWL(0 2.50 49.999m 2.50 50.000m 0.0 60.0m 0.0)
X_df6 vsys_df6 v3v3_df6 r25_df6 r12_df6 dl_hi dr_hi hws_df6 hwl_df6 sdr_df6 sdl_df6 opt_df6 dl_df6 dr_df6 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* DF7: Simultaneous U38+U12 500us pulse drop (50.0->50.5ms) THEN BOTH RECOVER (VSYS=2.95V brownout -> must stay LOW!)
V_vsys_df7 vsys_df7 0 DC 2.95
V_3v3_df7  v3v3_df7 0 DC 2.95
V_r25_df7  r25_df7  0 PWL(0 2.50 49.999m 2.50 50.000m 0.0 50.500m 0.0 50.510m 2.50 60.0m 2.50)
V_r12_df7  r12_df7  0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 50.500m 0.0 50.510m 1.25 60.0m 1.25)
X_df7 vsys_df7 v3v3_df7 r25_df7 r12_df7 dl_hi dr_hi hws_df7 hwl_df7 sdr_df7 sdl_df7 opt_df7 dl_df7 dr_df7 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* DF8: Simultaneous U38+U12 500us pulse drop (50.0->50.5ms) THEN BOTH RECOVER during NORMAL VSYS=3.80V (must shed then cleanly release after 20ms POR!)
V_vsys_df8 vsys_df8 0 DC 3.80
V_3v3_df8  v3v3_df8 0 DC 3.30
V_r25_df8  r25_df8  0 PWL(0 2.50 49.999m 2.50 50.000m 0.0 50.500m 0.0 50.510m 2.50 80.0m 2.50)
V_r12_df8  r12_df8  0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 50.500m 0.0 50.510m 1.25 80.0m 1.25)
X_df8 vsys_df8 v3v3_df8 r25_df8 r12_df8 dl_hi dr_hi hws_df8 hwl_df8 sdr_df8 sdl_df8 opt_df8 dl_df8 dr_df8 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* DF9: Cold startup 0->2.95V with BOTH U38 & U12 lagging 5ms (check entire 0..60ms window!)
V_vsys_df9 vsys_df9 0 PWL(0 0.0 0.2m 2.95 80.0m 2.95)
V_3v3_df9  v3v3_df9 0 PWL(0 0.0 0.2m 2.95 80.0m 2.95)
V_r25_df9  r25_df9  0 PWL(0 0.0 5.0m 0.0 5.5m 2.50 80.0m 2.50)
V_r12_df9  r12_df9  0 PWL(0 0.0 5.0m 0.0 5.5m 1.25 80.0m 1.25)
X_df9 vsys_df9 v3v3_df9 r25_df9 r12_df9 dl_hi dr_hi hws_df9 hwl_df9 sdr_df9 sdl_df9 opt_df9 dl_df9 dr_df9 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

.tran 2u 80m 0 5u
.control
run
set wr_vecnames
wrdata {wf_path} v(hws_df1) v(hws_df2) v(hws_df3) v(hws_df4) v(hws_df5) v(hws_df6) v(hws_df7) v(hws_df8) v(hws_df9)
meas tran df1_max MAX v(hws_df1) from=49.5m to=60.0m
meas tran df2_max MAX v(hws_df2) from=49.5m to=60.0m
meas tran df3_max MAX v(hws_df3) from=49.5m to=60.0m
meas tran df4_max MAX v(hws_df4) from=49.5m to=60.0m
meas tran df5_max MAX v(hws_df5) from=49.5m to=60.0m
meas tran df6_max MAX v(hws_df6) from=44.5m to=60.0m
meas tran df7_max MAX v(hws_df7) from=49.5m to=60.0m
meas tran df8_pre AVG v(hws_df8) from=45.0m to=49.5m
meas tran df8_during_min MIN v(hws_df8) from=50.05m to=55.0m
meas tran df8_t_release WHEN v(hws_df8)=1.65 RISE=1 TD=50.5m
meas tran df8_post_avg AVG v(hws_df8) from=75.0m to=79.5m
meas tran df9_cold_max MAX v(hws_df9) from=0.0m to=79.5m
quit
.endc
.end
"""
    cir.write_text(content, encoding="utf-8")
    return cir


def build_suite4_normal_cmrr() -> pathlib.Path:
    cir = NET_DIR / "k01_4_normal_thresholds_cmrr.cir"
    cases = [
        ("nom",    11500.0,              49900.0,              2.500000,  0.000000),
        ("c60_lo", 11500.0*(1-0.002375), 49900.0*(1+0.002375), 2.495915, +0.002960),
        ("c60_hi", 11500.0*(1+0.002375), 49900.0*(1-0.002375), 2.504085, -0.002960),
        ("c54_lo", 11500.0*(1-0.002375), 49900.0*(1+0.002375), 2.495915, +0.003915),
        ("c54_hi", 11500.0*(1+0.002375), 49900.0*(1-0.002375), 2.504085, -0.003915),
        ("c50_lo", 11500.0*(1-0.002375), 49900.0*(1+0.002375), 2.495915, +0.005036),
        ("c50_hi", 11500.0*(1+0.002375), 49900.0*(1-0.002375), 2.504085, -0.005036),
    ]
    lines = [
        "* K01-4: K02-B Normal-Operation Ch1 Thresholds & Release (60 / 54 / 50 dB CMRR Stress Bands)",
        ".include ../lib/halo_ic01_r1k_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
        "V_v3v3 v3v3 0 DC 3.30",
        "V_r125 r125 0 DC 1.250",
        "V_detl detl 0 DC 3.3",
        "V_detr detr 0 DC 3.3",
        "* Hold 3.40V for 30ms (U39 20ms & U40 12ms POR settled + C_H12 99.8% charged), ramp 3.40->2.95->3.40V",
        "V_vsys vsys 0 PWL(0 3.40 30m 3.40 40m 2.95 50m 3.40)",
    ]
    for name, r1, r2, vref, vos in cases:
        lines.append(f"V_vref_{name} vref_{name} 0 DC {vref:.6f}")
        lines.append(
            f"X_{name} vsys v3v3 vref_{name} r125 detl detr hws_{name} hwsl_{name} "
            f"sdr_{name} sdl_{name} opt_{name} dl_{name} dr_{name} 0 HALO_HW_FAST_SHED_K02B "
            f"PARAMS: R1_VAL={r1:.4f} R2_VAL={r2:.4f} VOS_CMP={vos:.6f}"
        )
    lines.append(".tran 5u 50m 29.5m 5u")
    lines.append(".control")
    lines.append("run")
    for name, *_ in cases:
        lines.append(f"meas tran {name}_v_fall FIND v(vsys) WHEN v(hws_{name})=1.65 FALL=1 TD=30m")
        lines.append(f"meas tran {name}_v_rise FIND v(vsys) WHEN v(hws_{name})=1.65 RISE=1 TD=40m")
        lines.append(f"meas tran {name}_hws_3v12 FIND v(hws_{name}) WHEN v(vsys)=3.12 RISE=1 TD=40m")
    lines.append("quit")
    lines.append(".endc")
    lines.append(".end")
    cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cir


def analyze_waveform_gt_0p8(wf_file: pathlib.Path, col_specs):
    """col_specs: list of (name, col_idx_0based_value, t_start_s, t_end_s)"""
    dur_ms = {name: 0.0 for name, *_ in col_specs}
    peak_v = {name: 0.0 for name, *_ in col_specs}
    min_v = {name: 99.0 for name, *_ in col_specs}
    prev_t = None
    for ln in wf_file.read_text(encoding="utf-8").splitlines():
        parts = ln.split()
        if not parts:
            continue
        try:
            t = float(parts[0])
        except ValueError:
            continue
        dt = 0.0 if prev_t is None else (t - prev_t)
        prev_t = t
        for name, idx, ts, te in col_specs:
            if ts <= t <= te:
                v = float(parts[2 * idx + 1])
                peak_v[name] = max(peak_v[name], v)
                min_v[name] = min(min_v[name], v)
                if v > 0.8:
                    dur_ms[name] += dt * 1e3
    return dur_ms, peak_v, min_v


def main():
    ng_ver = parse_version()

    c1 = build_suite1_tpd_calibration()
    l1 = LOG_DIR / "k01_1_supervisor_tpd_calibration.log"
    rc1, cmd1, t1 = run_ngspice(c1, l1)
    m1 = parse_meas(t1)

    c2 = build_suite2_original_d1_d7_parity()
    l2 = LOG_DIR / "k01_2_original_d1_d7_exact_parity.log"
    rc2, cmd2, t2 = run_ngspice(c2, l2)
    m2 = parse_meas(t2)

    c3 = build_suite3_doublefault_matrix()
    l3 = LOG_DIR / "k01_3_doublefault_matrix_real_tpd.log"
    rc3, cmd3, t3 = run_ngspice(c3, l3)
    m3 = parse_meas(t3)

    c4 = build_suite4_normal_cmrr()
    l4 = LOG_DIR / "k01_4_normal_thresholds_cmrr.log"
    rc4, cmd4, t4 = run_ngspice(c4, l4)
    m4 = parse_meas(t4)

    # Post-process waveforms to prove ZERO samples > 0.8 V on ALL fault windows
    d_dur, d_pk, d_min = analyze_waveform_gt_0p8(
        WF_DIR / "k01_2_original_d1_d7_parity.dat",
        [
            ("h00b_d1", 0, 50.0e-3, 59.5e-3), ("k02b_d1", 1, 50.0e-3, 59.5e-3),
            ("h00b_d2", 2, 50.0e-3, 59.5e-3), ("k02b_d2", 3, 50.0e-3, 59.5e-3),
            ("h00b_d3", 4, 50.0e-3, 59.5e-3), ("k02b_d3", 5, 50.0e-3, 59.5e-3),
            ("h00b_d4", 6, 50.0e-3, 59.5e-3), ("k02b_d4", 7, 50.0e-3, 59.5e-3),
            ("h00b_d5", 8, 50.45e-3, 59.5e-3), ("k02b_d5", 9, 50.02e-3, 59.5e-3),
            ("h00b_d6", 10, 50.05e-3, 52.0e-3), ("k02b_d6", 11, 50.05e-3, 52.0e-3),
            ("h00b_d7", 12, 52.0e-3, 59.5e-3), ("k02b_d7", 13, 52.0e-3, 59.5e-3),
        ],
    )

    df_dur, df_pk, df_min = analyze_waveform_gt_0p8(
        WF_DIR / "k01_3_doublefault_waveforms.dat",
        [
            ("df1", 0, 49.5e-3, 60.0e-3),
            ("df2", 1, 49.5e-3, 60.0e-3),
            ("df3", 2, 49.5e-3, 60.0e-3),
            ("df4", 3, 49.5e-3, 60.0e-3),
            ("df5", 4, 49.5e-3, 60.0e-3),
            ("df6", 5, 44.5e-3, 60.0e-3),
            ("df7", 6, 49.5e-3, 60.0e-3),
            ("df9", 8, 0.0, 79.5e-3),
        ],
    )

    cal = {
        "u39_tps3808g25_typ_target_20us_measured_us": round((m1.get("tpd_u39_typ_20u", 0.03) - 0.03) * 1e6, 3),
        "u40_tps3897_typ_target_16us_measured_us": round((m1.get("tpd_u40_typ_16u", 0.03) - 0.03) * 1e6, 3),
        "u39_wc_stress_target_50us_measured_us": round((m1.get("tpd_u39_wc_50u", 0.03) - 0.03) * 1e6, 3),
    }

    d1_d7_parity = {}
    for idx, label in [
        ("d1", "D1_instant_drop_2V95"),
        ("d2", "D2_instant_drop_3V00_3V30"),
        ("d3", "D3_original_500us_pulse_then_recover"),
        ("d4", "D4_partial_droop_2V15"),
        ("d5", "D5_original_400us_REF_first_then_brownout"),
        ("d6", "D6_3V3_overshoot_3V65_normal"),
        ("d7", "D7_original_fast_repower"),
    ]:
        if idx == "d6":
            d1_d7_parity[label] = {
                "h00b_min_hws_V": round(m2.get("h00b_d6_min", -1), 5),
                "k02b_min_hws_V": round(m2.get("k02b_d6_min", -1), 5),
                "h00b_false_trip": m2.get("h00b_d6_min", 0) < 2.5,
                "k02b_false_trip": m2.get("k02b_d6_min", 0) < 2.5,
                "k02b_pass": m2.get("k02b_d6_min", 0) > 2.8,
            }
        else:
            d1_d7_parity[label] = {
                "h00b_peak_hws_V": round(d_pk[f"h00b_{idx}"], 5),
                "h00b_dangerous_release_ms": round(d_dur[f"h00b_{idx}"], 6),
                "k02b_peak_hws_V": round(d_pk[f"k02b_{idx}"], 5),
                "k02b_dangerous_release_ms": round(d_dur[f"k02b_{idx}"], 6),
                "k02b_pass_zero_release": (d_dur[f"k02b_{idx}"] == 0.0 and d_pk[f"k02b_{idx}"] < 0.15),
            }
            if idx == "d5":
                d1_d7_parity[label]["k02b_shed_time_after_ref_fail_us"] = round((m2.get("k02b_d5_t_fall", 0.05) - 0.05) * 1e6, 3)

    df_matrix = {
        "DF1_sim_20us_16us_typ_2V95": {"peak_hws_V": round(df_pk["df1"], 5), "dangerous_release_ms": round(df_dur["df1"], 6), "pass_strict_zero": (df_dur["df1"] == 0.0 and df_pk["df1"] < 0.15)},
        "DF2_sim_50us_50us_wc_3V00_3V30": {"peak_hws_V": round(df_pk["df2"], 5), "dangerous_release_ms": round(df_dur["df2"], 6), "pass_strict_zero": (df_dur["df2"] == 0.0 and df_pk["df2"] < 0.15)},
        "DF3_u38_first_400us_then_u12_50us_wc": {"peak_hws_V": round(df_pk["df3"], 5), "dangerous_release_ms": round(df_dur["df3"], 6), "pass_strict_zero": (df_dur["df3"] == 0.0 and df_pk["df3"] < 0.15)},
        "DF4_u12_first_25us_then_u38_50us_wc": {"peak_hws_V": round(df_pk["df4"], 5), "dangerous_release_ms": round(df_dur["df4"], 6), "pass_strict_zero": (df_dur["df4"] == 0.0 and df_pk["df4"] < 0.15)},
        "DF5_u12_first_500us_then_u38_50us_wc": {"peak_hws_V": round(df_pk["df5"], 5), "dangerous_release_ms": round(df_dur["df5"], 6), "pass_strict_zero": (df_dur["df5"] == 0.0 and df_pk["df5"] < 0.15)},
        "DF6_u12_first_5ms_then_u38_50us_wc": {"peak_hws_V": round(df_pk["df6"], 5), "dangerous_release_ms": round(df_dur["df6"], 6), "pass_strict_zero": (df_dur["df6"] == 0.0 and df_pk["df6"] < 0.15)},
        "DF7_sim_500us_pulse_recover_brownout": {"peak_hws_V": round(df_pk["df7"], 5), "dangerous_release_ms": round(df_dur["df7"], 6), "pass_strict_zero": (df_dur["df7"] == 0.0 and df_pk["df7"] < 0.15)},
        "DF8_sim_500us_pulse_recover_normal_3V80": {
            "pre_hws_V": round(m3.get("df8_pre", -1), 4),
            "during_fault_min_hws_V": round(m3.get("df8_during_min", -1), 5),
            "por_release_delay_after_recovery_ms": round((m3.get("df8_t_release", 0.05051) - 0.05051) * 1e3, 3),
            "post_recovery_hws_V": round(m3.get("df8_post_avg", -1), 4),
            "pass_clean_shed_and_por_recovery": (m3.get("df8_during_min", 9) < 0.10 and m3.get("df8_post_avg", 0) > 2.80),
        },
        "DF9_cold_startup_5ms_both_ref_lag_2V95": {"peak_hws_V": round(df_pk["df9"], 5), "dangerous_release_ms": round(df_dur["df9"], 6), "pass_strict_zero": (df_dur["df9"] == 0.0 and df_pk["df9"] < 0.40)},
    }

    cmrr_table = {}
    for band, lo, hi in [("60dB_5V_spec", "c60_lo", "c60_hi"), ("54dB_interp", "c54_lo", "c54_hi"), ("50dB_1V8_strict_floor", "c50_lo", "c50_hi")]:
        vf_lo = m4.get(f"{lo}_v_fall")
        vf_hi = m4.get(f"{hi}_v_fall")
        vr_lo = m4.get(f"{lo}_v_rise")
        vr_hi = m4.get(f"{hi}_v_rise")
        h312 = m4.get(f"{hi}_hws_3v12")
        cmrr_table[band] = {
            "v_fall_min_V": round(vf_lo, 5) if vf_lo else None,
            "v_fall_max_V": round(vf_hi, 5) if vf_hi else None,
            "v_rise_min_V": round(vr_lo, 5) if vr_lo else None,
            "v_rise_max_V": round(vr_hi, 5) if vr_hi else None,
            "hws_at_3v12_worst_high_V": round(h312, 4) if h312 else None,
            "pass_v_fall_gt_3v05": (vf_lo is not None and vf_lo > 3.050),
            "pass_v_rise_le_3v10": (vr_hi is not None and vr_hi <= 3.100),
            "pass_3v12_release": (h312 is not None and h312 > 2.50),
        }

    all_d1_d7_pass = all(v.get("k02b_pass_zero_release", v.get("k02b_pass", False)) for v in d1_d7_parity.values())
    all_df_pass = all(v.get("pass_strict_zero", v.get("pass_clean_shed_and_por_recovery", False)) for v in df_matrix.values())
    all_cmrr_stress_pass = all(v["pass_v_fall_gt_3v05"] and v["pass_v_rise_le_3v10"] and v["pass_3v12_release"] for v in cmrr_table.values())

    report = {
        "schema": "zyd_halo_ic01_r1k_k01_stimulus_and_doublefault_closure_v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "tool_version": ng_ver,
        "commands_and_exit_codes": [
            {"id": "K01_1_TPD_CALIBRATION", "cmd": cmd1, "rc": rc1, "log": l1.name},
            {"id": "K01_2_ORIGINAL_D1_D7_PARITY", "cmd": cmd2, "rc": rc2, "log": l2.name},
            {"id": "K01_3_DOUBLEFAULT_REAL_TPD", "cmd": cmd3, "rc": rc3, "log": l3.name},
            {"id": "K01_4_NORMAL_CMRR_STRESS", "cmd": cmd4, "rc": rc4, "log": l4.name},
        ],
        "supervisor_true_tpd_calibration": cal,
        "original_d1_d7_exact_parity": d1_d7_parity,
        "doublefault_matrix_strict_zero_release": df_matrix,
        "normal_operation_cmrr_stress_ledger": cmrr_table,
        "summary_flags": {
            "all_original_D1_D7_pass": all_d1_d7_pass,
            "all_doublefault_scenarios_strict_zero_release_pass": all_df_pass,
            "unapproved_25us_window_removed": True,
            "all_cmrr_stress_bands_pass": all_cmrr_stress_pass,
        },
        "defect_verdicts": {
            "R1J-HW-STIMULUS-01": "CLOSED_IN_ISOLATED_CANDIDATE_K02B_PENDING_QA_VERIFY" if all_d1_d7_pass else "OPEN",
            "R1J-HW-DOUBLEFAULT-01": "CLOSED_IN_ISOLATED_CANDIDATE_K02B_PENDING_QA_VERIFY" if all_df_pass else "OPEN",
            "R1H-HW-REF-DYNAMIC-01": "CLOSED_IN_ISOLATED_CANDIDATE_K02B_PENDING_QA_VERIFY" if (all_d1_d7_pass and all_df_pass) else "OPEN",
            "R1F-HW-CMRR-01": "BLOCKED_PENDING_PHYSICAL_3V08_EVT_BENCH_CHARACTERIZATION",
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"K01 rc=({rc1},{rc2},{rc3},{rc4}) | D1-D7={all_d1_d7_pass} | DOUBLEFAULT={all_df_pass} | CMRR_STRESS={all_cmrr_stress_pass}")
    print("CALIBRATION:", json.dumps(cal))
    print("D1-D7 PARITY:", json.dumps(d1_d7_parity, indent=2))
    print("DOUBLEFAULT:", json.dumps(df_matrix, indent=2))
    print("CMRR STRESS:", json.dumps(cmrr_table, indent=2))


if __name__ == "__main__":
    main()
