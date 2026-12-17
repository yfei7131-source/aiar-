#!/usr/bin/env python3
"""
HALO-SAFETY-ICD-01 (IC01-CONV-04 | DEC-179..184)
Generates COMMANDS_AND_EVIDENCE.json, SIGNOFF.json, README.md, MANIFEST.json,
and SHA256SUMS.txt for the authorized safety_icd_01/ delivery directory.

Self-reference exclusion rules:
  - MANIFEST.json covers ALL files in safety_icd_01/ EXCEPT MANIFEST.json and SHA256SUMS.txt.
  - SHA256SUMS.txt covers ALL files in safety_icd_01/ EXCEPT SHA256SUMS.txt (includes MANIFEST.json).
"""

from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import datetime
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(p: Path, obj: dict) -> None:
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    vr = json.loads((ROOT / "VALIDATION_RESULTS.json").read_text(encoding="utf-8"))
    si = json.loads((ROOT / "SOURCE_INDEX.json").read_text(encoding="utf-8"))

    commands_and_evidence = {
        "document_id": "IC01_CONV_04_COMMANDS_AND_EVIDENCE",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "timestamp_utc": now_utc,
        "a0_preflight_summary": {
            "branch": "agent/master-r5-r6-r3",
            "local_head": "d25f68e908f91cd8f4fb0341f8173818b3308e68",
            "local_tree": "52b009d891ec61361869aa373c344b096f89dd7a",
            "remote_head": "d25f68e908f91cd8f4fb0341f8173818b3308e68",
            "dirty_count_before_start": 0,
            "target_dir_existed_before_start": False,
            "pinned_aiar_blobs_verified": "20/20",
            "pinned_external_pcbk_blobs_verified": "7/7 (plus 37 additional static files fetched with git-blob SHA-1 match)",
            "python_version": "Python 3.14.6",
            "git_version": "git version 2.56.0.windows.4",
            "gh_version": "gh version 2.103.3 (2026-10-26)",
            "ram_free_gb": "1.07 / 15.73",
            "disk_d_free_gb": 60.12,
            "write_probes_or_unrelated_creds": "NONE (prohibited by A0)"
        },
        "recorded_commands": [
            {
                "step": "A0_git_fetch_and_head_tree_check",
                "command": "git fetch origin --prune; git rev-parse HEAD; git rev-parse HEAD^{tree}; git status --porcelain",
                "exit_code": 0,
                "result_summary": "HEAD=d25f68e908f91cd8f4fb0341f8173818b3308e68, TREE=52b009d891ec61361869aa373c344b096f89dd7a, DIRTY=0, TARGET_EXISTS=False"
            },
            {
                "step": "A0_pinned_blob_verification",
                "command": "python check_pins.py (20 AIAR pinned commits/trees/blobs + 7 pinned pyl312/pcb-knowledge-agent blobs)",
                "exit_code": 0,
                "result_summary": "AIAR 20/20 match=True; External repo 520aa888 Tree 74284e31 7/7 pinned Blobs match=True; 30 external rule files statically cataloged (0 third-party scripts executed)"
            },
            {
                "step": "A2_A3_formal_pcb_and_fact_inspection",
                "command": "python inspect_pcbs_detail.py (read-only KiCad PCB pad geometry extraction + FACT_01 / 05 SCM fixed index check)",
                "exit_code": 0,
                "result_summary": "Verified PCB1/PCB2/PCB3 untouched SHA-256; discovered PCB2:J_POGO_L & PCB3:J_POGO_R use un-mirrored 1x8 0.70 mm flex pads (POGO_8P_QR_FLEX_IPC) vs RFQ-03 2x4 1.27 mm; verified TI_BQ25170_SLUSDJ8A.pdf local SHA-256 90ddfdb3..."
            },
            {
                "step": "A1_A4_build_core_json_artifacts",
                "command": "python scripts/build_safety_icd_01_docs.py",
                "exit_code": 0,
                "wall_time_ms": 1513,
                "result_summary": "Generated SAFETY_CONTRACT_DRAFT.json, VENDOR_EVIDENCE.json, SYSTEM_ICD.json, EDA_KNOWLEDGE_REVIEW.json, NEXT_ACTIONS.json, SOURCE_INDEX.json"
            },
            {
                "step": "A4_candidate_validators_initial_seal",
                "command": "python scripts/test_safety_icd_01_candidates.py --output VALIDATION_RESULTS.json --allow-initial-seal",
                "exit_code": 0,
                "wall_time_ms": vr["wall_time_ms"],
                "result_summary": f"{vr['passed']}/{vr['total_tests']} PASS (all_pass={vr['all_pass']}); covers CONV03-GPT-01/02/03 + EDA-KNOWLEDGE-01 positive & negative counterexamples"
            },
            {
                "step": "A4_conv03_gpt01_negative_in_archive_refusal",
                "command": "python scripts/test_safety_icd_01_candidates.py --output VALIDATION_RESULTS.json",
                "exit_code": 1,
                "result_summary": "CONV03-GPT-01 GUARD REJECTED in-archive write without --allow-initial-seal (expected exit_code=1)"
            },
            {
                "step": "A4_conv03_gpt01_default_isolated_external_run",
                "command": "python scripts/test_safety_icd_01_candidates.py",
                "exit_code": 0,
                "wall_time_ms": 60.57,
                "result_summary": "18/18 PASS written strictly to external temp path; 0 bytes modified inside safety_icd_01/"
            }
        ],
        "observed_telemetry_and_unknowns": {
            "build_and_test_local_wall_ms": round(1513 + float(vr["wall_time_ms"]) + 60.57, 2),
            "token_usage": "UNKNOWN (not exposed to local shell/Python runtime)",
            "api_quota": "UNKNOWN (not exposed to local shell/Python runtime)",
            "wait_and_retries": "3 transient GitHub API EOF retries during static external blob fetch (all resolved with 100% SHA-1 match); 0 validator rework cycles",
            "new_cost_cny": 0.0,
            "valid_evidence_increment": {
                "separated_safety_regimes_drafted": 4,
                "vendor_evidence_items_audited": 6,
                "rfq_delta_drafts_not_sent": 3,
                "system_icds_audited": 4,
                "external_rules_statically_inventoried": 30,
                "candidate_validator_tests_passed": f"{vr['passed']}/{vr['total_tests']}",
                "parent_req_conv_01_files_verified_immutable": len(si["parent_req_conv_01_readonly_snapshot"])
            }
        }
    }
    write_json(ROOT / "COMMANDS_AND_EVIDENCE.json", commands_and_evidence)

    signoff = {
        "document_id": "IC01_CONV_04_SIGNOFF",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "window": "00-MASTER (ZYD-HALO-00-MASTER)",
        "decision_ref": "DEC-179, DEC-180, DEC-181, DEC-182, DEC-183, DEC-184",
        "timestamp_utc": now_utc,
        "input_commits": {
            "central_fixed_commit": "55e66a4253df7245d55d566307645763c348bf6b",
            "central_fixed_tree": "b57eab6c810ae56073ddf38825f44a5bb69596f8",
            "engineering_parent_commit": "d25f68e908f91cd8f4fb0341f8173818b3308e68",
            "engineering_parent_tree": "52b009d891ec61361869aa373c344b096f89dd7a",
            "scm_05_readonly_commit": "6413ffaf2c5bbd38785ba6894979b796e631a1f4",
            "scm_05_readonly_tree": "406d6aea15d4c6e8edbe8bd4edffc7f9aca50219",
            "external_pcbk_readonly_commit": "520aa88857800a600cb3229bfc8223d1f6255095",
            "external_pcbk_readonly_tree": "74284e318194594d267e7719330da62156d363f4"
        },
        "input_blobs": {
            "STATE.md": "f28d6fb2dbf771b4f0072d27f0be302e78914f1f",
            "SAFETY_ICD_01_CONTRACT_AND_PROMPT_QA.md": "0c12dd69c5bbf983bac61202de6d4f30058c0f82",
            "IC01_CONV_03_CENTRAL_REVIEW.md": "7f48fa2d136ad55e1592f36ff766a6e07121e4d3",
            "RFQ_01_05_READINESS.json": "b2414d8d76b470dac3d2500fcdb912c85b7087db",
            "EVIDENCE_01_REGISTER.json": "780179fe4406f81b2ab49832366b95b8d52dac96",
            "EXT_PCBK_LICENSE": "9ba3382eecc4bc489b574e13daf44910194cb065"
        },
        "verified_items": [
            "A0 incremental preflight: 20/20 AIAR pinned objects & 7/7 external pinned Blobs verified; 0 dirty files; target dir newly created",
            "A1 (DEC-180): Separated SC-01..SC-04 safety contract draft (DRAFT_WAIT_APPROVAL) reusing REQ-CONV-01 provenance with 0 new SPICE & standing TB6 unchanged",
            "A2 (DEC-181): Primary vendor evidence audit (LP400718, GRP220535, GRP220550, BQ25170 SLUSDJ8A §7.3.1.1 <50 mA RC gap, BQ29700/29703+CSD85301Q2 coordination, NTC) + minimal RFQ-01/02/03 delta drafts (NOT_SENT)",
            "A3 (DEC-182): Bilateral Pogo 4-hop audit discovering PCB2/PCB3 un-mirrored 1x8 0.70 mm flex footprint vs RFQ-03 2x4 1.27 mm; brow FPC 3-connector & camera privacy/6-pin U1 budget audit; rank-2 unobservability proof",
            "A4 (DEC-183): Static read-only PCB-K Agent review (30 unreviewed rules, Top-K safety omission remediation, 5 JLCPCB CLI distinctions, real-artifact A/B efficiency protocol, 0 third-party scripts run) + 18/18 candidate validator positive/negative tests for CONV03-GPT-01/02/03 & anti-Top-K guard"
        ],
        "closed_defects": [],
        "candidate_fixes_submitted_for_central_review": [
            "CONV03-GPT-01 (candidate read-only archive verifier + output-isolated revalidation; awaits Central independent verification)",
            "CONV03-GPT-02 (candidate finite/type/node/window TB6 gate; awaits Central independent verification)",
            "CONV03-GPT-03 (candidate bilateral 4-hop Pogo mating validator; awaits Central independent verification)"
        ],
        "remaining_defects": [
            "R1Z-GPT-04 (P0 review): Standing TB6 bidirectional <10 mA vs continuous power/charging conflict — DRAFT_WAIT_APPROVAL",
            "PACK-142/149 signed cell DCIR/pulse-SOA/reverse-tolerance/PCM/NTC — WAIT_EVIDENCE (RFQ 0/5 sent)",
            "PACK-149 (1+3) vs fixed 2+2 board charging slot mismatch — CONFLICT_SLOT_MISMATCH / WAIT_APPROVAL",
            "BQ25170 <50 mA ISET RC stability filter missing & R_VSET/R_ISET/NTC MPNs UNKNOWN — WAIT_EVIDENCE / NO_ECO",
            "Bilateral Pogo 1x8-to-2x4 flex mapping, signed 2x4 drawing, L/R mirror & make/break tilt stack — UNKNOWN_WAIT_EVIDENCE",
            "Camera exact MPN, D0..D7/XCLK/PWDN, brow-FPC schematic, U1 6-pin shortfall & hardware privacy power/clock interlock — UNKNOWN_WAIT_EVIDENCE",
            "Historical M09 FAIL, T02 OPEN, D08-B unfrozen, CMRR/DET/SOA/EVT physical blockers — ALL RETAINED"
        ],
        "owner_approval_required": [
            "TB6 safety contract separation ruling (SC-01..SC-04 DRAFT_WAIT_APPROVAL)",
            "PACK-149 (1+3) vs fixed 2+2 board slot disposition",
            "Lawful outbound RFQ-01/02/03 dispatch authorization (including minimal delta questions)",
            "Future authorized S0 non-intrusive 4-branch bench fixture & any future external CLI synthetic capability test"
        ],
        "physical_blockers": [
            "No live energizing or physical bench SOA/DCIR/Pogo-bounce/CMRR/G26-thermal/camera-privacy-interlock measurements executed",
            "JLCPCB EDA CLI external execution NOT_RUN (requires separate authorization; ONLINE-only & headless-export limitations documented)"
        ],
        "standing_governance_unchanged": {
            "a0_wbs_progress": "38/100 (unchanged)",
            "formal_stage_progress": "2/11 = 18.18% (unchanged)",
            "gates_38_summary": "6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED (unchanged)",
            "standing_tb6_gate": "Per-branch absolute peak strictly < 10.0 mA (unchanged; 16/16 Z1 FAIL retained)",
            "m09_and_t02": "M09 FAIL / T02 OPEN / D08-B unfrozen",
            "active_research_candidates": ["K2-OD-UNIFIED-367", "K2-PP-UNIFIED-363"],
            "mvp_plan_status": "S0..S5 PLAN_ONLY",
            "formal_pcb_status": "338 FP / 86 seg / 0 via / 815 unconn / 189 DRC warn — untouched",
            "release_status": "SNAP-1 BLOCKED / FINAL NOT GENERATED / formal_routing_authorized=false / NOT FROZEN / NOT FOR FAB",
            "perf_00_status": "CONDITIONAL / 0/7 (100x UNPROVEN)",
            "kicad_main_platform_and_eda_v327": "KiCad 9.0.9 formal main platform unchanged; EDA v3.2.7 production boundary unchanged"
        },
        "evidence_paths": [
            "SAFETY_CONTRACT_DRAFT.json",
            "VENDOR_EVIDENCE.json",
            "SYSTEM_ICD.json",
            "EDA_KNOWLEDGE_REVIEW.json",
            "SOURCE_INDEX.json",
            "NEXT_ACTIONS.json",
            "VALIDATION_RESULTS.json",
            "COMMANDS_AND_EVIDENCE.json",
            "candidate_validators.py",
            "run_all_safety_icd_01_verify.py",
            "scripts/build_safety_icd_01_docs.py",
            "scripts/test_safety_icd_01_candidates.py",
            "scripts/seal_safety_icd_01_delivery.py",
            "README.md",
            "MANIFEST.json",
            "SHA256SUMS.txt"
        ],
        "verdict": "REWORK_SCOPED_CONVERGENCE_AND_CANDIDATE_VALIDATORS_DELIVERED"
    }
    write_json(ROOT / "SIGNOFF.json", signoff)

    readme = """# ZYD HALO｜HALO-SAFETY-ICD-01 (`IC01-CONV-04`｜`DEC-179～184`)

- **Role / Branch**: `00-MASTER` (`agent/master-r5-r6-r3`)
- **Fixed Engineering Parent**: `d25f68e908f91cd8f4fb0341f8173818b3308e68` (Tree `52b009d891ec61361869aa373c344b096f89dd7a`)
- **Fixed Central Contract**: `55e66a4253df7245d55d566307645763c348bf6b` (`SAFETY_ICD_01_CONTRACT_AND_PROMPT_QA.md`, Blob `0c12dd69c5bbf983bac61202de6d4f30058c0f82`)
- **Fixed 05 SCM Read-Only**: `6413ffaf2c5bbd38785ba6894979b796e631a1f4`
- **External Read-Only Reference**: `pyl312/pcb-knowledge-agent@520aa88857800a600cb3229bfc8223d1f6255095` (MIT License; static review ONLY — zero scripts executed, zero HALO data uploaded)

## Deliverables
- `SAFETY_CONTRACT_DRAFT.json` — Separated `SC-01..SC-04` safety contract draft (`DRAFT_WAIT_APPROVAL`; standing `TB6 < 10 mA` & `16/16` Z1 FAIL unchanged).
- `VENDOR_EVIDENCE.json` — Primary-source battery/charger/protector/NTC evidence audit (`LP400718`, `GRP220535`, `GRP220550`, `BQ25170 SLUSDJ8A §7.3.1.1 <50 mA RC` gap, `BQ29700/29703+CSD85301Q2` coordination) + minimal `RFQ-01/02/03` delta drafts (`NOT_SENT`).
- `SYSTEM_ICD.json` — Bilateral Pogo 4-hop audit (live KiCad `1x8 0.70 mm` flex pad vs `RFQ-03 2x4 1.27 mm`), 4-slot charging, brow FPC / camera / privacy interlock, and rank-2 2-side observability proof.
- `EDA_KNOWLEDGE_REVIEW.json` — Static `PCB-K Agent` review (30 unreviewed rules, anti-Top-K mandatory-safety loading, 5 JLCPCB CLI distinctions, real-artifact A/B protocol, `NOT_RUN`).
- `candidate_validators.py` & `scripts/test_safety_icd_01_candidates.py` — Independent research candidate validators & `18/18` positive/negative tests for `CONV03-GPT-01/02/03` and synthetic anti-Top-K guard.
- `run_all_safety_icd_01_verify.py` — Unpack-safe verifier implementing `CONV03-GPT-01`:
  - Read-only archive check (zero writes): `python run_all_safety_icd_01_verify.py --mode readonly`
  - Output-isolated live revalidation (writes strictly outside archive): `python run_all_safety_icd_01_verify.py --mode revalidate --out-dir <external_dir>`
- `SOURCE_INDEX.json`, `NEXT_ACTIONS.json`, `COMMANDS_AND_EVIDENCE.json`, `VALIDATION_RESULTS.json`, `SIGNOFF.json`, `MANIFEST.json`, `SHA256SUMS.txt`.

## Standing Governance Unchanged
`WBS 38/100` | `Formal 2/11 (18.18%)` | `38 Gates 6/29/1/1/1` | `TB6 < 10 mA` unchanged | `M09 FAIL` / `T02 OPEN` / `D08-B unfrozen` | `OD367/PP363` sole active candidates | `S0..S5 PLAN_ONLY` | `SNAP-1 BLOCKED` | `NOT FROZEN / NOT FOR FAB`.
"""
    (ROOT / "README.md").write_text(readme, encoding="utf-8", newline="\n")

    # Build MANIFEST.json (excludes self and SHA256SUMS.txt)
    manifest_files = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel in ("MANIFEST.json", "SHA256SUMS.txt"):
            continue
        manifest_files.append({
            "path": rel,
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        })

    manifest = {
        "schema": "zyd_halo_delivery_manifest_v1",
        "task_id": "IC01-CONV-04 / HALO-SAFETY-ICD-01",
        "generated_utc": now_utc,
        "self_exclusion_rule": "Excludes MANIFEST.json (self) and SHA256SUMS.txt (generated immediately after MANIFEST.json).",
        "file_count": len(manifest_files),
        "files": manifest_files,
    }
    write_json(ROOT / "MANIFEST.json", manifest)

    # Build SHA256SUMS.txt (excludes self only; includes MANIFEST.json)
    sums_lines = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel == "SHA256SUMS.txt":
            continue
        sums_lines.append(f"{sha256_file(p)}  {rel}")
    (ROOT / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8", newline="\n")

    print(f"[SEAL] MANIFEST={len(manifest_files)} files | SHA256SUMS={len(sums_lines)} entries | total_files={len(sums_lines) + 1}")


if __name__ == "__main__":
    main()
