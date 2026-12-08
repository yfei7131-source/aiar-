#!/usr/bin/env python3
"""
IC01-R1-O-01 | OQ1 Independent Native ngspice-42 Electrical Verification
========================================================================
Runs strictly in isolated /tmp/qa_r1o_spice/ using pinned R1-N MASTER (4fae4ff9)
libraries & netlists. NEVER writes to any MASTER/00/06 path.
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import time
from typing import Any, Dict, Tuple

MASTER_PV = pathlib.Path(
    "/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_o_verify/"
    "master_r1n/engineering/master_r5_r6_r3/ic01_r1n_closure/power_validation"
)
WORK = pathlib.Path("/tmp/qa_r1o_spice")
OUT_JSON = pathlib.Path(
    "/mnt/c/Users/Admin（无密码）/AppData/Local/Temp/zyd_ic01_r1_o_verify/oq1_power_ngspice_results.json"
)

MEAS_RE = re.compile(r"^([a-zA-Z0-9_]+)\s*=\s*([+-]?[0-9]+\.?[0-9]*(?:[eE][+-]?[0-9]+)?)", re.M)


def parse_meas(log_text: str) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for m in MEAS_RE.finditer(log_text):
        out[m.group(1)] = float(m.group(2))
    return out


def run_ngspice(cir_path: pathlib.Path, timeout: int = 360) -> Tuple[int, str, float]:
    t0 = time.time()
    r = subprocess.run(
        ["ngspice", "-b", cir_path.name],
        cwd=cir_path.parent,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return r.returncode, (r.stdout + "\n" + r.stderr), round(time.time() - t0, 2)


def analyze_dat(dat_path: pathlib.Path, t_switch_ms: float = 30.0, t_end_ms: float = 550.0) -> Dict[str, Any]:
    if not dat_path.exists():
        return {"error": "missing_dat"}
    ts, v3s, vbs = [], [], []
    with dat_path.open("r", encoding="utf-8", errors="ignore") as f:
        for ln in f:
            parts = ln.strip().split()
            if len(parts) < 4:
                continue
            try:
                t = float(parts[0]) * 1e3
                v3 = float(parts[1])
                vb = float(parts[3])
            except ValueError:
                continue
            if t >= t_switch_ms - 1e-6:
                ts.append(t)
                v3s.append(v3)
                vbs.append(vb)
    if not ts:
        return {"error": "empty_dat"}
    vmin = min(v3s)
    imin = v3s.index(vmin)
    tail = [v for t, v in zip(ts, v3s) if t >= t_end_ms - 10.0]
    drift_mv = abs(tail[-1] - tail[0]) * 1e3 if len(tail) >= 2 else 999.0
    p2p_mv = (max(tail) - min(tail)) * 1e3 if tail else 999.0
    return {
        "samples_post_switch": len(ts),
        "actual_dwell_ms": round(ts[-1] - t_switch_ms, 3),
        "v3v3_min_V": round(vmin, 6),
        "t_at_min_ms": round(ts[imin], 4),
        "v3v3_end_V": round(v3s[-1], 6),
        "vbus_end_V": round(vbs[-1], 6),
        "trailing_10ms_drift_mV": round(drift_mv, 4),
        "trailing_10ms_p2p_mV": round(p2p_mv, 4),
        "settled": bool(drift_mv < 0.5 and p2p_mv < 1.0 and vmin >= 2.80),
    }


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
        "pinned_master_r1n_commit": "4fae4ff93d30f750f60f489edc867d873f464d8c",
        "master_r1n_exact_repro": {},
        "qa_independent_probes": {},
    }

    # 1) Exact native ngspice-42 repro of key fixed R1-N netlists
    netlists = [
        "n01_route_a_100mw_n02c1_20u.cir",
        "n01_route_b_80mw_n02c1_20u.cir",
        "n01_base_a_100mw_m02b2_20u.cir",
        "n01_route_a_120mw_n02c1_20u.cir",
        "n01_route_a_180mw_m09_20u.cir",
        "n01_route_b_100mw_n02c1_20u.cir",
        "n01_route_b_180mw_m09_20u.cir",
        "n01_fine5u_route_a_100mw_full520.cir",
        "n01_fine5u_route_b_80mw_full520.cir",
        "n02_4branch_quiescent_power_audit.cir",
        "n02_tpd_sweep_unified.cir",
        "n02_ramp_r24p0.cir",
        "n02_ramp_r50p0.cir",
        "n02_c1_temp_tb6_ss_h05_tb7_0C.cir",
        "n02_c1_temp_tb6_ss_h05_tb7_27C.cir",
        "n02_c1_temp_tb6_ss_h05_tb7_60C.cir",
        "n03_1_slow_droop_repro_and_closure.cir",
        "n03_2_t01_healthy_por_vpor.cir",
        "n03_3_original_d1_d7_exact_parity.cir",
        "n03_4_doublefault_matrix_real_tpd.cir",
        "n03_5_normal_thresholds_cmrr.cir",
    ]
    print(f"[1/4] Re-running {len(netlists)} fixed R1-N MASTER netlists in native ngspice-42...", flush=True)
    for nm in netlists:
        src = MASTER_PV / "netlists" / nm
        txt, wf_target = rewrite_wrdata(src.read_text(encoding="utf-8"), WORK / "waveforms")
        dst = WORK / "netlists" / nm
        dst.write_text(txt, encoding="utf-8")
        rc, log, el = run_ngspice(dst, timeout=480)
        (WORK / "logs" / (dst.stem + ".log")).write_text(log, encoding="utf-8")
        entry: Dict[str, Any] = {"rc": rc, "elapsed_s": el, "meas": parse_meas(log)}
        if wf_target is not None and nm.startswith("n01_"):
            entry["waveform"] = analyze_dat(wf_target, 30.0, 550.0)
        out["master_r1n_exact_repro"][nm] = entry
        print(f"  {nm:42s} rc={rc} el={el:6.2f}s meas={len(entry['meas'])}", flush=True)

    # 2) Probe OQ1-A: R1N-GPT-HW-01 Independent Full Energy & Ideal-Source Ledger Audit
    print("[2/4] Running OQ1-A: Full energy & ideal-source audit on Route A 100mW & Route B 80mW...", flush=True)
    oq1a_results: Dict[str, Any] = {}
    for label, base_cir in (
        ("route_a_100mw_n02c1", "n01_route_a_100mw_n02c1_20u.cir"),
        ("route_b_80mw_n02c1", "n01_route_b_80mw_n02c1_20u.cir"),
    ):
        txt = (WORK / "netlists" / base_cir).read_text(encoding="utf-8")
        extra_meas = """
