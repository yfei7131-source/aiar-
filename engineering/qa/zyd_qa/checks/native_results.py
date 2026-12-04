"""Unified native verification result reader & strict verdict engine (ngspice, KiCad, FreeCAD).

Strictly distinguishes:
  - PASS: Native tool ran and all mandatory checks passed.
  - FAIL: Native tool ran and >=1 assertion failed, DRC/ERC error occurred, or ngspice .meas/solver failed.
  - NOT_RUN: Native tool was not invoked / outputs absent without a blocking error.
  - BLOCKED: Tool missing/uninstalled, runtime ModuleNotFoundError/crash/timeout prevented native verification.
  - UNKNOWN: Precheck/heuristic-only artifact cannot prove native compliance.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..models import CheckResult, Finding, Severity, Status, rollup_status
from ..parsers.spice import ParsedNgspiceLog, parse_ngspice_log, parse_wrdata
from ..provenance import file_record
from .drc_erc import check_kicad_drc_erc_suite

R5R5_UNCONN_BASELINE: Dict[str, Optional[int]] = {
    "PCB1_Right_Main_r6r1": 147,
    "PCB2_Left_Sub_30mm_r6r1": 85,
    "PCB3_Right_Tail_USBC_r6r1": 27,
}


def evaluate_native_kicad(
    kicad_dir: Path,
    board_baselines: Optional[Dict[str, Optional[int]]] = None,
    include_probes: bool = True,
    fail_on_unconnected: bool = False,
    tool_available: Optional[bool] = None,
    execution_summary: Optional[Dict[str, Any]] = None,
) -> CheckResult:
    """Evaluate native KiCad DRC/ERC/probe JSON outputs with strict PASS/FAIL/NOT_RUN/BLOCKED semantics."""
    if not kicad_dir.exists() or not any(kicad_dir.glob("*.json")):
        if tool_available is False:
            return CheckResult(
                check_id="NATIVE_KICAD_T01",
                name="Native KiCad DRC/ERC & Probes (T01)",
                domain="native_kicad",
                status=Status.BLOCKED,
                proven_by="native_tool",
                summary=f"KiCad native verification BLOCKED: kicad-cli unavailable and no native outputs in '{kicad_dir}'.",
                unknown_items=["Native KiCad DRC/ERC not executed; heuristic geometry prechecks cannot substitute."],
            )
        return CheckResult(
            check_id="NATIVE_KICAD_T01",
            name="Native KiCad DRC/ERC & Probes (T01)",
            domain="native_kicad",
            status=Status.NOT_RUN,
            proven_by="native_tool",
            summary=f"KiCad native verification NOT_RUN: no DRC/ERC JSON files in '{kicad_dir}'.",
            unknown_items=["Native KiCad DRC/ERC has not been executed."],
        )

    sub_checks = check_kicad_drc_erc_suite(
        kicad_dir,
        board_baselines=board_baselines,
        include_probes=include_probes,
        fail_on_unconnected=fail_on_unconnected,
    )
    overall = rollup_status(sub_checks)

    boards_drc: Dict[str, Any] = {}
    schematics_erc: Dict[str, Any] = {}
    probes: Dict[str, Any] = {}
    findings: List[Finding] = []
    inputs: List[Dict[str, Any]] = []

    for sc in sub_checks:
        inputs.extend(sc.inputs)
        if sc.check_id.startswith("KICAD_DRC:"):
            b = sc.check_id.split(":", 1)[1]
            boards_drc[b] = {"status": sc.status.value, **sc.metrics}
        elif sc.check_id.startswith("KICAD_ERC:"):
            b = sc.check_id.split(":", 1)[1]
            schematics_erc[b] = {"status": sc.status.value, **sc.metrics}
        elif sc.check_id.startswith("KICAD_PROBE:"):
            p = sc.check_id.split(":", 1)[1]
            probes[p] = {"status": sc.status.value, **sc.metrics}
        # Propagate error findings (keep warning summary in metrics to avoid bloated payloads)
        for f in sc.findings:
            if f.severity == Severity.ERROR:
                findings.append(f)

    # Check if any task in execution_summary timed out or crashed
    if execution_summary:
        for t in execution_summary.get("tasks", []):
            tname = str(t.get("task") or "")
            if tname.startswith(("DRC:", "ERC:", "PROBE:")):
                tst = str(t.get("status") or "")
                if tst == "TIMEOUT":
                    overall = Status.BLOCKED if overall != Status.FAIL else Status.FAIL
                    findings.append(
                        Finding(
                            code="KICAD_TASK_TIMEOUT",
                            severity=Severity.ERROR,
                            category="timeout",
                            message=f"KiCad task '{tname}' timed out.",
                        )
                    )
                elif tst.startswith("EXCEPTION") or (isinstance(t.get("returncode"), int) and t["returncode"] != 0 and tst != "EXECUTED_RC0"):
                    overall = Status.FAIL
                    findings.append(
                        Finding(
                            code="KICAD_TASK_ERROR",
                            severity=Severity.ERROR,
                            category="tool_error",
                            message=f"KiCad task '{tname}' exited with status '{tst}'.",
                        )
                    )

    return CheckResult(
        check_id="NATIVE_KICAD_T01",
        name="Native KiCad DRC/ERC & Probes (T01)",
        domain="native_kicad",
        status=overall,
        proven_by="native_tool",
        summary=(
            f"T01 KiCad overall={overall.value}: {len(boards_drc)} DRC boards, "
            f"{len(schematics_erc)} ERC sheets, {len(probes)} rule probes, {len(findings)} error findings."
        ),
        metrics={
            "boards_drc": boards_drc,
            "schematics_erc": schematics_erc,
            "probes": probes,
        },
        findings=findings,
        inputs=inputs,
    )


def _eval_spice_metric(
    mid: str,
    name: str,
    log: ParsedNgspiceLog,
    key: str,
    scale: float,
    unit: str,
    cond_fn: Callable[[float], bool],
    threshold_str: str,
) -> Dict[str, Any]:
    if not log.exists:
        return {
            "metric_id": mid,
            "name": name,
            "value": None,
            "unit": unit,
            "threshold": threshold_str,
            "status": Status.NOT_RUN.value,
            "reason": f"Missing log {log.path.name}",
        }
    if log.has_fatal_error:
        return {
            "metric_id": mid,
            "name": name,
            "value": None,
            "unit": unit,
            "threshold": threshold_str,
            "status": Status.FAIL.value,
            "reason": f"Simulation solver/fatal error in {log.path.name}: {log.convergence_errors[:2]}",
        }
    if key in log.failed_measurements:
        return {
            "metric_id": mid,
            "name": name,
            "value": None,
            "unit": unit,
            "threshold": threshold_str,
            "status": Status.FAIL.value,
            "reason": f"ngspice measurement '{key}' FAILED in {log.path.name}",
        }
    if key not in log.measurements:
        return {
            "metric_id": mid,
            "name": name,
            "value": None,
            "unit": unit,
            "threshold": threshold_str,
            "status": Status.FAIL.value if log.error_lines else Status.NOT_RUN.value,
            "reason": f"Measurement '{key}' missing from {log.path.name}",
        }
    val = log.measurements[key] * scale
    ok = bool(cond_fn(val))
    return {
        "metric_id": mid,
        "name": name,
        "value": round(val, 6),
        "unit": unit,
        "threshold": threshold_str,
        "status": Status.PASS.value if ok else Status.FAIL.value,
    }


def evaluate_native_ngspice(
    spice_dir: Path,
    tool_available: Optional[bool] = None,
    require_extended: bool = True,
) -> CheckResult:
    """Evaluate native ngspice 42 logs + wrdata waveforms (M01..M16 + EXT1..EXT5) with honest failure detection."""
    expected_logs = {
        "tb1": spice_dir / "tb1_r6r1_repeated_hotswap.log",
        "tb3a": spice_dir / "tb3a_r6r1_exact_r5r5_stimulus.log",
        "tb3b": spice_dir / "tb3b_r6r1_overload_and_true_recovery.log",
        "tb5": spice_dir / "tb5_r6r1_lowsoc_power_balanced.log",
        "tb5_leg": spice_dir / "tb5_r6r1_lowsoc_legacy_inductor_sens.log",
        "tb6": spice_dir / "tb6_r6r1_reverse_quantified.log",
        "tb6_all4": spice_dir / "tb6_r6r1_reverse_all4_branches.log",
        "mod1": spice_dir / "mod1_ideal_diode_polarity_and_failsafe.log",
        "mod2": spice_dir / "mod2_hotswap_cboot330p_clamp.log",
        "mod3": spice_dir / "mod3_buck_ldo_power_balance.log",
    }

    parsed: Dict[str, ParsedNgspiceLog] = {k: parse_ngspice_log(p) for k, p in expected_logs.items()}
    any_present = any(v.exists for v in parsed.values())

    if not any_present:
        if tool_available is False:
            return CheckResult(
                check_id="NATIVE_SPICE_T02",
                name="Native ngspice 16-Metric & Extended Verification (T02)",
                domain="native_spice",
                status=Status.BLOCKED,
                proven_by="native_tool",
                summary=f"ngspice verification BLOCKED: ngspice unavailable and no logs in '{spice_dir}'.",
                unknown_items=["Native ngspice simulation not executed; Python ODE prechecks cannot substitute."],
            )
        return CheckResult(
            check_id="NATIVE_SPICE_T02",
            name="Native ngspice 16-Metric & Extended Verification (T02)",
            domain="native_spice",
            status=Status.NOT_RUN,
            proven_by="native_tool",
            summary=f"ngspice verification NOT_RUN: no simulation logs found in '{spice_dir}'.",
            unknown_items=["Native ngspice simulation has not been executed."],
        )

    metrics_16 = [
        _eval_spice_metric("M01", "TB1_vbus_min", parsed["tb1"], "vbus_min", 1.0, "V", lambda v: v >= 3.30, ">= 3.30 V"),
        _eval_spice_metric("M02", "TB1_irr_max", parsed["tb1"], "irr_max", 1e3, "mA", lambda v: v <= 100.0, "<= 100.0 mA"),
        _eval_spice_metric("M03", "TB1_ilr_max", parsed["tb1"], "ilr_max", 1e3, "mA", lambda v: v <= 100.0, "<= 100.0 mA"),
        _eval_spice_metric("M04", "TB1_irb_min", parsed["tb1"], "irb_min", 1e3, "mA", lambda v: v >= -100.0, ">= -100.0 mA"),
        _eval_spice_metric("M05", "TB1_ilb_min", parsed["tb1"], "ilb_min", 1e3, "mA", lambda v: v >= -100.0, ">= -100.0 mA"),
        _eval_spice_metric("M06", "TB3_i_pk_step", parsed["tb3b"], "i_pk_step", 1e3, "mA", lambda v: v <= 100.0, "<= 100.0 mA"),
        _eval_spice_metric("M07", "TB3_i_ss_ovl", parsed["tb3b"], "i_ss_ovl", 1e3, "mA", lambda v: 45.0 <= v <= 68.0, "45.0..68.0 mA"),
        _eval_spice_metric("M08", "TB3_p_pass_ovl", parsed["tb3b"], "p_pass_ovl", 1e3, "mW", lambda v: v <= 250.0, "<= 250.0 mW"),
        _eval_spice_metric("M09", "TB3B_vout_rec", parsed["tb3b"], "vout_rec", 1.0, "V", lambda v: v >= 3.90, ">= 3.90 V (TB3-B)"),
        _eval_spice_metric("M10", "TB3_i_pk_rec", parsed["tb3b"], "i_pk_rec", 1e3, "mA", lambda v: v <= 100.0, "<= 100.0 mA"),
        _eval_spice_metric("M11", "TB5_vbus_min", parsed["tb5"], "vbus_min", 1.0, "V", lambda v: v >= 3.10, ">= 3.10 V"),
        _eval_spice_metric("M12", "TB5_v3v3_min", parsed["tb5"], "v3v3_min", 1.0, "V", lambda v: v >= 3.00, ">= 3.00 V"),
        _eval_spice_metric("M13", "TB5_v1v8_min", parsed["tb5"], "v1v8_min", 1.0, "V", lambda v: v >= 1.71, ">= 1.71 V"),
        _eval_spice_metric("M14", "TB6_i_rev_pk", parsed["tb6"], "i_rev_pk", 1e3, "mA", lambda v: abs(v) <= 100.0, "|I| <= 100.0 mA"),
        _eval_spice_metric("M15", "TB6_q_rev_coulomb", parsed["tb6"], "q_rev_coulomb", 1e6, "uC", lambda v: v <= 0.20, "<= 0.20 uC"),
        _eval_spice_metric("M16", "TB6_i_rev_ss", parsed["tb6"], "i_rev_ss", 1e6, "uA", lambda v: abs(v) <= 5.0, "|I| <= 5.0 uA"),
    ]

    ext_checks: List[Dict[str, Any]] = []
    # EXT1: Independent TB5 energy closure (explicitly distinguishes meas failure vs NOT_RUN!)
    tb5_log = parsed["tb5"]
    req_e_keys = ("e_in_tot", "e_out_tot", "e_loss_tot", "e_sto_start", "e_sto_end")
    if not tb5_log.exists:
        ext_checks.append(
            {"metric_id": "EXT1", "name": "TB5_independent_energy_balance_err", "value": None, "unit": "%", "threshold": "< 0.50 %", "status": Status.NOT_RUN.value}
        )
    elif any(k in tb5_log.failed_measurements for k in req_e_keys):
        failed_k = [k for k in req_e_keys if k in tb5_log.failed_measurements]
        ext_checks.append(
            {
                "metric_id": "EXT1",
                "name": "TB5_independent_energy_balance_err",
                "value": None,
                "unit": "%",
                "threshold": "< 0.50 %",
                "status": Status.FAIL.value,
                "reason": f"ngspice .meas failed for {failed_k} (log errors: {tb5_log.error_lines[:2]})",
            }
        )
    elif all(k in tb5_log.measurements for k in req_e_keys):
        ein = tb5_log.measurements["e_in_tot"]
        eout = tb5_log.measurements["e_out_tot"]
        eloss = tb5_log.measurements["e_loss_tot"]
        desto = tb5_log.measurements["e_sto_end"] - tb5_log.measurements["e_sto_start"]
        err_pct = abs(ein - (eout + eloss + desto)) / max(abs(ein), 1e-12) * 100.0
        ext_checks.append(
            {
                "metric_id": "EXT1",
                "name": "TB5_independent_energy_balance_err",
                "value": round(err_pct, 6),
                "unit": "%",
                "threshold": "< 0.50 %",
                "status": Status.PASS.value if err_pct < 0.50 else Status.FAIL.value,
            }
        )
    else:
        ext_checks.append(
            {
                "metric_id": "EXT1",
                "name": "TB5_independent_energy_balance_err",
                "value": None,
                "unit": "%",
                "threshold": "< 0.50 %",
                "status": Status.FAIL.value if tb5_log.error_lines else Status.NOT_RUN.value,
                "reason": "Missing required TB5 energy measurements.",
            }
        )

    # EXT2: TB6 all-4 branches + WC (+5mV Vos)
    tb6_4 = parsed["tb6_all4"]
    if not tb6_4.exists:
        ext_checks.append(
            {"metric_id": "EXT2", "name": "TB6_all4_plus_WC_pass_count", "value": None, "unit": "count", "threshold": "== 5/5", "status": Status.NOT_RUN.value}
        )
    elif tb6_4.has_fatal_error:
        ext_checks.append(
            {"metric_id": "EXT2", "name": "TB6_all4_plus_WC_pass_count", "value": None, "unit": "count", "threshold": "== 5/5", "status": Status.FAIL.value, "reason": "Fatal error in tb6_all4"}
        )
    else:
        br_ok = 0
        for br in ("rb", "lb", "rr", "lr", "wc"):
            pk = tb6_4.measurements.get(f"i_rev_pk_{br}")
            qr = tb6_4.measurements.get(f"q_rev_{br}")
            ss = tb6_4.measurements.get(f"i_rev_ss_{br}")
            if pk is not None and qr is not None and ss is not None:
                if abs(pk) * 1e3 <= 100.0 and qr * 1e6 <= 0.20 and abs(ss) * 1e6 <= 5.0:
                    br_ok += 1
        ext_checks.append(
            {
                "metric_id": "EXT2",
                "name": "TB6_all4_plus_WC_pass_count",
                "value": float(br_ok),
                "unit": "count",
                "threshold": "== 5/5",
                "status": Status.PASS.value if br_ok >= 5 else Status.FAIL.value,
            }
        )

    # EXT3, EXT4A, EXT4B
    ext_checks.append(
        _eval_spice_metric("EXT3", "TB5_legacy_480mOhm_v3v3_min", parsed["tb5_leg"], "v3v3_min", 1.0, "V", lambda v: v >= 3.00, ">= 3.00 V")
    )
    ext_checks.append(
        _eval_spice_metric("EXT4A", "MOD1_vcc_cmp_min", parsed["mod1"], "vcc_min", 1.0, "V", lambda v: v >= 2.70, ">= 2.70 V")
    )
    ext_checks.append(
        _eval_spice_metric("EXT4B", "MOD1_cm_margin_inp", parsed["mod1"], "cm_margin_p", 1.0, "V", lambda v: v >= 0.05, ">= 0.05 V")
    )

    # EXT5: Independent wrdata raw waveform tail-oscillation check
    wf_path = spice_dir / "tb3b_r6r1_overload_and_true_recovery.txt"
    parsed_wf = parse_wrdata(wf_path)
    if parsed_wf is None:
        ext_checks.append(
            {"metric_id": "EXT5", "name": "TB3B_raw_waveform_ovl_ripple_std", "value": None, "unit": "mA", "threshold": "<= 1.0 mA", "status": Status.NOT_RUN.value}
        )
    else:
        _, rows = parsed_wf
        ovl_vals = [r[1] * 1e3 for r in rows if len(r) >= 2 and 5.5e-3 <= r[0] <= 7.8e-3]
        if len(ovl_vals) >= 10:
            mean_v = sum(ovl_vals) / len(ovl_vals)
            std_v = math.sqrt(sum((x - mean_v) ** 2 for x in ovl_vals) / len(ovl_vals))
            ext_checks.append(
                {
                    "metric_id": "EXT5",
                    "name": "TB3B_raw_waveform_ovl_ripple_std",
                    "value": round(std_v, 6),
                    "unit": "mA",
                    "threshold": "<= 1.0 mA",
                    "status": Status.PASS.value if std_v <= 1.0 else Status.FAIL.value,
                }
            )
        else:
            ext_checks.append(
                {"metric_id": "EXT5", "name": "TB3B_raw_waveform_ovl_ripple_std", "value": None, "unit": "mA", "threshold": "<= 1.0 mA", "status": Status.FAIL.value, "reason": "Insufficient samples in 5.5..7.8ms window"}
            )

    findings: List[Finding] = []
    # Report any log-level failed measurements or solver errors across all logs
    for k, plog in parsed.items():
        if plog.failed_measurements:
            findings.append(
                Finding(
                    code="SPICE_MEAS_FAILED",
                    severity=Severity.ERROR,
                    category="spice_measurement_failure",
                    message=f"ngspice log '{plog.path.name}' had failed .meas directives: {plog.failed_measurements}.",
                    file=str(plog.path),
                    evidence={"failed_measurements": plog.failed_measurements, "errors": plog.error_lines},
                )
            )
        if plog.convergence_errors:
            findings.append(
                Finding(
                    code="SPICE_SOLVER_ERROR",
                    severity=Severity.ERROR,
                    category="spice_solver_failure",
                    message=f"ngspice log '{plog.path.name}' encountered convergence/fatal errors.",
                    file=str(plog.path),
                    evidence={"convergence_errors": plog.convergence_errors},
                )
            )

    all_checked = metrics_16 + (ext_checks if require_extended else [])
    for m in all_checked:
        if m["status"] == Status.FAIL.value:
            findings.append(
                Finding(
                    code=f"SPICE_METRIC_FAIL_{m['metric_id']}",
                    severity=Severity.ERROR,
                    category="spice_metric",
                    message=f"{m['metric_id']} ({m['name']}) FAILED: value={m['value']} {m['unit']} (threshold {m['threshold']}). {m.get('reason', '')}",
                    evidence=m,
                )
            )

    statuses = {m["status"] for m in all_checked}
    if Status.FAIL.value in statuses or any(f.severity == Severity.ERROR for f in findings):
        overall = Status.FAIL
    elif Status.NOT_RUN.value in statuses:
        overall = Status.NOT_RUN
    elif statuses == {Status.PASS.value}:
        overall = Status.PASS
    else:
        overall = Status.UNKNOWN

    p16 = sum(1 for m in metrics_16 if m["status"] == Status.PASS.value)
    f16 = sum(1 for m in metrics_16 if m["status"] == Status.FAIL.value)
    nr16 = sum(1 for m in metrics_16 if m["status"] == Status.NOT_RUN.value)

    tb3a_vout = parsed["tb3a"].measurements.get("vout_rec") if parsed["tb3a"].exists else None
    unknown_items: List[str] = []
    if tb3a_vout is not None and tb3a_vout < 3.90:
        unknown_items.append(
            f"TB3-A exact R5-R5 stimulus yields vout_rec={tb3a_vout:.6f}V (<3.90V Ohm's Law bound); M09 relies on TB3-B stimulus pending D08-B sign-off."
        )

    inputs = [file_record(p) for p in expected_logs.values() if p.exists()]
    if wf_path.exists():
        inputs.append(file_record(wf_path))

    return CheckResult(
        check_id="NATIVE_SPICE_T02",
        name="Native ngspice 16-Metric & Extended Verification (T02)",
        domain="native_spice",
        status=overall,
        proven_by="native_tool",
        summary=(
            f"T02 ngspice overall={overall.value}: historical 16-metrics PASS={p16}/16, FAIL={f16}, NOT_RUN={nr16}; "
            f"extended PASS={sum(1 for e in ext_checks if e['status'] == 'PASS')}/{len(ext_checks)}."
        ),
        metrics={
            "historical_16_pass": p16,
            "historical_16_fail": f16,
            "historical_16_not_run": nr16,
            "metrics_16": metrics_16,
            "extended_checks": ext_checks,
            "tb3a_legacy_stimulus_vout_rec_V": round(tb3a_vout, 6) if tb3a_vout is not None else None,
        },
        findings=findings,
        unknown_items=unknown_items,
        inputs=inputs,
    )


def evaluate_native_freecad(
    cad_dir: Path,
    tool_available: Optional[bool] = None,
) -> CheckResult:
    """Evaluate native FreeCAD 1.1.3 90/90 + 153/153 + 4 power-envelope verification results."""
    rep_p = cad_dir / "freecad_r6r1_full90_report.json"
    log_candidates = [cad_dir / "freecad.log", cad_dir / "freecad_r6r1.log"]
    log_p = next((p for p in log_candidates if p.exists()), None)

    if not rep_p.exists():
        log_txt = log_p.read_text(encoding="utf-8", errors="ignore") if log_p else ""
        if log_p and any(k in log_txt for k in ("ModuleNotFoundError", "ImportError", "No module named", "Traceback", "TIMEOUT")):
            return CheckResult(
                check_id="NATIVE_FREECAD_T03",
                name="Native FreeCAD Mechanical Assembly & Envelope Audit (T03)",
                domain="native_freecad",
                status=Status.BLOCKED,
                proven_by="native_tool",
                summary=f"FreeCAD execution BLOCKED by runtime/environment error in '{log_p.name}'.",
                findings=[
                    Finding(
                        code="FREECAD_RUNTIME_BLOCKED",
                        severity=Severity.ERROR,
                        category="tool_blocked",
                        message=f"FreeCAD failed to import/run: {log_txt.strip().splitlines()[-1] if log_txt.strip() else 'unknown error'}",
                        file=str(log_p),
                    )
                ],
                inputs=[file_record(log_p)],
            )
        if tool_available is False:
            return CheckResult(
                check_id="NATIVE_FREECAD_T03",
                name="Native FreeCAD Mechanical Assembly & Envelope Audit (T03)",
                domain="native_freecad",
                status=Status.BLOCKED,
                proven_by="native_tool",
                summary=f"FreeCAD verification BLOCKED: FreeCAD binary unavailable and missing '{rep_p.name}'.",
                inputs=[file_record(rep_p)],
            )
        return CheckResult(
            check_id="NATIVE_FREECAD_T03",
            name="Native FreeCAD Mechanical Assembly & Envelope Audit (T03)",
            domain="native_freecad",
            status=Status.NOT_RUN,
            proven_by="native_tool",
            summary=f"FreeCAD verification NOT_RUN: missing '{rep_p}'.",
            inputs=[file_record(rep_p)],
        )

    try:
        d = json.loads(rep_p.read_text(encoding="utf-8"))
    except Exception as exc:
        return CheckResult(
            check_id="NATIVE_FREECAD_T03",
            name="Native FreeCAD Mechanical Assembly & Envelope Audit (T03)",
            domain="native_freecad",
            status=Status.FAIL,
            proven_by="native_tool",
            summary=f"Failed to parse FreeCAD report '{rep_p}': {exc}",
            findings=[
                Finding(code="FREECAD_JSON_PARSE_ERROR", severity=Severity.ERROR, category="parse_error", message=str(exc), file=str(rep_p))
            ],
            inputs=[file_record(rep_p)],
        )

    findings: List[Finding] = []
    shell_pairs = d.get("total_internal_vs_shell_pairs_checked", 0)
    excluded = d.get("excluded_pairs", -1)
    int_pairs = d.get("total_internal_vs_internal_pairs_checked", 0)
    pwr_env = d.get("r6r1_power_block_envelopes_checked", 0)
    int_col = d.get("internal_vs_internal_collisions", -1)
    shell_col = d.get("internal_vs_shell_wall_collisions", -1)
    pwr_prot = d.get("r6r1_power_envelope_protrusions", -1)
    step_bytes = d.get("step_size_bytes", 0)

    if shell_pairs != 90:
        findings.append(Finding(code="CAD_SHELL_PAIRS_INCOMPLETE", severity=Severity.ERROR, category="cad_coverage", message=f"Expected 90 internal-vs-shell pairs, got {shell_pairs}.", file=str(rep_p)))
    if excluded != 0:
        findings.append(Finding(code="CAD_EXCLUDED_PAIRS_NONZERO", severity=Severity.ERROR, category="cad_coverage", message=f"Expected 0 excluded pairs, got {excluded}.", file=str(rep_p)))
    if int_pairs != 153:
        findings.append(Finding(code="CAD_INTERNAL_PAIRS_INCOMPLETE", severity=Severity.ERROR, category="cad_coverage", message=f"Expected 153 internal-vs-internal pairs, got {int_pairs}.", file=str(rep_p)))
    if pwr_env < 4:
        findings.append(Finding(code="CAD_PWR_ENVELOPES_INCOMPLETE", severity=Severity.ERROR, category="cad_coverage", message=f"Expected >=4 R6-R1 power envelopes, got {pwr_env}.", file=str(rep_p)))
    if int_col != 0:
        findings.append(Finding(code="CAD_INTERNAL_COLLISION", severity=Severity.ERROR, category="cad_collision", message=f"Detected {int_col} internal-vs-internal collisions.", file=str(rep_p), evidence={"details": d.get("details_int_vs_int", [])}))
    if shell_col != 0:
        findings.append(Finding(code="CAD_SHELL_COLLISION", severity=Severity.ERROR, category="cad_collision", message=f"Detected {shell_col} internal-vs-shell wall collisions.", file=str(rep_p), evidence={"details": d.get("details_int_vs_shell", [])}))
    if pwr_prot != 0:
        findings.append(Finding(code="CAD_PWR_ENVELOPE_PROTRUSION", severity=Severity.ERROR, category="cad_collision", message=f"Detected {pwr_prot} power-envelope protrusions.", file=str(rep_p), evidence={"details": d.get("details_pwr_protrusions", [])}))
    if step_bytes <= 1000:
        findings.append(Finding(code="CAD_STEP_MISSING_OR_EMPTY", severity=Severity.ERROR, category="cad_artifact", message=f"STEP export invalid/empty ({step_bytes} bytes).", file=str(rep_p)))

    ok = len(findings) == 0
    inputs = [file_record(rep_p)]
    if log_p:
        inputs.append(file_record(log_p))

    return CheckResult(
        check_id="NATIVE_FREECAD_T03",
        name="Native FreeCAD Mechanical Assembly & Envelope Audit (T03)",
        domain="native_freecad",
        status=Status.PASS if ok else Status.FAIL,
        proven_by="native_tool",
        summary=(
            f"T03 FreeCAD {d.get('freecad_version', 'unknown')} overall={'PASS' if ok else 'FAIL'}: "
            f"{shell_pairs}/90 shell + {int_pairs}/153 int + {pwr_env}/4 pwr_envelopes, "
            f"excluded={excluded}, collisions={max(0, int_col) + max(0, shell_col) + max(0, pwr_prot)}, STEP={step_bytes}B."
        ),
        metrics={
            "freecad_version": d.get("freecad_version"),
            "total_internal_vs_shell_pairs_checked": shell_pairs,
            "excluded_pairs": excluded,
            "total_internal_vs_internal_pairs_checked": int_pairs,
            "r6r1_power_block_envelopes_checked": pwr_env,
            "internal_vs_internal_collisions": int_col,
            "internal_vs_shell_wall_collisions": shell_col,
            "r6r1_power_envelope_protrusions": pwr_prot,
            "step_size_bytes": step_bytes,
            "verdict": d.get("verdict"),
        },
        findings=findings,
        inputs=inputs,
    )


def evaluate_native_suite(
    kicad_dir: Optional[Path] = None,
    spice_dir: Optional[Path] = None,
    cad_dir: Optional[Path] = None,
    board_baselines: Optional[Dict[str, Optional[int]]] = None,
    include_probes: bool = True,
    fail_on_unconnected: bool = False,
    require_extended_spice: bool = True,
    tools_detected: Optional[Dict[str, Any]] = None,
) -> List[CheckResult]:
    """Unified T01 (KiCad) + T02 (ngspice) + T03 (FreeCAD) native result evaluation."""
    td = tools_detected or {}
    k_avail = td.get("kicad_cli", {}).get("available") if "kicad_cli" in td else None
    s_avail = td.get("ngspice", {}).get("available") if "ngspice" in td else None
    f_avail = td.get("freecad", {}).get("available") if "freecad" in td else None

    out: List[CheckResult] = []
    if kicad_dir is not None:
        out.append(
            evaluate_native_kicad(
                kicad_dir,
                board_baselines=board_baselines,
                include_probes=include_probes,
                fail_on_unconnected=fail_on_unconnected,
                tool_available=k_avail,
            )
        )
    if spice_dir is not None:
        out.append(
            evaluate_native_ngspice(
                spice_dir,
                tool_available=s_avail,
                require_extended=require_extended_spice,
            )
        )
    if cad_dir is not None:
        out.append(evaluate_native_freecad(cad_dir, tool_available=f_avail))
    return out
