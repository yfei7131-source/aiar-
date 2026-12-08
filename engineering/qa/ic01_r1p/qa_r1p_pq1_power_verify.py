#!/usr/bin/env python3
"""
IC01-R1-P-01 | PQ1 Independent Native ngspice-42 Verification of Fixed R1-O Power (de4ac840)
============================================================================================
Re-runs fixed R1-O O01/O02/O03 netlists in isolated /tmp/qa_r1p_spice/ (ZERO reuse of
MASTER waveforms; NEVER touches any MASTER/00/06 path), independently integrates energy
conservation from raw solver waveforms, and pinpoints the exact root cause of the Route A
2us (+276.58 uJ / +0.532 mW) residual anomaly.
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
    "/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_p_verify/"
    "master_r1o/engineering/master_r5_r6_r3/ic01_r1o_closure/power_validation"
)
WORK = pathlib.Path("/tmp/qa_r1p_spice")
OUT_JSON = pathlib.Path(
    "/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_p_verify/pq1_power_r1o_ngspice_results.json"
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
    y0 = interp_at(ts, ys, t0)
    y1 = interp_at(ts, ys, t1)
    pts_t = [t0]
    pts_y = [y0]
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


def analyze_o03_energy(wf_path: pathlib.Path, t_switch_ms: float = 30.0, t_end_ms: float = 550.0) -> Dict[str, Any]:
    ts, cols = parse_wrdata(wf_path, 12)
    if not ts:
        return {"error": "empty_waveform"}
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
        e_sub_diss = (e_4br + e_o02) - de_int
        e_rhs = e_ld + e_pas + e_cnv + e_sub_diss + de_top + de_int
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
        "late_steady_530_550ms": win(t_end_ms - 20.0, t_end_ms) if t_end_ms >= 550.0 else win(t_end_ms - 10.0, t_end_ms),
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
        "pinned_master_r1o_commit": "de4ac840a319fb5150e04a3e9730ec09775adf04",
        "o01_repro": {},
        "o02_repro": {},
        "o03_repro": {},
        "qa_independent_2us_residual_root_cause_probe": {},
    }

    # 1) O01 Repro (10 netlists)
    o01_list = [
        "o01_fwd_c1_80ns_40mA.cir",
        "o01_fwd_c1_80ns_100mA.cir",
        "o01_fwd_c1_80ns_250mA.cir",
        "o01_step_c1_80ns.cir",
        "o01_tpd_sweep_24mV_us.cir",
        "o01_tpd_sweep_50mV_us.cir",
        "o01_c1_80ns_full_temp_0C.cir",
        "o01_c1_80ns_full_temp_27C.cir",
        "o01_c1_80ns_full_temp_60C.cir",
        "o01_c1_80ns_iq_audit.cir",
    ]
    print(f"[1/4] Re-running {len(o01_list)} O01 netlists in native ngspice-42...", flush=True)
    for nm in o01_list:
        txt, wf = rewrite_wrdata((MASTER_PV / "netlists" / nm).read_text(encoding="utf-8"), WORK / "waveforms")
        dst = WORK / "netlists" / nm
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst, timeout=180)
        (WORK / "logs" / (dst.stem + ".log")).write_text(log, encoding="utf-8")
        entry: Dict[str, Any] = {"rc": rc, "elapsed_s": el, "meas": parse_meas(log)}
        if wf and wf.exists() and nm.startswith("o01_fwd_"):
            ts_f, cols_f = parse_wrdata(wf, 2)
            tail_vsd = [v for t, v in zip(ts_f, cols_f[0]) if t >= 0.002]
            tail_vg = [v for t, v in zip(ts_f, cols_f[1]) if t >= 0.002]
            if tail_vsd:
                entry["vsd_avg_mV"] = round(sum(tail_vsd) / len(tail_vsd) * 1e3, 3)
                entry["vgate_pp_V"] = round(max(tail_vg) - min(tail_vg), 4)
        out["o01_repro"][nm] = entry
        print(f"  {nm:36s} rc={rc} el={el:5.2f}s meas={len(entry['meas'])}", flush=True)

    # 2) O02 Repro (4 netlists)
    o02_list = [
        "o02_1_por_minmax_vpor_slowdroop.cir",
        "o02_2_d1_d7_regression.cir",
        "o02_3_df1_df9_regression.cir",
        "o02_4_cmrr_regression.cir",
    ]
    print(f"[2/4] Re-running {len(o02_list)} O02 netlists in native ngspice-42...", flush=True)
    for nm in o02_list:
        txt, wf = rewrite_wrdata((MASTER_PV / "netlists" / nm).read_text(encoding="utf-8"), WORK / "waveforms")
        dst = WORK / "netlists" / nm
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst, timeout=180)
        (WORK / "logs" / (dst.stem + ".log")).write_text(log, encoding="utf-8")
        out["o02_repro"][nm] = {"rc": rc, "elapsed_s": el, "meas": parse_meas(log)}
        print(f"  {nm:36s} rc={rc} el={el:5.2f}s meas={len(out['o02_repro'][nm]['meas'])}", flush=True)

    # 3) O03 Repro (8 core netlists including full 520ms 5us + detl + 120/180mW preserved FAILs)
    o03_list = [
        "o03_route_a_100mw_5us_520ms.cir",
        "o03_route_b_80mw_5us_520ms.cir",
        "o03_reg_detl_10us_route_a.cir",
        "o03_reg_detl_10us_route_b.cir",
        "o03_route_a_120mw_20us.cir",
        "o03_route_a_180mw_m09_20us.cir",
        "o03_route_b_100mw_20us.cir",
        "o03_route_b_180mw_m09_20us.cir",
    ]
    print(f"[3/4] Re-running {len(o03_list)} O03 netlists in native ngspice-42...", flush=True)
    for nm in o03_list:
        txt, wf = rewrite_wrdata((MASTER_PV / "netlists" / nm).read_text(encoding="utf-8"), WORK / "waveforms")
        dst = WORK / "netlists" / nm
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst, timeout=480)
        (WORK / "logs" / (dst.stem + ".log")).write_text(log, encoding="utf-8")
        t_end = 50.0 if "detl" in nm else 550.0
        en = analyze_o03_energy(wf, 30.0, t_end) if wf and wf.exists() else {"error": "no_wf"}
        out["o03_repro"][nm] = {"rc": rc, "elapsed_s": el, "energy": en}
        print(
            f"  {nm:36s} rc={rc} el={el:6.2f}s v_min={en.get('v3v3_min_V')}V "
            f"res_uJ={en.get('full_dwell_30_to_end', {}).get('independent_residual_uJ')}",
            flush=True,
        )

    # 4) Independent QA Probe: Pinpoint Route A 2us (+276.58 uJ / +0.532 mW) Residual Root Cause!
    #    Run 30..100ms at 2us (70ms dwell, fast ~45s) WITH direct port-vs-equation breakdown for X_bk (3V3) vs X_bk18 (1V8)!
    print("[4/4] Running QA Probe: Route A 2us port-vs-equation breakdown (pinpointing +276.58 uJ residual)...", flush=True)
    base_2u = (MASTER_PV / "netlists/o03_diag_route_a_100mw_2us.cir").read_text(encoding="utf-8")
    p_cir = WORK / "netlists/qa_pq1_2us_residual_probe.cir"
    p_wf = WORK / "waveforms/qa_pq1_2us_probe.dat"
    t2 = re.sub(r"\.tran\s+2u\s+550\.0m\s+29\.5m\s+2u", ".tran 2u 100.0m 29.5m 2u", base_2u)
    extra_probe = f"""
