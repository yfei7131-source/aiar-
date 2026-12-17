#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3 — Reproducible PZ3-opt Multi-Corner Solver (Native ngspice 42).

Fixes R6-R2 silent missing-sample zero-default bug:
- Uses unquoted relative `wrdata wave.txt` inside cwd so ngspice always emits waveform data.
- Enforces strict sample count (>= 50) and time-window coverage (>= 95% of [5.5ms, 7.8ms]).
- Missing or truncated waveform fails explicitly (`tail_std_mA: null`, `status: FAIL_INSUFFICIENT_SAMPLES`).
- Uses R6-R3 rectified `FAST_IDEAL_DIODE_R6R3` (MCP6566T-E/LT + MMDT3906V-7 active reverse turn-off).
- Includes step-halving convergence verification (`TMAX=5us` vs `TMAX=2.5us`) on Nominal & C0G Worst-All corners.

GOVERNANCE: NOT FROZEN / NOT FOR FAB
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List

LIB_REL = Path(__file__).resolve().parent.parent / "lib" / "halo_real_devices_r6r3.lib"

CORNER_TEMPLATE = """* ZYD HALO R6-R3 Reproducible PZ3-opt Corner: {name}
.include {lib_path}
.option method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 gmin=1e-9 itl1=400 itl4=250

.subckt HALO_BR_SOLVE vbat_sw vbus vref_in gnd PARAMS: RSENSE={rsense} RCSA={rcsa} CFILT={cfilt} RREF={rref} CFB={cfb} CBOOT={cboot} BF_PNP={bf} VTO_PM={vto} GM_OP={gm}
R_shunt vbat_sw csa_in {{RSENSE}}
X_csa   vbat_sw csa_in csa_out vbat_sw gnd SGM8199A2_R6R1 PARAMS: VOS=0.0
R_csa   csa_out err_inp {{RCSA}}
C_filt  err_inp gnd     {{CFILT}}
R_ref   vref_in err_inm {{RREF}}
C_fb    op_out  err_inm {{CFB}}
R_fb    op_out  err_inm 10Meg
D_esdp_hi err_inp vbat_sw D_ESD_S
D_esdp_lo gnd err_inp D_ESD_S
D_esdm_hi err_inm vbat_sw D_ESD_S
D_esdm_lo gnd err_inm D_ESD_S
B_gm  gnd n_int I={{GM_OP * tanh((V(err_inp) - V(err_inm)) / 0.091)}}
R_dc  n_int gnd 50Meg
C_dom n_int gnd 100p
D_hi  n_int vbat_sw D_CLAMP_S
D_lo  gnd n_int D_CLAMP_S
B_buf out_i gnd V={{min(max(0.0, V(vbat_sw)), max(0.0, V(n_int)))}}
R_o   out_i op_out 60
R_ob  op_out gnd 10Meg
R_g     op_out  gate_lim 4.7k
R_gs    csa_in  gate_lim 100k
C_boot  hp_node gnd     {{CBOOT}}
D_dis   hp_node csa_in  D_BAT54WS_S
R_b1    hp_b1   hp_node 150k
R_b2    hp_b2   hp_node 150k
R_eb1   csa_in  hp_b1   2.2Meg
R_eb2   csa_in  hp_b2   2.2Meg
Q_hp1   gate_lim hp_b1  csa_in Q_PNP_S
Q_hp2   err_inp  hp_b2  csa_in Q_PNP_S
M1 d_int g_int s_int s_int PMOS_S W=12m L=1u
Rd drain d_int 0.038
Rs csa_in s_int 0.038
Rg gate_lim g_int 5.0
Cgs g_int s_int 430p
Cgd g_int d_int 45p
Cds d_int s_int 60p
Dbody d_int s_int D_BODY_S
X_diode drain vbus gnd FAST_IDEAL_DIODE_R6R3 PARAMS: VOS_CMP=0.0
.model D_BAT54WS_S D(Is=8e-8 N=1.06 Rs=1.8 Cjo=6p Tt=2n)
.model D_CLAMP_S   D(Is=1e-12 N=0.5 Rs=10)
.model D_ESD_S     D(Is=1e-12 N=1.05 Rs=25)
.model D_BODY_S    D(Is=1e-11 N=1.08 Rs=0.12 Cjo=45p Tt=25n)
.model PMOS_S      PMOS(Level=1 Vto={{VTO_PM}} Kp=4.8e-4 Lambda=0.025)
.model Q_PNP_S     PNP(Is=1.41f Bf={{BF_PNP}} Br=4.0 Vaf=18.7 Ikf=0.08 Ise=1.8e-14 Ne=1.5 Rb=10 Rc=2.5 Re=0.5 Cje=8p Cjc=4.5p Tf=0.6n Tr=50n)
.ends HALO_BR_SOLVE

V_REF  n_vref 0 DC 1.250
V_BAT  n_oc   0 DC 4.35
R_CELL n_oc   vbat 0.620
X_LIM  vbat   vout n_vref 0 HALO_BR_SOLVE
C_OUT  vout   0 47u
R_LD0  vout   0 {r_ld0}
V_SW1  c1 0 PWL(0 0 1.99m 0 2.01m 5 7.99m 5 8.01m 0 18m 0)
S_LD1  vout n_r1 c1 0 SW_S
R_LD1  n_r1 0 {r_ld1}
V_SW2  c2 0 PWL(0 0 4.99m 0 5.01m 5 7.99m 5 8.01m 0 18m 0)
S_LD2  vout n_r2 c2 0 SW_S
R_LD2  n_r2 0 12
.model SW_S SW(Ron=0.1 Roff=10Meg Vt=2.5 Vh=0.2)

.tran {tstep} 18m 0 {tmax}
.control
set wr_vecnames
run
let i_bat = -i(V_BAT)
wrdata wave.txt i_bat v(vout)
meas tran i_pk_step MAX i_bat   from=0 to=8m
meas tran i_ss_ovl  AVG i_bat   from=5.5m to=7.8m
meas tran i_pk_rec  MAX i_bat   from=8.0m to=18m
meas tran vout_rec  AVG v(vout) from=15m to=17.8m
quit
.endc
.end
"""

