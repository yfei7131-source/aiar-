"""One-click validation orchestrator: tool detection (native + WSL2), input SHA256, timeouts, archiving, and ZIP packing."""
from __future__ import annotations

import datetime
import json
import os
import platform
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .checks.consistency import (
    check_bom_consistency,
    check_sch_pcb_consistency,
    check_spice_hw_consistency,
)
from .checks.diff_guard import diff_package_suite
from .checks.native_results import (
    R5R5_UNCONN_BASELINE,
    evaluate_native_freecad,
    evaluate_native_kicad,
    evaluate_native_ngspice,
)
from .checks.schematic_pcb_audit import audit_dru_coverage, audit_pcb, audit_schematic
from .models import CheckResult, Finding, Severity, Status, ValidationReport
from .parsers.bom import parse_bom_csv
from .parsers.kicad_pcb import ParsedPCB, parse_kicad_pcb
from .parsers.kicad_sch import ParsedSchematic, parse_kicad_sch
from .parsers.spice import parse_spice_library, parse_spice_netlist
from .provenance import (
    archive_executed_inputs,
    file_record,
    pack_results_zip,
    probe_git_info,
    to_wsl_path,
    verify_manifest_json,
    write_sha256sums,
)


@dataclass
class ToolInfo:
    name: str
    available: bool
    mode: str  # native | wsl | missing
    path: Optional[str] = None
    version: str = "NOT_INSTALLED"
    extra_env: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "available": self.available,
            "mode": self.mode,
            "path": self.path,
            "version": self.version,
            "extra_env": dict(self.extra_env),
        }


def _decode_output(raw: Optional[bytes | str]) -> str:
    """Safely decode subprocess stdout/stderr (handles mixed Windows wsl.exe UTF-16LE prefix + UTF-8 body)."""
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw
    if not raw:
        return ""
    # wsl.exe on Windows may emit a UTF-16LE warning line followed by UTF-8 stderr from the Linux child process.
    if b"\x00" in raw:
        # Split on UTF-16LE CRLF or LF boundaries so mixed UTF-16LE prefix + UTF-8 tail both decode cleanly.
        parts = raw.split(b"\r\x00\n\x00")
        if len(parts) > 1:
            decoded_parts: List[str] = []
            for idx, part in enumerate(parts):
                if idx < len(parts) - 1:
                    decoded_parts.append(part.decode("utf-16-le", errors="replace").replace("\ufeff", ""))
                else:
                    if b"\x00" in part:
                        decoded_parts.append(part.decode("utf-16-le", errors="replace").replace("\ufeff", ""))
                    else:
                        decoded_parts.append(part.decode("utf-8", errors="replace"))
            return "\n".join(decoded_parts)
        try:
            return raw.decode("utf-16-le", errors="replace").replace("\ufeff", "")
        except Exception:
            pass
    return raw.decode("utf-8", errors="replace")


def _clean_version_line(stdout: str, stderr: str, rc: int) -> str:
    combined = (stdout or "") + "\n" + (stderr or "")
    for ln in combined.splitlines():
        s = ln.strip()
        if not s:
            continue
        # Skip WSL localhost proxy notice noise or ngspice banner asterisks
        if s.startswith("wsl:") or set(s) <= {"*", "-", "="}:
            continue
        return s[:180]
    return f"rc={rc}"


def _probe_native_cmd(exe: str, ver_args: List[str], env_extra: Optional[Dict[str, str]] = None) -> Optional[str]:
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    try:
        r = subprocess.run([exe] + ver_args, capture_output=True, timeout=20, env=env)
        out_s = _decode_output(r.stdout)
        err_s = _decode_output(r.stderr)
        if r.returncode == 0 or out_s.strip() or err_s.strip():
            return _clean_version_line(out_s, err_s, r.returncode)
    except Exception:
        return None
    return None


def _probe_wsl_cmd(bash_cmd: str) -> Optional[Tuple[int, str, str]]:
    if os.name != "nt" or not shutil.which("wsl"):
        return None
    try:
        r = subprocess.run(["wsl", "-e", "bash", "-lc", bash_cmd], capture_output=True, timeout=25)
        return (r.returncode, _decode_output(r.stdout), _decode_output(r.stderr))
    except Exception:
        return None


