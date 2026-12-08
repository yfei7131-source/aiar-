"""QA-02 SPICE R3 audit: M09 dual criterion, TB5/EXT1 sampling & TMAX/2 convergence, zero-value proof, model scope."""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..models import CheckResult, Finding, Severity, Status
from ..parsers.spice import parse_ngspice_log, parse_wrdata
from ..provenance import file_record, to_wsl_path
from ..runner import _decode_output, detect_tools


def audit_m09_dual_criterion(
    spice_dir: Path,
    d08b_approved: bool = False,
) -> CheckResult:
    """Evaluate M09 separately under historical R5-R5 stimulus (TB3-A) and proposed recovery stimulus (TB3-B).

    NEVER silently approves unapproved new thresholds: when d08b_approved=False, historical strict FAIL
    governs overall check status even when TB3-B passes.
    """
    tb3a = parse_ngspice_log(spice_dir / "tb3a_r6r1_exact_r5r5_stimulus.log")
    tb3b = parse_ngspice_log(spice_dir / "tb3b_r6r1_overload_and_true_recovery.log")
    findings: List[Finding] = []
    inputs = [file_record(p) for p in (tb3a.path, tb3b.path) if p.exists()]

    if not tb3a.exists and not tb3b.exists():
        return CheckResult(
            check_id="SPICE_M09_DUAL",
            name="SPICE M09 Dual-Condition Audit (Original TB3-A vs Proposed TB3-B)",
            domain="native_spice",
            status=Status.NOT_RUN,
            proven_by="native_tool",
            summary="Neither TB3-A nor TB3-B ngspice logs found.",
        )

    va = tb3a.measurements.get("vout_rec") if tb3a.exists else None
    vb = tb3b.measurements.get("vout_rec") if tb3b.exists else None

    hist_status = (
        Status.NOT_RUN
        if not tb3a.exists
        else (Status.FAIL if (va is None or tb3a.has_fatal_error or "vout_rec" in tb3a.failed_measurements or va < 3.90) else Status.PASS)
    )
    prop_status = (
        Status.NOT_RUN
        if not tb3b.exists
        else (Status.FAIL if (vb is None or tb3b.has_fatal_error or "vout_rec" in tb3b.failed_measurements or vb < 3.90) else Status.PASS)
    )

    if hist_status == Status.FAIL:
        findings.append(
            Finding(
                code="M09_HISTORICAL_TB3A_FAIL",
                severity=Severity.ERROR if not d08b_approved else Severity.WARNING,
                category="spice_criterion",
                message=(
                    f"Historical M09 (TB3-A exact R5-R5 44.96-Ohm stimulus) vout_rec={va} V < 3.90 V (FAIL); "
                    f"D08-B owner approval={d08b_approved}."
                ),
                file=str(tb3a.path),
                evidence={"tb3a_vout_rec_V": va, "tb3b_vout_rec_V": vb, "d08b_approved": d08b_approved},
            )
        )
    if prop_status == Status.FAIL:
        findings.append(
            Finding(
                code="M09_PROPOSED_TB3B_FAIL",
                severity=Severity.ERROR,
                category="spice_criterion",
                message=f"Proposed M09 (TB3-B cleared overload) vout_rec={vb} V < 3.90 V (FAIL).",
                file=str(tb3b.path),
            )
        )

    # Check if R2 summary JSON falsely reported overall_status=PASS while D08-B is unapproved
    r2_sum_p = spice_dir / "T02_spice_16metrics_verification_summary.json"
    if r2_sum_p.exists() and not d08b_approved:
        try:
            r2_sum = json.loads(r2_sum_p.read_text(encoding="utf-8"))
            if r2_sum.get("overall_status") == "PASS" and hist_status == Status.FAIL:
                findings.append(
                    Finding(
                        code="UNAPPROVED_THRESHOLD_SELF_PROMOTION",
                        severity=Severity.ERROR,
                        category="governance_violation",
                        message=(
                            "T02 summary JSON reported overall_status='PASS' using unapproved D08-B (TB3-B) "
                            "while historical M09 (TB3-A) failed."
                        ),
                        file=str(r2_sum_p),
                    )
                )
        except Exception:
            pass

    if not d08b_approved:
        overall = hist_status if hist_status != Status.PASS else prop_status
    else:
        overall = prop_status

    return CheckResult(
        check_id="SPICE_M09_DUAL",
        name="SPICE M09 Dual-Condition Audit (Original TB3-A vs Proposed TB3-B)",
        domain="native_spice",
        status=overall,
        proven_by="native_tool",
        summary=(
            f"M09 dual verdict (d08b_approved={d08b_approved}): "
            f"TB3-A historical={va}V ({hist_status.value}), TB3-B proposed={vb}V ({prop_status.value}) -> overall={overall.value}."
        ),
        metrics={
            "d08b_approved": d08b_approved,
            "m09_historical_tb3a": {"value_V": va, "threshold_V": 3.90, "status": hist_status.value},
            "m09_proposed_tb3b": {"value_V": vb, "threshold_V": 3.90, "status": prop_status.value},
        },
        findings=findings,
        unknown_items=(
            ["D08-B M09 stimulus update awaits formal owner sign-off; QA cannot unilaterally approve new thresholds."]
            if not d08b_approved
            else []
        ),
        inputs=inputs,
    )