let p_rb_src = -v(n_rbo)*i(V_rb)
let p_rr_src = -v(n_rro)*i(V_rr)
let p_lb_src = -v(n_lbo)*i(V_lb)
let p_lr_src = -v(n_lro)*i(V_lr)
let p_ref1_src = -v(n_ref1)*i(V_ref1)
let p_ref2_src = -v(n_ref2)*i(V_ref2)
let p_dl_src = -v(dlsw)*i(V_dl)
let p_dr_src = -v(drsw)*i(V_dr)
let p_all_src = p_rb_src + p_rr_src + p_lb_src + p_lr_src + p_ref1_src + p_ref2_src + p_dl_src + p_dr_src
meas tran q_all_src_540 AVG p_all_src from=530.0m to=545.0m
meas tran q_rb_src_540  AVG p_rb_src  from=530.0m to=545.0m
meas tran q_rr_src_540  AVG p_rr_src  from=530.0m to=545.0m
meas tran q_lb_src_540  AVG p_lb_src  from=530.0m to=545.0m
meas tran q_lr_src_540  AVG p_lr_src  from=530.0m to=545.0m
meas tran q_ref1_540    AVG p_ref1_src from=530.0m to=545.0m
meas tran q_ref2_540    AVG p_ref2_src from=530.0m to=545.0m
meas tran q_dl_540      AVG p_dl_src  from=530.0m to=545.0m
meas tran q_dr_540      AVG p_dr_src  from=530.0m to=545.0m
meas tran q_v1v8_0      FIND v(v1v8) AT=530.0m
meas tran q_v1v8_1      FIND v(v1v8) AT=545.0m
meas tran q_all_src_30_40 AVG p_all_src from=30.0m to=40.0m
meas tran q_vb_30       FIND v(vbus) AT=30.0m
meas tran q_vb_40       FIND v(vbus) AT=40.0m
meas tran q_v3_30       FIND v(v3v3) AT=30.0m
meas tran q_v3_40       FIND v(v3v3) AT=40.0m
meas tran q_v1_30       FIND v(v1v8) AT=30.0m
meas tran q_v1_40       FIND v(v1v8) AT=40.0m
quit
"""
        probe_cir = WORK / "netlists" / f"qa_oq1a_{label}.cir"
        probe_cir.write_text(txt.replace("quit", extra_meas), encoding="utf-8")
        rc, log, el = run_ngspice(probe_cir, timeout=240)
        m = parse_meas(log)
        # Compute transient 30..40ms capacitor energy release dE_cap/dt (264uF + 22uF + 10uF)
        c1v8 = 10e-6 if "route_a" in label else 2.2e-6
        de_30_40_mw = (
            0.5 * 264e-6 * (m.get("q_vb_40", 0) ** 2 - m.get("q_vb_30", 0) ** 2)
            + 0.5 * 22e-6 * (m.get("q_v3_40", 0) ** 2 - m.get("q_v3_30", 0) ** 2)
            + 0.5 * c1v8 * (m.get("q_v1_40", 0) ** 2 - m.get("q_v1_30", 0) ** 2)
        ) / 0.010 * 1e3
        oq1a_results[label] = {
            "rc": rc,
            "elapsed_s": el,
            "P_all_sources_540_mW": round(m.get("q_all_src_540", 0) * 1e3, 6),
            "P_rb_540_mW": round(m.get("q_rb_src_540", 0) * 1e3, 6),
            "P_rr_540_mW": round(m.get("q_rr_src_540", 0) * 1e3, 6),
            "P_lb_540_mW": round(m.get("q_lb_src_540", 0) * 1e3, 6),
            "P_lr_540_mW": round(m.get("q_lr_src_540", 0) * 1e3, 6),
            "P_ref1_1v25_uncounted_mW": round(m.get("q_ref1_540", 0) * 1e3, 6),
            "P_ref2_2v50_uncounted_mW": round(m.get("q_ref2_540", 0) * 1e3, 6),
            "P_dl_dr_uncounted_mW": round((m.get("q_dl_540", 0) + m.get("q_dr_540", 0)) * 1e3, 6),
            "total_uncounted_ideal_sources_mW": round(
                (m.get("q_lb_src_540", 0) + m.get("q_lr_src_540", 0) + m.get("q_ref1_540", 0) + m.get("q_ref2_540", 0) + m.get("q_dl_540", 0) + m.get("q_dr_540", 0)) * 1e3, 6
            ),
            "dE_cap_30_to_40ms_mW": round(de_30_40_mw, 4),
            "master_ledger_losses_defined_by_subtraction": True,
        }
        print(f"  OQ1-A {label}: uncounted_ideal_mW={oq1a_results[label]['total_uncounted_ideal_sources_mW']} (ref1={oq1a_results[label]['P_ref1_1v25_uncounted_mW']}, ref2={oq1a_results[label]['P_ref2_2v50_uncounted_mW']})", flush=True)
    out["qa_independent_probes"]["OQ1_A_full_energy_ledger_audit"] = oq1a_results

    # 3) Probe OQ1-C: 2us vs 5us vs 20us step-convergence diagnostic (30..130ms critical switchover & settling window)
    print("[3/4] Running OQ1-C: 2us step-convergence diagnostic on Route A 100mW & Route B 80mW (30..130ms)...", flush=True)
    oq1c_results: Dict[str, Any] = {}
    for label, base_cir in (
        ("route_a_100mw_2us_diag", "n01_route_a_100mw_n02c1_20u.cir"),
        ("route_b_80mw_2us_diag", "n01_route_b_80mw_n02c1_20u.cir"),
    ):
        txt = (WORK / "netlists" / base_cir).read_text(encoding="utf-8")
        wf_2u = WORK / "waveforms" / f"qa_oq1c_{label}.dat"
        # Replace .tran 20u 550.0m 29.5m 20u -> .tran 2u 130.0m 29.5m 2u and wrdata target
        t2 = re.sub(r"\.tran\s+20u\s+550\.0m\s+29\.5m\s+20u", ".tran 2u 130.0m 29.5m 2u", txt)
        t2 = re.sub(r"wrdata\s+\S+", f"wrdata {wf_2u}", t2)
        c2 = WORK / "netlists" / f"qa_oq1c_{label}.cir"
        c2.write_text(t2, encoding="utf-8")
        rc, log, el = run_ngspice(c2, timeout=240)
        wf_an = analyze_dat(wf_2u, 30.0, 130.0)
        oq1c_results[label] = {"rc": rc, "elapsed_s": el, "step": "2u", "dwell_window_ms": 100.0, "waveform": wf_an}
        print(f"  OQ1-C {label}: rc={rc} el={el}s v3v3_min={wf_an.get('v3v3_min_V')}V v3v3_end={wf_an.get('v3v3_end_V')}V", flush=True)
    out["qa_independent_probes"]["OQ1_C_2us_step_convergence_diagnostic"] = oq1c_results

    # 4) Probe OQ1-D: N03 slow-droop OPT_EN / SDMODE_R / SDMODE_L load activation verification
    print("[4/4] Running OQ1-D: N03 slow-droop OPT_EN/SDMODE activation check...", flush=True)
    n31_txt = (WORK / "netlists" / "n03_1_slow_droop_repro_and_closure.cir").read_text(encoding="utf-8")
    extra_n31 = """
meas tran n03_100u_opt MAX v(opt_n100u) from=9.9m to=19.5m
meas tran n03_1m_opt   MAX v(opt_n1m)   from=9.9m to=19.5m
meas tran n03_5m_opt   MAX v(opt_n5m)   from=9.9m to=19.5m
meas tran n03_50m_opt  MAX v(opt_n50m)  from=9.9m to=75.0m
meas tran n03_1m_sdr   MAX v(sdr_n1m)   from=9.9m to=19.5m
meas tran n03_5m_sdr   MAX v(sdr_n5m)   from=9.9m to=19.5m
quit
"""
    c_n31 = WORK / "netlists" / "qa_oq1d_n03_loads.cir"
    c_n31.write_text(n31_txt.replace("quit", extra_n31), encoding="utf-8")
    rc, log, el = run_ngspice(c_n31, timeout=120)
    out["qa_independent_probes"]["OQ1_D_n03_slow_droop_load_activation"] = {
        "rc": rc, "elapsed_s": el, "meas": parse_meas(log),
    }
    print("  OQ1-D meas:", {k: v for k, v in parse_meas(log).items() if k.startswith("n03_")}, flush=True)

    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("OQ1 COMPLETE! SAVED:", OUT_JSON, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
