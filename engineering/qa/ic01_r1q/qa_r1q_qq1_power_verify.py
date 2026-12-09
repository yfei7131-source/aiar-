#!/usr/bin/env python3
"""
IC01-R1-Q-01 | QQ1 Independent Native ngspice-42 Verification of Fixed R1-P Power (13c8d364)
============================================================================================
Re-runs fixed R1-P P02/P03/P04 netlists natively in isolated /tmp/qa_r1q_spice/ (ZERO reuse
of MASTER waveforms), independently integrates full-resolution & archived-cadence energy
residuals, verifies R1-O 276uJ fix & physical vs historical collapse zones, and conducts
a dedicated physics probe of R1P-GPT-HW-01 (215mW dual-battery DET_L Route B 1.055V anomaly).
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import time
from typing import Any, Dict, List, Tuple

MASTER_PV = pathlib.Path(
    "/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_q_verify/"
    "master_r1p/engineering/master_r5_r6_r3/ic01_r1p_closure/power_validation"
)
WORK = pathlib.Path("/tmp/qa_r1q_spice")
OUT_JSON = pathlib.Path(
    "/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_q_verify/qq1_power_r1p_ngspice_results.json"
)
MEAS_RE = re.compile(r"^([a-zA-Z0-9_]+)\s*=\s*([+-]?[0-9]+\.?[0-9]*(?:[eE][+-]?[0-9]+)?)", re.M)


def parse_meas(log_text: str) -> Dict[str, float]:
    return {m.group(1): float(m.group(2)) for m in MEAS_RE.finditer(log_text)}


def run_ngspice(cir_path: pathlib.Path, timeout: int = 600) -> Tuple[int, str, float]:
    t0 = time.time()
    r = subprocess.run(
        ["ngspice", "-b", cir_path.name],
        cwd=cir_path.parent,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return r.returncode, (r.stdout + "\n" + r.stderr), round(time.time() - t0, 2)


def rewrite_wrdata(cir_text: str, wf_dir: pathlib.Path) -> Tuple[str, pathlib.Path | None]:
    out_lines = []
    wf_target: pathlib.Path | None = None
    for ln in cir_text.splitlines():
        if ln.strip().startswith("wrdata "):
            parts = ln.strip().split()
            fname = pathlib.Path(parts[1]).name
            wf_target = wf_dir / fname
            out_lines.append(f"wrdata {wf_target} " + " ".join(parts[2:]))
        else:
            out_lines.append(ln)
    return "\n".join(out_lines) + "\n", wf_target


def parse_wrdata(path: pathlib.Path, n_cols: int) -> Tuple[List[float], List[List[float]]]:
    ts: List[float] = []
    cols: List[List[float]] = [[] for _ in range(n_cols)]
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for ln in f:
            ps = ln.strip().split()
            if len(ps) < 2 * n_cols:
                continue
            try:
                t = float(ps[0])
                vals = [float(ps[2 * i + 1]) for i in range(n_cols)]
            except ValueError:
                continue
            ts.append(t)
            for i, v in enumerate(vals):
                cols[i].append(v)
    return ts, cols


def interp_at(ts: List[float], ys: List[float], t_target: float) -> float:
    if t_target <= ts[0]:
        return ys[0]
    if t_target >= ts[-1]:
        return ys[-1]
    lo, hi = 0, len(ts) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ts[mid] <= t_target:
            lo = mid
        else:
            hi = mid
    frac = (t_target - ts[lo]) / max(1e-18, ts[hi] - ts[lo])
    return ys[lo] + frac * (ys[hi] - ys[lo])


def trapz_win(ts: List[float], ys: List[float], t0: float, t1: float) -> float:
    y0, y1 = interp_at(ts, ys, t0), interp_at(ts, ys, t1)
    pts_t, pts_y = [t0], [y0]
    for t, y in zip(ts, ys):
        if t0 < t < t1:
            pts_t.append(t)
            pts_y.append(y)
    pts_t.append(t1)
    pts_y.append(y1)
    acc = 0.0
    for i in range(len(pts_t) - 1):
        acc += 0.5 * (pts_y[i] + pts_y[i + 1]) * (pts_t[i + 1] - pts_t[i])
    return acc


def integrate_p04(ts: List[float], cols: List[List[float]], t_switch_ms: float = 30.0, t_end_ms: float = 550.0) -> Dict[str, Any]:
    v3, vb, irb, pin_b, pin_r, pld, pl_pas, pl_cnv, p4br, po02, est_top, est_int = cols
    idx30 = [i for i, t in enumerate(ts) if t >= t_switch_ms * 1e-3]
    min_i = min(idx30, key=lambda i: v3[i])
    tail = [v3[i] for i, t in enumerate(ts) if t >= (t_end_ms - 10.0) * 1e-3]
    drift_mv = round((tail[-1] - tail[0]) * 1e3, 4) if len(tail) >= 2 else 999.0
    p2p_mv = round((max(tail) - min(tail)) * 1e3, 4) if tail else 999.0

    def win(t0_ms: float, t1_ms: float) -> Dict[str, Any]:
        t0, t1 = t0_ms * 1e-3, t1_ms * 1e-3
        e_in_b = trapz_win(ts, pin_b, t0, t1) * 1e3
        e_in_r = trapz_win(ts, pin_r, t0, t1) * 1e3
        e_in = e_in_b + e_in_r
        e_ld = trapz_win(ts, pld, t0, t1) * 1e3
        e_pas = trapz_win(ts, pl_pas, t0, t1) * 1e3
        e_cnv = trapz_win(ts, pl_cnv, t0, t1) * 1e3
        e_4br = trapz_win(ts, p4br, t0, t1) * 1e3
        e_o02 = trapz_win(ts, po02, t0, t1) * 1e3
        de_top = (interp_at(ts, est_top, t1) - interp_at(ts, est_top, t0)) * 1e3
        de_int = (interp_at(ts, est_int, t1) - interp_at(ts, est_int, t0)) * 1e3
        e_rhs = e_ld + e_pas + e_cnv + ((e_4br + e_o02) - de_int) + de_top + de_int
        res_uj = (e_in - e_rhs) * 1e3
        res_pct = (res_uj / (e_in * 1e3) * 100.0) if abs(e_in) > 1e-9 else 0.0
        dt_s = t1 - t0
        return {
            "E_in_batt_mJ": round(e_in_b, 6),
            "E_in_refs_mJ": round(e_in_r, 6),
            "E_in_total_mJ": round(e_in, 6),
            "E_load_mJ": round(e_ld, 6),
            "E_rhs_mJ": round(e_rhs, 6),
            "dE_storage_all_mJ": round(de_top + de_int, 6),
            "independent_residual_uJ": round(res_uj, 4),
            "independent_residual_pct": round(res_pct, 5),
            "avg_I_rb_mA": round(trapz_win(ts, irb, t0, t1) / dt_s * 1e3, 3),
        }

    return {
        "samples": len(ts),
        "actual_dwell_ms": round(ts[-1] * 1e3 - t_switch_ms, 3),
        "v3v3_min_V": round(v3[min_i], 6),
        "t_at_min_ms": round(ts[min_i] * 1e3, 4),
        "v3v3_end_V": round(v3[-1], 6),
        "vbus_end_V": round(vb[-1], 6),
        "trailing_10ms_drift_mV": drift_mv,
        "trailing_10ms_p2p_mV": p2p_mv,
        "settled": bool(abs(drift_mv) < 0.5 and p2p_mv < 1.0 and v3[min_i] >= 2.80),
        "full_dwell_30_to_end": win(t_switch_ms, t_end_ms),
    }


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK)
    for sub in ("lib", "netlists", "logs", "waveforms"):
        (WORK / sub).mkdir(parents=True, exist_ok=True)
    for f in (MASTER_PV / "lib").glob("*.lib"):
        shutil.copy2(f, WORK / "lib" / f.name)

    ver = subprocess.run(["ngspice", "--version"], capture_output=True, text=True).stdout.splitlines()[1].strip()
    out: Dict[str, Any] = {
        "simulator": ver,
        "pinned_master_r1p_commit": "13c8d364d962dbe37cff7a5887899bc1a93ff032",
        "p02_repro": {},
        "p03_repro": {},
        "p04_repro": {},
        "qa_215mw_detl_anomaly_probe": {},
    }

    # 1) P02 Repro (11 netlists)
    p02_list = [
        "p02_fwd_c2_80ns_40mA.cir",
        "p02_fwd_c2_80ns_100mA.cir",
        "p02_fwd_c2_80ns_250mA.cir",
        "p02_step_c2_80ns.cir",
        "p02_tpd_sweep_24mV_us.cir",
        "p02_tpd_sweep_50mV_us.cir",
        "p02_c2_80ns_full_temp_0C.cir",
        "p02_c2_80ns_full_temp_27C.cir",
        "p02_c2_80ns_full_temp_60C.cir",
        "p02_dual_shared_vcc_ccf_tb7.cir",
        "p02_4branch_quiescent_power_audit.cir",
    ]
    print(f"[1/4] Re-running {len(p02_list)} P02 netlists in native ngspice-42...", flush=True)
    for nm in p02_list:
        txt, wf = rewrite_wrdata((MASTER_PV / "netlists" / nm).read_text(encoding="utf-8"), WORK / "waveforms")
        dst = WORK / "netlists" / nm
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst, timeout=180)
        (WORK / "logs" / (dst.stem + ".log")).write_text(log, encoding="utf-8")
        out["p02_repro"][nm] = {"rc": rc, "elapsed_s": el, "meas": parse_meas(log)}
        print(f"  {nm:40s} rc={rc} el={el:5.2f}s meas={len(out['p02_repro'][nm]['meas'])}", flush=True)

    # 2) P03 Repro (4 netlists)
    p03_list = [
        "p03_1_por_vpor_det_slow.cir",
        "p03_2_d1_d7_regression.cir",
        "p03_3_df1_df9_regression.cir",
        "p03_4_cmrr_regression.cir",
    ]
    print(f"[2/4] Re-running {len(p03_list)} P03 netlists in native ngspice-42...", flush=True)
    for nm in p03_list:
        txt, wf = rewrite_wrdata((MASTER_PV / "netlists" / nm).read_text(encoding="utf-8"), WORK / "waveforms")
        dst = WORK / "netlists" / nm
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst, timeout=180)
        (WORK / "logs" / (dst.stem + ".log")).write_text(log, encoding="utf-8")
        out["p03_repro"][nm] = {"rc": rc, "elapsed_s": el, "meas": parse_meas(log)}
        print(f"  {nm:40s} rc={rc} el={el:5.2f}s meas={len(out['p03_repro'][nm]['meas'])}", flush=True)

    # 3) P04 Repro (11 core netlists: root-cause diag, A100 5us/2us, B80 5us, 215mW detl A/B, phys & hist collapses)
    p04_list = [
        "p04_diag_r1o_276uJ_rootcause.cir",
        "p04_route_a_100mw_5us_520ms.cir",
        "p04_route_b_80mw_5us_520ms.cir",
        "p04_diag_route_a_100mw_2us.cir",
        "p04_reg_detl_10us_route_a.cir",
        "p04_reg_detl_10us_route_b.cir",
        "p04_phys_route_a_120mw_20us.cir",
        "p04_phys_route_a_180mw_m09.cir",
        "p04_phys_route_b_100mw_20us.cir",
        "p04_phys_route_b_180mw_m09.cir",
        "p04_hist_r1o_route_a_180mw.cir",
    ]
    print(f"[3/4] Re-running {len(p04_list)} P04 netlists in native ngspice-42...", flush=True)
    for nm in p04_list:
        txt, wf = rewrite_wrdata((MASTER_PV / "netlists" / nm).read_text(encoding="utf-8"), WORK / "waveforms")
        dst = WORK / "netlists" / nm
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst, timeout=600)
        (WORK / "logs" / (dst.stem + ".log")).write_text(log, encoding="utf-8")
        entry: Dict[str, Any] = {"rc": rc, "elapsed_s": el, "meas": parse_meas(log)}
        if wf and wf.exists():
            ts, cols = parse_wrdata(wf, 12)
            if ts:
                entry["full_res_energy"] = integrate_p04(ts, cols, 30.0, 550.0)
                # Also compute decimated archived-cadence residual (stride=4 for 5us, 10 for 2us) to verify full-res vs archived delta!
                if "5us" in nm or "2us" in nm:
                    stride = 10 if "2us" in nm else 4
                    kidx = [i for i, t in enumerate(ts) if i == 0 or i == len(ts) - 1 or t <= 0.035 or (i % stride == 0)]
                    ts_arc = [ts[i] for i in kidx]
                    cols_arc = [[c[i] for i in kidx] for c in cols]
                    entry["archived_cadence_energy"] = integrate_p04(ts_arc, cols_arc, 30.0, 550.0)
        out["p04_repro"][nm] = entry
        fe = entry.get("full_res_energy", {})
        print(
            f"  {nm:40s} rc={rc} el={el:6.2f}s v_min={fe.get('v3v3_min_V')}V "
            f"res_uJ={fe.get('full_dwell_30_to_end', {}).get('independent_residual_uJ')}",
            flush=True,
        )

    # 4) Dedicated QA Probe for R1P-GPT-HW-01 (215mW dual-battery DET_L Route A & Route B):
    #    Measures exact per-cell currents (I_rb, I_lb, I_rr, I_lr), V_3v3, V_bus, HW_SHED_N, OPT_EN, SDR, SDL,
    #    AND compares actual single-arm detach (RB+RR = 96.6mA ceiling) vs P04 netlist (RB+LB = 76.2mA ceiling)!
    print("[4/4] Running QA Probe: R1P-GPT-HW-01 215mW dual-battery DET_L Route A vs Route B diagnosis...", flush=True)
    detl_probe: Dict[str, Any] = {}
    for label, src_nm, swap_arm in (
        ("route_a_as_written_RB_LB_76p2mA", "p04_reg_detl_10us_route_a.cir", False),
        ("route_b_as_written_RB_LB_76p2mA", "p04_reg_detl_10us_route_b.cir", False),
        ("route_b_true_left_arm_detach_RB_RR_96p6mA", "p04_reg_detl_10us_route_b.cir", True),
    ):
        txt = (MASTER_PV / "netlists" / src_nm).read_text(encoding="utf-8")
        if swap_arm:
            # Keep RB+RR connected (right arm intact), disconnect LB+LR (left arm detached), V_dr stays 5V!
            txt = txt.replace("S_lb n_lbp n_lbsw c_on 0 SW_EX_P4", "S_lb n_lbp n_lbsw c_ex 0 SW_EX_P4")
            txt = txt.replace("S_rr n_rrp n_rrsw c_ex 0 SW_EX_P4", "S_rr n_rrp n_rrsw c_on 0 SW_EX_P4")
            txt = txt.replace("V_dr drsw 0 PWL(0 5 0.0299900 5 0.0300100 0 0.5500 0)", "V_dr drsw 0 DC 5")
        extra = """
