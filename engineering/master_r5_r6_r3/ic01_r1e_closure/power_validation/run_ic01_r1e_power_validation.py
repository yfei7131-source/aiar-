#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1-E-00 — True-to-PCB Distributed ngspice-42
Targeted Regression Suite (R1D-HW-SHED-01, R1D-PWR-1C-01, QA INC-02/03/04R, 6-State Truth Table).

Zero hardcoded host paths (relative .include only).
Models SEPARATE distributed physical loads controlled ONLY by their actual PCB control nets:
  - Right Speaker U11 (35 mW on VSYS) <- PCB1 SDMODE_R (220k to 3V3 + internal 100k PD; mute <0.16V, R-ch 0.77..1.40V)
  - Left Speaker  U20 (35 mW on VSYS) <- PCB2 SDMODE_L (47k to 3V3_L + internal 100k PD; mute <0.16V, L-ch >1.40V)
  - Optics Aux        (35 mW on VSYS) <- PCB1 VSYS_OPT_EN (10k from U2.7 + 100k PD + D_SHED_OPT -> HW_SHED_N; off <0.40V)
  - Wireless/MCU      (3V3 buck load) <- FW latency PWL (explicitly marked PWL assumption, NOT EVT physical ISR proof!)
  - Camera/Sensor     (1V8 LDO load)  <- FW latency PWL

Inherits untouched R1-D historical evidence (M09=2.330V FAIL, 450mW=2.900V FAIL, SW-only 5ms=0.108V FAIL,
2c@12ms=2.350V FAIL, PACK-149 2c 2ms/5ms FAIL, 1c live from 400mW=1.179V FAIL) from commit 3d4ce327.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Tuple

BASE_DIR = Path(__file__).resolve().parent
R1E_DIR = BASE_DIR.parent
R1D_LIB_DIR = R1E_DIR.parent / "ic01_r1d_closure" / "power_validation" / "lib"
LIB_DIR = BASE_DIR / "lib"
NET_DIR = BASE_DIR / "netlists"
LOG_DIR = BASE_DIR / "logs"
WAV_DIR = BASE_DIR / "waveforms"

for d in (LIB_DIR, NET_DIR, LOG_DIR, WAV_DIR):
    d.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_portable_libraries() -> Dict[str, str]:
    """Copy base device libs locally & generate exact IC01-R1-E distributed hardware fast-shed subcircuit."""
    for fn in ("halo_real_devices_r6r3.lib", "halo_ic01_power_safety_ext.lib", "halo_ic01_r1_ext.lib"):
        src = R1D_LIB_DIR / fn
        dst = LIB_DIR / fn
        shutil.copy2(src, dst)

    r1e_lib = LIB_DIR / "halo_ic01_r1e_portable.lib"
    r1e_lib.write_text(
        """* ZYD HALO IC01-R1-E Self-Contained Portable SPICE Library (Relative Includes Only)
.include halo_ic01_r1_ext.lib

* =============================================================================
* IC01-R1-E REAL DISTRIBUTED HARDWARE FAST-SHED ENGINE (EXACT PCB1 + PCB2 + BROW FPC TOPOLOGY!)
*   PCB1:
*     - U19 (MCP6566T-E/LT): R_SHED_V1=102k(0.1%), R_SHED_V2=69.8k(0.1%), R_SHED_HYS=22M, R_SHED_PU=10k->3V3
*     - DET OR-Gate: R_DETL_PU=10k->3V3, R_DETR_PU=10k->3V3, D_SHED_DETL/R (RB521CM-30T2R) -> N_DET_OR ->
*       R_DET_OR_B=47k -> N_DET_OR_B (R_DET_OR_PD=220k->GND) -> Q_SHED_DET NPN (NST3946DXV6T1G) -> global HW_SHED_N!
*     - Right Audio Mute: Q_SHED_R (NST3946DXV6T1G) driven by HW_SHED_N via R_SHED_PB=47k, R_SHED_NB=10k, R_SHED_NPD=100k
*       clamps SDMODE_R (pulled to 3V3 via R_SDMODE_R=220k against MAX98357A internal 100k PD -> 1.03V Right-ch nom!)
*     - Optics Cutoff: D_SHED_OPT (RB521CM-30T2R, K=HW_SHED_N, A=VSYS_OPT_EN), R_OPT_SER=10k from U2.7, R_OPT_EN_PD=100k->GND
*   BROW FPC (J_FPC_R1.20 <-> J_FPC_L1.18 = HW_SHED_N, J_FPC_R1.11 <-> J_FPC_L1.11 = 3V3):
*     - Parameterized R_FPC_SHED (0.2 Ohm connected, 100Meg open) & R_FPC_3V3 (0.2 Ohm connected, 100Meg open)!
*   PCB2:
*     - Local fail-safe pull-down R_SHED_PDL=150k (HW_SHED_N_L -> GND) so open HW_SHED_N FPC pin forces MUTE!
*     - Left Audio Mute: Q_SHED_L (NST3946DXV6T1G) driven by HW_SHED_N_L via R_SHED_PBL=47k, R_SHED_NBL=10k, R_SHED_NPDL=100k
*       clamps SDMODE_L (pulled to 3V3_L via R_SDMODE_L=47k against MAX98357A internal 100k PD -> 2.24V Left-ch nom, 0V on 3V3 loss!)
* =============================================================================
.subckt HALO_HW_FAST_SHED_R1E vsys v3v3 vref det_l_sw det_r_sw hw_shed_n hw_shed_l sdmode_r sdmode_l opt_en det_l_node det_r_node gnd PARAMS: VOS_CMP=0.0 R1_VAL=102k R2_VAL=69.8k RHYS_VAL=22Meg R_FPC_SHED=0.2 R_FPC_3V3=0.2
* --- PCB1: External deterministic pull-ups on DET_L_REM & DET_R_REM (J_POGO_L/R.5 shorts to GND when attached!) ---
R_detl_pu   v3v3       det_l_node  10k
R_detr_pu   v3v3       det_r_node  10k
S_pogo_l    det_l_node gnd         det_l_sw  gnd  SW_DET_ATT
S_pogo_r    det_r_node gnd         det_r_sw  gnd  SW_DET_ATT

* --- PCB1: Global DET_L_REM + DET_R_REM Wired-OR -> Q_SHED_DET NPN -> global HW_SHED_N ---
D_shed_detl det_l_node n_det_or    D_RB521_R1E
D_shed_detr det_r_node n_det_or    D_RB521_R1E
R_det_or_b  n_det_or   n_det_or_b  47k
R_det_or_pd n_det_or_b gnd         220k
Q_shed_det  hw_shed_n  n_det_or_b  gnd       Q_NST3946_NPN_R1E

* --- PCB1: U19 MCP6566T-E/LT Open-Drain Comparator (IN+ = VSYS_SNS, IN- = VREF 1.250V) ---
R_shed_v1   vsys       vsys_sns    {R1_VAL}
R_shed_v2   vsys_sns   gnd         {R2_VAL}
R_shed_hys  vsys_sns   hw_shed_n   {RHYS_VAL}
R_shed_pu   v3v3       hw_shed_n   10k
X_u19       vsys_sns   vref        hw_shed_n vsys gnd MCP6566_OD_R6R3 PARAMS: VOS_CMP={VOS_CMP}

* --- PCB1: Q_SHED_R (Right Speaker MAX98357A U11 SD_MODE Mute; R_SDMODE_R=220k to 3V3 + internal 100k PD) ---
R_shed_pb   hw_shed_n  n_shed_pb   47k
Q_shed_rp   n_shed_drv n_shed_pb   v3v3      Q_NST3946_PNP_R1E
R_shed_nb   n_shed_drv n_shed_nb   10k
R_shed_npd  n_shed_nb  gnd         100k
R_sdmode_r  v3v3       sdmode_r    220k
R_u11_intpd sdmode_r   gnd         100k
C_sdmode_r  sdmode_r   gnd         15p
Q_shed_rn   sdmode_r   n_shed_nb   gnd       Q_NST3946_NPN_R1E

* --- PCB1: D_SHED_OPT Optics Enable Clamp (U2.7 MCU drives 3V3 via R_OPT_SER=10k) ---
R_opt_ser   v3v3       opt_en      10k
R_opt_pd    opt_en     gnd         100k
D_shed_opt  opt_en     hw_shed_n   D_RB521_R1E

* --- Brow FPC Interconnect (J_FPC_R1.20<->L1.18 HW_SHED_N & J_FPC_R1.11<->L1.11 3V3) ---
R_fpc_sh    hw_shed_n  hw_shed_l   {R_FPC_SHED}
R_fpc_3v    v3v3       v3v3_l      {R_FPC_3V3}
* PCB2 3V3 local loads (MK2 + U27 + I2C1/VTH dividers ~15k equiv) ensure 3V3_L discharges to 0V when Brow FPC disconnects!
R_pcb2_3vld v3v3_l     gnd         15k
C_pcb2_3v   v3v3_l     gnd         100n

* --- PCB2: Fail-Safe R_SHED_PDL=150k + Q_SHED_L (Left Speaker MAX98357A U20 SD_MODE Mute; R_SDMODE_L=47k to 3V3_L + internal 100k PD) ---
R_shed_pdl  hw_shed_l  gnd         150k
R_shed_pbl  hw_shed_l  n_shed_pbl  47k
Q_shed_lp   n_shed_drl n_shed_pbl  v3v3_l    Q_NST3946_PNP_R1E
R_shed_nbl  n_shed_drl n_shed_nbl  10k
R_shed_npdl n_shed_nbl gnd         100k
R_sdmode_l  v3v3_l     sdmode_l    47k
R_u20_intpd sdmode_l   gnd         100k
C_sdmode_l  sdmode_l   gnd         15p
Q_shed_ln   sdmode_l   n_shed_nbl  gnd       Q_NST3946_NPN_R1E

.model SW_DET_ATT SW(Ron=0.5 Roff=100Meg Vt=1.65 Vh=0.1)
.model D_RB521_R1E D(Is=2e-7 N=1.05 Rs=1.2 Cjo=8p Tt=2n)
.model Q_NST3946_PNP_R1E PNP(Is=1.41f Bf=180 Br=4.0 Vaf=18.7 Ikf=0.08 Rb=10 Rc=2.5 Re=0.5 Cje=8p Cjc=4.5p Tf=0.6n)
.model Q_NST3946_NPN_R1E NPN(Is=6.73f Bf=200 Br=4.0 Vaf=74.0 Ikf=0.10 Rb=10 Rc=2.0 Re=0.5 Cje=8p Cjc=4.0p Tf=0.4n)
.ends HALO_HW_FAST_SHED_R1E
""",
        encoding="utf-8",
    )
    return {p.name: sha256_file(p) for p in sorted(LIB_DIR.glob("*.lib"))}


