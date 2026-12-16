#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-C) — Unified Governed Mutation Pipeline (`halo_unified_mutations.py` v3.2.0).

Closes `V311-CLI-02` by routing ALL sibling mutation subcommands (`place`, `edit-sch`, `route-region`)
through the exact same 7-stage security & atomic transaction pipeline as `halo_patch_engine_v3.py`:
  Input Validation -> Ed25519 Trust Root & Anti-Replay Auth -> Isolated Stage Copy ->
  Scope & Mechanical Validation -> Native KiCad 9.0.9 DRC/ERC/Parity Gates ->
  Multi-File Atomic Transaction Commit -> Post-Execution Audit & Nonce Consumption.

Removes `--no-rollback` permanently and guarantees zero byte drift on `--dry-run` and on every rejection/rollback.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pcbnew

_EDA03_TOOLS = Path(__file__).resolve().parent
_EDA_TOOLS = _EDA03_TOOLS.parents[1] / "tools"
for _p in (str(_EDA03_TOOLS), str(_EDA_TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import halo_patch_engine_v3 as hp3  # noqa: E402
import halo_trust_core as htc  # noqa: E402
from mechanical_guard import check_board_mechanical  # noqa: E402
from router_6l_hdi import execute_region_routing  # noqa: E402


def _run_native_sch_netlist_digest_kicad9(sch_path: Path, out_net: Path) -> Tuple[Optional[str], Optional[str]]:
    """Exports native KiCad 9.0.9 schematic netlist and hashes topology (stripping volatile source/date headers)."""
    cli = hp3.probe_kicad_cli()
    if not cli.get("available"):
        return None, "kicad-cli unavailable"
    cmd = [cli["binary"], "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(out_net), str(sch_path)]
    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if cp.returncode != 0 or not out_net.exists():
        return None, f"kicad-cli sch export netlist rc={cp.returncode}: {cp.stderr.strip()}"
    txt = out_net.read_text(encoding="utf-8", errors="replace")
    # Normalize only the ephemeral staging directory prefix and export timestamp;
    # keep basename, library relative paths, all components, pins, and nets intact.
    txt_norm = txt.replace(str(sch_path.parent), "<STAGE_DIR>")
    cleaned = "\n".join(
        ln for ln in txt_norm.splitlines()
        if not ln.lstrip().startswith("(date ")
    )
    return htc.sha256_bytes(cleaned.encode("utf-8")), None


def _run_native_erc_kicad9(sch_path: Path, out_json: Path) -> Dict[str, Any]:
    cli = hp3.probe_kicad_cli()
    if not cli.get("available"):
        return {"status": "BLOCKED", "reason": "kicad-cli unavailable"}
    cmd = [cli["binary"], "sch", "erc", "--format", "json", "--severity-all", "-o", str(out_json), str(sch_path)]
    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if cp.returncode != 0 or not out_json.exists():
        return {"status": "BLOCKED", "reason": f"kicad-cli sch erc rc={cp.returncode}: {cp.stderr.strip()}"}
    d = json.loads(out_json.read_text(encoding="utf-8"))
    errs: List[Dict[str, Any]] = []
    warns: List[Dict[str, Any]] = []
    for sh in d.get("sheets", []):
        for v in sh.get("violations", []):
            sev = str(v.get("severity") or "error").lower()
            if sev == "error":
                errs.append(v)
            elif sev == "warning":
                warns.append(v)
    return {
        "status": "OK",
        "cmd": cmd,
        "errors_total": len(errs),
        "warnings_total": len(warns),
        "error_types": dict(sorted(Counter(v.get("type", "unknown") for v in errs).items())),
        "warning_types": dict(sorted(Counter(v.get("type", "unknown") for v in warns).items())),
    }


def _verify_common_preflight(
    target_pcb: Path,
    output_paths: List[Path],
    target_manifest_path: Optional[Path],
    auth_manifest_path: Optional[Path],
    trusted_baseline_path: Optional[Path],
    required_operation: str,
    explicit_lib_root: Optional[Path],
    replay_ledger_path: Optional[Path],
    isolated_test_mode: bool,
    isolated_test_trust_root: Optional[Path],
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
) -> Tuple[
    Optional[htc.TrustRootContext],
    Optional[Dict[str, Any]],
    Optional[Dict[str, Any]],
    Optional[Dict[str, Any]],
    Optional[pcbnew.BOARD],
    Optional[str],
    int,
    Dict[str, Any],
]:
    if not target_pcb.exists():
        return None, None, None, None, None, "TARGET_PCB_NOT_FOUND", htc.EXIT_FAIL, {"path": str(target_pcb)}

    guard_paths = [target_pcb] + [p for p in output_paths if p is not None]
    trust_ctx, tr_err, tr_rc, tr_det = htc.load_pinned_trust_root(
        isolated_test_mode=isolated_test_mode,
        isolated_test_trust_root=isolated_test_trust_root,
        target_paths_to_guard=guard_paths,
    )
    if trust_ctx is None:
        return None, None, None, None, None, tr_err or "TRUST_ROOT_LOAD_FAILED", tr_rc, tr_det

    ctrl_inputs = [target_manifest_path, auth_manifest_path, trusted_baseline_path, replay_ledger_path, replay_checkpoint_path, platform_admission_path, formal_target_clearance_path, isolated_test_qa_trust_root]
    for gp in guard_paths:
        ok_gt, err_gt, det_gt = htc.validate_governed_write_target(
            gp, isolated_test_mode=isolated_test_mode, role="governed_target",
            control_inputs=ctrl_inputs, require_target_class=False,
        )
        if not ok_gt:
            return trust_ctx, None, None, None, None, err_gt or "GOVERNED_TARGET_PATH_REJECTED", htc.EXIT_FAIL, det_gt

    ok_tm_env, err_tm_env, ext_manifest_obj, tm_sig_meta = htc.verify_signed_target_manifest_envelope(
        target_manifest_path=target_manifest_path,
        patch_path=None,
        trust_root=trust_ctx,
    )
    if not ok_tm_env or ext_manifest_obj is None:
        return trust_ctx, None, None, None, None, err_tm_env or "TARGET_MANIFEST_SIGNATURE_INVALID", htc.EXIT_FAIL, tm_sig_meta

    sch_p = target_pcb.with_suffix(".kicad_sch")
    pro_p = target_pcb.with_suffix(".kicad_pro")
    dru_p = target_pcb.with_suffix(".kicad_dru")
    if not sch_p.exists():
        return trust_ctx, None, None, ext_manifest_obj, None, "MISSING_SCHEMATIC_PARITY_BLOCKED", htc.EXIT_BLOCKED, {"path": str(sch_p)}
    if not pro_p.exists() or not dru_p.exists():
        return trust_ctx, None, None, ext_manifest_obj, None, "MISSING_PROJECT_OR_DRU_SIDECAR", htc.EXIT_FAIL, {}

    b_orig = pcbnew.LoadBoard(str(target_pcb))
    live_manifest = hp3.build_target_manifest(target_pcb, b_orig, explicit_lib_root)
    ok_ext, err_ext, det_ext = hp3.validate_target_manifest_strict(
        ext_manifest_obj, live_manifest, source_label="EXTERNAL_TARGET_MANIFEST", require_schema_version=True
    )
    if not ok_ext:
        return trust_ctx, live_manifest, None, ext_manifest_obj, b_orig, err_ext or "TARGET_MANIFEST_MISMATCH", htc.EXIT_FAIL, {"mismatches": det_ext}

    live_hashes = {
        "pcb_sha256": live_manifest["target_pcb_sha256"],
        "sch_sha256": live_manifest["target_sch_sha256"],
        "pro_sha256": live_manifest["target_pro_sha256"],
        "dru_sha256": live_manifest["target_dru_sha256"],
        "netlist_sha256": live_manifest["qa_canonical_netlist_sha256"],
        "fp_lib_table_sha256": live_manifest.get("fp_lib_table_sha256"),
        "footprints_tree_sha256": live_manifest.get("footprint_libs_digest"),
    }
    ok_auth, err_auth, auth_info = htc.verify_signed_authorization_bundle(
        auth_manifest_path=auth_manifest_path,
        trusted_baseline_path=trusted_baseline_path,
        target_manifest_path=target_manifest_path,
        target_manifest_obj=ext_manifest_obj,
        trust_root=trust_ctx,
        required_operations={required_operation},
        live_target_hashes=live_hashes,
        replay_ledger_path=replay_ledger_path,
        target_pcb_path=target_pcb,
        output_paths=output_paths,
        platform_admission_path=platform_admission_path,
        formal_target_clearance_path=formal_target_clearance_path,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root,
        replay_checkpoint_path=replay_checkpoint_path,
    )
    if not ok_auth:
        rec_rc = int(auth_info.get("recommended_exit_code", htc.EXIT_FAIL)) if isinstance(auth_info, dict) else htc.EXIT_FAIL
        return trust_ctx, live_manifest, None, ext_manifest_obj, b_orig, err_auth or "UNAUTHORIZED_OPERATION", rec_rc, auth_info

    return trust_ctx, live_manifest, auth_info, ext_manifest_obj, b_orig, None, htc.EXIT_PASS, tm_sig_meta


def governed_place_footprint_v320(
    target_pcb: Path,
    ref: str,
    x: Optional[float] = None,
    y: Optional[float] = None,
    dx: float = 0.0,
    dy: float = 0.0,
    rot: Optional[float] = None,
    output_pcb: Optional[Path] = None,
    mech_spec: Optional[Path] = None,
    target_manifest_path: Optional[Path] = None,
    auth_manifest_path: Optional[Path] = None,
    trusted_baseline_path: Optional[Path] = None,
    replay_ledger_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
    dry_run: bool = False,
    isolated_test_mode: bool = False,
    isolated_test_trust_root: Optional[Path] = None,
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Unified v3.2.4 governed footprint placement.
    `--no-rollback` is permanently removed; every placement requires Ed25519-signed authorization
    explicitly scoping `allowed_refs` & `max_delta_mm`, executes in an isolated copy with mechanical
    + KiCad 9.0.9 DRC + schematic parity + per-net unconnected gates, and commits atomically.
    """
    t0 = time.time()
    out_pcb = (output_pcb or target_pcb).resolve()
    pre_target_sha = htc.sha256_file(target_pcb)
    pre_out_sha = htc.sha256_file(out_pcb)
    trust_ctx: Optional[htc.TrustRootContext] = None
    auth_info: Optional[Dict[str, Any]] = None
    ext_tm_obj: Optional[Dict[str, Any]] = None
    cred_paths = {
        "trust_root": isolated_test_trust_root if isolated_test_mode else htc.PRODUCTION_TRUST_ROOT_PATH,
        "qa_trust_root": isolated_test_qa_trust_root if isolated_test_mode else htc.PRODUCTION_QA_TRUST_ROOT_PATH,
        "target_manifest": target_manifest_path,
        "auth_manifest": auth_manifest_path,
        "trusted_baseline": trusted_baseline_path,
        "platform_admission": platform_admission_path,
        "formal_target_clearance": formal_target_clearance_path,
        "replay_checkpoint": replay_checkpoint_path if isolated_test_mode else htc.DEFAULT_PRODUCTION_REPLAY_CHECKPOINT,
    }

    def _fail(code: str, rc: int = htc.EXIT_FAIL, rolled_back: bool = False, **extra: Any) -> Dict[str, Any]:
        post_t = htc.sha256_file(target_pcb)
        post_o = htc.sha256_file(out_pcb)
        audit = htc.build_post_execution_audit_record(
            operation_type="place_footprint",
            trust_root=trust_ctx,
            auth_info=auth_info,
            target_files_before={str(target_pcb): pre_target_sha, str(out_pcb): pre_out_sha},
            target_files_after={str(target_pcb): post_t, str(out_pcb): post_o},
            status="BLOCKED" if rc == htc.EXIT_BLOCKED else "FAIL",
            exit_code=rc,
            failure_code=code,
            failure_detail=extra if extra else None,
            credential_paths=cred_paths,
            claimed_target_class=str((ext_tm_obj or {}).get("target_class") or "") or None,
        )
        return {
            "status": "BLOCKED" if rc == htc.EXIT_BLOCKED else "FAIL",
            "exit_code": rc,
            "engine_version": htc.ENGINE_VERSION,
            "execution_mode": trust_ctx.execution_mode if trust_ctx else ("ISOLATED_TEST_MODE_NOT_PRODUCTION_ADMISSION" if isolated_test_mode else "PRODUCTION"),
            "production_trust_root_verified": bool(trust_ctx and trust_ctx.is_production),
            "qa_admission_self_signed": False,
            "failure_code": code,
            "rolled_back": rolled_back,
            "target_bytes_unchanged": (pre_target_sha == post_t),
            "output_bytes_unchanged": (pre_out_sha == post_o),
            "audit_record": audit,
            **extra,
        }

    out_check_list = ([] if (dry_run and output_pcb is None) else [out_pcb])
    trust_ctx, live_m, auth_info, ext_tm_obj, b_orig, err, rc, det = _verify_common_preflight(
        target_pcb, out_check_list, target_manifest_path, auth_manifest_path, trusted_baseline_path,
        "place_footprint", explicit_lib_root, replay_ledger_path, isolated_test_mode, isolated_test_trust_root,
        platform_admission_path=platform_admission_path, formal_target_clearance_path=formal_target_clearance_path,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root, replay_checkpoint_path=replay_checkpoint_path,
    )
    if err or trust_ctx is None or live_m is None or auth_info is None or b_orig is None:
        return _fail(err or "PREFLIGHT_FAILED", rc=rc, detail=det)

    # Scope validation for `place_footprint`
    auth_obj = auth_info["auth_obj"]
    scope = auth_obj.get("place_scope")
    if not isinstance(scope, dict):
        return _fail("AUTH_MISSING_PLACE_SCOPE", detail="place_footprint authorization requires `place_scope` dict.")
    allowed_refs = scope.get("allowed_refs")
    if not isinstance(allowed_refs, list) or ref not in allowed_refs:
        return _fail("AUTH_PLACE_REF_OUT_OF_SCOPE", ref=ref, allowed_refs=allowed_refs)

    fp_orig = b_orig.FindFootprintByReference(ref)
    if fp_orig is None:
        return _fail("FOOTPRINT_NOT_FOUND", ref=ref)
    old_x = round(pcbnew.ToMM(fp_orig.GetPosition().x), 4)
    old_y = round(pcbnew.ToMM(fp_orig.GetPosition().y), 4)
    old_rot = round(fp_orig.GetOrientationDegrees(), 2)
    nx = round(old_x + dx if x is None else x, 4)
    ny = round(old_y + dy if y is None else y, 4)
    nrot = round(old_rot if rot is None else rot, 2)
    dist = round(math.hypot(nx - old_x, ny - old_y), 4)
    max_delta = float(scope.get("max_delta_mm", 0.0))
    if dist > max_delta + 1e-6:
        return _fail("AUTH_PLACE_DELTA_EXCEEDS_SCOPE", ref=ref, requested_delta_mm=dist, max_delta_mm=max_delta)
    if abs((nrot - old_rot) % 360.0) > 1e-3 and not bool(scope.get("allow_rotation", False)):
        return _fail("AUTH_PLACE_ROTATION_OUT_OF_SCOPE", ref=ref, old_rot=old_rot, new_rot=nrot)

    if dry_run:
        post_t = htc.sha256_file(target_pcb)
        return {
            "status": "NOT_RUN",
            "exit_code": htc.EXIT_NOT_RUN,
            "engine_version": htc.ENGINE_VERSION,
            "execution_mode": trust_ctx.execution_mode,
            "production_trust_root_verified": trust_ctx.is_production,
            "qa_admission_self_signed": False,
            "dry_run": True,
            "nonce_consumed": False,
            "target_bytes_unchanged": (pre_target_sha == post_t),
            "ref": ref,
            "old_pos_mm": [old_x, old_y],
            "planned_pos_mm": [nx, ny],
            "delta_mm": dist,
        }

    cli_info = hp3.probe_kicad_cli()
    if not cli_info.get("available") or not cli_info.get("supports_schematic_parity"):
        return _fail("KICAD_CLI_PARITY_UNAVAILABLE", rc=htc.EXIT_BLOCKED)

    pro_p = target_pcb.with_suffix(".kicad_pro")
    dru_p = target_pcb.with_suffix(".kicad_dru")
    sch_p = target_pcb.with_suffix(".kicad_sch")
    orig_pro = pro_p.read_bytes()
    orig_dru = dru_p.read_bytes()

    with tempfile.TemporaryDirectory(prefix="halo_v320_place_") as td:
        tdp = Path(td)
        base_stage = hp3.stage_isolated_project(target_pcb, tdp / "base", explicit_lib_root)
        cand_stage = hp3.stage_isolated_project(target_pcb, tdp / "cand", explicit_lib_root)

        drc_before = hp3.run_native_drc_with_parity(base_stage, cli_info, tdp / "drc_before.json")
        if drc_before["status"] != "OK":
            return _fail("BASELINE_DRC_OR_PARITY_BLOCKED", rc=htc.EXIT_BLOCKED, detail=drc_before)

        bc = pcbnew.LoadBoard(str(cand_stage))
        fpc = bc.FindFootprintByReference(ref)
        fpc.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny)))
        fpc.SetOrientationDegrees(nrot)
        if list(bc.Zones()):
            pcbnew.ZONE_FILLER(bc).Fill(bc.Zones())
        pcbnew.SaveBoard(str(cand_stage), bc)
        cand_stage.with_suffix(".kicad_pro").write_bytes(orig_pro)
        cand_stage.with_suffix(".kicad_dru").write_bytes(orig_dru)

        mech = check_board_mechanical(cand_stage, mech_spec)
        drc_after = hp3.run_native_drc_with_parity(cand_stage, cli_info, tdp / "drc_after.json")
        if drc_after["status"] != "OK":
            return _fail("POST_PLACE_DRC_OR_PARITY_BLOCKED", rc=htc.EXIT_BLOCKED, rolled_back=True, detail=drc_after)

        b_after = pcbnew.LoadBoard(str(cand_stage))
        # Ensure ONLY the authorized footprint moved, and ALL DRC/parity/per-net/copper/keepout invariants hold!
        fp0 = hp3.footprint_map(b_orig)
        fp1 = hp3.footprint_map(b_after)
        other_fp_changed = any(k != ref and fp0.get(k) != fp1.get(k) for k in set(fp0) | set(fp1))
        failed: List[str] = []
        if not mech.get("passed", False):
            failed.append(f"MECH_VIOLATION:{mech.get('violation_count')}")
        if other_fp_changed:
            failed.append("UNAUTHORIZED_OTHER_FOOTPRINT_CHANGED")
        if drc_after["shorts_total"] > 0:
            failed.append(f"GATE1_NEW_SHORTS:{drc_after['shorts_total']}")
        if drc_after["errors_total"] > drc_before["errors_total"]:
            failed.append(f"GATE2_NEW_DRC_ERRORS:{drc_before['errors_total']}->{drc_after['errors_total']}")
        if drc_after["warnings_total"] > drc_before["warnings_total"]:
            failed.append(f"GATE3_NEW_DRC_WARNINGS:{drc_before['warnings_total']}->{drc_after['warnings_total']}")
        if drc_after["unconnected_total"] > drc_before["unconnected_total"]:
            failed.append(f"GATE4_UNCONNECTED_REGRESSION:{drc_before['unconnected_total']}->{drc_after['unconnected_total']}")
        per_net_reg = {
            n: {"before": drc_before["unconnected_by_net"].get(n, 0), "after": c}
            for n, c in sorted(drc_after["unconnected_by_net"].items())
            if c > drc_before["unconnected_by_net"].get(n, 0)
        }
        if per_net_reg:
            failed.append(f"GATE4_PER_NET_UNCONNECTED_REGRESSION:{sorted(per_net_reg.keys())}")
        if drc_after["schematic_parity_total"] > drc_before["schematic_parity_total"]:
            failed.append(f"GATE7_PARITY_REGRESSION:{drc_before['schematic_parity_total']}->{drc_after['schematic_parity_total']}")
        if hp3.compute_qa_canonical_netlist_sha256(b_orig) != hp3.compute_qa_canonical_netlist_sha256(b_after):
            failed.append("GATE7_NETLIST_MUTATED")
        if hp3.keepout_zone_counter(b_orig) != hp3.keepout_zone_counter(b_after):
            failed.append("GATE6_KEEPOUT_MUTATED")

        if failed:
            return _fail(
                "PLACE_VERIFICATION_GATES_FAILED",
                rolled_back=True,
                failed_gates=failed,
                drc_before=[drc_before["errors_total"], drc_before["shorts_total"], drc_before["warnings_total"], drc_before["unconnected_total"]],
                drc_after=[drc_after["errors_total"], drc_after["shorts_total"], drc_after["warnings_total"], drc_after["unconnected_total"]],
            )

        ro_base_pl: List[Optional[Path]] = [
            target_manifest_path, auth_manifest_path, trusted_baseline_path,
            platform_admission_path, formal_target_clearance_path, replay_checkpoint_path,
            isolated_test_qa_trust_root,
        ]
        if out_pcb.resolve() != target_pcb.resolve():
            ro_base_pl.append(target_pcb)
        tx = htc.AtomicMultiFileTransaction(
            out_pcb.parent,
            allowed_root=out_pcb.parent,
            isolated_test_mode=isolated_test_mode,
            readonly_baseline_paths=ro_base_pl,
        )
        tx.add_file_from_path(out_pcb, cand_stage)
        for ext, orig_p in ((".kicad_pro", pro_p), (".kicad_dru", dru_p), (".kicad_sch", sch_p)):
            dst_s = out_pcb.with_suffix(ext)
            if not dst_s.exists():
                tx.add_file_from_path(dst_s, orig_p)
        rl_pl = htc.ReplayLedger(
            replay_ledger_path or htc.DEFAULT_PRODUCTION_REPLAY_LEDGER,
            isolated_test_mode=isolated_test_mode,
            checkpoint_path=replay_checkpoint_path,
        )
        try:
            rl_pl.reserve_for_commit(
                transaction_id=tx.tx_id,
                approval_id=auth_info["approval_id"],
                nonce=auth_info["nonce"],
                auth_sha256=auth_info["auth_manifest_sha256"],
                operation_type="place_footprint",
                target_sha256=live_m["target_pcb_sha256"],
                expected_files_pre_sha256={str(it.dest): it.pre_sha256 for it in tx._items},
                expected_files_post_sha256={str(it.dest): it.new_sha256 for it in tx._items},
                journal_path=tx.journal_path,
                approval_namespace=auth_info.get("approval_namespace"),
                target_class=auth_info.get("target_class"),
                admission_stage=auth_info.get("admission_stage"),
                target_manifest_sha256=auth_info.get("target_manifest_sha256"),
                trusted_baseline_sha256=auth_info.get("trusted_baseline_sha256"),
                platform_capability_admission_sha256=auth_info.get("platform_capability_admission_sha256"),
                formal_target_clearance_sha256=auth_info.get("formal_target_clearance_sha256"),
            )
        except htc.ReplayLedgerError as rle:
            return _fail(rle.failure_code, rc=rle.exit_code, rolled_back=True, detail=rle.detail)
        tx_summary = tx.commit()
        if not tx_summary.get("committed"):
            if tx_summary.get("rollback_verification", {}).get("all_restored_exact_sha256", False):
                try:
                    rl_pl.abort_reservation_after_verified_rollback(tx.tx_id, rollback_verified=True)
                except htc.ReplayLedgerError as rle_ab:
                    return _fail(rle_ab.failure_code, rc=htc.EXIT_BLOCKED, rolled_back=True, detail=rle_ab.detail, transaction_summary=tx_summary)
            return _fail("MULTI_FILE_ATOMIC_COMMIT_ROLLED_BACK", rolled_back=True, transaction_summary=tx_summary)
        try:
            rl_pl.finalize_consumed(tx.tx_id)
        except htc.ReplayLedgerError as rle_fin:
            return _fail(rle_fin.failure_code, rc=htc.EXIT_BLOCKED, rolled_back=False, detail=rle_fin.detail, transaction_summary=tx_summary)

    post_t = htc.sha256_file(target_pcb)
    post_o = htc.sha256_file(out_pcb)
    audit = htc.build_post_execution_audit_record(
        operation_type="place_footprint",
        trust_root=trust_ctx,
        auth_info=auth_info,
        target_files_before={str(target_pcb): pre_target_sha, str(out_pcb): pre_out_sha},
        target_files_after={str(target_pcb): post_t, str(out_pcb): post_o},
        status="PASS",
        exit_code=htc.EXIT_PASS,
        transaction_summary=tx_summary,
        credential_paths=cred_paths,
    )
    return {
        "status": "PASS",
        "exit_code": htc.EXIT_PASS,
        "engine_version": htc.ENGINE_VERSION,
        "execution_mode": trust_ctx.execution_mode,
        "production_trust_root_verified": trust_ctx.is_production,
        "qa_admission_self_signed": False,
        "ref": ref,
        "old_pos_mm": [old_x, old_y],
        "new_pos_mm": [nx, ny],
        "elapsed_s": round(time.time() - t0, 3),
        "transaction_summary": tx_summary,
        "audit_record": audit,
    }


def governed_edit_schematic_v320(
    target_sch: Path,
    rename_label: Optional[str] = None,
    output_sch: Optional[Path] = None,
    target_manifest_path: Optional[Path] = None,
    auth_manifest_path: Optional[Path] = None,
    trusted_baseline_path: Optional[Path] = None,
    replay_ledger_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
    dry_run: bool = False,
    isolated_test_mode: bool = False,
    isolated_test_trust_root: Optional[Path] = None,
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Unified v3.2.4 governed schematic edit (`edit-sch`).
    Requires matching PCB/PRO/DRU sidecars, Ed25519-signed target manifest + authorization (`edit_schematic`,
    exact `allowed_label_renames`), executes in an isolated stage with native KiCad 9.0.9 ERC + PCB schematic
    parity verification, and commits atomically via `AtomicMultiFileTransaction`.
    """
    t0 = time.time()
    target_pcb = target_sch.with_suffix(".kicad_pcb")
    out_sch = (output_sch or target_sch).resolve()
    pre_sch_sha = htc.sha256_file(target_sch)
    pre_out_sha = htc.sha256_file(out_sch)
    trust_ctx: Optional[htc.TrustRootContext] = None
    auth_info: Optional[Dict[str, Any]] = None
    ext_tm_obj: Optional[Dict[str, Any]] = None
    cred_paths = {
        "trust_root": isolated_test_trust_root if isolated_test_mode else htc.PRODUCTION_TRUST_ROOT_PATH,
        "qa_trust_root": isolated_test_qa_trust_root if isolated_test_mode else htc.PRODUCTION_QA_TRUST_ROOT_PATH,
        "target_manifest": target_manifest_path,
        "auth_manifest": auth_manifest_path,
        "trusted_baseline": trusted_baseline_path,
        "platform_admission": platform_admission_path,
        "formal_target_clearance": formal_target_clearance_path,
        "replay_checkpoint": replay_checkpoint_path if isolated_test_mode else htc.DEFAULT_PRODUCTION_REPLAY_CHECKPOINT,
    }

    def _fail(code: str, rc: int = htc.EXIT_FAIL, rolled_back: bool = False, **extra: Any) -> Dict[str, Any]:
        post_s = htc.sha256_file(target_sch)
        post_o = htc.sha256_file(out_sch)
        audit = htc.build_post_execution_audit_record(
            operation_type="edit_schematic",
            trust_root=trust_ctx,
            auth_info=auth_info,
            target_files_before={str(target_sch): pre_sch_sha, str(out_sch): pre_out_sha},
            target_files_after={str(target_sch): post_s, str(out_sch): post_o},
            status="BLOCKED" if rc == htc.EXIT_BLOCKED else "FAIL",
            exit_code=rc,
            failure_code=code,
            failure_detail=extra if extra else None,
            credential_paths=cred_paths,
            claimed_target_class=str((ext_tm_obj or {}).get("target_class") or "") or None,
        )
        return {
            "status": "BLOCKED" if rc == htc.EXIT_BLOCKED else "FAIL",
            "exit_code": rc,
            "engine_version": htc.ENGINE_VERSION,
            "execution_mode": trust_ctx.execution_mode if trust_ctx else ("ISOLATED_TEST_MODE_NOT_PRODUCTION_ADMISSION" if isolated_test_mode else "PRODUCTION"),
            "production_trust_root_verified": bool(trust_ctx and trust_ctx.is_production),
            "qa_admission_self_signed": False,
            "failure_code": code,
            "rolled_back": rolled_back,
            "target_bytes_unchanged": (pre_sch_sha == post_s),
            "output_bytes_unchanged": (pre_out_sha == post_o),
            "audit_record": audit,
            **extra,
        }

    if not target_sch.exists():
        return _fail("TARGET_SCH_NOT_FOUND", path=str(target_sch))

    sch_out_list = ([] if (dry_run and output_sch is None) else [out_sch])
    trust_ctx, live_m, auth_info, ext_tm_obj, _, err, rc, det = _verify_common_preflight(
        target_pcb, sch_out_list, target_manifest_path, auth_manifest_path, trusted_baseline_path,
        "edit_schematic", explicit_lib_root, replay_ledger_path, isolated_test_mode, isolated_test_trust_root,
        platform_admission_path=platform_admission_path, formal_target_clearance_path=formal_target_clearance_path,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root, replay_checkpoint_path=replay_checkpoint_path,
    )
    if err or trust_ctx is None or live_m is None or auth_info is None:
        return _fail(err or "PREFLIGHT_FAILED", rc=rc, detail=det)

    auth_obj = auth_info["auth_obj"]
    scope = auth_obj.get("schematic_scope")
    if not isinstance(scope, dict):
        return _fail("AUTH_MISSING_SCHEMATIC_SCOPE")
    allowed_renames = scope.get("allowed_label_renames")
    if rename_label:
        if not isinstance(allowed_renames, list) or rename_label not in allowed_renames:
            return _fail("AUTH_SCH_RENAME_OUT_OF_SCOPE", requested=rename_label, allowed_label_renames=allowed_renames)
        if "=" not in rename_label:
            return _fail("INVALID_RENAME_LABEL_FORMAT", requested=rename_label)
    else:
        return _fail("NO_SCHEMATIC_MUTATION_SPECIFIED")

    old_l, new_l = rename_label.split("=", 1)
    orig_text = target_sch.read_text(encoding="utf-8")
    pat = re.compile(rf'(\((?:global_label|label)\s+")({re.escape(old_l)})(")')
    new_text, n_sub = pat.subn(rf"\g<1>{new_l}\g<3>", orig_text)

    if dry_run:
        post_s = htc.sha256_file(target_sch)
        return {
            "status": "NOT_RUN",
            "exit_code": htc.EXIT_NOT_RUN,
            "engine_version": htc.ENGINE_VERSION,
            "execution_mode": trust_ctx.execution_mode,
            "production_trust_root_verified": trust_ctx.is_production,
            "qa_admission_self_signed": False,
            "dry_run": True,
            "nonce_consumed": False,
            "target_bytes_unchanged": (pre_sch_sha == post_s),
            "rename_label": rename_label,
            "substitutions_planned": n_sub,
        }

    cli_info = hp3.probe_kicad_cli()
    if not cli_info.get("available") or not cli_info.get("supports_schematic_parity"):
        return _fail("KICAD_CLI_PARITY_UNAVAILABLE", rc=htc.EXIT_BLOCKED)

    with tempfile.TemporaryDirectory(prefix="halo_v320_editsch_") as td:
        tdp = Path(td)
        base_pcb_st = hp3.stage_isolated_project(target_pcb, tdp / "base", explicit_lib_root)
        cand_pcb_st = hp3.stage_isolated_project(target_pcb, tdp / "cand", explicit_lib_root)
        base_sch_st = base_pcb_st.with_suffix(".kicad_sch")
        cand_sch_st = cand_pcb_st.with_suffix(".kicad_sch")

        erc_before = _run_native_erc_kicad9(base_sch_st, tdp / "erc_before.json")
        if erc_before["status"] != "OK":
            return _fail("BASELINE_ERC_BLOCKED", rc=htc.EXIT_BLOCKED, detail=erc_before)
        drc_before = hp3.run_native_drc_with_parity(base_pcb_st, cli_info, tdp / "drc_before.json")
        if drc_before["status"] != "OK":
            return _fail("BASELINE_DRC_PARITY_BLOCKED", rc=htc.EXIT_BLOCKED, detail=drc_before)
        nl_before, nl_err0 = _run_native_sch_netlist_digest_kicad9(base_sch_st, tdp / "nl_before.net")
        if nl_before is None:
            return _fail("BASELINE_SCH_NETLIST_BLOCKED", rc=htc.EXIT_BLOCKED, detail=nl_err0)

        cand_sch_st.write_text(new_text, encoding="utf-8")
        erc_after = _run_native_erc_kicad9(cand_sch_st, tdp / "erc_after.json")
        if erc_after["status"] != "OK":
            return _fail("POST_EDIT_ERC_BLOCKED", rc=htc.EXIT_BLOCKED, rolled_back=True, detail=erc_after)
        drc_after = hp3.run_native_drc_with_parity(cand_pcb_st, cli_info, tdp / "drc_after.json")
        if drc_after["status"] != "OK":
            return _fail("POST_EDIT_PARITY_BLOCKED", rc=htc.EXIT_BLOCKED, rolled_back=True, detail=drc_after)
        nl_after, nl_err1 = _run_native_sch_netlist_digest_kicad9(cand_sch_st, tdp / "nl_after.net")
        if nl_after is None:
            return _fail("POST_EDIT_SCH_NETLIST_BLOCKED", rc=htc.EXIT_BLOCKED, rolled_back=True, detail=nl_err1)

        bn_par = drc_before["normalized_buckets"]["schematic_parity"]
        cn_par = drc_after["normalized_buckets"]["schematic_parity"]
        new_parity_ids = sum((cn_par - bn_par).values())
        failed: List[str] = []
        if erc_after["errors_total"] > erc_before["errors_total"]:
            failed.append(f"ERC_NEW_ERRORS:{erc_before['errors_total']}->{erc_after['errors_total']}")
        if erc_after["warnings_total"] > erc_before["warnings_total"]:
            failed.append(f"ERC_NEW_WARNINGS:{erc_before['warnings_total']}->{erc_after['warnings_total']}")
        allow_parity = bool(scope.get("allow_parity_delta", False))
        if not allow_parity:
            if drc_after["schematic_parity_total"] > drc_before["schematic_parity_total"] or new_parity_ids > 0:
                failed.append(f"SCH_PCB_PARITY_REGRESSION:{drc_before['schematic_parity_total']}->{drc_after['schematic_parity_total']}(new_ids={new_parity_ids})")
            if nl_after != nl_before:
                failed.append("SCH_NETLIST_MUTATED_WITHOUT_PCB_SYNC")

        if failed:
            return _fail(
                "SCHEMATIC_VERIFICATION_GATES_FAILED",
                rolled_back=True,
                failed_gates=failed,
                erc_before=erc_before,
                erc_after=erc_after,
                parity_before_after=[drc_before["schematic_parity_total"], drc_after["schematic_parity_total"]],
            )

        ro_base_sch: List[Optional[Path]] = [
            target_manifest_path, auth_manifest_path, trusted_baseline_path,
            platform_admission_path, formal_target_clearance_path, replay_checkpoint_path,
            isolated_test_qa_trust_root,
        ]
        if out_sch.resolve() != target_sch.resolve():
            ro_base_sch.append(target_sch)
        tx = htc.AtomicMultiFileTransaction(
            out_sch.parent,
            allowed_root=out_sch.parent,
            isolated_test_mode=isolated_test_mode,
            readonly_baseline_paths=ro_base_sch,
        )
        tx.add_file_from_path(out_sch, cand_sch_st)
        rl_sch = htc.ReplayLedger(
            replay_ledger_path or htc.DEFAULT_PRODUCTION_REPLAY_LEDGER,
            isolated_test_mode=isolated_test_mode,
            checkpoint_path=replay_checkpoint_path,
        )
        try:
            rl_sch.reserve_for_commit(
                transaction_id=tx.tx_id,
                approval_id=auth_info["approval_id"],
                nonce=auth_info["nonce"],
                auth_sha256=auth_info["auth_manifest_sha256"],
                operation_type="edit_schematic",
                target_sha256=live_m["target_sch_sha256"],
                expected_files_pre_sha256={str(it.dest): it.pre_sha256 for it in tx._items},
                expected_files_post_sha256={str(it.dest): it.new_sha256 for it in tx._items},
                journal_path=tx.journal_path,
                approval_namespace=auth_info.get("approval_namespace"),
                target_class=auth_info.get("target_class"),
                admission_stage=auth_info.get("admission_stage"),
                target_manifest_sha256=auth_info.get("target_manifest_sha256"),
                trusted_baseline_sha256=auth_info.get("trusted_baseline_sha256"),
                platform_capability_admission_sha256=auth_info.get("platform_capability_admission_sha256"),
                formal_target_clearance_sha256=auth_info.get("formal_target_clearance_sha256"),
            )
        except htc.ReplayLedgerError as rle:
            return _fail(rle.failure_code, rc=rle.exit_code, rolled_back=True, detail=rle.detail)
        tx_summary = tx.commit()
        if not tx_summary.get("committed"):
            if tx_summary.get("rollback_verification", {}).get("all_restored_exact_sha256", False):
                try:
                    rl_sch.abort_reservation_after_verified_rollback(tx.tx_id, rollback_verified=True)
                except htc.ReplayLedgerError as rle_ab:
                    return _fail(rle_ab.failure_code, rc=htc.EXIT_BLOCKED, rolled_back=True, detail=rle_ab.detail, transaction_summary=tx_summary)
            return _fail("MULTI_FILE_ATOMIC_COMMIT_ROLLED_BACK", rolled_back=True, transaction_summary=tx_summary)
        try:
            rl_sch.finalize_consumed(tx.tx_id)
        except htc.ReplayLedgerError as rle_fin:
            return _fail(rle_fin.failure_code, rc=htc.EXIT_BLOCKED, rolled_back=False, detail=rle_fin.detail, transaction_summary=tx_summary)

    post_s = htc.sha256_file(target_sch)
    post_o = htc.sha256_file(out_sch)
    audit = htc.build_post_execution_audit_record(
        operation_type="edit_schematic",
        trust_root=trust_ctx,
        auth_info=auth_info,
        target_files_before={str(target_sch): pre_sch_sha, str(out_sch): pre_out_sha},
        target_files_after={str(target_sch): post_s, str(out_sch): post_o},
        status="PASS",
        exit_code=htc.EXIT_PASS,
        transaction_summary=tx_summary,
        credential_paths=cred_paths,
    )
    return {
        "status": "PASS",
        "exit_code": htc.EXIT_PASS,
        "engine_version": htc.ENGINE_VERSION,
        "execution_mode": trust_ctx.execution_mode,
        "production_trust_root_verified": trust_ctx.is_production,
        "qa_admission_self_signed": False,
        "substitutions": n_sub,
        "erc_before": {"errors": erc_before["errors_total"], "warnings": erc_before["warnings_total"]},
        "erc_after": {"errors": erc_after["errors_total"], "warnings": erc_after["warnings_total"]},
        "elapsed_s": round(time.time() - t0, 3),
        "transaction_summary": tx_summary,
        "audit_record": audit,
    }


def governed_route_region_v320(
    input_pcb: Path,
    output_pcb: Optional[Path],
    region: Tuple[float, float, float, float],
    search_margin_mm: float = 1.0,
    target_nets: Optional[Set[str]] = None,
    exclude_nets: Optional[Set[str]] = None,
    add_gnd_zone_layers: Optional[List[str]] = None,
    repair_hole_clearance: bool = False,
    grid_step_mm: float = 0.05,
    max_states: int = 45000,
    target_manifest_path: Optional[Path] = None,
    auth_manifest_path: Optional[Path] = None,
    trusted_baseline_path: Optional[Path] = None,
    replay_ledger_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
    dry_run: bool = False,
    isolated_test_mode: bool = False,
    isolated_test_trust_root: Optional[Path] = None,
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Unified v3.2.4 governed `route-region`.
    Validates Ed25519 trust root, signed target manifest & authorization (`route_region`), runs
    routing EXCLUSIVELY inside an isolated staging directory with an in-process `StageTransactionContext`,
    exports a `v3` patch, and commits ONLY via `halo_patch_engine_v3.apply_patch_v3` (8-gate atomic commit).
    """
    pre_in_sha = htc.sha256_file(input_pcb)
    pre_out_sha = htc.sha256_file(output_pcb) if output_pcb else None
    cred_paths = {
        "trust_root": isolated_test_trust_root if isolated_test_mode else htc.PRODUCTION_TRUST_ROOT_PATH,
        "qa_trust_root": isolated_test_qa_trust_root if isolated_test_mode else htc.PRODUCTION_QA_TRUST_ROOT_PATH,
        "target_manifest": target_manifest_path,
        "auth_manifest": auth_manifest_path,
        "trusted_baseline": trusted_baseline_path,
        "platform_admission": platform_admission_path,
        "formal_target_clearance": formal_target_clearance_path,
        "replay_checkpoint": replay_checkpoint_path if isolated_test_mode else htc.DEFAULT_PRODUCTION_REPLAY_CHECKPOINT,
    }
    trust_ctx, live_m, auth_info, ext_tm, _, err, rc, det = _verify_common_preflight(
        input_pcb, [output_pcb] if output_pcb else [], target_manifest_path, auth_manifest_path, trusted_baseline_path,
        "route_region", explicit_lib_root, replay_ledger_path, isolated_test_mode, isolated_test_trust_root,
        platform_admission_path=platform_admission_path, formal_target_clearance_path=formal_target_clearance_path,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root, replay_checkpoint_path=replay_checkpoint_path,
    )
    if err or trust_ctx is None or live_m is None or auth_info is None or ext_tm is None:
        post_in_sha = htc.sha256_file(input_pcb)
        post_out_sha = htc.sha256_file(output_pcb) if output_pcb else None
        f_status = "BLOCKED" if rc == htc.EXIT_BLOCKED else "FAIL"
        audit_fail = htc.build_post_execution_audit_record(
            operation_type="route_region",
            trust_root=trust_ctx,
            auth_info=auth_info,
            target_files_before={str(input_pcb): pre_in_sha, **( {str(output_pcb): pre_out_sha} if output_pcb else {} )},
            target_files_after={str(input_pcb): post_in_sha, **( {str(output_pcb): post_out_sha} if output_pcb else {} )},
            status=f_status,
            exit_code=rc,
            failure_code=err or "PREFLIGHT_FAILED",
            failure_detail=det,
            credential_paths=cred_paths,
            claimed_target_class=str((ext_tm or {}).get("target_class") or "") or None,
        )
        return {
            "status": f_status,
            "exit_code": rc,
            "engine_version": htc.ENGINE_VERSION,
            "qa_admission_self_signed": False,
            "failure_code": err or "PREFLIGHT_FAILED",
            "target_bytes_unchanged": (pre_in_sha == post_in_sha),
            "output_bytes_unchanged": (pre_out_sha == post_out_sha),
            "audit_record": audit_fail,
            "detail": det,
        }

    if dry_run:
        return {
            "status": "NOT_RUN",
            "exit_code": htc.EXIT_NOT_RUN,
            "engine_version": htc.ENGINE_VERSION,
            "execution_mode": trust_ctx.execution_mode,
            "production_trust_root_verified": trust_ctx.is_production,
            "qa_admission_self_signed": False,
            "dry_run": True,
            "nonce_consumed": False,
            "target_bytes_unchanged": (pre_in_sha == htc.sha256_file(input_pcb)),
            "region_mm": list(region),
        }

    with tempfile.TemporaryDirectory(prefix="halo_v320_route_") as td:
        tdp = Path(td)
        staged_in = hp3.stage_isolated_project(input_pcb, tdp / "stage_in", explicit_lib_root)
        staged_out = tdp / "stage_in" / "kicad_project" / "routed_candidate.kicad_pcb"
        with htc.open_verified_stage_context(tdp / "stage_in", auth_info, "route_region") as stage_ctx:
            execute_region_routing(
                input_pcb=staged_in,
                output_pcb=staged_out,
                region=region,
                search_margin_mm=search_margin_mm,
                target_nets=target_nets,
                exclude_nets=exclude_nets,
                add_gnd_zone_layers=add_gnd_zone_layers,
                repair_hole_clearance=repair_hole_clearance,
                grid_step_mm=grid_step_mm,
                max_states=max_states,
                stage_tx_ctx=stage_ctx,
            )
        cand_patch = tdp / "route_region_v3_patch.json"
        hp3.export_patch_v3(
            input_pcb, staged_out, cand_patch, "HALO_V320_ROUTE_REGION",
            explicit_lib_root=explicit_lib_root,
            snapshot_version=str(ext_tm.get("snapshot_version") or "PRE-SNAP"),
        )
        return hp3.apply_patch_v3(
            target_pcb=input_pcb,
            patch_path=cand_patch,
            output_pcb=output_pcb,
            explicit_lib_root=explicit_lib_root,
            target_manifest_path=target_manifest_path,
            auth_manifest_path=auth_manifest_path,
            trusted_baseline_path=trusted_baseline_path,
            replay_ledger_path=replay_ledger_path,
            isolated_test_mode=isolated_test_mode,
            isolated_test_trust_root=isolated_test_trust_root,
            base_operation="route_region",
            platform_admission_path=platform_admission_path,
            formal_target_clearance_path=formal_target_clearance_path,
            isolated_test_qa_trust_root=isolated_test_qa_trust_root,
            replay_checkpoint_path=replay_checkpoint_path,
        )
