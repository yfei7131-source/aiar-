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
from .checks.drc_erc import analyze_drc_json, analyze_erc_json, check_kicad_drc_erc_suite, compare_drc_normalized
from .checks.interface_audit import verify_cross_branch_interfaces, verify_ic01_cross_branch_contracts
from .checks.kicad_native_pipeline import run_kicad9_zone_fill_and_drc
from .checks.native_results import (
    R5R5_UNCONN_BASELINE,
    evaluate_native_freecad,
    evaluate_native_kicad,
    evaluate_native_ngspice,
)
from .checks.patch_admission import admit_patch_atomic
from .checks.schematic_pcb_audit import audit_dru_coverage, audit_pcb, audit_schematic
from .checks.spice_audit_r3 import (
    audit_m09_dual_criterion,
    audit_pz3_corners_report,
    audit_tb5_energy_and_convergence,
    audit_tb7_uvlo,
)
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


def _cmd_drc_diff(args: argparse.Namespace) -> int:
    chk = compare_drc_normalized(
        Path(args.base_drc),
        Path(args.cand_drc),
        board_name=args.board,
        allow_warning_increase=args.allow_warning_increase,
        allow_unconnected_increase=args.allow_unconnected_increase,
    )
    rep = ValidationReport(command="drc-diff", checks=[chk])
    return _emit_report(rep, args.out, quiet=args.quiet)


def _cmd_kicad_pipeline(args: argparse.Namespace) -> int:
    chk = run_kicad9_zone_fill_and_drc(
        pcb_path=Path(args.pcb),
        out_dir=Path(args.out_dir),
        board_name=args.board,
        sch_path=Path(args.sch) if args.sch else None,
        pro_path=Path(args.pro) if args.pro else None,
        dru_path=Path(args.dru) if args.dru else None,
        footprints_dir=Path(args.footprints_dir) if args.footprints_dir else None,
        symbols_dir=Path(args.symbols_dir) if args.symbols_dir else None,
        require_schematic_parity=not args.no_parity,
        fail_on_schematic_parity=not args.warn_only_parity,
        fail_on_unconnected=args.fail_on_unconnected,
        run_kicad10_crosscheck=args.kicad10_crosscheck,
        timeout_sec=args.timeout,
    )
    rep = ValidationReport(command="kicad-pipeline", checks=[chk])
    return _emit_report(rep, args.out, quiet=args.quiet)


def _cmd_admit_patch(args: argparse.Namespace) -> int:
    expected = None
    if args.expected_hashes_json:
        expected = json.loads(Path(args.expected_hashes_json).read_text(encoding="utf-8"))
    elif args.base_sha256:
        expected = {"pcb_sha256": args.base_sha256}
    wl = [x.strip() for x in args.whitelist_nets.split(",") if x.strip()] if args.whitelist_nets else None
    locked = [x.strip() for x in args.locked_nets.split(",") if x.strip()] if args.locked_nets else None

    checks, meta = admit_patch_atomic(
        base_pcb=Path(args.base_pcb),
        candidate_pcb_or_builder=Path(args.cand_pcb),
        final_output_pcb=Path(args.promote_out) if args.promote_out else None,
        expected_hashes=expected,
        whitelist_nets=wl,
        locked_copper_nets=locked,
        board_name=args.board,
        base_drc_json=Path(args.base_drc) if args.base_drc else None,
        cand_drc_json=Path(args.cand_drc) if args.cand_drc else None,
        run_native_kicad9=args.run_native_kicad9,
        require_schematic_parity=not args.no_parity,
        fail_on_existing_parity=args.fail_on_existing_parity,
        strict_power_width=args.strict_power_width,
    )
    rep = ValidationReport(command="admit-patch", checks=checks, provenance=meta)
    return _emit_report(rep, args.out, quiet=args.quiet)


def _cmd_spice_r3(args: argparse.Namespace) -> int:
    sp_dir = Path(args.spice_dir)
    checks: List[CheckResult] = [
        audit_m09_dual_criterion(sp_dir, d08b_approved=args.d08b_approved),
        audit_tb5_energy_and_convergence(
            sp_dir,
            tb5_cir=Path(args.tb5_cir) if args.tb5_cir else None,
            run_tmax_halving=args.run_tmax_halving,
        ),
        audit_tb7_uvlo(sp_dir),
    ]
    pz3_p = Path(args.pz3_json) if args.pz3_json else (sp_dir / "r6r2_pz3_opt_corners_solved.json")
    if pz3_p.exists():
        checks.append(audit_pz3_corners_report(pz3_p))
    rep = ValidationReport(command="spice-r3", checks=checks)
    return _emit_report(rep, args.out, quiet=args.quiet)


