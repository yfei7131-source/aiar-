#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1-I-06) — Candidate v3.2.5 Checkpoint Continuity Security Matrix
======================================================================================
Dedicated positive & negative verification for `R1H-EDA-CHECKPOINT-01` inside isolated synthetic
WSL2 KiCad 9.0.9 environments (ZERO writes to production paths or formal hardware):

  - SEC-I01 [BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9]:
      Exact Central `R1H-EDA-CHECKPOINT-01` counterexample (same `ledger_id`, same `seq=2`,
      different chain tip / 2nd consumed grant), same-tip metadata/file_sha conflict, and
      pre-forked checkpoint JSONL file rejection.
  - SEC-I02 [BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9]:
      Legitimate same-seq idempotent re-seal (pure no-op, 0 bytes appended), new-seq `seq=3`
      historical prefix discontinuity (rewritten entry #2 or entry #1) rejection, and legitimate
      monotonic E2E KiCad 9 append preserving all historical consumed identities.
  - SEC-I03 [BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9]:
      Configured missing checkpoint fail-closed (`REPLAY_CHECKPOINT_MISSING_BLOCKED` rc=3),
      truncated checkpoint (missing LF), corrupt/tampered checkpoint, and injected `os.fsync`
      `OSError(EIO)` persistence failure on BOTH checkpoint sealing and ledger writes (0 temp
      leftovers, 0-byte corruption, clean recovery once I/O restores).
  - SEC-I04 [BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9]:
      Multi-process concurrent checkpoint sealing (4 workers -> 0 duplicate lines), concurrent
      reader/sealer lock consistency, and WAL post-commit / mid-commit / tampered-rollback crash
      recovery tightly coupled with configured external checkpoint.
  - SEC-I05 [END_TO_END_CLI_API_KICAD9]:
      All 7 CLI mutation entrypoints uniformly reject pre-forked same-seq conflict, historical
      discontinuity, and missing configured checkpoint with 0-byte target write.
  - SEC-I06 [LOW_LEVEL_UNIT_PROBE]:
      Preservation of `v3.2.4` DEC-09 dual trust root, live `v3.2.5` executor digests, all 7
      strict templates, and verify-only runtime static audit (0 private-key primitives).
"""
from __future__ import annotations

import copy
import errno
import hashlib
import json
import multiprocessing
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
EDA03_ROOT = SCRIPT_DIR.parent
EDA_ROOT = EDA03_ROOT.parent
REPO_ROOT = EDA_ROOT.parent.parent
TOOLS_DIR = EDA03_ROOT / "tools"
sys.path.insert(0, str(TOOLS_DIR))
sys.path.insert(0, str(SCRIPT_DIR))

import pcbnew  # noqa: E402
import halo_trust_core as htc  # noqa: E402
import halo_patch_engine_v3 as hp3  # noqa: E402
import test_crypto_fixtures as tcf  # noqa: E402

V3_CLI = TOOLS_DIR / "halo_patch_engine_v3.py"
V2_CLI = EDA_ROOT / "EDA-02" / "scripts" / "apply_halo_v2_patch.py"
PE_CLI = EDA_ROOT / "tools" / "patch_engine.py"
EXEC_CLI = EDA_ROOT / "tools" / "halo_eda_exec.py"
SIPI_CLI = TOOLS_DIR / "halo_v3_sipi_router.py"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_cli(script: Path, args: List[str]) -> Tuple[int, Dict[str, Any], str, str]:
    cmd = [sys.executable, str(script)] + args
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cp = subprocess.run(cmd, capture_output=True, text=True, env=env)
    parsed: Dict[str, Any] = {}
    out = cp.stdout.strip()
    if out:
        try:
            parsed = json.loads(out)
        except Exception:
            idx = out.rfind("\n{")
            if idx != -1:
                try:
                    parsed = json.loads(out[idx + 1:])
                except Exception:
                    parsed = {"raw_stdout": out[-500:]}
            else:
                parsed = {"raw_stdout": out[-500:]}
    return cp.returncode, parsed, cp.stderr, " ".join(cmd)


def _expect_ledger_err(fn) -> Tuple[Optional[str], Optional[int]]:
    try:
        fn()
        return None, None
    except htc.ReplayLedgerError as exc:
        return exc.failure_code, exc.exit_code


def _unpack_r2_fixture(tmp_dir: Path) -> Path:
    r2_zip = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    if not r2_zip.exists():
        raise FileNotFoundError(f"Missing R2 synthetic fixture archive: {r2_zip}")
    dst = tmp_dir / "r2_iso"
    with zipfile.ZipFile(r2_zip, "r") as zf:
        zf.extractall(dst)
    return dst / "01_hardware_kicad"


def _make_valid_v3_patch(target_pcb: Path, hw_root: Path, out_patch: Path, tmp_dir: Path) -> None:
    b_add = pcbnew.LoadBoard(str(target_pcb))
    gnd_net = b_add.FindNet("GND")
    z = pcbnew.ZONE(b_add)
    z.SetNet(gnd_net)
    z.SetLayer(b_add.GetLayerID("In4.Cu"))
    z.SetZoneName("V325_TEST_GND")
    z.SetLocalClearance(pcbnew.FromMM(0.14))
    z.SetMinThickness(pcbnew.FromMM(0.10))
    z.SetAssignedPriority(1)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline()
    o.NewOutline()
    for px, py in [(0.35, 0.35), (29.65, 0.35), (29.65, 7.05), (0.35, 7.05)]:
        o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
    b_add.Add(z)
    after_tmp = tmp_dir / "after_v325_tmp.kicad_pcb"
    pcbnew.SaveBoard(str(after_tmp), b_add)
    hp3.export_patch_v3(
        target_pcb, after_tmp, out_patch, "V325_ADDITIVE_TEST",
        explicit_lib_root=hw_root, snapshot_version="R1I-ISO-TEST",
    )


def _worker_concurrent_seal(args: Tuple[str, str]) -> Tuple[bool, Any]:
    l_path, cp_path = args
    try:
        rec = htc.append_external_checkpoint_record(Path(l_path), Path(cp_path), isolated_test_mode=True)
        return True, (rec["checkpoint_seq"], rec["ledger_sequence_number"], rec["checkpoint_entry_sha256"])
    except htc.ReplayLedgerError as exc:
        return False, exc.failure_code
    except Exception as exc:
        return False, f"EXC:{type(exc).__name__}:{exc}"


def _worker_concurrent_read_and_seal(args: Tuple[str, str, str, str]) -> Tuple[bool, str]:
    mode, l_path, cp_path, aid = args
    try:
        if mode == "seal":
            htc.append_external_checkpoint_record(Path(l_path), Path(cp_path), isolated_test_mode=True)
            return True, "SEAL_OK"
        rl = htc.ReplayLedger(Path(l_path), isolated_test_mode=True, checkpoint_path=Path(cp_path))
        rep = rl.is_replayed(aid, "nonce_nonexistent_00001", "f" * 64)
        return bool(rep), "READ_REPLAYED" if rep else "READ_UNEXPECTED_FALSE"
    except htc.ReplayLedgerError as exc:
        return False, exc.failure_code


def _build_custom_v4_ledger(
    ledger_id: str,
    consumed_specs: List[Tuple[str, str, str, str]],
    target_sha: str,
    bootstrap_auth_sha: Optional[str] = None,
) -> bytes:
    rl_tmp = htc.ReplayLedger(Path("/tmp/unused_builder.json"), isolated_test_mode=True)
    entries = []
    prev_sha = "GENESIS"
    for idx, (aid, nonce, auth_sha, txid) in enumerate(consumed_specs, 1):
        ent = rl_tmp._make_v4_consumed_entry(
            seq=idx,
            prev_entry_sha256=prev_sha,
            approval_id=aid,
            nonce=nonce,
            auth_sha256=auth_sha,
            operation_type="apply_patch",
            target_sha256=target_sha,
            transaction_id=txid,
            approval_namespace="TEST-CAP",
            target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL",
            admission_stage="STAGE_1_ISOLATED_TEST",
            target_manifest_sha256="a" * 64,
            trusted_baseline_sha256="b" * 64,
            platform_capability_admission_sha256=None,
            formal_target_clearance_sha256=None,
            consumed_utc=f"2026-12-07T06:00:0{idx}Z",
        )
        entries.append(ent)
        prev_sha = ent["entry_sha256"]
    doc = rl_tmp._build_v4_doc(
        ledger_id=ledger_id,
        environment="ISOLATED_TEST_ONLY",
        consumed=entries,
        pending_commits=[],
        bootstrap_authorization_sha256=bootstrap_auth_sha,
    )
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main() -> int:
    t0 = time.time()
    results: List[Dict[str, Any]] = []
    live_digests = htc.compute_runtime_executor_digests()

    with tempfile.TemporaryDirectory(prefix="eda03_v325_cp_") as td:
        tdp = Path(td)
        hw_root = _unpack_r2_fixture(tdp / "scratch_r2")
        kproj = hw_root / "kicad_project"
        target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        target_sch = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch"
        target_pro = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pro"
        target_dru = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_dru"
        orig_pcb_sha = sha(target_pcb)
        orig_sch_sha = sha(target_sch)
        orig_pro_sha = sha(target_pro)
        orig_dru_sha = sha(target_dru)

        ca_dir = tdp / "ca"
        ca_dir.mkdir(parents=True)
        auth_ca = tcf.IsolatedTestAuthority(ca_dir)
        iso_master_ctx, m_err, _, _ = htc.load_pinned_trust_root(
            isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path
        )
        assert iso_master_ctx is not None, f"master root err: {m_err}"
        iso_qa_ctx, q_err, _, _ = htc.load_pinned_qa_trust_root(
            isolated_test_mode=True, isolated_test_qa_trust_root=auth_ca.qa_trust_root_path, master_trust_root=iso_master_ctx
        )
        assert iso_qa_ctx is not None, f"qa root err: {q_err}"

        draft_tm_p = ca_dir / "draft_tm.json"
        rc_fm, _, _, _ = run_cli(
            V3_CLI,
            ["freeze-manifest", "--target", str(target_pcb), "--out", str(draft_tm_p),
             "--snapshot-version", "R1I-ISO-TEST", "--target-class", "CONTROLLED_TEST_SNAPSHOT_NON_FORMAL"],
        )
        assert rc_fm == 0
        draft_tm_obj = json.loads(draft_tm_p.read_text(encoding="utf-8"))
        signed_tm_p = ca_dir / "signed_tm.json"
        signed_tm_obj = auth_ca.write_signed_target_manifest(signed_tm_p, draft_tm_obj)
        valid_patch = ca_dir / "valid_v325_patch.json"
        _make_valid_v3_patch(target_pcb, hw_root, valid_patch, tdp)

        # ==================================================================
        # SEC-I01: Exact Central Counterexample (Same ledger_id, Same seq=2, Alt Chain) + Pre-Forked JSONL
        # ==================================================================
        i01_led_dir = tdp / "i01_ledger_domain"
        i01_cp_dir = tdp / "i01_cp_domain"
        i01_led_dir.mkdir(parents=True)
        i01_cp_dir.mkdir(parents=True)
        i01_ledger = i01_led_dir / "replay_ledger.json"
        i01_cp = i01_cp_dir / "ledger_checkpoint.jsonl"

        b_i01_auth = ca_dir / "boot_i01.json"
        auth_ca.write_signed_ledger_bootstrap_auth(b_i01_auth, ledger_path=i01_ledger, ledger_id="iso_r1i_ce01")
        boot_i01 = htc.bootstrap_replay_ledger_authorized(i01_ledger, b_i01_auth, iso_master_ctx, checkpoint_path=i01_cp)
        boot_auth_sha = boot_i01["bootstrap_authorization_sha256"]

        # Seal seq=0, advance to seq=1 & seal, advance to seq=2 (Grant #1 + Grant #2A) & seal!
        htc.append_external_checkpoint_record(i01_ledger, i01_cp, isolated_test_mode=True)
        rl_i01 = htc.ReplayLedger(i01_ledger, isolated_test_mode=True, checkpoint_path=i01_cp)
        rl_i01.record_consumed("TEST-CAP-CE-01", "nonce_ce01_00000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_ce1")
        rec_seq1 = htc.append_external_checkpoint_record(i01_ledger, i01_cp, isolated_test_mode=True)
        rl_i01.record_consumed("TEST-CAP-CE-02A", "nonce_ce02a_0000001", "2" * 64, "apply_patch", orig_pcb_sha, "tx_ce2a")
        rec_seq2a = htc.append_external_checkpoint_record(i01_ledger, i01_cp, isolated_test_mode=True)
        orig_seq2a_ledger_bytes = i01_ledger.read_bytes()
        orig_cp_sha_seq2 = sha(i01_cp)
        orig_cp_lines_seq2 = len(i01_cp.read_text(encoding="utf-8").splitlines())

        # Construct EXACT Central counterexample: same ledger_id="iso_r1i_ce01", same seq=2, DIFFERENT 2nd entry (tip T2_B != T2_A)
        alt_seq2b_bytes = _build_custom_v4_ledger(
            "iso_r1i_ce01",
            [
                ("TEST-CAP-CE-01", "nonce_ce01_00000001", "1" * 64, "tx_ce1"),
                ("TEST-CAP-CE-02B-ALT", "nonce_ce02b_0000001", "3" * 64, "tx_ce2b"),
            ],
            orig_pcb_sha,
            bootstrap_auth_sha=boot_auth_sha,
        )
        i01_alt_ledger = i01_led_dir / "alt_seq2b_ledger.json"
        i01_alt_ledger.write_bytes(alt_seq2b_bytes)
        ce_same_seq_alt_chain = list(_expect_ledger_err(
            lambda: htc.append_external_checkpoint_record(i01_alt_ledger, i01_cp, isolated_test_mode=True)
        ))
        cp_unchanged_after_ce = (sha(i01_cp) == orig_cp_sha_seq2 and len(i01_cp.read_text(encoding="utf-8").splitlines()) == orig_cp_lines_seq2)

        # Also test same seq=2 + SAME chain tip + altered file formatting/bytes (different ledger_file_sha256)
        i01_meta_diff = i01_led_dir / "meta_diff_seq2a.json"
        i01_meta_diff.write_bytes(orig_seq2a_ledger_bytes + b"\n")
        same_tip_file_sha_conflict = list(_expect_ledger_err(
            lambda: htc.append_external_checkpoint_record(i01_meta_diff, i01_cp, isolated_test_mode=True)
        ))

        # Verify original Grant #2A is STILL is_replayed == True on original ledger, alt chain is rejected
        # as REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED, and same-tip/altered-file-bytes as REPLAY_LEDGER_CHECKPOINT_HASH_MISMATCH!
        orig_grant2a_still_replayed = rl_i01.is_replayed("TEST-CAP-CE-02A", "nonce_other_000001", "9" * 64)
        alt_ledger_verify_err = list(_expect_ledger_err(
            lambda: htc.ReplayLedger(i01_alt_ledger, isolated_test_mode=True, checkpoint_path=i01_cp).is_replayed(
                "TEST-CAP-CE-02A", "nonce_other_000001", "9" * 64
            )
        ))
        meta_diff_verify_err = list(_expect_ledger_err(
            lambda: htc.ReplayLedger(i01_meta_diff, isolated_test_mode=True, checkpoint_path=i01_cp).validate_and_load()
        ))

        # Construct a pre-forked checkpoint JSONL mimicking buggy v3.2.4 output (two seq=2 lines with T2_A & T2_B)
        alt_state = htc.ReplayLedger(i01_alt_ledger, isolated_test_mode=True).validate_and_load()
        assert alt_state is not None
        forked_rec = {
            "schema": "halo_replay_checkpoint_v1",
            "checkpoint_seq": rec_seq2a["checkpoint_seq"] + 1,
            "ledger_id": "iso_r1i_ce01",
            "ledger_sequence_number": 2,
            "ledger_chain_tip_sha256": alt_state["chain_tip_sha256"],
            "ledger_file_sha256": alt_state["ledger_file_sha256"],
            "consumed_count": 2,
            "prev_checkpoint_sha256": rec_seq2a["checkpoint_entry_sha256"],
            "recorded_utc": "2026-12-07T06:01:00Z",
        }
        forked_rec["checkpoint_entry_sha256"] = htc._compute_checkpoint_entry_sha256(forked_rec)
        preforked_cp = i01_cp_dir / "preforked_v324_style.jsonl"
        preforked_cp.write_bytes(
            i01_cp.read_bytes() + (json.dumps(forked_rec, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        )
        preforked_cp_sha = sha(preforked_cp)
        preforked_load_err = list(_expect_ledger_err(lambda: htc.load_and_verify_external_checkpoint(preforked_cp)))

        a_i01, tb_i01 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "i01_cli", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-I01-CLI", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_i01", preserve_raw_approval_id=True,
        )
        out_i01 = tdp / "out_i01" / "never.kicad_pcb"
        rc_i01_cli, rep_i01_cli, _, cmd_i01 = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i01), "--trusted-baseline", str(tb_i01),
             "--out", str(out_i01), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(i01_alt_ledger), "--replay-checkpoint", str(preforked_cp)],
        )

        ok_i01 = (
            ce_same_seq_alt_chain == ["REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT", 1]
            and cp_unchanged_after_ce
            and same_tip_file_sha_conflict == ["REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT", 1]
            and orig_grant2a_still_replayed is True
            and alt_ledger_verify_err == ["REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED", 1]
            and meta_diff_verify_err == ["REPLAY_LEDGER_CHECKPOINT_HASH_MISMATCH", 1]
            and preforked_load_err == ["REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT", 1]
            and [rc_i01_cli, rep_i01_cli.get("failure_code")] == [1, "REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT"]
            and sha(preforked_cp) == preforked_cp_sha
            and not out_i01.exists()
            and sha(target_pcb) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-I01_CENTRAL_COUNTEREXAMPLE_SAME_SEQ_ALT_CHAIN_AND_PREFORKED_FILE",
            "defect_id": "R1H-EDA-CHECKPOINT-01",
            "probe_scope": "BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9",
            "command": cmd_i01,
            "before_sha256": {"target_pcb": orig_pcb_sha, "checkpoint": orig_cp_sha_seq2},
            "after_sha256": {"target_pcb": sha(target_pcb), "checkpoint": sha(i01_cp)},
            "actual": {
                "central_ce_same_seq_alt_chain": ce_same_seq_alt_chain,
                "checkpoint_bytes_unchanged": cp_unchanged_after_ce,
                "same_tip_file_sha_conflict": same_tip_file_sha_conflict,
                "orig_grant2a_still_replayed": orig_grant2a_still_replayed,
                "alt_ledger_verify_err": alt_ledger_verify_err,
                "meta_diff_verify_err": meta_diff_verify_err,
                "preforked_jsonl_load_err": preforked_load_err,
                "e2e_cli_preforked_reject": [rc_i01_cli, rep_i01_cli.get("failure_code")],
            },
            "passed": ok_i01,
            "verdict": "PASS" if ok_i01 else "FAIL",
        })

        # ==================================================================
        # SEC-I02: Legitimate Idempotent Re-Seal + New-Seq Discontinuity Rejection + Valid Monotonic Append
        # ==================================================================
        # 2a. Legitimate same-seq idempotent re-seal -> pure no-op, 0 bytes appended, identical return record
        rec_idem = htc.append_external_checkpoint_record(i01_ledger, i01_cp, isolated_test_mode=True)
        idem_ok = (rec_idem == rec_seq2a and sha(i01_cp) == orig_cp_sha_seq2 and len(i01_cp.read_text(encoding="utf-8").splitlines()) == orig_cp_lines_seq2)

        # 2b. New seq=3 > 2 with REWRITTEN entry #2 (entry #1 intact, entry #2 replaced, entry #3 appended)
        disc_e2_ledger = i01_led_dir / "disc_seq3_rewrite_e2.json"
        disc_e2_ledger.write_bytes(_build_custom_v4_ledger(
            "iso_r1i_ce01",
            [
                ("TEST-CAP-CE-01", "nonce_ce01_00000001", "1" * 64, "tx_ce1"),
                ("TEST-CAP-CE-02-FORGED", "nonce_ce02f_0000001", "4" * 64, "tx_ce2f"),
                ("TEST-CAP-CE-03", "nonce_ce03_00000001", "5" * 64, "tx_ce3"),
            ],
            orig_pcb_sha,
            bootstrap_auth_sha=boot_auth_sha,
        ))
        disc_e2_seal_err = list(_expect_ledger_err(
            lambda: htc.append_external_checkpoint_record(disc_e2_ledger, i01_cp, isolated_test_mode=True)
        ))
        disc_e2_load_err = list(_expect_ledger_err(
            lambda: htc.ReplayLedger(disc_e2_ledger, isolated_test_mode=True, checkpoint_path=i01_cp).validate_and_load()
        ))

        # 2c. New seq=3 > 2 with REWRITTEN entry #1 (both sealed prefixes #1 and #2 broken)
        disc_e1_ledger = i01_led_dir / "disc_seq3_rewrite_e1.json"
        disc_e1_ledger.write_bytes(_build_custom_v4_ledger(
            "iso_r1i_ce01",
            [
                ("TEST-CAP-CE-01-FORGED", "nonce_ce01f_0000001", "6" * 64, "tx_ce1f"),
                ("TEST-CAP-CE-02A", "nonce_ce02a_0000001", "2" * 64, "tx_ce2a"),
                ("TEST-CAP-CE-03", "nonce_ce03_00000001", "5" * 64, "tx_ce3"),
            ],
            orig_pcb_sha,
            bootstrap_auth_sha=boot_auth_sha,
        ))
        disc_e1_seal_err = list(_expect_ledger_err(
            lambda: htc.append_external_checkpoint_record(disc_e1_ledger, i01_cp, isolated_test_mode=True)
        ))
        cp_unchanged_after_disc = (sha(i01_cp) == orig_cp_sha_seq2)

        # 2d. Valid monotonic E2E KiCad 9 CLI apply advancing seq=2 -> seq=3, then valid checkpoint append!
        a_i02_3, tb_i02_3 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "i02_seq3", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-I02-SEQ3", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_i02", preserve_raw_approval_id=True,
        )
        out_i02_3 = tdp / "out_i02" / "seq3_ok.kicad_pcb"
        rc_i02_apply, rep_i02_apply, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i02_3), "--trusted-baseline", str(tb_i02_3),
             "--out", str(out_i02_3), "--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(i01_ledger), "--replay-checkpoint", str(i01_cp)],
        )
        rec_seq3 = htc.append_external_checkpoint_record(i01_ledger, i01_cp, isolated_test_mode=True)
        rl_i02_post = htc.ReplayLedger(i01_ledger, isolated_test_mode=True, checkpoint_path=i01_cp)
        all_3_replayed = all([
            rl_i02_post.is_replayed("TEST-CAP-CE-01", "x" * 20, "f" * 64),
            rl_i02_post.is_replayed("TEST-CAP-CE-02A", "x" * 20, "f" * 64),
            rl_i02_post.is_replayed("TEST-CAP-I02-SEQ3", "x" * 20, "f" * 64),
        ])
        # Replay of grant #3 via E2E CLI must be rejected with AUTH_REPLAY_DETECTED!
        rc_i02_rep, rep_i02_rep, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i02_3), "--trusted-baseline", str(tb_i02_3),
             "--out", str(tdp / "out_i02" / "replay_never.kicad_pcb"), "--isolated-test-mode",
             "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(i01_ledger), "--replay-checkpoint", str(i01_cp)],
        )

        ok_i02 = (
            idem_ok
            and disc_e2_seal_err == ["REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED", 1]
            and disc_e2_load_err == ["REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED", 1]
            and disc_e1_seal_err == ["REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED", 1]
            and cp_unchanged_after_disc
            and [rc_i02_apply, rep_i02_apply.get("status")] == [0, "PASS"]
            and rec_seq3["schema_version"] == "1.1.0"
            and rec_seq3["checkpoint_seq"] == rec_seq2a["checkpoint_seq"] + 1
            and rec_seq3["ledger_sequence_number"] == 3
            and rec_seq3["prev_sealed_ledger_sequence_number"] == 2
            and rec_seq3["prev_sealed_ledger_chain_tip_sha256"] == rec_seq2a["ledger_chain_tip_sha256"]
            and all_3_replayed is True
            and [rc_i02_rep, rep_i02_rep.get("failure_code")] == [1, "AUTH_REPLAY_DETECTED"]
            and sha(target_pcb) == orig_pcb_sha
        )
        results.append({
            "test_id": "SEC-I02_NEW_SEQ_HISTORY_DISCONTINUITY_VS_VALID_IDEMPOTENT_AND_MONOTONIC_APPEND",
            "defect_id": "R1H-EDA-CHECKPOINT-01",
            "probe_scope": "BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9",
            "actual": {
                "idempotent_noop_ok": idem_ok,
                "disc_rewrite_e2_seal": disc_e2_seal_err,
                "disc_rewrite_e2_load": disc_e2_load_err,
                "disc_rewrite_e1_seal": disc_e1_seal_err,
                "cp_unchanged_after_disc": cp_unchanged_after_disc,
                "e2e_monotonic_seq3_apply": [rc_i02_apply, rep_i02_apply.get("status")],
                "seq3_prev_sealed_link": [rec_seq3["prev_sealed_ledger_sequence_number"], rec_seq3["prev_sealed_ledger_chain_tip_sha256"] == rec_seq2a["ledger_chain_tip_sha256"]],
                "all_3_historical_grants_replayed": all_3_replayed,
                "e2e_replay_after_seq3_seal": [rc_i02_rep, rep_i02_rep.get("failure_code")],
            },
            "passed": ok_i02,
            "verdict": "PASS" if ok_i02 else "FAIL",
        })

        # ==================================================================
        # SEC-I03: Missing / Truncated / Corrupt Checkpoint & Injected os.fsync Failure
        # ==================================================================
        i03_cp_dir = tdp / "i03_cp_faults"
        i03_cp_dir.mkdir(parents=True)
        missing_cp = i03_cp_dir / "absent_checkpoint.jsonl"

        miss_unit_existing = list(_expect_ledger_err(
            lambda: htc.ReplayLedger(i01_ledger, isolated_test_mode=True, checkpoint_path=missing_cp).validate_and_load()
        ))
        miss_unit_absent_ledger = list(_expect_ledger_err(
            lambda: htc.ReplayLedger(i01_led_dir / "also_absent.json", isolated_test_mode=True, checkpoint_path=missing_cp).is_replayed("TEST-CAP-X", "n" * 20, "a" * 64)
        ))
        a_i03, tb_i03 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "i03_miss", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-I03-MISS", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_i03", preserve_raw_approval_id=True,
        )
        rc_i03_miss, rep_i03_miss, _, _ = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(valid_patch),
             "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i03), "--trusted-baseline", str(tb_i03),
             "--out", str(tdp / "out_i03" / "never.kicad_pcb"), "--isolated-test-mode",
             "--isolated-test-trust-root", str(auth_ca.trust_root_path),
             "--replay-ledger", str(i01_ledger), "--replay-checkpoint", str(missing_cp)],
        )

        # Truncated (no trailing LF) & corrupt JSON & bad consumed_count
        trunc_cp = i03_cp_dir / "truncated_no_lf.jsonl"
        trunc_cp.write_bytes(i01_cp.read_bytes().rstrip(b"\n"))
        trunc_pre_sha = sha(trunc_cp)
        trunc_err = list(_expect_ledger_err(lambda: htc.load_and_verify_external_checkpoint(trunc_cp)))

        corrupt_cp = i03_cp_dir / "corrupt.jsonl"
        corrupt_cp.write_bytes(b"{not-valid-json\n")
        corrupt_pre_sha = sha(corrupt_cp)
        corrupt_err = list(_expect_ledger_err(lambda: htc.load_and_verify_external_checkpoint(corrupt_cp)))

        bad_ccnt_cp = i03_cp_dir / "bad_consumed_count.jsonl"
        bad_rec = copy.deepcopy(rec_seq1)
        bad_rec["checkpoint_seq"] = 0
        bad_rec["prev_checkpoint_sha256"] = "GENESIS"
        bad_rec["prev_sealed_ledger_sequence_number"] = None
        bad_rec["prev_sealed_ledger_chain_tip_sha256"] = "GENESIS"
        bad_rec["consumed_count"] = 999
        bad_rec["checkpoint_entry_sha256"] = htc._compute_checkpoint_entry_sha256(bad_rec)
        bad_ccnt_cp.write_bytes((json.dumps(bad_rec, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8"))
        bad_ccnt_err = list(_expect_ledger_err(lambda: htc.load_and_verify_external_checkpoint(bad_ccnt_cp)))

        # Injected os.fsync failure during checkpoint append (advance ledger seq 3 -> 4 first, then fail fsync!)
        i03_led_dir = tdp / "i03_fsync_ledger_domain"
        i03_fs_cp_dir = tdp / "i03_fsync_cp_domain"
        i03_led_dir.mkdir(parents=True)
        i03_fs_cp_dir.mkdir(parents=True)
        fs_ledger = i03_led_dir / "fs_ledger.json"
        fs_cp = i03_fs_cp_dir / "fs_cp.jsonl"
        rl_fs = htc.ReplayLedger(fs_ledger, isolated_test_mode=True)
        rl_fs.record_consumed("TEST-CAP-FS-01", "nonce_fs_00000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_fs1")
        htc.append_external_checkpoint_record(fs_ledger, fs_cp, isolated_test_mode=True)
        fs_cp_pre_sha = sha(fs_cp)

        rl_fs.record_consumed("TEST-CAP-FS-02", "nonce_fs_00000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_fs2")
        fs_ledger_pre_sha = sha(fs_ledger)

        real_fsync = os.fsync
        def _fail_fsync(_fd: int) -> None:
            raise OSError(errno.EIO, "simulated_fsync_EIO_fault")

        os.fsync = _fail_fsync  # type: ignore[assignment]
        try:
            cp_fsync_err = list(_expect_ledger_err(
                lambda: htc.append_external_checkpoint_record(fs_ledger, fs_cp, isolated_test_mode=True)
            ))
            led_fsync_err = list(_expect_ledger_err(
                lambda: rl_fs.record_consumed("TEST-CAP-FS-03", "nonce_fs_00000003", "3" * 64, "apply_patch", orig_pcb_sha, "tx_fs3")
            ))
        finally:
            os.fsync = real_fsync  # type: ignore[assignment]

        cp_leftovers = [p.name for p in i03_fs_cp_dir.iterdir() if ".halo_aux_" in p.name]
        led_leftovers = [p.name for p in i03_led_dir.iterdir() if ".halo_aux_" in p.name]
        cp_intact_after_fsync_fail = (sha(fs_cp) == fs_cp_pre_sha)
        led_intact_after_fsync_fail = (sha(fs_ledger) == fs_ledger_pre_sha)
        # Once I/O recovers, sealing seq=2 succeeds cleanly!
        rec_fs_recovered = htc.append_external_checkpoint_record(fs_ledger, fs_cp, isolated_test_mode=True)

        ok_i03 = (
            miss_unit_existing == ["REPLAY_CHECKPOINT_MISSING_BLOCKED", 3]
            and miss_unit_absent_ledger == ["REPLAY_CHECKPOINT_MISSING_BLOCKED", 3]
            and [rc_i03_miss, rep_i03_miss.get("failure_code")] == [3, "REPLAY_CHECKPOINT_MISSING_BLOCKED"]
            and trunc_err == ["REPLAY_CHECKPOINT_TRUNCATED_OR_PARTIAL_WRITE", 1]
            and sha(trunc_cp) == trunc_pre_sha
            and corrupt_err == ["REPLAY_CHECKPOINT_CORRUPT_JSON", 1]
            and sha(corrupt_cp) == corrupt_pre_sha
            and bad_ccnt_err == ["REPLAY_CHECKPOINT_CONSUMED_COUNT_MISMATCH", 1]
            and cp_fsync_err == ["REPLAY_CHECKPOINT_PERSISTENCE_FAILED", 1]
            and led_fsync_err == ["REPLAY_LEDGER_PERSISTENCE_FAILED", 1]
            and len(cp_leftovers) == 0
            and len(led_leftovers) == 0
            and cp_intact_after_fsync_fail
            and led_intact_after_fsync_fail
            and rec_fs_recovered["ledger_sequence_number"] == 2
            and not (tdp / "out_i03").exists()
        )
        results.append({
            "test_id": "SEC-I03_MISSING_TRUNCATED_CORRUPT_CHECKPOINT_AND_FSYNC_FAILURE_INJECTION",
            "defect_id": "R1H-EDA-CHECKPOINT-01",
            "probe_scope": "BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9",
            "actual": {
                "missing_cp_unit_existing_ledger": miss_unit_existing,
                "missing_cp_unit_absent_ledger": miss_unit_absent_ledger,
                "missing_cp_e2e_cli": [rc_i03_miss, rep_i03_miss.get("failure_code")],
                "truncated_no_lf": trunc_err,
                "corrupt_json": corrupt_err,
                "bad_consumed_count": bad_ccnt_err,
                "injected_fsync_checkpoint_err": cp_fsync_err,
                "injected_fsync_ledger_err": led_fsync_err,
                "temp_leftovers": {"cp": cp_leftovers, "ledger": led_leftovers},
                "intact_after_fsync_fail": {"cp": cp_intact_after_fsync_fail, "ledger": led_intact_after_fsync_fail},
                "post_io_recovery_sealed_seq": rec_fs_recovered["ledger_sequence_number"],
            },
            "passed": ok_i03,
            "verdict": "PASS" if ok_i03 else "FAIL",
        })

        # ==================================================================
        # SEC-I04: Concurrent Checkpoint Sealing, Lock Consistency & Checkpoint-Coupled Crash Recovery
        # ==================================================================
        i04_led_dir = tdp / "i04_conc_ledger"
        i04_cp_dir = tdp / "i04_conc_cp"
        i04_led_dir.mkdir(parents=True)
        i04_cp_dir.mkdir(parents=True)
        i04_ledger = i04_led_dir / "conc_ledger.json"
        i04_cp = i04_cp_dir / "conc_cp.jsonl"

        rl_c04 = htc.ReplayLedger(i04_ledger, isolated_test_mode=True)
        rl_c04.record_consumed("TEST-CAP-C04-01", "nonce_c04_0000001", "1" * 64, "apply_patch", orig_pcb_sha, "tx_c04_1")
        htc.append_external_checkpoint_record(i04_ledger, i04_cp, isolated_test_mode=True)
        rl_c04.record_consumed("TEST-CAP-C04-02", "nonce_c04_0000002", "2" * 64, "apply_patch", orig_pcb_sha, "tx_c04_2")

        # 4a. 4 forked processes concurrently call append_external_checkpoint_record() on seq=2 -> 0 duplicates, 100% consistent!
        ctx_mp = multiprocessing.get_context("fork")
        with ctx_mp.Pool(4) as pool:
            seal_race = pool.map(_worker_concurrent_seal, [(str(i04_ledger), str(i04_cp))] * 4)
        cp_recs_after_race, cp_latest_race, _ = htc._load_and_verify_external_checkpoint_full(i04_cp)
        all_seal_ok = all(ok_w for ok_w, _ in seal_race)
        all_seal_same_tuple = len({val for _, val in seal_race}) == 1
        exact_2_lines = (len(cp_recs_after_race) == 2 and cp_latest_race["ledger_sequence_number"] == 2)

        # 4b. Concurrent readers + sealers under dual lock -> 0 deadlocks, 0 inconsistent reads
        with ctx_mp.Pool(4) as pool:
            mixed_race = pool.map(
                _worker_concurrent_read_and_seal,
                [
                    ("seal", str(i04_ledger), str(i04_cp), "TEST-CAP-C04-01"),
                    ("read", str(i04_ledger), str(i04_cp), "TEST-CAP-C04-01"),
                    ("read", str(i04_ledger), str(i04_cp), "TEST-CAP-C04-02"),
                    ("seal", str(i04_ledger), str(i04_cp), "TEST-CAP-C04-02"),
                ],
            )
        mixed_race_ok = all(ok_w for ok_w, _ in mixed_race)

        # 4c. Real E2E KiCad 9 post-commit crash coupled with configured checkpoint_path
        a_i04_cr, tb_i04_cr = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "i04_postcr", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-I04-POSTCR", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_i04", preserve_raw_approval_id=True,
        )
        out_i04_cr = tdp / "out_i04" / "postcr.kicad_pcb"
        rep_i04_cr = hp3.apply_patch_v3(
            target_pcb, valid_patch, out_i04_cr,
            explicit_lib_root=hw_root,
            target_manifest_path=signed_tm_p, auth_manifest_path=a_i04_cr, trusted_baseline_path=tb_i04_cr,
            replay_ledger_path=i04_ledger, replay_checkpoint_path=i04_cp,
            isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path,
            ledger_fail_before_finalize=True,
        )
        # Sealing while pending_commits is unresolved MUST fail closed!
        seal_while_pending_err = list(_expect_ledger_err(
            lambda: htc.append_external_checkpoint_record(i04_ledger, i04_cp, isolated_test_mode=True)
        ))
        rl_i04_rec = htc.ReplayLedger(i04_ledger, isolated_test_mode=True, checkpoint_path=i04_cp)
        rec_i04_post = htc.recover_replay_ledger_crash_state(rl_i04_rec, allowed_root=tdp / "out_i04")
        # Next write before sealing promoted seq=3 MUST block with REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED!
        a_i04_next, tb_i04_next = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "i04_next", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-I04-NEXT", allowed_operations=["apply_patch"],
            allowed_output_root=tdp / "out_i04", preserve_raw_approval_id=True,
        )
        rep_i04_unsealed = hp3.apply_patch_v3(
            target_pcb, valid_patch, tdp / "out_i04" / "unsealed_never.kicad_pcb",
            explicit_lib_root=hw_root,
            target_manifest_path=signed_tm_p, auth_manifest_path=a_i04_next, trusted_baseline_path=tb_i04_next,
            replay_ledger_path=i04_ledger, replay_checkpoint_path=i04_cp,
            isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path,
        )
        # Now seal seq=3 cleanly & confirm replaying post-commit crashed grant fails with AUTH_REPLAY_DETECTED!
        rec_i04_seq3 = htc.append_external_checkpoint_record(i04_ledger, i04_cp, isolated_test_mode=True)
        rep_i04_replay = hp3.apply_patch_v3(
            target_pcb, valid_patch, tdp / "out_i04" / "replay_never.kicad_pcb",
            explicit_lib_root=hw_root,
            target_manifest_path=signed_tm_p, auth_manifest_path=a_i04_cr, trusted_baseline_path=tb_i04_cr,
            replay_ledger_path=i04_ledger, replay_checkpoint_path=i04_cp,
            isolated_test_mode=True, isolated_test_trust_root=auth_ca.trust_root_path,
        )

        # 4d. Mid-commit crash (2-file tx) coupled with checkpoint -> restores EXACT pre-crash sealed ledger_file_sha256!
        i04_mid_dir = tdp / "i04_mid_crash"
        i04_mid_dir.mkdir(parents=True)
        m_f1 = i04_mid_dir / "board.kicad_pcb"
        m_f2 = i04_mid_dir / "board.kicad_sch"
        m_f1.write_bytes(b"PRE_PCB_V325")
        m_f2.write_bytes(b"PRE_SCH_V325")
        pre_f1_sha, pre_f2_sha = sha(m_f1), sha(m_f2)
        pre_mid_ledger_sha = sha(i04_ledger)

        tx_m = htc.AtomicMultiFileTransaction(i04_mid_dir, allowed_root=i04_mid_dir, isolated_test_mode=True)
        tx_m.add_file_bytes(m_f1, b"POST_PCB_V325")
        tx_m.add_file_bytes(m_f2, b"POST_SCH_V325")
        rl_i04_rec.reserve_for_commit(
            transaction_id=tx_m.tx_id, approval_id="TEST-CAP-I04-MID", nonce="nonce_i04_mid_00001",
            auth_sha256="7" * 64, operation_type="apply_patch", target_sha256=pre_f1_sha,
            expected_files_pre_sha256={str(m_f1): pre_f1_sha, str(m_f2): pre_f2_sha},
            expected_files_post_sha256={str(m_f1): htc.sha256_bytes(b"POST_PCB_V325"), str(m_f2): htc.sha256_bytes(b"POST_SCH_V325")},
            journal_path=tx_m.journal_path, approval_namespace="TEST-CAP",
            target_class="CONTROLLED_TEST_SNAPSHOT_NON_FORMAL", admission_stage="STAGE_1_ISOLATED_TEST",
        )
        try:
            tx_m.commit(fail_after_index=0, keep_journal_on_simulated_crash=True)
        except InterruptedError:
            pass
        rec_i04_mid = htc.recover_replay_ledger_crash_state(rl_i04_rec, allowed_root=i04_mid_dir)
        mid_exact_ledger_restored = (sha(i04_ledger) == pre_mid_ledger_sha)
        mid_post_validate_ok = (rl_i04_rec.validate_and_load() is not None)
        mid_idem_after_recover = (htc.append_external_checkpoint_record(i04_ledger, i04_cp, isolated_test_mode=True) == rec_i04_seq3)

        # 4e. Rolled-back ledger during crash recovery MUST fail closed (never recover forged history!)
        rb_led = i04_led_dir / "rolled_back_pending.json"
        rb_doc = json.loads(i04_ledger.read_text(encoding="utf-8"))
        # Strip entry #3 back to seq=2 and inject a pending_commit
        rb_consumed = rb_doc["consumed"][:2]
        rb_built = rl_i04_rec._build_v4_doc(
            ledger_id=rb_doc["ledger_id"],
            environment="ISOLATED_TEST_ONLY",
            consumed=rb_consumed,
            pending_commits=[{
                "tx_id": "tx_rb_forged", "approval_id": "TEST-CAP-RB", "nonce": "nonce_rb_00000001",
                "auth_manifest_sha256": "8" * 64, "operation_type": "apply_patch", "target_sha256": orig_pcb_sha,
                "expected_files_pre_sha256": {str(m_f1): pre_f1_sha}, "expected_files_post_sha256": {str(m_f1): "9" * 64},
                "journal_path": str(i04_mid_dir / ".halo_tx_journal_tx_rb_forged.json"),
            }],
        )
        rb_led.write_bytes((json.dumps(rb_built, indent=2) + "\n").encode("utf-8"))
        rb_rec_err = list(_expect_ledger_err(
            lambda: htc.recover_replay_ledger_crash_state(
                htc.ReplayLedger(rb_led, isolated_test_mode=True, checkpoint_path=i04_cp),
                allowed_root=i04_mid_dir,
            )
        ))

        ok_i04 = (
            all_seal_ok and all_seal_same_tuple and exact_2_lines
            and mixed_race_ok
            and [rep_i04_cr.get("exit_code"), rep_i04_cr.get("failure_code")] == [3, "SIMULATED_POST_COMMIT_CRASH_BEFORE_LEDGER_FINALIZE"]
            and seal_while_pending_err == ["REPLAY_LEDGER_UNCERTAIN_CRASH_STATE_BLOCKED", 3]
            and rec_i04_post.get("status") == "RECOVERED"
            and rec_i04_post.get("resolved", [{}])[0].get("action") == "PROMOTED_COMMITTED_GRANT_TO_CONSUMED"
            and rec_i04_post.get("checkpoint_seal_required") is True
            and [rep_i04_unsealed.get("exit_code"), rep_i04_unsealed.get("failure_code")] == [3, "REPLAY_CHECKPOINT_SYNC_PENDING_BLOCKED"]
            and rec_i04_seq3["ledger_sequence_number"] == 3
            and [rep_i04_replay.get("exit_code"), rep_i04_replay.get("failure_code")] == [1, "AUTH_REPLAY_DETECTED"]
            and rec_i04_mid.get("status") == "RECOVERED"
            and rec_i04_mid.get("resolved", [{}])[0].get("action") == "ABORTED_AFTER_EXACT_PRE_SHA_RESTORATION"
            and sha(m_f1) == pre_f1_sha and sha(m_f2) == pre_f2_sha
            and mid_exact_ledger_restored and mid_post_validate_ok and mid_idem_after_recover
            and rb_rec_err == ["REPLAY_LEDGER_ROLLBACK_OR_TRUNCATION_DETECTED", 1]
        )
        results.append({
            "test_id": "SEC-I04_CONCURRENT_SEALING_LEDGER_RACE_AND_CHECKPOINT_COUPLED_CRASH_RECOVERY",
            "defect_id": "R1H-EDA-CHECKPOINT-01",
            "probe_scope": "BOTH_LOW_LEVEL_UNIT_PROBE_AND_END_TO_END_CLI_KICAD9",
            "actual": {
                "mp_4x_concurrent_seal": {"all_ok": all_seal_ok, "identical_result": all_seal_same_tuple, "exact_2_lines": exact_2_lines},
                "mp_mixed_read_seal_race_ok": mixed_race_ok,
                "seal_blocked_while_pending": seal_while_pending_err,
                "post_commit_crash_recover": {
                    "action": rec_i04_post.get("resolved", [{}])[0].get("action"),
                    "checkpoint_seal_required": rec_i04_post.get("checkpoint_seal_required"),
                    "blocked_before_seal": [rep_i04_unsealed.get("exit_code"), rep_i04_unsealed.get("failure_code")],
                    "sealed_seq3": rec_i04_seq3["ledger_sequence_number"],
                    "replay_blocked": [rep_i04_replay.get("exit_code"), rep_i04_replay.get("failure_code")],
                },
                "mid_commit_crash_recover": {
                    "action": rec_i04_mid.get("resolved", [{}])[0].get("action"),
                    "exact_pre_ledger_sha_restored": mid_exact_ledger_restored,
                    "post_validate_ok": mid_post_validate_ok,
                    "idempotent_after_recover": mid_idem_after_recover,
                },
                "rolled_back_crash_recovery_rejected": rb_rec_err,
            },
            "passed": ok_i04,
            "verdict": "PASS" if ok_i04 else "FAIL",
        })

        # ==================================================================
        # SEC-I05: All 7 CLI Entrypoints Unified Rejection (Same-Seq Conflict, Discontinuity, Missing CP)
        # ==================================================================
        a_i05, tb_i05 = auth_ca.write_signed_auth_and_baseline(
            ca_dir, "i05_all7", signed_tm_p, signed_tm_obj,
            approval_id="TEST-CAP-I05-ALL7",
            allowed_operations=["apply_patch", "place_footprint", "edit_schematic", "route_region"],
            place_scope={"allowed_refs": ["MK2"], "max_delta_mm": 0.1, "allow_rotation": False},
            schematic_scope={"allowed_label_renames": ["I2C1_SDA=I2C1_SDA"], "allow_parity_delta": False},
            allowed_output_root=tdp / "out_i05", preserve_raw_approval_id=True,
        )
        out_i05_dir = tdp / "out_i05"
        ep_prefork: Dict[str, Any] = {}
        ep_discont: Dict[str, Any] = {}
        ep_missing: Dict[str, Any] = {}
        for ep_name, script_p, base_args in (
            ("v3_apply", V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i05), "--trusted-baseline", str(tb_i05), "--out", str(out_i05_dir / "e1.kicad_pcb")]),
            ("v2_apply", V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i05), "--trusted-baseline", str(tb_i05), "--out", str(out_i05_dir / "e2.kicad_pcb")]),
            ("pe_apply", PE_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i05), "--trusted-baseline", str(tb_i05), "--out", str(out_i05_dir / "e3.kicad_pcb")]),
            ("exec_place", EXEC_CLI, ["place", str(target_pcb), "--ref", "MK2", "--dx", "0.0", "--dy", "0.0", "--out", str(out_i05_dir / "e4.kicad_pcb"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i05), "--trusted-baseline", str(tb_i05)]),
            ("exec_editsch", EXEC_CLI, ["edit-sch", str(target_sch), "--rename-label", "I2C1_SDA=I2C1_SDA", "--out", str(out_i05_dir / "e5.kicad_sch"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i05), "--trusted-baseline", str(tb_i05)]),
            ("exec_routereg", EXEC_CLI, ["route-region", "--input", str(target_pcb), "--output", str(out_i05_dir / "e6.kicad_pcb"), "--region", "1,1,5,5", "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i05), "--trusted-baseline", str(tb_i05)]),
            ("sipi_router", SIPI_CLI, ["--board-key", "PCB2", "--input", str(target_pcb), "--output", str(out_i05_dir / "e7.kicad_pcb"), "--workdir", str(tdp / "wd_i05"), "--target-manifest", str(signed_tm_p), "--auth-manifest", str(a_i05), "--trusted-baseline", str(tb_i05)]),
        ):
            iso_tr = ["--isolated-test-mode", "--isolated-test-trust-root", str(auth_ca.trust_root_path)]
            rc1, r1, _, _ = run_cli(script_p, base_args + iso_tr + ["--replay-ledger", str(i01_alt_ledger), "--replay-checkpoint", str(preforked_cp)])
            ep_prefork[ep_name] = [rc1, r1.get("failure_code")]
            rc2, r2, _, _ = run_cli(script_p, base_args + iso_tr + ["--replay-ledger", str(disc_e2_ledger), "--replay-checkpoint", str(i01_cp)])
            ep_discont[ep_name] = [rc2, r2.get("failure_code")]
            rc3, r3, _, _ = run_cli(script_p, base_args + iso_tr + ["--replay-ledger", str(i01_ledger), "--replay-checkpoint", str(missing_cp)])
            ep_missing[ep_name] = [rc3, r3.get("failure_code")]

        ok_i05 = (
            all(v == [1, "REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT"] for v in ep_prefork.values())
            and all(v == [1, "REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED"] for v in ep_discont.values())
            and all(v == [3, "REPLAY_CHECKPOINT_MISSING_BLOCKED"] for v in ep_missing.values())
            and not out_i05_dir.exists()
            and sha(target_pcb) == orig_pcb_sha
            and sha(target_sch) == orig_sch_sha
        )
        results.append({
            "test_id": "SEC-I05_ALL_7_CLIS_UNIFIED_CHECKPOINT_CONFLICT_DISCONTINUITY_AND_MISSING_REJECTION",
            "defect_id": "R1H-EDA-CHECKPOINT-01",
            "probe_scope": "END_TO_END_CLI_API_KICAD9",
            "before_sha256": {"target_pcb": orig_pcb_sha, "target_sch": orig_sch_sha},
            "after_sha256": {"target_pcb": sha(target_pcb), "target_sch": sha(target_sch)},
            "actual": {
                "all_7_clis_preforked_same_seq_conflict": ep_prefork,
                "all_7_clis_history_discontinuity": ep_discont,
                "all_7_clis_missing_checkpoint": ep_missing,
            },
            "passed": ok_i05,
            "verdict": "PASS" if ok_i05 else "FAIL",
        })

        # ==================================================================
        # SEC-I06: Preserved v3.2.4 DEC-09 Dual Root, Templates & Verify-Only Runtime Invariant
        # ==================================================================
        tpl_dir = EDA03_ROOT / "templates"
        tm_tpl = json.loads((tpl_dir / "TARGET_MANIFEST_V2_EXAMPLE.json").read_text(encoding="utf-8"))
        au_tpl = json.loads((tpl_dir / "MASTER_AUTH_GRANT_V2_EXAMPLE.json").read_text(encoding="utf-8"))
        tb_tpl = json.loads((tpl_dir / "MASTER_TRUSTED_BASELINE_V2_EXAMPLE.json").read_text(encoding="utf-8"))
        mr_tpl = json.loads((tpl_dir / "TRUST_ROOT_EXAMPLE_SCHEMA.json").read_text(encoding="utf-8"))
        qr_tpl = json.loads((tpl_dir / "QA_TRUST_ROOT_EXAMPLE_SCHEMA.json").read_text(encoding="utf-8"))
        pa_tpl = json.loads((tpl_dir / "QA_PLATFORM_CAPABILITY_ADMISSION_V1_EXAMPLE.json").read_text(encoding="utf-8"))
        fc_tpl = json.loads((tpl_dir / "QA_FORMAL_TARGET_CLEARANCE_V1_EXAMPLE.json").read_text(encoding="utf-8"))

        tpl_checks = {
            "target_manifest": hp3.validate_target_manifest_strict(tm_tpl, tm_tpl, "TPL", require_schema_version=True)[0],
            "auth_grant": htc.validate_auth_grant_schema_strict(au_tpl, allow_template_status=True)[0],
            "trusted_baseline": htc.validate_trusted_baseline_schema_strict(tb_tpl, allow_template_status=True)[0],
            "master_trust_root_non_prod": mr_tpl.get("schema") == "halo_trust_root_v2" and mr_tpl.get("deployment_status") == "UNDEPLOYED_TEMPLATE",
            "qa_trust_root_non_prod": qr_tpl.get("schema") == "halo_qa_trust_root_v1" and qr_tpl.get("schema_version") == "1.0.0" and qr_tpl.get("deployment_status") == "UNDEPLOYED_TEMPLATE",
            "qa_platform_admission": htc.validate_qa_platform_admission_schema_strict(pa_tpl, allow_template_status=True)[0],
            "qa_formal_clearance": htc.validate_qa_formal_clearance_schema_strict(fc_tpl, allow_template_status=True)[0],
        }
        tpl_sigs_rejected = all([
            not htc.verify_signed_envelope(tm_tpl, htc.DOMAIN_TARGET_MANIFEST, iso_master_ctx, "TM")[0],
            not htc.verify_signed_envelope(au_tpl, htc.DOMAIN_AUTH_GRANT, iso_master_ctx, "AU")[0],
            not htc.verify_signed_envelope(tb_tpl, htc.DOMAIN_TRUSTED_BASELINE, iso_master_ctx, "TB")[0],
            not htc.verify_signed_envelope(pa_tpl, htc.DOMAIN_PLATFORM_CAPABILITY_ADMISSION, iso_qa_ctx, "PA", allowed_roles=htc.REQUIRED_QA_SIGNER_ROLES)[0],
            not htc.verify_signed_envelope(fc_tpl, htc.DOMAIN_FORMAL_TARGET_CLEARANCE, iso_qa_ctx, "FC", allowed_roles=htc.REQUIRED_QA_SIGNER_ROLES)[0],
        ])
        priv_hits: Dict[str, List[str]] = {}
        for rel in htc.GOVERNED_EXECUTOR_MODULE_RELPATHS:
            txt = (EDA_ROOT / rel).read_text(encoding="utf-8")
            bad = [tok for tok in ("Ed25519PrivateKey", ".sign(", "private_bytes") if tok in txt]
            if bad:
                priv_hits[rel] = bad

        ok_i06 = (
            htc.ENGINE_VERSION == "3.2.5"
            and live_digests["engine_version"] == "3.2.5"
            and all(tpl_checks.values())
            and tpl_sigs_rejected
            and len(priv_hits) == 0
        )
        results.append({
            "test_id": "SEC-I06_PRESERVED_V324_DEC09_DUAL_ROOT_TEMPLATES_AND_VERIFY_ONLY_INVARIANT",
            "defect_id": "R1H-EDA-CHECKPOINT-01 / DEC-09",
            "probe_scope": "LOW_LEVEL_UNIT_PROBE",
            "actual": {
                "engine_version": htc.ENGINE_VERSION,
                "templates_strict_ok": tpl_checks,
                "templates_sigs_rejected": tpl_sigs_rejected,
                "runtime_private_key_hits": priv_hits,
            },
            "passed": ok_i06,
            "verdict": "PASS" if ok_i06 else "FAIL",
        })

    passed_count = sum(1 for r in results if r["passed"])
    all_pass = passed_count == len(results)
    r2_zip_p = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"
    cli_ver = subprocess.check_output([shutil.which("kicad-cli") or "kicad-cli", "--version"], text=True).strip()
    report = {
        "suite": "EDA-03_IC01_R1_I_V325_CheckpointContinuityMatrix",
        "task_id": "IC01-R1-I-06",
        "engine_version": htc.ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": {
            "platform": os.uname().sysname + "-" + os.uname().release,
            "python": sys.version.split()[0],
            "kicad_cli": cli_ver,
            "pcbnew": pcbnew.Version(),
        },
        "runtime_executor_digests": live_digests,
        "bound_input_sha256": {
            "r2_fixture_archive_sha256": sha(r2_zip_p) if r2_zip_p.exists() else None,
            "pcb2_input_sha256": orig_pcb_sha,
            "pcb2_sch_sha256": orig_sch_sha,
            "pcb2_pro_sha256": orig_pro_sha,
            "pcb2_dru_sha256": orig_dru_sha,
        },
        "production_master_trust_root_deployed": htc.PRODUCTION_TRUST_ROOT_PATH.exists(),
        "production_qa_trust_root_deployed": htc.PRODUCTION_QA_TRUST_ROOT_PATH.exists(),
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
    (ev_dir / "V325_CHECKPOINT_CONTINUITY_MATRIX_RESULTS.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for r in results:
        print(f"[{r['verdict']}] {r['test_id']} ({r['defect_id']} | {r['probe_scope']})")
    print(json.dumps({
        "engine_version": htc.ENGINE_VERSION,
        "v325_checkpoint_continuity": f"{passed_count}/{len(results)}",
        "overall_status": report["overall_status"],
        "elapsed_s": report["elapsed_s"],
    }, indent=2, ensure_ascii=False))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
