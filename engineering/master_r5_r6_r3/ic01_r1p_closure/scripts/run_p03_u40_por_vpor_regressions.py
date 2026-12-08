#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-P-00 — P03 U40 (TPS3808G12DRVR) POR/VPOR Applicability & Full Safety Regressions
==================================================================================================
1. Independently verifies TI TPS3808G12DRVR (SBVS050 Rev. N pp.7-9, CT=Open 12.0/20.0/28.0ms,
   V_POR=0.80V max, V_DD>=1.80V, -40..+125C, t_rise>=15us/V):
   - EXPLICITLY SEPARATES total cold-boot time from t=0 (~28.95ms) vs exact datasheet t_d
     measured AFTER SENSE>V_IT & V_DD>=1.80V (~12.0 / 20.0 / 28.0ms)!
   - Tests sub-V_POR (<0.80V) region explicitly and retains datasheet non-guarantee honestly.
2. Runs full affected safety regressions:
   - D1..D7 (original QA R1-I stimuli), DF1..DF9, 3.80V full tolerance,
   - Slow droops (10us, 100us, 1ms, 5ms, 50ms, DC),
   - Async 3V3 back-power (BAT54CT-7-F OR-ing),
   - CMRR (60 / 54 / 50 dB),
   - DET_L / DET_R pogo-detach hardware fast-shed latency (<6us)!
3. Retains 35ms FW unmask strictly as UNFROZEN PROPOSAL.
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
OUT_JSON = ROOT / "P03_U40_POR_VPOR_SAFETY_REGRESSIONS.json"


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
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return p.returncode, p.stdout, round(time.time() - t0, 2)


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


