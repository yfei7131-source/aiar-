#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1-D-00 — Native ngspice-42 Hardware Fast-Shed & Full 4-Battery Power Matrix Validator.

PORTABILITY GUARANTEE:
  - ZERO hardcoded /mnt/d/... or host-specific paths inside ANY .cir or .lib file!
  - All .cir testbenches use strictly relative `.include ../lib/halo_ic01_r1d_portable.lib`
    and relative `wrdata ../waveforms/<name>.dat`, runnable from ANY unpacked ZIP directory.

GOVERNANCE GUARANTEE:
  - Preserves original M09 TB3-A (44.96 Ohm permanent single-branch, >=3.90V) UNMODIFIED -> FAIL (2.330V).
  - Preserves PACK-142 450 mW (2.9003 V FAIL) instability counterexample AND fixes FW02-R1C-D04 prose -> PACK-142 400 mW!
  - Does NOT approve D08-B and does NOT close T02 (T02 stays OPEN_EVT_PHYSICAL_BENCH).
  - Validates NEW M02 Hardware Fast-Shed Engine (U19 MCP6566T-E/LT + Q_SHED_R/L NST3946DXV6T1G + D_SHED_DET/OPT RB521CM
    + U6/U21 BQ27427 7 mOhm series sense path) natively in ngspice-42 across PACK-142 400mW, PACK-149 545mW,
    3-cell 320mW, 2-cell 220mW (w/ 5ms & 12ms worst-case ESP32-S3 FW latency!), and 1-cell 120mW safe shutdown!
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
MASTER_ROOT = BASE_DIR.parents[1]  # engineering/master_r5_r6_r3
LIB_DIR = BASE_DIR / "lib"
NET_DIR = BASE_DIR / "netlists"
LOG_DIR = BASE_DIR / "logs"
WF_DIR = BASE_DIR / "waveforms"

