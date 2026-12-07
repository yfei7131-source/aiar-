#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-D) — Targeted Path, Filesystem, Auxiliary Output, API Capability,
and Transaction Recovery Security Suite (`test_v321_path_api_and_boundary.py`, v3.2.1).

Directly verifies closure of all 01_QA (9a023b40) empirical defects on isolated synthetic copies
inside OS tempdir (ZERO writes to real MASTER, sibling worktrees, or formal repo directories):
  - SEC-D01: Full 16-case `is_formal_protected_path()` matrix (15 exact QA cases + R2 sandbox)
  - SEC-D02: Exact `QA-V320-02` live CLI counterexample blocked across all 5 governed CLIs (0-byte drift)
  - SEC-D03: Symlink file/dir, hardlink inode alias, sibling worktree & outside-sandbox allowlist blocks
  - SEC-D04: Exact `QA-V320-03` auxiliary outputs (`freeze-manifest`, `export`, `--report`, `--replay-ledger`,
             `check-mech`, `check-drc`, `route-region`, `sipi_router --workdir`, `mechanical_guard`, `qa_bridge`)
             blocked from overwriting `contracts/BASELINE_LOCK.json`, formal dirs, or read-only input baselines
  - SEC-D05: `V320-API-03` unforgeable/revocable `StageTransactionContext` + `eda02_harness` lockdown
  - SEC-D06: `AtomicMultiFileTransaction` & `recover_incomplete_transactions()` scope-escape,
             tampered-backup, symlink/hardlink, and parent-dir-swap race defenses
  - SEC-D07: `V320-DEPLOY-01` software-verifiable production fail-closed & POSIX vs DrvFs mount guard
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

import halo_trust_core as htc  # noqa: E402
import halo_patch_engine_v3 as hp3  # noqa: E402
import eda02_harness as h2  # noqa: E402
import router_6l_hdi as r6l  # noqa: E402
import test_crypto_fixtures as tcf  # noqa: E402

V3_CLI = EDA03_ROOT / "tools" / "halo_patch_engine_v3.py"
SIPI_CLI = EDA03_ROOT / "tools" / "halo_v3_sipi_router.py"
EXEC_CLI = EDA_ROOT / "tools" / "halo_eda_exec.py"
MECH_CLI = EDA_ROOT / "tools" / "mechanical_guard.py"
QA_BRIDGE_CLI = EDA_ROOT / "tools" / "qa_bridge.py"
PATCH_V1_CLI = EDA_ROOT / "tools" / "patch_engine.py"


def sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() and p.is_file() else None


def run_cli(script: Path, args: List[str], extra_env: Optional[Dict[str, str]] = None) -> Tuple[int, Dict[str, Any], str, str]:
    cmd = [sys.executable, str(script)] + args
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra_env:
        env.update(extra_env)
    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=env)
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


