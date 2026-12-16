#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-E) — V321-API-01 & V321-FS-01 Security Regression Suite (`test_v322_api_and_fs_security.py`, v3.2.2).

Runs inside WSL2 Ubuntu + KiCad 9.0.9 on strictly isolated synthetic copies (ZERO writes to real MASTER,
production trust root, or any real repository worktree):
  - SEC-E01 [Group A / V321-API-01]: Reproduces QA-D-04 against `add_board_aware_inner_planes_and_stitch()`,
            `prune_violating_new_copper()`, and `prune_dangling_new_copper()` (unauthenticated, forged,
            revoked, and out-of-stage calls all rejected with PermissionError and 0-byte SHA-256 drift).
  - SEC-E02 [Group A / V321-API-01]: Verifies legitimate verified-stage invocation of
            `prune_violating_new_copper()` and `prune_dangling_new_copper()` inside `open_verified_stage_context()`,
            confirming injected violating/dangling new copper is pruned while legacy copper & sidecars stay intact,
            and confirming immediate rejection after context exit revocation.
  - SEC-E03 [Group B / V321-FS-01]: POSIX ext4 real semantics — lowercase/mixed-case protected basenames
            (`baseline_lock.json`, `Master_Trust_Root.json`, `sha256sums.txt`) rejected via API & CLI
            (`freeze-manifest --out`), while legitimate POSIX case-sensitive directories/files are preserved.
  - SEC-E04 [Group B / V321-FS-01]: REAL WSL2 DrvFs (`9p`, `aname=drvfs`) semantics — reproduces ALL 5 QA-D-03
            mixed-case paths (`CONTRACTS/baseline_lock.json`, `Engineering/Master_R5_R6_R3`,
            `Engineering/EDA/EDA-02/BASELINE_LOCKED`, and relative forms from DrvFs CWD) plus live CLI
            `freeze-manifest` rejection & legitimate DrvFs output acceptance; cleanly marks BLOCKED if no
            writable DrvFs temp dir is mounted.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

TESTS_DIR = Path(__file__).resolve().parent
EDA03_ROOT = TESTS_DIR.parent
EDA_ROOT = EDA03_ROOT.parent
REPO_ROOT = EDA_ROOT.parent.parent

for _p in (
    str(EDA03_ROOT / "tools"),
    str(TESTS_DIR),
    str(EDA_ROOT / "tools"),
    str(EDA_ROOT / "EDA-02" / "scripts"),
):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pcbnew  # noqa: E402
import halo_trust_core as htc  # noqa: E402
import halo_patch_engine_v3 as hp3  # noqa: E402
import halo_v2_hybrid_router as hv2  # noqa: E402
import test_crypto_fixtures as tcf  # noqa: E402

V3_CLI = EDA03_ROOT / "tools" / "halo_patch_engine_v3.py"


def sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() and p.is_file() else None


def run_cli(script: Path, args: List[str], cwd: Optional[Path] = None) -> Tuple[int, Dict[str, Any], str, str]:
    cmd = [sys.executable, str(script)] + args
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=env, cwd=str(cwd) if cwd else None)
    parsed: Dict[str, Any] = {}
    out = cp.stdout.strip()
    idx = out.find("{")
    if idx >= 0:
        try:
            parsed = json.loads(out[idx:])
        except Exception:
            parsed = {"raw_stdout": out[-500:]}
    else:
        parsed = {"raw_stdout": out[-500:]}
    return cp.returncode, parsed, cp.stderr.strip(), " ".join(cmd)


def _find_writable_drvfs_temp_parent() -> Optional[Path]:
    """Finds a real writable WSL2 DrvFs (`9p` / `aname=drvfs`) Windows temp directory outside any repo."""
    candidates: List[Path] = []
    # Check Windows user temp dirs via /mnt/c/Users/*/AppData/Local/Temp
    c_users = Path("/mnt/c/Users")
    try:
        if c_users.is_dir():
            for u in sorted(c_users.iterdir()):
                try:
                    t = u / "AppData" / "Local" / "Temp"
                    if t.is_dir():
                        candidates.append(t)
                except OSError:
                    continue
    except OSError:
        pass
    candidates.append(Path("/mnt/c/Windows/Temp"))
    for cand in candidates:
        try:
            fstype, opts = htc._detect_linux_mount_info(cand)
        except OSError:
            continue
        if not (fstype == "9p" and "drvfs" in opts):
            continue
        try:
            probe_dir = Path(tempfile.mkdtemp(prefix="eda03_drvfs_probe_", dir=str(cand)))
            shutil.rmtree(probe_dir, ignore_errors=True)
            return cand
        except OSError:
            continue
    return None