def _find_native_file(explicit: Optional[str], env_key: str, names: Sequence[str], globs: Sequence[str]) -> Optional[str]:
    cands: List[str] = []
    if explicit:
        cands.append(explicit)
    if os.environ.get(env_key):
        cands.append(os.environ[env_key])
    for n in names:
        w = shutil.which(n)
        if w:
            cands.append(w)
    cands.extend(globs)
    for c in cands:
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    return None


def detect_tools(
    kicad_cli: Optional[str] = None,
    ngspice: Optional[str] = None,
    freecad: Optional[str] = None,
    allow_wsl: bool = True,
) -> Dict[str, ToolInfo]:
    """Auto-detect kicad-cli, ngspice, and FreeCAD (supporting native Windows/Linux AND Windows->WSL2 bridge)."""
    tools: Dict[str, ToolInfo] = {}

    # 1. KiCad CLI (prefer KiCad 9.0.9 native or WSL matching R5-R6-R1 baseline, fallback to installed versions)
    k_native = _find_native_file(
        kicad_cli,
        "KICAD_CLI_BIN",
        ["kicad-cli", "kicad-cli.exe"],
        [
            r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe",
            r"C:\Program Files\KiCad\9.0.9\bin\kicad-cli.exe",
            r"D:\ZYD-Toolchain\KiCad\9.0\bin\kicad-cli.exe",
            "/usr/bin/kicad-cli",
        ],
    )
    if k_native:
        ver = _probe_native_cmd(k_native, ["--version"]) or "unknown"
        tools["kicad_cli"] = ToolInfo("kicad_cli", True, "native", k_native, ver)
    elif allow_wsl and os.name == "nt":
        res = _probe_wsl_cmd("which kicad-cli && kicad-cli --version")
        if res and res[0] == 0 and res[1].strip():
            lines = [ln.strip() for ln in res[1].splitlines() if ln.strip()]
            kpath = lines[0]
            kver = lines[1] if len(lines) > 1 else "unknown"
            tools["kicad_cli"] = ToolInfo("kicad_cli", True, "wsl", kpath, kver)
        else:
            tools["kicad_cli"] = ToolInfo("kicad_cli", False, "missing")
    else:
        tools["kicad_cli"] = ToolInfo("kicad_cli", False, "missing")

    # 2. ngspice
    s_native = _find_native_file(
        ngspice,
        "NGSPICE_BIN",
        ["ngspice_con", "ngspice_con.exe", "ngspice", "ngspice.exe"],
        [
            r"C:\Spice64\bin\ngspice_con.exe",
            r"C:\ngspice\Spice64\bin\ngspice_con.exe",
            r"D:\ZYD-Toolchain\ngspice\Spice64\bin\ngspice_con.exe",
            r"D:\ZYD-Toolchain\ngspice\bin\ngspice_con.exe",
            "/usr/bin/ngspice",
        ],
    )
    if s_native:
        ver = _probe_native_cmd(s_native, ["--version"]) or "unknown"
        tools["ngspice"] = ToolInfo("ngspice", True, "native", s_native, ver)
    elif allow_wsl and os.name == "nt":
        res = _probe_wsl_cmd("which ngspice && ngspice --version | head -n 5")
        if res and res[0] == 0 and res[1].strip():
            lines = [ln.strip() for ln in res[1].splitlines() if ln.strip()]
            spath = lines[0]
            sver = _clean_version_line("\n".join(lines[1:]), "", 0)
            tools["ngspice"] = ToolInfo("ngspice", True, "wsl", spath, sver)
        else:
            tools["ngspice"] = ToolInfo("ngspice", False, "missing")
    else:
        tools["ngspice"] = ToolInfo("ngspice", False, "missing")

    # 3. FreeCAD (check native freecadcmd/FreeCADCmd.exe or WSL FreeCAD python w/ PYTHONPATH)
    f_native = _find_native_file(
        freecad,
        "FREECAD_BIN",
        ["FreeCADCmd.exe", "FreeCADCmd", "freecadcmd"],
        [
            r"C:\Program Files\FreeCAD 1.1\bin\FreeCADCmd.exe",
            r"C:\Program Files\FreeCAD 1.1.3\bin\FreeCADCmd.exe",
            r"D:\ZYD-Toolchain\freecad\bin\FreeCADCmd.exe",
            "/mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd",
            "/usr/bin/freecadcmd",
        ],
    )
    if f_native and (os.name != "nt" or f_native.lower().endswith(".exe")):
        ver = _probe_native_cmd(f_native, ["--version"]) or "unknown"
        tools["freecad"] = ToolInfo("freecad", True, "native", f_native, ver)
    elif os.name != "nt" and os.path.isfile("/mnt/d/ZYD-Toolchain/freecad/bin/python"):
        fpy = "/mnt/d/ZYD-Toolchain/freecad/bin/python"
        fenv = {"PYTHONPATH": "/mnt/d/ZYD-Toolchain/freecad/lib"}
        ver = _probe_native_cmd(fpy, ["-c", "import FreeCAD; print('.'.join(FreeCAD.Version()[:3]))"], env_extra=fenv)
        if ver and not ver.startswith("rc="):
            tools["freecad"] = ToolInfo("freecad", True, "native", fpy, f"FreeCAD {ver}", extra_env=fenv)
        else:
            tools["freecad"] = ToolInfo("freecad", False, "missing")
    elif allow_wsl and os.name == "nt":
        res = _probe_wsl_cmd(
            "if [ -x /mnt/d/ZYD-Toolchain/freecad/bin/python ]; then "
            "PYTHONPATH=/mnt/d/ZYD-Toolchain/freecad/lib /mnt/d/ZYD-Toolchain/freecad/bin/python -c "
            "\"import FreeCAD; print('/mnt/d/ZYD-Toolchain/freecad/bin/python'); print('FreeCAD ' + '.'.join(FreeCAD.Version()[:3]))\"; "
            "elif command -v freecadcmd >/dev/null 2>&1; then which freecadcmd && freecadcmd --version; fi"
        )
        if res and res[0] == 0 and res[1].strip():
            lines = [ln.strip() for ln in res[1].splitlines() if ln.strip()]
            fpath = lines[0]
            fver = lines[1] if len(lines) > 1 else "unknown"
            extra = {"PYTHONPATH": "/mnt/d/ZYD-Toolchain/freecad/lib"} if "ZYD-Toolchain/freecad" in fpath else {}
            tools["freecad"] = ToolInfo("freecad", True, "wsl", fpath, fver, extra_env=extra)
        else:
            tools["freecad"] = ToolInfo("freecad", False, "missing")
    else:
        tools["freecad"] = ToolInfo("freecad", False, "missing")

    return tools