let i_rb_p = -i(V_rb)
let i_lb_p = -i(V_lb)
let i_rr_p = -i(V_rr)
let i_lr_p = -i(V_lr)
let i_tot_p = i_rb_p + i_lb_p + i_rr_p + i_lr_p
meas tran q_v3_min    MIN v(v3v3)   from=30.0m to=550.0m
meas tran q_v3_end    FIND v(v3v3)  AT=550.0m
meas tran q_vbus_min  MIN v(vbus)   from=30.0m to=550.0m
meas tran q_vbus_end  FIND v(vbus)  AT=550.0m
meas tran q_irb_50    AVG i_rb_p    from=40.0m to=50.0m
meas tran q_ilb_50    AVG i_lb_p    from=40.0m to=50.0m
meas tran q_irr_50    AVG i_rr_p    from=40.0m to=50.0m
meas tran q_itot_50   AVG i_tot_p   from=40.0m to=50.0m
meas tran q_irb_540   AVG i_rb_p    from=530.0m to=545.0m
meas tran q_ilb_540   AVG i_lb_p    from=530.0m to=545.0m
meas tran q_irr_540   AVG i_rr_p    from=530.0m to=545.0m
meas tran q_itot_540  AVG i_tot_p   from=530.0m to=545.0m
meas tran q_hws_35    FIND v(hws)   AT=35.0m
meas tran q_opt_35    FIND v(opt)   AT=35.0m
meas tran q_sdr_35    FIND v(sdr)   AT=35.0m
meas tran q_p18loss   AVG p_loss_1v8 from=40.0m to=50.0m
quit
"""
        txt_p = re.sub(r"wrdata[^\n]*\nquit", extra.strip(), txt)
        p_cir = WORK / "netlists" / f"qa_qq1_215mw_{label}.cir"
        p_cir.write_text(txt_p, encoding="utf-8")
        rc, log, el = run_ngspice(p_cir, timeout=180)
        m = parse_meas(log)
        detl_probe[label] = {"rc": rc, "elapsed_s": el, "meas": m}
        print(
            f"  215mW {label:42s}: v3_min={m.get('q_v3_min')}V v3_end={m.get('q_v3_end')}V "
            f"itot_50={round(m.get('q_itot_50', 0)*1e3, 2)}mA p18loss={round(m.get('q_p18loss', 0)*1e3, 2)}mW",
            flush=True,
        )
    out["qa_215mw_detl_anomaly_probe"] = detl_probe

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("QQ1 COMPLETE! SAVED:", OUT_JSON, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