def audit_waveform_sampling(
    wf_path: Path,
    window_start: float,
    window_end: float,
    value_col: int = 1,
    min_samples: int = 20,
    switching_period_s: Optional[float] = None,
    min_pts_per_cycle: int = 50,
    reported_std: Optional[float] = None,
    label: Optional[str] = None,
) -> CheckResult:
    """Audit raw ngspice wrdata waveform coverage, finiteness, sampling density, and zero-value physical proof.

    Rejects automatically on:
      - Missing waveform file or unreadable rows
      - Missing time-window coverage (`t_min > window_start` or `t_max < window_end`)
      - Any NaN or Inf sample
      - Insufficient sample count in criterion window (`< min_samples` or `< min_pts_per_cycle` when switching period given)
      - Reported `0.0` value without finite raw-sample proof (`SPICE_UNPROVEN_ZERO`)
    """
    lbl = label or wf_path.stem
    findings: List[Finding] = []

    if not wf_path.exists():
        findings.append(
            Finding(
                code="SPICE_WAVEFORM_MISSING",
                severity=Severity.ERROR,
                category="spice_sampling",
                message=f"Required raw waveform '{wf_path.name}' is missing (cannot prove metric or zero ripple).",
                file=str(wf_path),
            )
        )
        return CheckResult(
            check_id=f"SPICE_SAMPLING:{lbl}",
            name=f"SPICE Waveform Sampling & Finiteness Audit ({lbl})",
            domain="native_spice",
            status=Status.FAIL,
            proven_by="native_tool",
            summary=f"{lbl}: raw waveform missing.",
            findings=findings,
            inputs=[file_record(wf_path)],
        )

    # Parse raw text manually so NaN / Inf tokens are explicitly detected instead of silently skipped!
    raw_lines = [ln.strip() for ln in wf_path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    rows: List[List[float]] = []
    non_finite_count = 0
    for idx, ln in enumerate(raw_lines):
        parts = ln.split()
        if idx == 0:
            # Skip header line if non-numeric
            try:
                [float(x) for x in parts]
            except ValueError:
                continue
        vals: List[float] = []
        bad_row = False
        for tok in parts:
            if tok.lower() in ("nan", "+nan", "-nan", "inf", "+inf", "-inf", "infinity"):
                non_finite_count += 1
                bad_row = True
                continue
            try:
                v = float(tok)
                if not math.isfinite(v):
                    non_finite_count += 1
                    bad_row = True
                else:
                    vals.append(v)
            except ValueError:
                bad_row = True
        if not bad_row and len(vals) > value_col:
            rows.append(vals)

    if non_finite_count > 0:
        findings.append(
            Finding(
                code="SPICE_NON_FINITE_SAMPLE",
                severity=Severity.ERROR,
                category="spice_sampling",
                message=f"Waveform '{wf_path.name}' contains {non_finite_count} NaN/Inf sample(s).",
                file=str(wf_path),
            )
        )

    if not rows:
        findings.append(
            Finding(
                code="SPICE_EMPTY_WAVEFORM",
                severity=Severity.ERROR,
                category="spice_sampling",
                message=f"Waveform '{wf_path.name}' has 0 valid numeric data rows.",
                file=str(wf_path),
            )
        )
        return CheckResult(
            check_id=f"SPICE_SAMPLING:{lbl}",
            name=f"SPICE Waveform Sampling & Finiteness Audit ({lbl})",
            domain="native_spice",
            status=Status.FAIL,
            proven_by="native_tool",
            summary=f"{lbl}: 0 valid numeric rows.",
            findings=findings,
            inputs=[file_record(wf_path)],
        )

    ts = [r[0] for r in rows]
    t_min, t_max = min(ts), max(ts)
    tol = max(1e-9, (window_end - window_start) * 1e-4)
    if t_min > window_start + tol or t_max < window_end - tol:
        findings.append(
            Finding(
                code="SPICE_WINDOW_NOT_COVERED",
                severity=Severity.ERROR,
                category="spice_sampling",
                message=(
                    f"Waveform '{wf_path.name}' time span [{t_min:.6e}, {t_max:.6e}] "
                    f"does not cover required window [{window_start:.6e}, {window_end:.6e}]."
                ),
                file=str(wf_path),
            )
        )

    win_rows = [r for r in rows if window_start - tol <= r[0] <= window_end + tol]
    if len(win_rows) < min_samples:
        findings.append(
            Finding(
                code="SPICE_INSUFFICIENT_SAMPLES",
                severity=Severity.ERROR,
                category="spice_sampling",
                message=f"Window [{window_start:.4e}, {window_end:.4e}] has only {len(win_rows)} samples (< {min_samples}).",
                file=str(wf_path),
            )
        )

    pts_per_cycle: Optional[float] = None
    if switching_period_s is not None and switching_period_s > 0 and len(win_rows) >= 2:
        dts = [win_rows[i + 1][0] - win_rows[i][0] for i in range(len(win_rows) - 1) if win_rows[i + 1][0] > win_rows[i][0]]
        if dts:
            med_dt = sorted(dts)[len(dts) // 2]
            pts_per_cycle = switching_period_s / med_dt if med_dt > 0 else 0.0
            if pts_per_cycle < min_pts_per_cycle:
                findings.append(
                    Finding(
                        code="SPICE_LOW_SWITCHING_CYCLE_DENSITY",
                        severity=Severity.ERROR,
                        category="spice_sampling",
                        message=(
                            f"Sampling density {pts_per_cycle:.2f} pts/cycle < guideline minimum {min_pts_per_cycle} pts/cycle "
                            f"(T_sw={switching_period_s:.3e}s, dt_med={med_dt:.3e}s). Note: >=50 pts/cycle is an initial minimum, not a universal sufficiency guarantee."
                        ),
                        file=str(wf_path),
                    )
                )

    computed_std: Optional[float] = None
    if len(win_rows) >= 2:
        vals = [r[value_col] for r in win_rows]
        mu = sum(vals) / len(vals)
        computed_std = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals))
        if reported_std is not None and reported_std == 0.0 and computed_std > 1e-7:
            findings.append(
                Finding(
                    code="SPICE_UNPROVEN_ZERO",
                    severity=Severity.ERROR,
                    category="spice_zero_fraud",
                    message=(
                        f"Reported std=0.0 contradicts raw waveform std={computed_std:.6e} over {len(win_rows)} samples."
                    ),
                    file=str(wf_path),
                )
            )
    elif reported_std == 0.0:
        findings.append(
            Finding(
                code="SPICE_UNPROVEN_ZERO",
                severity=Severity.ERROR,
                category="spice_zero_fraud",
                message="Reported 0.0 value has insufficient raw waveform samples to prove zero variance.",
                file=str(wf_path),
            )
        )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id=f"SPICE_SAMPLING:{lbl}",
        name=f"SPICE Waveform Sampling & Finiteness Audit ({lbl})",
        domain="native_spice",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="native_tool",
        summary=(
            f"{lbl}: rows={len(rows)}, window_samples={len(win_rows)}, non_finite={non_finite_count}, "
            f"computed_std={computed_std:.6e}" if computed_std is not None else f"{lbl}: errors={err_count}"
        ),
        metrics={
            "total_rows": len(rows),
            "t_min": t_min,
            "t_max": t_max,
            "window": [window_start, window_end],
            "window_samples": len(win_rows),
            "non_finite_count": non_finite_count,
            "pts_per_cycle": round(pts_per_cycle, 3) if pts_per_cycle is not None else None,
            "computed_std": computed_std,
            "sampling_note": ">=50 pts/switching-cycle is an initial lower bound only; TMAX/2 convergence check is required for stiff/switching transients.",
        },
        findings=findings,
        inputs=[file_record(wf_path)],
    )