def run_isolated_task(
    name: str,
    tool: ToolInfo,
    args: Sequence[str],
    cwd: Path,
    log_file: Path,
    timeout_sec: int = 180,
    path_arg_indices: Optional[Sequence[int]] = None,
) -> Dict[str, Any]:
    """Execute a single external tool command with timeout, fault isolation, and WSL path translation."""
    t0 = time.time()
    rec: Dict[str, Any] = {
        "task": name,
        "tool_mode": tool.mode,
        "cwd": str(cwd),
        "timeout_sec": timeout_sec,
    }
    if not tool.available or not tool.path:
        rec["status"] = "BLOCKED"
        rec["returncode"] = None
        rec["elapsed_sec"] = 0.0
        rec["reason"] = f"Tool '{tool.name}' not available"
        return rec

    idx_set = set(path_arg_indices or [])
    translated_args = list(args)
    if tool.mode == "wsl":
        for i in idx_set:
            if 0 <= i < len(translated_args):
                translated_args[i] = to_wsl_path(Path(translated_args[i]))
        wsl_cwd = to_wsl_path(cwd)
        env_prefix = " ".join(f"{k}={shlex.quote(v)}" for k, v in tool.extra_env.items())
        cmd_str = " ".join([shlex.quote(tool.path)] + [shlex.quote(a) for a in translated_args])
        bash_script = f"cd {shlex.quote(wsl_cwd)} && {env_prefix} {cmd_str}".strip()
        exec_cmd = ["wsl", "-e", "bash", "-lc", bash_script]
        exec_cwd = None
        exec_env = None
    else:
        exec_cmd = [tool.path] + translated_args
        exec_cwd = str(cwd)
        exec_env = os.environ.copy()
        exec_env.update(tool.extra_env)

    rec["cmd"] = exec_cmd
    log_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(
            exec_cmd,
            cwd=exec_cwd,
            env=exec_env,
            capture_output=True,
            timeout=timeout_sec,
        )
        out_s = _decode_output(r.stdout)
        err_s = _decode_output(r.stderr)
        content = out_s + ("\n--- STDERR ---\n" + err_s if err_s else "")
        log_file.write_text(content, encoding="utf-8", errors="ignore")
        rec["returncode"] = r.returncode
        rec["elapsed_sec"] = round(time.time() - t0, 3)
        rec["status"] = "EXECUTED_RC0" if r.returncode == 0 else f"EXECUTED_RC{r.returncode}"
    except subprocess.TimeoutExpired as exc:
        out_s = _decode_output(exc.stdout)
        err_s = _decode_output(exc.stderr)
        log_file.write_text(f"TIMEOUT after {timeout_sec}s\n{out_s}\n--- STDERR ---\n{err_s}", encoding="utf-8", errors="ignore")
        rec["returncode"] = -999
        rec["elapsed_sec"] = round(time.time() - t0, 3)
        rec["status"] = "TIMEOUT"
    except Exception as exc:
        log_file.write_text(f"EXCEPTION: {exc}\n", encoding="utf-8")
        rec["returncode"] = -998
        rec["elapsed_sec"] = round(time.time() - t0, 3)
        rec["status"] = f"EXCEPTION: {exc}"
    return rec