def _cmd_interface_check(args: argparse.Namespace) -> int:
    if args.profile == "ic01":
        checks, waits = verify_ic01_cross_branch_contracts(
            Path(args.repo),
            require_downstream_handoffs=not args.pinned_only,
        )
    else:
        checks, waits = verify_cross_branch_interfaces(
            Path(args.repo),
            require_r3_handoffs=not args.pinned_only,
        )
    rep = ValidationReport(command=f"interface-check:{args.profile}", checks=checks, waits=waits)
    return _emit_report(rep, args.out, quiet=args.quiet)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="zyd-qa",
        description="ZYD HALO QA-01 / QA-02 Engineering Quality Checker & Automated Acceptance CLI",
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

    # drc-diff (QA-02 normalized violation ID comparison)
    p_dd = sub.add_parser("drc-diff", help="Compare two KiCad DRC JSON files by normalized violation IDs")
    p_dd.add_argument("--base-drc", required=True)
    p_dd.add_argument("--cand-drc", required=True)
    p_dd.add_argument("--board", default=None)
    p_dd.add_argument("--allow-warning-increase", action="store_true")
    p_dd.add_argument("--allow-unconnected-increase", action="store_true")
    p_dd.add_argument("--out", default=None)
    p_dd.add_argument("--quiet", action="store_true")
    p_dd.set_defaults(func=_cmd_drc_diff)

    # kicad-pipeline (QA-02 uniform KiCad 9 ZONE_FILLER + CLI DRC + parity + optional read-only K10)
    p_kp = sub.add_parser("kicad-pipeline", help="Run KiCad 9 controlled ZONE_FILLER + DRC + parity (+ optional read-only K10)")
    p_kp.add_argument("--pcb", required=True)
    p_kp.add_argument("--out-dir", required=True)
    p_kp.add_argument("--board", default=None)
    p_kp.add_argument("--sch", default=None)
    p_kp.add_argument("--pro", default=None)
    p_kp.add_argument("--dru", default=None)
    p_kp.add_argument("--footprints-dir", default=None)
    p_kp.add_argument("--symbols-dir", default=None)
    p_kp.add_argument("--no-parity", action="store_true")
    p_kp.add_argument("--warn-only-parity", action="store_true")
    p_kp.add_argument("--fail-on-unconnected", action="store_true")
    p_kp.add_argument("--kicad10-crosscheck", action="store_true")
    p_kp.add_argument("--timeout", type=int, default=120)
    p_kp.add_argument("--out", default=None)
    p_kp.add_argument("--quiet", action="store_true")
    p_kp.set_defaults(func=_cmd_kicad_pipeline)

    # admit-patch (QA-02 Phase-A atomic patch admission & locked-copper whitelist gate)
    p_ap = sub.add_parser("admit-patch", help="Atomic patch admission gate (SHA binding, copper/net/keepout/whitelist, DRC diff)")
    p_ap.add_argument("--base-pcb", required=True)
    p_ap.add_argument("--cand-pcb", required=True)
    p_ap.add_argument("--promote-out", default=None, help="Atomic output path written ONLY if all admission checks PASS")
    p_ap.add_argument("--expected-hashes-json", default=None)
    p_ap.add_argument("--base-sha256", default=None)
    p_ap.add_argument("--whitelist-nets", default=None, help="Comma-separated allowed nets")
    p_ap.add_argument("--locked-nets", default=None, help="Comma-separated locked copper nets")
    p_ap.add_argument("--board", default=None)
    p_ap.add_argument("--base-drc", default=None)
    p_ap.add_argument("--cand-drc", default=None)
    p_ap.add_argument("--run-native-kicad9", action="store_true")
    p_ap.add_argument("--no-parity", action="store_true")
    p_ap.add_argument("--fail-on-existing-parity", action="store_true")
    p_ap.add_argument("--strict-power-width", action="store_true")
    p_ap.add_argument("--out", default=None)
    p_ap.add_argument("--quiet", action="store_true")
    p_ap.set_defaults(func=_cmd_admit_patch)

    # spice-r3 (QA-02 M09 dual criterion, TB5/EXT1 sampling+TMAX/2, PZ3 zero-proof, TB7 UVLO)
    p_sp = sub.add_parser("spice-r3", help="SPICE R3 audit: M09 dual verdict, TB5/EXT1 convergence, PZ3 default-zero check, TB7 UVLO")
    p_sp.add_argument("--spice-dir", required=True)
    p_sp.add_argument("--tb5-cir", default=None)
    p_sp.add_argument("--pz3-json", default=None)
    p_sp.add_argument("--d08b-approved", action="store_true")
    p_sp.add_argument("--run-tmax-halving", action="store_true")
    p_sp.add_argument("--out", default=None)
    p_sp.add_argument("--quiet", action="store_true")
    p_sp.set_defaults(func=_cmd_spice_r3)

    # interface-check (QA-02 cross-branch read-only interface & WAIT contract check)
    p_ic = sub.add_parser("interface-check", help="Read-only cross-branch contract & pending WAIT handoff check")
    p_ic.add_argument("--repo", default=".")
    p_ic.add_argument("--profile", choices=["r3", "ic01"], default="r3", help="Anchor profile: r3 (R2/R3-start) or ic01 (AGENT_INDEX 81b03afa)")
    p_ic.add_argument("--pinned-only", action="store_true", help="Do not fail/block overall status on pending WAIT artifacts")
    p_ic.add_argument("--out", default=None)
    p_ic.add_argument("--quiet", action="store_true")
    p_ic.set_defaults(func=_cmd_interface_check)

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
