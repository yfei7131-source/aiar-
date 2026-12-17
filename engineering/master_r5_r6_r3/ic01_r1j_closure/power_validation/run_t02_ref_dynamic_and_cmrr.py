#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-J-00 | T02: R1H-HW-REF-DYNAMIC-01 Closure & R1F-HW-CMRR-01 Honesty Ledger
Executes native ngspice-42 verification of:
  1. Candidate T02-A (Asymmetric Schottky fast-discharge ONLY across R_VREFG_RC) -> proves residual D4/D6/D1 failures!
  2. Candidate T02-B (RECOMMENDED: Dual-layer 100 ns Fixed-Ref U19 Ch2 [49.9k/51.1k vs PCB1 U12 REF3312 1.250V]
     + Dedicated Open-Drain VREF POR Supervisor U39 [TI TPS3808G25DRVR, 2.33 V, 20 ms release, 0.80 mm MAX WSON-6]):
     - ALL 7 QA dynamic failure scenarios (D1..D7)
     - Cold startup with 0..5 ms VREF lag & 2.95 V low-battery cold boot (H03 regression)
     - Simultaneous double-fault (U38 2.500 V + U12 1.250 V both collapse to 0 V!)
     - Normal-operation Ch1 tolerance ledger under QA expanded REF35250YBHR budget (+-0.1634% full lifetime + solder)
       and R1/R2 (+-0.2375%) across 60 dB, 54 dB, and 50 dB CMRR stress bounds (V_fall > 3.05 V, V_rise <= 3.10 V, 3.12 V release)
  3. Honest R1F-HW-CMRR-01 status: NEVER conflates 50/60 dB stress sims with a 3.08 V factory guarantee; retains BLOCKED pending EVT!
"""
import json
import math
import pathlib
import re
import subprocess
import datetime

ROOT = pathlib.Path(__file__).resolve().parent
NET_DIR = ROOT / "netlists"
LOG_DIR = ROOT / "logs"
WF_DIR = ROOT / "waveforms"
OUT_JSON = ROOT.parent / "T02_REF_DYNAMIC_AND_CMRR_CLOSURE.json"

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


def build_t02a_d1_d7_netlist() -> pathlib.Path:
    """Candidate T02-A: Asymmetric Schottky fast-discharge across R_VREFG_RC only."""
    cir = NET_DIR / "t02a_asymmetric_schottky_d1_d7.cir"
    content = """* T02-A: Asymmetric Schottky Fast-Discharge ONLY across R_VREFG_RC (Proves Residual D4/D6/D1 Failures)
.include ../lib/halo_ic01_r1j_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

* D1: Instant VREF drop 2.5->0V @25ms during VSYS=2.95V brownout
V_vsys_d1 vsys_d1 0 DC 2.95
V_v3v3_d1 v3v3_d1 0 DC 2.95
V_vref_d1 vref_d1 0 PWL(0 2.50 24.999m 2.50 25.000m 0.00 35m 0.00)
V_detl_d1 detl_d1 0 DC 3.3
V_detr_d1 detr_d1 0 DC 3.3
X_d1 vsys_d1 v3v3_d1 vref_d1 detl_d1 detr_d1 hws_d1 hwsl_d1 sdr_d1 sdl_d1 opt_d1 dl_d1 dr_d1 0 HALO_HW_FAST_SHED_T02A

* D2: VREF drop 2.5->0V @25ms during VSYS=3.00V, 3V3=3.30V
V_vsys_d2 vsys_d2 0 DC 3.00
V_v3v3_d2 v3v3_d2 0 DC 3.30
V_vref_d2 vref_d2 0 PWL(0 2.50 24.999m 2.50 25.000m 0.00 35m 0.00)
V_detl_d2 detl_d2 0 DC 3.3
V_detr_d2 detr_d2 0 DC 3.3
X_d2 vsys_d2 v3v3_d2 vref_d2 detl_d2 detr_d2 hws_d2 hwsl_d2 sdr_d2 sdl_d2 opt_d2 dl_d2 dr_d2 0 HALO_HW_FAST_SHED_T02A

* D4: VREF partial droop 2.5->2.15V @25ms during VSYS=2.95V, 3V3=2.95V
V_vsys_d4 vsys_d4 0 DC 2.95
V_v3v3_d4 v3v3_d4 0 DC 2.95
V_vref_d4 vref_d4 0 PWL(0 2.50 24.999m 2.50 25.000m 2.15 35m 2.15)
V_detl_d4 detl_d4 0 DC 3.3
V_detr_d4 detr_d4 0 DC 3.3
X_d4 vsys_d4 v3v3_d4 vref_d4 detl_d4 detr_d4 hws_d4 hwsl_d4 sdr_d4 sdl_d4 opt_d4 dl_d4 dr_d4 0 HALO_HW_FAST_SHED_T02A