def _discover_package_boards(pkg_root: Path) -> List[Tuple[str, Dict[str, Optional[Path]]]]:
    """Discover board files (.kicad_pcb, .kicad_sch, .kicad_dru, .kicad_pro) in standard ZYD HALO package layout."""
    cand_dirs = [
        pkg_root / "01_hardware_kicad" / "kicad_project",
        pkg_root / "t01_pcb_short_rectification" / "kicad_project",
        pkg_root,
    ]
    proj_dir = next((d for d in cand_dirs if d.exists() and list(d.glob("*.kicad_pcb"))), None)
    if not proj_dir:
        return []
    boards: List[Tuple[str, Dict[str, Optional[Path]]]] = []
    for pcb_p in sorted(proj_dir.glob("*.kicad_pcb")):
        stem = pcb_p.stem
        sch_p = proj_dir / f"{stem}.kicad_sch"
        dru_p = proj_dir / f"{stem}.kicad_dru"
        pro_p = proj_dir / f"{stem}.kicad_pro"
        boards.append(
            (
                stem,
                {
                    "pcb": pcb_p,
                    "sch": sch_p if sch_p.exists() else None,
                    "dru": dru_p if dru_p.exists() else None,
                    "pro": pro_p if pro_p.exists() else None,
                },
            )
        )
    return boards


def _board_logical_key(stem: str) -> str:
    up = stem.upper()
    if up.startswith("PCB1"):
        return "PCB1"
    if up.startswith("PCB2"):
        return "PCB2"
    if up.startswith("PCB3"):
        return "PCB3"
    return stem