def audit_pz3_corners_report(report_json: Path) -> CheckResult:
    """Audit PZ3-opt multi-corner JSON for default-zero ripple bug (`tail_std_mA == 0.0` without sample provenance)."""
    if not report_json.exists():
        return CheckResult(
            check_id="SPICE_PZ3_CORNERS_AUDIT",
            name="SPICE PZ3-opt Multi-Corner Evidence Audit",
            domain="native_spice",
            status=Status.NOT_RUN,
            proven_by="static_parser",
            summary=f"Missing PZ3 corner report: {report_json}",
        )

    data = json.loads(report_json.read_text(encoding="utf-8"))
    corners = data.get("corners", [])
    findings: List[Finding] = []
    unproven_zeros: List[str] = []

    for c in corners:
        cname = str(c.get("corner", "unknown"))
        tstd = c.get("tail_std_mA")
        scnt = c.get("tail_sample_count") or c.get("sample_count")
        wf_ref = c.get("waveform_file") or c.get("waveform_sha256")
        if tstd is None or (isinstance(tstd, float) and not math.isfinite(tstd)):
            findings.append(
                Finding(
                    code="SPICE_PZ3_INVALID_RIPPLE",
                    severity=Severity.ERROR,
                    category="spice_sampling",
                    message=f"Corner '{cname}' has missing/non-finite tail_std_mA={tstd}.",
                    file=str(report_json),
                )
            )
        elif float(tstd) == 0.0 and (not scnt or int(scnt) < 10 or not wf_ref):
            unproven_zeros.append(cname)
            findings.append(
                Finding(
                    code="SPICE_UNPROVEN_ZERO_DEFAULT",
                    severity=Severity.ERROR,
                    category="spice_zero_fraud",
                    message=(
                        f"Corner '{cname}' reports tail_std_mA=0.0 WITHOUT raw waveform sample_count>=10 or "
                        f"waveform provenance (matches solve_pz3_opt_corners.py default-0 bug on missing wrdata!)."
                    ),
                    file=str(report_json),
                    evidence={"corner": cname, "tail_std_mA": tstd, "sample_count": scnt, "waveform_ref": wf_ref},
                )
            )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id="SPICE_PZ3_CORNERS_AUDIT",
        name="SPICE PZ3-opt Multi-Corner Evidence Audit",
        domain="native_spice",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="static_parser",
        summary=(
            f"PZ3 corners ({len(corners)} total): {len(unproven_zeros)} corner(s) reported unproven 0.0 ripple "
            f"(default-zero without waveform sample proof)."
        ),
        metrics={"total_corners": len(corners), "unproven_zero_corners": unproven_zeros},
        findings=findings,
        inputs=[file_record(report_json)],
    )