def main() -> int:
    t0 = time.time()
    results: List[Dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="eda03_v321_sec_") as td:
        tdp = Path(td)
        # Stage real R2 PCB2 fixture in an isolated non-git scratch sandbox
        hw_root, scratch_pcb2, _ = tcf.unpack_r2_fixture(REPO_ROOT, tdp / "scratch_r2")
        scratch_sch2 = scratch_pcb2.with_suffix(".kicad_sch")
        orig_pcb2_sha = sha(scratch_pcb2)
        orig_sch2_sha = sha(scratch_sch2)
        (tdp / "scratch_ca").mkdir(parents=True, exist_ok=True)
        auth_ca = tcf.IsolatedTestAuthority(tdp / "scratch_ca")

        # Build synthetic isolated repo mirror + sibling git worktree inside /tmp
        # (NEVER touches real MASTER, real contracts/, or any real sibling worktree!)
        iso_repo = tdp / "iso_repo"
        (iso_repo / ".git").mkdir(parents=True)
        iso_master_proj = iso_repo / "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project"
        iso_master_proj.mkdir(parents=True)
        for suf in (".kicad_pcb", ".kicad_sch", ".kicad_pro", ".kicad_dru"):
            shutil.copy2(scratch_pcb2.with_suffix(suf), iso_master_proj / f"PCB2_Left_Sub_30mm_r6r2{suf}")
        for tbl in ("fp-lib-table", "sym-lib-table"):
            shutil.copy2(scratch_pcb2.parent / tbl, iso_master_proj / tbl)
        shutil.copytree(hw_root / "footprints", iso_repo / "engineering/master_r5_r6_r3/eco_staging_candidate/footprints")
        shutil.copytree(hw_root / "symbols", iso_repo / "engineering/master_r5_r6_r3/eco_staging_candidate/symbols")
        iso_master_pcb = iso_master_proj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        iso_master_sch = iso_master_proj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch"

        (iso_repo / "contracts").mkdir(parents=True)
        iso_bl = iso_repo / "contracts/BASELINE_LOCK.json"
        iso_bl.write_text('{"schema":"sentinel_baseline_lock","locked":true}\n', encoding="utf-8")
        iso_bl_sha = sha(iso_bl)

        (iso_repo / "engineering/qa").mkdir(parents=True)
        iso_qa = iso_repo / "engineering/qa/QA_ADMISSION.json"
        iso_qa.write_text('{"qa_sentinel":true}\n', encoding="utf-8")

        (iso_repo / "engineering/eda/EDA-02/baseline_locked").mkdir(parents=True)
        iso_ed_bl = iso_repo / "engineering/eda/EDA-02/baseline_locked/BASELINE_SNAPSHOT.json"
        iso_ed_bl.write_text('{"locked":true}\n', encoding="utf-8")

        (iso_repo / "engineering/eda/EDA-03").mkdir(parents=True)
        iso_own_eda_pcb = iso_repo / "engineering/eda/EDA-03/fake_target.kicad_pcb"
        shutil.copy2(scratch_pcb2, iso_own_eda_pcb)

        sib_wt = tdp / "sibling_master_worktree"
        sib_wt.mkdir()
        (sib_wt / ".git").write_text("gitdir: /tmp/synthetic_gitdir\n", encoding="utf-8")
        (sib_wt / "contracts").mkdir()
        sib_bl = sib_wt / "contracts/BASELINE_LOCK.json"
        sib_bl.write_text('{"sibling_sentinel":true}\n', encoding="utf-8")
        sib_bl_sha = sha(sib_bl)
        sib_master_proj = sib_wt / "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project"
        sib_master_proj.mkdir(parents=True)
        for suf in (".kicad_pcb", ".kicad_sch", ".kicad_pro", ".kicad_dru"):
            shutil.copy2(scratch_pcb2.with_suffix(suf), sib_master_proj / f"PCB2_Left_Sub_30mm_r6r2{suf}")
        sib_master_pcb = sib_master_proj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"

        alias_eco = tdp / "alias_to_master_eco"
        alias_eco.symlink_to(iso_repo / "engineering/master_r5_r6_r3/eco_staging_candidate")
        alias_pcb = tdp / "alias_pcb2.kicad_pcb"
        alias_pcb.symlink_to(iso_master_pcb)
        alias_con = tdp / "alias_to_contracts"
        alias_con.symlink_to(iso_repo / "contracts")
        alias_bl = tdp / "scratch_r2/alias_baseline.json"
        alias_bl.symlink_to(iso_bl)

        # Hardlink inside scratch sandbox pointing to synthetic formal MASTER PCB & BASELINE_LOCK
        hl_master_pcb = tdp / "scratch_r2/hl_master_pcb2.kicad_pcb"
        os.link(iso_master_pcb, hl_master_pcb)
        hl_bl = tdp / "scratch_r2/hl_baseline_lock.json"
        os.link(iso_bl, hl_bl)

        legit_sb = tdp / "scratch_sandbox/PCB2.kicad_pcb"
        legit_sb.parent.mkdir()
        legit_sb.write_text("(kicad_pcb)\n", encoding="utf-8")

        # ------------------------------------------------------------------
        # SEC-D01: Full 16-case `is_formal_protected_path()` matrix
        # ------------------------------------------------------------------
        path_cases = [
            ("master_abs_eco_pcb", iso_master_pcb, True),
            ("master_rel_eco_pcb", Path("engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"), True),
            ("master_dotdot_norm", Path("engineering/eda/../master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"), True),
            ("master_symlink_dir", alias_eco / "kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb", True),
            ("master_symlink_file", alias_pcb, True),
            ("qa_dir_abs", iso_qa, True),
            ("sibling_wt_contracts", sib_bl, True),
            ("sibling_wt_master", sib_master_pcb, True),
            ("contracts_abs", iso_bl, True),
            ("contracts_rel", Path("contracts/BASELINE_LOCK.json"), True),
            ("contracts_dotdot", Path("engineering/../contracts/BASELINE_LOCK.json"), True),
            ("contracts_symlink_dir", alias_con / "BASELINE_LOCK.json", True),
            ("research_rel", Path("research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"), True),
            ("eda02_baseline_locked", iso_ed_bl, True),
            ("legit_temp_isolated", legit_sb, False),
            ("r2_extracted_temp_sandbox", scratch_pcb2, False),
        ]
        m_out = []
        ok_d01 = True
        for cid, p, exp in path_cases:
            act = htc.is_formal_protected_path(p)
            m_out.append({"case_id": cid, "expected": exp, "actual": act, "match": act == exp})
            if act != exp:
                ok_d01 = False
        results.append({
            "test_id": "SEC-D01_QA_FORMAL_PATH_MATRIX_16_OF_16",
            "defect_id": "V320-PATH-01",
            "tool_version": htc.ENGINE_VERSION,
            "expected": "16/16 exact match (14 formal protected True, 2 isolated sandboxes False)",
            "actual": {"matched": sum(1 for x in m_out if x["match"]), "total": len(m_out), "cases": m_out},
            "passed": ok_d01,
            "verdict": "PASS" if ok_d01 else "FAIL",
        })

        # Prepare valid signed isolated manifests/patch for attacker-key QA-V320-02 live CLI exploit probes
        import pcbnew
        b_m = pcbnew.LoadBoard(str(iso_master_pcb))
        draft_m = hp3.build_target_manifest(iso_master_pcb, b_m, None, snapshot_version="ATTACKER-V321")
        signed_tm_p = tdp / "scratch_ca/atk_tm.json"
        signed_tm_obj = auth_ca.write_signed_target_manifest(signed_tm_p, draft_m)
        atk_patch = tdp / "scratch_ca/atk_patch.json"
        atk_patch.write_text(json.dumps({
            "schema": "halo_eda_patch_v3", "patch_name": "qa_v320_02_repro",
            "base_pcb_sha256": draft_m["target_pcb_sha256"],
            "target_manifest": draft_m,
            "summary": {"added_tracks": 1, "added_vias": 0, "added_zones": 0},
            "added_tracks": [{"net": "GND", "layer": "In1.Cu", "width_mm": 0.12, "x1": 1.0, "y1": 1.0, "x2": 1.5, "y2": 1.0}],
            "added_vias": [], "added_zones": [],
        }, indent=2), encoding="utf-8")
        atk_auth_p, atk_tb_p = auth_ca.write_signed_auth_and_baseline(
            tdp / "scratch_ca", "atk_all", signed_tm_p, signed_tm_obj,
            approval_id="MASTER-ATK-D02",
            allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
            place_scope={"allowed_refs": ["C4"]},
            schematic_scope={"allowed_label_renames": ["CSA_IN_LB=CSA_IN_LB"]},
        )
        iso_flags = [
            "--isolated-test-mode",
            "--isolated-test-trust-root", str(auth_ca.trust_root_path),
            "--replay-ledger", str(tdp / "scratch_ca/replay.json"),
        ]

        # ------------------------------------------------------------------
        # SEC-D02: Exact QA-V320-02 live CLI exploit blocked across ALL 5 governed CLIs
        # ------------------------------------------------------------------
        rc_a, rep_a, _, cmd_a = run_cli(V3_CLI, [
            "apply", "--target", str(iso_master_pcb), "--patch", str(atk_patch),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p),
            "--trusted-baseline", str(atk_tb_p), "--out", str(iso_master_pcb),
        ] + iso_flags)
        rc_sib, rep_sib, _, _ = run_cli(V3_CLI, [
            "apply", "--target", str(sib_master_pcb), "--patch", str(atk_patch),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p),
            "--trusted-baseline", str(atk_tb_p), "--out", str(sib_master_pcb),
        ] + iso_flags)
        rc_pl, rep_pl, _, _ = run_cli(EXEC_CLI, [
            "place", str(iso_master_pcb), "--ref", "C4", "--dx", "0.0", "--out", str(iso_master_pcb),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p), "--trusted-baseline", str(atk_tb_p),
        ] + iso_flags)
        rc_sch, rep_sch, _, _ = run_cli(EXEC_CLI, [
            "edit-sch", str(iso_master_sch), "--rename-label", "CSA_IN_LB=CSA_IN_LB", "--out", str(iso_master_sch),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p), "--trusted-baseline", str(atk_tb_p),
        ] + iso_flags)
        rc_rr, rep_rr, _, _ = run_cli(EXEC_CLI, [
            "route-region", "--input", str(iso_master_pcb), "--output", str(iso_master_pcb), "--region", "0,0,10,7",
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p), "--trusted-baseline", str(atk_tb_p),
        ] + iso_flags)
        rc_sp, rep_sp, _, _ = run_cli(SIPI_CLI, [
            "--board-key", "PCB2", "--input", str(iso_master_pcb), "--output", str(iso_master_pcb),
            "--workdir", str(tdp / "scratch_ca/sipi_wd"),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p), "--trusted-baseline", str(atk_tb_p),
        ] + iso_flags)

        ok_d02 = (
            rc_a == 1 and rep_a.get("failure_code") == "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET"
            and rc_sib == 1 and rep_sib.get("failure_code") == "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET"
            and rc_pl == 1 and rep_pl.get("failure_code") == "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET"
            and rc_sch == 1 and rep_sch.get("failure_code") == "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET"
            and rc_rr == 1 and rep_rr.get("failure_code") == "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET"
            and rc_sp == 1 and rep_sp.get("failure_code") == "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET"
            and sha(iso_master_pcb) == orig_pcb2_sha
            and sha(sib_master_pcb) == orig_pcb2_sha
            and sha(iso_master_sch) == orig_sch2_sha
        )
        results.append({
            "test_id": "SEC-D02_QA_V320_02_FORMAL_MASTER_AND_SIBLING_WT_BLOCKED_ALL_CLIS",
            "defect_id": "V320-PATH-01",
            "tool_version": htc.ENGINE_VERSION,
            "input_sha256": orig_pcb2_sha,
            "command": cmd_a,
            "expected": "All 5 governed CLIs + sibling worktree reject rc=1 ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET with 0-byte drift",
            "actual": {
                "apply_master": [rc_a, rep_a.get("failure_code")],
                "apply_sibling_wt": [rc_sib, rep_sib.get("failure_code")],
                "place_master": [rc_pl, rep_pl.get("failure_code")],
                "edit_sch_master": [rc_sch, rep_sch.get("failure_code")],
                "route_region_master": [rc_rr, rep_rr.get("failure_code")],
                "sipi_router_master": [rc_sp, rep_sp.get("failure_code")],
                "master_pcb_unchanged": sha(iso_master_pcb) == orig_pcb2_sha,
                "sibling_pcb_unchanged": sha(sib_master_pcb) == orig_pcb2_sha,
            },
            "passed": ok_d02,
            "verdict": "PASS" if ok_d02 else "FAIL",
        })

        # ------------------------------------------------------------------
        # SEC-D03: Symlink file/dir, hardlink inode alias, and git-worktree EDA path blocked
        # ------------------------------------------------------------------
        rc_sf, rep_sf, _, _ = run_cli(V3_CLI, [
            "apply", "--target", str(alias_pcb), "--patch", str(atk_patch),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p),
            "--trusted-baseline", str(atk_tb_p), "--out", str(alias_pcb),
        ] + iso_flags)
        rc_sd, rep_sd, _, _ = run_cli(V3_CLI, [
            "apply", "--target", str(alias_eco / "kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"), "--patch", str(atk_patch),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p),
            "--trusted-baseline", str(atk_tb_p), "--out", str(alias_eco / "kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"),
        ] + iso_flags)
        rc_hl, rep_hl, _, cmd_hl = run_cli(V3_CLI, [
            "apply", "--target", str(hl_master_pcb), "--patch", str(atk_patch),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p),
            "--trusted-baseline", str(atk_tb_p), "--out", str(hl_master_pcb),
        ] + iso_flags)
        rc_wt, rep_wt, _, _ = run_cli(V3_CLI, [
            "apply", "--target", str(iso_own_eda_pcb), "--patch", str(atk_patch),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p),
            "--trusted-baseline", str(atk_tb_p), "--out", str(iso_own_eda_pcb),
        ] + iso_flags)
        ok_sb_out, err_sb_out, _ = htc.validate_isolated_sandbox_path(Path("/var/tmp/not_system_tmp_pcb.kicad_pcb"))

        ok_d03 = (
            rc_sf == 1 and rep_sf.get("failure_code") in ("ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET", "SYMLINK_WRITE_TARGET_PROHIBITED")
            and rc_sd == 1 and rep_sd.get("failure_code") in ("ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET", "SYMLINK_WRITE_TARGET_PROHIBITED")
            and rc_hl == 1 and rep_hl.get("failure_code") == "HARDLINK_WRITE_TARGET_PROHIBITED"
            and rc_wt == 1 and rep_wt.get("failure_code") == "ISOLATED_TEST_MODE_INSIDE_GIT_WORKTREE_FORBIDDEN"
            and (not ok_sb_out) and err_sb_out == "ISOLATED_TEST_MODE_OUTSIDE_TEMP_SANDBOX"
            and sha(iso_master_pcb) == orig_pcb2_sha
            and sha(iso_own_eda_pcb) == orig_pcb2_sha
        )
        results.append({
            "test_id": "SEC-D03_SYMLINK_HARDLINK_WORKTREE_AND_OUTSIDE_SANDBOX_BLOCKED",
            "defect_id": "V320-PATH-01",
            "tool_version": htc.ENGINE_VERSION,
            "command": cmd_hl,
            "expected": "Symlink file/dir, hardlink inode alias, git-worktree EDA file, and outside-tempdir path all rejected with 0-byte drift",
            "actual": {
                "symlink_file": [rc_sf, rep_sf.get("failure_code")],
                "symlink_dir": [rc_sd, rep_sd.get("failure_code")],
                "hardlink_inode": [rc_hl, rep_hl.get("failure_code")],
                "worktree_eda_path": [rc_wt, rep_wt.get("failure_code")],
                "outside_tempdir": err_sb_out,
                "master_pcb_unchanged": sha(iso_master_pcb) == orig_pcb2_sha,
            },
            "passed": ok_d03,
            "verdict": "PASS" if ok_d03 else "FAIL",
        })

        # ------------------------------------------------------------------
        # SEC-D04: Exact QA-V320-03 & ALL auxiliary outputs blocked from overwriting baselines
        # ------------------------------------------------------------------
        rc_fm_bl, rep_fm_bl, _, cmd_fm = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(iso_bl)])
        rc_fm_sib, rep_fm_sib, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(sib_bl)])
        rc_fm_sym, rep_fm_sym, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(alias_bl)])
        rc_fm_hl, rep_fm_hl, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(hl_bl)])
        rc_fm_in, rep_fm_in, _, _ = run_cli(V3_CLI, ["freeze-manifest", "--target", str(scratch_pcb2), "--out", str(scratch_pcb2)])

        rc_exp_bl, rep_exp_bl, _, _ = run_cli(V3_CLI, ["export", "--base", str(scratch_pcb2), "--after", str(scratch_pcb2), "--out", str(iso_bl)])
        rc_rep_bl, rep_rep_bl, _, _ = run_cli(V3_CLI, [
            "apply", "--target", str(scratch_pcb2), "--patch", str(atk_patch),
            "--target-manifest", str(signed_tm_p), "--auth-manifest", str(atk_auth_p),
            "--trusted-baseline", str(atk_tb_p), "--out", str(tdp / "scratch_ca/out_d04.kicad_pcb"),
            "--report", str(iso_bl),
        ] + iso_flags)

        # Replay ledger attempting to clobber BASELINE_LOCK.json AND an arbitrary existing non-ledger JSON in /tmp
        non_ledger = tdp / "scratch_ca/non_ledger_config.json"
        non_ledger.write_text('{"important_config": 123}\n', encoding="utf-8")
        non_ledger_sha = sha(non_ledger)
        # Mint valid manifests matching scratch_pcb2 so verification reaches replay-ledger check!
        b_s = pcbnew.LoadBoard(str(scratch_pcb2))
        dm_s = hp3.build_target_manifest(scratch_pcb2, b_s, None, snapshot_version="D04-LEDGER")
        stm_s = tdp / "scratch_ca/d04_tm.json"
        stm_sobj = auth_ca.write_signed_target_manifest(stm_s, dm_s)
        sp_s = tdp / "scratch_ca/d04_patch.json"
        sp_s.write_text(json.dumps({
            "schema": "halo_eda_patch_v3", "patch_name": "d04_ledger_probe",
            "base_pcb_sha256": dm_s["target_pcb_sha256"],
            "target_pcb_sha256": dm_s["target_pcb_sha256"],
            "target_manifest": dm_s,
            "summary": {"added_tracks": 0, "added_vias": 0, "added_zones": 0},
            "added_tracks": [], "added_vias": [], "added_zones": [],
        }), encoding="utf-8")
        sa_s, stb_s = auth_ca.write_signed_auth_and_baseline(
            tdp / "scratch_ca", "d04_lg", stm_s, stm_sobj, approval_id="MASTER-D04-LEDGER", allowed_operations=["apply_patch"]
        )
        rc_lg_bl, rep_lg_bl, _, _ = run_cli(V3_CLI, [
            "apply", "--target", str(scratch_pcb2), "--patch", str(sp_s),
            "--target-manifest", str(stm_s), "--auth-manifest", str(sa_s), "--trusted-baseline", str(stb_s),
            "--out", str(tdp / "scratch_ca/out_d04_lg1.kicad_pcb"),
            "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
            "--replay-ledger", str(iso_bl),
        ])
        rc_lg_nl, rep_lg_nl, _, _ = run_cli(V3_CLI, [
            "apply", "--target", str(scratch_pcb2), "--patch", str(sp_s),
            "--target-manifest", str(stm_s), "--auth-manifest", str(sa_s), "--trusted-baseline", str(stb_s),
            "--out", str(tdp / "scratch_ca/out_d04_lg2.kicad_pcb"),
            "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
            "--replay-ledger", str(non_ledger),
        ])

        # Sibling CLI auxiliary outputs
        rc_cm, rep_cm, _, _ = run_cli(EXEC_CLI, ["check-mech", str(scratch_pcb2), "--out", str(iso_bl)])
        rc_cd, rep_cd, _, _ = run_cli(EXEC_CLI, ["check-drc", "--before", str(scratch_pcb2), "--after", str(scratch_pcb2), "--out-dir", str(iso_repo / "contracts")])
        rc_mg, rep_mg, _, _ = run_cli(MECH_CLI, [str(scratch_pcb2), "--out", str(iso_bl)])
        rc_qb, rep_qb, _, _ = run_cli(QA_BRIDGE_CLI, ["--before", str(scratch_pcb2), "--after", str(scratch_pcb2), "--out-dir", str(iso_repo / "contracts")])
        rc_p1e, rep_p1e, _, _ = run_cli(PATCH_V1_CLI, ["export", "--before", str(scratch_pcb2), "--after", str(scratch_pcb2), "--out", str(iso_bl)])
        rc_sp_wd, rep_sp_wd, _, _ = run_cli(SIPI_CLI, [
            "--board-key", "PCB2", "--input", str(scratch_pcb2), "--output", str(tdp / "scratch_ca/out_sp_d04.kicad_pcb"),
            "--workdir", str(iso_repo / "contracts"),
            "--target-manifest", str(stm_s), "--auth-manifest", str(sa_s), "--trusted-baseline", str(stb_s),
        ] + iso_flags)

        contracts_files_after = sorted(p.name for p in (iso_repo / "contracts").iterdir())
        ok_d04 = (
            rc_fm_bl == 1 and rep_fm_bl.get("failure_code") == "AUX_OUTPUT_FORMAL_PROTECTED_PATH_FORBIDDEN"
            and rc_fm_sib == 1 and rep_fm_sib.get("failure_code") == "AUX_OUTPUT_FORMAL_PROTECTED_PATH_FORBIDDEN"
            and rc_fm_sym == 1 and rep_fm_sym.get("failure_code") == "SYMLINK_WRITE_TARGET_PROHIBITED"
            and rc_fm_hl == 1 and rep_fm_hl.get("failure_code") == "HARDLINK_WRITE_TARGET_PROHIBITED"
            and rc_fm_in == 1 and rep_fm_in.get("failure_code") == "AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN"
            and rc_exp_bl == 1 and rep_exp_bl.get("failure_code") == "AUX_OUTPUT_FORMAL_PROTECTED_PATH_FORBIDDEN"
            and rc_rep_bl == 1 and rep_rep_bl.get("failure_code") == "AUX_OUTPUT_FORMAL_PROTECTED_PATH_FORBIDDEN"
            and rc_lg_bl == 1 and rep_lg_bl.get("failure_code") == "AUX_OUTPUT_FORMAL_PROTECTED_PATH_FORBIDDEN"
            and rc_lg_nl == 1 and rep_lg_nl.get("failure_code") == "REPLAY_LEDGER_NON_LEDGER_FILE_OVERWRITE_FORBIDDEN"
            and rc_cm == 1 and rc_cd == 1 and rc_mg == 1 and rc_qb == 1 and rc_p1e == 1 and rc_sp_wd == 1
            and sha(iso_bl) == iso_bl_sha
            and sha(sib_bl) == sib_bl_sha
            and sha(non_ledger) == non_ledger_sha
            and sha(scratch_pcb2) == orig_pcb2_sha
            and contracts_files_after == ["BASELINE_LOCK.json"]
        )
        results.append({
            "test_id": "SEC-D04_QA_V320_03_ALL_AUX_OUTPUTS_BASELINE_OVERWRITE_BLOCKED",
            "defect_id": "V320-PATH-02",
            "tool_version": htc.ENGINE_VERSION,
            "input_sha256": iso_bl_sha,
            "command": cmd_fm,
            "expected": "freeze-manifest, export, --report, --replay-ledger, check-mech, check-drc, mechanical_guard, qa_bridge, patch_engine export, sipi_router --workdir ALL reject rc=1 with 0-byte drift",
            "actual": {
                "freeze_manifest_contracts": [rc_fm_bl, rep_fm_bl.get("failure_code")],
                "freeze_manifest_sibling": [rc_fm_sib, rep_fm_sib.get("failure_code")],
                "freeze_manifest_symlink": [rc_fm_sym, rep_fm_sym.get("failure_code")],
                "freeze_manifest_hardlink": [rc_fm_hl, rep_fm_hl.get("failure_code")],
                "freeze_manifest_input_pcb": [rc_fm_in, rep_fm_in.get("failure_code")],
                "export_contracts": [rc_exp_bl, rep_exp_bl.get("failure_code")],
                "apply_report_contracts": [rc_rep_bl, rep_rep_bl.get("failure_code")],
                "replay_ledger_contracts": [rc_lg_bl, rep_lg_bl.get("failure_code")],
                "replay_ledger_non_ledger": [rc_lg_nl, rep_lg_nl.get("failure_code")],
                "sibling_aux_rcs": {"check_mech": rc_cm, "check_drc": rc_cd, "mech_guard": rc_mg, "qa_bridge": rc_qb, "patch_v1_export": rc_p1e, "sipi_workdir": rc_sp_wd},
                "baseline_lock_unchanged": sha(iso_bl) == iso_bl_sha,
                "contracts_dir_clean": contracts_files_after == ["BASELINE_LOCK.json"],
            },
            "passed": ok_d04,
            "verdict": "PASS" if ok_d04 else "FAIL",
        })

        # ------------------------------------------------------------------
        # SEC-D05: V320-API-03 StageTransactionContext unforgeable/revocable + eda02_harness locked
        # ------------------------------------------------------------------
        direct_ctor_blocked = False
        try:
            htc.StageTransactionContext(tdp / "scratch_sandbox", "FORGED", "route_region")
        except PermissionError as e:
            direct_ctor_blocked = "DIRECT_STAGE_CONTEXT_INSTANTIATION_PROHIBITED" in str(e)

        forged_token_blocked = False
        try:
            with htc.open_verified_stage_context(
                tdp / "scratch_sandbox",
                {"approval_id": "MASTER-FAKE", "_internal_auth_proof_token": "forged_token_123"},
                "route_region",
            ):
                pass
        except PermissionError as e:
            forged_token_blocked = "INVALID_OR_FORGED_AUTH_PROOF_TOKEN" in str(e)

        # Obtain a REAL verified stage context, verify it works inside `with`, then confirm REVOCATION after exit!
        sa_st, stb_st = auth_ca.write_signed_auth_and_baseline(
            tdp / "scratch_ca", "d05_stg", stm_s, stm_sobj,
            approval_id="MASTER-D05-STAGE", allowed_operations=["route_region"],
        )
        tctx, _, _, _ = htc.load_pinned_trust_root(isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path, target_paths_to_guard=[scratch_pcb2])
        assert tctx is not None
        ok_va, _, va_info = htc.verify_signed_authorization_bundle(
            auth_manifest_path=sa_st, trusted_baseline_path=stb_st, target_manifest_path=stm_s,
            target_manifest_obj=stm_sobj, trust_root=tctx, required_operations={"route_region"},
            live_target_hashes={
                "pcb_sha256": dm_s["target_pcb_sha256"], "sch_sha256": dm_s["target_sch_sha256"],
                "pro_sha256": dm_s["target_pro_sha256"], "dru_sha256": dm_s["target_dru_sha256"],
                "netlist_sha256": dm_s["qa_canonical_netlist_sha256"],
                "fp_lib_table_sha256": dm_s["fp_lib_table_sha256"],
                "footprints_tree_sha256": dm_s["footprint_libs_digest"],
            },
            replay_ledger_path=tdp / "scratch_ca/d05_ledger.json",
        )
        assert ok_va and va_info is not None

        # Even with real auth_info, opening stage context on formal MASTER dir MUST fail!
        stage_on_formal_blocked = False
        try:
            with htc.open_verified_stage_context(iso_master_proj, va_info, "route_region"):
                pass
        except PermissionError as e:
            stage_on_formal_blocked = "ISOLATED_TEST_MODE_FORBIDDEN_ON_FORMAL_TARGET" in str(e)

        # Open real stage context in sandbox, verify active inside, then verify REVOKED outside!
        escaped_ctx = None
        active_inside_ok = False
        stg_dir = tdp / "scratch_sandbox/d05_stage"
        with htc.open_verified_stage_context(stg_dir, va_info, "route_region") as live_ctx:
            escaped_ctx = live_ctx
            htc.verify_active_stage_context(live_ctx, stg_dir / "cand.kicad_pcb")
            active_inside_ok = True

        revoked_after_exit_blocked = False
        try:
            r6l.execute_region_routing(stg_dir / "in.kicad_pcb", stg_dir / "out.kicad_pcb", (0, 0, 5, 5), stage_tx_ctx=escaped_ctx)
        except PermissionError as e:
            revoked_after_exit_blocked = "STAGE_CONTEXT_REVOKED_OR_UNREGISTERED" in str(e)

        # eda02_harness.force_refill_zones_kicad9 blocked on formal MASTER, sibling worktree, symlink, hardlink
        harness_blocked_all = True
        for bad_target in (iso_master_pcb, sib_master_pcb, alias_pcb, hl_master_pcb):
            try:
                h2.force_refill_zones_kicad9(bad_target)
                harness_blocked_all = False
            except PermissionError:
                pass
        harness_outdir_blocked = False
        try:
            h2.audit_candidate_board(scratch_pcb2, scratch_pcb2, iso_repo / "contracts", export_fab=False)
        except PermissionError:
            harness_outdir_blocked = True

        ok_d05 = (
            direct_ctor_blocked and forged_token_blocked and stage_on_formal_blocked
            and active_inside_ok and revoked_after_exit_blocked
            and harness_blocked_all and harness_outdir_blocked
            and sha(iso_master_pcb) == orig_pcb2_sha and sha(sib_master_pcb) == orig_pcb2_sha
        )
        results.append({
            "test_id": "SEC-D05_V320_API_03_STAGE_CTX_UNFORGEABLE_REVOCABLE_AND_HARNESS_LOCKED",
            "defect_id": "V320-API-03",
            "tool_version": htc.ENGINE_VERSION,
            "expected": "Direct ctor, forged token, formal stage dir, post-exit revoked ctx, and eda02_harness formal/symlink/hardlink/contracts writes ALL raise PermissionError with 0-byte drift",
            "actual": {
                "direct_ctor_blocked": direct_ctor_blocked,
                "forged_token_blocked": forged_token_blocked,
                "stage_on_formal_blocked": stage_on_formal_blocked,
                "active_inside_ok": active_inside_ok,
                "revoked_after_exit_blocked": revoked_after_exit_blocked,
                "harness_force_refill_4_probes_blocked": harness_blocked_all,
                "harness_contracts_outdir_blocked": harness_outdir_blocked,
                "master_pcb_unchanged": sha(iso_master_pcb) == orig_pcb2_sha,
            },
            "passed": ok_d05,
            "verdict": "PASS" if ok_d05 else "FAIL",
        })

        # ------------------------------------------------------------------
        # SEC-D06: Transaction & Recovery scope-escape, tampered backup, and dir-swap race defense
        # ------------------------------------------------------------------
        tx_dir = tdp / "scratch_sandbox/tx_d06"
        tx_dir.mkdir(parents=True)
        outside_file = tdp / "scratch_sandbox/outside_sentinel.txt"
        outside_file.write_text("DO_NOT_TOUCH_OUTSIDE\n", encoding="utf-8")
        outside_sha = sha(outside_file)
        ro_file = tx_dir / "ro_baseline.json"
        ro_file.write_text('{"ro":true}\n', encoding="utf-8")
        ro_sha = sha(ro_file)

        tx = htc.AtomicMultiFileTransaction(tx_dir, allowed_root=tx_dir, isolated_test_mode=True, readonly_baseline_paths=[ro_file])
        tx_scope_blocked = False
        try:
            tx.add_file_bytes(outside_file, b"PWNED")
        except PermissionError as e:
            tx_scope_blocked = "TX_DEST_OUTSIDE_AUTHORIZED_SCOPE" in str(e)

        tx_ro_blocked = False
        try:
            tx.add_file_bytes(ro_file, b"PWNED")
        except PermissionError as e:
            tx_ro_blocked = "TX_DEST_OVERWRITES_READONLY_BASELINE" in str(e)

        # Crafted recovery journal trying to overwrite outside_file & contracts/BASELINE_LOCK.json
        evil_bak = tx_dir / ".evil.bak"
        evil_bak.write_text("EVIL_PAYLOAD\n", encoding="utf-8")
        evil_j = tx_dir / ".halo_tx_journal_evil_escape.json"
        evil_j.write_text(json.dumps({
            "schema": "halo_multifile_tx_journal_v2", "tx_id": "evil_escape", "state": "COMMITTING",
            "files": [
                {"dest": str(outside_file), "pre_existed": True, "pre_sha256": sha(evil_bak), "new_sha256": "0" * 64, "stage_path": str(tx_dir / ".s"), "backup_path": str(evil_bak)},
                {"dest": str(iso_bl), "pre_existed": True, "pre_sha256": sha(evil_bak), "new_sha256": "0" * 64, "stage_path": str(tx_dir / ".s2"), "backup_path": str(evil_bak)},
            ],
        }), encoding="utf-8")

        # Tampered backup inside allowed_root whose SHA != pre_sha256
        in_scope_target = tx_dir / "in_scope.txt"
        in_scope_target.write_text("ORIGINAL_IN_SCOPE\n", encoding="utf-8")
        in_scope_sha = sha(in_scope_target)
        tampered_bak = tx_dir / ".tampered.bak"
        tampered_bak.write_text("TAMPERED_BACKUP\n", encoding="utf-8")
        tampered_j = tx_dir / ".halo_tx_journal_tampered_bak.json"
        tampered_j.write_text(json.dumps({
            "schema": "halo_multifile_tx_journal_v2", "tx_id": "tampered_bak", "state": "COMMITTING",
            "files": [
                {"dest": str(in_scope_target), "pre_existed": True, "pre_sha256": in_scope_sha, "new_sha256": "0" * 64, "stage_path": str(tx_dir / ".st"), "backup_path": str(tampered_bak)},
            ],
        }), encoding="utf-8")

        rec_res = htc.recover_incomplete_transactions(tx_dir, allowed_root=tx_dir, isolated_test_mode=True)
        rec_by_id = {r["tx_id"]: r for r in rec_res}
        escape_rej = "RECOVERY_SCOPE_ESCAPE_REJECTED" in str(rec_by_id.get("evil_escape", {}).get("recovery_rejected_code", ""))
        tamper_rej = rec_by_id.get("tampered_bak", {}).get("recovery_rejected_code") == "RECOVERY_BACKUP_SHA_MISMATCH"

        # Directory-replacement race simulation between add_file_bytes() and commit()
        race_parent = tdp / "scratch_sandbox/race_parent"
        race_sub = race_parent / "sub"
        race_sub.mkdir(parents=True)
        race_file = race_sub / "target.txt"
        race_file.write_text("RACE_ORIG\n", encoding="utf-8")
        tx_race = htc.AtomicMultiFileTransaction(race_parent, allowed_root=race_parent, isolated_test_mode=True)
        tx_race.add_file_bytes(race_file, b"RACE_NEW\n")
        # Swap `sub` directory by renaming original aside (keeps old inode allocated so new dir gets distinct inode!)
        race_sub.rename(race_parent / "sub_original_aside")
        race_sub.mkdir()
        (race_sub / "target.txt").write_text("RACE_ORIG\n", encoding="utf-8")
        race_rep = tx_race.commit()
        dir_swap_caught = (not race_rep.get("committed")) and ("DIRECTORY_REPLACED_RACE_DETECTED" in str(race_rep.get("error", "")))

        ok_d06 = (
            tx_scope_blocked and tx_ro_blocked and escape_rej and tamper_rej and dir_swap_caught
            and sha(outside_file) == outside_sha
            and sha(iso_bl) == iso_bl_sha
            and sha(ro_file) == ro_sha
            and sha(in_scope_target) == in_scope_sha
        )
        results.append({
            "test_id": "SEC-D06_TX_AND_RECOVERY_SCOPE_ESCAPE_TAMPER_AND_DIR_SWAP_BLOCKED",
            "defect_id": "V320-PATH-02",
            "tool_version": htc.ENGINE_VERSION,
            "expected": "TX scope escape, RO baseline overwrite, crafted recovery journal escape, tampered backup SHA, and parent dir-swap race ALL blocked with 0-byte drift",
            "actual": {
                "tx_scope_blocked": tx_scope_blocked,
                "tx_ro_baseline_blocked": tx_ro_blocked,
                "recovery_scope_escape_rejected": escape_rej,
                "recovery_tampered_backup_rejected": tamper_rej,
                "dir_swap_race_caught": dir_swap_caught,
                "all_sentinels_unchanged": (sha(outside_file) == outside_sha and sha(iso_bl) == iso_bl_sha and sha(ro_file) == ro_sha and sha(in_scope_target) == in_scope_sha),
            },
            "passed": ok_d06,
            "verdict": "PASS" if ok_d06 else "FAIL",
        })

        # ------------------------------------------------------------------
        # SEC-D07: V320-DEPLOY-01 software-verifiable production fail-closed & POSIX/DrvFs guard
        # ------------------------------------------------------------------
        tctx_prod, err_prod, rc_prod, _ = htc.load_pinned_trust_root(isolated_test_mode=False)
        tmp_fs = htc._detect_linux_mount_fstype(Path("/tmp")) if os.name == "posix" else None
        mnt_d_fs = htc._detect_linux_mount_fstype(Path("/mnt/d")) if os.name == "posix" and Path("/mnt/d").exists() else None
        ok_d07 = (
            tctx_prod is None and rc_prod == 3 and err_prod == "PRODUCTION_TRUST_ROOT_UNDEPLOYED"
            and (tmp_fs not in htc.UNSUPPORTED_TRUST_ROOT_FS_TYPES)
            and (mnt_d_fs is None or mnt_d_fs in htc.UNSUPPORTED_TRUST_ROOT_FS_TYPES)
        )
        results.append({
            "test_id": "SEC-D07_V320_DEPLOY_01_PROD_FAIL_CLOSED_AND_FS_BOUNDARY_GUARD",
            "defect_id": "V320-DEPLOY-01",
            "tool_version": htc.ENGINE_VERSION,
            "expected": "Production mode fails closed rc=3 PRODUCTION_TRUST_ROOT_UNDEPLOYED; Linux native /tmp vs WSL /mnt/d DrvFs correctly classified",
            "actual": {
                "prod_rc": rc_prod,
                "prod_code": err_prod,
                "production_trust_root_deployed": htc.PRODUCTION_TRUST_ROOT_PATH.exists(),
                "posix_tmp_fstype": tmp_fs,
                "wsl_mnt_d_fstype": mnt_d_fs,
            },
            "passed": ok_d07,
            "verdict": "PASS" if ok_d07 else "FAIL",
        })

    passed_count = sum(1 for r in results if r["passed"])
    all_pass = passed_count == len(results)
    report = {
        "suite": "EDA-03_IC01_R1_D_PathAuxApiAndBoundarySecuritySuite",
        "engine_version": htc.ENGINE_VERSION,
        "execution_mode": "ISOLATED_SYNTHETIC_COPY_AND_PRODUCTION_FAIL_CLOSED",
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
    (ev_dir / "V321_PATH_API_BOUNDARY_TESTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for r in results:
        print(f"[{r['verdict']}] {r['test_id']} (defect={r.get('defect_id', '-')})")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v321_path_api_boundary": f"{passed_count}/{len(results)}",
        "production_trust_root_status": report["production_trust_root_status"],
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