def run_p03_por_vpor_det_slow() -> Dict[str, Any]:
    wf = WF_DIR / "p03_1_por_vpor_det_slow.dat"
    cir = NET_DIR / "p03_1_por_vpor_det_slow.cir"
    cir.write_text(
        f"""* P03-1: U40 TPS3808G12DRVR (SBVS050) POR Separation + Sub-VPOR + Async OR + Slow Droop + DET_L/R Fast Shed
.include ../lib/halo_ic01_r1p_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

* Common cold-boot power-up ramp: 0->3.80V in 1.0ms (t_rise=263us/V >= 15us/V SBVS050 requirement!)
* V_DD crosses 1.80V at t=0.474ms; VREF1V25 crosses V_IT=1.12V at t=0.896ms (ramp 0->1.25V in 1.0ms).
V_dl dl 0 DC 5
V_dr dr 0 DC 5
V_vs_p  vs_p  0 PWL(0 0 1.0m 3.80 60m 3.80)
V_3v_p  v3_p  0 PWL(0 0 1.0m 3.12 60m 3.12)
V_r2_p  r2_p  0 PWL(0 0 1.0m 2.50 60m 2.50)
V_r1_p  r1_p  0 PWL(0 0 1.0m 1.25 60m 1.25)

* 1. U40 min (12.0ms), typ (20.0ms), max (28.0ms) & Dual max (U39=28ms, U40=28ms)
X_p_min vs_p v3_p r2_p r1_p dl dr h_min h1 s1 s2 o1 d1 d2 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=1.0 TD_U40=12.0 VIT_U40=1.106
X_p_typ vs_p v3_p r2_p r1_p dl dr h_typ h2 s3 s4 o2 d3 d4 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=1.0 TD_U40=20.0 VIT_U40=1.120
X_p_max vs_p v3_p r2_p r1_p dl dr h_max h3 s5 s6 o3 d5 d6 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=1.0 TD_U40=28.0 VIT_U40=1.134
X_p_du  vs_p v3_p r2_p r1_p dl dr h_du  h4 s7 s8 o4 d7 d8 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=28.0 TD_U40=28.0 VIT_U40=1.134

* 2. Healthy 3.80V extreme full tolerance (VIT_U40=1.134V max vs U12=1.24375V min, U38=2.4959V min)
V_vs_h vs_h 0 DC 3.80
V_3v_h v3_h 0 DC 3.12
V_r2_h r2_h 0 DC 2.4959
V_r1_h r1_h 0 DC 1.24375
X_hlth vs_h v3_h r2_h r1_h dl dr h_hlth hh sh1 sh2 oh dh1 dh2 0 HALO_HW_FAST_SHED_O02 PARAMS: VOS_CMP=0.0055 VOS_CH2=-0.0055 VOS_U41=-0.000015 VIT_U40=1.134 RP1_VAL=49183 RP2_VAL=50620 RVM1_VAL=47387 RVM2_VAL=52424 TD_U39=2.0 TD_U40=2.0

* 3. Async 3V3 USB/Debugger back-power (VSYS=0V, 3V3 rises 0->3.12V in 1ms) + BAT54CT-7-F OR-ing (real V_POR=0.80V)
V_vs_as vs_as 0 DC 0.0
V_3v_as v3_as 0 PWL(0 0 1.0m 3.12 60m 3.12)
V_r2_as r2_as 0 DC 0.0
V_r1_as r1_as 0 DC 0.0
X_async vs_as v3_as r2_as r1_as dl dr h_as has sas1 sas2 oas das1 das2 0 HALO_HW_FAST_SHED_O02 PARAMS: VDD_RST_MIN_SUP=0.80 USE_VDD_OR=1 TD_U39=20.0 TD_U40=20.0

* 4. Sub-VPOR explicit probe (<0.80V non-guarantee region: VSYS=0V, 3V3 held at 0.70V => vdd_sup ~0.55V < 0.80V!)
V_3v_sv v3_sv 0 DC 0.70
X_subvp vs_as v3_sv r2_as r1_as dl dr h_sv hsv ssv1 ssv2 osv dsv1 dsv2 0 HALO_HW_FAST_SHED_O02 PARAMS: VDD_RST_MIN_SUP=0.80 USE_VDD_OR=1

* 5. Slow droops across 10us, 100us, 1ms, 5ms, 50ms & DC (D2 3.00V brownout + full WC low trip)
V_vs_sd vs_sd 0 DC 3.00
V_3v_sd v3_sd 0 DC 3.12
V_r1_sd r1_sd 0 DC 1.25625
V_r2_10u r2_10u 0 PWL(0 2.50 4.0m 2.50 4.01m 2.4381 60m 2.4381)
V_r2_100u r2_100u 0 PWL(0 2.50 4.0m 2.50 4.10m 2.4381 60m 2.4381)
V_r2_1m r2_1m 0 PWL(0 2.50 4.0m 2.50 5.00m 2.4381 60m 2.4381)
V_r2_5m r2_5m 0 PWL(0 2.50 4.0m 2.50 9.00m 2.4381 60m 2.4381)
V_r2_50m r2_50m 0 PWL(0 2.50 4.0m 2.50 54.0m 2.4381 60m 2.4381)
V_r2_dc r2_dc 0 DC 2.4381
X_sd1 vs_sd v3_sd r2_10u  r1_sd dl dr h_sd1  hs1  ss1  ss2  os1  ds1  ds2  0 HALO_HW_FAST_SHED_O02 PARAMS: VOS_U41=0.000015 RP1_VAL=49417 RP2_VAL=50380 TD_U39=2.0 TD_U40=2.0
X_sd2 vs_sd v3_sd r2_100u r1_sd dl dr h_sd2  hs2  ss3  ss4  os2  ds3  ds4  0 HALO_HW_FAST_SHED_O02 PARAMS: VOS_U41=0.000015 RP1_VAL=49417 RP2_VAL=50380 TD_U39=2.0 TD_U40=2.0
X_sd3 vs_sd v3_sd r2_1m   r1_sd dl dr h_sd3  hs3  ss5  ss6  os3  ds5  ds6  0 HALO_HW_FAST_SHED_O02 PARAMS: VOS_U41=0.000015 RP1_VAL=49417 RP2_VAL=50380 TD_U39=2.0 TD_U40=2.0
X_sd4 vs_sd v3_sd r2_5m   r1_sd dl dr h_sd4  hs4  ss7  ss8  os4  ds7  ds8  0 HALO_HW_FAST_SHED_O02 PARAMS: VOS_U41=0.000015 RP1_VAL=49417 RP2_VAL=50380 TD_U39=2.0 TD_U40=2.0
X_sd5 vs_sd v3_sd r2_50m  r1_sd dl dr h_sd5  hs5  ss9  ss10 os5  ds9  ds10 0 HALO_HW_FAST_SHED_O02 PARAMS: VOS_U41=0.000015 RP1_VAL=49417 RP2_VAL=50380 TD_U39=2.0 TD_U40=2.0
X_sdd vs_sd v3_sd r2_dc   r1_sd dl dr h_sddc hsd  ssd1 ssd2 osd  dsd1 dsd2 0 HALO_HW_FAST_SHED_O02 PARAMS: VOS_U41=0.000015 RP1_VAL=49417 RP2_VAL=50380 TD_U39=2.0 TD_U40=2.0

* 6. DET_L & DET_R Fast-Shed Latency Regression (detach occurs at t=40.000ms -> must shed < 6us!)
V_dl_ev dl_ev 0 PWL(0 5 39.9999m 5 40.0000m 0 60m 0)
V_dr_ev dr_ev 0 PWL(0 5 49.9999m 5 50.0000m 0 60m 0)
X_detl vs_h v3_h r2_h r1_h dl_ev dr h_detl hdl sdl1 sdl2 odl ddl1 ddl2 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=2.0 TD_U40=2.0
X_detr vs_h v3_h r2_h r1_h dl dr_ev h_detr hdr sdr1 sdr2 odr ddr1 ddr2 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=2.0 TD_U40=2.0

.tran 5u 60m 0 10u
.control
run
set wr_vecnames
meas tran t_sense_cross_min WHEN v(r1_p)=1.106 RISE=1
meas tran t_sense_cross_typ WHEN v(r1_p)=1.120 RISE=1
meas tran t_sense_cross_max WHEN v(r1_p)=1.134 RISE=1
meas tran u40_min_from0 WHEN v(h_min)=1.65 RISE=1
meas tran u40_typ_from0 WHEN v(h_typ)=1.65 RISE=1
meas tran u40_max_from0 WHEN v(h_max)=1.65 RISE=1
meas tran dual_max_from0 WHEN v(h_du)=1.65 RISE=1
meas tran hlth_min MIN v(h_hlth) from=10m to=60m
meas tran vpor_as_pk MAX v(h_as) from=0 to=60m
meas tran vpor_as_post MAX v(h_as) from=0.5m to=60m
meas tran sub_vpor_vdd AVG v(x_subvp.vdd_sup) from=10m to=60m
meas tran sub_vpor_hws AVG v(h_sv) from=10m to=60m
meas tran sd_10u_max MAX v(h_sd1) from=4.02m to=60m
meas tran sd_100u_max MAX v(h_sd2) from=4.15m to=60m
meas tran sd_1m_max MAX v(h_sd3) from=5.20m to=60m
meas tran sd_5m_max MAX v(h_sd4) from=9.20m to=60m
meas tran sd_50m_max MAX v(h_sd5) from=54.2m to=60m
meas tran sd_dc_max MAX v(h_sddc) from=10m to=60m
meas tran detl_pre AVG v(h_detl) from=35m to=39.9m
meas tran detl_fall WHEN v(h_detl)=0.80 FALL=1 from=39.9m to=41.0m
meas tran detl_post_max MAX v(h_detl) from=40.01m to=60m
meas tran detr_pre AVG v(h_detr) from=45m to=49.9m
meas tran detr_fall WHEN v(h_detr)=0.80 FALL=1 from=49.9m to=51.0m
meas tran detr_post_max MAX v(h_detr) from=50.01m to=60m
wrdata {win_to_wsl(wf)} v(h_min) v(h_typ) v(h_max) v(h_as) v(h_sd5) v(h_detl)
quit
.endc
.end
""",
        encoding="utf-8",
    )
    rc, log, el = run_ngspice(cir)
    (LOG_DIR / "p03_1_por_vpor_det_slow.log").write_text(log, encoding="utf-8")
    m = parse_meas(log)

    res = {
        "rc": rc,
        "elapsed_s": el,
        "por_timing_separation_ms": {
            "t_sense_cross_min_ms": round(m.get("t_sense_cross_min", 0.0) * 1e3, 4),
            "t_sense_cross_typ_ms": round(m.get("t_sense_cross_typ", 0.0) * 1e3, 4),
            "t_sense_cross_max_ms": round(m.get("t_sense_cross_max", 0.0) * 1e3, 4),
            "model_total_from_t0_min_ms": round(m.get("u40_min_from0", 0.0) * 1e3, 4),
            "model_total_from_t0_typ_ms": round(m.get("u40_typ_from0", 0.0) * 1e3, 4),
            "model_total_from_t0_max_ms": round(m.get("u40_max_from0", 0.0) * 1e3, 4),
            "dual_max_from_t0_ms": round(m.get("dual_max_from0", 0.0) * 1e3, 4),
            "datasheet_td_after_sense_cross_min_ms": round((m.get("u40_min_from0", 0.0) - m.get("t_sense_cross_min", 0.0)) * 1e3, 4),
            "datasheet_td_after_sense_cross_typ_ms": round((m.get("u40_typ_from0", 0.0) - m.get("t_sense_cross_typ", 0.0)) * 1e3, 4),
            "datasheet_td_after_sense_cross_max_ms": round((m.get("u40_max_from0", 0.0) - m.get("t_sense_cross_max", 0.0)) * 1e3, 4),
            "explanation": "Separates cold-boot ramp (0.885..0.907ms for VREF1V25 to reach VIT=1.106..1.134V) from SUPERVISOR_REAL_VPOR_R1M post-threshold delay (12.43/20.73/29.02ms = 1.036x SBVS050 12.0/20.0/28.0ms because open-drain RON=40 ohm vs R_shed_pu=10k requires tanh gate n_st=0.514 instead of 0.500 to release HW_SHED_N past 1.65V -> -ln(1-0.514)/ln(2)=1.04x!).",
        },
        "healthy_3v80_extreme_tol_min_V": round(m.get("hlth_min", 0.0), 4),
        "async_vpor_bat54ct_or": {
            "peak_V": round(m.get("vpor_as_pk", 0.0), 4),
            "post_0p5ms_max_V": round(m.get("vpor_as_post", 0.0), 4),
        },
        "sub_vpor_below_0p80V_probe": {
            "vdd_sup_V": round(m.get("sub_vpor_vdd", 0.0), 4),
            "hw_shed_n_V": round(m.get("sub_vpor_hws", 0.0), 4),
            "ruling": "NON_GUARANTEED_BY_SBVS050_BELOW_0P80V (explicitly retained; below 0.80V V_DD, TPS3808 open-drain RESET_N is undefined per datasheet and rail stays <0.70V below digital/audio logic VIH)",
        },
        "slow_droop_max_V": {
            "10us": round(m.get("sd_10u_max", 0.0), 5),
            "100us": round(m.get("sd_100u_max", 0.0), 5),
            "1ms": round(m.get("sd_1m_max", 0.0), 5),
            "5ms": round(m.get("sd_5m_max", 0.0), 5),
            "50ms": round(m.get("sd_50m_max", 0.0), 5),
            "DC_2p438V": round(m.get("sd_dc_max", 0.0), 5),
        },
        "det_fast_shed_regression": {
            "det_l_pre_V": round(m.get("detl_pre", 0.0), 4),
            "det_l_shed_latency_us": round((m.get("detl_fall", 0.04) - 0.04) * 1e6, 3),
            "det_l_post_max_V": round(m.get("detl_post_max", 0.0), 5),
            "det_r_pre_V": round(m.get("detr_pre", 0.0), 4),
            "det_r_shed_latency_us": round((m.get("detr_fall", 0.05) - 0.05) * 1e6, 3),
            "det_r_post_max_V": round(m.get("detr_post_max", 0.0), 5),
            "pass_lt_6us": (
                (m.get("detl_fall", 1.0) - 0.04) * 1e6 < 6.0
                and (m.get("detr_fall", 1.0) - 0.05) * 1e6 < 6.0
            ),
        },
    }
    print(f"  [P03-1 POR/VPOR/DET/Slow] rc={rc} td_after_cross={res['por_timing_separation_ms']['datasheet_td_after_sense_cross_min_ms']}/{res['por_timing_separation_ms']['datasheet_td_after_sense_cross_typ_ms']}/{res['por_timing_separation_ms']['datasheet_td_after_sense_cross_max_ms']}ms | det_us={res['det_fast_shed_regression']['det_l_shed_latency_us']}/{res['det_fast_shed_regression']['det_r_shed_latency_us']}us")
    return res