def _trapz(ts: List[float], ys: List[float]) -> float:
    acc = 0.0
    for i in range(len(ts) - 1):
        dt = ts[i + 1] - ts[i]
        acc += 0.5 * (ys[i] + ys[i + 1]) * dt
    return acc


def audit_tb5_energy_and_convergence(
    spice_dir: Path,
    tb5_cir: Optional[Path] = None,
    run_tmax_halving: bool = False,
) -> CheckResult:
    """Verify TB5/EXT1 actual execution, raw waveform trapezoidal energy closure, model scope, and optional TMAX/2."""
    log_p = spice_dir / "tb5_r6r1_lowsoc_power_balanced.log"
    wf_p = spice_dir / "tb5_r6r1_lowsoc_power_balanced.txt"
    log = parse_ngspice_log(log_p)
    findings: List[Finding] = []
    unknown_items: List[str] = [
        "TB5 uses averaged-duty behavioral macro TPS62A01_CORE_R6R1 (continuous duty n_dmon): valid for low-frequency energy/voltage closure, NOT valid for 2.4 MHz switching ripple or cycle-by-cycle inductor saturation."
    ]
    inputs = [file_record(p) for p in (log_p, wf_p) if p.exists()]

    if not log.exists:
        return CheckResult(
            check_id="SPICE_TB5_EXT1_AUDIT",
            name="SPICE TB5/EXT1 Energy Closure & TMAX/2 Convergence Audit",
            domain="native_spice",
            status=Status.NOT_RUN,
            proven_by="native_tool",
            summary=f"Missing TB5 log: {log_p}",
            unknown_items=unknown_items,
        )

    if log.has_fatal_error or log.failed_measurements or not log.done_marker or (log.data_rows or 0) <= 0:
        findings.append(
            Finding(
                code="TB5_EXECUTION_INCOMPLETE_OR_FAILED",
                severity=Severity.ERROR,
                category="spice_measurement_failure",
                message=(
                    f"TB5 execution failed/incomplete: rows={log.data_rows}, done={log.done_marker}, "
                    f"failed_meas={log.failed_measurements}, conv_errs={log.convergence_errors}."
                ),
                file=str(log_p),
            )
        )

    # 1. Log .meas energy closure
    req_keys = ("e_in_tot", "e_out_tot", "e_loss_tot", "e_sto_start", "e_sto_end")
    log_err_pct: Optional[float] = None
    if all(k in log.measurements for k in req_keys):
        ein = log.measurements["e_in_tot"]
        eout = log.measurements["e_out_tot"]
        eloss = log.measurements["e_loss_tot"]
        desto = log.measurements["e_sto_end"] - log.measurements["e_sto_start"]
        log_err_pct = abs(ein - (eout + eloss + desto)) / max(abs(ein), 1e-12) * 100.0
        if log_err_pct >= 0.50:
            findings.append(
                Finding(
                    code="TB5_LOG_ENERGY_CLOSURE_FAIL",
                    severity=Severity.ERROR,
                    category="spice_energy",
                    message=f"TB5 .meas energy balance residual {log_err_pct:.6f}% >= 0.50%.",
                    file=str(log_p),
                )
            )
    else:
        missing_k = [k for k in req_keys if k not in log.measurements]
        findings.append(
            Finding(
                code="TB5_ENERGY_MEAS_MISSING",
                severity=Severity.ERROR,
                category="spice_energy",
                message=f"TB5 missing energy closure measurements: {missing_k}.",
                file=str(log_p),
            )
        )

    # 2. Independent raw wrdata waveform sampling & trapezoidal integral cross-check
    wf_err_pct: Optional[float] = None
    wf_samples = 0
    if wf_p.exists():
        samp_chk = audit_waveform_sampling(wf_p, 0.5e-3, 5.0e-3, value_col=1, min_samples=100, label="TB5")
        wf_samples = int(samp_chk.metrics.get("window_samples", 0))
        if samp_chk.status != Status.PASS:
            findings.extend(samp_chk.findings)
        parsed_wf = parse_wrdata(wf_p)
        if parsed_wf:
            _, rows = parsed_wf
            # ngspice wrdata alternates (time, vec) pairs:
            # vec0=v(vbus)[1], vec1=v3v3[3], vec2=v1v8[5], vec3..6=i_rb..i_lr[7,9,11,13],
            # vec7=p_bat_in[15], vec8=p_ld_tot[17], vec9=p_loss_indep[19], vec10=e_stored[21]
            win = [r for r in rows if len(r) >= 22 and 0.5e-3 - 1e-9 <= r[0] <= 5.0e-3 + 1e-9]
            if len(win) >= 10:
                ts = [r[0] for r in win]
                ein_w = _trapz(ts, [r[15] for r in win])
                eout_w = _trapz(ts, [r[17] for r in win])
                eloss_w = _trapz(ts, [r[19] for r in win])
                desto_w = win[-1][21] - win[0][21]
                wf_err_pct = abs(ein_w - (eout_w + eloss_w + desto_w)) / max(abs(ein_w), 1e-12) * 100.0
                if wf_err_pct >= 0.50:
                    findings.append(
                        Finding(
                            code="TB5_WAVEFORM_ENERGY_CLOSURE_FAIL",
                            severity=Severity.ERROR,
                            category="spice_energy",
                            message=f"TB5 independent raw waveform trapezoid energy residual {wf_err_pct:.6f}% >= 0.50%.",
                            file=str(wf_p),
                        )
                    )
    else:
        findings.append(
            Finding(
                code="TB5_WAVEFORM_MISSING",
                severity=Severity.ERROR,
                category="spice_sampling",
                message=f"TB5 raw waveform missing: {wf_p.name}.",
                file=str(wf_p),
            )
        )

    # 3. Optional live TMAX/2 timestep-halving convergence check via ngspice 42
    tmax_conv: Optional[Dict[str, Any]] = None
    if run_tmax_halving and tb5_cir and tb5_cir.exists():
        tools = detect_tools()
        ng = tools.get("ngspice")
        if ng and ng.available and ng.path:
            with tempfile.TemporaryDirectory(prefix="zyd_qa02_tb5_tmax_") as td:
                td_p = Path(td)
                sp_root = tb5_cir.parent.parent
                shutil.copytree(sp_root, td_p / "02_spice_power")
                (td_p / "raw_outputs" / "spice").mkdir(parents=True)
                cir_copy = td_p / "02_spice_power" / "netlists" / "tb5_tmax_half.cir"
                txt = tb5_cir.read_text(encoding="utf-8", errors="replace")
                m_tr = re.search(r"^\.tran\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", txt, re.M | re.I)
                if m_tr:
                    # Halve TSTEP and TMAX numerically
                    def _halve(tok: str) -> str:
                        mm = re.match(r"^(\d+(?:\.\d+)?)([a-zA-Z]*)$", tok)
                        return f"{float(mm.group(1))/2.0:g}{mm.group(2)}" if mm else tok

                    new_tran = f".tran {_halve(m_tr.group(1))} {m_tr.group(2)} {m_tr.group(3)} {_halve(m_tr.group(4))}"
                    cir_copy.write_text(txt[: m_tr.start()] + new_tran + txt[m_tr.end() :], encoding="utf-8")
                    if ng.mode == "wsl":
                        cmd = ["wsl", "-e", "bash", "-lc", f'cd "{to_wsl_path(cir_copy.parent)}" && ngspice -b "{cir_copy.name}"']
                    else:
                        cmd = [ng.path, "-b", str(cir_copy)]
                    r_h = subprocess.run(cmd, cwd=None if ng.mode == "wsl" else str(cir_copy.parent), capture_output=True, timeout=120)
                    h_log_p = td_p / "tb5_half.log"
                    h_log_p.write_text(_decode_output(r_h.stdout) + "\n" + _decode_output(r_h.stderr), encoding="utf-8")
                    hlog = parse_ngspice_log(h_log_p)
                    if all(k in hlog.measurements for k in req_keys) and "v3v3_min" in hlog.measurements:
                        ein_h = hlog.measurements["e_in_tot"]
                        err_h = (
                            abs(ein_h - (hlog.measurements["e_out_tot"] + hlog.measurements["e_loss_tot"] + (hlog.measurements["e_sto_end"] - hlog.measurements["e_sto_start"])))
                            / max(abs(ein_h), 1e-12)
                            * 100.0
                        )
                        dv3 = abs(hlog.measurements["v3v3_min"] - log.measurements.get("v3v3_min", 0.0)) * 1e3
                        dvbus = abs(hlog.measurements["vbus_min"] - log.measurements.get("vbus_min", 0.0)) * 1e3
                        conv_ok = (dv3 <= 1.0) and (dvbus <= 1.0) and (err_h < 0.50)
                        tmax_conv = {
                            "ran": True,
                            "new_tran": new_tran,
                            "rows_half": hlog.data_rows,
                            "energy_err_pct_half": round(err_h, 6),
                            "delta_v3v3_mV": round(dv3, 4),
                            "delta_vbus_mV": round(dvbus, 4),
                            "converged": conv_ok,
                        }
                        if not conv_ok:
                            findings.append(
                                Finding(
                                    code="TB5_TMAX_CONVERGENCE_FAIL",
                                    severity=Severity.ERROR,
                                    category="spice_convergence",
                                    message=f"TB5 TMAX/2 did not converge within 1 mV / 0.5%: {tmax_conv}",
                                )
                            )

    err_count = sum(1 for f in findings if f.severity == Severity.ERROR)
    return CheckResult(
        check_id="SPICE_TB5_EXT1_AUDIT",
        name="SPICE TB5/EXT1 Energy Closure & TMAX/2 Convergence Audit",
        domain="native_spice",
        status=Status.PASS if err_count == 0 else Status.FAIL,
        proven_by="native_tool",
        summary=(
            f"TB5/EXT1: rows={log.data_rows}, log_energy_err={round(log_err_pct, 6) if log_err_pct is not None else None}%, "
            f"wf_trapz_err={round(wf_err_pct, 6) if wf_err_pct is not None else None}%, "
            f"wf_window_samples={wf_samples}, tmax_half={tmax_conv['converged'] if tmax_conv else 'not_requested'}."
        ),
        metrics={
            "data_rows": log.data_rows,
            "done_marker": log.done_marker,
            "failed_measurements": log.failed_measurements,
            "log_energy_err_pct": round(log_err_pct, 6) if log_err_pct is not None else None,
            "waveform_trapz_energy_err_pct": round(wf_err_pct, 6) if wf_err_pct is not None else None,
            "waveform_window_samples": wf_samples,
            "tmax_halving": tmax_conv,
            "model_applicability": "averaged_duty_behavioral_macro_only",
        },
        findings=findings,
        unknown_items=unknown_items,
        inputs=inputs,
    )