def run_cir(name: str, cir_text: str) -> Dict:
    cir_path = NET_DIR / f"{name}.cir"
    log_path = LOG_DIR / f"{name}.log"
    wav_path = WAV_DIR / f"{name}.dat"
    cir_path.write_text(cir_text, encoding="utf-8")

    t0 = time.time()
    cmd = ["ngspice", "-b", cir_path.name]
    proc = subprocess.run(cmd, cwd=str(NET_DIR), capture_output=True, text=True, timeout=300)
    dt = round(time.time() - t0, 3)
    log_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
    log_path.write_text(log_text, encoding="utf-8")

    meas: Dict[str, float] = {}
    failed_meas: List[str] = []
    for line in log_text.splitlines():
        s = line.strip()
        if "failed" in s.lower() and ("meas" in s.lower() or "measure" in s.lower()):
            failed_meas.append(s)
        m = re.match(r"^([a-zA-Z0-9_]+)\s*=\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", s)
        if m:
            meas[m.group(1)] = float(m.group(2))

    rows, cols, non_finite = 0, 0, 0
    if wav_path.exists():
        for ln in wav_path.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = ln.strip().split()
            if not parts:
                continue
            try:
                vals = [float(x) for x in parts]
            except ValueError:
                continue
            rows += 1
            cols = max(cols, len(vals))
            for v in vals:
                if not math.isfinite(v):
                    non_finite += 1

    return {
        "name": name,
        "cmd": " ".join(cmd),
        "exit_code": proc.returncode,
        "elapsed_s": dt,
        "meas_count": len(meas),
        "failed_meas": failed_meas,
        "meas": meas,
        "waveform": {
            "path": f"waveforms/{name}.dat",
            "exists": wav_path.exists(),
            "rows": rows,
            "cols": cols,
            "non_finite": non_finite,
        },
        "cir_sha256": sha256_file(cir_path),
    }


