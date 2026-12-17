#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-H-00 (H00-B) Native ngspice-42 Verification Suite
Portable relative includes ONLY (../lib/halo_ic01_r1h_portable.lib).

Executes 5 complete native ngspice-42 testbenches:
  H01: Legacy R1-F Failure Reproduction & 100dB Gain-Bias Audit
  H02: H00-B U19 + REF35250YBHR (2.500V) & REF3425IDBVR Leaded Alt Full 0..60C Guaranteed Tolerance Sweep (100dB Gain, 60dB & 50dB Strict CMRR!)
  H03: H00-B U19 Ch2 VREF-Good RC Startup Blanker (0V Cold Boot, 1.5ms & 5ms VREF Lag, 2.95V Low-Batt Cold Boot, VREF=0V Short Fault, Brownout & 3.12V Recovery)
  H04: H00-B Affected System Regression (F03 2-Cell DET_L/DET_R 3.5ms ESR130 WC + 1-Cell 100mW PASS / 120mW FAIL + Preserved Original M09 2.330011V FAIL)
  H05: R1G-SCM-01 U5-05F 16x Ideal-Diode Branch Divider Audit (Legacy 0.1% vs Option A 0201 1% vs Option B 0201 0.1% 20x vs Option C 0402 0.1% 7.5x)