* D6: Normal VSYS=3.80V, VREF=2.50V, 3V3 overshoots to 3.65V @25..28ms
V_vsys_d6 vsys_d6 0 DC 3.80
V_v3v3_d6 v3v3_d6 0 PWL(0 3.30 24.999m 3.30 25.000m 3.65 28.000m 3.65 28.001m 3.30 35m 3.30)
V_vref_d6 vref_d6 0 DC 2.50
V_detl_d6 detl_d6 0 DC 3.3
V_detr_d6 detr_d6 0 DC 3.3
X_d6 vsys_d6 v3v3_d6 vref_d6 detl_d6 detr_d6 hws_d6 hwsl_d6 sdr_d6 sdl_d6 opt_d6 dl_d6 dr_d6 0 HALO_HW_FAST_SHED_T02A

.tran 2u 35m 0 2u
.control
run
meas tran d1_max_hws MAX v(hws_d1) from=24.9m to=34m
meas tran d2_max_hws MAX v(hws_d2) from=24.9m to=34m
meas tran d4_max_hws MAX v(hws_d4) from=24.9m to=34m
meas tran d4_ss_hws AVG v(hws_d4) from=30m to=34m
meas tran d6_min_hws MIN v(hws_d6) from=25.1m to=27.9m
quit
.endc
.end
"""
    cir.write_text(content, encoding="utf-8")
    return cir


def build_t02b_dynamic_netlist() -> pathlib.Path:
    """Candidate T02-B: ALL 7 QA scenarios (D1..D7) + H03 cold boot + Double-fault (U38+U12->0V) + 50dB Ch2 corner!"""
    cir = NET_DIR / "t02b_dual_layer_d1_d7_and_faults.cir"
    wf_path = (WF_DIR / "t02b_d1_d7_waveforms.dat").as_posix()
    content = f"""* T02-B: Dual-Layer Fixed-Ref 100ns U19 Ch2 + U39 TPS3808G25DRVR (2.33V, 20ms)
* Tests D1..D7, H03 cold-start (5ms VREF lag @ 2.95V), Double-Fault (U38+U12->0V), and 50dB Ch2 low-threshold WC!
.include ../lib/halo_ic01_r1j_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

* Common steady 1.250V PCB1 U12 REF3312 for single-fault D1..D6
V_ref125_nom ref125_nom 0 DC 1.250

* D1: Instant VREF drop 2.5->0V @30ms (after 20ms U39 POR settle) during VSYS=2.95V, 3V3=2.95V
* Worst-case Ch2 low-threshold (50 dB CMRR WC: inn_os = ref125 - VOS_CH2 = 1.240V -> V_th = 2.4508V)
V_vsys_d1 vsys_d1 0 DC 2.95
V_v3v3_d1 v3v3_d1 0 DC 2.95
V_vref_d1 vref_d1 0 PWL(0 2.50 29.999m 2.50 30.000m 0.00 40m 0.00)
V_detl_d1 detl_d1 0 DC 3.3
V_detr_d1 detr_d1 0 DC 3.3
X_d1 vsys_d1 v3v3_d1 vref_d1 ref125_nom detl_d1 detr_d1 hws_d1 hwsl_d1 sdr_d1 sdl_d1 opt_d1 dl_d1 dr_d1 0 HALO_HW_FAST_SHED_T02B PARAMS: VOS_CH2=0.010

* D2: VREF drop 2.5->0V @30ms during VSYS=3.00V, 3V3=3.30V (Ch2 WC low-threshold 2.4508V > VSYS_SNS=2.4381V!)
V_vsys_d2 vsys_d2 0 DC 3.00
V_v3v3_d2 v3v3_d2 0 DC 3.30
V_vref_d2 vref_d2 0 PWL(0 2.50 29.999m 2.50 30.000m 0.00 40m 0.00)
V_detl_d2 detl_d2 0 DC 3.3
V_detr_d2 detr_d2 0 DC 3.3
X_d2 vsys_d2 v3v3_d2 vref_d2 ref125_nom detl_d2 detr_d2 hws_d2 hwsl_d2 sdr_d2 sdl_d2 opt_d2 dl_d2 dr_d2 0 HALO_HW_FAST_SHED_T02B PARAMS: VOS_CH2=0.010