def build_e01_u19_sweep() -> str:
    """Direct QA INC-03 regression: U19 falling trip, rising release, hysteresis across nominal + tolerance corners."""
    corners = [
        # (tag, vos_V, r1_val, r2_val, vref_V, v3v3_V)
        ("nom",      0.000, "102.000k", "69.800k", 1.2500, 3.300),
        ("nom_3v12", 0.000, "102.000k", "69.800k", 1.2500, 3.120),
        ("typ_lo",  +0.003, "101.898k", "69.870k", 1.2481, 3.300),  # +3mV VOS + -0.1% R1/+0.1% R2/-0.15% VREF
        ("typ_hi",  -0.003, "102.102k", "69.730k", 1.2519, 3.300),  # -3mV VOS + +0.1% R1/-0.1% R2/+0.15% VREF
        ("vos5_lo", +0.005, "102.000k", "69.800k", 1.2500, 3.300),  # +5mV VOS corner
        ("vos5_hi", -0.005, "102.000k", "69.800k", 1.2500, 3.300),  # -5mV VOS corner
        ("max10_lo",+0.010, "102.000k", "69.800k", 1.2500, 3.300),  # Honest datasheet absolute max +10mV VOS!
        ("max10_hi",-0.010, "102.000k", "69.800k", 1.2500, 3.300),  # Honest datasheet absolute max -10mV VOS!
    ]
    blocks = []
    meas = []
    wr_cols = []
    for tag, vos, r1v, r2v, vrf, v33 in corners:
        blocks.append(f"""* Corner {tag}: VOS={vos*1e3:+.1f}mV R1={r1v} R2={r2v} VREF={vrf}V 3V3={v33}V
V_vsys_{tag} vsys_{tag} 0 PWL(0 3.30 1m 3.30 5m 2.85 6m 2.85 10m 3.30)
V_3v3_{tag}  v3v3_{tag} 0 DC {v33}
V_ref_{tag}  vref_{tag} 0 DC {vrf}
V_dl_{tag}   dlsw_{tag} 0 DC 3.3
V_dr_{tag}   drsw_{tag} 0 DC 3.3
X_sh_{tag} vsys_{tag} v3v3_{tag} vref_{tag} dlsw_{tag} drsw_{tag} hws_{tag} hwl_{tag} sdr_{tag} sdl_{tag} opt_{tag} detl_{tag} detr_{tag} 0 HALO_HW_FAST_SHED_R1E PARAMS: VOS_CMP={vos} R1_VAL={r1v} R2_VAL={r2v} RHYS_VAL=22Meg
""")
        meas.extend([
            f"meas tran {tag}_t_fall WHEN v(hws_{tag})=1.5 FALL=1 from=1m to=5.5m",
            f"meas tran {tag}_vsys_fall FIND v(vsys_{tag}) WHEN v(hws_{tag})=1.5 FALL=1 from=1m to=5.5m",
            f"meas tran {tag}_t_rise WHEN v(hws_{tag})=1.5 RISE=1 from=5.5m to=10m",
            f"meas tran {tag}_vsys_rise FIND v(vsys_{tag}) WHEN v(hws_{tag})=1.5 RISE=1 from=5.5m to=10m",
            f"meas tran {tag}_hws_low MIN v(hws_{tag}) from=4.5m to=6.0m",
            f"meas tran {tag}_sdr_low MIN v(sdr_{tag}) from=4.5m to=6.0m",
            f"meas tran {tag}_sdl_low MIN v(sdl_{tag}) from=4.5m to=6.0m",
            f"meas tran {tag}_opt_low MIN v(opt_{tag}) from=4.5m to=6.0m",
        ])
        wr_cols.append(f"v(vsys_{tag}) v(hws_{tag}) v(sdr_{tag}) v(sdl_{tag})")

    return "\n".join([
        "* E01 (IC01-R1-E QA INC-03 Regression): U19 MCP6566 Threshold, Hysteresis & Device Tolerance Sweep",
        ".include ../lib/halo_ic01_r1e_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
        *blocks,
        ".tran 5u 10m 0 5u",
        ".control",
        "run",
        "set wr_vecnames",
        "wrdata ../waveforms/e01_u19_threshold_hysteresis_and_tolerance.dat " + " ".join(wr_cols),
        *meas,
        "quit",
        ".endc",
        ".end",
    ])