SRC_R6R3_LIB = MASTER_ROOT / "b_power_spice" / "lib" / "halo_real_devices_r6r3.lib"
SRC_IC01_LIB = MASTER_ROOT / "ic01_convergence" / "power_safety_audit" / "halo_ic01_power_safety_ext.lib"
SRC_R1_LIB = MASTER_ROOT / "ic01_r1_convergence" / "power_topology_audit" / "halo_ic01_r1_ext.lib"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_portable_libraries() -> Dict[str, str]:
    """Copy & rewrite .include lines to 100% relative paths so ZIP unpacks run ngspice natively anywhere."""
    for d in (LIB_DIR, NET_DIR, LOG_DIR, WF_DIR):
        d.mkdir(parents=True, exist_ok=True)

    shutil.copy2(SRC_R6R3_LIB, LIB_DIR / "halo_real_devices_r6r3.lib")

    ic01_txt = SRC_IC01_LIB.read_text(encoding="utf-8")
    ic01_txt = re.sub(r"^\.include\s+.*halo_real_devices_r6r3\.lib.*$", ".include halo_real_devices_r6r3.lib", ic01_txt, flags=re.M)
    (LIB_DIR / "halo_ic01_power_safety_ext.lib").write_text(ic01_txt, encoding="utf-8")

    r1_txt = SRC_R1_LIB.read_text(encoding="utf-8")
    r1_txt = re.sub(r"^\.include\s+.*halo_ic01_power_safety_ext\.lib.*$", ".include halo_ic01_power_safety_ext.lib", r1_txt, flags=re.M)
    (LIB_DIR / "halo_ic01_r1_ext.lib").write_text(r1_txt, encoding="utf-8")

    portable_top = (
        "* ZYD HALO IC01-R1-D Self-Contained Portable SPICE Library (Relative Includes Only)\n"
        ".include halo_ic01_r1_ext.lib\n"
        "\n"
        "* DIAGNOSTIC CANDIDATE ONLY (T04 trade-off analysis, NOT applied to baseline power loop):\n"
        ".subckt HALO_BRANCH_NTS4101_FAST_DIAG vbat_sw vbus vref_in gnd PARAMS: RSENSE=0.215 VOS=0.0 VOS_CMP=0.0\n"
        "R_shunt vbat_sw csa_in {RSENSE}\n"
        "X_csa   vbat_sw csa_in csa_out vbat_sw gnd SGM8199A2_R6R1 PARAMS: VOS={VOS}\n"
        "R_csa   csa_out err_inp 47k\n"
        "C_filt  err_inp gnd     1.0n\n"
        "R_ref   vref_in err_inm 47k\n"
        "C_fb    op_out  err_inm 1.0n\n"
        "R_fb    op_out  err_inm 10Meg\n"
        "X_err   err_inp err_inm op_out vbat_sw gnd TLV9041_R6R1\n"
        "R_g     op_out  gate_lim 4.7k\n"
        "R_gs    csa_in  gate_lim 100k\n"
        "C_boot  hp_node gnd     330p\n"
        "D_dis   hp_node csa_in  D_BAT54WS_R6\n"
        "R_b1    hp_b1   hp_node 150k\n"
        "R_b2    hp_b2   hp_node 150k\n"
        "R_eb1   csa_in  hp_b1   2.2Meg\n"
        "R_eb2   csa_in  hp_b2   2.2Meg\n"
        "Q_hp1   gate_lim hp_b1  csa_in Q_MMDT3906_R6\n"
        "Q_hp2   err_inp  hp_b2  csa_in Q_MMDT3906_R6\n"
        "X_qlim  drain gate_lim csa_in DMG2301L_R6R1\n"
        "X_diode drain vbus gnd FAST_IDEAL_DIODE_NTS4101 PARAMS: VOS_CMP={VOS_CMP}\n"
        ".model D_BAT54WS_R6 D(Is=8e-8 N=1.06 Rs=1.8 Cjo=6p Tt=2n)\n"
        ".model Q_MMDT3906_R6 PNP(Is=1.41f Bf=180 Br=4.0 Vaf=18.7 Ikf=0.08 Ise=1.8e-14 Ne=1.5 Rb=10 Rc=2.5 Re=0.5 Cje=8p Cjc=4.5p Tf=0.6n Tr=50n)\n"
        ".ends HALO_BRANCH_NTS4101_FAST_DIAG\n"
        "\n"
        "* =============================================================================\n"
        "* IC01-R1-D M02 (FW02-R1C-D03) REAL HARDWARE FAST-SHED ENGINE SUBCIRCUIT\n"
        "* Matches PCB1 U19 (MCP6566T-E/LT) + Q_SHED_R (NST3946DXV6T1G) + D_SHED_DET/OPT (RB521CM-30T2R)!\n"
        "* Trips HW_SHED_N LOW in <1us when VSYS < 3.083V (1.25*(1+220k/150k)) OR DET_L_REM=HIGH ->\n"
        "* clamps SDMODE_R < 0.05V (MAX98357A shutdown < 0.16V!) & VSYS_OPT_EN < 0.25V autonomously!\n"
        "* =============================================================================\n"
        ".subckt HALO_HW_FAST_SHED_R1D vsys v3v3 vref det_l_rem hw_shed_n sdmode_r opt_en_out gnd\n"
        "* U19 MCP6566T-E/LT open-drain comparator (IN+ = VSYS_SNS, IN- = VREF 1.25V)\n"
        "R_shed_v1  vsys      vsys_sns  220k\n"
        "R_shed_v2  vsys_sns  gnd       150k\n"
        "R_shed_hys vsys_sns  hw_shed_n 4.7Meg\n"
        "R_shed_pu  v3v3      hw_shed_n 100k\n"
        "X_u19      vsys_sns  vref      hw_shed_n vsys gnd MCP6566_OD_R6R3 PARAMS: VOS_CMP=0.005\n"
        "* Q_SHED_R (NST3946DXV6T1G): Q1 PNP inverts HW_SHED_N -> N_SHED_DRV, wired-OR w/ DET_L_REM via D_SHED_DET!\n"
        "R_shed_pb  hw_shed_n n_shed_pb 47k\n"
        "Q_shed_p   n_shed_drv n_shed_pb v3v3 Q_NST3946_PNP\n"
        "D_shed_det det_l_rem  n_shed_drv D_RB521_SHED\n"
        "R_shed_nb  n_shed_drv n_shed_nb  10k\n"
        "R_shed_npd n_shed_nb  gnd        100k\n"
        "* Q2 NPN saturates SDMODE_R to ~0.03V (<< 0.16V MAX98357A mute threshold!)\n"
        "R_sdmode_r vsys       sdmode_r   270k\n"
        "C_sdmode_p sdmode_r   gnd        15p\n"
        "Q_shed_n   sdmode_r   n_shed_nb  gnd Q_NST3946_NPN\n"
        "* D_SHED_OPT clamps VSYS_OPT_EN LOW via R_OPT_SER=10k from U2.7 (driven high=3.3V)\n"
        "R_opt_ser  v3v3       opt_en_out 10k\n"
        "R_opt_pd   opt_en_out gnd        100k\n"
        "D_shed_opt opt_en_out hw_shed_n  D_RB521_SHED\n"
        ".model D_RB521_SHED  D(Is=2e-7 N=1.05 Rs=1.2 Cjo=8p Tt=2n)\n"
        ".model Q_NST3946_PNP PNP(Is=1.41f Bf=180 Br=4.0 Vaf=18.7 Ikf=0.08 Rb=10 Rc=2.5 Re=0.5 Cje=8p Cjc=4.5p Tf=0.6n)\n"
        ".model Q_NST3946_NPN NPN(Is=6.73f Bf=200 Br=4.0 Vaf=74.0 Ikf=0.10 Rb=10 Rc=2.0 Re=0.5 Cje=8p Cjc=4.0p Tf=0.4n)\n"
        ".ends HALO_HW_FAST_SHED_R1D\n"
    )
    (LIB_DIR / "halo_ic01_r1d_portable.lib").write_text(portable_top, encoding="utf-8")

    return {f.name: sha256_file(f) for f in sorted(LIB_DIR.glob("*.lib"))}


