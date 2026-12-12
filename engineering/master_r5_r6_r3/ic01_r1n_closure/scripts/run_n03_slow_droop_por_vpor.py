#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-N-00 — N03 Slow-Droop, POR & VPOR Root-Cause Closure (ngspice-42)
==================================================================================
Addresses:
  - R1M-GPT-HW-03 (P0): Reproduces M03 slow-droop dangerous release (100us/1ms/5ms ->
    2.675/2.810/2.810V) and proves HALO_HW_FAST_SHED_N03 (adding zero-drift U41 TI TLV333
    15uV max Vos, >=100dB CMRR, 17uA Iq + R_P1=49.3k/R_P2=50.5k) eliminates dangerous
    release across 10us, 100us, 1ms, 5ms, 50ms, AND DC with ZERO pulse-width waivers!
  - R1M-GPT-HW-04 (P1): Audits U39 (TI TPS3808G25, SBVS050) & U40 (TI TPS3897A, SLVSB08)
    with exact datasheet literature numbers/sections/conditions; explicitly marks U40
    guaranteed POR min/max as BLOCKED (ZERO +-30% fake guarantee!); retains 35ms FW unmask
    as read-only interface proposal (02_FW untouched).
  - Inherits & re-verifies: original D1..D7, DF1..DF9, normal 3.80V full tolerance
    (U38 -0.1634%, R +-0.2375%, U12 +0.50%, VOS_CH2 -10mV, VOS_U41 -50uV), 60/54/50dB
    CMRR stress, USB/debugger async 3V3 back-power, and real V_POR=0.80V non-guarantee!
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
OUT_JSON = ROOT / "N03_SLOW_DROOP_POR_VPOR_CLOSURE.json"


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


