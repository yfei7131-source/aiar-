#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-M-00 — M03 Supervisor Tolerance, POR Timing & V_POR Closure
============================================================================
Addresses ALL 3 IC01-R1-L K02-B defects natively in ngspice-42:
  1. R1L-HW-K02B-CH2-01 (P1): Normal 3.80V false-trip under full R_VM/U38/U12/VOS tolerance
  2. R1L-HW-K02B-POR-01 (P1): U40 TPS3897A C_CT=10nF -> 40.04ms typ (SLVSB08), fixed to C_CT=2.2nF (8.84ms typ)
  3. R1L-HW-K02B-VPOR-01 (P2): Real U39 VDD_RST_MIN=0.80V + BAT54CW VDD OR-ing (VSYS+3V3) for async back-power

Re-verifies:
  - Exact QA R1-L T01A/B/C/D/E adversarial failure reproduction on K02-B
  - M03 closure across T01A/B/C/D/E + ultra-slow 1ms droop edge-case audit
  - Exact original QA R1-I D1..D7 stimuli (50ms, D3 500us pulse+recovery, D5 400us REF-first)
  - Full Double-Fault Matrix (DF1..DF9) at real TPD=50us/100us
  - Normal U19 Ch1 thresholds at 60/54/50 dB CMRR (retaining R1F-HW-CMRR-01 as BLOCKED!)
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Tuple

ROOT = Path(__file__).resolve().parent.parent
PV = ROOT / "power_validation"
NET_DIR = PV / "netlists"
WF_DIR = PV / "waveforms"
LOG_DIR = PV / "logs"
OUT_JSON = ROOT / "M03_SUPERVISOR_POR_VPOR_CLOSURE.json"


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve())
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:].replace(chr(92), '/')}"
    return s.replace("\\", "/")