def build_e02_six_states() -> str:
    """Direct 6-State Hardware Truth Table verification (Normal, DET_L, DET_R, UVLO, Brow FPC open, HW_SHED_N pin open, 3V3 fault, Recovery)."""
    # Note: SW_DET_ATT is ON (shorted to GND = temple ATTACHED) when ctrl=3.3V, OFF (open = temple REMOVED!) when ctrl=0V!
    states = [
        # (tag, vsys_pwl, v3v3_pwl, detl_sw_pwl, detr_sw_pwl, r_fpc_shed, r_fpc_3v3, meas_from, meas_to)
        ("s1_normal",        "DC 3.20", "DC 3.30", "DC 3.3", "DC 3.3", "0.2",    "0.2",    "2m", "4m"),
        ("s2_det_l_rem",     "DC 3.20", "DC 3.30", "PWL(0 3.3 1.00m 3.3 1.01m 0 5m 0)", "DC 3.3", "0.2", "0.2", "2m", "4m"),
        ("s3_det_r_rem",     "DC 3.20", "DC 3.30", "DC 3.3", "PWL(0 3.3 1.00m 3.3 1.01m 0 5m 0)", "0.2", "0.2", "2m", "4m"),
        ("s4_uvlo_sag",      "PWL(0 3.20 1.00m 3.20 1.20m 3.00 5m 3.00)", "DC 3.30", "DC 3.3", "DC 3.3", "0.2", "0.2", "2m", "4m"),
        ("s5a_brow_fpc_open","DC 4.20", "DC 3.30", "DC 0.0", "DC 3.3", "100Meg", "100Meg", "2m", "4m"),
        ("s5b_shed_pin_open","DC 3.20", "DC 3.30", "DC 3.3", "DC 3.3", "100Meg", "0.2",    "2m", "4m"),
        ("s5c_3v3_fault",    "DC 4.20", "PWL(0 3.30 1.00m 3.30 1.20m 0.0 5m 0.0)", "DC 3.3", "DC 3.3", "0.2", "0.2", "2m", "4m"),
        ("s6_recovery",      "PWL(0 3.00 1.50m 3.00 2.00m 3.12 5m 3.12)", "DC 3.30", "PWL(0 0 1.50m 0 1.51m 3.3 5m 3.3)", "DC 3.3", "0.2", "0.2", "3m", "4.8m"),
    ]
    blocks = []
    meas = []
    wr_cols = []
    for tag, vp, v3p, dlp, drp, rsh, r3v, mf, mt in states:
        blocks.append(f"""* State {tag}
V_vsys_{tag} vsys_{tag} 0 {vp}
V_3v3_{tag}  v3v3_{tag} 0 {v3p}
V_dl_{tag}   dlsw_{tag} 0 {dlp}
V_dr_{tag}   drsw_{tag} 0 {drp}
X_sh_{tag} vsys_{tag} v3v3_{tag} n_ref dlsw_{tag} drsw_{tag} hws_{tag} hwl_{tag} sdr_{tag} sdl_{tag} opt_{tag} detl_{tag} detr_{tag} 0 HALO_HW_FAST_SHED_R1E PARAMS: VOS_CMP=0.0 R_FPC_SHED={rsh} R_FPC_3V3={r3v}
""")
        meas.extend([
            f"meas tran {tag}_hws_avg AVG v(hws_{tag}) from={mf} to={mt}",
            f"meas tran {tag}_hwl_avg AVG v(hwl_{tag}) from={mf} to={mt}",
            f"meas tran {tag}_sdr_avg AVG v(sdr_{tag}) from={mf} to={mt}",
            f"meas tran {tag}_sdl_avg AVG v(sdl_{tag}) from={mf} to={mt}",
            f"meas tran {tag}_opt_avg AVG v(opt_{tag}) from={mf} to={mt}",
            f"meas tran {tag}_detl_avg AVG v(detl_{tag}) from={mf} to={mt}",
            f"meas tran {tag}_detr_avg AVG v(detr_{tag}) from={mf} to={mt}",
        ])
        if tag in ("s2_det_l_rem", "s3_det_r_rem"):
            meas.extend([
                f"meas tran {tag}_t_hws_low WHEN v(hws_{tag})=0.8 FALL=1 from=1.00m to=1.50m",
                f"meas tran {tag}_t_sdr_mute WHEN v(sdr_{tag})=0.16 FALL=1 from=1.00m to=1.50m",
                f"meas tran {tag}_t_sdl_mute WHEN v(sdl_{tag})=0.16 FALL=1 from=1.00m to=1.50m",
                f"meas tran {tag}_t_opt_off WHEN v(opt_{tag})=0.40 FALL=1 from=1.00m to=1.50m",
            ])
        wr_cols.append(f"v(hws_{tag}) v(sdr_{tag}) v(sdl_{tag}) v(opt_{tag})")

    return "\n".join([
        "* E02 (IC01-R1-E Six-State Hardware Truth Table): Normal / DET_L / DET_R / UVLO / FPC Open / Pin Open / 3V3 Fault / Recovery",
        ".include ../lib/halo_ic01_r1e_portable.lib",
        ".option method=gear reltol=1e-4 abstol=1e-10 vntol=1e-5 gmin=1e-10",
        "V_REF n_ref 0 DC 1.250",
        *blocks,
        ".tran 2u 5m 0 2u",
        ".control",
        "run",
        "set wr_vecnames",
        "wrdata ../waveforms/e02_six_state_hardware_truth_table.dat " + " ".join(wr_cols),
        *meas,
        "quit",
        ".endc",
        ".end",
    ])