"""
import os, re, json, math, shutil, subprocess
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
R1F_LIB_DIR = os.path.abspath(os.path.join(BASE, "..", "..", "ic01_r1f_closure", "power_validation", "lib"))
LIB_DIR = os.path.join(BASE, "lib")
NET_DIR = os.path.join(BASE, "netlists")
LOG_DIR = os.path.join(BASE, "logs")
WAV_DIR = os.path.join(BASE, "waveforms")
for d in (LIB_DIR, NET_DIR, LOG_DIR, WAV_DIR):
    os.makedirs(d, exist_ok=True)

for fn in ("halo_ic01_r1_ext.lib", "halo_ic01_power_safety_ext.lib", "halo_real_devices_r6r3.lib"):
    src = os.path.join(R1F_LIB_DIR, fn)
    dst = os.path.join(LIB_DIR, fn)
    if not os.path.exists(dst):
        shutil.copy2(src, dst)

def get_ngspice_version():
    out = subprocess.check_output(["ngspice", "-v"], text=True, stderr=subprocess.STDOUT)
    for l in out.splitlines():
        if "ngspice-" in l.lower():
            return l.strip()
    return [l.strip() for l in out.splitlines() if l.strip()][0]

def run_deck(name, cir_text):
    cir_path = os.path.join(NET_DIR, f"{name}.cir")
    log_path = os.path.join(LOG_DIR, f"{name}.log")
    with open(cir_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(cir_text)
    cmd = ["ngspice", "-b", f"netlists/{name}.cir"]
    p = subprocess.run(cmd, cwd=BASE, capture_output=True, text=True)
    with open(log_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(p.stdout)
        if p.stderr:
            f.write("\n--- STDERR ---\n" + p.stderr)
    meas = {}
    for line in p.stdout.splitlines():
        m = re.match(r"^\s*([a-zA-Z0-9_]+)\s*=\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", line)
        if m:
            meas[m.group(1)] = float(m.group(2))
    return p.returncode, cmd, log_path, meas

def analytical_vth(vref, vos, r1, r2, rhys, vhws_hi, vol=0.015):
    # V_sns = V_ref - vos (note: V_vos in subckt is V(inn, inn_os) = VOS_CMP => inn_os = vref - VOS_CMP!)
    vth = vref - vos
    vfall = vth * (1.0 + r1 / r2 + r1 / rhys) - vhws_hi * (r1 / rhys)
    vrise = vth * (1.0 + r1 / r2 + r1 / rhys) - vol * (r1 / rhys)
    return vfall, vrise

def build_h01():
    # Reproduces QA R1-G exact findings:
    # 1) Legacy R1-F 20k/13.7k/10M + REF3312 @ GAIN_K=5e3 vs GAIN_K=5e5 (100dB) on CMRR 60dB & 50dB
    # 2) Legacy R1-F REF3312 1.5ms startup lag glitch (~2.762V)
    lines = [
        "* H01: Legacy R1-F Failure Reproduction & 100dB Gain-Bias Audit",
        ".include ../lib/halo_ic01_r1h_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
    ]
    # Part A: DC/Slow triangle sweep comparing GAIN_K=5e3 vs GAIN_K=5e5
    cases = [
        ("r1f_cmrr60_lo_5e3",  1.246694, +0.003450, 19.9625e3, 13.72569e3, 9.865e6, 3.40, 5e3),
        ("r1f_cmrr60_hi_5e3",  1.253306, -0.003450, 20.0375e3, 13.67431e3, 9.865e6, 2.95, 5e3),
        ("r1f_cmrr60_lo_5e5",  1.246694, +0.003450, 19.9625e3, 13.72569e3, 9.865e6, 3.40, 5e5),
        ("r1f_cmrr60_hi_5e5",  1.253306, -0.003450, 20.0375e3, 13.67431e3, 9.865e6, 2.95, 5e5),
        ("r1f_cmrr50_lo_5e5",  1.246694, +0.006153, 19.9625e3, 13.72569e3, 9.865e6, 3.40, 5e5),
        ("r1f_cmrr50_hi_5e5",  1.253306, -0.006153, 20.0375e3, 13.67431e3, 9.865e6, 2.95, 5e5),
    ]
    for tag, vref, vos, r1, r2, rh, v3v3, gk in cases:
        lines += [
            f"V_vsys_{tag} vsys_{tag} 0 PWL(0 3.30 1m 3.30 4m 2.95 5m 2.95 8m 3.30 10m 3.30)",
            f"V_3v3_{tag}  v3v3_{tag} 0 DC {v3v3:.4f}",
            f"V_ref_{tag}  vref_{tag} 0 DC {vref:.6f}",
            f"V_dl_{tag}   dlsw_{tag} 0 DC 3.3",
            f"V_dr_{tag}   drsw_{tag} 0 DC 3.3",
            f"X_{tag} vsys_{tag} v3v3_{tag} vref_{tag} dlsw_{tag} drsw_{tag} hws_{tag} hwl_{tag} sdr_{tag} sdl_{tag} opt_{tag} detl_{tag} detr_{tag} 0 HALO_HW_FAST_SHED_R1F_AUDIT PARAMS: VOS_CMP={vos:.6f} R1_VAL={r1:.4f} R2_VAL={r2:.4f} RHYS_VAL={rh:.2f} GAIN_K={gk:.1e}",
        ]
    # Part B: Legacy R1-F REF3312 1.5ms startup lag glitch (3V3 up at 1.60ms, REF lags to 3.10ms)
    lines += [
        "V_vsys_r1f_lag vsys_r1f_lag 0 PWL(0 0.0 2.0m 3.80 10.0m 3.80)",
        "V_3v3_r1f_lag  v3v3_r1f_lag 0 PWL(0 0.0 1.32m 0.0 1.60m 3.30 10.0m 3.30)",
        "V_ref_r1f_lag  vref_r1f_lag 0 PWL(0 0.0 2.95m 0.0 3.10m 1.25 10.0m 1.25)",
        "V_dl_r1f_lag   dlsw_r1f_lag 0 DC 3.3",
        "V_dr_r1f_lag   drsw_r1f_lag 0 DC 3.3",
        "X_r1f_lag vsys_r1f_lag v3v3_r1f_lag vref_r1f_lag dlsw_r1f_lag drsw_r1f_lag hws_r1f_lag hwl_r1f_lag sdr_r1f_lag sdl_r1f_lag opt_r1f_lag detl_r1f_lag detr_r1f_lag 0 HALO_HW_FAST_SHED_R1F_AUDIT PARAMS: VOS_CMP=0.0 R1_VAL=20.0k R2_VAL=13.7k RHYS_VAL=10.0Meg GAIN_K=5e5",
        ".tran 5u 10m 0 5u",
        ".control",
        "run",
    ]
    for tag, *_ in cases:
        lines += [
            f"meas tran {tag}_vfall FIND v(vsys_{tag}) WHEN v(hws_{tag})=1.5 FALL=1 from=1.0m to=4.5m",
            f"meas tran {tag}_vrise FIND v(vsys_{tag}) WHEN v(hws_{tag})=1.5 RISE=1 from=5.0m to=8.5m",
            f"meas tran {tag}_hws_hi AVG v(hws_{tag}) from=0.3m to=0.8m",
        ]
    lines += [
        "meas tran r1f_lag_glitch_hws_max MAX v(hws_r1f_lag) from=1.30m to=2.95m",
        "meas tran r1f_lag_glitch_sdl_max MAX v(sdl_r1f_lag) from=1.30m to=2.95m",
        "meas tran r1f_lag_glitch_sdr_max MAX v(sdr_r1f_lag) from=1.30m to=2.95m",
        "quit",
        ".endc",
        ".end",
    ]
    return "\n".join(lines), cases

def build_h02():
    # H00-B U19 + Dedicated 2.500V Precision Reference (Primary: TI REF35250YBHR, Leaded Alt: TI REF3425IDBVR)
    # R1 = 11.5k, R2 = 49.9k (0402 +-0.1% +-25ppm/C -> +-0.1875% over 0..60C), R_HYS = 10.0M (+-1.7%)
    # Realistic 100dB comparator gain (GAIN_K = 5e5), Ch2 VREF-good steady-state (CVREFG=10p for fast sweep settling)
    r1_nom, r2_nom, rh_nom = 11.5e3, 49.9e3, 10.0e6
    rtol = 0.001875   # 0.1% + 25ppm/C * 35C
    htol = 0.017      # 1.0% + 200ppm/C * 35C
    # REF35250YBHR guaranteed 0..60C + line reg (120ppm/V * 1.45V) + load reg: 0.05% + 0.042% + 0.0174% + 0.0001% = 0.1095%
    ref35_tol = 0.001095
    # REF3425IDBVR guaranteed 0..60C + line reg (15ppm/V * 1.45V): 0.05% + 0.021% + 0.0022% = 0.0732%
    ref34_tol = 0.000732
    # TLV9022DSGR guaranteed (-40..+125C): VOS=2.0mV, PSRR(80dB)=0.20mV
    # CMRR @ 2.500V: 60dB(5V) = 2.500mV -> total 4.700mV; 50dB(1.8V strict floor!) = 7.9057mV -> total 10.1057mV!
    vos_60 = 0.0020 + 0.00020 + 0.002500
    vos_50 = 0.0020 + 0.00020 + 2.500 * (10.0 ** (-50.0 / 20.0))

    cases = [
        ("nom_25c",              2.500000,               0.0,     r1_nom,          r2_nom,          rh_nom,          3.30, "REF35250YBHR"),
        ("ref35_cmrr60_lo",      2.500*(1-ref35_tol),   +vos_60,  r1_nom*(1-rtol), r2_nom*(1+rtol), rh_nom*(1-htol), 3.40, "REF35250YBHR"),
        ("ref35_cmrr60_hi",      2.500*(1+ref35_tol),   -vos_60,  r1_nom*(1+rtol), r2_nom*(1-rtol), rh_nom*(1-htol), 2.95, "REF35250YBHR"),
        ("ref35_cmrr50_1v8_lo",  2.500*(1-ref35_tol),   +vos_50,  r1_nom*(1-rtol), r2_nom*(1+rtol), rh_nom*(1-htol), 3.40, "REF35250YBHR"),
        ("ref35_cmrr50_1v8_hi",  2.500*(1+ref35_tol),   -vos_50,  r1_nom*(1+rtol), r2_nom*(1-rtol), rh_nom*(1-htol), 2.95, "REF35250YBHR"),
        ("ref34_cmrr60_lo",      2.500*(1-ref34_tol),   +vos_60,  r1_nom*(1-rtol), r2_nom*(1+rtol), rh_nom*(1-htol), 3.40, "REF3425IDBVR"),
        ("ref34_cmrr60_hi",      2.500*(1+ref34_tol),   -vos_60,  r1_nom*(1+rtol), r2_nom*(1-rtol), rh_nom*(1-htol), 2.95, "REF3425IDBVR"),
        ("ref34_cmrr50_1v8_lo",  2.500*(1-ref34_tol),   +vos_50,  r1_nom*(1-rtol), r2_nom*(1+rtol), rh_nom*(1-htol), 3.40, "REF3425IDBVR"),
        ("ref34_cmrr50_1v8_hi",  2.500*(1+ref34_tol),   -vos_50,  r1_nom*(1+rtol), r2_nom*(1-rtol), rh_nom*(1-htol), 2.95, "REF3425IDBVR"),
    ]
    lines = [
        "* H02: H00-B U19 (TLV9022DSGR 100dB Gain) + 2.500V REF35250YBHR / REF3425IDBVR Full 0..60C Guaranteed Sweep",
        ".include ../lib/halo_ic01_r1h_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
    ]
    for tag, vref, vos, r1, r2, rh, v3v3, _ in cases:
        lines += [
            f"V_vsys_{tag} vsys_{tag} 0 PWL(0 3.30 1m 3.30 4m 2.95 5m 2.95 8m 3.12 10m 3.12)",
            f"V_3v3_{tag}  v3v3_{tag} 0 DC {v3v3:.4f}",
            f"V_ref_{tag}  vref_{tag} 0 DC {vref:.6f}",
            f"V_dl_{tag}   dlsw_{tag} 0 DC 3.3",
            f"V_dr_{tag}   drsw_{tag} 0 DC 3.3",
            f"X_{tag} vsys_{tag} v3v3_{tag} vref_{tag} dlsw_{tag} drsw_{tag} hws_{tag} hwl_{tag} sdr_{tag} sdl_{tag} opt_{tag} detl_{tag} detr_{tag} 0 HALO_HW_FAST_SHED_H00B PARAMS: VOS_CMP={vos:.6f} R1_VAL={r1:.4f} R2_VAL={r2:.4f} RHYS_VAL={rh:.2f} GAIN_K=5e5 CVREFG_VAL=10p",
        ]
    lines += [".tran 5u 10m 0 5u", ".control", "run"]
    for tag, *_ in cases:
        lines += [
            f"meas tran {tag}_vfall FIND v(vsys_{tag}) WHEN v(hws_{tag})=1.5 FALL=1 from=1.0m to=4.5m",
            f"meas tran {tag}_vrise FIND v(vsys_{tag}) WHEN v(hws_{tag})=1.5 RISE=1 from=5.0m to=8.5m",
            f"meas tran {tag}_hws_hi AVG v(hws_{tag}) from=0.3m to=0.8m",
            f"meas tran {tag}_hws_3v12 AVG v(hws_{tag}) from=8.8m to=9.8m",
            f"meas tran {tag}_sdl_3v12 AVG v(sdl_{tag}) from=8.8m to=9.8m",
            f"meas tran {tag}_sdr_3v12 AVG v(sdr_{tag}) from=8.8m to=9.8m",
        ]
    lines += ["quit", ".endc", ".end"]
    return "\n".join(lines), cases

def build_h03():
    # H03: U19 Ch2 VREF-Good Startup Blanker + Brownout + 3.12V Recovery (NO POR assumed; real 100nF = 10ms RC!)
    # Tests:
    # 1) lag1p5_hiz: 3V3 rises 1.32..1.60ms, REF35250 lags 1.5ms (rises 2.95..3.10ms), VSYS=3.80V, START_PULL_LOW=0
    # 2) lag1p5_low: same with START_PULL_LOW=1
    # 3) lag5p0_hiz: extreme 5.0ms VREF lag (rises 6.50..6.65ms), VSYS=3.80V
    # 4) lowbatt_2v95_lag2p0: depleted battery cold boot VSYS=2.95V, 3V3=2.95V, VREF lags 2.0ms -> MUST STAY 100% MUTED!
    # 5) vref_short_0v: VREF stuck at 0V fault while VSYS=3.80V, 3V3=3.30V -> MUST STAY 100% MUTED!
    # 6) full_cycle_cmrr50_hi: 0V cold boot -> Ch2 releases once VREF settled (~16ms) -> brownout at 22ms (fast <2us!) -> 3.12V recovery at 27ms (50dB CMRR high bound!)
    r1_nom, r2_nom, rh_nom = 11.5e3, 49.9e3, 10.0e6
    rtol, htol, ref35_tol = 0.001875, 0.017, 0.001095
    vos_50 = 0.0020 + 0.00020 + 2.500 * (10.0 ** (-50.0 / 20.0))

    lines = [
        "* H03: H00-B U19 Ch2 VREF-Good Startup Blanker, Low-Batt Cold Boot, VREF=0V Fault & Full Brownout/Recovery",
        ".include ../lib/halo_ic01_r1h_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
        # Case 1: 1.5ms VREF lag (qa_startup_boundary repro) Hi-Z below 1.65V
        "V_vsys_lag1p5_hiz vsys_lag1p5_hiz 0 PWL(0 0.0 2.0m 3.80 35.0m 3.80)",
        "V_3v3_lag1p5_hiz  v3v3_lag1p5_hiz 0 PWL(0 0.0 1.32m 0.0 1.60m 3.30 35.0m 3.30)",
        "V_ref_lag1p5_hiz  vref_lag1p5_hiz 0 PWL(0 0.0 2.95m 0.0 3.10m 2.50 35.0m 2.50)",
        "V_dl_lag1p5_hiz   dlsw_lag1p5_hiz 0 DC 3.3",
        "V_dr_lag1p5_hiz   drsw_lag1p5_hiz 0 DC 3.3",
        "X_lag1p5_hiz vsys_lag1p5_hiz v3v3_lag1p5_hiz vref_lag1p5_hiz dlsw_lag1p5_hiz drsw_lag1p5_hiz hws_lag1p5_hiz hwl_lag1p5_hiz sdr_lag1p5_hiz sdl_lag1p5_hiz opt_lag1p5_hiz detl_lag1p5_hiz detr_lag1p5_hiz 0 HALO_HW_FAST_SHED_H00B PARAMS: START_PULL_LOW=0.0 GAIN_K=5e5",
        # Case 2: 1.5ms VREF lag Low-clamped below 1.65V
        "V_vsys_lag1p5_low vsys_lag1p5_low 0 PWL(0 0.0 2.0m 3.80 35.0m 3.80)",
        "V_3v3_lag1p5_low  v3v3_lag1p5_low 0 PWL(0 0.0 1.32m 0.0 1.60m 3.30 35.0m 3.30)",
        "V_ref_lag1p5_low  vref_lag1p5_low 0 PWL(0 0.0 2.95m 0.0 3.10m 2.50 35.0m 2.50)",
        "V_dl_lag1p5_low   dlsw_lag1p5_low 0 DC 3.3",
        "V_dr_lag1p5_low   drsw_lag1p5_low 0 DC 3.3",
        "X_lag1p5_low vsys_lag1p5_low v3v3_lag1p5_low vref_lag1p5_low dlsw_lag1p5_low drsw_lag1p5_low hws_lag1p5_low hwl_lag1p5_low sdr_lag1p5_low sdl_lag1p5_low opt_lag1p5_low detl_lag1p5_low detr_lag1p5_low 0 HALO_HW_FAST_SHED_H00B PARAMS: START_PULL_LOW=1.0 GAIN_K=5e5",
        # Case 3: Extreme 5.0ms VREF lag
        "V_vsys_lag5p0 vsys_lag5p0 0 PWL(0 0.0 2.0m 3.80 35.0m 3.80)",
        "V_3v3_lag5p0  v3v3_lag5p0 0 PWL(0 0.0 1.32m 0.0 1.60m 3.30 35.0m 3.30)",
        "V_ref_lag5p0  vref_lag5p0 0 PWL(0 0.0 6.50m 0.0 6.65m 2.50 35.0m 2.50)",
        "V_dl_lag5p0   dlsw_lag5p0 0 DC 3.3",
        "V_dr_lag5p0   drsw_lag5p0 0 DC 3.3",
        "X_lag5p0 vsys_lag5p0 v3v3_lag5p0 vref_lag5p0 dlsw_lag5p0 drsw_lag5p0 hws_lag5p0 hwl_lag5p0 sdr_lag5p0 sdl_lag5p0 opt_lag5p0 detl_lag5p0 detr_lag5p0 0 HALO_HW_FAST_SHED_H00B PARAMS: START_PULL_LOW=0.0 GAIN_K=5e5",
        # Case 4: Depleted 2.95V battery cold boot with 2.0ms VREF lag (MUST NEVER GLITCH HIGH!)
        "V_vsys_lowbatt vsys_lowbatt 0 PWL(0 0.0 2.0m 2.95 35.0m 2.95)",
        "V_3v3_lowbatt  v3v3_lowbatt 0 PWL(0 0.0 1.32m 0.0 1.60m 2.95 35.0m 2.95)",
        "V_ref_lowbatt  vref_lowbatt 0 PWL(0 0.0 3.50m 0.0 3.65m 2.50 35.0m 2.50)",
        "V_dl_lowbatt   dlsw_lowbatt 0 DC 3.3",
        "V_dr_lowbatt   drsw_lowbatt 0 DC 3.3",
        "X_lowbatt vsys_lowbatt v3v3_lowbatt vref_lowbatt dlsw_lowbatt drsw_lowbatt hws_lowbatt hwl_lowbatt sdr_lowbatt sdl_lowbatt opt_lowbatt detl_lowbatt detr_lowbatt 0 HALO_HW_FAST_SHED_H00B PARAMS: START_PULL_LOW=0.0 GAIN_K=5e5",
        # Case 5: VREF shorted to 0V fault at VSYS=3.80V (MUST STAY MUTED!)
        "V_vsys_ref0 vsys_ref0 0 PWL(0 0.0 2.0m 3.80 35.0m 3.80)",
        "V_3v3_ref0  v3v3_ref0 0 PWL(0 0.0 1.32m 0.0 1.60m 3.30 35.0m 3.30)",
        "V_ref_ref0  vref_ref0 0 DC 0.0",
        "V_dl_ref0   dlsw_ref0 0 DC 3.3",
        "V_dr_ref0   drsw_ref0 0 DC 3.3",
        "X_ref0 vsys_ref0 v3v3_ref0 vref_ref0 dlsw_ref0 drsw_ref0 hws_ref0 hwl_ref0 sdr_ref0 sdl_ref0 opt_ref0 detl_ref0 detr_ref0 0 HALO_HW_FAST_SHED_H00B PARAMS: START_PULL_LOW=0.0 GAIN_K=5e5",
        # Case 6: Full cycle at strict 50dB CMRR high bound (cold boot w/ 1.5ms lag -> settled -> fast brownout -> 3.12V release)
        f"V_vsys_cyc50 vsys_cyc50 0 PWL(0 0.0 2.0m 3.80 28.0m 3.80 29.0m 2.95 31.0m 2.95 32.0m 3.12 35.0m 3.12)",
        f"V_3v3_cyc50  v3v3_cyc50 0 PWL(0 0.0 1.32m 0.0 1.60m 3.30 28.5m 3.30 29.0m 2.95 31.0m 2.95 32.0m 3.12 35.0m 3.12)",
        f"V_ref_cyc50  vref_cyc50 0 PWL(0 0.0 2.95m 0.0 3.10m {2.500*(1+ref35_tol):.6f} 35.0m {2.500*(1+ref35_tol):.6f})",
        "V_dl_cyc50   dlsw_cyc50 0 DC 3.3",
        "V_dr_cyc50   drsw_cyc50 0 DC 3.3",
        f"X_cyc50 vsys_cyc50 v3v3_cyc50 vref_cyc50 dlsw_cyc50 drsw_cyc50 hws_cyc50 hwl_cyc50 sdr_cyc50 sdl_cyc50 opt_cyc50 detl_cyc50 detr_cyc50 0 HALO_HW_FAST_SHED_H00B PARAMS: VOS_CMP={-vos_50:.6f} R1_VAL={r1_nom*(1+rtol):.4f} R2_VAL={r2_nom*(1-rtol):.4f} RHYS_VAL={rh_nom*(1-htol):.2f} START_PULL_LOW=0.0 GAIN_K=5e5",
        ".tran 10u 35m 0 10u uic",
        ".control",
        "run",
        # Measurements during VREF lag window (1.30m to 3.10m for 1.5ms lag; 1.30m to 6.50m for 5ms lag)
        "meas tran lag1p5_hiz_glitch_hws_max MAX v(hws_lag1p5_hiz) from=0.0m to=3.10m",
        "meas tran lag1p5_hiz_post3v3_hws_max MAX v(hws_lag1p5_hiz) from=1.60m to=3.10m",
        "meas tran lag1p5_hiz_post3v3_sdl_max MAX v(sdl_lag1p5_hiz) from=1.60m to=3.10m",
        "meas tran lag1p5_hiz_post3v3_sdr_max MAX v(sdr_lag1p5_hiz) from=1.60m to=3.10m",
        "meas tran lag1p5_hiz_release_t WHEN v(hws_lag1p5_hiz)=1.5 RISE=1 from=3.0m to=34.0m",
        "meas tran lag1p5_hiz_settled_hws AVG v(hws_lag1p5_hiz) from=32.0m to=34.5m",
        "meas tran lag1p5_low_glitch_hws_max MAX v(hws_lag1p5_low) from=0.0m to=3.10m",
        "meas tran lag1p5_low_post3v3_sdl_max MAX v(sdl_lag1p5_low) from=1.60m to=3.10m",
        "meas tran lag5p0_glitch_hws_max MAX v(hws_lag5p0) from=0.0m to=6.60m",
        "meas tran lag5p0_post3v3_sdl_max MAX v(sdl_lag5p0) from=1.60m to=6.60m",
        "meas tran lag5p0_settled_hws AVG v(hws_lag5p0) from=32.0m to=34.5m",
        "meas tran lowbatt_2v95_hws_max MAX v(hws_lowbatt) from=0.0m to=35.0m",
        "meas tran lowbatt_2v95_post3v3_sdl_max MAX v(sdl_lowbatt) from=1.60m to=35.0m",
        "meas tran lowbatt_2v95_post3v3_sdr_max MAX v(sdr_lowbatt) from=1.60m to=35.0m",
        "meas tran ref0_fault_hws_max MAX v(hws_ref0) from=0.0m to=35.0m",
        "meas tran ref0_fault_post3v3_sdl_max MAX v(sdl_ref0) from=1.60m to=35.0m",
        "meas tran cyc50_lag_hws_max MAX v(hws_cyc50) from=0.0m to=3.10m",
        "meas tran cyc50_brownout_vfall FIND v(vsys_cyc50) WHEN v(hws_cyc50)=1.5 FALL=1 from=27.5m to=30.0m",
        "meas tran cyc50_brownout_hws_min MIN v(hws_cyc50) from=29.5m to=30.8m",
        "meas tran cyc50_rec3v12_vrise FIND v(vsys_cyc50) WHEN v(hws_cyc50)=1.5 RISE=1 from=30.8m to=33.0m",
        "meas tran cyc50_rec3v12_hws_avg AVG v(hws_cyc50) from=33.0m to=34.8m",
        "meas tran cyc50_rec3v12_sdl_avg AVG v(sdl_cyc50) from=33.0m to=34.8m",
        "meas tran cyc50_rec3v12_sdr_avg AVG v(sdr_cyc50) from=33.0m to=34.8m",
        "quit",
        ".endc",
        ".end",
    ]
    return "\n".join(lines)

def build_h04():
    # H04: Affected F03 system regression with HALO_HW_FAST_SHED_H00B (100dB gain, 2.500V REF35250, 50dB WC low corner!)
    # + Preserved 1-cell 100mW PASS vs 120mW FAIL + Preserved Original M09 2.330011V FAIL
    r1_nom, r2_nom, rh_nom = 11.5e3, 49.9e3, 10.0e6
    rtol, htol, ref35_tol = 0.001875, 0.017, 0.001095
    vos_50 = 0.0020 + 0.00020 + 2.500 * (10.0 ** (-50.0 / 20.0))

    lines = [
        "* H04: H00-B Affected F03 System Regression + 1-Cell 100mW/120mW + Preserved M09 Baseline",
        ".include ../lib/halo_ic01_r1h_portable.lib",
        ".option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250",
        ".model SW_EX SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)",
    ]

    def add_f03_2c(tag, side_removed, esr_mult, vos, vref2v5, r1, r2, rh):
        lines.append(f"* Scenario {tag}")
        lines.append(f"V_ex_{tag} c_ex_{tag} 0 PWL(0 5 2.99m 5 3.01m 0 20.0m 0)")
        lines.append(f"V_ref1_{tag} n_ref1_{tag} 0 DC 1.25")
        lines.append(f"V_ref2_{tag} n_ref2_{tag} 0 DC {vref2v5:.6f}")
        for cell, r0 in [("rb", 0.67), ("lb", 0.67), ("rr", 0.62), ("lr", 0.62)]:
            lines.append(f"V_{cell}_{tag} n_{cell}_o_{tag} 0 DC 3.20")
            lines.append(f"R_{cell}_{tag} n_{cell}_o_{tag} n_{cell}_p_{tag} {r0*esr_mult:.4f}")
        if side_removed == "L":
            lines.append(f"R_ex_rb_{tag} n_rb_p_{tag} n_rb_sw_{tag} 1m")
            lines.append(f"R_ex_rr_{tag} n_rr_p_{tag} n_rr_sw_{tag} 1m")
            lines.append(f"S_ex_lb_{tag} n_lb_p_{tag} n_lb_sw_{tag} c_ex_{tag} 0 SW_EX")
            lines.append(f"S_ex_lr_{tag} n_lr_p_{tag} n_lr_sw_{tag} c_ex_{tag} 0 SW_EX")
            lines.append(f"V_dl_{tag} dlsw_{tag} 0 PWL(0 3.3 3.00m 3.3 3.01m 0 20.0m 0)")
            lines.append(f"V_dr_{tag} drsw_{tag} 0 DC 3.3")
        else:
            lines.append(f"S_ex_rb_{tag} n_rb_p_{tag} n_rb_sw_{tag} c_ex_{tag} 0 SW_EX")
            lines.append(f"S_ex_rr_{tag} n_rr_p_{tag} n_rr_sw_{tag} c_ex_{tag} 0 SW_EX")
            lines.append(f"R_ex_lb_{tag} n_lb_p_{tag} n_lb_sw_{tag} 1m")
            lines.append(f"R_ex_lr_{tag} n_lr_p_{tag} n_lr_sw_{tag} 1m")
            lines.append(f"V_dl_{tag} dlsw_{tag} 0 DC 3.3")
            lines.append(f"V_dr_{tag} drsw_{tag} 0 PWL(0 3.3 3.00m 3.3 3.01m 0 20.0m 0)")
        lines.extend([
            f"X_rb_{tag} n_rb_sw_{tag} vsrc_r_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330",
            f"X_rr_{tag} n_rr_sw_{tag} vsrc_r_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215",
            f"R_fgr_{tag} vsrc_r_{tag} vbus_{tag} 0.007",
            f"X_lb_{tag} n_lb_sw_{tag} vsrc_l_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330",
            f"X_lr_{tag} n_lr_sw_{tag} vsrc_l_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215",
            f"R_fgl_{tag} vsrc_l_{tag} vbus_{tag} 0.007",
            f"R_po_{tag} vbus_{tag} ncp_{tag} 0.050",
            f"C_po_{tag} ncp_{tag} 0 200u",
            f"C_ml_{tag} vbus_{tag} 0 64u",
            f"R_bl_{tag} vbus_{tag} 0 100k",
            f"X_bk_{tag} vbus_{tag} sw_{tag} dm_{tag} 0 TPS62A01_CORE_R6R1 PARAMS: R_L_DCR_EST=0.120",
            f"R_l1_{tag} sw_{tag} l1_{tag} 0.120",
            f"L_1_{tag} l1_{tag} v3v3_{tag} 2.2u",
            f"C_3v_{tag} v3v3_{tag} 0 22u",
            f"X_ld_{tag} v3v3_{tag} v1v8_{tag} 0 LP5907_CORE_1V8_R6R1",
            f"C_1v_{tag} v1v8_{tag} 0 2.2u",
            f"V_p3_{tag} np3_{tag} 0 PWL(0 0.0500 0.8m 0.2500 6.500m 0.2500 6.650m 0.1750 20.0m 0.1750)",
            f"V_p1_{tag} np1_{tag} 0 PWL(0 0.0150 0.8m 0.0450 6.500m 0.0450 6.650m 0.0400 20.0m 0.0400)",
            f"B_l3_{tag} v3v3_{tag} 0 I={{V(np3_{tag}) / max(1.8, V(v3v3_{tag}))}}",
            f"B_l1_{tag} v1v8_{tag} 0 I={{V(np1_{tag}) / max(1.0, V(v1v8_{tag}))}}",
            f"X_sh_{tag} vbus_{tag} v3v3_{tag} n_ref2_{tag} dlsw_{tag} drsw_{tag} hws_{tag} hwl_{tag} sdr_{tag} sdl_{tag} opt_{tag} detl_{tag} detr_{tag} 0 HALO_HW_FAST_SHED_H00B PARAMS: VOS_CMP={vos:.6f} R1_VAL={r1:.4f} R2_VAL={r2:.4f} RHYS_VAL={rh:.2f} GAIN_K=5e5 CVREFG_VAL=10p",
            f"B_audr_{tag} vbus_{tag} 0 I={{(0.001 + max(0.0, min(1.0, (V(sdr_{tag})-0.16)/0.61)) * max(0.0, 0.035 - 0.001)) / max(1.8, V(vbus_{tag}))}}",
            f"B_audl_{tag} vbus_{tag} 0 I={{(0.001 + max(0.0, min(1.0, (V(sdl_{tag})-0.16)/1.24)) * max(0.0, 0.035 - 0.001)) / max(1.8, V(vbus_{tag}))}}",
            f"B_opt_{tag}  vbus_{tag} 0 I={{(0.001 + max(0.0, min(1.0, (V(opt_{tag})-0.40)/0.80)) * max(0.0, 0.035 - 0.001)) / max(1.8, V(vbus_{tag}))}}",
        ])

    def add_1c(tag, p3_val, p1_val, esr_mult):
        lines.append(f"* Scenario {tag} (exact 1:1 R1-F 4-cell->1-cell RB counterexample)")
        lines.append(f"V_ex_{tag} c_ex_{tag} 0 PWL(0 5 2.99m 5 3.01m 0 20.0m 0)")
        lines.append(f"V_ref1_{tag} n_ref1_{tag} 0 DC 1.25")
        lines.append(f"V_ref2_{tag} n_ref2_{tag} 0 DC 2.50")
        for cell, r0 in [("rb", 0.67), ("lb", 0.67), ("rr", 0.62), ("lr", 0.62)]:
            lines.append(f"V_{cell}_{tag} n_{cell}_o_{tag} 0 DC 3.20")
            lines.append(f"R_{cell}_{tag} n_{cell}_o_{tag} n_{cell}_p_{tag} {r0*esr_mult:.4f}")
        lines.extend([
            f"R_ex_rb_{tag} n_rb_p_{tag} n_rb_sw_{tag} 1m",
            f"S_ex_rr_{tag} n_rr_p_{tag} n_rr_sw_{tag} c_ex_{tag} 0 SW_EX",
            f"S_ex_lb_{tag} n_lb_p_{tag} n_lb_sw_{tag} c_ex_{tag} 0 SW_EX",
            f"S_ex_lr_{tag} n_lr_p_{tag} n_lr_sw_{tag} c_ex_{tag} 0 SW_EX",
            f"X_rb_{tag} n_rb_sw_{tag} vsrc_r_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330",
            f"X_rr_{tag} n_rr_sw_{tag} vsrc_r_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215",
            f"R_fgr_{tag} vsrc_r_{tag} vbus_{tag} 0.007",
            f"X_lb_{tag} n_lb_sw_{tag} vsrc_l_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330",
            f"X_lr_{tag} n_lr_sw_{tag} vsrc_l_{tag} n_ref1_{tag} 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215",
            f"R_fgl_{tag} vsrc_l_{tag} vbus_{tag} 0.007",
            f"R_po_{tag} vbus_{tag} ncp_{tag} 0.050",
            f"C_po_{tag} ncp_{tag} 0 200u",
            f"C_ml_{tag} vbus_{tag} 0 64u",
            f"R_bl_{tag} vbus_{tag} 0 100k",
            f"X_bk_{tag} vbus_{tag} sw_{tag} dm_{tag} 0 TPS62A01_CORE_R6R1 PARAMS: R_L_DCR_EST=0.120",
            f"R_l1_{tag} sw_{tag} l1_{tag} 0.120",
            f"L_1_{tag} l1_{tag} v3v3_{tag} 2.2u",
            f"C_3v_{tag} v3v3_{tag} 0 22u",
            f"X_ld_{tag} v3v3_{tag} v1v8_{tag} 0 LP5907_CORE_1V8_R6R1",
            f"C_1v_{tag} v1v8_{tag} 0 2.2u",
            f"V_p3_{tag} np3_{tag} 0 PWL(0 0.0500 0.8m {p3_val:.4f} 20.0m {p3_val:.4f})",
            f"V_p1_{tag} np1_{tag} 0 PWL(0 0.0150 0.8m {p1_val:.4f} 20.0m {p1_val:.4f})",
            f"B_l3_{tag} v3v3_{tag} 0 I={{V(np3_{tag}) / max(1.8, V(v3v3_{tag}))}}",
            f"B_l1_{tag} v1v8_{tag} 0 I={{V(np1_{tag}) / max(1.0, V(v1v8_{tag}))}}",
            f"V_dl_{tag} dlsw_{tag} 0 PWL(0 3.3 3.00m 3.3 3.01m 0 20.0m 0)",
            f"V_dr_{tag} drsw_{tag} 0 PWL(0 3.3 3.00m 3.3 3.01m 0 20.0m 0)",
            f"X_sh_{tag} vbus_{tag} v3v3_{tag} n_ref2_{tag} dlsw_{tag} drsw_{tag} hws_{tag} hwl_{tag} sdr_{tag} sdl_{tag} opt_{tag} detl_{tag} detr_{tag} 0 HALO_HW_FAST_SHED_H00B PARAMS: GAIN_K=5e5 CVREFG_VAL=10p",
            f"B_audr_{tag} vbus_{tag} 0 I={{0.001 / max(1.8, V(vbus_{tag}))}}",
            f"B_audl_{tag} vbus_{tag} 0 I={{0.001 / max(1.8, V(vbus_{tag}))}}",
            f"B_opt_{tag}  vbus_{tag} 0 I={{0.001 / max(1.8, V(vbus_{tag}))}}",
        ])

    add_f03_2c("h04_2c_detl_3p5ms_esr130_wc50", "L", 1.30, +vos_50, 2.500*(1-ref35_tol), r1_nom*(1-rtol), r2_nom*(1+rtol), rh_nom*(1-htol))
    add_f03_2c("h04_2c_detr_3p5ms_esr130_wc50", "R", 1.30, +vos_50, 2.500*(1-ref35_tol), r1_nom*(1-rtol), r2_nom*(1+rtol), rh_nom*(1-htol))
    add_1c("h04_1c_100mw_esr130", 0.0770, 0.0200, 1.30)
    add_1c("h04_1c_120mw_esr130", 0.0970, 0.0200, 1.30)
    add_1c("h04_m09_orig_180mw", 0.1570, 0.0200, 1.00)

    lines += [
        ".tran 10u 20m 0 10u",
        ".control",
        "run",
        "meas tran detl_wc50_v3v3_min MIN v(v3v3_h04_2c_detl_3p5ms_esr130_wc50) from=3.0m to=19.5m",
        "meas tran detl_wc50_tshed_hws WHEN v(hws_h04_2c_detl_3p5ms_esr130_wc50)=0.8 FALL=1 from=2.99m to=4.0m",
        "meas tran detr_wc50_v3v3_min MIN v(v3v3_h04_2c_detr_3p5ms_esr130_wc50) from=3.0m to=19.5m",
        "meas tran detr_wc50_tshed_hws WHEN v(hws_h04_2c_detr_3p5ms_esr130_wc50)=0.8 FALL=1 from=2.99m to=4.0m",
        "meas tran c1_100mw_esr130_v3v3_min MIN v(v3v3_h04_1c_100mw_esr130) from=3.0m to=19.5m",
        "meas tran c1_120mw_esr130_v3v3_min MIN v(v3v3_h04_1c_120mw_esr130) from=3.0m to=19.5m",
        "meas tran m09_orig_v3v3_min MIN v(v3v3_h04_m09_orig_180mw) from=3.0m to=19.5m",
        "quit",
        ".endc",
        ".end",
    ]
    return "\n".join(lines)

def build_h05():
    # H05: R1G-SCM-01 U5-05F Quantitative Audit (Legacy 0.1% vs Option A 0201 1% WC vs Option B 0201 0.1% 20x vs Option C 0402 0.1% 7.5x)
    # Test 1: Steady-state reverse-blocking when V_VSYS = 4.20V and V_BAT_DRAIN ramps down from 4.25V -> 4.185V (15mV reverse) -> 4.10V (100mV reverse)!
    # Test 2: Fast reversal step (TB6: V_BAT drops from 4.25V -> 3.00V in 100ns while VSYS = 4.20V) -> measure peak reverse current & steady-state leakage!
    # Test 3: Divider DC quiescent current at 3.80V (per branch, x4 for 4-battery system)
    configs = [
        # (tag, r_inpt, r_inpb, r_inmt, r_inmb, r_hys, vos_cmp)
        ("leg_nom",    150.0e3,       1.500e6,       150.0e3,       1.400e6,       22.0e6, 0.0),
        ("leg_0p1_wc", 150.0e3*1.0019,1.500e6*0.9981,150.0e3*0.9981,1.400e6*1.0019,21.78e6,0.0),
        ("opta_1p_wc", 150.0e3*1.012, 1.500e6*0.988, 150.0e3*0.988, 1.400e6*1.012, 21.78e6,0.0),
        ("opta_1p_vos",150.0e3*1.012, 1.500e6*0.988, 150.0e3*0.988, 1.400e6*1.012, 21.78e6,-0.010),
        ("optb_0201_wc",7.50e3*1.0019,75.00e3*0.9981,7.50e3*0.9981, 69.80e3*1.0019,1.089e6,0.0),
        ("optc_0402_nm",20.0e3,       200.0e3,       20.0e3,        187.0e3,       3.00e6, 0.0),
        ("optc_0402_wc",20.0e3*1.0019,200.0e3*0.9981,20.0e3*0.9981, 187.0e3*1.0019,2.97e6, 0.0),
    ]
    lines = [
        "* H05: R1G-SCM-01 U5-05F 16x Ideal-Diode Branch Divider Quantitative Audit (ngspice-42)",
        ".include ../lib/halo_ic01_r1h_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
    ]
    for tag, rt, rpb, rmt, rmb, rh, vos in configs:
        lines += [
            # Ramp test: V_OUT(VSYS)=4.20V fixed; V_IN ramps 4.26V -> 4.185V (hold 4.185V = -15mV rev for 1ms!) -> 4.10V -> 3.00V fast step at 4.0ms!
            f"V_bus_{tag} vbus_{tag} 0 DC 4.20",
            f"V_in_{tag}  vin_src_{tag} 0 PWL(0 4.26 0.5m 4.26 2.0m 4.185 3.0m 4.185 3.8m 4.10 4.0000m 4.10 4.0001m 3.00 5.0m 3.00)",
            f"R_src_{tag} vin_src_{tag} vin_m_{tag} 0.05",
            f"V_im_{tag}  vin_m_{tag} vin_{tag} DC 0",
            f"X_id_{tag}  vin_{tag} vbus_{tag} 0 FAST_IDEAL_DIODE_H00B PARAMS: R_INPT={rt:.2f} R_INPB={rpb:.2f} R_INMT={rmt:.2f} R_INMB={rmb:.2f} R_HYS_D={rh:.2f} VOS_CMP={vos:.4f}",
        ]
    lines += [".tran 2u 5m 0 2u", ".control", "run"]
    for tag, *_ in configs:
        # i(V_im_tag) > 0 is forward (vin->vbus), < 0 is REVERSE current (vbus->vin)!
        lines += [
            f"meas tran {tag}_irev_at_m15mv AVG i(V_im_{tag}) from=2.3m to=2.9m",
            f"meas tran {tag}_irev_at_m100mv AVG i(V_im_{tag}) from=3.85m to=3.98m",
            f"meas tran {tag}_irev_fast_peak MIN i(V_im_{tag}) from=3.99m to=4.05m",
            f"meas tran {tag}_irev_ss_3v0 AVG i(V_im_{tag}) from=4.5m to=4.9m",
        ]
    lines += ["quit", ".endc", ".end"]
    return "\n".join(lines), configs

def main():
    ng_ver = get_ngspice_version()
    print(f"Tool verified: {ng_ver}")

    # H01
    cir1, cases1 = build_h01()
    rc1, cmd1, log1, m1 = run_deck("h01_r1f_failure_repro_100db", cir1)
    assert rc1 == 0, f"H01 failed rc={rc1}"
    h01_summary = {"rc": rc1, "cmd": " ".join(cmd1), "gain_bias_and_failure_repro": {}, "reflag_repro": {}}
    for tag, vref, vos, r1, r2, rh, v3v3, gk in cases1:
        vf_an, vr_an = analytical_vth(vref, vos, r1, r2, rh, m1[f"{tag}_hws_hi"])
        vf_sp, vr_sp = m1[f"{tag}_vfall"], m1[f"{tag}_vrise"]
        h01_summary["gain_bias_and_failure_repro"][tag] = {
            "gain_k": gk,
            "analytical_vfall_V": round(vf_an, 6),
            "ngspice_vfall_V": round(vf_sp, 6),
            "vfall_bias_mV": round((vf_sp - vf_an) * 1e3, 3),
            "analytical_vrise_V": round(vr_an, 6),
            "ngspice_vrise_V": round(vr_sp, 6),
            "vrise_bias_mV": round((vr_sp - vr_an) * 1e3, 3),
            "pass_window_3p05_3p10": bool(vf_sp > 3.050 and vr_sp <= 3.100),
        }
    h01_summary["reflag_repro"] = {
        "r1f_lag_glitch_hws_max_V": round(m1["r1f_lag_glitch_hws_max"], 6),
        "r1f_lag_glitch_sdl_max_V": round(m1["r1f_lag_glitch_sdl_max"], 6),
        "r1f_lag_glitch_sdr_max_V": round(m1["r1f_lag_glitch_sdr_max"], 6),
        "reproduces_qa_2p762V_glitch": bool(m1["r1f_lag_glitch_hws_max"] > 2.5),
    }

    # H02
    cir2, cases2 = build_h02()
    rc2, cmd2, log2, m2 = run_deck("h02_h00b_u19_ref35250_tolerance_100db", cir2)
    assert rc2 == 0, f"H02 failed rc={rc2}"
    h02_summary = {"rc": rc2, "cmd": " ".join(cmd2), "corners": {}, "all_ref35_corners_pass_including_50dB": True, "all_ref34_corners_pass_including_50dB": True}
    for tag, vref, vos, r1, r2, rh, v3v3, ref_part in cases2:
        vf_an, vr_an = analytical_vth(vref, vos, r1, r2, rh, m2[f"{tag}_hws_hi"])
        vf_sp, vr_sp = m2[f"{tag}_vfall"], m2[f"{tag}_vrise"]
        hws_3v12 = m2[f"{tag}_hws_3v12"]
        ok = bool(vf_sp > 3.050 and vr_sp <= 3.100 and hws_3v12 >= 2.70)
        if ref_part == "REF35250YBHR" and not ok:
            h02_summary["all_ref35_corners_pass_including_50dB"] = False
        if ref_part == "REF3425IDBVR" and not ok:
            h02_summary["all_ref34_corners_pass_including_50dB"] = False
        h02_summary["corners"][tag] = {
            "ref_part": ref_part,
            "vref_V": round(vref, 6),
            "vos_eff_mV": round(vos * 1e3, 4),
            "analytical_vfall_V": round(vf_an, 6),
            "ngspice_vfall_V": round(vf_sp, 6),
            "vfall_discrepancy_mV": round((vf_sp - vf_an) * 1e3, 3),
            "analytical_vrise_V": round(vr_an, 6),
            "ngspice_vrise_V": round(vr_sp, 6),
            "vrise_discrepancy_mV": round((vr_sp - vr_an) * 1e3, 3),
            "hysteresis_mV": round((vr_sp - vf_sp) * 1e3, 3),
            "margin_above_3p05_mV": round((vf_sp - 3.050) * 1e3, 3),
            "margin_below_3p10_mV": round((3.100 - vr_sp) * 1e3, 3),
            "hws_at_3p12V_V": round(hws_3v12, 6),
            "sdl_at_3p12V_V": round(m2[f"{tag}_sdl_3v12"], 6),
            "sdr_at_3p12V_V": round(m2[f"{tag}_sdr_3v12"], 6),
            "pass": ok,
        }

    # H03
    cir3 = build_h03()
    rc3, cmd3, log3, m3 = run_deck("h03_h00b_startup_lag_and_brownout", cir3)
    assert rc3 == 0, f"H03 failed rc={rc3}"
    h03_pass = (
        m3["lag1p5_hiz_glitch_hws_max"] < 0.05 and
        m3["lag1p5_low_glitch_hws_max"] < 0.05 and
        m3["lag5p0_glitch_hws_max"] < 0.05 and
        m3["lowbatt_2v95_hws_max"] < 0.05 and
        m3["ref0_fault_hws_max"] < 0.05 and
        m3["cyc50_lag_hws_max"] < 0.05 and
        m3["cyc50_brownout_vfall"] > 3.050 and
        m3["cyc50_rec3v12_vrise"] <= 3.100 and
        m3["cyc50_rec3v12_hws_avg"] >= 2.75
    )
    h03_summary = {"rc": rc3, "cmd": " ".join(cmd3), "all_startup_lag_and_cycle_pass": bool(h03_pass), "meas": {k: round(v, 6) for k, v in m3.items()}}

    # H04
    cir4 = build_h04()
    rc4, cmd4, log4, m4 = run_deck("h04_h00b_f03_and_m09_regression", cir4)
    assert rc4 == 0, f"H04 failed rc={rc4}"
    detl_tshed_us = (m4["detl_wc50_tshed_hws"] - 3.00e-3) * 1e6
    detr_tshed_us = (m4["detr_wc50_tshed_hws"] - 3.00e-3) * 1e6
    h04_summary = {
        "rc": rc4, "cmd": " ".join(cmd4),
        "f03_2c_detl_3p5ms_esr130_wc50_v3v3_min_V": round(m4["detl_wc50_v3v3_min"], 6),
        "f03_2c_detl_tshed_us": round(detl_tshed_us, 3),
        "f03_2c_detr_3p5ms_esr130_wc50_v3v3_min_V": round(m4["detr_wc50_v3v3_min"], 6),
        "f03_2c_detr_tshed_us": round(detr_tshed_us, 3),
        "f03_2c_pass_v3v3_gt_3p00_and_tshed_lt_6us": bool(m4["detl_wc50_v3v3_min"] > 3.00 and m4["detr_wc50_v3v3_min"] > 3.00 and detl_tshed_us < 6.0 and detr_tshed_us < 6.0),
        "f03_1c_100mw_esr130_v3v3_min_V": round(m4["c1_100mw_esr130_v3v3_min"], 6),
        "f03_1c_120mw_esr130_v3v3_min_V": round(m4["c1_120mw_esr130_v3v3_min"], 6),
        "counterexample_100mw_pass_120mw_fail_preserved": bool(m4["c1_100mw_esr130_v3v3_min"] > 3.00 and m4["c1_120mw_esr130_v3v3_min"] < 2.80),
        "m09_orig_180mw_v3v3_min_V": round(m4["m09_orig_v3v3_min"], 6),
        "m09_orig_fail_preserved": bool(m4["m09_orig_v3v3_min"] < 2.50),
    }

    # H05
    cir5, configs5 = build_h05()
    rc5, cmd5, log5, m5 = run_deck("h05_u505f_ideal_diode_divider_audit", cir5)
    assert rc5 == 0, f"H05 failed rc={rc5}"
    h05_summary = {"rc": rc5, "cmd": " ".join(cmd5), "cases": {}}
    for tag, rt, rpb, rmt, rmb, rh, vos in configs5:
        iq_4br_uA = 4.0 * (3.8 / (rt + rpb) + 3.8 / (rmt + rmb)) * 1e6
        i_m15 = m5[f"{tag}_irev_at_m15mv"] * 1e3
        i_m100 = m5[f"{tag}_irev_at_m100mv"] * 1e3
        i_pk = m5[f"{tag}_irev_fast_peak"] * 1e3
        i_ss = m5[f"{tag}_irev_ss_3v0"] * 1e6
        h05_summary["cases"][tag] = {
            "R_INPT_ohm": round(rt, 1), "R_INPB_ohm": round(rpb, 1),
            "R_INMT_ohm": round(rmt, 1), "R_INMB_ohm": round(rmb, 1),
            "R_HYS_ohm": round(rh, 1), "VOS_mV": round(vos * 1e3, 2),
            "divider_iq_4branches_uA_at_3p8V": round(iq_4br_uA, 2),
            "i_rev_at_minus15mV_mA": round(i_m15, 4),
            "i_rev_at_minus100mV_mA": round(i_m100, 4),
            "i_rev_fast_step_peak_mA": round(i_pk, 3),
            "i_rev_ss_at_3v0_uA": round(i_ss, 3),
            "blocks_minus15mV_reverse_cleanly": bool(i_m15 >= -0.005),
        }

    out_power = {
        "schema": "zyd_halo_ic01_r1h_h00b_power_validation_v1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "tool_version": ng_ver,
        "portable_relative_includes_only": True,
        "candidate_governance": "ISOLATED_H00B_CANDIDATE_NOT_FROZEN_NOT_FOR_FAB_PENDING_SECONDARY_APPROVAL",
        "h01_r1f_failure_repro_and_gain_audit": h01_summary,
        "h02_h00b_u19_2v5_guaranteed_0_60c_100dB": h02_summary,
        "h03_h00b_ch2_vref_good_startup_blanker": h03_summary,
        "h04_h00b_f03_and_preserved_baselines": h04_summary,
    }
    p_power = os.path.abspath(os.path.join(BASE, "..", "H00B_POWER_TOLERANCE_LEDGER_AND_RESULTS.json"))
    with open(p_power, "w", encoding="utf-8") as f:
        json.dump(out_power, f, indent=2)

    p_u505f = os.path.abspath(os.path.join(BASE, "..", "H00B_U505F_NGSPICE_RAW.json"))
    with open(p_u505f, "w", encoding="utf-8") as f:
        json.dump(h05_summary, f, indent=2)

    print("=== H01 REPRO & GAIN BIAS ===")
    for k, v in h01_summary["gain_bias_and_failure_repro"].items():
        print(f"  {k:20s}: vfall={v['ngspice_vfall_V']:.6f} (bias={v['vfall_bias_mV']:+.3f}mV) vrise={v['ngspice_vrise_V']:.6f} (bias={v['vrise_bias_mV']:+.3f}mV) pass={v['pass_window_3p05_3p10']}")
    print("  R1F lag glitch:", h01_summary["reflag_repro"])

    print("\n=== H02 H00-B 100dB GUARANTEED 0..60C SWEEP ===")
    for k, v in h02_summary["corners"].items():
        print(f"  {k:22s}: [{v['ngspice_vfall_V']:.6f}, {v['ngspice_vrise_V']:.6f}]V hyst={v['hysteresis_mV']:.2f}mV disc={v['vfall_discrepancy_mV']:+.3f}/{v['vrise_discrepancy_mV']:+.3f}mV m_lo={v['margin_above_3p05_mV']:+.2f}mV m_hi={v['margin_below_3p10_mV']:+.2f}mV hws@3.12={v['hws_at_3p12V_V']:.3f}V PASS={v['pass']}")

    print("\n=== H03 STARTUP BLANKER & CYCLE ===")
    print("  ALL PASS:", h03_summary["all_startup_lag_and_cycle_pass"])
    for k, v in h03_summary["meas"].items():
        print(f"  {k:30s}: {v}")

    print("\n=== H04 F03 & PRESERVED BASELINES ===")
    for k, v in h04_summary.items():
        if k not in ("rc", "cmd"):
            print(f"  {k:45s}: {v}")

    print("\n=== H05 U5-05F IDEAL DIODE AUDIT ===")
    for k, v in h05_summary["cases"].items():
        print(f"  {k:15s}: Iq4={v['divider_iq_4branches_uA_at_3p8V']:6.1f}uA | Irev(-15mV)={v['i_rev_at_minus15mV_mA']:+8.4f}mA | Irev(-100mV)={v['i_rev_at_minus100mV_mA']:+8.4f}mA | FastPk={v['i_rev_fast_step_peak_mA']:+7.3f}mA | SS@3V={v['i_rev_ss_at_3v0_uA']:+6.2f}uA | blk15={v['blocks_minus15mV_reverse_cleanly']}")

if __name__ == "__main__":
    main()