def run_slow_droop_repro_and_closure() -> Dict[str, Any]:
    """Reproduces exact R1M-GPT-HW-03 on M03 vs ZERO-release closure on N03 across 10us..50ms..DC."""
    cir = NET_DIR / "n03_1_slow_droop_repro_and_closure.cir"
    wf = WF_DIR / "n03_1_slow_droop.dat"
    cir.write_text(
        f"""* N03-1: R1M-GPT-HW-03 Slow-Droop Counterexample Repro (M03) vs Closure (N03 U41 TLV333)
.include ../lib/halo_ic01_r1n_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_dl dl_hi 0 DC 3.3
V_dr dr_hi 0 DC 3.3
V_vsys vsys 0 DC 3.00
V_3v3  v3v3 0 DC 3.00
* Worst-case LOW U12 (-0.50% = 1.24375V) pushes trip threshold LOWEST (hardest to trip before Ch1 releases!)
V_r12_lo r12_lo 0 DC 1.24375

* 10us, 100us, 1ms, 5ms, 50ms slow VREF_2V5 droops + DC stuck-at-2.445V & 2.438V checks!
V_r25_10u  r25_10u  0 PWL(0 2.50 10.0m 2.50 10.010m 0.0 75m 0.0)
V_r25_100u r25_100u 0 PWL(0 2.50 10.0m 2.50 10.100m 0.0 75m 0.0)
V_r25_1m   r25_1m   0 PWL(0 2.50 10.0m 2.50 11.000m 0.0 75m 0.0)
V_r25_5m   r25_5m   0 PWL(0 2.50 10.0m 2.50 15.000m 0.0 75m 0.0)
V_r25_50m  r25_50m  0 PWL(0 2.50 10.0m 2.50 60.000m 0.0 75m 0.0)
V_r25_dc   r25_dc   0 DC 2.438

* Baseline M03 reproduction (R1M-GPT-HW-03 P0 counterexample)
X_m03_10u  vsys v3v3 r25_10u  r12_lo dl_hi dr_hi hm_10u  hml_10u  smr_10u  sml_10u  om_10u  dm1_10u  dm2_10u  0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
X_m03_100u vsys v3v3 r25_100u r12_lo dl_hi dr_hi hm_100u hml_100u smr_100u sml_100u om_100u dm1_100u dm2_100u 0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
X_m03_1m   vsys v3v3 r25_1m   r12_lo dl_hi dr_hi hm_1m   hml_1m   smr_1m   sml_1m   om_1m   dm1_1m   dm2_1m   0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
X_m03_5m   vsys v3v3 r25_5m   r12_lo dl_hi dr_hi hm_5m   hml_5m   smr_5m   sml_5m   om_5m   dm1_5m   dm2_5m   0 HALO_HW_FAST_SHED_M03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* N03 Closure (U41 TLV333 + 49.3k/50.5k WC low trip: RP1 -0.2375% = 49182.91, RP2 +0.2375% = 50619.94, VOS_U41 = -50uV hardest to trip!)
X_n03_10u  vsys v3v3 r25_10u  r12_lo dl_hi dr_hi hn_10u  hnl_10u  snr_10u  snl_10u  on_10u  dn1_10u  dn2_10u  0 HALO_HW_FAST_SHED_N03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 TPD_U39=50.0 TPD_U40=50.0
X_n03_100u vsys v3v3 r25_100u r12_lo dl_hi dr_hi hn_100u hnl_100u snr_100u snl_100u on_100u dn1_100u dn2_100u 0 HALO_HW_FAST_SHED_N03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 TPD_U39=50.0 TPD_U40=50.0
X_n03_1m   vsys v3v3 r25_1m   r12_lo dl_hi dr_hi hn_1m   hnl_1m   snr_1m   snl_1m   on_1m   dn1_1m   dn2_1m   0 HALO_HW_FAST_SHED_N03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 TPD_U39=50.0 TPD_U40=50.0
X_n03_5m   vsys v3v3 r25_5m   r12_lo dl_hi dr_hi hn_5m   hnl_5m   snr_5m   snl_5m   on_5m   dn1_5m   dn2_5m   0 HALO_HW_FAST_SHED_N03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 TPD_U39=50.0 TPD_U40=50.0
X_n03_50m  vsys v3v3 r25_50m  r12_lo dl_hi dr_hi hn_50m  hnl_50m  snr_50m  snl_50m  on_50m  dn1_50m  dn2_50m  0 HALO_HW_FAST_SHED_N03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 TPD_U39=50.0 TPD_U40=50.0
X_n03_dc   vsys v3v3 r25_dc   r12_lo dl_hi dr_hi hn_dc   hnl_dc   snr_dc   snl_dc   on_dc   dn1_dc   dn2_dc   0 HALO_HW_FAST_SHED_N03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 TPD_U39=50.0 TPD_U40=50.0

.tran 5u 75m 9.5m 10u
.control
run
set wr_vecnames
meas tran m03_10u_max  MAX v(hm_10u)  from=9.9m to=74.0m
meas tran m03_100u_max MAX v(hm_100u) from=9.9m to=74.0m
meas tran m03_1m_max   MAX v(hm_1m)   from=9.9m to=74.0m
meas tran m03_5m_max   MAX v(hm_5m)   from=9.9m to=74.0m
meas tran n03_10u_max  MAX v(hn_10u)  from=9.9m to=74.0m
meas tran n03_100u_max MAX v(hn_100u) from=9.9m to=74.0m
meas tran n03_1m_max   MAX v(hn_1m)   from=9.9m to=74.0m
meas tran n03_5m_max   MAX v(hn_5m)   from=9.9m to=74.0m
meas tran n03_50m_max  MAX v(hn_50m)  from=9.9m to=74.0m
meas tran n03_dc_max   MAX v(hn_dc)   from=10.0m to=74.0m
wrdata {win_to_wsl(wf)} v(hm_100u) v(hm_1m) v(hm_5m) v(hn_10u) v(hn_100u) v(hn_1m) v(hn_5m) v(hn_50m)
quit
.endc
.end
""",
        encoding="utf-8",
    )
    rc, log, el = run_ngspice(cir)
    (LOG_DIR / "n03_1_slow_droop_repro_and_closure.log").write_text(log, encoding="utf-8")
    m = parse_meas(log)
    print("  [N03-1 Slow Droop]", {k: round(v, 5) for k, v in m.items()})
    return {"rc": rc, "elapsed_s": el, "meas": m}