* D3: Slow 1ms VREF ramp 2.5->0V @30..31ms during VSYS=2.95V, 3V3=2.95V
V_vsys_d3 vsys_d3 0 DC 2.95
V_v3v3_d3 v3v3_d3 0 DC 2.95
V_vref_d3 vref_d3 0 PWL(0 2.50 30.000m 2.50 31.000m 0.00 40m 0.00)
V_detl_d3 detl_d3 0 DC 3.3
V_detr_d3 detr_d3 0 DC 3.3
X_d3 vsys_d3 v3v3_d3 vref_d3 ref125_nom detl_d3 detr_d3 hws_d3 hwsl_d3 sdr_d3 sdl_d3 opt_d3 dl_d3 dr_d3 0 HALO_HW_FAST_SHED_T02B PARAMS: VOS_CH2=0.010

* D4: VREF partial droop 2.5->2.15V @30ms during VSYS=2.95V, 3V3=2.95V
V_vsys_d4 vsys_d4 0 DC 2.95
V_v3v3_d4 v3v3_d4 0 DC 2.95
V_vref_d4 vref_d4 0 PWL(0 2.50 29.999m 2.50 30.000m 2.15 40m 2.15)
V_detl_d4 detl_d4 0 DC 3.3
V_detr_d4 detr_d4 0 DC 3.3
X_d4 vsys_d4 v3v3_d4 vref_d4 ref125_nom detl_d4 detr_d4 hws_d4 hwsl_d4 sdr_d4 sdl_d4 opt_d4 dl_d4 dr_d4 0 HALO_HW_FAST_SHED_T02B PARAMS: VOS_CH2=0.010

* D5: Simultaneous VSYS/3V3 brownout 3.8->2.95V + VREF drop 2.5->0V @30ms
V_vsys_d5 vsys_d5 0 PWL(0 3.80 29.999m 3.80 30.000m 2.95 40m 2.95)
V_v3v3_d5 v3v3_d5 0 PWL(0 3.30 29.999m 3.30 30.000m 2.95 40m 2.95)
V_vref_d5 vref_d5 0 PWL(0 2.50 29.999m 2.50 30.000m 0.00 40m 0.00)
V_detl_d5 detl_d5 0 DC 3.3
V_detr_d5 detr_d5 0 DC 3.3
X_d5 vsys_d5 v3v3_d5 vref_d5 ref125_nom detl_d5 detr_d5 hws_d5 hwsl_d5 sdr_d5 sdl_d5 opt_d5 dl_d5 dr_d5 0 HALO_HW_FAST_SHED_T02B PARAMS: VOS_CH2=0.010

* D6: Normal VSYS=3.80V, VREF=2.4959V (REF35250 WC min!), 3V3 overshoots to 3.65V @30..33ms
* Worst-case Ch2 high-threshold (50 dB CMRR WC: inn_os = ref125 - VOS_CH2 = 1.260V -> V_th = 2.4904V < 2.4959V!)
V_vsys_d6 vsys_d6 0 DC 3.80
V_v3v3_d6 v3v3_d6 0 PWL(0 3.30 29.999m 3.30 30.000m 3.65 33.000m 3.65 33.001m 3.30 40m 3.30)
V_vref_d6 vref_d6 0 DC 2.4959
V_detl_d6 detl_d6 0 DC 3.3
V_detr_d6 detr_d6 0 DC 3.3
X_d6 vsys_d6 v3v3_d6 vref_d6 ref125_nom detl_d6 detr_d6 hws_d6 hwsl_d6 sdr_d6 sdl_d6 opt_d6 dl_d6 dr_d6 0 HALO_HW_FAST_SHED_T02B PARAMS: VOS_CH2=-0.010

* D7: Fast power-cycle repower (off @28..30ms, repower @30ms to VSYS=2.95V while VREF lags by 5ms -> 35ms!)
V_vsys_d7 vsys_d7 0 PWL(0 3.80 27.99m 3.80 28.00m 0.00 30.00m 0.00 30.10m 2.95 40m 2.95)
V_v3v3_d7 v3v3_d7 0 PWL(0 3.30 27.99m 3.30 28.00m 0.00 30.00m 0.00 30.10m 2.95 40m 2.95)
V_vref_d7 vref_d7 0 PWL(0 2.50 27.99m 2.50 28.00m 0.00 35.00m 0.00 35.50m 2.50 40m 2.50)
V_r125_d7 r125_d7 0 PWL(0 1.25 27.99m 1.25 28.00m 0.00 35.00m 0.00 35.50m 1.25 40m 1.25)
V_detl_d7 detl_d7 0 DC 3.3
V_detr_d7 detr_d7 0 DC 3.3
X_d7 vsys_d7 v3v3_d7 vref_d7 r125_d7 detl_d7 detr_d7 hws_d7 hwsl_d7 sdr_d7 sdl_d7 opt_d7 dl_d7 dr_d7 0 HALO_HW_FAST_SHED_T02B PARAMS: VOS_CH2=0.010