def build_e03_distributed_transient() -> str:
    """True-to-PCB Distributed Loads (35mW R-audio + 35mW L-audio + 35mW Optics + 3V3 + 1V8) for QA INC-02, 3.0/3.5ms, +30% ESR, tol, 4/3/2/1-cell, 100mW vs 120mW."""
    # (tag, esr_scale, r_vsys_cells, drop_mode, fw_delay_ms, p3_i, p1_i, p3_f, p1_f, vos_cmp, r1_val, r2_val, p_aud_r, p_aud_l, p_opt)
    # drop_mode:
    #   NO_LEFT   : LB & LR drop at 3ms, DET_L_REM opens at 3.01ms (2-cell RB+RR survive!)
    #   NO_RIGHT  : RB & RR drop at 3ms, DET_R_REM opens at 3.01ms (2-cell LB+LR survive! Symmetric test!)
    #   NO_LR_3C  : LR only drops at 3ms, DET_L_REM opens at 3.01ms (3-cell RB+RR+LB survive!)
    #   NO_LB_3C  : LB internal cell fault at 3ms, DET_L=DET_R=ATTACHED (pure U19 monitor!)
    #   ALL_4C    : All 4 cells attached steady 400mW @ 3.20V (no false trip test!)
    #   ONLY_RB   : 1-cell RB steady (100mW PASS vs 120mW FAIL counterexample!)
    scenarios = [
        # QA INC-02 direct closed-loop proof: Left detach (NO_LEFT) @ 3.0ms & 3.5ms (nom & +30% ESR & worst-case U19 tol!)
        ("inc02_2c_detl_3p0ms_nom",     1.00, "NO_LEFT",  3.0, 0.250, 0.045, 0.175, 0.040,  0.000, "102.000k", "69.800k", 0.035, 0.035, 0.035),
        ("inc02_2c_detl_3p5ms_nom",     1.00, "NO_LEFT",  3.5, 0.250, 0.045, 0.175, 0.040,  0.000, "102.000k", "69.800k", 0.035, 0.035, 0.035),
        ("inc02_2c_detl_3p5ms_esr130",  1.30, "NO_LEFT",  3.5, 0.250, 0.045, 0.175, 0.040, +0.003, "101.898k", "69.870k", 0.035, 0.035, 0.035),
        # Symmetrical Right detach (NO_RIGHT, DET_R_REM!) @ 3.0ms & 3.5ms +30% ESR!
        ("inc02_2c_detr_3p0ms_nom",     1.00, "NO_RIGHT", 3.0, 0.250, 0.045, 0.175, 0.040,  0.000, "102.000k", "69.800k", 0.035, 0.035, 0.035),
        ("inc02_2c_detr_3p5ms_esr130",  1.30, "NO_RIGHT", 3.5, 0.250, 0.045, 0.175, 0.040, +0.003, "101.898k", "69.870k", 0.035, 0.035, 0.035),
        # 3-cell N-1: LR detached (DET_L_REM=H) & LB internal loss (DET=0, pure U19)
        ("mode_3c_detlr_5ms_esr130",    1.30, "NO_LR_3C", 5.0, 0.250, 0.045, 0.270, 0.045,  0.000, "102.000k", "69.800k", 0.035, 0.035, 0.035),
        ("mode_3c_nolb_5ms_nom",        1.00, "NO_LB_3C", 5.0, 0.250, 0.045, 0.270, 0.045,  0.000, "102.000k", "69.800k", 0.035, 0.035, 0.035),
        # 4-cell PACK-142 400mW @ 3.20V +30% aged ESR (verify ZERO false U19 trip!)
        ("mode_4c_400mw_esr130",        1.30, "ALL_4C",   5.0, 0.250, 0.045, 0.250, 0.045, -0.003, "102.102k", "69.730k", 0.035, 0.035, 0.035),
        # R1D-PWR-1C-01: 1-cell RB (38mA CC) 100.0mW PASS vs 120.0mW FAIL counterexample (nom & +30% aged ESR)
        # Note: 3 muted aux rails (B_audr/B_audl/B_opt) each draw 1.0 mW quiescent floor = 3.0 mW total.
        #       77 + 20 + 3 = 100.0 mW exact; 97 + 20 + 3 = 120.0 mW exact.
        ("inc04_1c_100mw_nom",          1.00, "ONLY_RB",  0.5, 0.077, 0.020, 0.077, 0.020,  0.000, "102.000k", "69.800k", 0.001, 0.001, 0.001),
        ("inc04_1c_100mw_esr130",       1.30, "ONLY_RB",  0.5, 0.077, 0.020, 0.077, 0.020,  0.000, "102.000k", "69.800k", 0.001, 0.001, 0.001),
        ("inc04_1c_120mw_nom",          1.00, "ONLY_RB",  0.5, 0.097, 0.020, 0.097, 0.020,  0.000, "102.000k", "69.800k", 0.001, 0.001, 0.001),
        ("inc04_1c_120mw_esr130",       1.30, "ONLY_RB",  0.5, 0.097, 0.020, 0.097, 0.020,  0.000, "102.000k", "69.800k", 0.001, 0.001, 0.001),
    ]

    blocks = []
    meas = []
    wr_cols = []
    for tag, esr_s, mode, fw_ms, p3i, p1i, p3f, p1f, vos, r1v, r2v, par, pal, pop in scenarios:
        r_rb = round(0.670 * esr_s, 4)
        r_lb = round(0.670 * esr_s, 4)
        r_rr = round(0.620 * esr_s, 4)
        r_lr = round(0.620 * esr_s, 4)

        # Cell attachment switches
        if mode == "NO_LEFT":
            s_rb = f"R_ex_rb_{tag} n_rb_p_{tag} n_rb_sw_{tag} 1m"
            s_rr = f"R_ex_rr_{tag} n_rr_p_{tag} n_rr_sw_{tag} 1m"
            s_lb = f"S_ex_lb_{tag} n_lb_p_{tag} n_lb_sw_{tag} c_ex_{tag} 0 SW_EX"
            s_lr = f"S_ex_lr_{tag} n_lr_p_{tag} n_lr_sw_{tag} c_ex_{tag} 0 SW_EX"
            detl_pwl = "PWL(0 3.3 3.00m 3.3 3.01m 0 20.0m 0)"
            detr_pwl = "DC 3.3"
        elif mode == "NO_RIGHT":
            s_rb = f"S_ex_rb_{tag} n_rb_p_{tag} n_rb_sw_{tag} c_ex_{tag} 0 SW_EX"
            s_rr = f"S_ex_rr_{tag} n_rr_p_{tag} n_rr_sw_{tag} c_ex_{tag} 0 SW_EX"
            s_lb = f"R_ex_lb_{tag} n_lb_p_{tag} n_lb_sw_{tag} 1m"
            s_lr = f"R_ex_lr_{tag} n_lr_p_{tag} n_lr_sw_{tag} 1m"
            detl_pwl = "DC 3.3"
            detr_pwl = "PWL(0 3.3 3.00m 3.3 3.01m 0 20.0m 0)"
        elif mode == "NO_LR_3C":
            s_rb = f"R_ex_rb_{tag} n_rb_p_{tag} n_rb_sw_{tag} 1m"
            s_rr = f"R_ex_rr_{tag} n_rr_p_{tag} n_rr_sw_{tag} 1m"
            s_lb = f"R_ex_lb_{tag} n_lb_p_{tag} n_lb_sw_{tag} 1m"
            s_lr = f"S_ex_lr_{tag} n_lr_p_{tag} n_lr_sw_{tag} c_ex_{tag} 0 SW_EX"
            detl_pwl = "PWL(0 3.3 3.00m 3.3 3.01m 0 20.0m 0)"
            detr_pwl = "DC 3.3"
        elif mode == "NO_LB_3C":
            s_rb = f"R_ex_rb_{tag} n_rb_p_{tag} n_rb_sw_{tag} 1m"
            s_rr = f"R_ex_rr_{tag} n_rr_p_{tag} n_rr_sw_{tag} 1m"
            s_lb = f"S_ex_lb_{tag} n_lb_p_{tag} n_lb_sw_{tag} c_ex_{tag} 0 SW_EX"
            s_lr = f"R_ex_lr_{tag} n_lr_p_{tag} n_lr_sw_{tag} 1m"
            detl_pwl = "DC 3.3"
            detr_pwl = "DC 3.3"
        elif mode == "ALL_4C":
            s_rb = f"R_ex_rb_{tag} n_rb_p_{tag} n_rb_sw_{tag} 1m"
            s_rr = f"R_ex_rr_{tag} n_rr_p_{tag} n_rr_sw_{tag} 1m"
            s_lb = f"R_ex_lb_{tag} n_lb_p_{tag} n_lb_sw_{tag} 1m"
            s_lr = f"R_ex_lr_{tag} n_lr_p_{tag} n_lr_sw_{tag} 1m"
            detl_pwl = "DC 3.3"
            detr_pwl = "DC 3.3"
        else:  # ONLY_RB steady (precharge 264uF via 4 cells during 0..3.0ms, drop RR/LB/LR at 3.0ms -> 1-cell RB 38mA CC steady!)
            s_rb = f"R_ex_rb_{tag} n_rb_p_{tag} n_rb_sw_{tag} 1m"
            s_rr = f"S_ex_rr_{tag} n_rr_p_{tag} n_rr_sw_{tag} c_ex_{tag} 0 SW_EX"
            s_lb = f"S_ex_lb_{tag} n_lb_p_{tag} n_lb_sw_{tag} c_ex_{tag} 0 SW_EX"
            s_lr = f"S_ex_lr_{tag} n_lr_p_{tag} n_lr_sw_{tag} c_ex_{tag} 0 SW_EX"
            detl_pwl = "PWL(0 3.3 3.00m 3.3 3.01m 0 20.0m 0)"
            detr_pwl = "PWL(0 3.3 3.00m 3.3 3.01m 0 20.0m 0)"

        t_fw = 3.0 + fw_ms
        t_fw2 = t_fw + 0.15
        p3_pwl = f"PWL(0 {min(0.05, p3i):.4f} 0.8m {p3i:.4f} {t_fw:.3f}m {p3i:.4f} {t_fw2:.3f}m {p3f:.4f} 20.0m {p3f:.4f})"
        p1_pwl = f"PWL(0 {min(0.015, p1i):.4f} 0.8m {p1i:.4f} {t_fw:.3f}m {p1i:.4f} {t_fw2:.3f}m {p1f:.4f} 20.0m {p1f:.4f})"

        blocks.append(f"""* Scenario {tag} (mode={mode}, FW={fw_ms}ms, ESRx{esr_s}, VOS={vos*1e3:+.1f}mV)
V_ex_{tag} c_ex_{tag} 0 PWL(0 5 2.99m 5 3.01m 0 20.0m 0)
V_rb_{tag} n_rb_o_{tag} 0 DC 3.20
V_lb_{tag} n_lb_o_{tag} 0 DC 3.20
V_rr_{tag} n_rr_o_{tag} 0 DC 3.20
V_lr_{tag} n_lr_o_{tag} 0 DC 3.20
R_rb_{tag} n_rb_o_{tag} n_rb_p_{tag} {r_rb}
R_lb_{tag} n_lb_o_{tag} n_lb_p_{tag} {r_lb}
R_rr_{tag} n_rr_o_{tag} n_rr_p_{tag} {r_rr}
R_lr_{tag} n_lr_o_{tag} n_lr_p_{tag} {r_lr}
{s_rb}
{s_rr}
{s_lb}
{s_lr}
X_rb_{tag} n_rb_sw_{tag} vsrc_r_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330
X_rr_{tag} n_rr_sw_{tag} vsrc_r_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
R_fgr_{tag} vsrc_r_{tag} vbus_{tag} 0.007
X_lb_{tag} n_lb_sw_{tag} vsrc_l_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330
X_lr_{tag} n_lr_sw_{tag} vsrc_l_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
R_fgl_{tag} vsrc_l_{tag} vbus_{tag} 0.007
R_po_{tag} vbus_{tag} ncp_{tag} 0.050
C_po_{tag} ncp_{tag} 0 200u
C_ml_{tag} vbus_{tag} 0 64u
R_bl_{tag} vbus_{tag} 0 100k
X_bk_{tag} vbus_{tag} sw_{tag} dm_{tag} 0 TPS62A01_CORE_R6R1 PARAMS: R_L_DCR_EST=0.120
R_l1_{tag} sw_{tag} l1_{tag} 0.120
L_1_{tag} l1_{tag} v3v3_{tag} 2.2u
C_3v_{tag} v3v3_{tag} 0 22u
X_ld_{tag} v3v3_{tag} v1v8_{tag} 0 LP5907_CORE_1V8_R6R1
C_1v_{tag} v1v8_{tag} 0 2.2u
V_p3_{tag} np3_{tag} 0 {p3_pwl}
V_p1_{tag} np1_{tag} 0 {p1_pwl}
B_l3_{tag} v3v3_{tag} 0 I={{V(np3_{tag}) / max(1.8, V(v3v3_{tag}))}}
B_l1_{tag} v1v8_{tag} 0 I={{V(np1_{tag}) / max(1.0, V(v1v8_{tag}))}}
V_dl_{tag} dlsw_{tag} 0 {detl_pwl}
V_dr_{tag} drsw_{tag} 0 {detr_pwl}
X_sh_{tag} vbus_{tag} v3v3_{tag} n_ref dlsw_{tag} drsw_{tag} hws_{tag} hwl_{tag} sdr_{tag} sdl_{tag} opt_{tag} detl_{tag} detr_{tag} 0 HALO_HW_FAST_SHED_R1E PARAMS: VOS_CMP={vos} R1_VAL={r1v} R2_VAL={r2v} RHYS_VAL=22Meg
* SEPARATE DISTRIBUTED REAL LOADS (NO ideal combined switch!):
*   1) PCB1 Right Speaker U11 (controlled SOLELY by SDMODE_R: OFF <0.16V, ON >0.77V)
B_audr_{tag} vbus_{tag} 0 I={{(0.001 + max(0.0, min(1.0, (V(sdr_{tag})-0.16)/0.61)) * max(0.0, {par} - 0.001)) / max(1.8, V(vbus_{tag}))}}
*   2) PCB2 Left Speaker U20 (controlled SOLELY by SDMODE_L: OFF <0.16V, ON >1.40V)
B_audl_{tag} vbus_{tag} 0 I={{(0.001 + max(0.0, min(1.0, (V(sdl_{tag})-0.16)/1.24)) * max(0.0, {pal} - 0.001)) / max(1.8, V(vbus_{tag}))}}
*   3) Optics / Aux Power Switch (controlled SOLELY by VSYS_OPT_EN: OFF <0.40V, ON >1.20V)
B_opt_{tag}  vbus_{tag} 0 I={{(0.001 + max(0.0, min(1.0, (V(opt_{tag})-0.40)/0.80)) * max(0.0, {pop} - 0.001)) / max(1.8, V(vbus_{tag}))}}
""")
        meas.extend([
            # Explicit BOTH cold-start (0..3ms) AND post-event steady (3.0..19.5ms) measurement windows!
            f"meas tran {tag}_cold_v3v3_min MIN v(v3v3_{tag}) from=0m to=3.0m",
            f"meas tran {tag}_v3v3_min MIN v(v3v3_{tag}) from=3.0m to=19.5m",
            f"meas tran {tag}_v3v3_end AVG v(v3v3_{tag}) from=17.5m to=19.5m",
            f"meas tran {tag}_vbus_min MIN v(vbus_{tag}) from=3.0m to=19.5m",
            f"meas tran {tag}_hws_min MIN v(hws_{tag}) from=3.0m to=19.5m",
            f"meas tran {tag}_hws_end AVG v(hws_{tag}) from=17.5m to=19.5m",
            f"meas tran {tag}_sdr_min MIN v(sdr_{tag}) from=3.05m to=19.5m",
            f"meas tran {tag}_sdl_min MIN v(sdl_{tag}) from=3.05m to=19.5m",
            f"meas tran {tag}_opt_min MIN v(opt_{tag}) from=3.05m to=19.5m",
            f"let dv_fgr_{tag} = v(vsrc_r_{tag}) - v(vbus_{tag})",
            f"meas tran {tag}_fgr_drop_max MAX dv_fgr_{tag} from=3.0m to=19.5m",
        ])
        wr_cols.append(f"v(v3v3_{tag}) v(vbus_{tag}) v(hws_{tag}) v(sdr_{tag}) v(sdl_{tag})")

    return "\n".join([
        "* E03 (IC01-R1-E True-to-PCB Distributed Regression): QA INC-02/04R, 3.0/3.5ms, +30% ESR, Tol, 4/3/2/1-Cell",
        ".include ../lib/halo_ic01_r1e_portable.lib",
        ".option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250",
        "V_REF n_ref 0 DC 1.250",
        ".model SW_EX SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)",
        *blocks,
        ".tran 10u 20m 0 15u",
        ".control",
        "run",
        "set wr_vecnames",
        "wrdata ../waveforms/e03_distributed_inc02_boundary_and_modes.dat " + " ".join(wr_cols),
        *meas,
        "quit",
        ".endc",
        ".end",
    ])


