"""CLI entrypoint for ZYD HALO QA-01 (`python -m zyd_qa` / `zyd-qa`)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from .checks.consistency import (
    check_bom_consistency,
    check_jlceda_project,
    check_sch_pcb_consistency,
    check_spice_hw_consistency,
)
from .checks.diff_guard import diff_package_suite, diff_pcb_pair, diff_rules, diff_spice_stimulus
from .checks.drc_erc import analyze_drc_json, analyze_erc_json, check_kicad_drc_erc_suite
from .checks.native_results import (
    R5R5_UNCONN_BASELINE,
    evaluate_native_freecad,
    evaluate_native_kicad,
    evaluate_native_ngspice,
)
from .checks.schematic_pcb_audit import audit_dru_coverage, audit_pcb, audit_schematic
from .models import CheckResult, ValidationReport
from .parsers.bom import parse_bom_csv
from .parsers.kicad_pcb import ParsedPCB, parse_kicad_pcb
from .parsers.kicad_sch import ParsedSchematic, parse_kicad_sch
from .parsers.spice import parse_spice_library
from .provenance import probe_git_info
from .runner import detect_tools, run_oneclick_validation


def _emit_report(report: ValidationReport, out_path: Optional[str], quiet: bool = False) -> int:
    payload = report.to_dict()
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8")
    if not quiet:
        print(text)
    return report.exit_code


def _cmd_detect_tools(args: argparse.Namespace) -> int:
    tools = detect_tools(
        kicad_cli=args.kicad_cli,
        ngspice=args.ngspice,
        freecad=args.freecad,
        allow_wsl=not args.no_wsl,
    )
    out = {k: v.to_dict() for k, v in tools.items()}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def _cmd_audit(args: argparse.Namespace) -> int:
    checks: List[CheckResult] = []
    pcbs: List[Tuple[str, ParsedPCB]] = []
    schs: List[Tuple[str, ParsedSchematic]] = []

    if args.sch:
        for sp in args.sch:
            p = Path(sp)
            sobj = parse_kicad_sch(p)
            schs.append((p.stem, sobj))
            checks.append(
                audit_schematic(
                    sobj,
                    board_name=p.stem,
                    strict_pin_types=not args.allow_passive_ic_pins,
                )
            )
    if args.pcb:
        for pp in args.pcb:
            p = Path(pp)
            pobj = parse_kicad_pcb(p)
            pcbs.append((p.stem, pobj))
            checks.append(audit_pcb(pobj, board_name=p.stem, fail_on_copperless_nets=not args.allow_copperless))
            dru_p = Path(args.dru) if args.dru else p.with_suffix(".kicad_dru")
            if dru_p.exists():
                checks.append(audit_dru_coverage(pobj, dru_p, board_name=p.stem))

    # Pair SCH and PCB by matching stem or 1-to-1 single arguments
    if len(schs) == 1 and len(pcbs) == 1:
        checks.append(check_sch_pcb_consistency(schs[0][1], pcbs[0][1], board_name=pcbs[0][0]))
    elif schs and pcbs:
        sch_by_stem = {k: v for k, v in schs}
        for bname, pobj in pcbs:
            if bname in sch_by_stem:
                checks.append(check_sch_pcb_consistency(sch_by_stem[bname], pobj, board_name=bname))

    parsed_bom = parse_bom_csv(Path(args.bom)) if args.bom else None
    if parsed_bom and pcbs:
        checks.append(check_bom_consistency(parsed_bom, pcbs, schematics=schs or None))
    if args.spice_lib and pcbs:
        checks.append(
            check_spice_hw_consistency(
                parse_spice_library(Path(args.spice_lib)),
                pcbs,
                bom=parsed_bom,
                sync_matrix_path=Path(args.sync_matrix) if args.sync_matrix else None,
            )
        )

    rep = ValidationReport(command="audit", checks=checks)
    return _emit_report(rep, args.out, quiet=args.quiet)


def _cmd_drc_erc(args: argparse.Namespace) -> int:
    checks: List[CheckResult] = []
    if args.dir:
        checks.extend(
            check_kicad_drc_erc_suite(
                Path(args.dir),
                include_probes=not args.no_probes,
                fail_on_unconnected=args.fail_on_unconnected,
            )
        )
    if args.drc:
        for dp in args.drc:
            checks.append(analyze_drc_json(Path(dp), fail_on_unconnected=args.fail_on_unconnected))
    if args.erc:
        for ep in args.erc:
            checks.append(analyze_erc_json(Path(ep)))
    rep = ValidationReport(command="drc-erc", checks=checks)
    return _emit_report(rep, args.out, quiet=args.quiet)


def _cmd_diff(args: argparse.Namespace) -> int:
    checks: List[CheckResult] = []
    if args.base_pcb and args.cand_pcb:
        checks.append(
            diff_pcb_pair(
                Path(args.base_pcb),
                Path(args.cand_pcb),
                base_drc_json=Path(args.base_drc) if args.base_drc else None,
                cand_drc_json=Path(args.cand_drc) if args.cand_drc else None,
            )
        )
    if (args.base_dru and args.cand_dru) or (args.base_pro and args.cand_pro):
        checks.append(
            diff_rules(
                base_dru=Path(args.base_dru) if args.base_dru else None,
                cand_dru=Path(args.cand_dru) if args.cand_dru else None,
                base_pro=Path(args.base_pro) if args.base_pro else None,
                cand_pro=Path(args.cand_pro) if args.cand_pro else None,
            )
        )
    if args.base_spice and args.cand_spice:
        checks.append(diff_spice_stimulus(Path(args.base_spice), Path(args.cand_spice)))
    if args.base_cad and args.cand_cad:
        checks.extend(
            diff_package_suite(
                base_boards={},
                cand_boards={},
                base_cad_report=Path(args.base_cad),
                cand_cad_report=Path(args.cand_cad),
            )
        )
    rep = ValidationReport(command="diff", checks=checks)
    return _emit_report(rep, args.out, quiet=args.quiet)


def _cmd_native_check(args: argparse.Namespace) -> int:
    checks: List[CheckResult] = []
    if args.kicad_dir:
        baselines = R5R5_UNCONN_BASELINE if args.use_r5r5_baselines else None
        checks.append(
            evaluate_native_kicad(
                Path(args.kicad_dir),
                board_baselines=baselines,
                include_probes=not args.no_probes,
                fail_on_unconnected=args.fail_on_unconnected,
            )
        )
    if args.spice_dir:
        checks.append(
            evaluate_native_ngspice(
                Path(args.spice_dir),
                require_extended=not args.no_extended_spice,
            )
        )
    if args.cad_dir:
        checks.append(evaluate_native_freecad(Path(args.cad_dir)))
    rep = ValidationReport(command="native-check", checks=checks)
    return _emit_report(rep, args.out, quiet=args.quiet)


def _cmd_jlceda(args: argparse.Namespace) -> int:
    chk = check_jlceda_project(
        Path(args.input),
        bom_path=Path(args.bom) if args.bom else None,
    )
    rep = ValidationReport(command="jlceda", checks=[chk], provenance={"input": str(Path(args.input).resolve())})
    return _emit_report(rep, args.out, quiet=args.quiet)


def _cmd_validate(args: argparse.Namespace) -> int:
    report, artifacts = run_oneclick_validation(
        package_root=Path(args.package),
        out_dir=Path(args.out_dir) if args.out_dir else None,
        run_native=not args.no_native_exec,
        existing_kicad_dir=Path(args.kicad_results_dir) if args.kicad_results_dir else None,
        existing_spice_dir=Path(args.spice_results_dir) if args.spice_results_dir else None,
        existing_cad_dir=Path(args.cad_results_dir) if args.cad_results_dir else None,
        baseline_root=Path(args.baseline) if args.baseline else None,
        timeout_sec=args.timeout,
        pack_zip=not args.no_zip,
        kicad_cli=args.kicad_cli,
        ngspice=args.ngspice,
        freecad=args.freecad,
        allow_wsl=not args.no_wsl,
        strict_pin_types=not args.allow_passive_ic_pins,
        fail_on_copperless=not args.allow_copperless,
        fail_on_unconnected=args.fail_on_unconnected,
        require_extended_spice=not args.no_extended_spice,
        skip_manifest=args.skip_manifest,
    )
    report.provenance["artifacts"] = artifacts
    # Rewrite final report JSON with artifact ZIP hash metadata included
    Path(artifacts["report_json"]).write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return _emit_report(report, args.out, quiet=args.quiet)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="zyd-qa",
        description="ZYD HALO QA-01 Engineering Quality Checker & Automated Acceptance CLI",
    )
    sub = ap.add_subparsers(dest="subcommand", required=True)

    # detect-tools
    p_det = sub.add_parser("detect-tools", help="Detect available native/WSL KiCad, ngspice, and FreeCAD tools")
    p_det.add_argument("--kicad-cli", default=None)
    p_det.add_argument("--ngspice", default=None)
    p_det.add_argument("--freecad", default=None)
    p_det.add_argument("--no-wsl", action="store_true")
    p_det.set_defaults(func=_cmd_detect_tools)

    # audit (consistency + static sch/pcb/dru audit)
    p_aud = sub.add_parser("audit", help="Static schematic/PCB audit & SCH/PCB/BOM/SPICE consistency check")
    p_aud.add_argument("--sch", action="append", help="Path to .kicad_sch (repeatable)")
    p_aud.add_argument("--pcb", action="append", help="Path to .kicad_pcb (repeatable)")
    p_aud.add_argument("--dru", default=None, help="Optional .kicad_dru override")
    p_aud.add_argument("--bom", default=None, help="Path to BOM CSV")
    p_aud.add_argument("--spice-lib", default=None, help="Path to SPICE .lib")
    p_aud.add_argument("--sync-matrix", default=None, help="Path to SCHEMATIC_PCB_BOM_SPICE_SYNC_MATRIX.csv")
    p_aud.add_argument("--allow-passive-ic-pins", action="store_true")
    p_aud.add_argument("--allow-copperless", action="store_true")
    p_aud.add_argument("--out", default=None, help="Write JSON report to file")
    p_aud.add_argument("--quiet", action="store_true")
    p_aud.set_defaults(func=_cmd_audit)

    # drc-erc
    p_drc = sub.add_parser("drc-erc", help="Analyze real KiCad DRC/ERC JSON outputs")
    p_drc.add_argument("--dir", default=None, help="Directory containing *_drc.json / *_erc.json")
    p_drc.add_argument("--drc", action="append", help="Individual DRC JSON file (repeatable)")
    p_drc.add_argument("--erc", action="append", help="Individual ERC JSON file (repeatable)")
    p_drc.add_argument("--no-probes", action="store_true")
    p_drc.add_argument("--fail-on-unconnected", action="store_true")
    p_drc.add_argument("--out", default=None)
    p_drc.add_argument("--quiet", action="store_true")
    p_drc.set_defaults(func=_cmd_drc_erc)

    # diff
    p_dif = sub.add_parser("diff", help="Engineering diff & false-improvement anti-gaming checker")
    p_dif.add_argument("--base-pcb", default=None)
    p_dif.add_argument("--cand-pcb", default=None)
    p_dif.add_argument("--base-drc", default=None)
    p_dif.add_argument("--cand-drc", default=None)
    p_dif.add_argument("--base-dru", default=None)
    p_dif.add_argument("--cand-dru", default=None)
    p_dif.add_argument("--base-pro", default=None)
    p_dif.add_argument("--cand-pro", default=None)
    p_dif.add_argument("--base-spice", default=None)
    p_dif.add_argument("--cand-spice", default=None)
    p_dif.add_argument("--base-cad", default=None)
    p_dif.add_argument("--cand-cad", default=None)
    p_dif.add_argument("--out", default=None)
    p_dif.add_argument("--quiet", action="store_true")
    p_dif.set_defaults(func=_cmd_diff)

    # native-check
    p_nat = sub.add_parser("native-check", help="Unified ngspice, KiCad, and FreeCAD native result evaluator")
    p_nat.add_argument("--kicad-dir", default=None)
    p_nat.add_argument("--spice-dir", default=None)
    p_nat.add_argument("--cad-dir", default=None)
    p_nat.add_argument("--use-r5r5-baselines", action="store_true")
    p_nat.add_argument("--no-probes", action="store_true")
    p_nat.add_argument("--fail-on-unconnected", action="store_true")
    p_nat.add_argument("--no-extended-spice", action="store_true")
    p_nat.add_argument("--out", default=None)
    p_nat.add_argument("--quiet", action="store_true")
    p_nat.set_defaults(func=_cmd_native_check)

    # jlceda
    p_jlc = sub.add_parser("jlceda", help="Verify EasyEDA Pro / JLCEDA native (.epro2/.eprj3/.eprj2) or JSON export")
    p_jlc.add_argument("--input", required=True, help="Path to .epro2, .eprj3 dir, .eprj2, or jlceda_export_v1 .json")
    p_jlc.add_argument("--bom", default=None, help="Optional BOM CSV to cross-check")
    p_jlc.add_argument("--out", default=None)
    p_jlc.add_argument("--quiet", action="store_true")
    p_jlc.set_defaults(func=_cmd_jlceda)

    # validate (one-click orchestrator)
    p_val = sub.add_parser("validate", help="One-click end-to-end validation, archiving, and ZIP packaging")
    p_val.add_argument("--package", required=True, help="Path to engineering package root (e.g. R5-R6-R1 MASTER)")
    p_val.add_argument("--out-dir", default=None, help="Output directory for archived inputs, logs, and report")
    p_val.add_argument("--baseline", default=None, help="Optional baseline package root for diff guard")
    p_val.add_argument("--no-native-exec", action="store_true", help="Do not invoke native tools; read existing dirs instead")
    p_val.add_argument("--kicad-results-dir", default=None)
    p_val.add_argument("--spice-results-dir", default=None)
    p_val.add_argument("--cad-results-dir", default=None)
    p_val.add_argument("--timeout", type=int, default=180)
    p_val.add_argument("--no-zip", action="store_true")
    p_val.add_argument("--kicad-cli", default=None)
    p_val.add_argument("--ngspice", default=None)
    p_val.add_argument("--freecad", default=None)
    p_val.add_argument("--no-wsl", action="store_true")
    p_val.add_argument("--allow-passive-ic-pins", action="store_true")
    p_val.add_argument("--allow-copperless", action="store_true")
    p_val.add_argument("--fail-on-unconnected", action="store_true")
    p_val.add_argument("--no-extended-spice", action="store_true")
    p_val.add_argument("--skip-manifest", action="store_true")
    p_val.add_argument("--out", default=None)
    p_val.add_argument("--quiet", action="store_true")
    p_val.set_defaults(func=_cmd_validate)

    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 10
    try:
        return int(args.func(args))
    except FileNotFoundError as exc:
        print(json.dumps({"error": "FILE_NOT_FOUND", "detail": str(exc)}), file=sys.stderr)
        return 10
    except ValueError as exc:
        print(json.dumps({"error": "INVALID_INPUT", "detail": str(exc)}), file=sys.stderr)
        return 10


if __name__ == "__main__":
    sys.exit(main())