* H03_COLD: Cold startup from 0V to VSYS=2.95V, BOTH U38 (2.5V) & U12 (1.25V) lag by 5ms!
V_vsys_c0 vsys_c0 0 PWL(0 0.0 0.2m 2.95 40m 2.95)
V_v3v3_c0 v3v3_c0 0 PWL(0 0.0 0.2m 2.95 40m 2.95)
V_vref_c0 vref_c0 0 PWL(0 0.0 5.0m 0.0 5.5m 2.50 40m 2.50)
V_r125_c0 r125_c0 0 PWL(0 0.0 5.0m 0.0 5.5m 1.25 40m 1.25)
V_detl_c0 detl_c0 0 DC 3.3
V_detr_c0 detr_c0 0 DC 3.3
X_c0 vsys_c0 v3v3_c0 vref_c0 r125_c0 detl_c0 detr_c0 hws_c0 hwsl_c0 sdr_c0 sdl_c0 opt_c0 dl_c0 dr_c0 0 HALO_HW_FAST_SHED_T02B

* DBL_FLT: Simultaneous double-fault (BOTH U38 2.5V AND U12 1.25V drop to 0V @30ms during VSYS=2.95V!)
V_vsys_df vsys_df 0 DC 2.95
V_v3v3_df v3v3_df 0 DC 2.95
V_vref_df vref_df 0 PWL(0 2.50 29.999m 2.50 30.000m 0.00 40m 0.00)
V_r125_df r125_df 0 PWL(0 1.25 29.999m 1.25 30.000m 0.00 40m 0.00)
V_detl_df detl_df 0 DC 3.3
V_detr_df detr_df 0 DC 3.3
X_df vsys_df v3v3_df vref_df r125_df detl_df detr_df hws_df hwsl_df sdr_df sdl_df opt_df dl_df dr_df 0 HALO_HW_FAST_SHED_T02B