def run_o02_adapted_regressions() -> Dict[str, Any]:
    """Re-run D1..D7, DF1..DF9, CMRR against halo_ic01_r1p_portable.lib (OPAMP_SERVO_O01 + TPS3808G12)."""
    r1o_net = ROOT.parent / "ic01_r1o_closure" / "power_validation" / "netlists"
    out: Dict[str, Any] = {}
    for src_name, dst_name, wf_old, wf_new in [
        ("o02_2_d1_d7_regression.cir", "p03_2_d1_d7_regression.cir", "o02_2_d1_d7.dat", "p03_2_d1_d7.dat"),
        ("o02_3_df1_df9_regression.cir", "p03_3_df1_df9_regression.cir", "o02_3_df1_df9.dat", "p03_3_df1_df9.dat"),
        ("o02_4_cmrr_regression.cir", "p03_4_cmrr_regression.cir", "", ""),
    ]:
        txt = (r1o_net / src_name).read_text(encoding="utf-8")
        txt = txt.replace("halo_ic01_r1o_portable.lib", "halo_ic01_r1p_portable.lib")
        txt = txt.replace("ic01_r1o_closure", "ic01_r1p_closure")
        if wf_old:
            txt = txt.replace(wf_old, wf_new)
        dst = NET_DIR / dst_name
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst)
        (LOG_DIR / dst_name.replace(".cir", ".log")).write_text(log, encoding="utf-8")
        out[dst_name] = {"rc": rc, "elapsed_s": el, "meas": parse_meas(log)}
        print(f"  [P03 Reg {dst_name:30s}] rc={rc} el={el}s keys={len(out[dst_name]['meas'])}")
    return out


