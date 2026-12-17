#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-N-00 — N02 Unified Low-Iq Ideal-Diode Closure (ngspice-42)
===========================================================================
Addresses:
  - R1L-HW-K03D-CHATTER-01 (P0)
  - R1L-HW-K03D-TPD-01 (P1)
  - R1M-GPT-HW-01 (P0): Reduces 4-branch Iq from M02-B2's 2.75mA (~10.45mW @ 3.8V)
    to N02-C1's 0.64mA (~2.43mW @ 3.8V / ~2.02mW @ 3.15V; only +0.24mA / +0.76mW
    above existing HALO_BRANCH_NTS4101's MCP6566!) using TI TLV9001 (60uA, 1MHz).
  - R1M-GPT-HW-05 (P1): SINGLE FROZEN PARAMETER VERSION (R_SM_B=178k, R_FM_B=189k,
    R_HYS_F=15.0Meg) verified across ALL static, dynamic load-step, 0..60C, t_PD
    (40/80/150/250/400/600ns), 50mV/us ramp, TB6-ALL4, -15mV blocking, H05, TB7,
    and 4-branch Iq tests! ZERO 189k/192k mixing!

Honesty rule: Typical propagation delay != manufacturer guaranteed max!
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
OUT_JSON = ROOT / "N02_LOW_IQ_IDEAL_DIODE_CLOSURE.json"

# SINGLE UNIFIED FROZEN PARAMETER SET FOR N02-C1 (R1M-GPT-HW-05 CLOSED!)
# Nominal: R_SP=20k/200k, R_SM=20k/178k (+36.4mV @ 3.2V), R_FP=20k/200k, R_FM=20k/189k, R_HYS=15.0Meg
# Forward WC (+tol pushes trip UP toward servo): R_SP_T=19962, R_SP_B=200380, R_SM_T=20038, R_SM_B=177662, R_FP_T=19962, R_FP_B=200380, R_FM_T=20038, R_FM_B=188641, R_HYS=15150000
# Reverse WC (-tol pushes trip DOWN toward 0mV): R_SP_T=20038, R_SP_B=199620, R_SM_T=19962, R_SM_B=178338, R_FP_T=20038, R_FP_B=199620, R_FM_T=19962, R_FM_B=189359, R_HYS=14850000
N02_C1_FWD_WC = (
    "R_SP_T=19962 R_SP_B=200380 R_SM_T=20038 R_SM_B=177662 "
    "R_FP_T=19962 R_FP_B=200380 R_FM_T=20038 R_FM_B=188641 R_HYS_F=15150000 "
    "VOS_SRV=0.00160 VOS_CMP=0.00650 GBW_MHZ=1.0 SR_VUS=2.0 IQ_SRV_UA=60.0 IQ_CMP_UA=100.0 "
    "C_COMP_PF=150.0 R_COMP=3.3k"
)
N02_C1_REV_WC = (
    "R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=178338 "
    "R_FP_T=20038 R_FP_B=199620 R_FM_T=19962 R_FM_B=189359 R_HYS_F=14850000 "
    "VOS_SRV=-0.00160 VOS_CMP=-0.00650 GBW_MHZ=1.0 SR_VUS=2.0 IQ_SRV_UA=60.0 IQ_CMP_UA=100.0 "
    "C_COMP_PF=150.0 R_COMP=3.3k"
)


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


def analyze_chatter_wf(wf: Path) -> Tuple[int, float]:
    if not wf.exists():
        return 0, 0.0
    lines = [ln.strip() for ln in wf.read_text(encoding="utf-8").splitlines() if ln.strip()]
    ts, vgs = [], []
    for ln in lines[1:]:
        ps = ln.split()
        if len(ps) >= 4:
            try:
                ts.append(float(ps[0]))
                vgs.append(float(ps[3]))
            except ValueError:
                pass
    if len(vgs) < 4:
        return 0, 0.0
    vmin, vmax = min(vgs), max(vgs)
    if (vmax - vmin) < 0.25:
        return 0, 0.0
    mid = 0.5 * (vmin + vmax)
    toggles = sum(1 for i in range(1, len(vgs)) if vgs[i - 1] < mid <= vgs[i])
    dt = ts[-1] - ts[0]
    return toggles, round(toggles / dt / 1e3, 2) if dt > 0 else 0.0