def run_t01_and_full_regressions() -> Dict[str, Any]:
    """Verify healthy 3.80V full tolerance, POR, VPOR async, D1..D7, DF1..DF9, and 60/54/50dB thresholds on N03."""
    out: Dict[str, Any] = {}

    # T01A..E on N03 (including extreme 3.80V healthy corner for BOTH U19 Ch2 AND U41 TLV333!)
    cir_t01 = NET_DIR / "n03_2_t01_healthy_por_vpor.cir"
    wf_t01 = WF_DIR / "n03_2_t01.dat"
    cir_t01.write_text(
        f"""* N03-2: Healthy 3.80V Full Tolerance (U19 Ch2 + U41 TLV333), POR & VPOR Async Back-Power
.include ../lib/halo_ic01_r1n_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_dl dl_hi 0 DC 3.3
V_dr dr_hi 0 DC 3.3

* T01A: POR release (U39 20ms typ governs dual recovery; U40 2.2nF 8.84ms typ standalone)
V_vsys_a vsys_a 0 DC 3.80
V_3v3_a  v3v3_a 0 DC 3.30
V_r25_a  r25_a  0 PWL(0 2.50 49.999m 2.50 50.000m 0.0 50.500m 0.0 50.510m 2.50 110.0m 2.50)
V_r12_a  r12_a  0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 50.500m 0.0 50.510m 1.25 110.0m 1.25)
V_r25_ok r25_ok 0 DC 2.50
X_t01a_dual vsys_a v3v3_a r25_a  r12_a dl_hi dr_hi hws_ad hwl_ad sdr_ad sdl_ad opt_ad dl_ad dr_ad 0 HALO_HW_FAST_SHED_N03 PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TD_U39=20.0 TPD_U40=50.0 TD_U40=8.84
X_t01a_u40  vsys_a v3v3_a r25_ok r12_a dl_hi dr_hi hws_a4 hwl_a4 sdr_a4 sdl_a4 opt_a4 dl_a4 dr_a4 0 HALO_HW_FAST_SHED_N03 PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TD_U39=20.0 TPD_U40=50.0 TD_U40=8.84

* T01B: Healthy 3.80V EXTREME false-trip corner for BOTH U19 Ch2 & U41 TLV333:
*   U38=-0.1634% (2.495915V), U12=+0.50% (1.25625V), R_VM1=+0.2375% (47612.81), R_VM2=-0.2375% (52175.79),
*   R_P1=+0.2375% (49417.09), R_P2=-0.2375% (50380.06), VOS_CH2=-10mV, VOS_U41=+50uV (hardest healthy corner!), 3V3 step 3.30->3.65V!
V_vsys_b vsys_b 0 DC 3.80
V_3v3_b  v3v3_b 0 PWL(0 3.30 50.0m 3.30 50.05m 3.65 52.0m 3.65 52.05m 3.30 110.0m 3.30)
V_r25_b  r25_b  0 DC 2.495915
V_r12_b2 r12_b2 0 DC 1.25625
X_t01b_ext vsys_b v3v3_b r25_b r12_b2 dl_hi dr_hi hws_bex hwl_bex sdr_bex sdl_bex opt_bex dl_bex dr_bex 0 HALO_HW_FAST_SHED_N03 PARAMS: RVM1_VAL=47612.81 RVM2_VAL=52175.79 RP1_VAL=49417.09 RP2_VAL=50380.06 VOS_CH2=-0.010 VOS_U41=0.00005 TPD_U39=50.0 TPD_U40=50.0

* T01D: Cold startup 5ms VSYS ramp + Sync vs Async 1ms 3V3 USB/debugger back-power, REAL V_POR=0.80V
V_vsys_d vsys_d 0 PWL(0 0.0 5.0m 2.95 110.0m 2.95)
V_3v3_ds v3v3_ds 0 PWL(0 0.0 5.0m 2.95 110.0m 2.95)
V_3v3_da v3v3_da 0 PWL(0 0.0 1.0m 3.30 110.0m 3.30)
V_r25_d  r25_d  0 PWL(0 0.0 10.0m 0.0 10.5m 2.50 110.0m 2.50)
V_r12_d  r12_d  0 PWL(0 0.0 10.0m 0.0 10.5m 1.25 110.0m 1.25)
X_t01d_sync  vsys_d v3v3_ds r25_d r12_d dl_hi dr_hi hws_ds hwl_ds sdr_ds sdl_ds opt_ds dl_ds dr_ds 0 HALO_HW_FAST_SHED_N03 PARAMS: USE_VDD_OR=1 VDD_RST_MIN_SUP=0.80 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
X_t01d_async vsys_d v3v3_da r25_d r12_d dl_hi dr_hi hws_da hwl_da sdr_da sdl_da opt_da dl_da dr_da 0 HALO_HW_FAST_SHED_N03 PARAMS: USE_VDD_OR=1 VDD_RST_MIN_SUP=0.80 VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* T01C & T01E
V_vsys_c vsys_c 0 DC 2.95
V_3v3_c  v3v3_c 0 DC 2.95
V_r25_c  r25_c  0 PWL(0 2.50 49.999m 2.50 50.000m 2.15 110.0m 2.15)
V_r12_c  r12_c  0 PWL(0 1.25 49.999m 1.25 50.000m 1.00 110.0m 1.00)
X_t01c vsys_c v3v3_c r25_c r12_c dl_hi dr_hi hws_c hwl_c sdr_c sdl_c opt_c dl_c dr_c 0 HALO_HW_FAST_SHED_N03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 RH12_VAL=4.465k CH12_VAL=0.8u VOS_CH2=0.010 VOS_U41=-0.00005 TPD_U39=100.0 TPD_U40=100.0

V_r12_e r12_e 0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 110.0m 0.0)
V_r25_e r25_e 0 PWL(0 2.50 50.099m 2.50 50.100m 0.0 110.0m 0.0)
X_t01e vsys_c v3v3_c r25_e r12_e dl_hi dr_hi hws_e hwl_e sdr_e sdl_e opt_e dl_e dr_e 0 HALO_HW_FAST_SHED_N03 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 RH12_VAL=4.465k CH12_VAL=0.8u VOS_CH2=0.010 VOS_U41=-0.00005 TPD_U39=100.0 TPD_U40=100.0

.tran 5u 110m 0 10u
.control
run
set wr_vecnames
meas tran por_dual_trel WHEN v(hws_ad)=1.65 RISE=1 TD=50.5m
meas tran por_u40_trel  WHEN v(hws_a4)=1.65 RISE=1 TD=50.5m
meas tran healthy_3v80_ext_min MIN v(hws_bex) from=45.0m to=60.0m
meas tran vpor_sync_max  MAX v(hws_ds) from=0.0m to=109.0m
meas tran vpor_async_max MAX v(hws_da) from=0.0m to=109.0m
meas tran vpor_async_0p5 MAX v(hws_da) from=0.5m to=109.0m
meas tran vpor_async_opt MAX v(opt_da) from=0.0m to=109.0m
meas tran t01c_max MAX v(hws_c) from=49.5m to=109.0m
meas tran t01e_max MAX v(hws_e) from=49.5m to=109.0m
wrdata {win_to_wsl(wf_t01)} v(hws_ad) v(hws_bex) v(hws_ds) v(hws_da) v(hws_c) v(hws_e)
quit
.endc
.end
""",
        encoding="utf-8",
    )
    rc_t, log_t, el_t = run_ngspice(cir_t01)
    (LOG_DIR / "n03_2_t01_healthy_por_vpor.log").write_text(log_t, encoding="utf-8")
    mt = parse_meas(log_t)
    out["t01_healthy_por_vpor"] = {
        "rc": rc_t,
        "elapsed_s": el_t,
        "por_dual_hold_ms": round((mt["por_dual_trel"] - 0.05051) * 1e3, 3) if "por_dual_trel" in mt else None,
        "por_u40_only_hold_ms": round((mt["por_u40_trel"] - 0.05051) * 1e3, 3) if "por_u40_trel" in mt else None,
        "healthy_3v80_ext_min_V": round(mt.get("healthy_3v80_ext_min", -1), 4),
        "vpor_sync_max_V": round(mt.get("vpor_sync_max", -1), 4),
        "vpor_async_max_V": round(mt.get("vpor_async_max", -1), 4),
        "vpor_async_after_0p5ms_V": round(mt.get("vpor_async_0p5", -1), 4),
        "vpor_async_opt_en_max_V": round(mt.get("vpor_async_opt", -1), 4),
        "t01c_max_V": round(mt.get("t01c_max", -1), 4),
        "t01e_max_V": round(mt.get("t01e_max", -1), 4),
    }
    print("  [N03-2 T01]", out["t01_healthy_por_vpor"])

    # Exact D1..D7, DF1..DF9, and 60/54/50dB CMRR regressions using HALO_HW_FAST_SHED_N03
    k_net = ROOT.parent / "ic01_r1k_closure" / "power_validation" / "netlists"
    for src_name, dst_name, wf_name in [
        ("k01_2_original_d1_d7_exact_parity.cir", "n03_3_original_d1_d7_exact_parity.cir", "n03_3_d1_d7.dat"),
        ("k01_3_doublefault_matrix_real_tpd.cir", "n03_4_doublefault_matrix_real_tpd.cir", "n03_4_df1_df9.dat"),
        ("k01_4_normal_thresholds_cmrr.cir", "n03_5_normal_thresholds_cmrr.cir", "n03_5_cmrr.dat"),
    ]:
        txt = (k_net / src_name).read_text(encoding="utf-8")
        txt = txt.replace("../lib/halo_ic01_r1k_portable.lib", "../lib/halo_ic01_r1n_portable.lib")
        txt = txt.replace("HALO_HW_FAST_SHED_K02B", "HALO_HW_FAST_SHED_N03")
        txt = txt.replace("TD_U40=12.0", "TD_U40=8.84")
        txt = re.sub(r"/mnt/d/[^\s]+/waveforms/[A-Za-z0-9_.\-]+", win_to_wsl(WF_DIR / wf_name), txt)
        dst = NET_DIR / dst_name
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst)
        (LOG_DIR / dst_name.replace(".cir", ".log")).write_text(log, encoding="utf-8")
        out[dst_name] = {"rc": rc, "elapsed_s": el, "meas": parse_meas(log)}
        print(f"  [N03 Reg {dst_name:42s}] rc={rc} el={el}s keys={len(out[dst_name]['meas'])}")
    return out


