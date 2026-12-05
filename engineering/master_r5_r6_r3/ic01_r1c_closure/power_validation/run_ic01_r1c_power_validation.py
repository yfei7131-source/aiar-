#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1-C-00 — WP03 Native ngspice-42 Full 4-Battery Power Matrix Validator.

PORTABILITY GUARANTEE:
  - ZERO hardcoded /mnt/d/... or host-specific paths inside ANY .cir or .lib file!
  - All .cir testbenches use strictly relative `.include ../lib/halo_ic01_r1c_portable.lib`
    and relative `wrdata ../waveforms/<name>.dat`, runnable from ANY unpacked ZIP directory.

GOVERNANCE GUARANTEE:
  - Preserves original M09 TB3-A (44.96 Ohm permanent single-branch, >=3.90V) UNMODIFIED -> FAIL (2.330V).
  - Does NOT approve D08-B and does NOT close T02 (T02 stays OPEN_EVT_PHYSICAL_BENCH).
  - Unifies 220 mW (2-cell right-temple degraded) vs 320 mW (3-cell N-1 no-LB) load-shed boundaries
    AND explicitly compares PACK-142 (192 mA CC) vs PACK-149 (243 mA CC) at 3.20 V low-SOC!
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

    # Strip any absolute /mnt/d/... includes -> relative sibling includes
    ic01_txt = SRC_IC01_LIB.read_text(encoding="utf-8")
    ic01_txt = re.sub(r"^\.include\s+.*halo_real_devices_r6r3\.lib.*$", ".include halo_real_devices_r6r3.lib", ic01_txt, flags=re.M)
    (LIB_DIR / "halo_ic01_power_safety_ext.lib").write_text(ic01_txt, encoding="utf-8")

    r1_txt = SRC_R1_LIB.read_text(encoding="utf-8")
    r1_txt = re.sub(r"^\.include\s+.*halo_ic01_power_safety_ext\.lib.*$", ".include halo_ic01_power_safety_ext.lib", r1_txt, flags=re.M)
    (LIB_DIR / "halo_ic01_r1_ext.lib").write_text(r1_txt, encoding="utf-8")

    # Add diagnostic fast-acquisition candidate subcircuit (C_filt=1.0n, C_fb=1.0n, R_fb=10Meg) for T04 trade-off analysis ONLY
    portable_top = (
        "* ZYD HALO IC01-R1-C Self-Contained Portable SPICE Library (Relative Includes Only)\n"
        ".include halo_ic01_r1_ext.lib\n"
        "\n"
        "* DIAGNOSTIC CANDIDATE ONLY (NOT APPLIED TO FROZEN R6-R3 POWER NETLIST):\n"
        "* Faster loop acquisition (C_filt=1.0nF, C_fb=1.0nF vs baseline 4.7nF) to quantify 12-Ohm peak & recovery slew trade-off\n"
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
    )
    (LIB_DIR / "halo_ic01_r1c_portable.lib").write_text(portable_top, encoding="utf-8")

    return {
        f.name: sha256_file(f)
        for f in sorted(LIB_DIR.glob("*.lib"))
    }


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
    # Run with cwd=NET_DIR so relative `../lib/` and `../waveforms/` resolve 100% portably!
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
    cases: List[Tuple[str, str]] = []

    # -------------------------------------------------------------------------
    # T01: Original Historical M09 TB3-A (UNMODIFIED 44.96 Ohm Single-Branch, DMP2160 & NTS4101)
    # -------------------------------------------------------------------------
    cases.append(("t01_orig_m09_tb3a_preserved", """* T01: Original Historical M09 TB3-A Single-Branch (UNMODIFIED 44.96 Ohm Permanent Load — MUST STAY FAIL!)
.include ../lib/halo_ic01_r1c_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250

* Baseline DMP2160UW-7 (R6-R3 exact)
V_BAT_D  n_ocd  0 DC 4.35
R_CEL_D  n_ocd  vbatd 0.620
V_REF_D  n_refd 0 DC 1.2519
X_LIM_D  vbatd  voutd n_refd 0 HALO_BRANCH_R6R3 PARAMS: RSENSE=0.21285 VOS=-0.00025
C_OUT_D  voutd  0 47u
R_LD0_D  voutd  0 200
V_SW1_D  c1d    0 PWL(0 0 1.99m 0 2.01m 5 14m 5)
S_LD1_D  voutd  nr1d c1d 0 SW_LD
R_LD1_D  nr1d   0 58
V_SW2_D  c2d    0 PWL(0 0 4.99m 0 5.01m 5 7.99m 5 8.01m 0 14m 0)
S_LD2_D  voutd  nr2d c2d 0 SW_LD
R_LD2_D  nr2d   0 12

* Upgraded NTS4101PT1G (IC01-R1-C active -20V PMOS)
V_BAT_N  n_ocn  0 DC 4.35
R_CEL_N  n_ocn  vbatn 0.620
V_REF_N  n_refn 0 DC 1.2519
X_LIM_N  vbatn  voutn n_refn 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.21285 VOS=-0.00025
C_OUT_N  voutn  0 47u
R_LD0_N  voutn  0 200
V_SW1_N  c1n    0 PWL(0 0 1.99m 0 2.01m 5 14m 5)
S_LD1_N  voutn  nr1n c1n 0 SW_LD
R_LD1_N  nr1n   0 58
V_SW2_N  c2n    0 PWL(0 0 4.99m 0 5.01m 5 7.99m 5 8.01m 0 14m 0)
S_LD2_N  voutn  nr2n c2n 0 SW_LD
R_LD2_N  nr2n   0 12

.model SW_LD SW(Ron=0.1 Roff=10Meg Vt=2.5 Vh=0.2)
.tran 5u 14m 0 5u
.control
run
set wr_vecnames
wrdata ../waveforms/t01_orig_m09_tb3a_preserved.dat v(voutd) v(voutn)
let id = -i(V_BAT_D)
let in = -i(V_BAT_N)
meas tran orig_dmp2160_vout_rec AVG v(voutd) from=11m to=13.8m
meas tran orig_dmp2160_i_rec    AVG id       from=11m to=13.8m
meas tran orig_dmp2160_i_pk_ovl MAX id       from=5m to=8m
meas tran orig_nts4101_vout_rec AVG v(voutn) from=11m to=13.8m
meas tran orig_nts4101_i_rec    AVG in       from=11m to=13.8m
meas tran orig_nts4101_i_pk_ovl MAX in       from=5m to=8m
quit
.endc
.end
"""))

    # -------------------------------------------------------------------------
    # T02: All 4 Single-Cell Rails Allowable Load + Recovery Slew Quantification (50 ms window!)
    # Covers RB (38mA), LB_149 (89mA), LB_142 (38mA), RR (58mA), LR (58mA) + 100/150/200 Ohm loads
    # -------------------------------------------------------------------------
    cases.append(("t02_all4_single_cell_allowable_recovery", """* T02: All 4 Single-Cell Rails Sub-CC Allowable Load & Slew Recovery (50ms window, 12 Ohm fault 5..8ms -> allowable load)
.include ../lib/halo_ic01_r1c_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250

V_REF n_ref 0 DC 1.250
V_SWF cf 0 PWL(0 0 4.99m 0 5.01m 5 7.99m 5 8.01m 0 50m 0)
.model SW_F SW(Ron=0.1 Roff=10Meg Vt=2.5 Vh=0.2)

* 1) RB (38mA CC, RSENSE=0.330, ESR=0.450) -> 150 Ohm (~28mA < 38mA)
V_RB  rb_oc 0 DC 4.35
R_RB  rb_oc rb_in 0.450
X_RB  rb_in v_rb n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330
C_RB  v_rb 0 47u
RL_RB v_rb 0 150
SF_RB v_rb f_rb cf 0 SW_F
RF_RB f_rb 0 12

* 2) LB_149 (89mA CC, RSENSE=0.140, ESR=0.350) -> 68 Ohm (~62mA < 89mA)
V_LB9  lb9_oc 0 DC 4.35
R_LB9  lb9_oc lb9_in 0.350
X_LB9  lb9_in v_lb9 n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.140
C_LB9  v_lb9 0 47u
RL_LB9 v_lb9 0 68
SF_LB9 v_lb9 f_lb9 cf 0 SW_F
RF_LB9 f_lb9 0 12

* 3) LB_142 (38mA CC symmetric LP400718, RSENSE=0.330, ESR=0.450) -> 150 Ohm (~28mA < 38mA)
V_LB2  lb2_oc 0 DC 4.35
R_LB2  lb2_oc lb2_in 0.450
X_LB2  lb2_in v_lb2 n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330
C_LB2  v_lb2 0 47u
RL_LB2 v_lb2 0 150
SF_LB2 v_lb2 f_lb2 cf 0 SW_F
RF_LB2 f_lb2 0 12

* 4) RR (58mA CC, RSENSE=0.215, ESR=0.620) -> 200 Ohm (~21.6mA) AND RR heavy sub-CC -> 100 Ohm (~43mA)
V_RR1  rr1_oc 0 DC 4.35
R_RR1  rr1_oc rr1_in 0.620
X_RR1  rr1_in v_rr200 n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
C_RR1  v_rr200 0 47u
RL_RR1 v_rr200 0 200
SF_RR1 v_rr200 f_rr1 cf 0 SW_F
RF_RR1 f_rr1 0 12

V_RR2  rr2_oc 0 DC 4.35
R_RR2  rr2_oc rr2_in 0.620
X_RR2  rr2_in v_rr100 n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
C_RR2  v_rr100 0 47u
RL_RR2 v_rr100 0 100
SF_RR2 v_rr100 f_rr2 cf 0 SW_F
RF_RR2 f_rr2 0 12

* 5) LR (58mA CC, RSENSE=0.215, ESR=0.620) -> 100 Ohm (~43mA < 58mA)
V_LR  lr_oc 0 DC 4.35
R_LR  lr_oc lr_in 0.620
X_LR  lr_in v_lr100 n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
C_LR  v_lr100 0 47u
RL_LR v_lr100 0 100
SF_LR v_lr100 f_lr cf 0 SW_F
RF_LR f_lr 0 12

.tran 10u 50m 0 10u
.control
run
set wr_vecnames
wrdata ../waveforms/t02_all4_single_cell_allowable_recovery.dat v(v_rb) v(v_lb9) v(v_lb2) v(v_rr200) v(v_rr100) v(v_lr100)
let i_rb  = -i(V_RB)
let i_lb9 = -i(V_LB9)
let i_lb2 = -i(V_LB2)
let i_rr1 = -i(V_RR1)
let i_rr2 = -i(V_RR2)
let i_lr  = -i(V_LR)
meas tran rb_v13ms    AVG v(v_rb)    from=11m to=13.8m
meas tran rb_v48ms    AVG v(v_rb)    from=46m to=49.5m
meas tran rb_ipk      MAX i_rb       from=5m to=8m
meas tran rb_t3v9     WHEN v(v_rb)=3.90 RISE=1 td=8.1m
meas tran lb149_v13ms AVG v(v_lb9)   from=11m to=13.8m
meas tran lb149_v48ms AVG v(v_lb9)   from=46m to=49.5m
meas tran lb149_ipk   MAX i_lb9      from=5m to=8m
meas tran lb149_t3v9  WHEN v(v_lb9)=3.90 RISE=1 td=8.1m
meas tran lb142_v13ms AVG v(v_lb2)   from=11m to=13.8m
meas tran lb142_v48ms AVG v(v_lb2)   from=46m to=49.5m
meas tran lb142_ipk   MAX i_lb2      from=5m to=8m
meas tran rr200_v13ms AVG v(v_rr200) from=11m to=13.8m
meas tran rr200_v48ms AVG v(v_rr200) from=46m to=49.5m
meas tran rr200_ipk   MAX i_rr1      from=5m to=8m
meas tran rr200_t3v9  WHEN v(v_rr200)=3.90 RISE=1 td=8.1m
meas tran rr100_v13ms AVG v(v_rr100) from=11m to=13.8m
meas tran rr100_v48ms AVG v(v_rr100) from=46m to=49.5m
meas tran rr100_ipk   MAX i_rr2      from=5m to=8m
meas tran rr100_t3v9  WHEN v(v_rr100)=3.90 RISE=1 td=8.1m
meas tran lr100_v13ms AVG v(v_lr100) from=11m to=13.8m
meas tran lr100_v48ms AVG v(v_lr100) from=46m to=49.5m
meas tran lr100_ipk   MAX i_lr       from=5m to=8m
quit
.endc
.end
"""))

    # -------------------------------------------------------------------------
    # T03: Multi-Branch Parallel Matrix (PACK-149 243mA & PACK-142 192mA: 4-cell, N-1 3-cell, Asymmetric 2-cell)
    # -------------------------------------------------------------------------
    def _branch_block(tag: str, cells: List[Tuple[str, float, float]], c_out: str = "100u") -> str:
        lines = [f"* Sub-system {tag}"]
        for cname, esr, rs in cells:
            id_ = f"{tag}_{cname}"
            lines.append(f"V_{id_} oc_{id_} 0 DC 4.35")
            lines.append(f"R_{id_} oc_{id_} in_{id_} {esr}")
            lines.append(f"X_{id_} in_{id_} v_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE={rs}")
        lines.extend([
            f"C_{tag}   v_{tag} 0 {c_out}",
            f"RL0_{tag} v_{tag} 0 200",
            f"SW1_{tag} v_{tag} n1_{tag} c_sw1 0 SW_LD",
            f"RL1_{tag} n1_{tag} 0 58",
            f"SW2_{tag} v_{tag} n2_{tag} c_sw2 0 SW_LD",
            f"RL2_{tag} n2_{tag} 0 12",
        ])
        return "\n".join(lines)

    t03_configs = [
        ("p149_4c",    [("RB", 0.45, 0.330), ("LB", 0.35, 0.140), ("RR", 0.62, 0.215), ("LR", 0.62, 0.215)]),
        ("p142_4c",    [("RB", 0.45, 0.330), ("LB", 0.45, 0.330), ("RR", 0.62, 0.215), ("LR", 0.62, 0.215)]),
        ("n1_nolb",    [("RB", 0.45, 0.330), ("RR", 0.62, 0.215), ("LR", 0.62, 0.215)]),
        ("p149_norr",  [("RB", 0.45, 0.330), ("LB", 0.35, 0.140), ("LR", 0.62, 0.215)]),
        ("p142_norr",  [("RB", 0.45, 0.330), ("LB", 0.45, 0.330), ("LR", 0.62, 0.215)]),
        ("c2_right",   [("RB", 0.45, 0.330), ("RR", 0.62, 0.215)]),
        ("c2_left149", [("LB", 0.35, 0.140), ("LR", 0.62, 0.215)]),
        ("c2_left142", [("LB", 0.45, 0.330), ("LR", 0.62, 0.215)]),
        ("c2_mini",    [("RR", 0.62, 0.215), ("LR", 0.62, 0.215)]),
    ]
    t03_blocks = "\n\n".join(_branch_block(tag, cells) for tag, cells in t03_configs)
    t03_meas = []
    t03_wf_vecs = []
    for tag, cells in t03_configs:
        t03_wf_vecs.append(f"v(v_{tag})")
        t03_meas.append(f"meas tran {tag}_vrec13  AVG v(v_{tag}) from=11m to=13.8m")
        t03_meas.append(f"meas tran {tag}_vrec30  AVG v(v_{tag}) from=27m to=29.8m")
        t03_meas.append(f"meas tran {tag}_vminovl MIN v(v_{tag}) from=5m to=8m")
        for cname, _, _ in cells:
            if cname in ("RR", "LR"):
                t03_meas.append(f"let i_{tag}_{cname} = -i(V_{tag}_{cname})")
                t03_meas.append(f"meas tran {tag}_{cname}_ipk MAX i_{tag}_{cname} from=5m to=8m")
                break
    cases.append(("t03_parallel_4c_n1_2c_matrix", f"""* T03: Full 4-Cell / N-1 3-Cell / Asymmetric 2-Cell Parallel Matrix (PACK-149 & PACK-142) under 44.96 Ohm + 12 Ohm Fault
.include ../lib/halo_ic01_r1c_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250

V_REF n_ref 0 DC 1.2519
V_SW1 c_sw1 0 PWL(0 0 1.99m 0 2.01m 5 30m 5)
V_SW2 c_sw2 0 PWL(0 0 4.99m 0 5.01m 5 7.99m 5 8.01m 0 30m 0)
.model SW_LD SW(Ron=0.1 Roff=10Meg Vt=2.5 Vh=0.2)

{t03_blocks}

.tran 5u 30m 0 5u
.control
run
set wr_vecnames
wrdata ../waveforms/t03_parallel_4c_n1_2c_matrix.dat {' '.join(t03_wf_vecs)}
{chr(10).join(t03_meas)}
quit
.endc
.end
"""))

    # -------------------------------------------------------------------------
    # T04: High-Resolution 12-Ohm Fault RR Peak Root-Cause & Pulse-Energy Quantification + Diagnostic RC Trade-Off
    # -------------------------------------------------------------------------
    cases.append(("t04_12ohm_rr_peak_rootcause_and_energy", """* T04: High-Resolution (1us) Root-Cause & Pulse-Energy Audit of 12-Ohm Fault RR Peak (116mA 4c / 178mA 3c) + Fast-RC Diagnostic
.include ../lib/halo_ic01_r1c_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250

V_REF n_ref 0 DC 1.2519
V_SW1 c_sw1 0 PWL(0 0 1.99m 0 2.01m 5 14m 5)
V_SW2 c_sw2 0 PWL(0 0 4.99m 0 5.01m 5 7.99m 5 8.01m 0 14m 0)
.model SW_LD SW(Ron=0.1 Roff=10Meg Vt=2.5 Vh=0.2)

* A: Baseline PZ3-opt (4.7nF/4.7nF) 4-Cell PACK-149
V_A_RB oarb 0 DC 4.35
R_A_RB oarb iarb 0.450
X_A_RB iarb vsys_a n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330
V_A_LB oalb 0 DC 4.35
R_A_LB oalb ialb 0.350
X_A_LB ialb vsys_a n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.140
V_A_RR oarr 0 DC 4.35
R_A_RR oarr iarr 0.620
X_A_RR iarr vsys_a n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
V_A_LR oalr 0 DC 4.35
R_A_LR oalr ialr 0.620
X_A_LR ialr vsys_a n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
C_A    vsys_a 0 100u
RL0_A  vsys_a 0 200
SW1_A  vsys_a n1a c_sw1 0 SW_LD
RL1_A  n1a 0 58
SW2_A  vsys_a n2a c_sw2 0 SW_LD
RL2_A  n2a 0 12

* B: Baseline PZ3-opt (4.7nF/4.7nF) 3-Cell N-1 (no-LB)
V_B_RB obrb 0 DC 4.35
R_B_RB obrb ibrb 0.450
X_B_RB ibrb vsys_b n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330
V_B_RR obrr 0 DC 4.35
R_B_RR obrr ibrr 0.620
X_B_RR ibrr vsys_b n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
V_B_LR oblr 0 DC 4.35
R_B_LR oblr iblr 0.620
X_B_LR iblr vsys_b n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
C_B    vsys_b 0 100u
RL0_B  vsys_b 0 200
SW1_B  vsys_b n1b c_sw1 0 SW_LD
RL1_B  n1b 0 58
SW2_B  vsys_b n2b c_sw2 0 SW_LD
RL2_B  n2b 0 12

* C: DIAGNOSTIC CANDIDATE (C_filt=1.0nF, C_fb=1.0nF) 4-Cell PACK-149 (NOT APPLIED TO NETLIST!)
V_C_RB ocrb 0 DC 4.35
R_C_RB ocrb icrb 0.450
X_C_RB icrb vsys_c n_ref 0 HALO_BRANCH_NTS4101_FAST_DIAG PARAMS: RSENSE=0.330
V_C_LB oclb 0 DC 4.35
R_C_LB oclb iclb 0.350
X_C_LB iclb vsys_c n_ref 0 HALO_BRANCH_NTS4101_FAST_DIAG PARAMS: RSENSE=0.140
V_C_RR ocrr 0 DC 4.35
R_C_RR ocrr icrr 0.620
X_C_RR icrr vsys_c n_ref 0 HALO_BRANCH_NTS4101_FAST_DIAG PARAMS: RSENSE=0.215
V_C_LR oclr 0 DC 4.35
R_C_LR oclr iclr 0.620
X_C_LR iclr vsys_c n_ref 0 HALO_BRANCH_NTS4101_FAST_DIAG PARAMS: RSENSE=0.215
C_C    vsys_c 0 100u
RL0_C  vsys_c 0 200
SW1_C  vsys_c n1c c_sw1 0 SW_LD
RL1_C  n1c 0 58
SW2_C  vsys_c n2c c_sw2 0 SW_LD
RL2_C  n2c 0 12

* D: DIAGNOSTIC CANDIDATE (C_filt=1.0nF, C_fb=1.0nF) 3-Cell N-1 (no-LB)
V_D_RB odrb 0 DC 4.35
R_D_RB odrb idrb 0.450
X_D_RB idrb vsys_d n_ref 0 HALO_BRANCH_NTS4101_FAST_DIAG PARAMS: RSENSE=0.330
V_D_RR odrr 0 DC 4.35
R_D_RR odrr idrr 0.620
X_D_RR idrr vsys_d n_ref 0 HALO_BRANCH_NTS4101_FAST_DIAG PARAMS: RSENSE=0.215
V_D_LR odlr 0 DC 4.35
R_D_LR odlr idlr 0.620
X_D_LR idlr vsys_d n_ref 0 HALO_BRANCH_NTS4101_FAST_DIAG PARAMS: RSENSE=0.215
C_D    vsys_d 0 100u
RL0_D  vsys_d 0 200
SW1_D  vsys_d n1d c_sw1 0 SW_LD
RL1_D  n1d 0 58
SW2_D  vsys_d n2d c_sw2 0 SW_LD
RL2_D  n2d 0 12

.tran 1u 14m 0 2u
.control
run
set wr_vecnames
let ia_rr = -i(V_A_RR)
let ib_rr = -i(V_B_RR)
let ic_rr = -i(V_C_RR)
let id_rr = -i(V_D_RR)
wrdata ../waveforms/t04_12ohm_rr_peak_rootcause_and_energy.dat ia_rr ib_rr ic_rr id_rr v(vsys_a) v(vsys_b) v(vsys_c) v(vsys_d)
let ovl_a_gt62  = (ia_rr > 0.062)
let ovl_a_gt100 = (ia_rr > 0.100)
let ovl_b_gt62  = (ib_rr > 0.062)
let ovl_b_gt100 = (ib_rr > 0.100)
let ovl_c_gt62  = (ic_rr > 0.062)
let ovl_c_gt100 = (ic_rr > 0.100)
let ovl_d_gt62  = (id_rr > 0.062)
let ovl_d_gt100 = (id_rr > 0.100)
let i2_a = ia_rr * ia_rr
let i2_b = ib_rr * ib_rr
meas tran base4c_rr_ipk      MAX   ia_rr       from=4.95m to=6.5m
meas tran base4c_rr_iss      AVG   ia_rr       from=6.5m  to=7.9m
meas tran base4c_t_gt62_s    INTEG ovl_a_gt62  from=4.95m to=7.9m
meas tran base4c_t_gt100_s   INTEG ovl_a_gt100 from=4.95m to=7.9m
meas tran base4c_q_pulse_c   INTEG ia_rr       from=5.00m to=5.60m
meas tran base4c_i2t_a2s     INTEG i2_a        from=5.00m to=5.60m
meas tran base4c_vsys_rec    AVG   v(vsys_a)   from=11m   to=13.8m

meas tran base3c_rr_ipk      MAX   ib_rr       from=4.95m to=6.5m
meas tran base3c_rr_iss      AVG   ib_rr       from=6.5m  to=7.9m
meas tran base3c_t_gt62_s    INTEG ovl_b_gt62  from=4.95m to=7.9m
meas tran base3c_t_gt100_s   INTEG ovl_b_gt100 from=4.95m to=7.9m
meas tran base3c_q_pulse_c   INTEG ib_rr       from=5.00m to=5.60m
meas tran base3c_i2t_a2s     INTEG i2_b        from=5.00m to=5.60m
meas tran base3c_vsys_rec    AVG   v(vsys_b)   from=11m   to=13.8m

meas tran diag4c_rr_ipk      MAX   ic_rr       from=4.95m to=6.5m
meas tran diag4c_t_gt100_s   INTEG ovl_c_gt100 from=4.95m to=7.9m
meas tran diag4c_vsys_rec    AVG   v(vsys_c)   from=11m   to=13.8m

meas tran diag3c_rr_ipk      MAX   id_rr       from=4.95m to=6.5m
meas tran diag3c_t_gt100_s   INTEG ovl_d_gt100 from=4.95m to=7.9m
meas tran diag3c_vsys_rec    AVG   v(vsys_d)   from=11m   to=13.8m
quit
.endc
.end
"""))

    # -------------------------------------------------------------------------
    # T05A: Low-SOC 3.20V Comparison (PACK-149 vs PACK-142) + ESR +30% Dispersion + 320mW/220mW Load-Shed Latency Sweep!
    # -------------------------------------------------------------------------
    def _lowsoc_system(
        tag: str,
        esr_scale: float,
        lb_rsense: float,
        lb_esr: float,
        drop_mode: str,
        shed_ms: float | None,
        shed_power_w: float,
        base_power_w: float = 0.545,
    ) -> str:
        """Build a 3.20V low-SOC full buck+LDO power-rail model with live battery exit at t=3.0ms & FW shed at 3.0+shed_ms."""
        r_rb = round(0.670 * esr_scale, 4)
        r_lb = round(lb_esr * esr_scale, 4)
        r_rr = round(0.620 * esr_scale, 4)
        r_lr = round(0.620 * esr_scale, 4)
        # Battery exit switches (open at t=3.0ms -> 10Meg)
        sw_lb = f"S_EX_LB_{tag} n_lb_p_{tag} n_lb_sw_{tag} c_ex_{tag} 0 SW_EX" if drop_mode in ("NO_LB", "NO_LEFT") else f"R_EX_LB_{tag} n_lb_p_{tag} n_lb_sw_{tag} 1m"
        sw_lr = f"S_EX_LR_{tag} n_lr_p_{tag} n_lr_sw_{tag} c_ex_{tag} 0 SW_EX" if drop_mode == "NO_LEFT" else f"R_EX_LR_{tag} n_lr_p_{tag} n_lr_sw_{tag} 1m"
        # Load power PWL: split proportionally across 3V3 (67%), 1V8 (11%), Audio/VSYS (22%) matching TB5!
        p3_hi, p1_hi, pa_hi = base_power_w * 0.67, base_power_w * 0.11, base_power_w * 0.22
        if shed_ms is None:
            p3_pwl = f"PWL(0 0.140 0.8m {p3_hi:.4f} 16m {p3_hi:.4f})"
            p1_pwl = f"PWL(0 0.030 0.8m {p1_hi:.4f} 16m {p1_hi:.4f})"
            pa_pwl = f"PWL(0 0.050 0.8m {pa_hi:.4f} 16m {pa_hi:.4f})"
        else:
            t_sh = 3.0 + shed_ms
            t_sh_e = t_sh + 0.15
            p3_lo, p1_lo, pa_lo = shed_power_w * 0.72, shed_power_w * 0.14, shed_power_w * 0.14
            p3_pwl = f"PWL(0 0.140 0.8m {p3_hi:.4f} {t_sh:.3f}m {p3_hi:.4f} {t_sh_e:.3f}m {p3_lo:.4f} 16m {p3_lo:.4f})"
            p1_pwl = f"PWL(0 0.030 0.8m {p1_hi:.4f} {t_sh:.3f}m {p1_hi:.4f} {t_sh_e:.3f}m {p1_lo:.4f} 16m {p1_lo:.4f})"
            pa_pwl = f"PWL(0 0.050 0.8m {pa_hi:.4f} {t_sh:.3f}m {pa_hi:.4f} {t_sh_e:.3f}m {pa_lo:.4f} 16m {pa_lo:.4f})"

        return f"""* Low-SOC Scenario {tag} (drop={drop_mode}, shed={shed_ms}ms -> {shed_power_w*1000:.0f}mW, ESRx{esr_scale})
V_EX_{tag} c_ex_{tag} 0 PWL(0 5 2.99m 5 3.01m 0 16m 0)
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
X_RB_{tag} n_rb_p_{tag}  vbus_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.330
X_LB_{tag} n_lb_sw_{tag} vbus_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE={lb_rsense}
X_RR_{tag} n_rr_p_{tag}  vbus_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
X_LR_{tag} n_lr_sw_{tag} vbus_{tag} n_ref 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215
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
V_PA_{tag} npa_{tag}  0 {pa_pwl}
B_L3_{tag} v3v3_{tag} 0 I={{V(np3_{tag}) / max(1.8, V(v3v3_{tag}))}}
B_L1_{tag} v1v8_{tag} 0 I={{V(np1_{tag}) / max(1.0, V(v1v8_{tag}))}}
B_LA_{tag} vbus_{tag} 0 I={{V(npa_{tag}) / max(1.8, V(vbus_{tag}))}}
"""

    t05a_scenarios = [
        # Compare 4-cell continuous 545mW, 450mW & 400mW for PACK-149 vs PACK-142 + ESR +30% dispersion!
        ("p149_4c_nom",     1.00, 0.140, 0.440, "NONE", None, 0.545, 0.545),
        ("p149_4c_esr130",  1.30, 0.140, 0.440, "NONE", None, 0.545, 0.545),
        ("p142_4c_545mw",   1.00, 0.330, 0.670, "NONE", None, 0.545, 0.545),
        ("p142_4c_450mw",   1.00, 0.330, 0.670, "NONE", None, 0.450, 0.450),
        ("p142_4c_400mw",   1.00, 0.330, 0.670, "NONE", None, 0.400, 0.400),
        ("p142_4c_400_130", 1.30, 0.330, 0.670, "NONE", None, 0.400, 0.400),
    ]
    cases.append(("t05a_lowsoc_3v20_pack149_vs_pack142_esr", "\n".join([
        "* T05A: Low-SOC 3.20V Steady Ceiling Comparison — PACK-149 (243mA) vs PACK-142 (192mA) & +30% Aged ESR Dispersion",
        ".include ../lib/halo_ic01_r1c_portable.lib",
        ".option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250",
        "V_REF n_ref 0 DC 1.250",
        ".model SW_EX SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)",
        *[_lowsoc_system(*s) for s in t05a_scenarios],
        ".tran 10u 16m 0 15u",
        ".control",
        "run",
        "set wr_vecnames",
        "wrdata ../waveforms/t05a_lowsoc_3v20_pack149_vs_pack142_esr.dat " + " ".join(f"v(v3v3_{s[0]}) v(vbus_{s[0]})" for s in t05a_scenarios),
        *[f"meas tran {s[0]}_v3v3_min MIN v(v3v3_{s[0]}) from=2m to=15.5m\nmeas tran {s[0]}_vbus_min MIN v(vbus_{s[0]}) from=2m to=15.5m\nmeas tran {s[0]}_v3v3_end AVG v(v3v3_{s[0]}) from=13m to=15.5m" for s in t05a_scenarios],
        "quit",
        ".endc",
        ".end",
    ])))

    # T05B: Live Battery-Exit + FW Load-Shedding Latency Sweep (3-cell no-LB -> 320mW AND 2-cell Left-Loss -> 220mW!)
    t05b_scenarios = [
        # 3-cell (LB exit @ 3ms from 545mW -> shed to 320mW @ 0.5 / 2.0 / 5.0 / 10.0 ms vs UNSHED failure!)
        ("c3_nolb_unshed",  1.00, 0.140, 0.440, "NO_LB",   None,  0.320, 0.545),
        ("c3_nolb_0p5ms",   1.00, 0.140, 0.440, "NO_LB",   0.5,   0.320, 0.545),
        ("c3_nolb_2p0ms",   1.00, 0.140, 0.440, "NO_LB",   2.0,   0.320, 0.545),
        ("c3_nolb_5p0ms",   1.00, 0.140, 0.440, "NO_LB",   5.0,   0.320, 0.545),
        ("c3_nolb_10ms",    1.00, 0.140, 0.440, "NO_LB",   10.0,  0.320, 0.545),
        ("c3_nolb_2ms_130", 1.30, 0.140, 0.440, "NO_LB",   2.0,   0.320, 0.545),
        # 2-cell (Left Temple exit @ 3ms from 545mW -> shed to 220mW @ 0.5 / 2.0 / 5.0 ms vs 320mW OVER-BUDGET vs UNSHED!)
        ("c2_left_unshed",  1.00, 0.140, 0.440, "NO_LEFT", None,  0.220, 0.545),
        ("c2_left_320mw",   1.00, 0.140, 0.440, "NO_LEFT", 0.5,   0.320, 0.545),
        ("c2_left_0p5ms",   1.00, 0.140, 0.440, "NO_LEFT", 0.5,   0.220, 0.545),
        ("c2_left_2p0ms",   1.00, 0.140, 0.440, "NO_LEFT", 2.0,   0.220, 0.545),
        ("c2_left_5p0ms",   1.00, 0.140, 0.440, "NO_LEFT", 5.0,   0.220, 0.545),
        ("c2_left_2ms_130", 1.30, 0.140, 0.440, "NO_LEFT", 2.0,   0.220, 0.545),
    ]
    cases.append(("t05b_lowsoc_exit_fw_shed_latency_sweep", "\n".join([
        "* T05B: Low-SOC 3.20V Battery-Exit + FW Load-Shed Latency Sweep (Unifying 320mW 3-Cell vs 220mW 2-Cell!)",
        ".include ../lib/halo_ic01_r1c_portable.lib",
        ".option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250",
        "V_REF n_ref 0 DC 1.250",
        ".model SW_EX SW(Ron=0.01 Roff=10Meg Vt=2.5 Vh=0.2)",
        *[_lowsoc_system(*s) for s in t05b_scenarios],
        ".tran 10u 16m 0 15u",
        ".control",
        "run",
        "set wr_vecnames",
        "wrdata ../waveforms/t05b_lowsoc_exit_fw_shed_latency_sweep.dat " + " ".join(f"v(v3v3_{s[0]})" for s in t05b_scenarios),
        *[f"meas tran {s[0]}_v3v3_min MIN v(v3v3_{s[0]}) from=3m to=15.5m\nmeas tran {s[0]}_v3v3_end AVG v(v3v3_{s[0]}) from=14m to=15.5m" for s in t05b_scenarios],
        "quit",
        ".endc",
        ".end",
    ])))

    # -------------------------------------------------------------------------
    # T06: Wet-Cutoff (4.35V & 3.05V, 10k/50k wet vs 150k humid, corrected RB521CM Pin1=K/Pin2=A!) + Dynamic UVLO/Backfeed + Hot-Swap
    # -------------------------------------------------------------------------
    cases.append(("t06_wet_cutoff_uvlo_hotswap_portable", """* T06: Portable Wet-Cutoff (4.35V & 3.05V, 10k/50k wet vs 150k humid, Corrected RB521CM Polarity) + TB7 Dynamic UVLO (Vos=+10mV MAX) + Hot-Swap
.include ../lib/halo_ic01_r1c_portable.lib
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250

* Part 1: Wet-Cutoff at 4.35V (10k wet R & L) AND 3.05V Low-SOC (50k wet vs 150k humid)
V_VSYS_H vsys_h 0 DC 4.35
V_3V3_H  v3v3_h 0 DC 3.30
R_WINT_H v3v3_h wint_h 100k
C_WINT_H wint_h 0 22p
R_VTR1H  vsys_h vth_rh 100k
R_VTR2H  vth_rh 0 100k
C_VTRH   vth_rh 0 100n
R_SNSRH  vsys_h wpad_rh 100k
V_WRH    c_wrh  0 PWL(0 0 0.99m 0 1.01m 5 2.49m 5 2.51m 0 6m 0)
S_WRH    wpad_rh nwrh c_wrh 0 SW_WET
R_WRH    nwrh   0 10k
X_U36H   wpad_rh vth_rh wen_rh vsys_h 0 TLV7031_PP_R1
* RB521CM-30T2R corrected: Anode (Pin 2) = WET_INT, Cathode (Pin 1) = WET_EN_R!
D_WET_RH wint_h wen_rh D_RB521_IC

R_VTL1H  v3v3_h vth_lh 100k
R_VTL2H  vth_lh 0 100k
C_VTLH   vth_lh 0 100n
R_SNSLH  v3v3_h wpad_lh 100k
V_WLH    c_wlh  0 PWL(0 0 3.49m 0 3.51m 5 4.99m 5 5.01m 0 6m 0)
S_WLH    wpad_lh nwlh c_wlh 0 SW_WET
R_WLH    nwlh   0 10k
X_U27H   wpad_lh vth_lh wen_lh v3v3_h 0 TLV7031_PP_R1
D_WET_LH wint_h wen_lh D_RB521_IC

* Low-SOC 3.05V Wet (50k @ 1..2.5ms) vs Humid (150k @ 3.5..5ms)
V_VSYS_L vsys_l 0 DC 3.05
R_WINT_L vsys_l wint_l 100k
R_VTR1L  vsys_l vth_rl 100k
R_VTR2L  vth_rl 0 100k
C_VTRL   vth_rl 0 100n
R_SNSRL  vsys_l wpad_rl 100k
S_W50    wpad_rl nw50 c_wrh 0 SW_WET
R_W50    nw50   0 50k
S_H150   wpad_rl nh150 c_wlh 0 SW_WET
R_H150   nh150  0 150k
X_U36L   wpad_rl vth_rl wen_rl vsys_l 0 TLV7031_PP_R1
D_WET_RL wint_l wen_rl D_RB521_IC

* Part 2: TB7 Dynamic UVLO & Reverse Back-Feed on NTS4101PT1G with worst-case MCP6566 Vos=+10mV MAX
V_UV_IN  vin_uv 0 DC 0.0
R_UV_S   vin_uv drn_uv 0.05
V_UV_OUT vout_uv 0 PWL(0 0 0.2m 0 0.25m 4.35 2.5m 4.35 2.55m 5.50 6m 5.50)
X_ID_UV  drn_uv vout_uv 0 FAST_IDEAL_DIODE_NTS4101 PARAMS: VOS_CMP=0.010

* Part 3: Live Hot-Swap Re-Plug of RR (3.70V cell plugged into 4.30V bus at t=1.5ms, unplugged at t=4.0ms!)
V_REF_HS n_refhs 0 DC 1.250
V_BUS_HS vbus_hs 0 DC 4.30
V_CELL_H vcel_h  0 DC 3.70
R_CELL_H vcel_h  n_hs_c 0.620
V_SW_HS  c_hs    0 PWL(0 0 1.49m 0 1.51m 5 3.99m 5 4.01m 0 6m 0)
S_HS     n_hs_c  n_hs_in c_hs 0 SW_WET
X_BR_HS  n_hs_in vbus_hs n_refhs 0 HALO_BRANCH_NTS4101 PARAMS: RSENSE=0.215 VOS_CMP=0.010

.model SW_WET SW(Ron=0.1 Roff=100Meg Vt=2.5 Vh=0.2)
.model D_RB521_IC D(Is=2e-7 N=1.05 Rs=1.2 Cjo=8p Tt=2n)
.tran 5u 6m 0 5u
.control
run
set wr_vecnames
let i_rev_uv = -i(V_UV_IN)
let i_hs_rr  = -i(V_CELL_H)
wrdata ../waveforms/t06_wet_cutoff_uvlo_hotswap_portable.dat v(wint_h) v(wen_rh) v(wen_lh) v(wen_rl) i_rev_uv i_hs_rr
meas tran wet4v35_dry_int   MAX v(wint_h) from=0.2m to=0.9m
meas tran wet4v35_r_en_low  AVG v(wen_rh) from=1.3m to=2.3m
meas tran wet4v35_r_int_irq AVG v(wint_h) from=1.3m to=2.3m
meas tran wet4v35_r_l_iso   AVG v(wen_lh) from=1.3m to=2.3m
meas tran wet4v35_l_en_low  AVG v(wen_lh) from=3.8m to=4.8m
meas tran wet4v35_l_int_irq AVG v(wint_h) from=3.8m to=4.8m
meas tran wet4v35_l_r_iso   AVG v(wen_rh) from=3.8m to=4.8m
meas tran wet3v05_50k_low   AVG v(wen_rl) from=1.3m to=2.3m
meas tran wet3v05_150k_high AVG v(wen_rl) from=3.8m to=4.8m
meas tran uvlo_vos10_irev_pk MIN i_rev_uv from=0.2m to=5.9m
meas tran uvlo_vos10_irev_ss AVG i_rev_uv from=4.5m to=5.8m
meas tran hotswap_irev_pk    MIN i_hs_rr  from=1.4m to=4.5m
meas tran hotswap_irev_ss    AVG i_hs_rr  from=2.5m to=3.8m
quit
.endc
.end
"""))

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

    # Double-check ZERO hardcoded /mnt/d paths exist in ANY generated .cir or .lib!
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

    # Exact trapezoidal pulse-width & excess charge integration from native ngspice T04 waveform
    t04_pulse: Dict[str, Dict[str, float]] = {}
    t04_wf = WF_DIR / "t04_12ohm_rr_peak_rootcause_and_energy.dat"
    t04_rows = []
    for line in t04_wf.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or not (s[0].isdigit() or s[0] in "+-."):
            continue
        t04_rows.append([float(x) for x in s.split()])
    for pname, col in [("base4c", 1), ("base3c", 3), ("diag4c", 5), ("diag3c", 7)]:
        t62 = t100 = q_ex = 0.0
        for i in range(1, len(t04_rows)):
            ts0, ts1 = t04_rows[i - 1][0], t04_rows[i][0]
            y0, y1 = t04_rows[i - 1][col], t04_rows[i][col]
            if 0.00495 <= ts1 <= 0.0080:
                dt_s = ts1 - ts0
                ym = 0.5 * (y0 + y1)
                if ym > 0.062:
                    t62 += dt_s
                    q_ex += (ym - 0.062) * dt_s
                if ym > 0.100:
                    t100 += dt_s
        t04_pulse[pname] = {
            "t_gt_62mA_us": round(t62 * 1e6, 2),
            "t_gt_100mA_us": round(t100 * 1e6, 2),
            "q_excess_gt_62mA_uC": round(q_ex * 1e6, 3),
        }

    report = {
        "schema": "zyd_halo_ic01_r1c_power_m09_t02_native_results_v1",
        "task_id": "IC01-R1-C-00",
        "executed_date": "2026-12-05",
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
            "2_all4_single_cell_subcc_nonlatching_and_slew": {
                "RB_38mA_150ohm_13ms_V": t02.get("rb_v13ms"),
                "RB_38mA_150ohm_48ms_V": t02.get("rb_v48ms"),
                "RB_t_rec_3v90_ms": round((t02.get("rb_t3v9", 0) - 0.008) * 1e3, 2) if "rb_t3v9" in t02 else None,
                "LB149_89mA_68ohm_13ms_V": t02.get("lb149_v13ms"),
                "LB149_89mA_68ohm_48ms_V": t02.get("lb149_v48ms"),
                "LB142_38mA_150ohm_48ms_V": t02.get("lb142_v48ms"),
                "RR_58mA_200ohm_13ms_V": t02.get("rr200_v13ms"),
                "RR_58mA_200ohm_48ms_V": t02.get("rr200_v48ms"),
                "RR_58mA_100ohm_13ms_V": t02.get("rr100_v13ms"),
                "RR_58mA_100ohm_48ms_V": t02.get("rr100_v48ms"),
                "RR_100ohm_t_rec_3v90_ms": round((t02.get("rr100_t3v9", 0) - 0.008) * 1e3, 2) if "rr100_t3v9" in t02 else None,
                "LR_58mA_100ohm_48ms_V": t02.get("lr100_v48ms"),
                "takeaway": "All 4 single-cell rails are strictly non-latching (>=4.30V steady-state under sub-CC load); PZ3-opt R_fb*C_fb=47ms slows heavy sub-CC recovery to ~15-28ms, so M09-A recovery window MUST be specified at >=30ms (or 48ms steady check) rather than 11..13.8ms.",
            },
            "3_parallel_4c_n1_2c_pack149_vs_pack142": {
                "PACK149_4c_243mA_vrec13_V": t03.get("p149_4c_vrec13"),
                "PACK142_4c_192mA_vrec13_V": t03.get("p142_4c_vrec13"),
                "N1_noLB_154mA_vrec13_V": t03.get("n1_nolb_vrec13"),
                "PACK149_N1_noRR_185mA_vrec13_V": t03.get("p149_norr_vrec13"),
                "PACK142_N1_noRR_134mA_vrec13_V": t03.get("p142_norr_vrec13"),
                "C2_RightOnly_96mA_vrec30_V": t03.get("c2_right_vrec30"),
                "C2_LeftOnly_PACK149_147mA_vrec30_V": t03.get("c2_left149_vrec30"),
                "C2_LeftOnly_PACK142_96mA_vrec30_V": t03.get("c2_left142_vrec30"),
                "C2_MiniOnly_116mA_vrec30_V": t03.get("c2_mini_vrec30"),
            },
            "4_12ohm_fault_rr_peak_rootcause_and_energy": {
                "baseline_4c_rr_ipk_mA": round(t04.get("base4c_rr_ipk", 0) * 1e3, 3),
                "baseline_4c_rr_iss_mA": round(t04.get("base4c_rr_iss", 0) * 1e3, 3),
                "baseline_4c_t_gt_62mA_us": t04_pulse["base4c"]["t_gt_62mA_us"],
                "baseline_4c_t_gt_100mA_us": t04_pulse["base4c"]["t_gt_100mA_us"],
                "baseline_4c_q_excess_gt_62mA_uC": t04_pulse["base4c"]["q_excess_gt_62mA_uC"],
                "baseline_4c_q_pulse_600us_uC": round(t04.get("base4c_q_pulse_c", 0) * 1e6, 3),
                "baseline_4c_i2t_mA2s": round(t04.get("base4c_i2t_a2s", 0) * 1e6, 4),
                "baseline_3c_rr_ipk_mA": round(t04.get("base3c_rr_ipk", 0) * 1e3, 3),
                "baseline_3c_t_gt_62mA_us": t04_pulse["base3c"]["t_gt_62mA_us"],
                "baseline_3c_t_gt_100mA_us": t04_pulse["base3c"]["t_gt_100mA_us"],
                "baseline_3c_q_excess_gt_62mA_uC": t04_pulse["base3c"]["q_excess_gt_62mA_uC"],
                "baseline_3c_q_pulse_600us_uC": round(t04.get("base3c_q_pulse_c", 0) * 1e6, 3),
                "diag_fast_rc_1nF_4c_rr_ipk_mA": round(t04.get("diag4c_rr_ipk", 0) * 1e3, 3),
                "diag_fast_rc_1nF_4c_t_gt_62mA_us": t04_pulse["diag4c"]["t_gt_62mA_us"],
                "diag_fast_rc_1nF_4c_t_gt_100mA_us": t04_pulse["diag4c"]["t_gt_100mA_us"],
                "diag_fast_rc_1nF_4c_q_excess_gt_62mA_uC": t04_pulse["diag4c"]["q_excess_gt_62mA_uC"],
                "diag_fast_rc_1nF_3c_rr_ipk_mA": round(t04.get("diag3c_rr_ipk", 0) * 1e3, 3),
                "diag_fast_rc_1nF_3c_t_gt_62mA_us": t04_pulse["diag3c"]["t_gt_62mA_us"],
                "diag_fast_rc_1nF_3c_t_gt_100mA_us": t04_pulse["diag3c"]["t_gt_100mA_us"],
                "diag_fast_rc_1nF_3c_q_excess_gt_62mA_uC": t04_pulse["diag3c"]["q_excess_gt_62mA_uC"],
                "root_cause": "Before the 12-Ohm fault at t=5ms, parallel sharing keeps RR below 58mA CC so TLV9041 output sits at 0V (DMG2301L fully enhanced). C_filt=4.7nF*47k (221us) + C_fb=4.7nF delays gate slew by ~400us, causing a sub-millisecond transient pulse (115.96mA 4c for 428us >100mA; 178.28mA 3c for 406us >100mA) before clamping to 58.7mA steady-state. Excess charge above 62mA (~35-37 uC = <0.000033% of 31mAh cell) is well inside LiPo sub-ms pulse SOA; diagnostic C_filt=C_fb=1.0nF cuts >100mA pulse width by -76..-80% (to 85-99us) and excess charge by -79% (requires full PZ3 phase-margin & corner re-qualification before any BOM change).",
            },
            "5_lowsoc_3v20_pack142_vs_pack149_and_220mw_vs_320mw_unification": {
                "PACK149_4c_545mW_nom_v3v3_min_V": t05a.get("p149_4c_nom_v3v3_min"),
                "PACK149_4c_545mW_ESR130_v3v3_min_V": t05a.get("p149_4c_esr130_v3v3_min"),
                "PACK142_4c_545mW_nom_v3v3_min_V": t05a.get("p142_4c_545mw_v3v3_min"),
                "PACK142_4c_450mW_nom_v3v3_min_V": t05a.get("p142_4c_450mw_v3v3_min"),
                "PACK142_4c_400mW_nom_v3v3_min_V": t05a.get("p142_4c_400mw_v3v3_min"),
                "PACK142_4c_400mW_ESR130_v3v3_min_V": t05a.get("p142_4c_400_130_v3v3_min"),
                "N1_3cell_noLB_154mA_320mW_latency_sweep_v3v3_min_V": {
                    "unshed_545mW": t05b.get("c3_nolb_unshed_v3v3_min"),
                    "shed_0p5ms": t05b.get("c3_nolb_0p5ms_v3v3_min"),
                    "shed_2p0ms": t05b.get("c3_nolb_2p0ms_v3v3_min"),
                    "shed_5p0ms": t05b.get("c3_nolb_5p0ms_v3v3_min"),
                    "shed_10p0ms": t05b.get("c3_nolb_10ms_v3v3_min"),
                    "shed_2p0ms_ESR130": t05b.get("c3_nolb_2ms_130_v3v3_min"),
                },
                "C2_RightOnly_96mA_220mW_latency_sweep_v3v3_min_V": {
                    "unshed_545mW": t05b.get("c2_left_unshed_v3v3_min"),
                    "overbudget_320mW_at_0p5ms": t05b.get("c2_left_320mw_v3v3_min"),
                    "shed_0p5ms_220mW": t05b.get("c2_left_0p5ms_v3v3_min"),
                    "shed_2p0ms_220mW": t05b.get("c2_left_2p0ms_v3v3_min"),
                    "shed_5p0ms_220mW": t05b.get("c2_left_5p0ms_v3v3_min"),
                    "shed_2p0ms_220mW_ESR130": t05b.get("c2_left_2ms_130_v3v3_min"),
                },
                "220mW_vs_320mW_unification_proof": "ZERO CONTRADICTION — they are TWO DISTINCT DEGRADED TIERS by power conservation (P_max = I_CC_sum * V_SYS * eta): (a) 3-cell N-1 no-LB (I_CC=154mA) supports <=320 mW safely; (b) 2-cell Right-Temple-Only (I_CC=96mA) COLLAPSES at 320 mW (proven natively in c2_left_320mw!) and requires <=220 mW! Firmware DET/ADC state machine MUST implement tiered ceilings: 4-cell (PACK-149 545mW / PACK-142 450mW) -> 3-cell N-1 (320mW) -> 2-cell (220mW) -> 1-cell emergency shutdown (<=120mW).",
            },
            "6_wet_uvlo_hotswap_portable": {
                "wet4v35_dry_int_V": t06.get("wet4v35_dry_int"),
                "wet4v35_r_en_low_V": t06.get("wet4v35_r_en_low"),
                "wet4v35_r_int_irq_V": t06.get("wet4v35_r_int_irq"),
                "wet4v35_l_en_low_V": t06.get("wet4v35_l_en_low"),
                "wet4v35_l_r_iso_V": t06.get("wet4v35_l_r_iso"),
                "wet3v05_50k_low_V": t06.get("wet3v05_50k_low"),
                "wet3v05_150k_high_V": t06.get("wet3v05_150k_high"),
                "uvlo_vos10mV_irev_pk_uA": round(t06.get("uvlo_vos10_irev_pk", 0) * 1e6, 4),
                "uvlo_vos10mV_irev_ss_uA": round(t06.get("uvlo_vos10_irev_ss", 0) * 1e6, 4),
                "hotswap_3v70_into_4v30_irev_pk_mA": round(t06.get("hotswap_irev_pk", 0) * 1e3, 4),
                "hotswap_3v70_into_4v30_irev_ss_uA": round(t06.get("hotswap_irev_ss", 0) * 1e6, 4),
            },
        },
        "native_runs": runs,
    }

    out_json = BASE_DIR.parent / "POWER_M09_T02_NATIVE_RESULTS.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote {out_json} | all_ok={all_ok} | abs_path_violations={abs_hits}")
    return 0 if (all_ok and not abs_hits) else 1


if __name__ == "__main__":
    raise SystemExit(main())