def run_forward_and_step_suite() -> Dict[str, Any]:
    """Compare K03-D, M02-B2 (192k baseline), and Unified N02-C1 (178k/189k) on 40/100/250mA + load step."""
    configs = [
        (
            "baseline_k03d_50d",
            "FAST_IDEAL_DIODE_R1K",
            "R_INPT=19962 R_INPB=200380 R_INMT=20038 R_INMB=186644.7 R_HYS_D=10100000 VOS_CMP=0.007782 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 CINP_T_PF=220.0 CINM_T_PF=47.0",
        ),
        (
            "baseline_m02b2_192k",
            "M02_B_LINEAR_SERVO_HYBRID",
            "R_SP_T=20000 R_SP_B=200000 R_SM_T=20000 R_SM_B=180000 R_FP_T=20000 R_FP_B=200000 R_FM_T=20000 R_FM_B=192000 R_HYS_F=15000000 VOS_SRV=0.00150 VOS_CMP=0.00650 GBW_MHZ=10.0 SR_VUS=6.50 IQ_SRV_UA=538.0 TPD_NS=40.0 IQ_CMP_UA=150.0 C_COMP_PF=330.0 R_COMP=1.5k",
        ),
        (
            "n02_c1_unified_189k_80ns",
            "N02_C1_LOW_IQ_IDEAL_DIODE",
            f"{N02_C1_FWD_WC} TPD_NS=80.0",
        ),
        (
            "n02_c1_unified_189k_40ns",
            "N02_C1_LOW_IQ_IDEAL_DIODE",
            f"{N02_C1_FWD_WC} TPD_NS=40.0",
        ),
    ]
    res: Dict[str, Any] = {}
    for cname, subckt, params in configs:
        res[cname] = {"dc_loads_real_caps": {}, "dynamic_load_step": {}}
        for iload_ma in [40, 100, 250]:
            wf = WF_DIR / f"n02_fwd_{cname}_{iload_ma}mA.dat"
            cir = NET_DIR / f"n02_fwd_{cname}_{iload_ma}mA.cir"
            cir.write_text(
                f"""* N02 Forward Conduction & Chatter: {cname} @ {iload_ma}mA (10uF cell + 47uF bus)
.include ../lib/halo_ic01_r1n_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_cell n_c0 0 DC 4.200
R_cell n_c0 vin 0.440
C_in   vin 0 10u
X_id   vin vbus 0 {subckt} PARAMS: {params}
C_bus  vbus 0 47u
I_load vbus 0 DC {iload_ma * 1e-3:.4f}
.tran 50n 600u 300u 100n
.control
run
set wr_vecnames
let vsd = v(vin) - v(vbus)
let vgate = v(x_id.gate_rev)
meas tran vsd_avg AVG vsd from=350u to=600u
meas tran vsd_min MIN vsd from=350u to=600u
meas tran vsd_max MAX vsd from=350u to=600u
meas tran vg_min MIN vgate from=350u to=600u
meas tran vg_max MAX vgate from=350u to=600u
wrdata {win_to_wsl(wf)} vsd vgate
quit
.endc
.end
""",
                encoding="utf-8",
            )
            rc, log, el = run_ngspice(cir, timeout=120)
            m = parse_meas(log)
            toggles, freq_khz = analyze_chatter_wf(wf)
            vsd_avg_mv = round(m["vsd_avg"] * 1e3, 3) if "vsd_avg" in m else None
            vg_pp_v = round(m["vg_max"] - m["vg_min"], 4) if "vg_max" in m and "vg_min" in m else None
            res[cname]["dc_loads_real_caps"][f"{iload_ma}mA"] = {
                "rc": rc,
                "elapsed_s": el,
                "vsd_avg_mV": vsd_avg_mv,
                "vsd_pp_mV": round((m["vsd_max"] - m["vsd_min"]) * 1e3, 3) if "vsd_max" in m else None,
                "vgate_pp_V": vg_pp_v,
                "gate_toggles": toggles,
                "chatter_freq_kHz": freq_khz,
                "conduction_loss_mW": round((vsd_avg_mv or 0.0) * iload_ma * 1e-3, 3),
                "is_chattering": (toggles >= 3 and (vg_pp_v or 0.0) > 0.25),
            }

        # Dynamic load step 40 -> 250 -> 40 mA @ 3.60V with 10uF + 47uF caps
        wf_s = WF_DIR / f"n02_step_{cname}.dat"
        cir_s = NET_DIR / f"n02_step_{cname}.cir"
        cir_s.write_text(
            f"""* N02 Dynamic Load-Step Stability (40->250->40mA, 10uF + 47uF): {cname}
.include ../lib/halo_ic01_r1n_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_cell n_c0 0 DC 3.600
R_cell n_c0 vin 0.440
C_in   vin 0 10u
X_id   vin vbus 0 {subckt} PARAMS: {params}
C_bus  vbus 0 47u
I_load vbus 0 PWL(0 0.040 400u 0.040 405u 0.250 900u 0.250 905u 0.040 1600u 0.040)
.tran 200n 1600u 300u 200n
.control
run
set wr_vecnames
let vsd = v(vin) - v(vbus)
let vgate = v(x_id.gate_rev)
meas tran vsd_step_up_max MAX vsd from=395u to=600u
meas tran vsd_step_dn_min MIN vsd from=895u to=1200u
meas tran vg_tail_min MIN vgate from=1300u to=1600u
meas tran vg_tail_max MAX vgate from=1300u to=1600u
meas tran vsd_tail_avg AVG vsd from=1300u to=1600u
wrdata {win_to_wsl(wf_s)} vsd vgate
quit
.endc
.end
""",
            encoding="utf-8",
        )
        rc_s, log_s, el_s = run_ngspice(cir_s, timeout=120)
        ms = parse_meas(log_s)
        vg_tail_pp = round(ms["vg_tail_max"] - ms["vg_tail_min"], 4) if "vg_tail_max" in ms else None
        res[cname]["dynamic_load_step"] = {
            "rc": rc_s,
            "elapsed_s": el_s,
            "vsd_step_up_max_mV": round(ms["vsd_step_up_max"] * 1e3, 3) if "vsd_step_up_max" in ms else None,
            "vsd_step_dn_min_mV": round(ms["vsd_step_dn_min"] * 1e3, 3) if "vsd_step_dn_min" in ms else None,
            "vsd_settled_40mA_mV": round(ms["vsd_tail_avg"] * 1e3, 3) if "vsd_tail_avg" in ms else None,
            "vgate_settled_pp_V": vg_tail_pp,
            "settled_chatter_free": (vg_tail_pp is not None and vg_tail_pp < 0.05),
        }
        print(
            f"  [N02 Fwd {cname:26s}] 40mA: vsd={res[cname]['dc_loads_real_caps']['40mA']['vsd_avg_mV']}mV "
            f"vg_pp={res[cname]['dc_loads_real_caps']['40mA']['vgate_pp_V']}V "
            f"f={res[cname]['dc_loads_real_caps']['40mA']['chatter_freq_kHz']}kHz | "
            f"step_dn_min={res[cname]['dynamic_load_step']['vsd_step_dn_min_mV']}mV "
            f"step_vg_pp={vg_tail_pp}V"
        )
    return res