let p_bk3_port  = v(vbus)*i(V_ibk3) - v(sw)*i(L_1)
let p_bk18_port = v(v18in)*i(V_i18in) - v(sw18)*i(L_18)
let p_bk3_err   = p_bk3_port - p_loss_bk3
let p_bk18_err  = p_bk18_port - p_loss_1v8
let p_tot_res   = p_in_tot - (p_load_eff + p_loss_passives + p_loss_conv + p_4br_port + p_o02_port)
meas tran q2u_res_avg    AVG p_tot_res  from=70.0m to=95.0m
meas tran q2u_bk3_err    AVG p_bk3_err  from=70.0m to=95.0m
meas tran q2u_bk18_err   AVG p_bk18_err from=70.0m to=95.0m
meas tran q2u_bk3_port   AVG p_bk3_port from=70.0m to=95.0m
meas tran q2u_bk3_eq     AVG p_loss_bk3 from=70.0m to=95.0m
meas tran q2u_bk18_port  AVG p_bk18_port from=70.0m to=95.0m
meas tran q2u_bk18_eq    AVG p_loss_1v8 from=70.0m to=95.0m
meas tran q2u_dm_avg     AVG v(dm)      from=70.0m to=95.0m
meas tran q2u_dm18_avg   AVG v(dm18)    from=70.0m to=95.0m
meas tran q2u_v3_pp      PP  v(v3v3)    from=70.0m to=95.0m
meas tran q2u_v18_pp     PP  v(v1v8)    from=70.0m to=95.0m
meas tran q2u_vbus_pp    PP  v(vbus)    from=70.0m to=95.0m
wrdata {p_wf} v(v3v3) v(vbus) i_rb p_in_batt p_in_refs p_load_eff p_loss_passives p_loss_conv p_4br_port p_o02_port e_stor_top e_stor_int
quit
"""
    t2 = re.sub(r"wrdata[^\n]*\nquit", extra_probe.strip(), t2)
    p_cir.write_text(t2, encoding="utf-8")
    rc2, log2, el2 = run_ngspice(p_cir, timeout=300)
    (WORK / "logs/qa_pq1_2us_residual_probe.log").write_text(log2, encoding="utf-8")
    m2 = parse_meas(log2)
    en2 = analyze_o03_energy(p_wf, 30.0, 100.0) if p_wf.exists() else {}
    out["qa_independent_2us_residual_root_cause_probe"] = {
        "rc": rc2,
        "elapsed_s": el2,
        "meas_W_and_V": m2,
        "energy_30_to_100ms": en2,
        "extrapolated_520ms_residual_uJ": round(m2.get("q2u_res_avg", 0.0) * 0.520 * 1e6, 2),
        "bk3_err_mW": round(m2.get("q2u_bk3_err", 0.0) * 1e3, 4),
        "bk18_err_mW": round(m2.get("q2u_bk18_err", 0.0) * 1e3, 4),
    }
    print(
        f"  2us PROBE: rc={rc2} el={el2}s bk3_err={out['qa_independent_2us_residual_root_cause_probe']['bk3_err_mW']}mW "
        f"bk18_err={out['qa_independent_2us_residual_root_cause_probe']['bk18_err_mW']}mW "
        f"extrap_520ms={out['qa_independent_2us_residual_root_cause_probe']['extrapolated_520ms_residual_uJ']}uJ",
        flush=True,
    )

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("PQ1 DONE! SAVED:", OUT_JSON, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
