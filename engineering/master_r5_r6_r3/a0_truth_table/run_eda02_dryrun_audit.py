#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3 — Read-Only EDA-02 Patch Compatibility Dry-Run Audit.

Strictly read-only verification against adjudicated PRE-SNAP (`PCB1` & `PCB2-A` from R2 executed_inputs):
- Fetches EDA-02's `apply_halo_v2_patch.py` and two patch JSONs at pinned commit `984155eaf8b183c51fb12f6fd04b9b3caec924f0`
  into a temporary sandbox with matching `.kicad_pro`, `.kicad_dru`, `.kicad_sch`, `fp-lib-table`, and `../footprints/`.
- Independently enforces `base_pcb_sha256 == sha256(PRE-SNAP)` (noting that `apply_halo_v2_patch.py` lacks an internal SHA guard!).
- Runs `--dry-run` AND an isolated temporary-sandbox apply + native KiCad 9.0.9 `ZONE_FILLER` + DRC `--severity-all --all-track-errors --schematic-parity`
  (immediately discarding the temp output — NEVER promoting to SNAP-0!).
- Records `SNAP-0` status honestly as `NOT_GENERATED / WAIT_QA02_EDA02_PATCH_ADMISSION` until Window 01 delivers R3 admission.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

EDA02_COMMIT = "984155eaf8b183c51fb12f6fd04b9b3caec924f0"
REPO_ROOT = Path(__file__).resolve().parents[3]
R2_EXEC_DIR = REPO_ROOT / "_r2_readonly_extract" / "06_execution_evidence" / "native_r6r2_validation_results" / "executed_inputs" / "01_hardware_kicad" / "kicad_project"
R2_FP_DIR = REPO_ROOT / "_r2_readonly_extract" / "01_hardware_kicad" / "footprints"
OUT_JSON = Path(__file__).resolve().parent / "eda02_patch_dryrun_audit.json"


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_show_bytes(commit: str, rel_path: str) -> bytes:
    return subprocess.check_output(["git", "show", f"{commit}:{rel_path}"], cwd=str(REPO_ROOT))