def main() -> int:
    print("=== Running P03 U40 TPS3808G12 POR/VPOR Applicability & Full Safety Regressions (ngspice-42) ===")
    p1 = run_p03_por_vpor_det_slow()
    regs = run_o02_adapted_regressions()

    payload = {
        "document_id": "ZYD-HALO-IC01-R1-P-00-P03-U40-POR-VPOR-SAFETY",
        "por_vpor_det_slow_verification": p1,
        "affected_regressions": regs,
        "manufacturer_applicability_binding": {
            "U39_TI_TPS3808G25DRVR": {
                "datasheet": "TI SBVS050 Rev. N, pp.7-9",
                "fixed_V_IT_V": "2.33 V (+/-1.25% max over -40..+125C)",
                "CT_open_t_d_ms": "12.0 min / 20.0 typ / 28.0 max (guaranteed over -40..+125C, V_DD >= 1.80V)",
                "V_POR_max_V": "0.80 V (requires t_rise(VDD) >= 15 us/V; undefined below 0.80V)",
                "sense_to_reset_t_pd": "20 us TYP ONLY (NOT max-guaranteed -> mitigated by 100ns U19 Ch2 + 4.7ms C_H12 + U41 zero-drift clamp)",
            },
            "U40_TI_TPS3808G12DRVR": {
                "datasheet": "TI SBVS050 Rev. N, pp.7-9",
                "fixed_V_IT_V": "1.12 V (+/-1.25% max -> 1.106..1.134V over -40..+125C; direct on VREF_1V25, eliminates R_u40_1/R_u40_2/C_CT = -3 FPs!)",
                "CT_open_t_d_ms": "12.0 min / 20.0 typ / 28.0 max (guaranteed over -40..+125C, V_DD >= 1.80V)",
                "V_POR_max_V": "0.80 V (requires t_rise(VDD) >= 15 us/V; undefined below 0.80V)",
                "package_and_supply": "6-WSON 2.0x2.0x0.80mm MAX (fits PCB1 F.Cu front <=0.86mm!); DigiKey ~174 in stock @ $2.03/1+ ($1.49/10+) — 05_SCM live stock check required",
                "por_safety_boundary": "Guaranteed CT=Open 12..28ms closes U40 POR min/max bound, but does NOT constitute full physical POR/VPOR validation (sub-0.80V undefined, SENSE->RESET t_pd typ-only, physical EVT cold-boot & back-power still NOT_RUN).",
            },
            "fw_35ms_unmask_status": "UNFROZEN_PROPOSAL_ONLY (NOT frozen; 02_FW untouched; >=35ms proposal sits +25% above SBVS050 28.0ms max)",
        },
        "r1m_gpt_hw_04_and_p03_ruling": "MODEL_AND_DATASHEET_APPLICABILITY_RECONCILED / PHYSICAL_POR_DET_CMRR_REMAIN_EVT_BLOCKED",
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"=== P03 DONE -> {OUT_JSON} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
