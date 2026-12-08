#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-L-01 — 01_QA Independent Native ngspice-42 Verification Suite (T01, T02, T03)
==============================================================================================
Runs strictly on isolated copies in /tmp/qa_r1l_spice/ using native ngspice-42 (WSL2).
Zero modification to MASTER formal or candidate directories.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

VERIFY_ROOT = Path("/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_l_verify")
MASTER_PV = VERIFY_ROOT / "master_1db3" / "engineering" / "master_r5_r6_r3" / "ic01_r1k_closure" / "power_validation"
WORK = Path("/tmp/qa_r1l_spice")
OUT_JSON = VERIFY_ROOT / "qa_r1l_spice_results.json"


def run_ngspice(cir_path: Path, timeout: int = 180) -> Tuple[int, str, float]:
    t0 = time.time()
    p = subprocess.run(
        ["ngspice", "-b", str(cir_path)],
        cwd=str(cir_path.parent),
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
        else:
            m2 = re.match(r"^\s*([A-Za-z0-9_]+)\s*=\s*failed", line, re.IGNORECASE)
            if m2:
                out[m2.group(1)] = "FAILED"
    return out


def run_master_exact_copy(net_name: str, work_net_dir: Path, work_wf_dir: Path, timeout: int = 180) -> Dict[str, Any]:
    src = MASTER_PV / "netlists" / net_name
    txt = src.read_text(encoding="utf-8")
    txt = re.sub(
        r"/mnt/d/[^\s]+/waveforms/([A-Za-z0-9_.\-]+)",
        lambda m: str(work_wf_dir / m.group(1)),
        txt,
    )
    dst = work_net_dir / net_name
    dst.write_text(txt, encoding="utf-8")
    rc, log, el = run_ngspice(dst, timeout=timeout)
    (work_net_dir.parent / "logs" / (net_name.replace(".cir", ".log"))).write_text(log, encoding="utf-8")
    m_rows = re.search(r"No\. of Data Rows\s*:\s*(\d+)", log)
    return {
        "netlist": net_name,
        "rc": rc,
        "elapsed_s": el,
        "data_rows": int(m_rows.group(1)) if m_rows else None,
        "meas": parse_meas(log),
    }


def run_k02_2_split_and_forward_chatter(net_dir: Path, wf_dir: Path) -> Dict[str, Any]:
    """
    1) Reproduce k02_2 non-oscillating sections (ss_50d_2v8..4v35, H05, TB7, hv/med/slo) at exact MASTER params.
    2) Reproduce k02_2 forward-conduction sections (fwd_nom/60d/50d @ 3.2V/4.2V, 250/100/40mA) and expose the
       high-frequency relaxation oscillation / PMOS chattering that caused MASTER's k02_2 log to hit 2,587,931 rows
       and 7.34 GB memory warnings!
    """
    res: Dict[str, Any] = {}

    # Part A: Exact copy of k02_2 lines 1-23 + 42-58 (ss_50d + tb7 + hv/med/slo)
    cir_a = net_dir / "qa_k02_2_partA_ss_tb7_ramps.cir"
    cir_a.write_text("""* QA K02-2 Part A: Exact MASTER -15mV Blocking + H05 + TB7 + HV/Med/Slow Ramps
.include ../lib/halo_ic01_r1k_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_bus_ss_50d_2v8 vbus_ss_50d_2v8 0 DC 2.800
V_in_ss_50d_2v8 vin_src_ss_50d_2v8 0 PWL(0 2.8600 0.5m 2.8600 2.0m 2.7850 3.0m 2.7850 3.8m 2.7000 4.0000m 2.7000 4.0001m 1.6000 5.0m 1.6000)
R_src_ss_50d_2v8 vin_src_ss_50d_2v8 vin_m_ss_50d_2v8 0.05
V_im_ss_50d_2v8 vin_m_ss_50d_2v8 vin_ss_50d_2v8 DC 0
X_id_ss_50d_2v8 vin_ss_50d_2v8 vbus_ss_50d_2v8 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.005987 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
V_bus_ss_50d_3v2 vbus_ss_50d_3v2 0 DC 3.200
V_in_ss_50d_3v2 vin_src_ss_50d_3v2 0 PWL(0 3.2600 0.5m 3.2600 2.0m 3.1850 3.0m 3.1850 3.8m 3.1000 4.0000m 3.1000 4.0001m 2.0000 5.0m 2.0000)
R_src_ss_50d_3v2 vin_src_ss_50d_3v2 vin_m_ss_50d_3v2 0.05
V_im_ss_50d_3v2 vin_m_ss_50d_3v2 vin_ss_50d_3v2 DC 0
X_id_ss_50d_3v2 vin_ss_50d_3v2 vbus_ss_50d_3v2 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.006500 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
V_bus_ss_50d_4v2 vbus_ss_50d_4v2 0 DC 4.200
V_in_ss_50d_4v2 vin_src_ss_50d_4v2 0 PWL(0 4.2600 0.5m 4.2600 2.0m 4.1850 3.0m 4.1850 3.8m 4.1000 4.0000m 4.1000 4.0001m 3.0000 5.0m 3.0000)
R_src_ss_50d_4v2 vin_src_ss_50d_4v2 vin_m_ss_50d_4v2 0.05
V_im_ss_50d_4v2 vin_m_ss_50d_4v2 vin_ss_50d_4v2 DC 0
X_id_ss_50d_4v2 vin_ss_50d_4v2 vbus_ss_50d_4v2 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.007782 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
V_bus_ss_50d_4v35 vbus_ss_50d_4v35 0 DC 4.350
V_in_ss_50d_4v35 vin_src_ss_50d_4v35 0 PWL(0 4.4100 0.5m 4.4100 2.0m 4.3350 3.0m 4.3350 3.8m 4.2500 4.0000m 4.2500 4.0001m 3.1500 5.0m 3.1500)
R_src_ss_50d_4v35 vin_src_ss_50d_4v35 vin_m_ss_50d_4v35 0.05
V_im_ss_50d_4v35 vin_m_ss_50d_4v35 vin_ss_50d_4v35 DC 0
X_id_ss_50d_4v35 vin_ss_50d_4v35 vbus_ss_50d_4v35 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.007975 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
V_bus_tb7 vbus_tb7 0 PWL(0 0.0 2.5m 2.40 5.0m 2.40)
V_in_tb7  vin_src_tb7 0 DC 0.0
R_src_tb7 vin_src_tb7 vin_m_tb7 0.05
V_im_tb7  vin_m_tb7 vin_tb7 DC 0
X_id_tb7  vin_tb7 vbus_tb7 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20000 R_INPB=200000 R_INMT=20000 R_INMB=187000 R_HYS_D=10000000 VOS_CMP=-0.008 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
V_bus_hv vbus_hv 0 PWL(0 3.95 1.0m 3.95 1.0167m 4.35 5.0m 4.35)
V_c_hv nc0_hv 0 DC 4.00
R_c_hv nc0_hv nc_hv 0.440
X_d_hv nc_hv vbus_hv 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.007526 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
V_bus_med vbus_med 0 PWL(0 3.15 1.0m 3.15 1.20m 4.35 5.0m 4.35)
V_c_med nc0_med 0 DC 3.20
R_c_med nc0_med nc_med 0.440
X_d_med nc_med vbus_med 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.006500 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
V_bus_slo vbus_slo 0 PWL(0 3.15 1.0m 3.15 2.20m 4.35 5.0m 4.35)
V_c_slo nc0_slo 0 DC 3.20
R_c_slo nc0_slo nc_slo 0.440
X_d_slo nc_slo vbus_slo 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.006500 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
.tran 1u 5m 0 2u
.control
run
meas tran ss_50d_2v8_im15 AVG i(V_im_ss_50d_2v8) from=2.30m to=2.90m
meas tran ss_50d_2v8_h05pk MIN i(V_im_ss_50d_2v8) from=3.99m to=4.05m
meas tran ss_50d_2v8_ileak AVG i(V_im_ss_50d_2v8) from=4.50m to=4.90m
meas tran ss_50d_3v2_im15 AVG i(V_im_ss_50d_3v2) from=2.30m to=2.90m
meas tran ss_50d_3v2_h05pk MIN i(V_im_ss_50d_3v2) from=3.99m to=4.05m
meas tran ss_50d_3v2_ileak AVG i(V_im_ss_50d_3v2) from=4.50m to=4.90m
meas tran ss_50d_4v2_im15 AVG i(V_im_ss_50d_4v2) from=2.30m to=2.90m
meas tran ss_50d_4v2_h05pk MIN i(V_im_ss_50d_4v2) from=3.99m to=4.05m
meas tran ss_50d_4v2_ileak AVG i(V_im_ss_50d_4v2) from=4.50m to=4.90m
meas tran ss_50d_4v35_im15 AVG i(V_im_ss_50d_4v35) from=2.30m to=2.90m
meas tran ss_50d_4v35_h05pk MIN i(V_im_ss_50d_4v35) from=3.99m to=4.05m
meas tran ss_50d_4v35_ileak AVG i(V_im_ss_50d_4v35) from=4.50m to=4.90m
meas tran tb7_pk MIN i(V_im_tb7) from=0.01m to=4.90m
let i_hv = -i(V_c_hv)
meas tran hv_pk MIN i_hv from=0.95m to=1.20m
let i_med = -i(V_c_med)
meas tran med_pk MIN i_med from=0.95m to=1.40m
let i_slo = -i(V_c_slo)
meas tran slo_pk MIN i_slo from=0.95m to=2.50m
quit
.endc
.end
""", encoding="utf-8")
    rc_a, log_a, el_a = run_ngspice(cir_a)
    (net_dir.parent / "logs" / "qa_k02_2_partA.log").write_text(log_a, encoding="utf-8")
    res["partA_ss_h05_tb7_ramps"] = {"rc": rc_a, "elapsed_s": el_a, "meas": parse_meas(log_a)}

    # Part B: Forward-conduction chatter diagnosis on each individual forward case (fast 150us per case!)
    # Tests exact MASTER k02_2 forward instances at 250mA, 100mA, and 40mA, capturing V_SD avg/min/max/pp,
    # gate swing V(x_id.gate_rev), switching frequency (kHz), and whether PMOS stays solidly ON or chatters!
    fwd_cases = [
        ("fwd_nom_4v2", 4.200, "R_INPT=20000.00 R_INPB=200000.00 R_INMT=20000.00 R_INMB=187000.00 R_HYS_D=10000000.00 VOS_CMP=0.000000 VHYST=0.0 TPD_NS=100.0 V_UVLO=1.65 IQ_UA=18.0 CINP_T_PF=220.0 CINM_T_PF=47.0"),
        ("fwd_nom_3v2", 3.200, "R_INPT=20000.00 R_INPB=200000.00 R_INMT=20000.00 R_INMB=187000.00 R_HYS_D=10000000.00 VOS_CMP=0.000000 VHYST=0.0 TPD_NS=100.0 V_UVLO=1.65 IQ_UA=18.0 CINP_T_PF=220.0 CINM_T_PF=47.0"),
        ("fwd_60d_4v2", 4.200, "R_INPT=19962.00 R_INPB=200380.00 R_INMT=20038.00 R_INMB=186644.70 R_HYS_D=10100000.00 VOS_CMP=0.003829 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 CINP_T_PF=220.0 CINM_T_PF=47.0"),
        ("fwd_50d_4v2", 4.200, "R_INPT=19962.00 R_INPB=200380.00 R_INMT=20038.00 R_INMB=186644.70 R_HYS_D=10100000.00 VOS_CMP=0.007782 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 CINP_T_PF=220.0 CINM_T_PF=47.0"),
        ("fwd_50d_3v2", 3.200, "R_INPT=19962.00 R_INPB=200380.00 R_INMT=20038.00 R_INMB=186644.70 R_HYS_D=10100000.00 VOS_CMP=0.006500 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 CINP_T_PF=220.0 CINM_T_PF=47.0"),
        # Also test realistic battery source (with 440mOhm + 10uF cell-side cap / 47uF bus cap) to confirm chatter is NOT a current-source artifact!
        ("fwd_50d_4v2_real_caps", 4.200, "R_INPT=19962.00 R_INPB=200380.00 R_INMT=20038.00 R_INMB=186644.70 R_HYS_D=10100000.00 VOS_CMP=0.007782 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 CINP_T_PF=220.0 CINM_T_PF=47.0"),
    ]
    chatter_res: Dict[str, Any] = {}
    for cname, vbus, params in fwd_cases:
        chatter_res[cname] = {}
        for iload_ma in [250, 100, 40]:
            wf = wf_dir / f"qa_fwd_{cname}_{iload_ma}mA.dat"
            cir = net_dir / f"qa_fwd_{cname}_{iload_ma}mA.cir"
            if cname == "fwd_50d_4v2_real_caps":
                # Realistic voltage-source battery + 440mOhm cell impedance + 10uF decoupling + 47uF bus cap + DC load!
                src_block = f"""V_cell n_c0 0 DC {vbus + 0.25:.3f}
R_cell n_c0 vin 0.440
C_in   vin 0 10u
X_id   vin vbus 0 FAST_IDEAL_DIODE_R1K PARAMS: {params}
C_bus  vbus 0 47u
I_load vbus 0 DC {iload_ma * 1e-3:.4f}
"""
                tstop = "300u"
                tstart = "150u"
            else:
                src_block = f"""V_bus vbus 0 DC {vbus:.3f}
I_fwd 0 vin DC {iload_ma * 1e-3:.4f}
X_id  vin vbus 0 FAST_IDEAL_DIODE_R1K PARAMS: {params}
"""
                tstop = "150u"
                tstart = "50u"

            cir.write_text(f"""* QA Forward Conduction Chatter Audit: {cname} @ {iload_ma}mA
.include ../lib/halo_ic01_r1k_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
{src_block}
.tran 50n {tstop} {tstart} 50n
.control
run
set wr_vecnames
let vsd = v(vin) - v(vbus)
let vgate = v(x_id.gate_rev)
let vcmp = v(x_id.cmp_out)
meas tran vsd_avg AVG vsd from={tstart} to={tstop}
meas tran vsd_min MIN vsd from={tstart} to={tstop}
meas tran vsd_max MAX vsd from={tstart} to={tstop}
meas tran vg_min MIN vgate from={tstart} to={tstop}
meas tran vg_max MAX vgate from={tstart} to={tstop}
meas tran vcmp_min MIN vcmp from={tstart} to={tstop}
meas tran vcmp_max MAX vcmp from={tstart} to={tstop}
wrdata {wf} vsd vgate vcmp
quit
.endc
.end
""", encoding="utf-8")
            rc, log, el = run_ngspice(cir, timeout=90)
            m = parse_meas(log)
            # Count comparator / gate toggles from waveform
            toggles = 0
            freq_khz = 0.0
            if wf.exists():
                lines = [ln.strip() for ln in wf.read_text(encoding="utf-8").splitlines() if ln.strip()]
                ts, vcmps = [], []
                for ln in lines[1:]:
                    ps = ln.split()
                    if len(ps) >= 6:
                        try:
                            ts.append(float(ps[0]))
                            vcmps.append(float(ps[5]))
                        except ValueError:
                            pass
                mid = vbus * 0.5
                for i in range(1, len(vcmps)):
                    if vcmps[i - 1] < mid <= vcmps[i]:
                        toggles += 1
                if len(ts) >= 2 and ts[-1] > ts[0]:
                    freq_khz = round(toggles / (ts[-1] - ts[0]) / 1e3, 2)
            vsd_min_mv = round(m["vsd_min"] * 1e3, 3) if isinstance(m.get("vsd_min"), float) else None
            vsd_max_mv = round(m["vsd_max"] * 1e3, 3) if isinstance(m.get("vsd_max"), float) else None
            vsd_avg_mv = round(m["vsd_avg"] * 1e3, 3) if isinstance(m.get("vsd_avg"), float) else None
            vg_pp_v = round(m["vg_max"] - m["vg_min"], 3) if isinstance(m.get("vg_max"), float) and isinstance(m.get("vg_min"), float) else None
            chatter_res[cname][f"{iload_ma}mA"] = {
                "rc": rc,
                "elapsed_s": el,
                "vsd_avg_mV": vsd_avg_mv,
                "vsd_min_mV": vsd_min_mv,
                "vsd_max_mV": vsd_max_mv,
                "vsd_pp_mV": round(vsd_max_mv - vsd_min_mv, 3) if (vsd_max_mv is not None and vsd_min_mv is not None) else None,
                "vgate_pp_V": vg_pp_v,
                "cmp_rising_edges": toggles,
                "chatter_freq_kHz": freq_khz,
                "is_chattering": (toggles >= 3 and (vg_pp_v or 0.0) > 0.5),
            }
            print(f"    fwd {cname:22s} @ {iload_ma:3d}mA: vsd_avg={vsd_avg_mv}mV, min={vsd_min_mv}mV, max={vsd_max_mv}mV, vg_pp={vg_pp_v}V, f={freq_khz}kHz (toggles={toggles})")
    res["partB_forward_chatter_audit"] = chatter_res
    return res


def run_t01_qa_adversarial(net_dir: Path, wf_dir: Path) -> Dict[str, Any]:
    """QA independent T01 adversarial probes on K02-B."""
    cir = net_dir / "qa_t01_k02b_adversarial.cir"
    wf_path = wf_dir / "qa_t01_k02b_adv.dat"
    cir_text = f"""* QA IC01-R1-L T01 Independent Adversarial Probes on Candidate K02-B
.include ../lib/halo_ic01_r1k_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10

* Custom QA copy of K02-B with REAL TI TPS3808G25 V_POR = 0.80V (instead of MASTER's optimistic 0.40V!)
.subckt HALO_K02B_REAL_VPOR vsys v3v3 vref2v5 vref1v25 det_l det_r hw_shed_n hw_shed_l sdmode_r sdmode_l opt_en det_l_sw det_r_sw gnd PARAMS: R1_VAL=124k R2_VAL=536k RHYS_VAL=6.8Meg VOS_CMP=0.0 VOS_CH2=0.0 RVM1_VAL=49.9k RVM2_VAL=51.1k RH12_VAL=4.7k CH12_VAL=1.0u RON_OD=45.0 IBIAS_P=10p START_PULL_LOW=1 GAIN_K=1e5 VIT_U39=2.330 TPD_U39=20.0 TD_U39=20.0 VIT_U40=1.150 TPD_U40=16.0 TD_U40=40.04 R_FPC_SHED=1.0 R_FPC_3V3=0.4
S_detl det_l_sw gnd det_l gnd SW_DET_K2
S_detr det_r_sw gnd det_r gnd SW_DET_K2
R_shed_v1   vsys       vsys_sns    {{R1_VAL}}
R_shed_v2   vsys_sns   gnd         {{R2_VAL}}
R_shed_hys  vsys_sns   hw_shed_n   {{RHYS_VAL}}
R_shed_pu   v3v3       hw_shed_n   10k
X_u19_ch1   vsys_sns   vref2v5     hw_shed_n vsys gnd TLV9022_CH_H00B PARAMS: VOS_CMP={{VOS_CMP}} RON_OD={{RON_OD}} IBIAS_P={{IBIAS_P}} START_PULL_LOW=0 GAIN_K={{GAIN_K}} IQ_UA=16.0
R_vm1       vref2v5    vref_mon    {{RVM1_VAL}}
R_vm2       vref_mon   gnd         {{RVM2_VAL}}
R_h12       vref1v25   vref125_h   {{RH12_VAL}}
C_h12       vref125_h  gnd         {{CH12_VAL}}
X_u19_ch2   vref_mon   vref125_h   hw_shed_n vsys gnd TLV9022_CH_H00B PARAMS: VOS_CMP={{VOS_CH2}} RON_OD={{RON_OD}} IBIAS_P={{IBIAS_P}} START_PULL_LOW=0 GAIN_K={{GAIN_K}} IQ_UA=16.0
X_u39_por   vref2v5    hw_shed_n   vsys gnd SUPERVISOR_EXACT_TPD_R1K PARAMS: VIT_TH={{VIT_U39}} TPD_US={{TPD_U39}} TD_MS={{TD_U39}} VDD_OP_MIN=1.70 VDD_RST_MIN=0.80 RON_OD=40.0 IQ_UA=2.4
R_u40_1     vref1v25   u40_sns     130k
R_u40_2     u40_sns    gnd         100k
X_u40_por   u40_sns    hw_shed_n   vsys gnd SUPERVISOR_EXACT_TPD_R1K PARAMS: VIT_TH={{{{VIT_U40}}*100.0/230.0}} TPD_US={{TPD_U40}} TD_MS={{TD_U40}} VDD_OP_MIN=1.70 VDD_RST_MIN=0.80 RON_OD=45.0 IQ_UA=5.5
R_shed_pdl  hw_shed_n  gnd         150k
.model SW_DET_K2 SW(Ron=0.5 Roff=100Meg Vt=1.65 Vh=0.1)
.ends HALO_K02B_REAL_VPOR

V_dl dl_hi 0 DC 3.3
V_dr dr_hi 0 DC 3.3

* 1) QA-T01A: Real TI TPS3897A C_CT=10nF POR formula (4s/uF * 0.01uF + 40us = 40.04ms, vs MASTER 12ms!)
V_vsys_a vsys_a 0 DC 3.80
V_3v3_a  v3v3_a 0 DC 3.30
V_r25_a  r25_a  0 PWL(0 2.50 49.999m 2.50 50.000m 0.0 50.500m 0.0 50.510m 2.50 110.0m 2.50)
V_r12_a  r12_a  0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 50.500m 0.0 50.510m 1.25 110.0m 1.25)
X_t01a vsys_a v3v3_a r25_a r12_a dl_hi dr_hi hws_a hwl_a sdr_a sdl_a opt_a dl_a dr_a 0 HALO_HW_FAST_SHED_K02B PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TD_U39=20.0 TPD_U40=50.0 TD_U40=40.04

* 2) QA-T01B: Worst-case NORMAL operation healthy 3.80V FALSE-TRIP check on U19 Ch2!
*    U38 low (-0.1634% = 2.495915V), R_VM1 +0.2375% (50018.51), R_VM2 -0.2375% (50978.64),
*    U12 +0.20% (1.2525V) and +0.50% (1.25625V), VOS_CH2 = -10mV (50dB WC), -6.5mV, -5.036mV (60dB WC)!
V_vsys_b vsys_b 0 DC 3.80
V_3v3_b  v3v3_b 0 PWL(0 3.30 50.0m 3.30 50.05m 3.65 52.0m 3.65 52.05m 3.30 110.0m 3.30)
V_r25_b  r25_b  0 DC 2.495915
V_r12_b1 r12_b1 0 DC 1.2525
V_r12_b2 r12_b2 0 DC 1.25625
X_t01b_10m  vsys_b v3v3_b r25_b r12_b1 dl_hi dr_hi hws_b10 hwl_b10 sdr_b10 sdl_b10 opt_b10 dl_b10 dr_b10 0 HALO_HW_FAST_SHED_K02B PARAMS: RVM1_VAL=50018.51 RVM2_VAL=50978.64 VOS_CH2=-0.010 TPD_U39=50.0 TPD_U40=50.0
X_t01b_6p5m vsys_b v3v3_b r25_b r12_b1 dl_hi dr_hi hws_b65 hwl_b65 sdr_b65 sdl_b65 opt_b65 dl_b65 dr_b65 0 HALO_HW_FAST_SHED_K02B PARAMS: RVM1_VAL=50018.51 RVM2_VAL=50978.64 VOS_CH2=-0.0065 TPD_U39=50.0 TPD_U40=50.0
X_t01b_05p  vsys_b v3v3_b r25_b r12_b2 dl_hi dr_hi hws_b05 hwl_b05 sdr_b05 sdl_b05 opt_b05 dl_b05 dr_b05 0 HALO_HW_FAST_SHED_K02B PARAMS: RVM1_VAL=50018.51 RVM2_VAL=50978.64 VOS_CH2=-0.005036 TPD_U39=50.0 TPD_U40=50.0

* 3) QA-T01C: Simultaneous partial droop (U38 2.50->2.15V & U12 1.25->1.00V) @ 2.95V brownout
*    with C_H12 -20% (0.8uF), R_H12 -5% (4.465k), VOS_CH2=+0.010V, TPD=100us extreme stress!
V_vsys_c vsys_c 0 DC 2.95
V_3v3_c  v3v3_c 0 DC 2.95
V_r25_c  r25_c  0 PWL(0 2.50 49.999m 2.50 50.000m 2.15 110.0m 2.15)
V_r12_c  r12_c  0 PWL(0 1.25 49.999m 1.25 50.000m 1.00 110.0m 1.00)
X_t01c vsys_c v3v3_c r25_c r12_c dl_hi dr_hi hws_c hwl_c sdr_c sdl_c opt_c dl_c dr_c 0 HALO_HW_FAST_SHED_K02B PARAMS: RH12_VAL=4.465k CH12_VAL=0.8u VOS_CH2=0.010 TPD_U39=100.0 TPD_U40=100.0

* 4) QA-T01D: Cold startup with realistic slow 5ms VSYS ramp (0->2.95V) AND V_3V3 pre-biased/asynchronous vs synchronous,
*    with real TPS3808 V_POR = 0.80V AND START_PULL_LOW=0 (undefined comparator output below 1.65V)!
V_vsys_d vsys_d 0 PWL(0 0.0 5.0m 2.95 110.0m 2.95)
V_3v3_d  v3v3_d 0 PWL(0 0.0 5.0m 2.95 110.0m 2.95)
V_3v3_d2 v3v3_d2 0 PWL(0 0.0 1.0m 3.30 110.0m 3.30)
V_r25_d  r25_d  0 PWL(0 0.0 10.0m 0.0 10.5m 2.50 110.0m 2.50)
V_r12_d  r12_d  0 PWL(0 0.0 10.0m 0.0 10.5m 1.25 110.0m 1.25)
X_t01d_sync  vsys_d v3v3_d  r25_d r12_d dl_hi dr_hi hws_ds hwl_ds sdr_ds sdl_ds opt_ds dl_ds dr_ds 0 HALO_K02B_REAL_VPOR PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0
X_t01d_async vsys_d v3v3_d2 r25_d r12_d dl_hi dr_hi hws_da hwl_da sdr_da sdl_da opt_da dl_da dr_da 0 HALO_K02B_REAL_VPOR PARAMS: VOS_CH2=0.010 TPD_U39=50.0 TPD_U40=50.0

* 5) QA-T01E: Staggered U12-first -> 100us later U38 fail at 100us extreme TPD + C_H12 -20% (0.8uF)
V_r12_e r12_e 0 PWL(0 1.25 49.999m 1.25 50.000m 0.0 110.0m 0.0)
V_r25_e r25_e 0 PWL(0 2.50 50.099m 2.50 50.100m 0.0 110.0m 0.0)
X_t01e vsys_c v3v3_c r25_e r12_e dl_hi dr_hi hws_e hwl_e sdr_e sdl_e opt_e dl_e dr_e 0 HALO_HW_FAST_SHED_K02B PARAMS: RH12_VAL=4.465k CH12_VAL=0.8u VOS_CH2=0.010 TPD_U39=100.0 TPD_U40=100.0

.tran 5u 110m 0 10u
.control
run
set wr_vecnames
meas tran t01a_t_release WHEN v(hws_a)=1.65 RISE=1 TD=50.5m
meas tran t01a_post_avg AVG v(hws_a) from=100.0m to=109.0m
meas tran t01b_10m_min MIN v(hws_b10) from=45.0m to=60.0m
meas tran t01b_6p5m_min MIN v(hws_b65) from=45.0m to=60.0m
meas tran t01b_05p_min MIN v(hws_b05) from=45.0m to=60.0m
meas tran t01c_max MAX v(hws_c) from=49.5m to=109.0m
meas tran t01d_sync_max MAX v(hws_ds) from=0.0m to=109.0m
meas tran t01d_async_max MAX v(hws_da) from=0.0m to=109.0m
meas tran t01d_async_t0p8_max MAX v(hws_da) from=0.0m to=2.0m
meas tran t01e_max MAX v(hws_e) from=49.5m to=109.0m
wrdata {wf_path} v(hws_a) v(hws_b10) v(hws_b65) v(hws_b05) v(hws_c) v(hws_ds) v(hws_da) v(hws_e)
quit
.endc
.end
"""
    cir.write_text(cir_text, encoding="utf-8")
    rc, log, el = run_ngspice(cir)
    (net_dir.parent / "logs" / "qa_t01_k02b_adversarial.log").write_text(log, encoding="utf-8")
    m = parse_meas(log)
    t_rel_ms = round((m["t01a_t_release"] - 0.05051) * 1e3, 3) if isinstance(m.get("t01a_t_release"), float) else None
    return {
        "rc": rc,
        "elapsed_s": el,
        "meas": m,
        "t01a_real_u40_10nf_por_hold_ms": t_rel_ms,
        "t01b_ch2_false_trip_at_10mV_vos_and_r_u12_tol": (isinstance(m.get("t01b_10m_min"), float) and m["t01b_10m_min"] < 0.8),
        "t01b_ch2_false_trip_at_6p5mV_vos_and_r_u12_tol": (isinstance(m.get("t01b_6p5m_min"), float) and m["t01b_6p5m_min"] < 0.8),
        "t01b_ch2_false_trip_at_5mV_vos_and_u12_0p5pct": (isinstance(m.get("t01b_05p_min"), float) and m["t01b_05p_min"] < 0.8),
        "t01d_async_sub_vpor_glitch_V": round(m["t01d_async_max"], 4) if isinstance(m.get("t01d_async_max"), float) else None,
    }


def run_t02_step_convergence_and_adversarial(net_dir: Path, wf_dir: Path) -> Dict[str, Any]:
    """
    QA T02 Step-size convergence (500ns -> 50ns -> 5ns -> 2ns) on K03-D critical corners
    PLUS ramp-rate sweep, low-overdrive t_PD sweep (100..600ns), and fine-step H05 @ 60C & 0C!
    """
    out: Dict[str, Any] = {"step_convergence": {}, "tpd_overdrive_sweep": {}, "ramp_rate_sweep": {}, "fine_h05_temp": {}}

    # 1) Step-size convergence on K03-D TB6 (exact k02_1 netlist)
    base_k02_1 = (MASTER_PV / "netlists" / "k02_1_tb6_all4_under_10ma.cir").read_text(encoding="utf-8")
    base_k02_1_nowf = re.sub(r"^wrdata .*$", "", base_k02_1, flags=re.MULTILINE)
    for tag, tstep, tmax, tstart, tstop in [
        ("master_tmax_500ns", "0.1u", "0.5u", "0", "3m"),
        ("qa_tmax_50ns", "20n", "50n", "0.95m", "1.20m"),
        ("qa_tmax_5ns", "5n", "5n", "0.99m", "1.08m"),
        ("qa_tmax_2ns", "2n", "2n", "0.995m", "1.05m"),
    ]:
        c_txt = re.sub(r"^\.tran .*$", f".tran {tstep} {tstop} {tstart} {tmax}", base_k02_1_nowf, flags=re.MULTILINE)
        if tstop != "3m":
            c_txt = re.sub(r"^meas tran .*_ss .*$", "", c_txt, flags=re.MULTILINE)
            c_txt = c_txt.replace("from=0.95m to=1.20m", f"from={tstart} to={tstop}")
        cp = net_dir / f"qa_t02_conv_{tag}.cir"
        cp.write_text(c_txt, encoding="utf-8")
        rc, log, el = run_ngspice(cp)
        m = parse_meas(log)
        peaks_mA = {k: round(v * 1e3, 4) for k, v in m.items() if k.endswith("_pk") and isinstance(v, float)}
        out["step_convergence"][tag] = {"rc": rc, "elapsed_s": el, "peaks_mA": peaks_mA}
        print(f"    step {tag:20s} rc={rc} el={el}s max_abs_pk={max((abs(v) for v in peaks_mA.values()), default=0):.3f} mA")

    # 2) Low-overdrive real TLV9021 t_PD sweep (100, 150, 250, 400, 600 ns) at fine tmax=5ns
    cir_tpd = net_dir / "qa_t02_tpd_overdrive_sweep.cir"
    lines = [
        "* QA T02 Real Low-Overdrive TLV9021 t_PD Sensitivity Sweep (tmax=5ns)",
        ".include ../lib/halo_ic01_r1k_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
        "V_BUS n_bus 0 PWL(0 3.15 1.0m 3.15 1.05m 4.35 1.15m 4.35)",
    ]
    meas_lines = []
    for tpd_ns in [100, 150, 250, 400, 600]:
        for cname, rc_ohm, vos, cpar, lpar in [
            (f"rb60_tpd{tpd_ns}", 0.670, -0.003423, 0.0, 0.0),
            (f"lb60_tpd{tpd_ns}", 0.440, -0.003423, 2.0, 5.0),
            (f"lb50_tpd{tpd_ns}", 0.440, -0.006500, 2.0, 5.0),
            (f"lb_nom_tpd{tpd_ns}", 0.440, 0.000000, 0.0, 0.0),
        ]:
            lines.append(f"V_c_{cname} nc0_{cname} 0 DC 3.20")
            lines.append(f"R_c_{cname} nc0_{cname} nc_{cname} {rc_ohm}")
            lines.append(
                f"X_d_{cname} nc_{cname} n_bus 0 FAST_IDEAL_DIODE_R1K PARAMS: "
                f"R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 "
                f"VOS_CMP={vos} VHYST=0.0 TPD_NS={tpd_ns}.0 V_UVLO=1.65 IQ_UA=18.0 "
                f"C_PAR_PF={cpar} L_PAR_NH={lpar} CINP_T_PF=209.0 CINM_T_PF=49.35"
            )
            meas_lines.append(f"let i_{cname} = -i(V_c_{cname})")
            meas_lines.append(f"meas tran {cname}_pk MIN i_{cname} from=0.99m to=1.08m")
    lines += [".tran 5n 1.08m 0.99m 5n", ".control", "run"] + meas_lines + ["quit", ".endc", ".end"]
    cir_tpd.write_text("\n".join(lines) + "\n", encoding="utf-8")
    rc, log, el = run_ngspice(cir_tpd)
    m = parse_meas(log)
    out["tpd_overdrive_sweep"] = {
        "rc": rc,
        "elapsed_s": el,
        "peaks_mA": {k: round(v * 1e3, 4) for k, v in m.items() if isinstance(v, float)},
    }
    print(f"    t_PD sweep rc={rc} el={el}s peaks={out['tpd_overdrive_sweep']['peaks_mA']}")

    # 3) Ramp-rate sweep (0.2..50 mV/us) at tmax=20ns (each ramp in its own tight window so fast!)
    ramp_res: Dict[str, Any] = {}
    for tag, slope_mv_us in [("r0p2", 0.2), ("r0p5", 0.5), ("r1p0", 1.0), ("r2p0", 2.0), ("r6p0", 6.0), ("r24p0", 24.0), ("r50p0", 50.0)]:
        dur_ms = 1.20 / slope_mv_us
        t_end_ramp = 0.2 + dur_ms
        t_stop = t_end_ramp + 0.05
        # Only need fine step around V_bus crossing 3.15->3.35V (first 0.20V/slope of ramp)
        tmax_str = "50n" if slope_mv_us >= 2.0 else "200n"
        cir_r = net_dir / f"qa_t02_ramp_{tag}.cir"
        cir_r.write_text(f"""* QA T02 Ramp-Rate {slope_mv_us} mV/us
.include ../lib/halo_ic01_r1k_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
V_bus bus 0 PWL(0 3.15 0.2m 3.15 {t_end_ramp:.6f}m 4.35 {t_stop + 0.1:.6f}m 4.35)
V_c_rb60 nc0_rb60 0 DC 3.20
R_c_rb60 nc0_rb60 nc_rb60 0.670
X_d_rb60 nc_rb60 bus 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.003423 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
V_c_lb50 nc0_lb50 0 DC 3.20
R_c_lb50 nc0_lb50 nc_lb50 0.440
X_d_lb50 nc_lb50 bus 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.006500 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
.tran {tmax_str} {t_stop:.4f}m 0.19m {tmax_str}
.control
run
let i_rb60 = -i(V_c_rb60)
let i_lb50 = -i(V_c_lb50)
meas tran rb60_pk MIN i_rb60 from=0.19m to={t_stop:.4f}m
meas tran lb50_pk MIN i_lb50 from=0.19m to={t_stop:.4f}m
quit
.endc
.end
""", encoding="utf-8")
        rc, log, el = run_ngspice(cir_r)
        m = parse_meas(log)
        ramp_res[tag] = {
            "slope_mV_per_us": slope_mv_us,
            "rc": rc,
            "elapsed_s": el,
            "rb60_pk_mA": round(m["rb60_pk"] * 1e3, 4) if isinstance(m.get("rb60_pk"), float) else None,
            "lb50_pk_mA": round(m["lb50_pk"] * 1e3, 4) if isinstance(m.get("lb50_pk"), float) else None,
        }
    out["ramp_rate_sweep"] = ramp_res
    print("    ramp sweep done:", {k: (v["rb60_pk_mA"], v["lb50_pk_mA"]) for k, v in ramp_res.items()})

    # 4) Fine-step H05 (tmax=5ns) at 0C and 60C
    for temp_c in [0, 60]:
        cir_h05 = net_dir / f"qa_t02_h05_fine_{temp_c}C.cir"
        cir_h05.write_text(f"""* QA T02 Fine-Step H05 (tmax=5ns) @ {temp_c}C
.include ../lib/halo_ic01_r1k_portable.lib
.option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10
.temp {temp_c}
V_bus_42 vbus_42 0 DC 4.200
V_in_42 vin_s42 0 PWL(0 4.260 0.2m 4.260 0.4m 4.185 0.6m 4.185 0.8m 4.100 1.0000m 4.100 1.0001m 3.000 1.1m 3.000)
R_s42 vin_s42 vin_m42 0.05
V_im42 vin_m42 vin_42 DC 0
X_h05_42 vin_42 vbus_42 0 FAST_IDEAL_DIODE_R1K PARAMS: R_INPT=20038.00 R_INPB=199620.00 R_INMT=19962.00 R_INMB=187355.30 R_HYS_D=9900000.00 VOS_CMP=-0.007782 VHYST=0.0 TPD_NS=150.0 V_UVLO=1.65 IQ_UA=18.0 C_PAR_PF=2.0 L_PAR_NH=5.0 CINP_T_PF=209.0 CINM_T_PF=49.35
.tran 5n 1.05m 0.99m 5n
.control
run
meas tran h05_42_fine_5ns_pk MIN i(V_im42) from=0.995m to=1.04m
quit
.endc
.end
""", encoding="utf-8")
        rc, log, el = run_ngspice(cir_h05)
        m = parse_meas(log)
        out["fine_h05_temp"][f"{temp_c}C"] = {
            "rc": rc,
            "elapsed_s": el,
            "h05_42_fine_5ns_pk_mA": round(m["h05_42_fine_5ns_pk"] * 1e3, 4) if isinstance(m.get("h05_42_fine_5ns_pk"), float) else None,
        }
    return out


def run_t03_extended_window(net_dir: Path, wf_dir: Path) -> Dict[str, Any]:
    """
    R1K-HW-WINDOW-01:
    1. Preserve exact original 30-46.5ms and full 47ms results from unmodified k03_1.
    2. Extend ONLY time window (200ms, and 500ms if unsettled) + finer step check (2us) on QA copy!
    """
    orig_txt = (MASTER_PV / "netlists" / "k03_1_affected_system_regressions.cir").read_text(encoding="utf-8")

    def build_extended(t_end_ms: int, step_str: str, tag: str) -> Tuple[Path, Path]:
        t_end_s = f"{t_end_ms / 1000.0:.4f}"
        wf = wf_dir / f"qa_t03_{tag}.dat"
        txt = orig_txt.replace("0.0470", t_end_s)
        txt = re.sub(r"^\.tran .*$", f".tran {step_str} {t_end_ms}m 29.5m {step_str}", txt, flags=re.MULTILINE)
        txt = txt.replace("from=30.0m to=46.5m", f"from=30.0m to={t_end_ms:.1f}m")
        txt = re.sub(r"^wrdata .*$", f"wrdata {wf} v(v3v3_detl_10us) v(v3v3_detr_10us) v(v3v3_c1_100mw) v(v3v3_c1_120mw) v(v3v3_h04_m09)", txt, flags=re.MULTILINE)
        p = net_dir / f"qa_t03_{tag}.cir"
        p.write_text(txt, encoding="utf-8")
        return p, wf

    def analyze_wf(wf: Path, t_end_ms: float) -> Dict[str, Any]:
        lines = [ln.strip() for ln in wf.read_text(encoding="utf-8").splitlines() if ln.strip()]
        vecs = ["v3v3_detl_10us", "v3v3_detr_10us", "v3v3_c1_100mw", "v3v3_c1_120mw", "v3v3_h04_m09"]
        ts: List[float] = []
        data: Dict[str, List[float]] = {v: [] for v in vecs}
        for ln in lines[1:]:
            parts = ln.split()
            if len(parts) < 10:
                continue
            try:
                t = float(parts[0])
                vals = [float(parts[2 * i + 1]) for i in range(5)]
            except ValueError:
                continue
            ts.append(t)
            for v, x in zip(vecs, vals):
                data[v].append(x)

        summary: Dict[str, Any] = {"samples": len(ts), "t_max_ms": round(ts[-1] * 1e3, 4) if ts else 0.0, "cases": {}}
        t_tail_start = (t_end_ms - 10.0) * 1e-3
        for v in vecs:
            arr = data[v]
            idx30 = [i for i, t in enumerate(ts) if t >= 0.030]
            min_v = min(arr[i] for i in idx30)
            min_idx = min(idx30, key=lambda i: arr[i])
            min_t_ms = round(ts[min_idx] * 1e3, 4)
            tail_idx = [i for i, t in enumerate(ts) if t >= t_tail_start]
            v_start_tail = arr[tail_idx[0]]
            v_end_tail = arr[tail_idx[-1]]
            drift_10ms_mV = round((v_end_tail - v_start_tail) * 1e3, 4)
            p2p_10ms_mV = round((max(arr[i] for i in tail_idx) - min(arr[i] for i in tail_idx)) * 1e3, 4)
            settled = (abs(drift_10ms_mV) < 0.5 and p2p_10ms_mV < 1.0)
            v_46p5 = min((abs(ts[i] - 0.0465), arr[i]) for i in idx30)[1]
            v_47p0 = min((abs(ts[i] - 0.0470), arr[i]) for i in idx30)[1]
            summary["cases"][v] = {
                "v_min_V": round(min_v, 6),
                "t_at_min_ms": min_t_ms,
                "v_at_46p5ms_V": round(v_46p5, 6),
                "v_at_47p0ms_V": round(v_47p0, 6),
                "v_end_V": round(v_end_tail, 6),
                "trailing_10ms_drift_mV": drift_10ms_mV,
                "trailing_10ms_p2p_mV": p2p_10ms_mV,
                "steady_state_reached": settled,
                "pass_model_ge_2p80V": (min_v >= 2.80),
            }
        return summary

    res: Dict[str, Any] = {
        "predefined_protocol": {
            "steady_state_criterion": "|V(t_end) - V(t_end - 10ms)| < 0.5 mV AND trailing 10ms pk-pk < 1.0 mV",
            "simulation_cap_ms": 500.0,
            "unconverged_policy": "Report explicit UNSETTLED_AT_CAP with trailing drift; never truncate silently.",
            "model_threshold_note": "2.80 V is legacy model criterion only; D08-B remains UNAPPROVED, T02 OPEN.",
        }
    }

    orig_wf = wf_dir / "k03_1_system_regressions.dat"
    if orig_wf.exists():
        res["original_47ms_full_waveform"] = analyze_wf(orig_wf, 47.0)

    p200, wf200 = build_extended(200, "10u", "ext_200ms_10u")
    rc200, log200, el200 = run_ngspice(p200)
    an200 = analyze_wf(wf200, 200.0)
    res["extended_200ms_10us"] = {"rc": rc200, "elapsed_s": el200, "meas": parse_meas(log200), "analysis": an200}
    print("    T03 200ms:", {k: (v["v_min_V"], v["t_at_min_ms"], v["steady_state_reached"]) for k, v in an200["cases"].items()})

    all_settled_200 = all(c["steady_state_reached"] for c in an200["cases"].values())
    if not all_settled_200:
        p500, wf500 = build_extended(500, "20u", "ext_500ms_20u")
        rc500, log500, el500 = run_ngspice(p500)
        an500 = analyze_wf(wf500, 500.0)
        res["extended_500ms_20us"] = {"rc": rc500, "elapsed_s": el500, "meas": parse_meas(log500), "analysis": an500}
        print("    T03 500ms:", {k: (v["v_min_V"], v["t_at_min_ms"], v["steady_state_reached"]) for k, v in an500["cases"].items()})

    p100_2u, wf100_2u = build_extended(100, "2u", "ext_100ms_2u_stepcheck")
    rc100, log100, el100 = run_ngspice(p100_2u)
    an100 = analyze_wf(wf100_2u, 100.0)
    res["step_convergence_100ms_2us"] = {"rc": rc100, "elapsed_s": el100, "meas": parse_meas(log100), "analysis": an100}
    print("    T03 100ms@2us:", {k: (v["v_min_V"], v["t_at_min_ms"]) for k, v in an100["cases"].items()})
    return res


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "netlists").mkdir(parents=True)
    (WORK / "waveforms").mkdir(parents=True)
    (WORK / "logs").mkdir(parents=True)
    shutil.copytree(MASTER_PV / "lib", WORK / "lib")

    out: Dict[str, Any] = {
        "simulator": subprocess.check_output(["ngspice", "--version"], text=True).splitlines()[1].strip(),
        "master_exact_repro": {},
    }

    print("[1/5] Re-executing 7 non-hanging MASTER K01/K02/K03 netlists natively in ngspice-42...")
    for fn in [
        "k01_1_supervisor_tpd_calibration.cir",
        "k01_2_original_d1_d7_exact_parity.cir",
        "k01_3_doublefault_matrix_real_tpd.cir",
        "k01_4_normal_thresholds_cmrr.cir",
        "k02_1_tb6_all4_under_10ma.cir",
        "k03_1_affected_system_regressions.cir",
        "k03_2_latency_decomposition_10ns.cir",
    ]:
        r = run_master_exact_copy(fn, WORK / "netlists", WORK / "waveforms")
        out["master_exact_repro"][fn] = r
        print(f"  {fn:45s} rc={r['rc']} elapsed={r['elapsed_s']}s rows={r['data_rows']}")

    print("[2/5] Running k02_2 split + forward-conduction chatter diagnosis...")
    out["k02_2_split_and_chatter"] = run_k02_2_split_and_forward_chatter(WORK / "netlists", WORK / "waveforms")

    print("[3/5] Running QA T01 adversarial probes (real U40 40.04ms POR, Ch2 normal false-trip, real V_POR=0.80V)...")
    out["qa_t01_adversarial"] = run_t01_qa_adversarial(WORK / "netlists", WORK / "waveforms")
    print("  T01 adv:", {k: v for k, v in out["qa_t01_adversarial"].items() if k != "meas"})

    print("[4/5] Running QA T02 step-convergence (500ns->2ns), low-overdrive t_PD sweep, ramp-rate sweep & fine H05...")
    out["qa_t02_step_and_adv"] = run_t02_step_convergence_and_adversarial(WORK / "netlists", WORK / "waveforms")

    print("[5/5] Running QA T03 R1K-HW-WINDOW-01 extended window (47ms / 200ms / 500ms + 2us step check)...")
    out["qa_t03_extended_window"] = run_t03_extended_window(WORK / "netlists", WORK / "waveforms")

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("ALL DONE! SAVED:", OUT_JSON)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