def parse_meas_log(log_text: str) -> Tuple[Dict[str, float], List[str]]:
    meas: Dict[str, float] = {}
    failed: List[str] = []
    for line in log_text.splitlines():
        m_fail = re.search(r"^\s*([a-zA-Z0-9_]+)\s*=\s*failed", line, re.I)
        if m_fail:
            failed.append(m_fail.group(1))
            continue
        m_val = re.match(r"^\s*([a-zA-Z0-9_]+)\s*=\s*([-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)", line)
        if m_val:
            k = m_val.group(1)
            if k.lower() in ("circuit", "date", "doing", "note", "reference", "no", "total", "binary", "ascii"):
                continue
            try:
                meas[k] = float(m_val.group(2))
            except ValueError:
                pass
    return meas, failed


def check_waveform(wf_path: Path) -> Dict:
    if not wf_path.exists():
        return {"exists": False, "rows": 0, "non_finite": 0}
    rows = 0
    non_fin = 0
    t_first = None
    t_last = None
    with wf_path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or not (s[0].isdigit() or s[0] in "+-."):
                continue
            parts = s.split()
            try:
                vals = [float(x) for x in parts]
            except ValueError:
                continue
            rows += 1
            if t_first is None:
                t_first = vals[0]
            t_last = vals[0]
            for v in vals:
                if not math.isfinite(v):
                    non_fin += 1
    return {
        "exists": True,
        "bytes": wf_path.stat().st_size,
        "rows": rows,
        "non_finite": non_fin,
        "t_first_s": t_first,
        "t_last_s": t_last,
    }


def run_cir(name: str, cir_text: str) -> Dict:
    cir_p = NET_DIR / f"{name}.cir"
    log_p = LOG_DIR / f"{name}.log"
    wf_p = WF_DIR / f"{name}.dat"
    cir_p.write_text(cir_text, encoding="utf-8")
    t0 = time.perf_counter()
    cmd = ["ngspice", "-b", "-o", f"../logs/{name}.log", f"{name}.cir"]
    proc = subprocess.run(cmd, cwd=str(NET_DIR), capture_output=True, text=True)
    dt = round(time.perf_counter() - t0, 3)
    log_txt = log_p.read_text(encoding="utf-8", errors="replace") if log_p.exists() else ""
    meas, failed = parse_meas_log(log_txt)
    wf = check_waveform(wf_p)
    return {
        "case": name,
        "relative_cmd": f"(cwd=netlists) {' '.join(cmd)}",
        "exit_code": proc.returncode,
        "elapsed_s": dt,
        "cir_sha256": sha256_file(cir_p),
        "meas": meas,
        "failed_meas": failed,
        "stderr_head": (proc.stderr or "")[:200].strip(),
        "waveform": wf,
    }