MIN_SAMPLES = 50
WIN_T0 = 5.5e-3
WIN_T1 = 7.8e-3
MIN_COVERAGE = 0.95


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def run_ngspice_corner(cfg: Dict) -> Dict:
    native_ng = shutil.which("ngspice")
    use_wsl = (native_ng is None and os.name == "nt")

    with tempfile.TemporaryDirectory(prefix="pz3_r6r3_") as td:
        td_p = Path(td)
        cir_p = td_p / "corner.cir"
        wav_p = td_p / "wave.txt"
        lib_copy = td_p / "halo_real_devices_r6r3.lib"
        shutil.copy2(LIB_REL, lib_copy)

        cir_txt = CORNER_TEMPLATE.format(lib_path="halo_real_devices_r6r3.lib", **cfg)
        cir_p.write_text(cir_txt, encoding="utf-8")

        if use_wsl:
            td_wsl = win_to_wsl(td_p)
            proc = subprocess.run(
                ["wsl", "-d", "Ubuntu-24.04", "-e", "bash", "-lc", f'cd "{td_wsl}" && ngspice -b corner.cir'],
                capture_output=True,
            )
        else:
            proc = subprocess.run([native_ng, "-b", "corner.cir"], cwd=str(td_p), capture_output=True)

        out_txt = proc.stdout.decode("utf-8", errors="replace")
        meas: Dict[str, float] = {}
        for m in re.finditer(r"^\s*([a-z0-9_]+)\s*=\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", out_txt, re.M):
            meas[m.group(1)] = float(m.group(2))

        # Strict waveform verification — NEVER default missing samples to 0.0!
        tail_t: List[float] = []
        tail_vals: List[float] = []
        total_rows = 0
        if wav_p.exists():
            for ln in wav_p.read_text(encoding="utf-8", errors="ignore").splitlines()[1:]:
                ps = ln.split()
                if len(ps) >= 2:
                    try:
                        t_s, ib_a = float(ps[0]), float(ps[1])
                        total_rows += 1
                        if WIN_T0 <= t_s <= WIN_T1:
                            tail_t.append(t_s)
                            tail_vals.append(ib_a * 1e3)
                    except ValueError:
                        pass

        sample_ok = False
        coverage = 0.0
        tail_std = None
        if len(tail_vals) >= MIN_SAMPLES:
            span = max(tail_t) - min(tail_t)
            coverage = span / (WIN_T1 - WIN_T0)
            if coverage >= MIN_COVERAGE:
                sample_ok = True
                mu = sum(tail_vals) / len(tail_vals)
                tail_std = math.sqrt(sum((x - mu) ** 2 for x in tail_vals) / len(tail_vals))

        i_pk = meas.get("i_pk_step")
        i_ss = meas.get("i_ss_ovl")
        i_rec = meas.get("i_pk_rec")
        v_rec = meas.get("vout_rec")

        i_nom = (1.250 / (100.0 * cfg["rsense"])) * 1e3
        pk_lim = cfg["pk_limit_mA"]

        if (not sample_ok) or any(v is None for v in (i_pk, i_ss, i_rec, v_rec)):
            passed = False
            status = "FAIL_INSUFFICIENT_SAMPLES" if not sample_ok else "FAIL_MISSING_MEAS"
        else:
            i_pk_mA = i_pk * 1e3
            i_ss_mA = i_ss * 1e3
            i_rec_mA = i_rec * 1e3
            passed = (
                (proc.returncode == 0)
                and (i_pk_mA <= pk_lim)
                and (i_rec_mA <= pk_lim)
                and (0.85 * i_nom <= i_ss_mA <= 1.15 * i_nom)
                and (tail_std is not None and tail_std <= 1.0)
                and (v_rec >= 3.90)
            )
            status = "PASS" if passed else "FAIL"

        return {
            "corner": cfg["name"],
            "tstep": cfg["tstep"],
            "tmax": cfg["tmax"],
            "exit_code": proc.returncode,
            "rsense_ohm": cfg["rsense"],
            "i_nom_target_mA": round(i_nom, 2),
            "i_pk_step_mA": round(i_pk * 1e3, 4) if i_pk is not None else None,
            "i_ss_ovl_mA": round(i_ss * 1e3, 4) if i_ss is not None else None,
            "i_pk_rec_mA": round(i_rec * 1e3, 4) if i_rec is not None else None,
            "tail_std_mA": round(tail_std, 6) if tail_std is not None else None,
            "vout_rec_V": round(v_rec, 5) if v_rec is not None else None,
            "pk_limit_mA": pk_lim,
            "waveform_total_rows": total_rows,
            "window_sample_count": len(tail_vals),
            "window_t_start_ms": round(min(tail_t) * 1e3, 4) if tail_t else None,
            "window_t_end_ms": round(max(tail_t) * 1e3, 4) if tail_t else None,
            "window_coverage_pct": round(coverage * 100.0, 2),
            "status": status,
            "pass": bool(passed),
        }