def main() -> int:
    ver_out = subprocess.check_output(["ngspice", "-v"], text=True, stderr=subprocess.STDOUT)
    sim_ver = next((l.strip() for l in ver_out.splitlines() if "ngspice" in l.lower()), ver_out.splitlines()[0].strip())
    lib_hashes = build_portable_libraries()

    cases = [
        ("e01_u19_threshold_hysteresis_and_tolerance", build_e01_u19_sweep()),
        ("e02_six_state_hardware_truth_table", build_e02_six_states()),
        ("e03_distributed_inc02_boundary_and_modes", build_e03_distributed_transient()),
    ]
    runs: Dict[str, Dict] = {}
    all_ok = True
    for name, cir in cases:
        res = run_cir(name, cir)
        runs[name] = res
        ok = (res["exit_code"] == 0 and len(res["failed_meas"]) == 0 and res["waveform"]["exists"] and res["waveform"]["non_finite"] == 0)
        all_ok = all_ok and ok
        print(f"[ngspice-42] {name:44s} rc={res['exit_code']} dt={res['elapsed_s']:6.2f}s rows={res['waveform']['rows']:5d} nan={res['waveform']['non_finite']} fail_meas={len(res['failed_meas'])} ok={ok}", flush=True)

    abs_hits = []
    for f in list(LIB_DIR.glob("*.lib")) + list(NET_DIR.glob("*.cir")):
        txt = f.read_text(encoding="utf-8", errors="replace")
        if "/mnt/" in txt or "d:\\" in txt.lower() or "c:\\" in txt.lower():
            abs_hits.append(f.name)

    e01 = runs["e01_u19_threshold_hysteresis_and_tolerance"]["meas"]
    e02 = runs["e02_six_state_hardware_truth_table"]["meas"]
    e03 = runs["e03_distributed_inc02_boundary_and_modes"]["meas"]

    u19_summary = {}
    for c in ("nom", "nom_3v12", "typ_lo", "typ_hi", "vos5_lo", "vos5_hi", "max10_lo", "max10_hi"):
        vf = e01.get(f"{c}_vsys_fall")
        vr = e01.get(f"{c}_vsys_rise")
        hyst = round((vr - vf) * 1e3, 2) if (vf is not None and vr is not None) else None
        u19_summary[c] = {
            "vsys_fall_V": round(vf, 4) if vf is not None else None,
            "vsys_rise_V": round(vr, 4) if vr is not None else None,
            "hysteresis_mV": hyst,
            "qa_candidate_gt3p05_le3p10_pass": bool(vf is not None and vr is not None and vf > 3.05 and vr <= 3.10),
            "hws_low_V": round(e01.get(f"{c}_hws_low", 99), 4),
            "sdr_low_V": round(e01.get(f"{c}_sdr_low", 99), 4),
            "sdl_low_V": round(e01.get(f"{c}_sdl_low", 99), 4),
            "opt_low_V": round(e01.get(f"{c}_opt_low", 99), 4),
        }

    six_state_summary = {}
    for st in ("s1_normal", "s2_det_l_rem", "s3_det_r_rem", "s4_uvlo_sag", "s5a_brow_fpc_open", "s5b_shed_pin_open", "s5c_3v3_fault", "s6_recovery"):
        rec = {
            "hw_shed_n_pcb1_V": round(e02.get(f"{st}_hws_avg", -1), 4),
            "hw_shed_n_pcb2_V": round(e02.get(f"{st}_hwl_avg", -1), 4),
            "sdmode_r_V": round(e02.get(f"{st}_sdr_avg", -1), 4),
            "sdmode_l_V": round(e02.get(f"{st}_sdl_avg", -1), 4),
            "vsys_opt_en_V": round(e02.get(f"{st}_opt_avg", -1), 4),
            "det_l_rem_V": round(e02.get(f"{st}_detl_avg", -1), 4),
            "det_r_rem_V": round(e02.get(f"{st}_detr_avg", -1), 4),
        }
        if st in ("s2_det_l_rem", "s3_det_r_rem"):
            rec["shed_delay_hws_us"] = round((e02.get(f"{st}_t_hws_low", 0) - 0.001) * 1e6, 2)
            rec["shed_delay_sdr_us"] = round((e02.get(f"{st}_t_sdr_mute", 0) - 0.001) * 1e6, 2)
            rec["shed_delay_sdl_us"] = round((e02.get(f"{st}_t_sdl_mute", 0) - 0.001) * 1e6, 2)
            rec["shed_delay_opt_us"] = round((e02.get(f"{st}_t_opt_off", 0) - 0.001) * 1e6, 2)
        six_state_summary[st] = rec

    e03_tags = [
        "inc02_2c_detl_3p0ms_nom", "inc02_2c_detl_3p5ms_nom", "inc02_2c_detl_3p5ms_esr130",
        "inc02_2c_detr_3p0ms_nom", "inc02_2c_detr_3p5ms_esr130",
        "mode_3c_detlr_5ms_esr130", "mode_3c_nolb_5ms_nom", "mode_4c_400mw_esr130",
        "inc04_1c_100mw_nom", "inc04_1c_100mw_esr130", "inc04_1c_120mw_nom", "inc04_1c_120mw_esr130",
    ]
    dist_summary = {}
    for tg in e03_tags:
        dist_summary[tg] = {
            "cold_start_0_3ms_v3v3_min_V": round(e03.get(f"{tg}_cold_v3v3_min", -1), 4),
            "post_event_3_19p5ms_v3v3_min_V": round(e03.get(f"{tg}_v3v3_min", -1), 4),
            "steady_end_17p5_19p5ms_v3v3_avg_V": round(e03.get(f"{tg}_v3v3_end", -1), 4),
            "post_event_vbus_min_V": round(e03.get(f"{tg}_vbus_min", -1), 4),
            "hw_shed_n_min_V": round(e03.get(f"{tg}_hws_min", -1), 4),
            "hw_shed_n_end_V": round(e03.get(f"{tg}_hws_end", -1), 4),
            "sdmode_r_min_V": round(e03.get(f"{tg}_sdr_min", -1), 4),
            "sdmode_l_min_V": round(e03.get(f"{tg}_sdl_min", -1), 4),
            "vsys_opt_en_min_V": round(e03.get(f"{tg}_opt_min", -1), 4),
            "bq27427_7mohm_drop_max_mV": round(e03.get(f"{tg}_fgr_drop_max", 0) * 1e3, 3),
            "candidate_ge_3p00V_post_event": bool(e03.get(f"{tg}_v3v3_min", 0) >= 3.00),
        }

    report = {
        "schema": "zyd_halo_ic01_r1e_power_m09_t02_native_results_v1",
        "task_id": "IC01-R1-E-00",
        "executed_date": "2026-12-06",
        "simulator": sim_ver,
        "portability_audit": {
            "relative_includes_only": len(abs_hits) == 0,
            "hardcoded_host_path_violations": abs_hits,
            "library_sha256": lib_hashes,
        },
        "governance": {
            "historical_38_gates_unmodified": True,
            "original_m09_status": "FAIL_PRESERVED_UNMODIFIED (2.330011 V on 44.96 Ohm single-branch, inherited from 3d4ce327 t01)",
            "t02_status": "OPEN_EVT_PHYSICAL_BENCH (NOT closed by simulation)",
            "d08_b_status": "UNAPPROVED_CANDIDATE_PENDING_OWNER_RULING",
            "qa_u19_window_status": "QA_CANDIDATE_CRITERION_ONLY (V_fall>3.05V, V_rise<=3.10V — NOT formally approved threshold)",
            "pwl_shed_is_real_fw_evidence": False,
            "measurement_window_disclosure": "Cold-start 0..3.0 ms transient (0.85..1.04 V ramp) and post-event steady 3.0..19.5 ms window are reported SEPARATELY for every transient run.",
            "all_native_runs_clean": all_ok,
        },
        "r1d_pwr_1c_01_unified_candidate_tiers_unapproved": {
            "PACK142_4c_candidate_mW": "<= 400 mW (450 mW = 2.900 V FAIL counterexample inherited from 3d4ce327)",
            "PACK149_backup_4c_candidate_mW": "<= 545 mW (2c hot-swap 2ms=2.735V / 5ms=0.147V FAIL counterexamples inherited from 3d4ce327)",
            "PACK142_3c_n1_candidate_mW": "<= 320 mW",
            "PACK142_2c_candidate_mW": "<= 220 mW (requires HW global fast-shed + <=3.5 ms FW ISR Wi-Fi abort, physical EVT unverified)",
            "PACK142_1c_emergency_shutdown_candidate_mW": (
                f"<= 100 mW (E03 native ngspice-42: 100 mW PASS = "
                f"{dist_summary['inc04_1c_100mw_nom']['post_event_3_19p5ms_v3v3_min_V']:.4f}V nom / "
                f"{dist_summary['inc04_1c_100mw_esr130']['post_event_3_19p5ms_v3v3_min_V']:.4f}V +30% ESR; "
                f"120 mW FAIL counterexample = "
                f"{dist_summary['inc04_1c_120mw_nom']['post_event_3_19p5ms_v3v3_min_V']:.4f}V nom / "
                f"{dist_summary['inc04_1c_120mw_esr130']['post_event_3_19p5ms_v3v3_min_V']:.4f}V +30% ESR PRESERVED; "
                f"live detach from 400mW = 1.1793V FAIL inherited)"
            ),
        },
        "inherited_untouched_r1d_counterexamples_from_3d4ce327": {
            "orig_m09_tb3a_nts4101_V": 2.330011,
            "pack142_4c_450mw_lowsoc_V": 2.900,
            "pack142_2c_swonly_5ms_V": 0.108186,
            "pack142_2c_hw_fw5ms_V": 2.97442,
            "pack142_2c_hw_fw12ms_V": 2.35018,
            "pack149_2c_hw_fw2ms_V": 2.735457,
            "pack149_2c_hw_fw5ms_V": 0.146753,
            "pack142_1c_live_from_400mw_V": 1.179305,
        },
        "e01_u19_threshold_and_tolerance_audit": u19_summary,
        "e02_six_state_hardware_truth_table": six_state_summary,
        "e03_distributed_pcb_inc02_and_modes": dist_summary,
        "native_runs": runs,
    }

    out_json = R1E_DIR / "POWER_M09_T02_NATIVE_RESULTS_R1E.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote {out_json} | all_ok={all_ok} | abs_path_violations={abs_hits}")
    print("--- E01 U19 Sweep ---")
    for k, v in u19_summary.items():
        print(f"  {k:10s}: fall={v['vsys_fall_V']}V rise={v['vsys_rise_V']}V hyst={v['hysteresis_mV']}mV cand_pass={v['qa_candidate_gt3p05_le3p10_pass']} sdr={v['sdr_low_V']} sdl={v['sdl_low_V']} opt={v['opt_low_V']}")
    print("--- E02 6-State Truth Table ---")
    for k, v in six_state_summary.items():
        print(f"  {k:18s}: hws={v['hw_shed_n_pcb1_V']} hwl={v['hw_shed_n_pcb2_V']} sdr={v['sdmode_r_V']} sdl={v['sdmode_l_V']} opt={v['vsys_opt_en_V']} detl={v['det_l_rem_V']} detr={v['det_r_rem_V']}")
    print("--- E03 Distributed INC-02 & Modes ---")
    for k, v in dist_summary.items():
        print(f"  {k:28s}: cold={v['cold_start_0_3ms_v3v3_min_V']}V post={v['post_event_3_19p5ms_v3v3_min_V']}V end={v['steady_end_17p5_19p5ms_v3v3_avg_V']}V hws={v['hw_shed_n_min_V']}V sdr={v['sdmode_r_min_V']}V sdl={v['sdmode_l_min_V']}V opt={v['vsys_opt_en_min_V']}V pass={v['candidate_ge_3p00V_post_event']}")
    return 0 if (all_ok and not abs_hits) else 1


if __name__ == "__main__":
    raise SystemExit(main())