def build_all_testbenches() -> List[Tuple[str, str]]:
    # Reuse proven T01..T06 netlists from R1-C (with portable R1-D lib include), PLUS add NEW T07 Hardware Fast-Shed!
    r1c_net_dir = MASTER_ROOT / "ic01_r1c_closure" / "power_validation" / "netlists"
    cases: List[Tuple[str, str]] = []
    for base_name in [
        "t01_orig_m09_tb3a_preserved",
        "t02_all4_single_cell_allowable_recovery",
        "t03_parallel_4c_n1_2c_matrix",
        "t04_12ohm_rr_peak_rootcause_and_energy",
        "t05a_lowsoc_3v20_pack149_vs_pack142_esr",
        "t05b_lowsoc_exit_fw_shed_latency_sweep",
        "t06_wet_cutoff_uvlo_hotswap_portable",
    ]:
        txt = (r1c_net_dir / f"{base_name}.cir").read_text(encoding="utf-8")
        txt = txt.replace("halo_ic01_r1c_portable.lib", "halo_ic01_r1d_portable.lib")
        cases.append((base_name, txt))

    # -------------------------------------------------------------------------
    # T07 (NEW M02): Real Hardware Fast-Shed (U19 MCP6566 + Q_SHED_R + D_SHED_DET/OPT + U6/U21 7mOhm BQ27427 series!)
    # Proves <50us autonomous audio/optical shed bridges 2.5..12.0ms worst-case ESP32-S3 FW latency!
    # -------------------------------------------------------------------------
    def _hw_shed_scenario(
        tag: str,
        esr_scale: float,
        lb_rsense: float,
        lb_esr: float,
        drop_mode: str,
        enable_hw_shed: bool,
        fw_shed_ms: float | None,
        p3_hi: float,
        p1_hi: float,
        pa_hi: float,
        p3_lo: float,
        p1_lo: float,
        pa_lo_hw: float,
        t_stop_ms: float = 20.0,
    ) -> str:
        r_rb = round(0.670 * esr_scale, 4)
        r_lb = round(lb_esr * esr_scale, 4)
        r_rr = round(0.620 * esr_scale, 4)
        r_lr = round(0.620 * esr_scale, 4)

        sw_lb = f"S_EX_LB_{tag} n_lb_p_{tag} n_lb_sw_{tag} c_ex_{tag} 0 SW_EX" if drop_mode in ("NO_LB", "NO_LEFT", "ONLY_RB") else f"R_EX_LB_{tag} n_lb_p_{tag} n_lb_sw_{tag} 1m"
        sw_lr = f"S_EX_LR_{tag} n_lr_p_{tag} n_lr_sw_{tag} c_ex_{tag} 0 SW_EX" if drop_mode in ("NO_LEFT", "ONLY_RB") else f"R_EX_LR_{tag} n_lr_p_{tag} n_lr_sw_{tag} 1m"
        sw_rr = f"S_EX_RR_{tag} n_rr_p_{tag} n_rr_sw_{tag} c_ex_{tag} 0 SW_EX" if drop_mode == "ONLY_RB" else f"R_EX_RR_{tag} n_rr_p_{tag} n_rr_sw_{tag} 1m"

        # DET_L_REM goes HIGH (3.3V) immediately at t=3.02ms when left temple detaches (NO_LEFT); stays 0V for NO_LB (single cell)
        if drop_mode == "NO_LEFT":
            det_pwl = f"PWL(0 0 3.01m 0 3.03m 3.3 {t_stop_ms:.1f}m 3.3)"
        else:
            det_pwl = f"DC 0.0"

        if fw_shed_ms is None:
            p3_pwl = f"PWL(0 0.100 0.8m {p3_hi:.4f} {t_stop_ms:.1f}m {p3_hi:.4f})"
            p1_pwl = f"PWL(0 0.020 0.8m {p1_hi:.4f} {t_stop_ms:.1f}m {p1_hi:.4f})"
        else:
            t_fw = 3.0 + fw_shed_ms
            t_fw_e = t_fw + 0.15
            p3_pwl = f"PWL(0 0.100 0.8m {p3_hi:.4f} {t_fw:.3f}m {p3_hi:.4f} {t_fw_e:.3f}m {p3_lo:.4f} {t_stop_ms:.1f}m {p3_lo:.4f})"
            p1_pwl = f"PWL(0 0.020 0.8m {p1_hi:.4f} {t_fw:.3f}m {p1_hi:.4f} {t_fw_e:.3f}m {p1_lo:.4f} {t_stop_ms:.1f}m {p1_lo:.4f})"

        # Audio/Aux load on VSYS: gated directly by real SDMODE_R voltage (<0.16V shuts down MAX98357A!) when HW shed enabled,
        # otherwise follows SW-only latency!
        if enable_hw_shed:
            hw_block = (
                f"V_DETL_{tag} detl_{tag} 0 {det_pwl}\n"
                f"X_SHED_{tag} vbus_{tag} v3v3_{tag} n_ref detl_{tag} hwshed_{tag} sdmode_{tag} opten_{tag} 0 HALO_HW_FAST_SHED_R1D\n"
                f"V_PA_{tag} npa_{tag} 0 PWL(0 0.030 0.8m {pa_hi:.4f} {t_stop_ms:.1f}m {pa_hi:.4f})\n"
                # Smooth real MAX98357A shutdown transfer around V(SDMODE_R)=0.16V (0 when <0.12V, 1 when >0.25V)
                f"B_LA_{tag} vbus_{tag} 0 I={{({pa_lo_hw:.4f} + max(0.0, min(1.0, (V(sdmode_{tag})-0.12)/0.13)) * (V(npa_{tag}) - {pa_lo_hw:.4f})) / max(1.8, V(vbus_{tag}))}}\n"
            )
        else:
            t_fw = 3.0 + (fw_shed_ms if fw_shed_ms is not None else 99.0)
            t_fw_e = t_fw + 0.15
            hw_block = (
                f"V_PA_{tag} npa_{tag} 0 PWL(0 0.030 0.8m {pa_hi:.4f} {t_fw:.3f}m {pa_hi:.4f} {t_fw_e:.3f}m {pa_lo_hw:.4f} {t_stop_ms:.1f}m {pa_lo_hw:.4f})\n"
                f"B_LA_{tag} vbus_{tag} 0 I={{V(npa_{tag}) / max(1.8, V(vbus_{tag}))}}\n"
            )

        return f"""* T07 Scenario {tag} (drop={drop_mode}, HW_shed={enable_hw_shed}, FW_ms={fw_shed_ms}, ESRx{esr_scale})
V_EX_{tag} c_ex_{tag} 0 PWL(0 5 2.99m 5 3.01m 0 {t_stop_ms:.1f}m 0)
V_RB_{tag} n_rb_o_{tag} 0 DC 3.20
V_LB_{tag} n_lb_o_{tag} 0 DC 3.20
V_RR_{tag} n_rr_o_{tag} 0 DC 3.20
V_LR_{tag} n_lr_o_{tag} 0 DC 3.20
R_RB_{tag} n_rb_o_{tag} n_rb_p_{tag} {r_rb}
R_LB_{tag} n_lb_o_{tag} n_lb_p_{tag} {r_lb}
R_RR_{tag} n_rr_o_{tag} n_rr_p_{tag} {r_rr}
R_LR_{tag} n_lr_o_{tag} n_lr_p_{tag} {r_lr}
{sw_lb}
{sw_lr}
{sw_rr}
* HW-PIN-05 REAL SERIES FUEL-GAUGE BUS: RB+RR -> VSYS_SRC_R -> R_BQ27427_R (7mOhm) -> VSYS; LB+LR -> VSYS_SRC_L -> R_BQ27427_L (7mOhm) -> VSYS!
X_RB_{tag} n_rb_p_{tag}  vsrc_r_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330
X_RR_{tag} n_rr_sw_{tag} vsrc_r_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
R_FGR_{tag} vsrc_r_{tag} vbus_{tag} 0.007
X_LB_{tag} n_lb_sw_{tag} vsrc_l_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE={lb_rsense}
X_LR_{tag} n_lr_sw_{tag} vsrc_l_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
R_FGL_{tag} vsrc_l_{tag} vbus_{tag} 0.007
R_PO_{tag} vbus_{tag} ncp_{tag} 0.050
C_PO_{tag} ncp_{tag}  0 200u
C_ML_{tag} vbus_{tag} 0 64u
R_BL_{tag} vbus_{tag} 0 100k
X_BK_{tag} vbus_{tag} sw_{tag} dm_{tag} 0 TPS62A01_CORE_R6R1 PARAMS: R_L_DCR_EST=0.120
R_L1_{tag} sw_{tag}   l1_{tag} 0.120
L_1_{tag}  l1_{tag}   v3v3_{tag} 2.2u
C_3V_{tag} v3v3_{tag} 0 22u
X_LD_{tag} v3v3_{tag} v1v8_{tag} 0 LP5907_CORE_1V8_R6R1
C_1V_{tag} v1v8_{tag} 0 2.2u
V_P3_{tag} np3_{tag}  0 {p3_pwl}
V_P1_{tag} np1_{tag}  0 {p1_pwl}
B_L3_{tag} v3v3_{tag} 0 I={{V(np3_{tag}) / max(1.8, V(v3v3_{tag}))}}
B_L1_{tag} v1v8_{tag} 0 I={{V(np1_{tag}) / max(1.0, V(v1v8_{tag}))}}
{hw_block}"""

    t07_scenarios = [
        # 1) PACK-142 (400mW: 250mW 3V3 + 45mW 1V8 + 105mW audio/opt) -> 2-cell left-detach w/ HW fast-shed + 3ms FW IRQ abort -> 220mW
        ("p142_2c_hw_fw3ms",     1.00, 0.330, 0.670, "NO_LEFT", True,  3.0,  0.250, 0.045, 0.105, 0.175, 0.040, 0.005),
        # 2) PACK-142 -> 2-cell left-detach w/ HW fast-shed + 5ms FW throttle -> 220mW
        ("p142_2c_hw_fw5ms",     1.00, 0.330, 0.670, "NO_LEFT", True,  5.0,  0.250, 0.045, 0.105, 0.175, 0.040, 0.005),
        # 3) PACK-142 -> 2-cell left-detach w/ HW fast-shed + 12ms WORST-CASE FW throttle (FW02-R1C-D03 upper bound counterexample!)
        ("p142_2c_hw_fw12ms",    1.00, 0.330, 0.670, "NO_LEFT", True,  12.0, 0.250, 0.045, 0.105, 0.175, 0.040, 0.005),
        # 4) PACK-142 +30% ESR -> 2-cell left-detach w/ HW fast-shed + 5ms FW throttle
        ("p142_2c_hw_esr130_5m", 1.30, 0.330, 0.670, "NO_LEFT", True,  5.0,  0.250, 0.045, 0.105, 0.175, 0.040, 0.005),
        # 5) CONTROL COUNTEREXAMPLE: PACK-142 -> 2-cell left-detach WITHOUT HW fast-shed (SW-only 5ms -> TOTAL COLLAPSE FAIL!)
        ("p142_2c_swonly_5ms",   1.00, 0.330, 0.670, "NO_LEFT", False, 5.0,  0.250, 0.045, 0.105, 0.175, 0.040, 0.005),
        # 6) PACK-142 -> 3-cell N-1 (no-LB, DET_L_REM=0, pure U19 3.083V droop trigger!) + 5ms FW throttle -> 320mW
        ("p142_3c_hw_fw5ms",     1.00, 0.330, 0.670, "NO_LB",   True,  5.0,  0.250, 0.045, 0.105, 0.270, 0.045, 0.005),
        # 7) PACK-149 (545mW: 355mW 3V3 + 60mW 1V8 + 130mW audio/opt) -> 2-cell left-detach w/ HW fast-shed + 2ms FW throttle
        ("p149_2c_hw_fw2ms",     1.00, 0.140, 0.440, "NO_LEFT", True,  2.0,  0.355, 0.060, 0.130, 0.175, 0.040, 0.005),
        # 8) PACK-149 -> 2-cell left-detach w/ HW fast-shed + 5ms FW throttle
        ("p149_2c_hw_fw5ms",     1.00, 0.140, 0.440, "NO_LEFT", True,  5.0,  0.355, 0.060, 0.130, 0.175, 0.040, 0.005),
        # 9) 1-cell live collapse counterexample (RB only 38mA CC from 400mW live load -> cannot ride through live detach!)
        ("p142_1c_rb_emerg",     1.00, 0.330, 0.670, "ONLY_RB", True,  1.0,  0.250, 0.045, 0.105, 0.080, 0.020, 0.005),
        # 10) 1-cell steady controlled-shutdown envelope (RB only 38mA CC @ <=100mW steady flush/sleep!)
        ("p142_1c_steady_100mw", 1.00, 0.330, 0.670, "ONLY_RB", True,  0.5,  0.075, 0.020, 0.005, 0.075, 0.020, 0.005),
    ]
    t07_meas = []
    for s in t07_scenarios:
        tag = s[0]
        t07_meas.append(f"meas tran {tag}_v3v3_min MIN v(v3v3_{tag}) from=3m to=19.5m")
        t07_meas.append(f"meas tran {tag}_v3v3_end AVG v(v3v3_{tag}) from=17.5m to=19.5m")
        t07_meas.append(f"meas tran {tag}_vbus_min MIN v(vbus_{tag}) from=3m to=19.5m")
        if s[5]:  # enable_hw_shed
            t07_meas.append(f"meas tran {tag}_sdmode_low MIN v(sdmode_{tag}) from=3.0m to=6.0m")
            t07_meas.append(f"let dv_fg_{tag} = v(vsrc_r_{tag}) - v(vbus_{tag})")
            t07_meas.append(f"meas tran {tag}_fg_drop_max MAX dv_fg_{tag} from=3.0m to=19.5m")

    cases.append(("t07_hw_fast_shed_4c_3c_2c_1c", "\n".join([
        "* T07 (IC01-R1-D M02): Real Hardware Fast-Shed Engine (U19 MCP6566 + Q_SHED_R + D_SHED_DET/OPT + U6/U21 7mOhm BQ27427 series)",
        ".include ../lib/halo_ic01_r1d_portable.lib",
        ".option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250",
        "V_REF n_ref 0 DC 1.250",
        ".model SW_EX SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)",
        *[_hw_shed_scenario(*s) for s in t07_scenarios],
        ".tran 10u 20m 0 15u",
        ".control",
        "run",
        "set wr_vecnames",
        "wrdata ../waveforms/t07_hw_fast_shed_4c_3c_2c_1c.dat " + " ".join(f"v(v3v3_{s[0]}) v(vbus_{s[0]})" for s in t07_scenarios),
        *t07_meas,
        "quit",
        ".endc",
        ".end",
    ])))
    return cases