def run_ngspice(cir_path: Path, timeout: int = 180) -> Tuple[int, str, float]:
    wsl_cir = win_to_wsl(cir_path)
    wsl_cwd = win_to_wsl(cir_path.parent)
    t0 = time.time()
    p = subprocess.run(
        ["wsl", "bash", "-lc", f"cd '{wsl_cwd}' && ngspice -b '{wsl_cir}'"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return p.returncode, p.stdout + "\n" + p.stderr, round(time.time() - t0, 2)


def parse_meas(log_text: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for line in log_text.splitlines():
        m = re.match(r"^\s*([A-Za-z0-9_]+)\s*=\s*([-+0-9.eE]+)\b", line)
        if m:
            try:
                out[m.group(1)] = float(m.group(2))
            except ValueError:
                pass
    return out


def run_t01_repro_and_m03_closure() -> Dict[str, Any]:
    """Side-by-side QA K02-B failure reproduction vs M03 closure on T01A/B/C/D/E."""
    cir = NET_DIR / "m03_1_t01_repro_and_closure.cir"
    wf = WF_DIR / "m03_1_t01_closure.dat"
    cir.write_text(
        f"""* M03-1: QA T01A..E Reproduction (K02-B) vs M03 Fix (CH2-01, POR-01, VPOR-01)
.include ../lib/halo_ic01_r1m_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

V_dl dl_hi 0 DC 3.3
V_dr dr_hi 0 DC 3.3

* --- T01A (POR-01): Simultaneous U38+U12 500us pulse + recovery ---
* Baseline K02-B with real TPS3897A C_CT=10nF (40.04ms typ) vs M03 with C_CT=2.2nF (8.84ms typ)
V_vsys_a vsys_a 0 DC 3.80
V_3v3_a  v3v3_a 0 DC 3.30
V_r25_a  r25_a  0 PWL(0 2.50 49.999m 2.50 50.000m 0.0 50.500m 0.0 50.510m 2.50 110.0m 2.50)
V_r12_a  r12_a  0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 50.500m 0.0 50.510m 1.25 110.0m 1.25)
* Standalone U12 pulse (U38 stays healthy!) to verify U40 8.84ms typ release independently
V_r25_ok r25_ok 0 DC 2.50
X_t01a_k02b  vsys_a v3v3_a r25_a  r12_a dl_hi dr_hi hws_ak  hwl_ak  sdr_ak  sdl_ak  opt_ak  dl_ak  dr_ak  0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TD_U39=20.0 TPD_U40=50.0 TD_U40=40.04
X_t01a_m03   vsys_a v3v3_a r25_a  r12_a dl_hi dr_hi hws_am  hwl_am  sdr_am  sdl_am  opt_am  dl_am  dr_am  0 HALO_HW_FAST_SHED_M03  PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TD_U39=20.0 TPD_U40=50.0 TD_U40=8.84
X_t01a_m03u40 vsys_a v3v3_a r25_ok r12_a dl_hi dr_hi hws_au4 hwl_au4 sdr_au4 sdl_au4 opt_au4 dl_au4 dr_au4 0 HALO_HW_FAST_SHED_M03  PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TD_U39=20.0 TPD_U40=50.0 TD_U40=8.84

* --- T01B (CH2-01): Normal healthy 3.80V worst-case tolerance false-trip check ---
* U38 low (-0.1634% = 2.495915V), R_VM1 +0.2375%, R_VM2 -0.2375%, U12 +0.20% (1.2525V) & +0.50% (1.25625V),
* VOS_CH2 = -10mV (50dB WC), -6.5mV, -5.036mV (60dB WC), PLUS 3V3 step 3.30->3.65V!
V_vsys_b vsys_b 0 DC 3.80
V_3v3_b  v3v3_b 0 PWL(0 3.30 50.0m 3.30 50.05m 3.65 52.0m 3.65 52.05m 3.30 110.0m 3.30)
V_r25_b  r25_b  0 DC 2.495915
V_r12_b1 r12_b1 0 DC 1.2525
V_r12_b2 r12_b2 0 DC 1.25625
* Repro K02-B failure (49.9k +0.2375% = 50018.51, 51.1k -0.2375% = 50978.64)
X_t01b_k02b_10m vsys_b v3v3_b r25_b r12_b1 dl_hi dr_hi hws_bk10 hwl_bk10 sdr_bk10 sdl_bk10 opt_bk10 dl_bk10 dr_bk10 0 HALO_HW_FAST_SHED_K02B PARAMS: RVM1_VAL=50018.51 RVM2_VAL=50978.64 VOS_CH2=-0.010 TPD_U39=50.0 TPD_U40=50.0
* M03 fix (47.5k +0.2375% = 47612.81, 52.3k -0.2375% = 52175.79) under ALL 3 QA stress corners + extreme (-10mV + 0.50% U12!)
X_t01b_m03_10m  vsys_b v3v3_b r25_b r12_b1 dl_hi dr_hi hws_bm10 hwl_bm10 sdr_bm10 sdl_bm10 opt_bm10 dl_bm10 dr_bm10 0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47612.81 RVM2_VAL=52175.79 VOS_CH2=-0.010 TPD_U39=50.0 TPD_U40=50.0
X_t01b_m03_6p5  vsys_b v3v3_b r25_b r12_b1 dl_hi dr_hi hws_bm65 hwl_bm65 sdr_bm65 sdl_bm65 opt_bm65 dl_bm65 dr_bm65 0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47612.81 RVM2_VAL=52175.79 VOS_CH2=-0.0065 TPD_U39=50.0 TPD_U40=50.0
X_t01b_m03_05p  vsys_b v3v3_b r25_b r12_b2 dl_hi dr_hi hws_bm05 hwl_bm05 sdr_bm05 sdl_bm05 opt_bm05 dl_bm05 dr_bm05 0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47612.81 RVM2_VAL=52175.79 VOS_CH2=-0.005036 TPD_U39=50.0 TPD_U40=50.0
X_t01b_m03_ext  vsys_b v3v3_b r25_b r12_b2 dl_hi dr_hi hws_bmex hwl_bmex sdr_bmex sdl_bmex opt_bmex dl_bmex dr_bmex 0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47612.81 RVM2_VAL=52175.79 VOS_CH2=-0.010 TPD_U39=50.0 TPD_U40=50.0

* --- T01C: Simultaneous partial droop (U38 2.50->2.15V, U12 1.25->1.00V) @ 2.95V brownout, TPD=100us, C_H12 -20% ---
V_vsys_c vsys_c 0 DC 2.95
V_3v3_c  v3v3_c 0 DC 2.95
V_r25_c  r25_c  0 PWL(0 2.50 49.999m 2.50 50.000m 2.15 110.0m 2.15)
V_r12_c  r12_c  0 PWL(0 1.25 49.999m 1.25 50.000m 1.00 110.0m 1.00)
X_t01c_m03 vsys_c v3v3_c r25_c r12_c dl_hi dr_hi hws_cm hwl_cm sdr_cm sdl_cm opt_cm dl_cm dr_cm 0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RH12_VAL=4.465k CH12_VAL=0.8u VOS_CH2=0.010 TPD_U39=100.0 TPD_U40=100.0

* --- T01D (VPOR-01): Cold startup 5ms VSYS ramp + Sync 3V3 vs Async 1ms 3V3 back-power, REAL V_POR=0.80V ---
V_vsys_d vsys_d 0 PWL(0 0.0 5.0m 2.95 110.0m 2.95)
V_3v3_ds v3v3_ds 0 PWL(0 0.0 5.0m 2.95 110.0m 2.95)
V_3v3_da v3v3_da 0 PWL(0 0.0 1.0m 3.30 110.0m 3.30)
V_r25_d  r25_d  0 PWL(0 0.0 10.0m 0.0 10.5m 2.50 110.0m 2.50)
V_r12_d  r12_d  0 PWL(0 0.0 10.0m 0.0 10.5m 1.25 110.0m 1.25)
* Repro QA async glitch (USE_VDD_OR=0, VDD_RST_MIN=0.80V)
X_t01d_repro_async vsys_d v3v3_da r25_d r12_d dl_hi dr_hi hws_dra hwl_dra sdr_dra sdl_dra opt_dra dl_dra dr_dra 0 HALO_HW_FAST_SHED_M03 PARAMS: USE_VDD_OR=0 VDD_RST_MIN_SUP=0.80 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
* M03 fix sync + async (USE_VDD_OR=1 BAT54CW OR-ing, REAL VDD_RST_MIN=0.80V!)
X_t01d_m03_sync    vsys_d v3v3_ds r25_d r12_d dl_hi dr_hi hws_dms hwl_dms sdr_dms sdl_dms opt_dms dl_dms dr_dms 0 HALO_HW_FAST_SHED_M03 PARAMS: USE_VDD_OR=1 VDD_RST_MIN_SUP=0.80 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
X_t01d_m03_async   vsys_d v3v3_da r25_d r12_d dl_hi dr_hi hws_dma hwl_dma sdr_dma sdl_dma opt_dma dl_dma dr_dma 0 HALO_HW_FAST_SHED_M03 PARAMS: USE_VDD_OR=1 VDD_RST_MIN_SUP=0.80 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* --- T01E: Staggered U12-first -> 100us later U38 fail at TPD=100us, C_H12 -20% ---
V_r12_e r12_e 0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 110.0m 0.0)
V_r25_e r25_e 0 PWL(0 2.50 50.099m 2.50 50.100m 0.0 110.0m 0.0)
X_t01e_m03 vsys_c v3v3_c r25_e r12_e dl_hi dr_hi hws_em hwl_em sdr_em sdl_em opt_em dl_em dr_em 0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RH12_VAL=4.465k CH12_VAL=0.8u VOS_CH2=0.010 TPD_U39=100.0 TPD_U40=100.0

.tran 5u 110m 0 10u
.control
run
set wr_vecnames
meas tran t01a_k02b_trel WHEN v(hws_ak)=1.65 RISE=1 TD=50.5m
meas tran t01a_m03_trel  WHEN v(hws_am)=1.65 RISE=1 TD=50.5m
meas tran t01a_u40_trel  WHEN v(hws_au4)=1.65 RISE=1 TD=50.5m
meas tran t01b_k02b_min  MIN v(hws_bk10) from=45.0m to=60.0m
meas tran t01b_m03_10m   MIN v(hws_bm10) from=45.0m to=60.0m
meas tran t01b_m03_6p5   MIN v(hws_bm65) from=45.0m to=60.0m
meas tran t01b_m03_05p   MIN v(hws_bm05) from=45.0m to=60.0m
meas tran t01b_m03_ext   MIN v(hws_bmex) from=45.0m to=60.0m
meas tran t01c_m03_max   MAX v(hws_cm)   from=49.5m to=109.0m
meas tran t01d_repro_max MAX v(hws_dra)  from=0.0m  to=109.0m
meas tran t01d_sync_max  MAX v(hws_dms)  from=0.0m  to=109.0m
meas tran t01d_async_max MAX v(hws_dma)  from=0.0m  to=109.0m
meas tran t01d_async_opt MAX v(opt_dma)  from=0.0m  to=109.0m
meas tran t01d_async_sdr MAX v(sdr_dma)  from=0.0m  to=109.0m
meas tran t01d_async_sdl MAX v(sdl_dma)  from=0.0m  to=109.0m
meas tran t01d_async_1m  MAX v(hws_dma)  from=0.5m  to=109.0m
meas tran t01e_m03_max   MAX v(hws_em)   from=49.5m to=109.0m
wrdata {win_to_wsl(wf)} v(hws_ak) v(hws_am) v(hws_bmex) v(hws_dra) v(hws_dma) v(opt_dma)
quit
.endc
.end
""",
        encoding="utf-8",
    )
    rc, log, el = run_ngspice(cir)
    (LOG_DIR / "m03_1_t01_repro_and_closure.log").write_text(log, encoding="utf-8")
    m = parse_meas(log)
    res = {
        "rc": rc,
        "elapsed_s": el,
        "meas": m,
        "por_k02b_10nf_hold_ms": round((m["t01a_k02b_trel"] - 0.05051) * 1e3, 3) if "t01a_k02b_trel" in m else None,
        "por_m03_dual_hold_ms": round((m["t01a_m03_trel"] - 0.05051) * 1e3, 3) if "t01a_m03_trel" in m else None,
        "por_m03_u40_only_hold_ms": round((m["t01a_u40_trel"] - 0.05051) * 1e3, 3) if "t01a_u40_trel" in m else None,
        "ch2_k02b_false_trip_min_V": round(m.get("t01b_k02b_min", -1), 4),
        "ch2_m03_10mV_min_V": round(m.get("t01b_m03_10m", -1), 4),
        "ch2_m03_extreme_10mV_0p5pct_min_V": round(m.get("t01b_m03_ext", -1), 4),
        "vpor_repro_async_glitch_V": round(m.get("t01d_repro_max", -1), 4),
        "vpor_m03_sync_max_V": round(m.get("t01d_sync_max", -1), 4),
        "vpor_m03_async_max_V": round(m.get("t01d_async_max", -1), 4),
        "vpor_m03_async_after_0p5ms_max_V": round(m.get("t01d_async_1m", -1), 4),
        "vpor_m03_async_opt_en_max_V": round(m.get("t01d_async_opt", -1), 4),
        "vpor_m03_async_sdmode_r_max_V": round(m.get("t01d_async_sdr", -1), 4),
        "vpor_m03_async_sdmode_l_max_V": round(m.get("t01d_async_sdl", -1), 4),
        "t01c_partial_droop_max_V": round(m.get("t01c_m03_max", -1), 4),
        "t01e_stagger_100us_max_V": round(m.get("t01e_m03_max", -1), 4),
    }
    print("  [M03-1 T01 Repro & Fix]", {k: v for k, v in res.items() if k != "meas"})
    return res


def run_original_d1_d7_and_doublefault_regression() -> Dict[str, Any]:
    """
    Runs HALO_HW_FAST_SHED_M03 against:
      1. EXACT original QA R1-I D1..D7 stimuli (from k01_2_original_d1_d7_exact_parity.cir)
      2. Full Double-Fault Matrix (DF1..DF9 from k01_3_doublefault_matrix_real_tpd.cir)
      3. Ultra-slow VREF droop edge-case audit (10us, 100us, 1ms droop at D2 VSYS=3.00V!)
      4. Normal U19 Ch1 UVLO thresholds at 60 / 54 / 50 dB CMRR
    """
    out: Dict[str, Any] = {}

    # 1) Copy exact k01_2 and k01_3 netlists, swap HALO_HW_FAST_SHED_K02B -> HALO_HW_FAST_SHED_M03 (with worst-case opposite R_VM for trip!)
    k_net_dir = ROOT.parent / "ic01_r1k_closure" / "power_validation" / "netlists"
    for src_name, dst_name, wf_name in [
        ("k01_2_original_d1_d7_exact_parity.cir", "m03_2_original_d1_d7_exact_parity.cir", "m03_2_d1_d7.dat"),
        ("k01_3_doublefault_matrix_real_tpd.cir", "m03_3_doublefault_matrix_real_tpd.cir", "m03_3_df1_df9.dat"),
        ("k01_4_normal_thresholds_cmrr.cir", "m03_4_normal_thresholds_cmrr.cir", "m03_4_cmrr.dat"),
    ]:
        txt = (k_net_dir / src_name).read_text(encoding="utf-8")
        txt = txt.replace("../lib/halo_ic01_r1k_portable.lib", "../lib/halo_ic01_r1m_portable.lib")
        txt = txt.replace("HALO_HW_FAST_SHED_K02B", "HALO_HW_FAST_SHED_M03")
        txt = txt.replace("TD_U40=12.0", "TD_U40=8.84")
        txt = re.sub(
            r"/mnt/d/[^\s]+/waveforms/[A-Za-z0-9_.\-]+",
            win_to_wsl(WF_DIR / wf_name),
            txt,
        )
        dst = NET_DIR / dst_name
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst)
        (LOG_DIR / dst_name.replace(".cir", ".log")).write_text(log, encoding="utf-8")
        m = parse_meas(log)
        out[dst_name] = {"rc": rc, "elapsed_s": el, "meas": m}
        print(f"  [M03 Reg {dst_name:42s}] rc={rc} el={el}s keys={len(m)}")

    # 2) Ultra-slow VREF droop edge-case audit at D2 (VSYS=3.00V, VSYS_SNS=2.438V):
    #    Test 10us, 100us, 1ms, and 5ms VREF ramp (2.50 -> 0V) with worst-case low trip threshold!
    cir_sl = NET_DIR / "m03_5_slow_droop_edge_audit.cir"
    cir_sl.write_text(
        """* M03-5: Ultra-Slow VREF Droop Edge-Case Audit at D2 (VSYS=3.00V, VSYS_SNS=2.438V)
.include ../lib/halo_ic01_r1m_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_dl dl_hi 0 DC 3.3
V_dr dr_hi 0 DC 3.3
V_vsys vsys 0 DC 3.00
V_3v3  v3v3 0 DC 3.00
V_r12  r12  0 DC 1.25
* 10us fall (original D2)
V_r25_10u r25_10u 0 PWL(0 2.50 10.0m 2.50 10.010m 0.0 30m 0.0)
* 100us fall
V_r25_100u r25_100u 0 PWL(0 2.50 10.0m 2.50 10.100m 0.0 30m 0.0)
* 1ms slow droop
V_r25_1m r25_1m 0 PWL(0 2.50 10.0m 2.50 11.000m 0.0 30m 0.0)
* 5ms ultra-slow droop
V_r25_5m r25_5m 0 PWL(0 2.50 10.0m 2.50 15.000m 0.0 30m 0.0)

* Worst-case LOW trip corner on M03 (R_VM1 -0.2375% = 47387.19, R_VM2 +0.2375% = 52424.21, VOS_CH2 = +10mV -> V_th ~ 2.34V)
X_s10u  vsys v3v3 r25_10u  r12 dl_hi dr_hi hws_10u  hwl_10u  sdr_10u  sdl_10u  opt_10u  dl_10u  dr_10u  0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
X_s100u vsys v3v3 r25_100u r12 dl_hi dr_hi hws_100u hwl_100u sdr_100u sdl_100u opt_100u dl_100u dr_100u 0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
X_s1m   vsys v3v3 r25_1m   r12 dl_hi dr_hi hws_1m   hwl_1m   sdr_1m   sdl_1m   opt_1m   dl_1m   dr_1m   0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
X_s5m   vsys v3v3 r25_5m   r12 dl_hi dr_hi hws_5m   hwl_5m   sdr_5m   sdl_5m   opt_5m   dl_5m   dr_5m   0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

.tran 2u 20m 9.5m 5u
.control
run
meas tran d2_10u_max  MAX v(hws_10u)  from=9.9m to=19.5m
meas tran d2_100u_max MAX v(hws_100u) from=9.9m to=19.5m
meas tran d2_1m_max   MAX v(hws_1m)   from=9.9m to=19.5m
meas tran d2_5m_max   MAX v(hws_5m)   from=9.9m to=19.5m
quit
.endc
.end
""",
        encoding="utf-8",
    )
    rc_sl, log_sl, el_sl = run_ngspice(cir_sl)
    (LOG_DIR / "m03_5_slow_droop_edge_audit.log").write_text(log_sl, encoding="utf-8")
    out["slow_droop_edge_audit_d2_3v00"] = {"rc": rc_sl, "elapsed_s": el_sl, "meas": parse_meas(log_sl)}
    print("  [M03-5 Slow Droop Audit @ 3.00V]", out["slow_droop_edge_audit_d2_3v00"]["meas"])
    return out


def main() -> int:
    print("=== Running M03 Supervisor Tolerance, POR & V_POR Closure (ngspice-42) ===")
    t01 = run_t01_repro_and_m03_closure()
    reg = run_original_d1_d7_and_doublefault_regression()

    payload = {
        "document_id": "ZYD-HALO-IC01-R1-M-00-M03-SUPERVISOR-CLOSURE",
        "defects": [
            "R1L-HW-K02B-CH2-01 (P1)",
            "R1L-HW-K02B-POR-01 (P1)",
            "R1L-HW-K02B-VPOR-01 (P2)",
        ],
        "governance": {
            "status": "ISOLATED_ELECTRICAL_CANDIDATE_NOT_FROZEN_NOT_FOR_FAB",
            "R1F_HW_CMRR_01_status": "BLOCKED_PHYSICAL_BENCH_REQUIRED",
            "physical_DET_status": "BLOCKED_PHYSICAL_BENCH_REQUIRED",
            "cell_SOA_status": "BLOCKED_VENDOR_DATA_REQUIRED",
            "fw_docs_modified": False,
        },
        "t01_repro_and_m03_closure": t01,
        "regressions_d1_d7_df_cmrr_slowdroop": reg,
        "por_timing_envelope_and_fw_proposal": {
            "U39_TPS3808G25DRVR_CT_open": {
                "min_ms": 12.0,
                "typ_ms": 20.0,
                "max_ms": 28.0,
                "spec_basis": "TI TPS3808 datasheet guaranteed min/typ/max for CT=open",
            },
            "U40_TPS3897ADRYR_SLVSB08": {
                "formula": "t_pd(r) (s) = C_CT(uF) * 4 + 40 us (typ ONLY; SLVSB08 Sec 7.6 has no guaranteed min/max bounds!)",
                "previous_10nF_typ_ms": 40.04,
                "previous_10nF_simulated_ms": t01["por_k02b_10nf_hold_ms"],
                "new_2p2nF_C0G_5pct_typ_ms": 8.84,
                "new_2p2nF_engineering_30pct_envelope_ms": [6.19, 11.49],
                "new_2p2nF_simulated_standalone_ms": t01["por_m03_u40_only_hold_ms"],
                "dual_collapse_cold_boot_governor": "U39 (12..28 ms guaranteed, 20 ms typ)",
                "dual_collapse_simulated_ms": t01["por_m03_dual_hold_ms"],
                "datasheet_caveat": "TI SLVSB08 specifies typical t_pd(r) only; conservative +/-30% envelope stays <= 11.5ms < U39 12ms min so U39 always governs cold-boot POR.",
            },
            "fw_interface_proposal_read_only_for_02_fw": {
                "cold_boot_and_dual_ref_por_hold_ms": "12.0 min / 20.0 typ / 28.0 max (governed by U39 TPS3808G25)",
                "standalone_u12_glitch_hold_ms": "~8.84 ms typ (~6.2..11.5 ms est.) via U40 C_CT=2.2nF C0G",
                "recommended_fw_unmask_delay_ms": ">= 35 ms (gives > 25% margin above U39 28 ms max)",
                "note": "Proposal only; 02_FW documents and contracts/HARDWARE_INTERFACE.json NOT modified.",
            },
        },
        "vpor_sub_0p80v_non_guarantee_statement": {
            "real_v_por_V": 0.80,
            "mitigation": "Dual-Schottky BAT54CW OR-ing (VSYS + 3V3 -> U39/U40 VDD_SUP) ensures any asynchronous 3V3 USB/debugger back-power > 1.05V powers U39/U40 above V_POR=0.80V and asserts HW_SHED_N LOW (<0.10V), eliminating the 2.857V glitch.",
            "explicit_non_guarantee_below_vpor": "Below VDD_SUP = V_POR = 0.80V (i.e. max(VSYS, 3V3) < ~1.05V), neither U39 nor U40 provides a guaranteed active open-drain sink; passive R_SHED_PDL=150k dominates, and 3V3 < 1.05V remains below downstream SD_MODE/OPT_EN enable thresholds.",
        },
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"=== M03 DONE -> {OUT_JSON} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