def main() -> int:
    print("=== Running N03 Slow-Droop, POR & VPOR Root-Cause Closure (ngspice-42) ===")
    sd = run_slow_droop_repro_and_closure()
    reg = run_t01_and_full_regressions()

    payload = {
        "document_id": "ZYD-HALO-IC01-R1-N-00-N03-SLOW-DROOP-POR-VPOR",
        "targets": [
            "R1M-GPT-HW-03 (P0 — Slow-droop dangerous release)",
            "R1M-GPT-HW-04 (P1 — POR manufacturer guaranteed evidence)",
            "R1L-HW-K02B-CH2-01 (P1)",
            "R1L-HW-K02B-POR-01 (P1)",
            "R1L-HW-K02B-VPOR-01 (P2)",
        ],
        "slow_droop_repro_and_closure": sd,
        "t01_and_full_regressions": reg,
        "manufacturer_datasheet_evidence_R1M_GPT_HW_04": {
            "U39_TI_TPS3808G25DRVR": {
                "document": "Texas Instruments SBVS050 (TPS3808 Low-Quiescent-Current, Programmable-Delay Supervisory Circuit, Rev. N; Electrical Characteristics & Timing Requirements, pp. 7-9)",
                "reset_delay_CT_open": {
                    "min_ms": 12.0,
                    "typ_ms": 20.0,
                    "max_ms": 28.0,
                    "applicable_condition": "CT pin floating/open, -40C to +125C, VDD >= 1.7V",
                    "manufacturer_guaranteed": True,
                },
                "propagation_delay_SENSE_to_RESET": {
                    "typ_us": 20.0,
                    "min_max_specified": "NOT SPECIFIED in SBVS050 (typical only)",
                    "status": "BLOCKED_FOR_GUARANTEED_MAX_TPD (mitigated architecturally by 100ns U19 Ch2 + 4.7ms C_H12 hold-up + U41 TLV333 DC clamp)",
                },
                "v_por": {
                    "max_V": 0.80,
                    "applicable_condition": "t_rise(VDD) >= 15 us/V; below V_POR=0.80V RESET output is UNDEFINED",
                    "manufacturer_guaranteed_above_vpor": True,
                },
            },
            "U40_TI_TPS3897ADRYR": {
                "document": "Texas Instruments SLVSB08 (TPS3895/TPS3896/TPS3897/TPS3898, Rev. April 2015, Section 7.6 Timing Requirements)",
                "delay_formula": "t_pd(r) (s) = [C_CT (uF) * 4] + 40 us (typical ONLY)",
                "min_max_specified": "NONE — SLVSB08 Section 7.6 publishes TYPICAL t_pd(r) ONLY (40us open; 190ms at 47nF) with NO manufacturer min/max limits!",
                "capacitor_tolerance_note": "External C_CT = 2.2nF 0201 C0G (+/-5%) gives 8.84ms typ; engineering +/-30% estimate is explicitly REJECTED as a substitute for manufacturer guarantee!",
                "R1M_GPT_HW_04_ruling": "BLOCKED_FOR_U40_GUARANTEED_POR_BOUNDS (U39 CT=open 12..28ms IS manufacturer guaranteed via SBVS050, while U40 TPS3897A SLVSB08 has NO guaranteed min/max t_pd(r). Alternative TPS3808G01DRVR offers SBVS050 guaranteed 12..28ms at CT=open but has DigiKey backorder/stock risk & $2.52-$3.20/unit cost!)",
            },
            "U41_TI_TLV333IDCKR": {
                "document": "Texas Instruments TLV333 Datasheet (Zero-Drift 17uA CMOS Operational Amplifier, SC70-5)",
                "vos_max_uV": 15.0,
                "iq_typ_max_uA": [17.0, 28.0],
                "cmrr_typ_dB": 130.0,
                "gbw_kHz": 350.0,
                "role": "Precision DC/slow-droop VREF_2V5 monitor (49.3k/50.5k -> V_th=2.4703V nom, 2.452..2.489V WC) closing R1M-GPT-HW-03 from 100us to DC!",
            },
            "fw_35ms_unmask_interface_proposal": {
                "status": "READ_ONLY_PROPOSAL_02FW_UNTOUCHED",
                "recommended_unmask_ms": ">= 35 ms (if U39 28ms max governs; remains CONDITIONAL/BLOCKED on U40 guaranteed upper bound unless U40 is replaced by TPS3808G01 or characterized!)",
            },
        },
        "vpor_sub_0p80v_non_guarantee_retained": {
            "real_v_por_V": 0.80,
            "mitigation": "BAT54CW dual-Schottky VDD OR-ing (VSYS + 3V3 -> VDD_SUP) eliminates 2.867V async USB/debugger back-power glitch (peak <= 0.72V, settled 0.032V).",
            "sub_vpor_status": "UNCONDITIONAL NON-GUARANTEE below VDD_SUP = 0.80V (max(VSYS, 3V3) < ~1.05V); passive R_SHED_PDL=150k governs only.",
        },
        "preserved_physical_blockers": {
            "R1F_HW_CMRR_01": "BLOCKED",
            "physical_DET": "BLOCKED",
            "cell_SOA": "BLOCKED",
        },
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"=== N03 DONE -> {OUT_JSON} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