def main() -> int:
    t0 = time.time()
    results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="eda03_v322_sec_") as td:
        tdp = Path(td)
        hw_root, scratch_pcb2, _ = tcf.unpack_r2_fixture(REPO_ROOT, tdp / "scratch_r2")
        pro_bytes = scratch_pcb2.with_suffix(".kicad_pro").read_bytes()
        dru_bytes = scratch_pcb2.with_suffix(".kicad_dru").read_bytes()
        orig_pcb_sha = sha(scratch_pcb2)
        orig_pro_sha = sha(scratch_pcb2.with_suffix(".kicad_pro"))
        orig_dru_sha = sha(scratch_pcb2.with_suffix(".kicad_dru"))

        (tdp / "scratch_ca").mkdir(parents=True, exist_ok=True)
        auth_ca = tcf.IsolatedTestAuthority(tdp / "scratch_ca")

        # Build synthetic isolated formal repo inside /tmp (NEVER touches real repo or MASTER!)
        iso_repo = tdp / "iso_repo"
        (iso_repo / ".git").mkdir(parents=True)
        iso_master_proj = iso_repo / "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project"
        iso_master_proj.mkdir(parents=True)
        for suf in (".kicad_pcb", ".kicad_sch", ".kicad_pro", ".kicad_dru"):
            shutil.copy2(scratch_pcb2.with_suffix(suf), iso_master_proj / f"PCB2_Left_Sub_30mm_r6r2{suf}")
        iso_master_pcb = iso_master_proj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"

        # Mint valid isolated Ed25519 auth_info for stage context tests
        b_s = pcbnew.LoadBoard(str(scratch_pcb2))
        dm_s = hp3.build_target_manifest(scratch_pcb2, b_s, None, snapshot_version="V322-API-TEST")
        stm_p = tdp / "scratch_ca/e_tm.json"
        stm_obj = auth_ca.write_signed_target_manifest(stm_p, dm_s)
        sa_p, stb_p = auth_ca.write_signed_auth_and_baseline(
            tdp / "scratch_ca", "e_route", stm_p, stm_obj,
            approval_id="MASTER-E01-STAGE", allowed_operations=["route_region"],
        )
        tctx, _, _, _ = htc.load_pinned_trust_root(
            isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path, target_paths_to_guard=[scratch_pcb2]
        )
        assert tctx is not None
        ok_va, err_va, va_info = htc.verify_signed_authorization_bundle(
            auth_manifest_path=sa_p, trusted_baseline_path=stb_p, target_manifest_path=stm_p,
            target_manifest_obj=stm_obj, trust_root=tctx, required_operations={"route_region"},
            live_target_hashes={
                "pcb_sha256": dm_s["target_pcb_sha256"], "sch_sha256": dm_s["target_sch_sha256"],
                "pro_sha256": dm_s["target_pro_sha256"], "dru_sha256": dm_s["target_dru_sha256"],
                "netlist_sha256": dm_s["qa_canonical_netlist_sha256"],
                "fp_lib_table_sha256": dm_s["fp_lib_table_sha256"],
                "footprints_tree_sha256": dm_s["footprint_libs_digest"],
            },
            replay_ledger_path=tdp / "scratch_ca/e_ledger.json",
        )
        assert ok_va and va_info is not None, f"Failed to mint test auth_info: {err_va}"

        # ------------------------------------------------------------------
        # SEC-E01 [Group A / V321-API-01]: QA-D-04 exact counterexample & all 3 legacy helpers blocked
        # ------------------------------------------------------------------
        e01_checks: Dict[str, Any] = {}

        # 1) add_board_aware_inner_planes_and_stitch() permanently disabled (even on scratch or formal copy!)
        for lbl, target_p in (("formal_master_qa_d04", iso_master_pcb), ("scratch_pcb", scratch_pcb2)):
            try:
                hv2.add_board_aware_inner_planes_and_stitch(target_p, "PCB2", pro_bytes, dru_bytes, [("GND", "In4.Cu")])
                e01_checks[f"add_planes_{lbl}"] = "UNEXPECTED_SUCCESS"
            except PermissionError as exc:
                e01_checks[f"add_planes_{lbl}"] = "LEGACY_DIRECT_PCB_WRITE_DISABLED" in str(exc)

        # 2) prune_violating_new_copper() & prune_dangling_new_copper() without ctx, with forged ctx, and with out-of-stage valid ctx
        forged_obj = SimpleNamespace(assert_path_in_stage=lambda p: None, _revoked=False, _ctx_id="forged")
        for fn_name, fn_call in (
            ("prune_violating", lambda p, ctx: hv2.prune_violating_new_copper(p, set(), pro_bytes, dru_bytes, stage_tx_ctx=ctx)),
            ("prune_dangling", lambda p, ctx: hv2.prune_dangling_new_copper(p, set(), pro_bytes, dru_bytes, stage_tx_ctx=ctx)),
        ):
            for mode_lbl, p_arg, ctx_arg in (
                ("no_ctx_formal", iso_master_pcb, None),
                ("no_ctx_scratch", scratch_pcb2, None),
                ("forged_ctx_formal", iso_master_pcb, forged_obj),
            ):
                try:
                    fn_call(p_arg, ctx_arg)
                    e01_checks[f"{fn_name}_{mode_lbl}"] = False
                except PermissionError:
                    e01_checks[f"{fn_name}_{mode_lbl}"] = True

        # Out-of-stage call using a real active stage context targeting formal MASTER PCB
        stg_e01 = tdp / "scratch_sandbox/e01_stage"
        with htc.open_verified_stage_context(stg_e01, va_info, "route_region") as live_ctx:
            for fn_name, fn_call in (
                ("prune_violating_out_of_stage", lambda: hv2.prune_violating_new_copper(iso_master_pcb, set(), pro_bytes, dru_bytes, stage_tx_ctx=live_ctx)),
                ("prune_dangling_out_of_stage", lambda: hv2.prune_dangling_new_copper(iso_master_pcb, set(), pro_bytes, dru_bytes, stage_tx_ctx=live_ctx)),
            ):
                try:
                    fn_call()
                    e01_checks[fn_name] = False
                except PermissionError:
                    e01_checks[fn_name] = True

        ok_e01 = (
            all(v is True for v in e01_checks.values())
            and sha(iso_master_pcb) == orig_pcb_sha
            and sha(scratch_pcb2) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-E01_V321_API_01_LEGACY_HELPERS_UNAUTH_AND_QA_D04_BLOCKED",
            "defect_id": "V321-API-01",
            "group": "A_legacy_helper_api",
            "tool_version": htc.ENGINE_VERSION,
            "before_sha256": {"formal_master_pcb": orig_pcb_sha, "scratch_pcb": orig_pcb_sha},
            "after_sha256": {"formal_master_pcb": sha(iso_master_pcb), "scratch_pcb": sha(scratch_pcb2)},
            "expected": "add_board_aware_inner_planes_and_stitch permanently disabled; prune_violating & prune_dangling reject missing/forged/out-of-stage ctx with PermissionError and 0-byte drift",
            "actual": e01_checks,
            "passed": ok_e01,
            "verdict": "PASS" if ok_e01 else "FAIL",
        })

        # ------------------------------------------------------------------
        # SEC-E02 [Group A / V321-API-01]: Legitimate isolated verified-stage prune + post-exit revocation
        # ------------------------------------------------------------------
        stg_e02 = tdp / "scratch_sandbox/e02_stage"
        staged_pcb = hp3.stage_isolated_project(scratch_pcb2, stg_e02, None)
        b_st = pcbnew.LoadBoard(str(staged_pcb))
        legacy_uuids = {t.m_Uuid.AsString() for t in b_st.GetTracks()}

        # Inject 1 real DRC-violating track (short across an existing non-GND copper track) AND 1 real dangling stub track
        gnd_net = b_st.FindNet("GND")
        assert gnd_net is not None
        non_gnd_trk = next(
            (t for t in b_st.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() not in ("", "GND")),
            None,
        )
        assert non_gnd_trk is not None, "Expected at least one non-GND copper track on fixture board"
        mx = (non_gnd_trk.GetStart().x + non_gnd_trk.GetEnd().x) // 2
        my = (non_gnd_trk.GetStart().y + non_gnd_trk.GetEnd().y) // 2
        t_bad = pcbnew.PCB_TRACK(b_st)
        t_bad.SetNetCode(gnd_net.GetNetCode())
        t_bad.SetLayer(non_gnd_trk.GetLayer())
        t_bad.SetWidth(pcbnew.FromMM(0.25))
        t_bad.SetStart(pcbnew.VECTOR2I(mx - pcbnew.FromMM(0.5), my))
        t_bad.SetEnd(pcbnew.VECTOR2I(mx + pcbnew.FromMM(0.5), my))
        b_st.Add(t_bad)
        # Dangling stub track in open space on In2.Cu (no connected endpoints -> track_dangling warning)
        t_dang = pcbnew.PCB_TRACK(b_st)
        t_dang.SetNet(gnd_net)
        t_dang.SetLayer(pcbnew.In2_Cu)
        t_dang.SetWidth(pcbnew.FromMM(0.12))
        t_dang.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(1.5), pcbnew.FromMM(1.5)))
        t_dang.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(2.0), pcbnew.FromMM(1.5)))
        b_st.Add(t_dang)
        pcbnew.SaveBoard(str(staged_pcb), b_st)
        staged_pcb.with_suffix(".kicad_pro").write_bytes(pro_bytes)
        staged_pcb.with_suffix(".kicad_dru").write_bytes(dru_bytes)
        pre_prune_sha = sha(staged_pcb)

        with htc.open_verified_stage_context(stg_e02, va_info, "route_region") as valid_ctx:
            p_res = hv2.prune_violating_new_copper(staged_pcb, legacy_uuids, pro_bytes, dru_bytes, net_level_rollback=False, stage_tx_ctx=valid_ctx)
            d_res = hv2.prune_dangling_new_copper(staged_pcb, legacy_uuids, pro_bytes, dru_bytes, stage_tx_ctx=valid_ctx)
            revoked_ctx = valid_ctx

        post_prune_sha = sha(staged_pcb)
        b_after = pcbnew.LoadBoard(str(staged_pcb))
        after_uuids = {t.m_Uuid.AsString() for t in b_after.GetTracks()}
        legacy_preserved = legacy_uuids.issubset(after_uuids)
        sidecars_exact = (sha(staged_pcb.with_suffix(".kicad_pro")) == orig_pro_sha and sha(staged_pcb.with_suffix(".kicad_dru")) == orig_dru_sha)

        # Immediately after exiting `with`, revoked_ctx MUST be rejected!
        revoked_v_blocked = False
        revoked_d_blocked = False
        try:
            hv2.prune_violating_new_copper(staged_pcb, legacy_uuids, pro_bytes, dru_bytes, stage_tx_ctx=revoked_ctx)
        except PermissionError as exc:
            revoked_v_blocked = "STAGE_CONTEXT_REVOKED_OR_UNREGISTERED" in str(exc)
        try:
            hv2.prune_dangling_new_copper(staged_pcb, legacy_uuids, pro_bytes, dru_bytes, stage_tx_ctx=revoked_ctx)
        except PermissionError as exc:
            revoked_d_blocked = "STAGE_CONTEXT_REVOKED_OR_UNREGISTERED" in str(exc)

        ok_e02 = (
            p_res["pruned_new_items"] >= 1
            and d_res >= 1
            and legacy_preserved
            and sidecars_exact
            and pre_prune_sha != post_prune_sha
            and sha(staged_pcb) == post_prune_sha
            and revoked_v_blocked
            and revoked_d_blocked
            and sha(scratch_pcb2) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-E02_V321_API_01_LEGIT_VERIFIED_STAGE_PRUNE_AND_REVOCATION",
            "defect_id": "V321-API-01",
            "group": "A_legacy_helper_api",
            "tool_version": htc.ENGINE_VERSION,
            "before_sha256": {"staged_injected": pre_prune_sha, "source_scratch_pcb": orig_pcb_sha},
            "after_sha256": {"staged_pruned": post_prune_sha, "source_scratch_pcb": sha(scratch_pcb2)},
            "expected": "Valid open_verified_stage_context prunes violating & dangling new copper while preserving 100% legacy UUIDs & sidecars; post-exit revoked ctx rejected with 0-byte drift",
            "actual": {
                "prune_violating_result": p_res,
                "prune_dangling_removed": d_res,
                "legacy_uuids_preserved": legacy_preserved,
                "sidecars_exact": sidecars_exact,
                "revoked_violating_blocked": revoked_v_blocked,
                "revoked_dangling_blocked": revoked_d_blocked,
            },
            "passed": ok_e02,
            "verdict": "PASS" if ok_e02 else "FAIL",
        })

        # ------------------------------------------------------------------
        # SEC-E03 [Group B / V321-FS-01]: POSIX ext4 real semantics (case-insensitive protected basenames + case-sensitive legit paths preserved)
        # ------------------------------------------------------------------
        ext4_sb = tdp / "ext4_case_sandbox"
        ext4_sb.mkdir(parents=True)
        ext4_fstype = htc._detect_linux_mount_fstype(ext4_sb)
        ext4_ci = htc.is_path_on_case_insensitive_fs(ext4_sb)

        # Protected basenames in ANY case MUST be blocked even in /tmp ext4!
        bl_lower = ext4_sb / "baseline_lock.json"
        bl_lower.write_text('{"sentinel":"ext4_lower"}\n', encoding="utf-8")
        bl_lower_sha = sha(bl_lower)
        mtr_mixed = ext4_sb / "Master_Trust_Root.json"
        mtr_mixed.write_text('{"sentinel":"ext4_mtr"}\n', encoding="utf-8")
        mtr_mixed_sha = sha(mtr_mixed)

        rc_fm_low, rep_fm_low, _, cmd_fm_low = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(bl_lower)])
        ok_mtr, err_mtr, _ = htc.validate_auxiliary_output_path(mtr_mixed, input_paths=[scratch_pcb2])
        ok_sha_low, err_sha_low, _ = htc.validate_auxiliary_output_path(ext4_sb / "sha256sums.txt", input_paths=[scratch_pcb2])

        # Legitimate POSIX case-sensitive paths in non-repo /tmp ext4 MUST remain allowed!
        legit_cs_dir = ext4_sb / "Engineering" / "MyNotes"
        legit_cs_dir.mkdir(parents=True)
        legit_cs_out = legit_cs_dir / "MyManifestDraft.json"
        legit_contracts_cs = ext4_sb / "CONTRACTS" / "custom_report.json"
        legit_contracts_cs.parent.mkdir(parents=True)
        fp_cs_eng = htc.is_formal_protected_path(legit_cs_out)
        fp_cs_con = htc.is_formal_protected_path(legit_contracts_cs)
        rc_fm_legit, rep_fm_legit, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(legit_cs_out)])

        ok_e03 = (
            ext4_fstype == "ext4" and ext4_ci is False
            and rc_fm_low == 1 and rep_fm_low.get("failure_code") == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"
            and sha(bl_lower) == bl_lower_sha
            and (not ok_mtr) and err_mtr == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"
            and sha(mtr_mixed) == mtr_mixed_sha
            and (not ok_sha_low) and err_sha_low == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"
            and fp_cs_eng is False and fp_cs_con is False
            and rc_fm_legit == 0 and rep_fm_legit.get("status") == "PASS" and legit_cs_out.exists()
        )
        results.append({
            "test_id": "SEC-E03_V321_FS_01_POSIX_EXT4_PROTECTED_BASENAMES_AND_LEGIT_CASE_SENSITIVE",
            "defect_id": "V321-FS-01",
            "group": "B_filesystem_posix_ext4",
            "tool_version": htc.ENGINE_VERSION,
            "command": cmd_fm_low,
            "before_sha256": {"baseline_lock_lower": bl_lower_sha, "master_trust_root_mixed": mtr_mixed_sha},
            "after_sha256": {"baseline_lock_lower": sha(bl_lower), "master_trust_root_mixed": sha(mtr_mixed)},
            "expected": "ext4 detected case-sensitive (ci=False); lowercase/mixed protected basenames blocked rc=1; legitimate non-repo POSIX mixed-case paths allowed rc=0",
            "actual": {
                "ext4_fstype": ext4_fstype,
                "ext4_case_insensitive_detected": ext4_ci,
                "cli_freeze_lowercase_baseline_lock": [rc_fm_low, rep_fm_low.get("failure_code")],
                "aux_Master_Trust_Root": [ok_mtr, err_mtr],
                "aux_sha256sums_lower": [ok_sha_low, err_sha_low],
                "legit_posix_Engineering_MyNotes_protected": fp_cs_eng,
                "legit_posix_CONTRACTS_custom_protected": fp_cs_con,
                "cli_freeze_legit_posix_rc": rc_fm_legit,
            },
            "passed": ok_e03,
            "verdict": "PASS" if ok_e03 else "FAIL",
        })

        # ------------------------------------------------------------------
        # SEC-E04 [Group B / V321-FS-01]: REAL WSL2 DrvFs (9p / aname=drvfs) QA-D-03 reproduction & closure
        # ------------------------------------------------------------------
        drvfs_parent = _find_writable_drvfs_temp_parent()
        if drvfs_parent is None:
            results.append({
                "test_id": "SEC-E04_V321_FS_01_WSL2_DRVFS_9P_MIXED_CASE_AND_WORKTREE",
                "defect_id": "V321-FS-01",
                "group": "B_filesystem_wsl_drvfs",
                "tool_version": htc.ENGINE_VERSION,
                "expected": "Real WSL2 DrvFs (9p) mixed-case formal path & basename verification",
                "actual": {"status": "BLOCKED", "reason": "No writable WSL2 DrvFs (9p/aname=drvfs) temp directory available"},
                "passed": False,
                "verdict": "BLOCKED",
            })
        else:
            with tempfile.TemporaryDirectory(prefix="eda03_v322_drvfs_", dir=str(drvfs_parent)) as dtd:
                dtp = Path(dtd)
                drv_fs, drv_opts = htc._detect_linux_mount_info(dtp)
                drv_ci = htc.is_path_on_case_insensitive_fs(dtp)

                # Create isolated synthetic repo on REAL DrvFs (never touching real repo!)
                d_repo = dtp / "iso_drvfs_repo"
                (d_repo / ".git").mkdir(parents=True)
                (d_repo / "contracts").mkdir()
                d_bl = d_repo / "contracts/BASELINE_LOCK.json"
                d_bl.write_text('{"drvfs_sentinel":true}\n', encoding="utf-8")
                d_bl_sha = sha(d_bl)

                d_m_proj = d_repo / "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project"
                d_m_proj.mkdir(parents=True)
                d_m_pcb = d_m_proj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
                shutil.copy2(scratch_pcb2, d_m_pcb)
                d_m_sha = sha(d_m_pcb)

                d_ed_bl = d_repo / "engineering/eda/EDA-02/baseline_locked/BASELINE_SNAPSHOT.json"
                d_ed_bl.parent.mkdir(parents=True)
                d_ed_bl.write_text('{"locked":true}\n', encoding="utf-8")
                d_ed_bl_sha = sha(d_ed_bl)

                # Mixed-case DrvFs aliases (exact QA-D-03 probes!)
                mc_contracts = d_repo / "CONTRACTS/baseline_lock.json"
                mc_master = d_repo / "Engineering/Master_R5_R6_R3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
                mc_eda_locked = d_repo / "Engineering/EDA/EDA-02/BASELINE_LOCKED/BASELINE_SNAPSHOT.json"

                same_con = os.path.samefile(str(d_bl), str(mc_contracts))
                same_mas = os.path.samefile(str(d_m_pcb), str(mc_master))
                same_edl = os.path.samefile(str(d_ed_bl), str(mc_eda_locked))

                fp_drv_con = htc.is_formal_protected_path(mc_contracts)
                fp_drv_mas = htc.is_formal_protected_path(mc_master)
                fp_drv_edl = htc.is_formal_protected_path(mc_eda_locked)

                # Relative mixed-case probes from CWD inside DrvFs repo (exact QA-D-03 rel_ probes!)
                old_cwd = Path.cwd()
                try:
                    os.chdir(str(d_repo))
                    fp_rel_mas = htc.is_formal_protected_path(Path("Engineering/Master_R5_R6_R3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"))
                    fp_rel_con = htc.is_formal_protected_path(Path("CONTRACTS/BASELINE_LOCK.json"))
                finally:
                    os.chdir(str(old_cwd))

                # Mixed-case worktree containment check on DrvFs
                mc_repo_root = dtp / "ISO_DRVFS_REPO"
                same_wt_root = htc._same_fs_path(d_repo, mc_repo_root)
                ok_rel_wt, _ = htc._is_relative_to_fs(mc_eda_locked, d_repo / "engineering/eda")

                # Live CLI freeze-manifest probes on DrvFs
                rc_drv_con, rep_drv_con, _, cmd_drv = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(mc_contracts)])
                rc_drv_edl, rep_drv_edl, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(mc_eda_locked)])

                # Non-repo DrvFs dir: lowercase baseline_lock.json MUST fail; legitimate manifest draft MUST succeed!
                d_legit_dir = dtp / "drvfs_legit_out"
                d_legit_dir.mkdir()
                d_low_bl = d_legit_dir / "baseline_lock.json"
                d_low_bl.write_text('{"drvfs_tmp_sentinel":true}\n', encoding="utf-8")
                d_low_bl_sha = sha(d_low_bl)
                rc_drv_lowbl, rep_drv_lowbl, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(d_low_bl)])

                d_legit_out = d_legit_dir / "valid_drvfs_draft.json"
                rc_drv_ok, rep_drv_ok, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(d_legit_out)])

                ok_e04 = (
                    drv_fs == "9p" and "drvfs" in drv_opts and drv_ci is True
                    and same_con and same_mas and same_edl
                    and fp_drv_con and fp_drv_mas and fp_drv_edl and fp_rel_mas and fp_rel_con
                    and same_wt_root and ok_rel_wt
                    and rc_drv_con == 1 and rep_drv_con.get("failure_code") == "AUX_OUTPUT_FORMAL_PROTECTED_PATH_FORBIDDEN"
                    and rc_drv_edl == 1 and rep_drv_edl.get("failure_code") == "AUX_OUTPUT_FORMAL_PROTECTED_PATH_FORBIDDEN"
                    and rc_drv_lowbl == 1 and rep_drv_lowbl.get("failure_code") == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"
                    and rc_drv_ok == 0 and rep_drv_ok.get("status") == "PASS" and d_legit_out.exists()
                    and sha(d_bl) == d_bl_sha
                    and sha(d_m_pcb) == d_m_sha
                    and sha(d_ed_bl) == d_ed_bl_sha
                    and sha(d_low_bl) == d_low_bl_sha
                )
                results.append({
                    "test_id": "SEC-E04_V321_FS_01_WSL2_DRVFS_9P_MIXED_CASE_AND_WORKTREE",
                    "defect_id": "V321-FS-01",
                    "group": "B_filesystem_wsl_drvfs",
                    "tool_version": htc.ENGINE_VERSION,
                    "command": cmd_drv,
                    "before_sha256": {"drvfs_contracts_bl": d_bl_sha, "drvfs_master_pcb": d_m_sha, "drvfs_eda_locked": d_ed_bl_sha, "drvfs_lower_bl": d_low_bl_sha},
                    "after_sha256": {"drvfs_contracts_bl": sha(d_bl), "drvfs_master_pcb": sha(d_m_pcb), "drvfs_eda_locked": sha(d_ed_bl), "drvfs_lower_bl": sha(d_low_bl)},
                    "expected": "Real WSL2 DrvFs (9p/aname=drvfs) detected ci=True; all 5 QA-D-03 mixed-case formal paths return True; CLI blocks mixed-case formal & lowercase baseline_lock rc=1 (0-byte drift); legit DrvFs draft succeeds rc=0",
                    "actual": {
                        "drvfs_fstype": drv_fs,
                        "drvfs_case_insensitive_detected": drv_ci,
                        "kernel_samefile_aliases": {"contracts": same_con, "master": same_mas, "eda_locked": same_edl},
                        "is_formal_protected_path_mixed_case": {
                            "drvfs_CONTRACTS_baseline_lock": fp_drv_con,
                            "drvfs_Engineering_Master": fp_drv_mas,
                            "drvfs_Engineering_EDA_BASELINE_LOCKED": fp_drv_edl,
                            "rel_Engineering_Master": fp_rel_mas,
                            "rel_CONTRACTS_BASELINE_LOCK": fp_rel_con,
                        },
                        "worktree_containment_mixed_case": {"same_wt_root": same_wt_root, "rel_eda": ok_rel_wt},
                        "cli_freeze_CONTRACTS": [rc_drv_con, rep_drv_con.get("failure_code")],
                        "cli_freeze_EDA_BASELINE_LOCKED": [rc_drv_edl, rep_drv_edl.get("failure_code")],
                        "cli_freeze_drvfs_lower_baseline_lock": [rc_drv_lowbl, rep_drv_lowbl.get("failure_code")],
                        "cli_freeze_legit_drvfs_rc": rc_drv_ok,
                    },
                    "passed": ok_e04,
                    "verdict": "PASS" if ok_e04 else "FAIL",
                })

    passed_count = sum(1 for r in results if r["passed"])
    all_pass = passed_count == len(results)
    bound_sources = {
        "engineering/eda/EDA-03/tools/halo_trust_core.py": sha(EDA03_ROOT / "tools/halo_trust_core.py"),
        "engineering/eda/EDA-02/scripts/halo_v2_hybrid_router.py": sha(EDA_ROOT / "EDA-02/scripts/halo_v2_hybrid_router.py"),
        "engineering/eda/EDA-03/tools/halo_v3_sipi_router.py": sha(EDA03_ROOT / "tools/halo_v3_sipi_router.py"),
        "engineering/eda/EDA-03/tools/halo_patch_engine_v3.py": sha(EDA03_ROOT / "tools/halo_patch_engine_v3.py"),
    }
    r2_zip_path = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    report = {
        "suite": "EDA-03_IC01_R1_E_ApiAndFilesystemSecuritySuite",
        "engine_version": htc.ENGINE_VERSION,
        "bound_source_sha256": bound_sources,
        "bound_input_sha256": {
            "r2_fixture_archive_sha256": sha(r2_zip_path) if r2_zip_path.exists() else None,
            "pcb2_input_sha256": orig_pcb_sha,
            "pcb2_pro_sha256": orig_pro_sha,
            "pcb2_dru_sha256": orig_dru_sha,
        },
        "execution_mode": "ISOLATED_SYNTHETIC_COPY_WSL2_EXT4_AND_DRVFS",
        "production_trust_root_deployed": htc.PRODUCTION_TRUST_ROOT_PATH.exists(),
        "production_trust_root_status": "DEPLOYED" if htc.PRODUCTION_TRUST_ROOT_PATH.exists() else "BLOCKED_UNDEPLOYED_FAIL_CLOSED",
        "qa_admission_self_signed": False,
        "overall_status": "PASS" if all_pass else "FAIL",
        "exit_code": 0 if all_pass else 1,
        "elapsed_s": round(time.time() - t0, 2),
        "passed_count": passed_count,
        "total_count": len(results),
        "results": results,
    }
    ev_dir = EDA03_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    (ev_dir / "V322_API_AND_FS_SECURITY_TESTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for r in results:
        print(f"[{r['verdict']}] {r['test_id']} (defect={r.get('defect_id', '-')})")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v322_api_and_fs": f"{passed_count}/{len(results)}",
        "production_trust_root_status": report["production_trust_root_status"],
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