def audit_tb7_uvlo(spice_dir: Path) -> CheckResult:
    """Audit TB7 push-pull UVLO backfeed hazard vs open-drain candidate (T02 closure gate)."""
    log_p = spice_dir / "tb7_r6r2_cmp_uvlo_and_powerloss.log"
    log = parse_ngspice_log(log_p)
    if not log.exists:
        return CheckResult(
            check_id="SPICE_TB7_UVLO_AUDIT",
            name="SPICE TB7 Comparator UVLO Hazard Audit",
            domain="native_spice",
            status=Status.NOT_RUN,
            proven_by="native_tool",
            summary=f"Missing TB7 log: {log_p}",
        )

    pp_min_ma = log.measurements.get("i_rev_pp_uvlo_min", 0.0) * 1e3
    od_min_ma = log.measurements.get("i_rev_od_uvlo_min", 0.0) * 1e3
    od_ss_ua = log.measurements.get("i_rev_od_uvlo_ss", 0.0) * 1e6
    findings: List[Finding] = []
    if abs(pp_min_ma) > 100.0:
        findings.append(
            Finding(
                code="TB7_PUSHPULL_UVLO_BACKFEED_HAZARD",
                severity=Severity.ERROR,
                category="power_safety",
                message=(
                    f"Baseline push-pull TLV3201 exhibits {pp_min_ma:.3f} mA reverse backfeed during UVLO "
                    f"(|I| > 100 mA); open-drain candidate reduces peak to {od_min_ma:.3f} mA / SS {od_ss_ua:.3f} uA, "
                    f"requiring hardware ECO & real open-drain silicon verification before T02 closure."
                ),
                file=str(log_p),
                evidence={"pp_min_mA": round(pp_min_ma, 3), "od_min_mA": round(od_min_ma, 3), "od_ss_uA": round(od_ss_ua, 4)},
            )
        )

    return CheckResult(
        check_id="SPICE_TB7_UVLO_AUDIT",
        name="SPICE TB7 Comparator UVLO Hazard Audit",
        domain="native_spice",
        status=Status.FAIL if findings else Status.PASS,
        proven_by="native_tool",
        summary=f"TB7 UVLO: baseline push-pull={pp_min_ma:.3f} mA (HAZARD), open-drain candidate={od_min_ma:.3f} mA / {od_ss_ua:.4f} uA.",
        metrics={
            "i_rev_pp_uvlo_min_mA": round(pp_min_ma, 3),
            "i_rev_od_uvlo_min_mA": round(od_min_ma, 3),
            "i_rev_od_uvlo_ss_uA": round(od_ss_ua, 4),
            "data_rows": log.data_rows,
        },
        findings=findings,
        unknown_items=["Open-drain UVLO mitigation requires actual open-drain comparator BOM/PCB ECO and datasheet silicon verification."],
        inputs=[file_record(log_p)],
    )