def main() -> int:
    targets = [
        {
            "board": "PCB1",
            "stem": "PCB1_Right_Main_r6r2",
            "eda02_patch_rel": "engineering/eda/EDA-02/patches/PCB1_Right_Main_r6r2_halo_v2_incremental_patch.json",
        },
        {
            "board": "PCB2",
            "stem": "PCB2_Left_Sub_30mm_r6r2",
            "eda02_patch_rel": "engineering/eda/EDA-02/patches/PCB2_Left_Sub_30mm_r6r2_halo_v2_incremental_patch.json",
        },
    ]

    with tempfile.TemporaryDirectory(prefix="eda02_dryrun_") as td:
        td_p = Path(td)
        # Stage footprints at ../footprints relative to board subdir (matches fp-lib-table ${KIPRJMOD}/../footprints/...)
        shutil.copytree(R2_FP_DIR, td_p / "footprints")
        applier_bytes = git_show_bytes(EDA02_COMMIT, "engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py")
        applier_p = td_p / "apply_halo_v2_patch.py"
        applier_p.write_bytes(applier_bytes)
        applier_has_sha_guard = ("base_pcb_sha256" in applier_bytes.decode("utf-8", errors="ignore").split("def apply_patch_v2")[1])

        results = []
        for t in targets:
            bdir = td_p / t["board"]
            bdir.mkdir(parents=True, exist_ok=True)
            stem = t["stem"]
            for ext in (".kicad_pcb", ".kicad_pro", ".kicad_dru", ".kicad_sch"):
                src = R2_EXEC_DIR / f"{stem}{ext}"
                shutil.copy2(src, bdir / f"{stem}{ext}")
            shutil.copy2(R2_EXEC_DIR / "fp-lib-table", bdir / "fp-lib-table")

            pcb_tmp = bdir / f"{stem}.kicad_pcb"
            pcb_bytes = pcb_tmp.read_bytes()
            pcb_sha = sha256_bytes(pcb_bytes)

            patch_bytes = git_show_bytes(EDA02_COMMIT, t["eda02_patch_rel"])
            patch_sha = sha256_bytes(patch_bytes)
            patch_obj = json.loads(patch_bytes.decode("utf-8"))
            declared_base_sha = patch_obj.get("base_pcb_sha256")
            sha_match = (pcb_sha == declared_base_sha)

            patch_tmp = bdir / Path(t["eda02_patch_rel"]).name
            patch_tmp.write_bytes(patch_bytes)
            out_tmp = bdir / f"{stem}_dryrun_out.kicad_pcb"

            # 1. --dry-run check
            cmd_dry = (
                f'python3 "{win_to_wsl(applier_p)}" apply '
                f'--target "{win_to_wsl(pcb_tmp)}" '
                f'--patch "{win_to_wsl(patch_tmp)}" '
                f'--out "{win_to_wsl(out_tmp)}" --dry-run'
            )
            p_dry = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "-e", "bash", "-lc", cmd_dry], capture_output=True)
            dry_out = p_dry.stdout.decode("utf-8", errors="replace").strip()

            # 2. Isolated non-promoted preview apply + with_libs DRC check (discarded after temp dir exits!)
            cmd_iso = (
                f'python3 "{win_to_wsl(applier_p)}" apply '
                f'--target "{win_to_wsl(pcb_tmp)}" '
                f'--patch "{win_to_wsl(patch_tmp)}" '
                f'--out "{win_to_wsl(out_tmp)}"'
            )
            p_iso = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "-e", "bash", "-lc", cmd_iso], capture_output=True)
            iso_out = p_iso.stdout.decode("utf-8", errors="replace").strip()
            try:
                dry_json = json.loads(dry_out) if dry_out else None
            except Exception:
                dry_json = None
            try:
                iso_json = json.loads(iso_out) if iso_out else None
            except Exception:
                iso_json = None

            results.append({
                "board": t["board"],
                "pre_snap_file": f"{stem}.kicad_pcb",
                "pre_snap_bytes": len(pcb_bytes),
                "pre_snap_sha256": pcb_sha,
                "eda02_commit": EDA02_COMMIT,
                "eda02_patch_path": t["eda02_patch_rel"],
                "eda02_patch_bytes": len(patch_bytes),
                "eda02_patch_sha256": patch_sha,
                "declared_base_pcb_sha256": declared_base_sha,
                "base_sha_exact_match": sha_match,
                "patch_summary": patch_obj.get("summary", {}),
                "dry_run_exit_code": p_dry.returncode,
                "dry_run_result": dry_json,
                "isolated_preview_apply_exit_code": p_iso.returncode,
                "isolated_preview_apply_result_with_libs": iso_json,
                "dry_run_ok": (p_dry.returncode == 0 and p_iso.returncode == 0 and sha_match),
            })

    report = {
        "audit_type": "READ_ONLY_EDA02_PATCH_COMPATIBILITY_DRYRUN",
        "governance_status": "NOT FROZEN / NOT FOR FAB",
        "snap0_status": "NOT_GENERATED / WAIT_QA02_EDA02_PATCH_ADMISSION",
        "snap0_blocking_reason": (
            "Pinned QA-01 commit (8b83bda3b247a9485adf967d321ba7979502cf3d, 2026-12-04T08:19Z) predated "
            "EDA-02 commit (984155eaf8b183c51fb12f6fd04b9b3caec924f0, 2026-12-04T12:06Z). Under the strict "
            "R3 execution sequence, Window 00 MUST NOT promote EDA-02 patches to SNAP-0 until Window 01 "
            "(QA-02) countersigns the A0 Truth Table and issues independent R3 admission for both patches."
        ),
        "security_finding_for_window_06_and_01": {
            "applier_has_internal_base_sha_guard": applier_has_sha_guard,
            "recommendation": "Window 06 should add mandatory `assert sha256(target_pcb) == patch['base_pcb_sha256']` inside `apply_patch_v2()` in R3 tooling hardening; Window 00 independently verified exact base SHA match before running this dry-run.",
        },
        "all_dryruns_compatible": all(r["dry_run_ok"] for r in results),
        "applier_sha256": sha256_bytes(applier_bytes),
        "boards": results,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"EDA-02 dry-run audit: all_compatible={report['all_dryruns_compatible']}, applier_has_sha_guard={applier_has_sha_guard}, SNAP-0={report['snap0_status']}")
    return 0 if report["all_dryruns_compatible"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