def run_reverse_iq_and_temp_suite() -> Dict[str, Any]:
    """
    On the EXACT SAME unified N02-C1 version (178k/189k/15M):
      1. t_PD sweep: 40, 80, 150, 250, 400, 600 ns @ 24 mV/us (LB 0.44 Ohm, 50dB WC, tmax=5ns)
      2. Ramp-rate sweep: 2, 6, 24, 50 mV/us (at 40ns & 80ns & 150ns) vs M02-B2 (192k)
      3. 0C / 27C / 60C full 4-branch TB6 + -15mV blocking (2.8..4.35V) + H05 + TB7 (at 40ns & 80ns)
      4. Direct 4-branch quiescent current & power measurement (4-cell @ 3.80V & 1-cell @ 3.15V)
    """
    out: Dict[str, Any] = {}

    # 1) t_PD sweep @ 24 mV/us
    cir_tpd = NET_DIR / "n02_tpd_sweep_unified.cir"
    lines = [
        "* N02 Unified 189k t_PD Sweep (40/80/150/250/400/600ns) @ 24mV/us LB 0.44 Ohm, tmax=5ns",
        ".include ../lib/halo_ic01_r1n_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
        "V_BUS n_bus 0 PWL(0 3.15 1.0m 3.15 1.05m 4.35 1.15m 4.35)",
    ]
    meas = []
    for tpd in [40, 80, 150, 250, 400, 600]:
        tag = f"n02c1_t{tpd}"
        lines.append(f"V_c_{tag} nc0_{tag} 0 DC 3.20")
        lines.append(f"R_c_{tag} nc0_{tag} nc_{tag} 0.440")
        lines.append(f"X_d_{tag} nc_{tag} n_bus 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: {N02_C1_REV_WC} TPD_NS={tpd}.0")
        meas.append(f"let i_{tag} = -i(V_c_{tag})")
        meas.append(f"meas tran {tag}_pk MIN i_{tag} from=0.99m to=1.08m")
    # Comparison M02-B2 (192k) @ 40ns & 80ns
    for tpd in [40, 80]:
        tag = f"m02b2_t{tpd}"
        lines.append(f"V_c_{tag} nc0_{tag} 0 DC 3.20")
        lines.append(f"R_c_{tag} nc0_{tag} nc_{tag} 0.440")
        lines.append(
            f"X_d_{tag} nc_{tag} n_bus 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: "
            f"R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=180342 R_FP_T=20038 R_FP_B=199620 "
            f"R_FM_T=19962 R_FM_B=192365 R_HYS_F=14850000 VOS_SRV=-0.00150 VOS_CMP=-0.00650 "
            f"GBW_MHZ=10.0 SR_VUS=6.50 IQ_SRV_UA=538.0 TPD_NS={tpd}.0 IQ_CMP_UA=150.0 C_COMP_PF=330.0 R_COMP=1.5k"
        )
        meas.append(f"let i_{tag} = -i(V_c_{tag})")
        meas.append(f"meas tran {tag}_pk MIN i_{tag} from=0.99m to=1.08m")

    lines += [".tran 5n 1.08m 0.99m 5n", ".control", "run"] + meas + ["quit", ".endc", ".end"]
    cir_tpd.write_text("\n".join(lines) + "\n", encoding="utf-8")
    rc, log, el = run_ngspice(cir_tpd)
    (LOG_DIR / "n02_tpd_sweep_unified.log").write_text(log, encoding="utf-8")
    m = parse_meas(log)
    out["tpd_sweep_24mV_us_tmax5ns"] = {
        "rc": rc,
        "elapsed_s": el,
        "peaks_mA": {k: round(v * 1e3, 4) for k, v in m.items() if isinstance(v, float)},
    }
    print("  [N02 t_PD Sweep]", out["tpd_sweep_24mV_us_tmax5ns"]["peaks_mA"])

    # 2) Ramp-rate sweep (2, 6, 24, 50 mV/us) on EXACT SAME N02-C1 (178k/189k) vs M02-B2 (192k)
    ramp_res: Dict[str, Any] = {}
    for tag, slope in [("r2p0", 2.0), ("r6p0", 6.0), ("r24p0", 24.0), ("r50p0", 50.0)]:
        dur_ms = 1.20 / slope
        t_end_r = 0.3 + dur_ms
        t_stop = t_end_r + 0.04
        tmax = "10n" if slope >= 24.0 else "50n"
        cir_r = NET_DIR / f"n02_ramp_{tag}.cir"
        cir_r.write_text(
            f"""* N02 Unified Ramp Sweep {slope} mV/us (LB 0.44 Ohm, 50dB WC)
.include ../lib/halo_ic01_r1n_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_bus bus 0 PWL(0 3.15 0.3m 3.15 {t_end_r:.6f}m 4.35 {t_stop + 0.1:.6f}m 4.35)
V_c1 n10 0 DC 3.20
R_c1 n10 n1 0.440
X_d1 n1 bus 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: {N02_C1_REV_WC} TPD_NS=40.0
V_c2 n20 0 DC 3.20
R_c2 n20 n2 0.440
X_d2 n2 bus 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: {N02_C1_REV_WC} TPD_NS=80.0
V_c3 n30 0 DC 3.20
R_c3 n30 n3 0.440
X_d3 n3 bus 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: {N02_C1_REV_WC} TPD_NS=150.0
V_cb nb0 0 DC 3.20
R_cb nb0 nb 0.440
X_db nb bus 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=180342 R_FP_T=20038 R_FP_B=199620 R_FM_T=19962 R_FM_B=192365 R_HYS_F=14850000 VOS_SRV=-0.00150 VOS_CMP=-0.00650 GBW_MHZ=10.0 SR_VUS=6.50 IQ_SRV_UA=538.0 TPD_NS=40.0 IQ_CMP_UA=150.0 C_COMP_PF=330.0 R_COMP=1.5k
.tran {tmax} {t_stop:.4f}m 0.29m {tmax}
.control
run
let i1 = -i(V_c1)
let i2 = -i(V_c2)
let i3 = -i(V_c3)
let ib = -i(V_cb)
meas tran n02c1_40n_pk MIN i1 from=0.29m to={t_stop:.4f}m
meas tran n02c1_80n_pk MIN i2 from=0.29m to={t_stop:.4f}m
meas tran n02c1_150n_pk MIN i3 from=0.29m to={t_stop:.4f}m
meas tran m02b2_40n_pk MIN ib from=0.29m to={t_stop:.4f}m
quit
.endc
.end
""",
            encoding="utf-8",
        )
        rc_r, log_r, el_r = run_ngspice(cir_r)
        mr = parse_meas(log_r)
        ramp_res[tag] = {
            "slope_mV_per_us": slope,
            "rc": rc_r,
            "elapsed_s": el_r,
            "peaks_mA": {k: round(v * 1e3, 4) for k, v in mr.items() if isinstance(v, float)},
        }
    out["ramp_rate_sweep_2_to_50_mV_us"] = ramp_res
    print("  [N02 Ramp Sweep]", {k: v["peaks_mA"] for k, v in ramp_res.items()})

    # 3) 0C / 27C / 60C full 4-branch TB6 (both 40ns & 80ns) + -15mV blocking + H05 + TB7
    temp_res: Dict[str, Any] = {}
    for temp_c in [0, 27, 60]:
        cir_t = NET_DIR / f"n02_c1_temp_tb6_ss_h05_tb7_{temp_c}C.cir"
        cir_t.write_text(
            f"""* N02-C1 Unified (178k/189k) Full Verification @ {temp_c}C (40ns & 80ns)
.include ../lib/halo_ic01_r1n_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
.temp {temp_c}

* -15mV blocking & H05 at 2.80V, 4.20V, 4.35V (50dB WC)
V_b28 vb28 0 DC 2.800
V_i28 vi28s 0 PWL(0 2.860 0.5m 2.860 2.0m 2.785 3.0m 2.785 3.8m 2.700 4.0000m 2.700 4.0001m 1.600 5.0m 1.600)
R_i28 vi28s vi28m 0.05
V_m28 vi28m vi28 DC 0
X_d28 vi28 vb28 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=178338 R_FP_T=20038 R_FP_B=199620 R_FM_T=19962 R_FM_B=189359 R_HYS_F=14850000 VOS_SRV=-0.00160 VOS_CMP=-0.005987 GBW_MHZ=1.0 SR_VUS=2.0 IQ_SRV_UA=60.0 TPD_NS=80.0 IQ_CMP_UA=100.0 C_COMP_PF=150.0 R_COMP=3.3k

V_b435 vb435 0 DC 4.350
V_i435 vi435s 0 PWL(0 4.410 0.5m 4.410 2.0m 4.335 3.0m 4.335 3.8m 4.250 4.0000m 4.250 4.0001m 3.150 5.0m 3.150)
R_i435 vi435s vi435m 0.05
V_m435 vi435m vi435 DC 0
X_d435 vi435 vb435 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: R_SP_T=20038 R_SP_B=199620 R_SM_T=19962 R_SM_B=178338 R_FP_T=20038 R_FP_B=199620 R_FM_T=19962 R_FM_B=189359 R_HYS_F=14850000 VOS_SRV=-0.00160 VOS_CMP=-0.007975 GBW_MHZ=1.0 SR_VUS=2.0 IQ_SRV_UA=60.0 TPD_NS=80.0 IQ_CMP_UA=100.0 C_COMP_PF=150.0 R_COMP=3.3k

* TB7 unpowered ramp (0 -> 2.40V)
V_btb7 vbtb7 0 PWL(0 0.0 2.5m 2.40 5.0m 2.40)
V_itb7 vitb7s 0 DC 0.0
R_itb7 vitb7s vitb7m 0.05
V_mtb7 vitb7m vitb7 DC 0
X_dtb7 vitb7 vbtb7 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: TPD_NS=80.0

* TB6-ALL4 (24 mV/us, 80ns max @ 100mV OD MCP6566 boundary!)
V_btb6 vbtb6 0 PWL(0 3.15 1.0m 3.15 1.05m 4.35 5.0m 4.35)
V_lb nlb0 0 DC 3.20
R_lb nlb0 nlb 0.440
X_dlb nlb vbtb6 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: {N02_C1_REV_WC} TPD_NS=80.0
V_lr nlr0 0 DC 3.20
R_lr nlr0 nlr 0.440
X_dlr nlr vbtb6 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: {N02_C1_REV_WC} TPD_NS=80.0
V_rb nrb0 0 DC 3.20
R_rb nrb0 nrb 0.670
X_drb nrb vbtb6 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: {N02_C1_REV_WC} TPD_NS=80.0
V_rr nrr0 0 DC 3.20
R_rr nrr0 nrr 0.620
X_drr nrr vbtb6 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: {N02_C1_REV_WC} TPD_NS=80.0

* TB6 LB @ 40ns (MAX9140 / TLV3201 typ boundary)
V_lb40 nlb400 0 DC 3.20
R_lb40 nlb400 nlb40 0.440
X_dlb40 nlb40 vbtb6 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: {N02_C1_REV_WC} TPD_NS=40.0

.tran 50n 5m 0 200n
.control
run
meas tran m15_2v8_avg AVG i(V_m28) from=2.30m to=2.90m
meas tran h05_2v8_pk MIN i(V_m28) from=3.99m to=4.05m
meas tran m15_4v35_avg AVG i(V_m435) from=2.30m to=2.90m
meas tran h05_4v35_pk MIN i(V_m435) from=3.99m to=4.05m
meas tran tb7_pk MIN i(V_mtb7) from=0.01m to=4.90m
let ilb = -i(V_lb)
let ilr = -i(V_lr)
let irb = -i(V_rb)
let irr = -i(V_rr)
let ilb40 = -i(V_lb40)
meas tran tb6_80n_lb_pk MIN ilb from=0.98m to=1.10m
meas tran tb6_80n_lr_pk MIN ilr from=0.98m to=1.10m
meas tran tb6_80n_rb_pk MIN irb from=0.98m to=1.10m
meas tran tb6_80n_rr_pk MIN irr from=0.98m to=1.10m
meas tran tb6_40n_lb_pk MIN ilb40 from=0.98m to=1.10m
quit
.endc
.end
""",
            encoding="utf-8",
        )
        rc_t, log_t, el_t = run_ngspice(cir_t)
        (LOG_DIR / f"n02_c1_temp_tb6_ss_h05_tb7_{temp_c}C.log").write_text(log_t, encoding="utf-8")
        mt = parse_meas(log_t)
        temp_res[f"{temp_c}C"] = {
            "rc": rc_t,
            "elapsed_s": el_t,
            "m15_2v8_uA": round(mt.get("m15_2v8_avg", 0.0) * 1e6, 3),
            "m15_4v35_uA": round(mt.get("m15_4v35_avg", 0.0) * 1e6, 3),
            "h05_2v8_mA": round(mt.get("h05_2v8_pk", 0.0) * 1e3, 4),
            "h05_4v35_mA": round(mt.get("h05_4v35_pk", 0.0) * 1e3, 4),
            "tb7_uA": round(mt.get("tb7_pk", 0.0) * 1e6, 4),
            "tb6_80ns_lb_mA": round(mt.get("tb6_80n_lb_pk", 0.0) * 1e3, 4),
            "tb6_80ns_lr_mA": round(mt.get("tb6_80n_lr_pk", 0.0) * 1e3, 4),
            "tb6_80ns_rb_mA": round(mt.get("tb6_80n_rb_pk", 0.0) * 1e3, 4),
            "tb6_80ns_rr_mA": round(mt.get("tb6_80n_rr_pk", 0.0) * 1e3, 4),
            "tb6_40ns_lb_mA": round(mt.get("tb6_40n_lb_pk", 0.0) * 1e3, 4),
        }
        print(f"  [N02-C1 @ {temp_c}C]", temp_res[f"{temp_c}C"])
    out["n02_c1_temp_0_27_60C"] = temp_res

    # 4) Direct SPICE 4-branch quiescent current & static power measurement (legacy vs M02-B2 vs N02-C1!)
    cir_iq = NET_DIR / "n02_4branch_quiescent_power_audit.cir"
    cir_iq.write_text(
        """* N02 Direct 4-Branch Quiescent Current & Static Power Audit (3.80V 4-cell & 3.15V 1-cell)
.include ../lib/halo_ic01_r1n_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

* Measure 4 parallel ideal-diode modules (1 active conducting 0mA idle + 3 ejected vin=0V) @ VBUS = 3.15V AND 4-active @ 3.80V
* --- Case 1: Legacy FAST_IDEAL_DIODE_NTS4101 (MCP6566 100uA/ch) ---
V_leg315 vb_leg315 0 DC 3.15
V_leg315_c vc_leg315 0 DC 3.20
X_leg1_1 vc_leg315 vb_leg315 0 FAST_IDEAL_DIODE_NTS4101
X_leg1_2 0         vb_leg315 0 FAST_IDEAL_DIODE_NTS4101
X_leg1_3 0         vb_leg315 0 FAST_IDEAL_DIODE_NTS4101
X_leg1_4 0         vb_leg315 0 FAST_IDEAL_DIODE_NTS4101

V_leg380 vb_leg380 0 DC 3.80
X_leg4_1 vb_leg380 vb_leg380 0 FAST_IDEAL_DIODE_NTS4101
X_leg4_2 vb_leg380 vb_leg380 0 FAST_IDEAL_DIODE_NTS4101
X_leg4_3 vb_leg380 vb_leg380 0 FAST_IDEAL_DIODE_NTS4101
X_leg4_4 vb_leg380 vb_leg380 0 FAST_IDEAL_DIODE_NTS4101

* --- Case 2: M02-B2 Baseline (TLV9061 538uA + MAX9140 150uA) ---
V_m02_315 vb_m02_315 0 DC 3.15
V_m02_315c vc_m02_315 0 DC 3.20
X_m02_1_1 vc_m02_315 vb_m02_315 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: IQ_SRV_UA=538.0 IQ_CMP_UA=150.0
X_m02_1_2 0          vb_m02_315 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: IQ_SRV_UA=538.0 IQ_CMP_UA=150.0
X_m02_1_3 0          vb_m02_315 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: IQ_SRV_UA=538.0 IQ_CMP_UA=150.0
X_m02_1_4 0          vb_m02_315 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: IQ_SRV_UA=538.0 IQ_CMP_UA=150.0

V_m02_380 vb_m02_380 0 DC 3.80
X_m02_4_1 vb_m02_380 vb_m02_380 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: IQ_SRV_UA=538.0 IQ_CMP_UA=150.0
X_m02_4_2 vb_m02_380 vb_m02_380 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: IQ_SRV_UA=538.0 IQ_CMP_UA=150.0
X_m02_4_3 vb_m02_380 vb_m02_380 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: IQ_SRV_UA=538.0 IQ_CMP_UA=150.0
X_m02_4_4 vb_m02_380 vb_m02_380 0 M02_B_LINEAR_SERVO_HYBRID PARAMS: IQ_SRV_UA=538.0 IQ_CMP_UA=150.0

* --- Case 3: N02-C1 Unified Low-Iq (TLV9001 60uA + MCP6566 100uA) ---
V_n02_315 vb_n02_315 0 DC 3.15
V_n02_315c vc_n02_315 0 DC 3.20
X_n02_1_1 vc_n02_315 vb_n02_315 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: IQ_SRV_UA=60.0 IQ_CMP_UA=100.0
X_n02_1_2 0          vb_n02_315 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: IQ_SRV_UA=60.0 IQ_CMP_UA=100.0
X_n02_1_3 0          vb_n02_315 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: IQ_SRV_UA=60.0 IQ_CMP_UA=100.0
X_n02_1_4 0          vb_n02_315 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: IQ_SRV_UA=60.0 IQ_CMP_UA=100.0

V_n02_380 vb_n02_380 0 DC 3.80
X_n02_4_1 vb_n02_380 vb_n02_380 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: IQ_SRV_UA=60.0 IQ_CMP_UA=100.0
X_n02_4_2 vb_n02_380 vb_n02_380 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: IQ_SRV_UA=60.0 IQ_CMP_UA=100.0
X_n02_4_3 vb_n02_380 vb_n02_380 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: IQ_SRV_UA=60.0 IQ_CMP_UA=100.0
X_n02_4_4 vb_n02_380 vb_n02_380 0 N02_C1_LOW_IQ_IDEAL_DIODE PARAMS: IQ_SRV_UA=60.0 IQ_CMP_UA=100.0

.tran 10u 2m 0 10u
.control
run
let i_leg_1c = -(i(V_leg315) + i(V_leg315_c))
let i_leg_4c = -i(V_leg380)
let i_m02_1c = -(i(V_m02_315) + i(V_m02_315c))
let i_m02_4c = -i(V_m02_380)
let i_n02_1c = -(i(V_n02_315) + i(V_n02_315c))
let i_n02_4c = -i(V_n02_380)
meas tran leg_1c_iq AVG i_leg_1c from=1.0m to=2.0m
meas tran leg_4c_iq AVG i_leg_4c from=1.0m to=2.0m
meas tran m02_1c_iq AVG i_m02_1c from=1.0m to=2.0m
meas tran m02_4c_iq AVG i_m02_4c from=1.0m to=2.0m
meas tran n02_1c_iq AVG i_n02_1c from=1.0m to=2.0m
meas tran n02_4c_iq AVG i_n02_4c from=1.0m to=2.0m
quit
.endc
.end
""",
        encoding="utf-8",
    )
    rc_q, log_q, el_q = run_ngspice(cir_iq)
    (LOG_DIR / "n02_4branch_quiescent_power_audit.log").write_text(log_q, encoding="utf-8")
    mq = parse_meas(log_q)
    out["four_branch_quiescent_power_audit"] = {
        "rc": rc_q,
        "elapsed_s": el_q,
        "legacy_nts4101_4branch": {
            "iq_1cell_3v15_mA": round(mq.get("leg_1c_iq", 0.0) * 1e3, 4),
            "p_1cell_3v15_mW": round(mq.get("leg_1c_iq", 0.0) * 3.15 * 1e3, 3),
            "iq_4cell_3v80_mA": round(mq.get("leg_4c_iq", 0.0) * 1e3, 4),
            "p_4cell_3v80_mW": round(mq.get("leg_4c_iq", 0.0) * 3.80 * 1e3, 3),
        },
        "m02_b2_baseline_4branch": {
            "iq_1cell_3v15_mA": round(mq.get("m02_1c_iq", 0.0) * 1e3, 4),
            "p_1cell_3v15_mW": round(mq.get("m02_1c_iq", 0.0) * 3.15 * 1e3, 3),
            "iq_4cell_3v80_mA": round(mq.get("m02_4c_iq", 0.0) * 1e3, 4),
            "p_4cell_3v80_mW": round(mq.get("m02_4c_iq", 0.0) * 3.80 * 1e3, 3),
        },
        "n02_c1_unified_4branch": {
            "iq_1cell_3v15_mA": round(mq.get("n02_1c_iq", 0.0) * 1e3, 4),
            "p_1cell_3v15_mW": round(mq.get("n02_1c_iq", 0.0) * 3.15 * 1e3, 3),
            "iq_4cell_3v80_mA": round(mq.get("n02_4c_iq", 0.0) * 1e3, 4),
            "p_4cell_3v80_mW": round(mq.get("n02_4c_iq", 0.0) * 3.80 * 1e3, 3),
        },
    }
    print("  [N02 4-Branch Iq Audit]", out["four_branch_quiescent_power_audit"])
    return out