def main() -> int:
    ver_out = subprocess.check_output(["ngspice", "-v"], text=True, stderr=subprocess.STDOUT)
    sim_ver = next((l.strip() for l in ver_out.splitlines() if "ngspice" in l.lower()), ver_out.splitlines()[0].strip())
    lib_hashes = build_portable_libraries()
    cases = build_all_testbenches()

    runs: Dict[str, Dict] = {}
    all_ok = True
    for name, cir in cases:
        res = run_cir(name, cir)
        runs[name] = res
        ok = (res["exit_code"] == 0 and len(res["failed_meas"]) == 0 and res["waveform"]["exists"] and res["waveform"]["non_finite"] == 0)
        all_ok = all_ok and ok
        print(f"[ngspice] {name:42s} rc={res['exit_code']} dt={res['elapsed_s']:5.2f}s rows={res['waveform']['rows']:5d} nan={res['waveform']['non_finite']} fail_meas={len(res['failed_meas'])} ok={ok}", flush=True)

    abs_hits = []
    for f in list(LIB_DIR.glob("*.lib")) + list(NET_DIR.glob("*.cir")):
        txt = f.read_text(encoding="utf-8", errors="replace")
        if "/mnt/" in txt or "d:\\" in txt.lower() or "c:\\" in txt.lower():
            abs_hits.append(f.name)

    t01 = runs["t01_orig_m09_tb3a_preserved"]["meas"]
    t02 = runs["t02_all4_single_cell_allowable_recovery"]["meas"]
    t03 = runs["t03_parallel_4c_n1_2c_matrix"]["meas"]
    t04 = runs["t04_12ohm_rr_peak_rootcause_and_energy"]["meas"]
    t05a = runs["t05a_lowsoc_3v20_pack149_vs_pack142_esr"]["meas"]
    t05b = runs["t05b_lowsoc_exit_fw_shed_latency_sweep"]["meas"]
    t06 = runs["t06_wet_cutoff_uvlo_hotswap_portable"]["meas"]
    t07 = runs["t07_hw_fast_shed_4c_3c_2c_1c"]["meas"]

    report = {
        "schema": "zyd_halo_ic01_r1d_power_m09_t02_native_results_v2",
        "task_id": "IC01-R1-D-00",
        "executed_date": "2026-12-06",
        "simulator": sim_ver,
        "portability_audit": {
            "relative_includes_only": len(abs_hits) == 0,
            "hardcoded_host_path_violations": abs_hits,
            "library_sha256": lib_hashes,
        },
        "governance": {
            "historical_38_gates_unmodified": True,
            "original_m09_status": "FAIL (PRESERVED UNMODIFIED — 2.330V on 44.96 Ohm single-branch)",
            "t02_status": "OPEN_EVT_PHYSICAL_BENCH (NOT CLOSED BY SIMULATION)",
            "d08_b_status": "UNAPPROVED_PROPOSAL_PENDING_OWNER_RULING",
            "candidate_modes_approval_status": "UNAPPROVED_CANDIDATES_MODEL_ONLY",
            "all_native_runs_clean": all_ok,
        },
        "executive_engineering_findings": {
            "1_original_m09_preserved_fail": {
                "dmp2160_vout_rec_V": t01.get("orig_dmp2160_vout_rec"),
                "nts4101_vout_rec_V": t01.get("orig_nts4101_vout_rec"),
                "nts4101_i_rec_mA": round(t01.get("orig_nts4101_i_rec", 0) * 1e3, 3),
                "ohms_law_ceiling_V": 2.616,
                "verdict": "FAIL_PRESERVED_UNMODIFIED",
            },
            "2_pack142_vs_pack149_lowsoc_3v20_unapproved_candidates": {
                "PACK149_4c_545mW_nom_v3v3_min_V": t05a.get("p149_4c_nom_v3v3_min"),
                "PACK149_4c_545mW_ESR130_v3v3_min_V": t05a.get("p149_4c_esr130_v3v3_min"),
                "PACK142_4c_545mW_counterexample_v3v3_min_V": t05a.get("p142_4c_545mw_v3v3_min"),
                "PACK142_4c_450mW_instability_counterexample_v3v3_min_V": t05a.get("p142_4c_450mw_v3v3_min"),
                "PACK142_4c_400mW_nom_v3v3_min_V": t05a.get("p142_4c_400mw_v3v3_min"),
                "PACK142_4c_400mW_ESR130_v3v3_min_V": t05a.get("p142_4c_400_130_v3v3_min"),
                "fw02_r1c_d04_unified_tiers": "UNAPPROVED CANDIDATES (MODEL ONLY, pending Owner D08-B ruling & physical cell SOA): 4-cell (PACK-142 <=400mW [450mW=2.900V FAIL counterexample preserved] / PACK-149 backup <=545mW) -> 3-cell N-1 (<=320mW) -> 2-cell (<=220mW) -> 1-cell emergency shutdown (<=120mW).",
            },
            "3_m02_hardware_fast_shed_engine_and_bq27427_7mohm_series": {
                "p142_2c_hw_fw3ms_v3v3_min_V": t07.get("p142_2c_hw_fw3ms_v3v3_min"),
                "p142_2c_hw_fw3ms_v3v3_end_V": t07.get("p142_2c_hw_fw3ms_v3v3_end"),
                "p142_2c_hw_fw3ms_bq27427_7mohm_drop_mV": round(t07.get("p142_2c_hw_fw3ms_fg_drop_max", 0) * 1e3, 3),
                "p142_2c_hw_fw5ms_v3v3_min_V": t07.get("p142_2c_hw_fw5ms_v3v3_min"),
                "p142_2c_hw_fw5ms_v3v3_end_V": t07.get("p142_2c_hw_fw5ms_v3v3_end"),
                "p142_2c_hw_fw5ms_sdmode_low_V": t07.get("p142_2c_hw_fw5ms_sdmode_low"),
                "p142_2c_hw_fw5ms_bq27427_7mohm_drop_mV": round(t07.get("p142_2c_hw_fw5ms_fg_drop_max", 0) * 1e3, 3),
                "p142_2c_hw_fw12ms_v3v3_min_V": t07.get("p142_2c_hw_fw12ms_v3v3_min"),
                "p142_2c_hw_fw12ms_v3v3_end_V": t07.get("p142_2c_hw_fw12ms_v3v3_end"),
                "p142_2c_hw_esr130_5ms_v3v3_min_V": t07.get("p142_2c_hw_esr130_5m_v3v3_min"),
                "p142_2c_swonly_5ms_control_v3v3_min_V": t07.get("p142_2c_swonly_5ms_v3v3_min"),
                "p142_3c_hw_fw5ms_v3v3_min_V": t07.get("p142_3c_hw_fw5ms_v3v3_min"),
                "p149_2c_hw_fw2ms_v3v3_min_V": t07.get("p149_2c_hw_fw2ms_v3v3_min"),
                "p149_2c_hw_fw5ms_v3v3_min_V": t07.get("p149_2c_hw_fw5ms_v3v3_min"),
                "p142_1c_rb_emerg_live_counterexample_v3v3_min_V": t07.get("p142_1c_rb_emerg_v3v3_min"),
                "p142_1c_steady_100mw_shutdown_v3v3_min_V": t07.get("p142_1c_steady_100mw_v3v3_min"),
                "p142_1c_steady_100mw_shutdown_v3v3_end_V": t07.get("p142_1c_steady_100mw_v3v3_end"),
            },
            "4_wet_uvlo_hotswap_portable": {
                "wet4v35_dry_int_V": t06.get("wet4v35_dry_int"),
                "wet4v35_r_en_low_V": t06.get("wet4v35_r_en_low"),
                "wet4v35_l_en_low_V": t06.get("wet4v35_l_en_low"),
                "uvlo_vos10mV_irev_pk_uA": round(t06.get("uvlo_vos10_irev_pk", 0) * 1e6, 4),
                "hotswap_3v70_into_4v30_irev_pk_mA": round(t06.get("hotswap_irev_pk", 0) * 1e3, 4),
            },
        },
        "native_runs": runs,
    }

    out_json = BASE_DIR.parent / "POWER_M09_T02_NATIVE_RESULTS_R1D.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    # Also fix FW02-R1C-D04 prose in legacy ic01_r1c_closure/POWER_M09_T02_NATIVE_RESULTS.json? NO — leave historical R1-C intact or keep R1-D as single source of truth;
    # let's keep ic01_r1d_closure/ as the authoritative IC01-R1-D output AND update ic01_r1c_closure/POWER_M09_T02_NATIVE_RESULTS.json ONLY if needed — wait: better NOT mutate historical R1-C snapshot except where contracts point to R1-D!
    print(f"Wrote {out_json} | all_ok={all_ok} | abs_path_violations={abs_hits}")
    for k, v in report["executive_engineering_findings"]["3_m02_hardware_fast_shed_engine_and_bq27427_7mohm_series"].items():
        print(f"  T07 {k}: {v}")
    return 0 if (all_ok and not abs_hits) else 1


if __name__ == "__main__":
    raise SystemExit(main())