def main() -> int:
    base_kw = dict(
        rsense=0.215, rcsa="47k", cfilt="4.7n", rref="47k", cfb="4.7n",
        cboot="330p", bf=180, vto=-0.92, gm="20u", r_ld0=200, r_ld1=58,
        pk_limit_mA=100.0, tstep="2u", tmax="5u",
    )
    corner_specs = [
        dict(base_kw, name="01_Nominal_RR (4.7nF C0G, Bf=180, SR=0.20, Vth=-0.92)"),
        dict(base_kw, name="02_R6R3_C0G_Plus7 (Cfilt+7%, Cfb-7%, Rref-1%)", cfilt="5.029n", cfb="4.371n", rref="46.53k"),
        dict(base_kw, name="03_R6R3_C0G_Minus7 (Cfilt-7%, Cfb+7%, Rref+1%)", cfilt="4.371n", cfb="5.029n", rref="47.47k"),
        dict(base_kw, name="04_R6R3_C0G_WorstAll (C0G+/-7%, Bf=60, Cb-5%, SR=0.12, Vth=-0.45)", cfilt="4.371n", cfb="5.029n", rref="47.47k", bf=60, cboot="313.5p", gm="12u", vto=-0.45),
        dict(base_kw, name="05_Legacy_Mismatch_Plus20 (Cfilt+20%, Cfb-20%)", cfilt="5.64n", cfb="3.76n"),
        dict(base_kw, name="06_Legacy_Mismatch_Minus20 (Cfilt-20%, Cfb+20%)", cfilt="3.76n", cfb="5.64n"),
        dict(base_kw, name="07_Legacy_PZ_Extreme (-30% Cfilt, +30% Cfb, +5% Rref)", cfilt="3.29n", cfb="6.11n", rref="49.35k"),
        dict(base_kw, name="08_Legacy_Worst_All (Bf=60, Cb-20%, SR=0.12, Vth=-0.45, +/-20%)", bf=60, cboot="264p", gm="12u", vto=-0.45, cfilt="3.76n", cfb="5.64n"),
        dict(base_kw, name="09_Branch_RB_C0G_WC (Rs=0.330, C0G-7%/+7%)", rsense=0.330, cfilt="4.371n", cfb="5.029n", r_ld0=220, r_ld1=82, pk_limit_mA=100.0),
        dict(base_kw, name="10_Branch_LB_C0G_WC (Rs=0.140, C0G-7%/+7%)", rsense=0.140, cfilt="4.371n", cfb="5.029n", r_ld0=200, r_ld1=38, pk_limit_mA=150.0),
    ]
    step_half_specs = [
        dict(corner_specs[0], name="SH01_Nominal_RR_TMAX2p5u", tstep="1u", tmax="2.5u"),
        dict(corner_specs[3], name="SH04_C0G_WorstAll_TMAX2p5u", tstep="1u", tmax="2.5u"),
    ]

    results = [run_ngspice_corner(c) for c in corner_specs]
    sh_results = [run_ngspice_corner(c) for c in step_half_specs]

    conv_pairs = []
    for base_r, sh_r in ((results[0], sh_results[0]), (results[3], sh_results[1])):
        d_pk = abs(base_r["i_pk_step_mA"] - sh_r["i_pk_step_mA"]) if (base_r["i_pk_step_mA"] and sh_r["i_pk_step_mA"]) else None
        d_ss = abs(base_r["i_ss_ovl_mA"] - sh_r["i_ss_ovl_mA"]) if (base_r["i_ss_ovl_mA"] and sh_r["i_ss_ovl_mA"]) else None
        d_vr = abs(base_r["vout_rec_V"] - sh_r["vout_rec_V"]) if (base_r["vout_rec_V"] and sh_r["vout_rec_V"]) else None
        conv_pairs.append({
            "base_corner": base_r["corner"],
            "step_halved_corner": sh_r["corner"],
            "base_tmax": base_r["tmax"],
            "fine_tmax": sh_r["tmax"],
            "delta_i_pk_step_mA": round(d_pk, 5) if d_pk is not None else None,
            "delta_i_ss_ovl_mA": round(d_ss, 5) if d_ss is not None else None,
            "delta_vout_rec_V": round(d_vr, 6) if d_vr is not None else None,
            "base_tail_std_mA": base_r["tail_std_mA"],
            "fine_tail_std_mA": sh_r["tail_std_mA"],
            "converged": (d_pk is not None and d_pk < 0.5 and d_ss < 0.1 and d_vr < 0.005),
        })

    summary = {
        "solver": "Native ngspice 42 Reproducible Multi-Corner Verification (R6-R3: No Zero-Default + Step-Halving)",
        "bug_fixed_from_r6r2": "Removed quoted wrdata path and missing-sample tail_std=0.0 default; requires >=50 samples and >=95% coverage of [5.5ms, 7.8ms].",
        "ideal_diode_subckt": "FAST_IDEAL_DIODE_R6R3 (MCP6566T-E/LT Open-Drain + MMDT3946-7-F/V Complementary One-Shot Active Turn-Off)",
        "sampling_window_ms": [5.5, 7.8],
        "min_samples_required": MIN_SAMPLES,
        "min_window_coverage_pct": MIN_COVERAGE * 100.0,
        "all_corners_pass": all(r["pass"] for r in results) and all(r["pass"] for r in sh_results),
        "pass_count": sum(1 for r in results if r["pass"]),
        "total_corners": len(results),
        "step_halving_convergence": conv_pairs,
        "corners": results,
        "step_halved_runs": sh_results,
    }
    out_p = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parent.parent / "raw_outputs" / "r6r3_pz3_opt_corners_solved.json"
    )
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"PZ3-opt R6-R3: {summary['pass_count']}/{summary['total_corners']} PASS, step-halving converged={all(c['converged'] for c in conv_pairs)}")
    return 0 if summary["all_corners_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
