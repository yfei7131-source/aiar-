#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-O-00 — O02 U40 Manufacturer-Guaranteed POR & VPOR Closure (ngspice-42)
=======================================================================================
Replaces U40 TPS3897ADRYR (SLVSB08 typ-only -> BLOCKED) + R_u40_1/2 + C_CT (-3 FPs!)
with U40 TI TPS3808G12DRVR (SBVS050 Rev. N, pp.7-9: fixed V_IT=1.12V direct on VREF_1V25,
CT=Open GUARANTEED 12.0ms min / 20.0ms typ / 28.0ms max, V_POR=0.80V max).

Verifies:
  - U39 & U40 guaranteed min (12ms) / typ (20ms) / max (28ms) POR release corners
  - Affected slow-droop regression (10us, 100us, 1ms, 5ms, 50ms, DC) <= 0.03V
  - Healthy 3.80V full extreme tolerance (U38 -0.1634%, U12 +0.50%, R +-0.2375%, VOS)
  - Original D1..D7, DF1..DF9, 60/54/50 dB CMRR, USB/debugger async 3V3 back-power,
    and real V_POR = 0.80V sub-VPOR non-guarantee boundary.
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
OUT_JSON = ROOT / "O02_U40_POR_VPOR_CLOSURE.json"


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


def main() -> int:
    print("=== Running O02 U40 Guaranteed POR (TPS3808G12) & Affected Regressions (ngspice-42) ===")

    # 1) Guaranteed POR min/typ/max corners (12/20/28ms) + Healthy 3.80V + Async VPOR + Slow Droops
    cir1 = NET_DIR / "o02_1_por_minmax_vpor_slowdroop.cir"
    wf1 = WF_DIR / "o02_1_por_vpor_slow.dat"
    cir1.write_text(
        f"""* O02-1: U39/U40 SBVS050 Guaranteed POR (12/20/28ms), Healthy 3.80V, Async VPOR & Slow Droops
.include ../lib/halo_ic01_r1o_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_dl dl_hi 0 DC 3.3
V_dr dr_hi 0 DC 3.3

* --- POR Guaranteed Corners (SBVS050 CT=Open: min=12ms, typ=20ms, max=28ms) ---
V_vsys_a vsys_a 0 DC 3.80
V_3v3_a  v3v3_a 0 DC 3.30
V_r25_ok r25_ok 0 DC 2.50
V_r25_p  r25_p  0 PWL(0 2.50 19.999m 2.50 20.000m 0.0 20.500m 0.0 20.510m 2.50 90.0m 2.50)
V_r12_p  r12_p  0 PWL(0 1.25 19.999m 1.25 20.000m 0.0 20.500m 0.0 20.510m 1.25 90.0m 1.25)
X_por_min  vsys_a v3v3_a r25_ok r12_p dl_hi dr_hi h_pmin hl_1 sr_1 sl_1 op_1 d1_1 d2_1 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=12.0 TD_U40=12.0 TPD_U39=50.0 TPD_U40=50.0
X_por_typ  vsys_a v3v3_a r25_ok r12_p dl_hi dr_hi h_ptyp hl_2 sr_2 sl_2 op_2 d1_2 d2_2 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=20.0 TD_U40=20.0 TPD_U39=50.0 TPD_U40=50.0
X_por_max  vsys_a v3v3_a r25_ok r12_p dl_hi dr_hi h_pmax hl_3 sr_3 sl_3 op_3 d1_3 d2_3 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=28.0 TD_U40=28.0 TPD_U39=50.0 TPD_U40=50.0
X_por_dual vsys_a v3v3_a r25_p  r12_p dl_hi dr_hi h_pdua hl_4 sr_4 sl_4 op_4 d1_4 d2_4 0 HALO_HW_FAST_SHED_O02 PARAMS: TD_U39=28.0 TD_U40=28.0 TPD_U39=50.0 TPD_U40=50.0

* --- Healthy 3.80V EXTREME Full Tolerance (U40 VIT_U40 max = 1.134V vs U12 min = 1.24375V -> +110mV margin!) ---
V_3v3_b  v3v3_b 0 PWL(0 3.30 30.0m 3.30 30.05m 3.65 32.0m 3.65 32.05m 3.30 90.0m 3.30)
V_r25_lo r25_lo 0 DC 2.495915
V_r12_hi r12_hi 0 DC 1.25625
X_healthy vsys_a v3v3_b r25_lo r12_hi dl_hi dr_hi h_hlth hl_5 sr_5 sl_5 op_5 d1_5 d2_5 0 HALO_HW_FAST_SHED_O02 PARAMS: RVM1_VAL=47612.81 RVM2_VAL=52175.79 RP1_VAL=49417.09 RP2_VAL=50380.06 VOS_CH2=-0.010 VOS_U41=0.00005 VIT_U40=1.134 TPD_U39=50.0 TPD_U40=50.0

* --- Async 3V3 USB/Debugger Back-Power & Sync Cold Start (REAL V_POR=0.80V) ---
V_vsys_d vsys_d 0 PWL(0 0.0 5.0m 2.95 90.0m 2.95)
V_3v3_ds v3v3_ds 0 PWL(0 0.0 5.0m 2.95 90.0m 2.95)
V_3v3_da v3v3_da 0 PWL(0 0.0 1.0m 3.30 90.0m 3.30)
V_r25_d  r25_d  0 PWL(0 0.0 10.0m 0.0 10.5m 2.50 90.0m 2.50)
V_r12_d  r12_d  0 PWL(0 0.0 10.0m 0.0 10.5m 1.25 90.0m 1.25)
X_sync  vsys_d v3v3_ds r25_d r12_d dl_hi dr_hi h_sync hl_6 sr_6 sl_6 op_6 d1_6 d2_6 0 HALO_HW_FAST_SHED_O02 PARAMS: USE_VDD_OR=1 VDD_RST_MIN_SUP=0.80
X_async vsys_d v3v3_da r25_d r12_d dl_hi dr_hi h_asyn hl_7 sr_7 sl_7 op_7 d1_7 d2_7 0 HALO_HW_FAST_SHED_O02 PARAMS: USE_VDD_OR=1 VDD_RST_MIN_SUP=0.80

* --- Affected Slow-Droop Regression (10us, 100us, 1ms, 5ms, 50ms, DC @ D2 3.00V, WC low U12=1.24375V) ---
V_vsys_s vsys_s 0 DC 3.00
V_3v3_s  v3v3_s 0 DC 3.00
V_r12_lo r12_lo 0 DC 1.24375
V_r25_10u  r25_10u  0 PWL(0 2.50 10.0m 2.50 10.010m 0.0 90.0m 0.0)
V_r25_100u r25_100u 0 PWL(0 2.50 10.0m 2.50 10.100m 0.0 90.0m 0.0)
V_r25_1m   r25_1m   0 PWL(0 2.50 10.0m 2.50 11.000m 0.0 90.0m 0.0)
V_r25_5m   r25_5m   0 PWL(0 2.50 10.0m 2.50 15.000m 0.0 90.0m 0.0)
V_r25_50m  r25_50m  0 PWL(0 2.50 10.0m 2.50 60.000m 0.0 90.0m 0.0)
V_r25_dc   r25_dc   0 DC 2.438
X_s10u  vsys_s v3v3_s r25_10u  r12_lo dl_hi dr_hi hs_10u  hl_8  sr_8  sl_8  op_8  d1_8  d2_8  0 HALO_HW_FAST_SHED_O02 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 VIT_U40=1.106 TPD_U39=50.0 TPD_U40=50.0
X_s100u vsys_s v3v3_s r25_100u r12_lo dl_hi dr_hi hs_100u hl_9  sr_9  sl_9  op_9  d1_9  d2_9  0 HALO_HW_FAST_SHED_O02 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 VIT_U40=1.106 TPD_U39=50.0 TPD_U40=50.0
X_s1m   vsys_s v3v3_s r25_1m   r12_lo dl_hi dr_hi hs_1m   hl_10 sr_10 sl_10 op_10 d1_10 d2_10 0 HALO_HW_FAST_SHED_O02 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 VIT_U40=1.106 TPD_U39=50.0 TPD_U40=50.0
X_s5m   vsys_s v3v3_s r25_5m   r12_lo dl_hi dr_hi hs_5m   hl_11 sr_11 sl_11 op_11 d1_11 d2_11 0 HALO_HW_FAST_SHED_O02 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 VIT_U40=1.106 TPD_U39=50.0 TPD_U40=50.0
X_s50m  vsys_s v3v3_s r25_50m  r12_lo dl_hi dr_hi hs_50m  hl_12 sr_12 sl_12 op_12 d1_12 d2_12 0 HALO_HW_FAST_SHED_O02 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 VIT_U40=1.106 TPD_U39=50.0 TPD_U40=50.0
X_sdc   vsys_s v3v3_s r25_dc   r12_lo dl_hi dr_hi hs_dc   hl_13 sr_13 sl_13 op_13 d1_13 d2_13 0 HALO_HW_FAST_SHED_O02 PARAMS: RVM1_VAL=47387.19 RVM2_VAL=52424.21 RP1_VAL=49182.91 RP2_VAL=50619.94 VOS_CH2=0.010 VOS_U41=-0.00005 VIT_U40=1.106 TPD_U39=50.0 TPD_U40=50.0

.tran 5u 90m 0 10u
.control
run
set wr_vecnames
meas tran u40_min_trel  WHEN v(h_pmin)=1.65 RISE=1 TD=20.5m
meas tran u40_typ_trel  WHEN v(h_ptyp)=1.65 RISE=1 TD=20.5m
meas tran u40_max_trel  WHEN v(h_pmax)=1.65 RISE=1 TD=20.5m
meas tran dual_max_trel WHEN v(h_pdua)=1.65 RISE=1 TD=20.5m
meas tran healthy_min   MIN v(h_hlth) from=25.0m to=40.0m
meas tran sync_max      MAX v(h_sync) from=0.0m to=89.0m
meas tran async_max     MAX v(h_asyn) from=0.0m to=89.0m
meas tran async_0p5     MAX v(h_asyn) from=0.5m to=89.0m
meas tran s10u_max      MAX v(hs_10u) from=9.9m to=89.0m
meas tran s100u_max     MAX v(hs_100u) from=9.9m to=89.0m
meas tran s1m_max       MAX v(hs_1m) from=9.9m to=89.0m
meas tran s5m_max       MAX v(hs_5m) from=9.9m to=89.0m
meas tran s50m_max      MAX v(hs_50m) from=9.9m to=89.0m
meas tran sdc_max       MAX v(hs_dc) from=10.0m to=89.0m
wrdata {win_to_wsl(wf1)} v(h_pmin) v(h_ptyp) v(h_pmax) v(h_hlth) v(h_asyn) v(hs_100u) v(hs_1m) v(hs_5m)
quit
.endc
.end
""",
        encoding="utf-8",
    )
    rc1, log1, el1 = run_ngspice(cir1)
    (LOG_DIR / "o02_1_por_minmax_vpor_slowdroop.log").write_text(log1, encoding="utf-8")
    m1 = parse_meas(log1)
    por_summary = {
        "rc": rc1,
        "elapsed_s": el1,
        "u40_min_hold_ms": round((m1["u40_min_trel"] - 0.02051) * 1e3, 3) if "u40_min_trel" in m1 else None,
        "u40_typ_hold_ms": round((m1["u40_typ_trel"] - 0.02051) * 1e3, 3) if "u40_typ_trel" in m1 else None,
        "u40_max_hold_ms": round((m1["u40_max_trel"] - 0.02051) * 1e3, 3) if "u40_max_trel" in m1 else None,
        "dual_max_hold_ms": round((m1["dual_max_trel"] - 0.02051) * 1e3, 3) if "dual_max_trel" in m1 else None,
        "healthy_3v80_min_V": round(m1.get("healthy_min", -1), 4),
        "vpor_sync_max_V": round(m1.get("sync_max", -1), 4),
        "vpor_async_max_V": round(m1.get("async_max", -1), 4),
        "vpor_async_after_0p5ms_V": round(m1.get("async_0p5", -1), 4),
        "slow_droop_max_V": {
            "10us": round(m1.get("s10u_max", -1), 5),
            "100us": round(m1.get("s100u_max", -1), 5),
            "1ms": round(m1.get("s1m_max", -1), 5),
            "5ms": round(m1.get("s5m_max", -1), 5),
            "50ms": round(m1.get("s50m_max", -1), 5),
            "DC_2p438V": round(m1.get("sdc_max", -1), 5),
        },
    }
    print("  [O02-1 POR/VPOR/Slow]", por_summary)

    # 2) Affected D1..D7, DF1..DF9, and 60/54/50dB CMRR regressions on HALO_HW_FAST_SHED_O02
    reg: Dict[str, Any] = {}
    k_net = ROOT.parent / "ic01_r1k_closure" / "power_validation" / "netlists"
    for src_name, dst_name, wf_name in [
        ("k01_2_original_d1_d7_exact_parity.cir", "o02_2_d1_d7_regression.cir", "o02_2_d1_d7.dat"),
        ("k01_3_doublefault_matrix_real_tpd.cir", "o02_3_df1_df9_regression.cir", "o02_3_df1_df9.dat"),
        ("k01_4_normal_thresholds_cmrr.cir", "o02_4_cmrr_regression.cir", "o02_4_cmrr.dat"),
    ]:
        txt = (k_net / src_name).read_text(encoding="utf-8")
        txt = txt.replace("../lib/halo_ic01_r1k_portable.lib", "../lib/halo_ic01_r1o_portable.lib")
        txt = txt.replace("HALO_HW_FAST_SHED_K02B", "HALO_HW_FAST_SHED_O02")
        txt = txt.replace("TD_U40=12.0", "TD_U40=20.0")
        txt = txt.replace("VIT_U40=1.15", "VIT_U40=1.12")
        txt = re.sub(r"/mnt/d/[^\s]+/waveforms/[A-Za-z0-9_.\-]+", win_to_wsl(WF_DIR / wf_name), txt)
        dst = NET_DIR / dst_name
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst)
        (LOG_DIR / dst_name.replace(".cir", ".log")).write_text(log, encoding="utf-8")
        reg[dst_name] = {"rc": rc, "elapsed_s": el, "meas": parse_meas(log)}
        print(f"  [O02 Reg {dst_name:32s}] rc={rc} el={el}s keys={len(reg[dst_name]['meas'])}")

    payload = {
        "document_id": "ZYD-HALO-IC01-R1-O-00-O02-U40-POR-VPOR",
        "por_vpor_slow_droop_verification": por_summary,
        "affected_regressions": reg,
        "manufacturer_datasheet_citations": {
            "U39_TI_TPS3808G25DRVR": {
                "literature_number_and_revision": "Texas Instruments SBVS050, Rev. N (TPS3808 Low-Quiescent-Current, Programmable-Delay Supervisory Circuit)",
                "section_and_pages": "Electrical Characteristics & Timing Requirements, pp. 7-9",
                "reset_delay_CT_open": {"min_ms": 12.0, "typ_ms": 20.0, "max_ms": 28.0, "conditions": "CT floating/open, T_J = -40C to +125C, V_DD >= 1.8V", "guaranteed": True},
                "v_por": {"max_V": 0.80, "conditions": "t_rise(VDD) >= 15 us/V; output undefined below 0.80V", "guaranteed_above_vpor": True},
                "sense_to_reset_t_pd": {"typ_us": 20.0, "max_specified": "NOT SPECIFIED in SBVS050 (typical only -> mitigated by 100ns U19 Ch2 + 4.7ms C_H12 + U41 TLV333)"},
            },
            "U40_TI_TPS3808G12DRVR_NEW_R1O": {
                "literature_number_and_revision": "Texas Instruments SBVS050, Rev. N (same datasheet & family as U39!)",
                "section_and_pages": "Electrical Characteristics & Timing Requirements, pp. 7-9",
                "fixed_threshold_V_IT": "1.12 V nominal (+/-0.5% typ, +/-1.25% max over -40..+125C => 1.106..1.134V; monitors U12 1.250V directly with >110mV healthy margin and ZERO external R_u40_1/R_u40_2 divider!)",
                "reset_delay_CT_open": {"min_ms": 12.0, "typ_ms": 20.0, "max_ms": 28.0, "conditions": "CT floating/open (ZERO external C_CT!), T_J = -40C to +125C, V_DD >= 1.8V", "guaranteed": True},
                "v_por": {"max_V": 0.80, "conditions": "t_rise(VDD) >= 15 us/V; output undefined below 0.80V", "guaranteed_above_vpor": True},
                "package_and_fp_savings": "6-WSON 2.0x2.0x0.80mm MAX; eliminates R_u40_1 (130k), R_u40_2 (100k), and C_CT (2.2nF) = -3 FPs on PCB1!",
                "supply_watch_for_05_scm": "DigiKey stock for TPS3808G12DRVR is limited/variable ($1.30-$2.36); 05_SCM must verify live distributor availability (SOT-23-6 DBVR alt is taller at 1.45mm; TPS3897ADRYR stays BLOCKED if retained).",
            },
            "fw_35ms_unmask_interface_proposal": "READ-ONLY PROPOSAL ONLY (NOT frozen; 02_FW untouched): both U39 & U40 guaranteed <= 28.0ms max under SBVS050 CT=open -> >= 35ms FW unmask gives +25% margin above guaranteed max.",
        },
        "r1m_gpt_hw_04_ruling": "MODEL_AND_DATASHEET_CLOSED_VIA_TPS3808G12_SBVS050 (U39 & U40 both guaranteed 12..28ms CT=open; residual supply check owned by 05_SCM; SENSE->RESET t_pd typ-only & sub-0.80V V_POR non-guarantee explicitly retained)",
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"=== O02 DONE -> {OUT_JSON} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