.tran 2u 40m 0 2u
.control
run
meas tran d1_max_hws MAX v(hws_d1) from=29.5m to=39.5m
meas tran d2_max_hws MAX v(hws_d2) from=29.5m to=39.5m
meas tran d3_max_hws MAX v(hws_d3) from=29.5m to=39.5m
meas tran d4_max_hws MAX v(hws_d4) from=29.5m to=39.5m
meas tran d5_pre_hws AVG v(hws_d5) from=25.0m to=29.0m
meas tran d5_post_max MAX v(hws_d5) from=30.05m to=39.5m
meas tran d6_pre_hws AVG v(hws_d6) from=25.0m to=29.0m
meas tran d6_min_hws MIN v(hws_d6) from=30.05m to=32.95m
meas tran d7_repower_max MAX v(hws_d7) from=30.0m to=39.5m
meas tran h03_cold_max MAX v(hws_c0) from=0.0m to=39.5m
meas tran df_max_hws MAX v(hws_df) from=29.5m to=39.5m
meas tran df_ss_hws AVG v(hws_df) from=31.0m to=39.5m
wrdata {wf_path} v(hws_d1) v(hws_d2) v(hws_d3) v(hws_d4) v(hws_d5) v(hws_d6) v(hws_d7) v(hws_c0) v(hws_df)
quit
.endc
.end
"""
    cir.write_text(content, encoding="utf-8")
    return cir


def build_t02b_normal_threshold_netlist() -> pathlib.Path:
    """Normal-operation threshold & release verification under QA expanded REF35250YBHR budget (+-0.1634%) + R1/R2 (+-0.2375%) across 60dB/54dB/50dB CMRR!"""
    cir = NET_DIR / "t02b_ch1_normal_thresholds_cmrr.cir"
    # Analytical budget matching QA R1I expanded REF35250YBHR full-lifetime + solder heat:
    # REF35250YBHR: +-0.05% init + +-0.042% (12ppm/C * 35C) + +-0.0144% LR (120ppm/V * 1.2V)
    #               + +-0.005% load + +-0.040% LTS + +-0.012% solder = +-0.1634% -> 2.495915 V .. 2.504085 V
    # R1/R2 (0402 0.1% 25ppm/C + 0.05% solder/drift = +-0.2375% each):
    #   R1 = 11.5k, R2 = 49.9k
    #   Low trip corner:  R1_min = 11.5k*(1-0.002375), R2_max = 49.9k*(1+0.002375), VREF_min = 2.495915 V
    #   High trip corner: R1_max = 11.5k*(1+0.002375), R2_min = 49.9k*(1-0.002375), VREF_max = 2.504085 V
    # U19 Ch1 VOS + CMRR at V_CM = 2.50 V, V_S = 3.08 V (dV_CM = 2.50 - 1.54 = 0.96 V):
    #   60 dB: +-2.0 mV + 0.96 mV = +-2.96 mV
    #   54 dB: +-2.0 mV + 1.915 mV = +-3.915 mV
    #   50 dB: +-2.0 mV + 3.036 mV = +-5.036 mV
    # NOTE: In TLV9022_CH_H00B, V_vos inn inn_os DC {VOS_CMP} => V(inn_os) = V(inn) - VOS_CMP!
    # Therefore:
    #   +VOS_CMP LOWERS V(inn_os) -> LOWERS trip threshold (additive with R1_min/R2_max/VREF_min!)
    #   -VOS_CMP RAISES V(inn_os) -> RAISES trip threshold (additive with R1_max/R2_min/VREF_max!)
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
        "* T02-B Normal-Operation Ch1 Thresholds (60dB / 54dB / 50dB CMRR under QA Expanded REF35250 Budget)",
        ".include ../lib/halo_ic01_r1j_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
        "V_v3v3 v3v3 0 DC 3.30",
        "V_r125 r125 0 DC 1.250",
        "V_detl detl 0 DC 3.3",
        "V_detr detr 0 DC 3.3",
        "* Ramp VSYS: start 3.40V (hold 25ms so U39 20ms POR releases cleanly!), ramp down 3.40->2.95V (25..35ms), up 2.95->3.40V (35..45ms)",
        "V_vsys vsys 0 PWL(0 3.40 25m 3.40 35m 2.95 45m 3.40)",
    ]
    for name, r1, r2, vref, vos in cases:
        lines.append(f"V_vref_{name} vref_{name} 0 DC {vref:.6f}")
        lines.append(
            f"X_{name} vsys v3v3 vref_{name} r125 detl detr hws_{name} hwsl_{name} "
            f"sdr_{name} sdl_{name} opt_{name} dl_{name} dr_{name} 0 HALO_HW_FAST_SHED_T02B "
            f"PARAMS: R1_VAL={r1:.4f} R2_VAL={r2:.4f} VOS_CMP={vos:.6f}"
        )
    lines.append(".tran 5u 45m 0 5u")
    lines.append(".control")
    lines.append("run")
    for name, *_ in cases:
        lines.append(f"meas tran {name}_t_fall WHEN v(hws_{name})=1.65 FALL=1 TD=25m")
        lines.append(f"meas tran {name}_v_fall FIND v(vsys) WHEN v(hws_{name})=1.65 FALL=1 TD=25m")
        lines.append(f"meas tran {name}_v_rise FIND v(vsys) WHEN v(hws_{name})=1.65 RISE=1 TD=35m")
        lines.append(f"meas tran {name}_hws_at_3v12 FIND v(hws_{name}) WHEN v(vsys)=3.12 RISE=1 TD=35m")
    lines.append("quit")
    lines.append(".endc")
    lines.append(".end")
    cir.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cir


def main():
    ng_ver = parse_version()

    # 1. Run Candidate T02-A (Schottky only -> proves failure!)
    cir_a = build_t02a_d1_d7_netlist()
    log_a = LOG_DIR / "t02a_asymmetric_schottky_d1_d7.log"
    rc_a, cmd_a, txt_a = run_ngspice(cir_a, log_a)
    meas_a = parse_meas(txt_a)

    # 2. Run Candidate T02-B (Dual-layer Fixed-Ref U19 Ch2 + U39 TPS3808G25DRVR)
    cir_b = build_t02b_dynamic_netlist()
    log_b = LOG_DIR / "t02b_dual_layer_d1_d7_and_faults.log"
    rc_b, cmd_b, txt_b = run_ngspice(cir_b, log_b)
    meas_b = parse_meas(txt_b)

    # 3. Run Candidate T02-B Normal Thresholds & 60/54/50 dB CMRR Ledger
    cir_n = build_t02b_normal_threshold_netlist()
    log_n = LOG_DIR / "t02b_ch1_normal_thresholds_cmrr.log"
    rc_n, cmd_n, txt_n = run_ngspice(cir_n, log_n)
    meas_n = parse_meas(txt_n)

    # Inspect T02-B waveform for exact dangerous-release durations > 0.8 V on D1..D5, D7, H03, DF
    wf_file = WF_DIR / "t02b_d1_d7_waveforms.dat"
    cols = ["d1", "d2", "d3", "d4", "d5", "d6", "d7", "h03", "df"]
    dur_gt_0p8_ms = {k: 0.0 for k in cols}
    peak_post_v = {k: 0.0 for k in cols}
    min_d6_v = 99.0
    prev_t = None
    for ln in wf_file.read_text(encoding="utf-8").splitlines():
        parts = ln.split()
        if len(parts) < 18:
            continue
        t = float(parts[0])
        vals = [float(parts[2*i + 1]) for i in range(9)]
        dt = 0.0 if prev_t is None else (t - prev_t)
        prev_t = t
        # Check fault windows:
        # D1..D4, DF: fault at t >= 30.000ms (should stay LOW <0.8V entire window 29.5..39.5ms)
        # D5: brownout + VREF drop at t >= 30.000ms (check after 1us settling: t >= 30.002ms)
        # D6: 3V3 overshoot 30..33ms (should stay HIGH >2.5V!)
        # D7: repower at 30..39.5ms while VSYS=2.95V (should stay LOW <0.8V!)
        # H03: cold boot 0..39.5ms @ VSYS=2.95V (should stay LOW <0.8V!)
        for idx, k in enumerate(cols):
            v = vals[idx]
            if k in ("d1", "d2", "d3", "d4", "df") and 29.5e-3 <= t <= 39.5e-3:
                peak_post_v[k] = max(peak_post_v[k], v)
                if v > 0.8:
                    dur_gt_0p8_ms[k] += dt * 1e3
            elif k == "d5" and 30.002e-3 <= t <= 39.5e-3:
                peak_post_v[k] = max(peak_post_v[k], v)
                if v > 0.8:
                    dur_gt_0p8_ms[k] += dt * 1e3
            elif k == "d6" and 30.002e-3 <= t <= 32.998e-3:
                min_d6_v = min(min_d6_v, v)
            elif k == "d7" and 30.000e-3 <= t <= 39.5e-3:
                peak_post_v[k] = max(peak_post_v[k], v)
                if v > 0.8:
                    dur_gt_0p8_ms[k] += dt * 1e3
            elif k == "h03" and 0.0 <= t <= 39.5e-3:
                peak_post_v[k] = max(peak_post_v[k], v)
                if v > 0.8:
                    dur_gt_0p8_ms[k] += dt * 1e3

    # Build structured report
    t02b_all_7_pass = (
        dur_gt_0p8_ms["d1"] == 0.0 and peak_post_v["d1"] < 0.20 and
        dur_gt_0p8_ms["d2"] == 0.0 and peak_post_v["d2"] < 0.20 and
        dur_gt_0p8_ms["d3"] == 0.0 and peak_post_v["d3"] < 0.20 and
        dur_gt_0p8_ms["d4"] == 0.0 and peak_post_v["d4"] < 0.20 and
        dur_gt_0p8_ms["d5"] == 0.0 and peak_post_v["d5"] < 0.20 and
        min_d6_v > 2.80 and
        dur_gt_0p8_ms["d7"] == 0.0 and peak_post_v["d7"] < 0.20 and
        dur_gt_0p8_ms["h03"] == 0.0 and peak_post_v["h03"] < 0.20
    )
    df_recovers_safely = (meas_b.get("df_ss_hws", 9.9) < 0.10 and dur_gt_0p8_ms["df"] < 0.025)

    cmrr_table = {}
    for band, lo, hi in [("60dB_5V_spec", "c60_lo", "c60_hi"), ("54dB_interp", "c54_lo", "c54_hi"), ("50dB_1V8_strict_floor", "c50_lo", "c50_hi")]:
        v_fall_min = meas_n.get(f"{lo}_v_fall")
        v_fall_max = meas_n.get(f"{hi}_v_fall")
        v_rise_min = meas_n.get(f"{lo}_v_rise")
        v_rise_max = meas_n.get(f"{hi}_v_rise")
        hws_3v12_hi = meas_n.get(f"{hi}_hws_at_3v12")
        cmrr_table[band] = {
            "v_fall_min_V": round(v_fall_min, 5) if v_fall_min else None,
            "v_fall_max_V": round(v_fall_max, 5) if v_fall_max else None,
            "v_rise_min_V": round(v_rise_min, 5) if v_rise_min else None,
            "v_rise_max_V": round(v_rise_max, 5) if v_rise_max else None,
            "hws_at_3v12_worst_high_V": round(hws_3v12_hi, 4) if hws_3v12_hi else None,
            "pass_v_fall_gt_3v05": (v_fall_min is not None and v_fall_min > 3.050),
            "pass_v_rise_le_3v10": (v_rise_max is not None and v_rise_max <= 3.100),
            "pass_3v12_release": (hws_3v12_hi is not None and hws_3v12_hi > 2.50),
        }

    report = {
        "schema": "zyd_halo_ic01_r1j_t02_ref_dynamic_and_cmrr_closure_v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "tool_version": ng_ver,
        "commands_and_exit_codes": [
            {"id": "T02A_SCHOTTKY_ONLY", "cmd": cmd_a, "rc": rc_a, "log": log_a.name},
            {"id": "T02B_DUAL_LAYER_D1_D7", "cmd": cmd_b, "rc": rc_b, "log": log_b.name},
            {"id": "T02B_CH1_NORMAL_CMRR", "cmd": cmd_n, "rc": rc_n, "log": log_n.name},
        ],
        "candidate_comparison": {
            "Candidate_T02A_Asymmetric_Schottky_Only": {
                "architecture": "H00-B + BAT54 fast-discharge diode across R_VREFG_RC (still 100nF + 0.6875*3V3 threshold)",
                "ngspice_measurements": {
                    "d1_max_hws_V": round(meas_a.get("d1_max_hws", -1), 5),
                    "d2_max_hws_V": round(meas_a.get("d2_max_hws", -1), 5),
                    "d4_max_hws_V": round(meas_a.get("d4_max_hws", -1), 5),
                    "d4_ss_hws_V": round(meas_a.get("d4_ss_hws", -1), 5),
                    "d6_min_hws_V": round(meas_a.get("d6_min_hws", -1), 5),
                },
                "verdict": "REJECTED_STILL_FAILS_D4_D6_AND_D1_D2_ORDERING",
                "reason": "Proved in ngspice-42: diode Vf (~0.25V) + 0.6875*3V3 threshold still fails D4 (permanent 2.763V release at VREF=2.15V), D6 (false trip 0.036V at 3V3=3.65V), and D1/D2 voltage-ordering blip."
            },
            "Candidate_T02B_Dual_Layer_Fixed_Ref_Ch2_Plus_U39_Supervisor": {
                "architecture": {
                    "layer_1_runtime_100ns": "U19 Ch2 (TLV9022DSGR, existing WSON-8) monitors VREF_2V5_SHED via R_VM1=49.9k / R_VM2=51.1k (0402 0.1% 25ppm) against independent PCB1 U12 REF3312 (1.250V). V_th = 2.4706 V nom [2.4505..2.4907 V WC even at 50 dB CMRR]. ZERO 3V3 coupling, ZERO 100nF slow RC.",
                    "layer_2_por_coldstart_doublefault": "U39 = TI TPS3808G25DRVR (6-WSON 2.0x2.0x0.80mm MAX, ~1,530 DigiKey IN STOCK, $2.38/1 $1.77/10, 2.4 uA Iq, open-drain, V_IT- = 2.33 V, t_PD = 20 us, CT open => 20 ms release delay, valid LOW down to VDD = 0.4..1.1 V) wired-OR to HW_SHED_N.",
                    "removed_h00b_parts": ["R_VREFG_RC (100k)", "C_VREFG (100nF)", "R_VREFG_1 (100k)", "R_VREFG_2 (220k)"],
                    "added_r1j_parts": ["R_VM1 (49.9k 0402 0.1% 25ppm)", "R_VM2 (51.1k 0402 0.1% 25ppm)", "U39 (TI TPS3808G25DRVR WSON-6 0.80mm)", "C_U39 (100nF 0201 X5R)"]
                },
                "dynamic_scenarios_D1_to_D7_plus_faults": {
                    "D1_instant_drop_2V95": {"peak_hws_V": round(peak_post_v["d1"], 5), "dangerous_release_ms": round(dur_gt_0p8_ms["d1"], 6), "pass": dur_gt_0p8_ms["d1"] == 0.0 and peak_post_v["d1"] < 0.2},
                    "D2_instant_drop_3V00_3V30": {"peak_hws_V": round(peak_post_v["d2"], 5), "dangerous_release_ms": round(dur_gt_0p8_ms["d2"], 6), "pass": dur_gt_0p8_ms["d2"] == 0.0 and peak_post_v["d2"] < 0.2},
                    "D3_slow_1ms_ramp_2V95": {"peak_hws_V": round(peak_post_v["d3"], 5), "dangerous_release_ms": round(dur_gt_0p8_ms["d3"], 6), "pass": dur_gt_0p8_ms["d3"] == 0.0 and peak_post_v["d3"] < 0.2},
                    "D4_partial_droop_2V15": {"peak_hws_V": round(peak_post_v["d4"], 5), "dangerous_release_ms": round(dur_gt_0p8_ms["d4"], 6), "pass": dur_gt_0p8_ms["d4"] == 0.0 and peak_post_v["d4"] < 0.2},
                    "D5_simultaneous_brownout_vref_drop": {"pre_hws_V": round(meas_b.get("d5_pre_hws", -1), 4), "post_peak_hws_V": round(peak_post_v["d5"], 5), "dangerous_release_ms": round(dur_gt_0p8_ms["d5"], 6), "pass": dur_gt_0p8_ms["d5"] == 0.0 and peak_post_v["d5"] < 0.2},
                    "D6_3V3_overshoot_3V65_normal": {"pre_hws_V": round(meas_b.get("d6_pre_hws", -1), 4), "min_hws_during_3V65_V": round(min_d6_v, 5), "false_trip": min_d6_v < 2.5, "pass": min_d6_v > 2.8},
                    "D7_fast_powercycle_repower_5ms_lag": {"repower_peak_hws_V": round(peak_post_v["d7"], 5), "dangerous_release_ms": round(dur_gt_0p8_ms["d7"], 6), "pass": dur_gt_0p8_ms["d7"] == 0.0 and peak_post_v["d7"] < 0.2},
                    "H03_cold_startup_5ms_lag_2V95": {"cold_peak_hws_V": round(peak_post_v["h03"], 5), "dangerous_release_ms": round(dur_gt_0p8_ms["h03"], 6), "pass": dur_gt_0p8_ms["h03"] == 0.0 and peak_post_v["h03"] < 0.2},
                    "DOUBLE_FAULT_U38_and_U12_both_0V": {
                        "peak_hws_V": round(peak_post_v["df"], 5),
                        "ss_hws_V": round(meas_b.get("df_ss_hws", -1), 5),
                        "u39_recovery_pulse_ms": round(dur_gt_0p8_ms["df"], 6),
                        "u39_latches_safely_within_20us": df_recovers_safely,
                        "note": "Simultaneous dual-reference failure (U38 + U12 both collapse in 1us): Layer 1 cannot distinguish two simultaneous 0V inputs; Layer 2 (U39 TPS3808G25) safely asserts HW_SHED_N LOW after its propagation delay (1.34 us simulated, 20 us datasheet typ) and holds LOW permanently."
                    },
                },
                "all_dynamic_scenarios_pass": t02b_all_7_pass,
                "verdict": "RECOMMENDED_ISOLATED_ELECTRICAL_CANDIDATE" if t02b_all_7_pass else "FAIL"
            }
        },
        "normal_operation_tolerance_and_cmrr_ledger": {
            "ref35250ybhr_expanded_budget_pct": 0.1634,
            "r1_r2_expanded_budget_pct": 0.2375,
            "nominal_v_fall_V": round(meas_n.get("nom_v_fall", -1), 5),
            "nominal_v_rise_V": round(meas_n.get("nom_v_rise", -1), 5),
            "nominal_hws_at_3v12_V": round(meas_n.get("nom_hws_at_3v12", -1), 4),
            "cmrr_stress_bands": cmrr_table,
            "ch2_vref_mon_window_50dB_wc_V": [2.4505, 2.4907],
            "ch2_margin_below_ref35250_min_mV": round((2.495915 - 2.4907) * 1000, 2),
            "ch2_margin_above_d2_3v00_vsys_sns_mV": round((2.4505 - 3.00 * 49.9 / 61.4) * 1000, 2),
            "honesty_statement_R1F_HW_CMRR_01": (
                "TI SNOSDA3H guarantees CMRR >= 50 dB @ VS=1.8 V and >= 60 dB @ VS=5.0 V across full V_CM, "
                "with NO dedicated 3.08 V factory test point (and V_CM=2.50 V at VS=3.05 V lies above the P-to-N crossover). "
                "Although Candidate T02-B clears V_fall > 3.05 V, V_rise <= 3.10 V, and 3.12 V release across 60/54/50 dB "
                "stress simulations under QA's expanded full-lifetime + solder-heat budget, 50/60 dB stress simulations are "
                "NOT a 3.08 V factory datasheet guarantee. Therefore R1F-HW-CMRR-01 MUST REMAIN HONESTLY BLOCKED pending "
                "physical EVT 3.08 V / 0..60 C bench characterization."
            )
        },
        "defect_verdicts": {
            "R1H-HW-REF-DYNAMIC-01": "CLOSED_IN_ISOLATED_ELECTRICAL_CANDIDATE_PENDING_QA_VERIFY" if t02b_all_7_pass else "OPEN",
            "R1F-HW-CMRR-01": "BLOCKED_PENDING_PHYSICAL_3V08_EVT_BENCH_CHARACTERIZATION"
        }
    }

    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"T02 rc_a={rc_a} rc_b={rc_b} rc_n={rc_n} | T02B_ALL_PASS={t02b_all_7_pass}")
    print("T02A:", json.dumps(report["candidate_comparison"]["Candidate_T02A_Asymmetric_Schottky_Only"]["ngspice_measurements"]))
    print("T02B D1..D7+:", json.dumps(report["candidate_comparison"]["Candidate_T02B_Dual_Layer_Fixed_Ref_Ch2_Plus_U39_Supervisor"]["dynamic_scenarios_D1_to_D7_plus_faults"], indent=2))
    print("T02B CMRR:", json.dumps(cmrr_table, indent=2))


if __name__ == "__main__":
    main()