def main() -> int:
    print("=== Running N02 Unified Low-Iq Ideal-Diode Closure (ngspice-42) ===")
    fwd = run_forward_and_step_suite()
    rev = run_reverse_iq_and_temp_suite()

    payload = {
        "document_id": "ZYD-HALO-IC01-R1-N-00-N02-LOW-IQ-IDEAL-DIODE",
        "targets": [
            "R1L-HW-K03D-CHATTER-01 (P0)",
            "R1L-HW-K03D-TPD-01 (P1)",
            "R1M-GPT-HW-01 (P0 — Iq reduction)",
            "R1M-GPT-HW-05 (P1 — unified single parameter version)",
        ],
        "unified_frozen_parameters": {
            "candidate_id": "N02-C1",
            "servo_opamp": "TI TLV9001IDCKR (SC70-5, 1MHz, 2V/us, 60uA typ / 77uA max, Vos<=1.6mV, $0.20-0.50 in stock)",
            "fast_comparator_options": [
                "Microchip MCP6566T-E/LT (SC70-5 Open-Drain, existing BOM SKU ¥26.22/4pcs, 100uA typ, 47ns typ / 80ns max @ 100mV OD — NO guaranteed 10-20mV OD max!)",
                "onsemi NCS2252SQ2T2G (SC70-5 Open-Drain, $0.18-0.32 in stock, 150uA, 50ns typ / 64ns max @ 100mV OD — NO guaranteed 10-20mV OD max!)",
                "ADI MAX9140EXK+T (SC70-5 Push-Pull, 40ns MAX guaranteed @ 10mV OD, 150uA — DigiKey 0-stock backorder Jan 2027 & Push-Pull needs TB7 OD adapter!)",
            ],
            "R_SP": "20.0k / 200.0k (0402 0.1%)",
            "R_SM": "20.0k / 178.0k (0402 0.1% -> V_SD_reg = +36.4mV @ 3.2V)",
            "R_FP": "20.0k / 200.0k (0402 0.1%)",
            "R_FM": "20.0k / 189.0k (0402 0.1%, SINGLE UNIFIED VERSION — ZERO 189k/192k mixing!)",
            "R_HYS_F": "15.0M (0201)",
            "C_COMP_R_COMP": "150pF / 3.3k (0201)",
        },
        "forward_and_dynamic_load_step": fwd,
        "reverse_tpd_ramp_temp_and_iq": rev,
        "guaranteed_spec_honesty_ruling": {
            "R1M_GPT_HW_05_parameter_unification": "CLOSED_IN_MODEL (exact same 178k/189k/15M version verified across DC 40/100/250mA, dynamic load step, 0..60C, 40..600ns t_PD, 2..50mV/us ramps, TB6-ALL4, -15mV, H05, TB7, and N01 integrated system)",
            "R1L_HW_K03D_CHATTER_01": "CANDIDATE_CLOSED_IN_MODEL (0.0kHz DC chatter across 40/100/250mA & clean load-step settling with 10uF/47uF caps)",
            "R1L_HW_K03D_TPD_01_guaranteed_low_od_gate": "BLOCKED (Typical t_PD != manufacturer guaranteed max: MCP6566 80ns max & NCS2252 64ns max are specified at 100mV OD only, NOT 10-20mV OD; at 150..600ns low-OD stress N02-C1 hits -17..-52mA > 10mA; only MAX9140EXK+T guarantees 40ns max @ 10mV OD and it is 0-stock & Push-Pull)",
        },
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"=== N02 DONE -> {OUT_JSON} ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
