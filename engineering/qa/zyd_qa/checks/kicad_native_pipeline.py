"""Uniform KiCad 9 controlled zone-fill + CLI DRC + --schematic-parity + isolated read-only KiCad 10 cross-check.

Rules enforced:
  - Inspects local `kicad-cli pcb drc --help` dynamically; NEVER forces KiCad 10 `--refill-zones` onto KiCad 9.
  - On KiCad 9: fills zones via controlled `pcbnew.ZONE_FILLER` on an isolated verification copy, saves the
    verification copy, records exact pre-fill and post-fill SHA-256 hashes, then executes supported CLI DRC.
  - Executes native `--schematic-parity` whenever a matched `.kicad_sch` + `.kicad_pro` project exists; if
    schematic-parity cannot be executed (missing schematic or unsupported CLI flag), explicitly returns BLOCKED
    and NEVER substitutes plain DRC for schematic parity.
  - KiCad 10.0.7 runs ONLY on a separate isolated read-only temp copy (never `--save-board`, never writes back
    to KiCad 9 engineering files).
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..models import CheckResult, Finding, Severity, Status
from ..provenance import file_record, sha256_file, to_wsl_path
from ..runner import ToolInfo, _decode_output, detect_tools
from .drc_erc import analyze_drc_json, classify_schematic_parity, compare_drc_normalized

DEFAULT_KICAD10_WINDOWS = r"D:\AI-AR眼镜\codex-tools\kicad-10.0.7\bin\kicad-cli.exe"


def inspect_kicad_cli_flags(tool: ToolInfo, subcmd: str = "drc") -> Dict[str, Any]:
    """Query local `kicad-cli pcb drc --help` (or `sch erc --help`) to verify supported CLI flags."""
    if not tool.available or not tool.path:
        return {"available": False, "flags": [], "raw_help": ""}
    args = ["pcb", "drc", "--help"] if subcmd == "drc" else ["sch", "erc", "--help"]
    if tool.mode == "wsl":
        cmd_str = " ".join([shlex.quote(tool.path)] + [shlex.quote(a) for a in args])
        r = subprocess.run(["wsl", "-e", "bash", "-lc", cmd_str], capture_output=True, timeout=20)
    else:
        r = subprocess.run([tool.path] + args, capture_output=True, timeout=20)
    help_txt = _decode_output(r.stdout) + "\n" + _decode_output(r.stderr)
    known = [
        "--format",
        "--all-track-errors",
        "--schematic-parity",
        "--severity-all",
        "--severity-error",
        "--severity-warning",
        "--severity-exclusions",
        "--exit-code-violations",
        "--refill-zones",
        "--save-board",
    ]
    supported = [fl for fl in known if fl in help_txt]
    return {
        "available": r.returncode == 0,
        "version": tool.version,
        "mode": tool.mode,
        "path": tool.path,
        "supported_flags": supported,
        "supports_schematic_parity": "--schematic-parity" in supported,
        "supports_refill_zones": "--refill-zones" in supported,
        "supports_all_track_errors": "--all-track-errors" in supported,
    }


def detect_kicad10_readonly(explicit_path: Optional[str] = None) -> ToolInfo:
    """Detect isolated Windows KiCad 10.0.7 CLI strictly for read-only cross-check."""
    cands = [explicit_path, os.environ.get("KICAD10_CLI_BIN"), DEFAULT_KICAD10_WINDOWS]
    for c in cands:
        if c and os.path.isfile(c):
            try:
                r = subprocess.run([c, "--version"], capture_output=True, timeout=15)
                ver = _decode_output(r.stdout).strip().splitlines()[0] if r.stdout else "unknown"
                return ToolInfo("kicad10_cli", True, "native", os.path.abspath(c), ver)
            except Exception:
                pass
    return ToolInfo("kicad10_cli", False, "missing")


def _stage_board_project(
    pcb_path: Path,
    stage_root: Path,
    sch_path: Optional[Path] = None,
    pro_path: Optional[Path] = None,
    dru_path: Optional[Path] = None,
    fp_lib_table: Optional[Path] = None,
    sym_lib_table: Optional[Path] = None,
    footprints_dir: Optional[Path] = None,
    symbols_dir: Optional[Path] = None,
) -> Dict[str, Optional[Path]]:
    """Stage an isolated verification copy preserving `${KIPRJMOD}/../footprints` and `../symbols` resolution."""
    proj_dir = stage_root / "kicad_project"
    proj_dir.mkdir(parents=True, exist_ok=True)
    stem = pcb_path.stem
    src_dir = pcb_path.parent

    dst_pcb = proj_dir / f"{stem}.kicad_pcb"
    shutil.copy2(pcb_path, dst_pcb)

    sch_src = sch_path if sch_path and sch_path.exists() else (src_dir / f"{stem}.kicad_sch")
    dst_sch = None
    if sch_src.exists():
        dst_sch = proj_dir / f"{stem}.kicad_sch"
        shutil.copy2(sch_src, dst_sch)

    pro_src = pro_path if pro_path and pro_path.exists() else (src_dir / f"{stem}.kicad_pro")
    dst_pro = None
    if pro_src.exists():
        dst_pro = proj_dir / f"{stem}.kicad_pro"
        shutil.copy2(pro_src, dst_pro)

    dru_src = dru_path if dru_path and dru_path.exists() else (src_dir / f"{stem}.kicad_dru")
    dst_dru = None
    if dru_src.exists():
        dst_dru = proj_dir / f"{stem}.kicad_dru"
        shutil.copy2(dru_src, dst_dru)

    fp_tbl_src = fp_lib_table if fp_lib_table and fp_lib_table.exists() else (src_dir / "fp-lib-table")
    if fp_tbl_src.exists():
        shutil.copy2(fp_tbl_src, proj_dir / "fp-lib-table")

    sym_tbl_src = sym_lib_table if sym_lib_table and sym_lib_table.exists() else (src_dir / "sym-lib-table")
    if sym_tbl_src.exists():
        shutil.copy2(sym_tbl_src, proj_dir / "sym-lib-table")

    fp_dir_src = footprints_dir if footprints_dir and footprints_dir.exists() else (src_dir.parent / "footprints")
    if fp_dir_src.exists():
        shutil.copytree(fp_dir_src, stage_root / "footprints", dirs_exist_ok=True)

    sym_dir_src = symbols_dir if symbols_dir and symbols_dir.exists() else (src_dir.parent / "symbols")
    if sym_dir_src.exists():
        shutil.copytree(sym_dir_src, stage_root / "symbols", dirs_exist_ok=True)

    return {
        "pcb": dst_pcb,
        "sch": dst_sch,
        "pro": dst_pro,
        "dru": dst_dru,
        "proj_dir": proj_dir,
        "fp_lib_table": (proj_dir / "fp-lib-table") if (proj_dir / "fp-lib-table").exists() else None,
        "sym_lib_table": (proj_dir / "sym-lib-table") if (proj_dir / "sym-lib-table").exists() else None,
        "footprints_dir": (stage_root / "footprints") if (stage_root / "footprints").exists() else None,
        "symbols_dir": (stage_root / "symbols") if (stage_root / "symbols").exists() else None,
    }


def _run_pcbnew_zone_fill(pcb_copy: Path, use_wsl: bool, timeout_sec: int = 90) -> Dict[str, Any]:
    """Run KiCad 9 native pcbnew.ZONE_FILLER on an isolated copy and save back to that copy only."""
    target_str = to_wsl_path(pcb_copy) if use_wsl else str(pcb_copy.resolve())
    py_snippet = (
        "import json, pcbnew; "
        f"b = pcbnew.LoadBoard({target_str!r}); "
        "zones = b.Zones(); "
        "z_count = len(zones); "
        "filler = pcbnew.ZONE_FILLER(b); "
        "ok = bool(filler.Fill(zones)) if z_count > 0 else True; "
        f"b.Save({target_str!r}); "
        "print(json.dumps({'pcbnew_version': pcbnew.Version(), 'zone_count': z_count, 'fill_ok': ok}))"
    )
    cmd = ["wsl", "-e", "python3", "-c", py_snippet] if use_wsl else ["python3", "-c", py_snippet]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout_sec)
        out = _decode_output(r.stdout).strip()
        err = _decode_output(r.stderr).strip()
        parsed = {}
        for ln in reversed(out.splitlines()):
            if ln.strip().startswith("{"):
                try:
                    parsed = json.loads(ln.strip())
                    break
                except json.JSONDecodeError:
                    pass
        return {
            "returncode": r.returncode,
            "ok": r.returncode == 0 and bool(parsed.get("fill_ok", False)),
            "pcbnew_version": parsed.get("pcbnew_version"),
            "zone_count": parsed.get("zone_count"),
            "stdout": out,
            "stderr": err,
        }
    except subprocess.TimeoutExpired:
        return {"returncode": -999, "ok": False, "error": "ZONE_FILLER_TIMEOUT"}
    except Exception as exc:
        return {"returncode": -998, "ok": False, "error": str(exc)}


def run_kicad9_zone_fill_and_drc(
    pcb_path: Path,
    out_dir: Path,
    board_name: Optional[str] = None,
    sch_path: Optional[Path] = None,
    pro_path: Optional[Path] = None,
    dru_path: Optional[Path] = None,
    fp_lib_table: Optional[Path] = None,
    sym_lib_table: Optional[Path] = None,
    footprints_dir: Optional[Path] = None,
    symbols_dir: Optional[Path] = None,
    require_schematic_parity: bool = True,
    fail_on_schematic_parity: bool = True,
    fail_on_unconnected: bool = False,
    run_kicad10_crosscheck: bool = False,
    kicad9_tool: Optional[ToolInfo] = None,
    kicad10_path: Optional[str] = None,
    timeout_sec: int = 120,
) -> CheckResult:
    """Execute uniform KiCad 9 controlled ZONE_FILLER + CLI DRC + --schematic-parity (+ optional read-only K10)."""
    bname = board_name or pcb_path.stem
    if not pcb_path.exists():
        return CheckResult(
            check_id=f"KICAD9_PIPELINE:{bname}",
            name=f"KiCad 9 Native Fill+DRC+Parity Pipeline ({bname})",
            domain="native_kicad",
            status=Status.BLOCKED,
            proven_by="native_tool",
            summary=f"Target PCB does not exist: {pcb_path}",
            inputs=[file_record(pcb_path)],
        )

    tool = kicad9_tool or detect_tools().get("kicad_cli")
    if not tool or not tool.available or not tool.path:
        return CheckResult(
            check_id=f"KICAD9_PIPELINE:{bname}",
            name=f"KiCad 9 Native Fill+DRC+Parity Pipeline ({bname})",
            domain="native_kicad",
            status=Status.BLOCKED,
            proven_by="native_tool",
            summary="KiCad 9 kicad-cli not available.",
            inputs=[file_record(pcb_path)],
        )

    cli_caps = inspect_kicad_cli_flags(tool, subcmd="drc")
    out_dir.mkdir(parents=True, exist_ok=True)
    findings: List[Finding] = []
    unknown_items: List[str] = []

    with tempfile.TemporaryDirectory(prefix="zyd_qa02_k9_") as td:
        stage_root = Path(td) / "k9_stage"
        staged = _stage_board_project(
            pcb_path,
            stage_root,
            sch_path=sch_path,
            pro_path=pro_path,
            dru_path=dru_path,
            fp_lib_table=fp_lib_table,
            sym_lib_table=sym_lib_table,
            footprints_dir=footprints_dir,
            symbols_dir=symbols_dir,
        )
        staged_pcb = staged["pcb"]
        assert staged_pcb is not None

        pre_fill_sha = sha256_file(staged_pcb)
        pre_fill_bytes = staged_pcb.stat().st_size

        # 1. Controlled KiCad 9 pcbnew ZONE_FILLER on verification copy
        fill_res = _run_pcbnew_zone_fill(staged_pcb, use_wsl=(tool.mode == "wsl"), timeout_sec=timeout_sec)
        post_fill_sha = sha256_file(staged_pcb)
        post_fill_bytes = staged_pcb.stat().st_size

        if not fill_res.get("ok"):
            return CheckResult(
                check_id=f"KICAD9_PIPELINE:{bname}",
                name=f"KiCad 9 Native Fill+DRC+Parity Pipeline ({bname})",
                domain="native_kicad",
                status=Status.BLOCKED,
                proven_by="native_tool",
                summary=f"KiCad 9 pcbnew ZONE_FILLER failed on '{bname}': {fill_res}",
                metrics={"cli_capabilities": cli_caps, "zone_fill": fill_res},
                findings=[
                    Finding(
                        code="KICAD9_ZONE_FILL_FAILED",
                        severity=Severity.ERROR,
                        category="tool_blocked",
                        message=f"pcbnew.ZONE_FILLER failed: {fill_res}",
                        board=bname,
                    )
                ],
                inputs=[file_record(pcb_path)],
            )

        # Save filled verification copy into out_dir for full audit provenance (never touching original!)
        verif_copy = out_dir / f"{bname}_filled_k9_verify.kicad_pcb"
        shutil.copy2(staged_pcb, verif_copy)

        # 2. Check --schematic-parity feasibility (BLOCKED if required & unavailable; never substitute plain DRC!)
        has_matched_sch = staged["sch"] is not None and staged["sch"].exists()
        can_run_parity = bool(cli_caps.get("supports_schematic_parity")) and has_matched_sch
        parity_status = "EXECUTED" if can_run_parity else "BLOCKED"
        if require_schematic_parity and not can_run_parity:
            findings.append(
                Finding(
                    code="SCHEMATIC_PARITY_BLOCKED",
                    severity=Severity.ERROR,
                    category="schematic_parity",
                    message=(
                        f"Native --schematic-parity required for '{bname}' but cannot execute "
                        f"(matched_sch={has_matched_sch}, cli_flag={cli_caps.get('supports_schematic_parity')})."
                    ),
                    board=bname,
                )
            )

        # 3. Run KiCad 9 CLI DRC with ONLY flags verified in `--help` (NEVER KiCad 10 `--refill-zones`!)
        drc_out = out_dir / f"{bname}_k9_drc.json"
        drc_args = ["pcb", "drc", "--format", "json", "--severity-all"]
        if cli_caps.get("supports_all_track_errors"):
            drc_args.append("--all-track-errors")
        if can_run_parity:
            drc_args.append("--schematic-parity")
        drc_args.extend(["--output", to_wsl_path(drc_out) if tool.mode == "wsl" else str(drc_out), to_wsl_path(staged_pcb) if tool.mode == "wsl" else str(staged_pcb)])

        if tool.mode == "wsl":
            cmd_str = " ".join([shlex.quote(tool.path)] + [shlex.quote(a) for a in drc_args])
            r_drc = subprocess.run(["wsl", "-e", "bash", "-lc", cmd_str], capture_output=True, timeout=timeout_sec)
        else:
            r_drc = subprocess.run([tool.path] + drc_args, capture_output=True, timeout=timeout_sec)

        if not drc_out.exists():
            return CheckResult(
                check_id=f"KICAD9_PIPELINE:{bname}",
                name=f"KiCad 9 Native Fill+DRC+Parity Pipeline ({bname})",
                domain="native_kicad",
                status=Status.BLOCKED,
                proven_by="native_tool",
                summary=f"KiCad 9 CLI DRC did not produce output JSON (rc={r_drc.returncode}).",
                metrics={"drc_rc": r_drc.returncode, "stderr": _decode_output(r_drc.stderr)[:500]},
                inputs=[file_record(pcb_path)],
            )

        drc_res = analyze_drc_json(drc_out, board_name=bname, fail_on_unconnected=fail_on_unconnected)
        drc_raw = json.loads(drc_out.read_text(encoding="utf-8"))
        parity_breakdown = classify_schematic_parity(drc_raw.get("schematic_parity", []))

        # 4. Optional isolated read-only KiCad 10.0.7 cross-check (NEVER writes back!)
        k10_summary: Optional[Dict[str, Any]] = None
        if run_kicad10_crosscheck:
            k10_tool = detect_kicad10_readonly(kicad10_path)
            if not k10_tool.available or not k10_tool.path:
                k10_summary = {"status": Status.NOT_RUN.value, "reason": "KiCad 10 CLI not installed"}
            else:
                k10_caps = inspect_kicad_cli_flags(k10_tool, subcmd="drc")
                k10_stage = Path(td) / "k10_readonly_stage"
                k10_staged = _stage_board_project(
                    pcb_path,
                    k10_stage,
                    sch_path=sch_path,
                    pro_path=pro_path,
                    dru_path=dru_path,
                    fp_lib_table=fp_lib_table,
                    sym_lib_table=sym_lib_table,
                    footprints_dir=footprints_dir,
                    symbols_dir=symbols_dir,
                )
                k10_pcb = k10_staged["pcb"]
                assert k10_pcb is not None
                k10_pre_sha = sha256_file(k10_pcb)
                k10_drc_out = out_dir / f"{bname}_k10_readonly_drc.json"
                k10_args = [k10_tool.path, "pcb", "drc", "--format", "json", "--severity-all"]
                if k10_caps.get("supports_all_track_errors"):
                    k10_args.append("--all-track-errors")
                if k10_caps.get("supports_schematic_parity") and k10_staged["sch"]:
                    k10_args.append("--schematic-parity")
                if k10_caps.get("supports_refill_zones"):
                    k10_args.append("--refill-zones")  # NEVER --save-board!
                k10_args.extend(["--output", str(k10_drc_out), str(k10_pcb)])
                rk10 = subprocess.run(k10_args, capture_output=True, timeout=timeout_sec)
                k10_post_sha = sha256_file(k10_pcb)
                assert k10_pre_sha == k10_post_sha, "KiCad 10 cross-check must remain strictly read-only!"
                if k10_drc_out.exists():
                    k10_res = analyze_drc_json(k10_drc_out, board_name=f"{bname}_k10")
                    k10_raw = json.loads(k10_drc_out.read_text(encoding="utf-8"))
                    k10_diff = compare_drc_normalized(
                        drc_out,
                        k10_drc_out,
                        board_name=f"{bname}_k9_vs_k10",
                        allow_warning_increase=True,
                        allow_unconnected_increase=True,
                        allow_parity_increase=True,
                    )
                    k10_summary = {
                        "status": Status.PASS.value if k10_res.metrics["errors"] == drc_res.metrics["errors"] and k10_res.metrics["unconnected"] == drc_res.metrics["unconnected"] else Status.FAIL.value,
                        "kicad_version": k10_tool.version,
                        "read_only_verified": (k10_pre_sha == k10_post_sha),
                        "rc": rk10.returncode,
                        "drc_json": str(k10_drc_out),
                        "metrics": {
                            "errors": k10_res.metrics["errors"],
                            "shorts": k10_res.metrics["shorts"],
                            "warnings": k10_res.metrics["warnings"],
                            "unconnected": k10_res.metrics["unconnected"],
                            "schematic_parity": k10_res.metrics["schematic_parity"],
                        },
                        "parity_breakdown": classify_schematic_parity(k10_raw.get("schematic_parity", [])),
                        "delta_vs_k9": k10_diff.metrics["delta_by_bucket"],
                    }
                else:
                    k10_summary = {"status": Status.BLOCKED.value, "rc": rk10.returncode}

    # Combine findings & compute strict verdict
    for f in drc_res.findings:
        if f.severity == Severity.ERROR:
            if f.category == "schematic_parity" and not fail_on_schematic_parity:
                continue
            findings.append(f)

    if require_schematic_parity and not can_run_parity:
        final_status = Status.BLOCKED
    elif any(f.severity == Severity.ERROR for f in findings):
        final_status = Status.FAIL
    else:
        final_status = Status.PASS

    return CheckResult(
        check_id=f"KICAD9_PIPELINE:{bname}",
        name=f"KiCad 9 Native Fill+DRC+Parity Pipeline ({bname})",
        domain="native_kicad",
        status=final_status,
        proven_by="native_tool",
        summary=(
            f"{bname} KiCad {tool.version} (filled copy): err={drc_res.metrics['errors']}, "
            f"shorts={drc_res.metrics['shorts']}, warn={drc_res.metrics['warnings']}, "
            f"unconn={drc_res.metrics['unconnected']}, parity={drc_res.metrics['schematic_parity']} ({parity_status})."
        ),
        metrics={
            "cli_capabilities": cli_caps,
            "pre_fill_bytes": pre_fill_bytes,
            "pre_fill_sha256": pre_fill_sha,
            "post_fill_bytes": post_fill_bytes,
            "post_fill_sha256": post_fill_sha,
            "verification_copy": str(verif_copy),
            "zone_fill": fill_res,
            "drc_json": str(drc_out),
            "drc_rc": r_drc.returncode,
            "drc_metrics": drc_res.metrics,
            "schematic_parity_status": parity_status,
            "schematic_parity_breakdown": parity_breakdown,
            "library_resolution": {
                "fp_lib_table_present": staged["fp_lib_table"] is not None,
                "footprints_dir_present": staged["footprints_dir"] is not None,
                "sym_lib_table_present": staged["sym_lib_table"] is not None,
                "symbols_dir_present": staged["symbols_dir"] is not None,
            },
            "kicad10_readonly_crosscheck": k10_summary,
        },
        findings=findings,
        unknown_items=unknown_items,
        inputs=[file_record(pcb_path), file_record(verif_copy), file_record(drc_out)],
    )