def run_oneclick_validation(
    package_root: Path,
    out_dir: Optional[Path] = None,
    run_native: bool = True,
    existing_kicad_dir: Optional[Path] = None,
    existing_spice_dir: Optional[Path] = None,
    existing_cad_dir: Optional[Path] = None,
    baseline_root: Optional[Path] = None,
    timeout_sec: int = 180,
    pack_zip: bool = True,
    kicad_cli: Optional[str] = None,
    ngspice: Optional[str] = None,
    freecad: Optional[str] = None,
    allow_wsl: bool = True,
    strict_pin_types: bool = True,
    fail_on_copperless: bool = True,
    fail_on_unconnected: bool = False,
    require_extended_spice: bool = True,
    skip_manifest: bool = False,
) -> Tuple[ValidationReport, Dict[str, Any]]:
    """Run full ZYD HALO QA-01 one-click validation pipeline with provenance, archiving, and ZIP packaging."""
    pkg_root = package_root.resolve()
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = out_dir.resolve() if out_dir else (Path.cwd() / f"QA_RUN_{ts}").resolve()
    raw_kicad = run_dir / "raw_outputs" / "kicad"
    raw_spice = run_dir / "raw_outputs" / "spice"
    raw_cad = run_dir / "raw_outputs" / "freecad"
    exec_in = run_dir / "executed_inputs"
    for d in (raw_kicad, raw_spice, raw_cad, exec_in):
        d.mkdir(parents=True, exist_ok=True)

    checks: List[CheckResult] = []
    task_records: List[Dict[str, Any]] = []

    # 1. Provenance & Input SHA-256 Manifest Verification
    git_info = probe_git_info(pkg_root)
    manifest_res = verify_manifest_json(pkg_root)
    if not skip_manifest and (pkg_root / "MANIFEST.json").exists():
        mf_ok = manifest_res["status"] == "PASS"
        mf_findings = []
        if not mf_ok:
            for m in manifest_res.get("missing", []):
                mf_findings.append(Finding(code="MANIFEST_FILE_MISSING", severity=Severity.ERROR, category="integrity", message=f"Missing manifest file: {m}"))
            for mm in manifest_res.get("mismatches", []):
                mf_findings.append(Finding(code="MANIFEST_SHA256_MISMATCH", severity=Severity.ERROR, category="integrity", message=f"SHA256 mismatch on {mm['path']}", evidence=mm))
        checks.append(
            CheckResult(
                check_id="INPUT_MANIFEST_SHA256",
                name="Input Package SHA-256 Manifest Integrity",
                domain="provenance",
                status=Status.PASS if mf_ok else Status.FAIL,
                proven_by="static_parser",
                summary=f"MANIFEST.json checked {manifest_res['checked']} files: status={manifest_res['status']}, missing={len(manifest_res['missing'])}, mismatches={len(manifest_res['mismatches'])}.",
                metrics=manifest_res,
                findings=mf_findings,
                inputs=[file_record(pkg_root / "MANIFEST.json")],
            )
        )

    # 2. Tool Detection
    tools = detect_tools(kicad_cli=kicad_cli, ngspice=ngspice, freecad=freecad, allow_wsl=allow_wsl)
    tools_dict = {k: v.to_dict() for k, v in tools.items()}

    # 3. Archive exact executed inputs
    archive_info = archive_executed_inputs(
        pkg_root,
        exec_in,
        subpaths=(
            "01_hardware_kicad/kicad_project",
            "01_hardware_kicad/hdi_probes",
            "01_hardware_kicad/diff_and_audit",
            "02_spice_power",
            "03_mechanical_cad",
            "04_bom_and_cost",
            "MANIFEST.json",
        ),
    )
    (exec_in / "raw_outputs" / "spice").mkdir(parents=True, exist_ok=True)

    # 4. Static Engineering Quality Audits & Cross-Domain Consistency
    boards = _discover_package_boards(exec_in if (exec_in / "01_hardware_kicad").exists() else pkg_root)
    parsed_pcbs: List[Tuple[str, ParsedPCB]] = []
    parsed_schs: List[Tuple[str, ParsedSchematic]] = []

    for bname, bpaths in boards:
        pcb_obj = parse_kicad_pcb(bpaths["pcb"])  # type: ignore[arg-type]
        parsed_pcbs.append((bname, pcb_obj))
        checks.append(audit_pcb(pcb_obj, board_name=bname, fail_on_copperless_nets=fail_on_copperless))
        if bpaths.get("dru"):
            checks.append(audit_dru_coverage(pcb_obj, bpaths["dru"], board_name=bname))  # type: ignore[arg-type]
        if bpaths.get("sch"):
            sch_obj = parse_kicad_sch(bpaths["sch"])  # type: ignore[arg-type]
            parsed_schs.append((bname, sch_obj))
            checks.append(audit_schematic(sch_obj, board_name=bname, strict_pin_types=strict_pin_types))
            checks.append(check_sch_pcb_consistency(sch_obj, pcb_obj, board_name=bname))
        else:
            checks.append(
                CheckResult(
                    check_id=f"SCH_AUDIT:{bname}",
                    name=f"Schematic Static Audit ({bname})",
                    domain="schematic",
                    status=Status.FAIL,
                    proven_by="static_parser",
                    summary=f"Missing native schematic (.kicad_sch) for board '{bname}'.",
                    findings=[
                        Finding(
                            code="MISSING_SCHEMATIC_FILE",
                            severity=Severity.ERROR,
                            category="empty_schematic",
                            message=f"No .kicad_sch file found alongside '{bname}.kicad_pcb'.",
                            board=bname,
                        )
                    ],
                )
            )

    # BOM & SPICE consistency
    bom_cands = list((pkg_root / "04_bom_and_cost").glob("BOM*master*.csv")) if (pkg_root / "04_bom_and_cost").exists() else []
    if not bom_cands and (pkg_root / "04_bom_and_cost").exists():
        bom_cands = list((pkg_root / "04_bom_and_cost").glob("*.csv"))
    parsed_bom = parse_bom_csv(bom_cands[0]) if bom_cands else None
    if parsed_bom and parsed_pcbs:
        checks.append(check_bom_consistency(parsed_bom, parsed_pcbs, schematics=parsed_schs or None))

    spice_libs = sorted((pkg_root / "02_spice_power" / "lib").glob("*r6r1*.lib")) if (pkg_root / "02_spice_power" / "lib").exists() else []
    if not spice_libs and (pkg_root / "02_spice_power" / "lib").exists():
        spice_libs = sorted((pkg_root / "02_spice_power" / "lib").glob("*.lib"))
    sync_matrix = pkg_root / "01_hardware_kicad" / "diff_and_audit" / "SCHEMATIC_PCB_BOM_SPICE_SYNC_MATRIX.csv"
    spice_netlists = []
    if (pkg_root / "02_spice_power" / "netlists").exists():
        spice_netlists = [parse_spice_netlist(p) for p in sorted((pkg_root / "02_spice_power" / "netlists").glob("*.cir"))]
    if spice_libs and parsed_pcbs:
        checks.append(
            check_spice_hw_consistency(
                parse_spice_library(spice_libs[-1]),
                parsed_pcbs,
                bom=parsed_bom,
                sync_matrix_path=sync_matrix if sync_matrix.exists() else None,
                spice_netlists=spice_netlists,
            )
        )

    # 5. Optional Baseline Diff Guard
    if baseline_root is not None:
        base_root = baseline_root.resolve()
        base_boards_list = _discover_package_boards(base_root)
        base_map = {_board_logical_key(n): p for n, p in base_boards_list}
        cand_map = {_board_logical_key(n): p for n, p in boards}
        checks.extend(diff_package_suite(base_map, cand_map))

    # 6. Native Tool Execution OR Existing Native Output Evaluation
    if run_native:
        # 6A. ngspice execution
        spice_exec_root = exec_in / "02_spice_power"
        netlist_files: List[Path] = []
        for sub in ("modular_testbenches", "netlists", "legacy_regressions"):
            d = spice_exec_root / sub
            if d.exists():
                netlist_files.extend(sorted(d.glob("*.cir")))
        if tools["ngspice"].available:
            for cir in netlist_files:
                log_p = raw_spice / f"{cir.stem}.log"
                rec = run_isolated_task(f"SPICE:{cir.stem}", tools["ngspice"], ["-b", cir.name], cir.parent, log_p, timeout_sec)
                task_records.append(rec)
            for wf in (exec_in / "raw_outputs" / "spice").glob("*.txt"):
                shutil.copy2(wf, raw_spice / wf.name)
        else:
            for cir in netlist_files:
                task_records.append({"task": f"SPICE:{cir.stem}", "status": "BLOCKED", "reason": "ngspice not available"})

        # 6B. KiCad DRC / ERC / Probes execution
        hw_proj = exec_in / "01_hardware_kicad" / "kicad_project"
        hw_probes = exec_in / "01_hardware_kicad" / "hdi_probes"
        kicad_jobs: List[Tuple[str, List[str], Path, List[int]]] = []
        for bname, bpaths in boards:
            if bpaths.get("pcb"):
                kicad_jobs.append(
                    (
                        f"DRC:{bname}",
                        ["pcb", "drc", "--format", "json", "--severity-all", "--output", str(raw_kicad / f"{bname}_drc.json"), str(bpaths["pcb"])],
                        bpaths["pcb"].parent,
                        [6, 7],
                    )
                )
            if bpaths.get("sch"):
                kicad_jobs.append(
                    (
                        f"ERC:{bname}",
                        ["sch", "erc", "--format", "json", "--severity-all", "--output", str(raw_kicad / f"{bname}_erc.json"), str(bpaths["sch"])],
                        bpaths["sch"].parent,
                        [6, 7],
                    )
                )
        probe_specs = [
            ("PROBE:hdi_probe_positive", hw_probes / "positive_probe" / "hdi_probe_positive.kicad_pcb", "hdi_probe_positive_drc.json"),
            ("PROBE:hdi_probe_negative", hw_probes / "negative_probe" / "hdi_probe_negative.kicad_pcb", "hdi_probe_negative_drc.json"),
            ("PROBE:iso_pwr_probe_with_dru", hw_probes / "isolated_pwr_rule_probe_with_dru" / "iso_pwr_probe_with_dru.kicad_pcb", "iso_pwr_probe_with_dru_drc.json"),
            ("PROBE:iso_pwr_probe_no_dru", hw_probes / "isolated_pwr_rule_probe_no_dru" / "iso_pwr_probe_no_dru.kicad_pcb", "iso_pwr_probe_no_dru_drc.json"),
        ]
        for pname, ppcb, outname in probe_specs:
            if ppcb.exists():
                kicad_jobs.append(
                    (
                        pname,
                        ["pcb", "drc", "--format", "json", "--severity-all", "--output", str(raw_kicad / outname), str(ppcb)],
                        ppcb.parent,
                        [6, 7],
                    )
                )

        if tools["kicad_cli"].available:
            for jname, jargs, jcwd, pidxs in kicad_jobs:
                log_p = raw_kicad / f"{jname.replace(':', '_')}.log"
                rec = run_isolated_task(jname, tools["kicad_cli"], jargs, jcwd, log_p, timeout_sec, path_arg_indices=pidxs)
                task_records.append(rec)
        else:
            for jname, _, _, _ in kicad_jobs:
                task_records.append({"task": jname, "status": "BLOCKED", "reason": "kicad-cli not available"})

        # 6C. FreeCAD execution
        cad_scripts = sorted((exec_in / "03_mechanical_cad" / "cad").glob("*.py")) if (exec_in / "03_mechanical_cad" / "cad").exists() else []
        if cad_scripts:
            cad_script = cad_scripts[0]
            if tools["freecad"].available:
                rec = run_isolated_task(
                    "CAD:freecad_full90_power_audit",
                    tools["freecad"],
                    [str(cad_script), str(raw_cad)],
                    run_dir,
                    raw_cad / "freecad_r6r1.log",
                    timeout_sec,
                    path_arg_indices=[0, 1],
                )
                task_records.append(rec)
            else:
                task_records.append({"task": "CAD:freecad_full90_power_audit", "status": "BLOCKED", "reason": "FreeCAD not available"})

        k_eval_dir = raw_kicad
        s_eval_dir = raw_spice
        c_eval_dir = raw_cad
    else:
        k_eval_dir = existing_kicad_dir
        s_eval_dir = existing_spice_dir
        c_eval_dir = existing_cad_dir

    # Evaluate native outputs (T01 / T02 / T03)
    board_baselines = {b: R5R5_UNCONN_BASELINE.get(b) for b, _ in boards} if boards else None
    exec_summary = {"tasks": task_records}
    if k_eval_dir is not None:
        checks.append(
            evaluate_native_kicad(
                k_eval_dir,
                board_baselines=board_baselines,
                include_probes=True,
                fail_on_unconnected=fail_on_unconnected,
                tool_available=tools["kicad_cli"].available if run_native else None,
                execution_summary=exec_summary,
            )
        )
    if s_eval_dir is not None:
        checks.append(
            evaluate_native_ngspice(
                s_eval_dir,
                tool_available=tools["ngspice"].available if run_native else None,
                require_extended=require_extended_spice,
            )
        )
    if c_eval_dir is not None:
        checks.append(
            evaluate_native_freecad(
                c_eval_dir,
                tool_available=tools["freecad"].available if run_native else None,
            )
        )

    provenance = {
        "package_root": str(pkg_root),
        "run_dir": str(run_dir),
        "host_platform": platform.platform(),
        "python_version": platform.python_version(),
        "git": git_info,
        "manifest_verification": manifest_res,
        "executed_inputs_archive": {
            "dest_dir": archive_info["dest_dir"],
            "archived_file_count": archive_info["archived_file_count"],
            "skipped_subpaths": archive_info["skipped_subpaths"],
        },
        "tasks": task_records,
    }

    report = ValidationReport(
        command="validate",
        checks=checks,
        provenance=provenance,
        tools=tools_dict,
    )

    report_path = run_dir / "QA_VALIDATION_REPORT.json"
    report_path.write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    sums_path = write_sha256sums(run_dir)

    artifacts: Dict[str, Any] = {
        "run_dir": str(run_dir),
        "report_json": str(report_path),
        "sha256sums": str(sums_path),
        "zip_path": None,
        "zip_size_bytes": None,
        "zip_sha256": None,
    }
    if pack_zip:
        zp = run_dir.parent / f"{run_dir.name}.zip"
        zp, zsize, zsha = pack_results_zip(run_dir, zp)
        artifacts["zip_path"] = str(zp)
        artifacts["zip_size_bytes"] = zsize
        artifacts["zip_sha256"] = zsha

    return report, artifacts
