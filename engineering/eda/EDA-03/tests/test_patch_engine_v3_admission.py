#!/usr/bin/env python3
"""
ZYD HALO EDA-03 — Deterministic & Adversarial Admission Test Suite (`test_patch_engine_v3_admission.py`).

Entrypoint delivered to `01_QA` (`QA-02`) for independent Phase A admission verification of
`halo_patch_engine_v3.py` and the unified `apply_halo_v2_patch.py` CLI wrapper.

Executes 9 real native KiCad 9.0.9 (`ZONE_FILLER` + `kicad-cli pcb drc --schematic-parity`) tests:
  T1. CLI `--pcb` + `--dry-run` (no `--out` required) compatibility check (`rc=2`, `NOT_RUN`).
  T2. Positive atomic apply on valid 6L board with schematic + libraries (`rc=0`, `PASS`, pre/post refill SHA recorded, per-net ledger emitted).
  T3. Tampered target `.kicad_pcb` SHA-256 -> immediate rejection (`rc=1`, `TARGET_PCB_SHA256_MISMATCH`, no output written).
  T4. Tampered associated `.kicad_sch` SHA-256 -> immediate rejection (`rc=1`, `TARGET_MANIFEST_MISMATCH`, no output written).
  T5. Missing `.kicad_sch` preventing `--schematic-parity` -> explicit `BLOCKED` (`rc=3`, `MISSING_SCHEMATIC_PARITY_BLOCKED`, never falls back to plain DRC).
  T6. Tampered `.kicad_dru` rule relaxation -> immediate rejection (`rc=1`, `TARGET_MANIFEST_MISMATCH`).
  T7. Injected clearance/short DRC violation in patch -> atomic rollback (`rc=1`, `GATE1/GATE2`, output untouched).
  T8. Injected new DRC warning (`track_dangling` stub) -> atomic rollback (`rc=1`, `GATE3_NEW_DRC_WARNINGS`, output untouched).
  T9. Injected unauthorized legacy copper removal & blind/buried via without process approval -> immediate rejection (`rc=1`, `RIPUP_WITHOUT_SIGNED_WHITELIST` & `UNAUTHORIZED_BLIND_BURIED_VIA`).
"""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pcbnew

EDA03_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = EDA03_ROOT / "tools"
V2_CLI = EDA03_ROOT.parent / "EDA-02" / "scripts" / "apply_halo_v2_patch.py"
V3_CLI = TOOLS_DIR / "halo_patch_engine_v3.py"
REPO_ROOT = EDA03_ROOT.parents[2]
R2_ZIP = REPO_ROOT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"

sys.path.insert(0, str(TOOLS_DIR))
import halo_patch_engine_v3 as hp3  # noqa: E402


def run_cli(script: Path, args: list[str]) -> tuple[int, dict]:
    cp = subprocess.run([sys.executable, str(script)] + args, capture_output=True, text=True)
    try:
        payload = json.loads(cp.stdout)
    except Exception:
        payload = {"raw_stdout": cp.stdout, "raw_stderr": cp.stderr}
    return cp.returncode, payload


def main() -> int:
    results = []
    with tempfile.TemporaryDirectory(prefix="eda03_qa_adm_") as td:
        tdp = Path(td)
        with zipfile.ZipFile(R2_ZIP, "r") as zf:
            zf.extractall(tdp / "r2")

        hw_root = tdp / "r2" / "01_hardware_kicad"
        kproj = hw_root / "kicad_project"
        # Use PCB3 (smallest real R2 6L board with full schematic + libraries: 41 KB, 4 warnings, 0 errors)
        # PLUS verify real unconnected closure on PCB2 Variant A!
        exec_pcb2 = tdp / "r2/06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        shutil.copy2(exec_pcb2, kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb")
        target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"

        # Build a clean 1-zone solid GND pour candidate on In4.Cu to test real zone refill + unconnected reduction
        clean_after = tdp / "PCB2_clean_after.kicad_pcb"
        b = pcbnew.LoadBoard(str(target_pcb))
        ni_gnd = b.FindNet("GND")
        z = pcbnew.ZONE(b)
        z.SetNet(ni_gnd)
        z.SetLayer(b.GetLayerID("In4.Cu"))
        z.SetZoneName("TEST_GND_IN4")
        z.SetLocalClearance(pcbnew.FromMM(0.14))
        z.SetMinThickness(pcbnew.FromMM(0.10))
        z.SetAssignedPriority(1)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline()
        o.NewOutline()
        for px, py in [(0.35, 0.35), (29.65, 0.35), (29.65, 7.05), (0.35, 7.05)]:
            o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        b.Add(z)
        pcbnew.SaveBoard(str(clean_after), b)

        valid_patch = tdp / "valid_v3_patch.json"
        hp3.export_patch_v3(target_pcb, clean_after, valid_patch, "QA_ADMISSION_CLEAN_TEST", explicit_lib_root=hw_root)

        # T1: Unified CLI `--pcb` + `--dry-run` without `--out` on `apply_halo_v2_patch.py`
        rc1, rep1 = run_cli(V2_CLI, ["apply", "--pcb", str(target_pcb), "--patch", str(valid_patch), "--dry-run"])
        ok1 = (rc1 == 2 and rep1.get("status") == "NOT_RUN" and rep1.get("manifest_verified") is True and rep1["baseline_drc"]["warnings"] == 59)
        results.append({"test_id": "T1_CLI_PCB_ALIAS_DRY_RUN", "passed": ok1, "exit_code": rc1, "observed": rep1.get("status"), "baseline_warnings": rep1.get("baseline_drc", {}).get("warnings")})

        # T2: Positive atomic apply via `--target`
        out_clean = tdp / "out_ok" / "PCB2_patched.kicad_pcb"
        rc2, rep2 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--out", str(out_clean)])
        ok2 = (
            rc2 == 0
            and rep2.get("status") == "PASS"
            and out_clean.exists()
            and rep2["hashes"]["cand_pre_refill_sha256"] != rep2["hashes"]["cand_post_refill_sha256"]
            and rep2["drc_after_err_short_warn_unconn"][0] == 0
            and rep2["drc_after_err_short_warn_unconn"][2] == 59
            and rep2["drc_after_err_short_warn_unconn"][3] <= 72
            and len(rep2.get("net_ledger", [])) >= 1
        )
        results.append({
            "test_id": "T2_POSITIVE_ATOMIC_APPLY",
            "passed": ok2,
            "exit_code": rc2,
            "drc_before": rep2.get("drc_before_err_short_warn_unconn"),
            "drc_after": rep2.get("drc_after_err_short_warn_unconn"),
            "pre_vs_post_refill_distinct": rep2.get("hashes", {}).get("cand_pre_refill_sha256") != rep2.get("hashes", {}).get("cand_post_refill_sha256"),
        })

        # T3: Tampered target `.kicad_pcb` SHA-256
        tampered_dir = tdp / "tampered_pcb"
        shutil.copytree(kproj, tampered_dir)
        t_pcb = tampered_dir / target_pcb.name
        t_pcb.write_bytes(t_pcb.read_bytes() + b"\n")
        out_t3 = tdp / "out_t3.kicad_pcb"
        rc3, rep3 = run_cli(V3_CLI, ["apply", "--pcb", str(t_pcb), "--patch", str(valid_patch), "--out", str(out_t3), "--lib-root", str(hw_root)])
        ok3 = (rc3 == 1 and rep3.get("failure_code") == "TARGET_PCB_SHA256_MISMATCH" and not out_t3.exists())
        results.append({"test_id": "T3_TAMPERED_PCB_SHA_REJECTED", "passed": ok3, "exit_code": rc3, "failure_code": rep3.get("failure_code")})

        # T4: Tampered `.kicad_sch` SHA-256
        tampered_sch_dir = tdp / "tampered_sch"
        shutil.copytree(kproj, tampered_sch_dir)
        (tampered_sch_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").write_bytes((tampered_sch_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").read_bytes() + b"\n")
        out_t4 = tdp / "out_t4.kicad_pcb"
        rc4, rep4 = run_cli(V3_CLI, ["apply", "--target", str(tampered_sch_dir / target_pcb.name), "--patch", str(valid_patch), "--out", str(out_t4), "--lib-root", str(hw_root)])
        ok4 = (rc4 == 1 and rep4.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_t4.exists())
        results.append({"test_id": "T4_TAMPERED_SCH_SHA_REJECTED", "passed": ok4, "exit_code": rc4, "failure_code": rep4.get("failure_code")})

        # T5: Missing `.kicad_sch` -> explicit `BLOCKED` (exit_code=3)
        missing_sch_dir = tdp / "missing_sch"
        shutil.copytree(kproj, missing_sch_dir)
        (missing_sch_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").unlink()
        out_t5 = tdp / "out_t5.kicad_pcb"
        rc5, rep5 = run_cli(V3_CLI, ["apply", "--target", str(missing_sch_dir / target_pcb.name), "--patch", str(valid_patch), "--out", str(out_t5), "--lib-root", str(hw_root)])
        ok5 = (rc5 == 3 and rep5.get("status") == "BLOCKED" and rep5.get("failure_code") == "MISSING_SCHEMATIC_PARITY_BLOCKED" and not out_t5.exists())
        results.append({"test_id": "T5_MISSING_SCH_EXPLICIT_BLOCKED", "passed": ok5, "exit_code": rc5, "failure_code": rep5.get("failure_code")})

        # T6: Tampered `.kicad_dru` rule relaxation -> immediate rejection
        tampered_dru_dir = tdp / "tampered_dru"
        shutil.copytree(kproj, tampered_dru_dir)
        dru_f = tampered_dru_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_dru"
        dru_f.write_text(dru_f.read_text(encoding="utf-8").replace("0.09mm", "0.05mm"), encoding="utf-8")
        out_t6 = tdp / "out_t6.kicad_pcb"
        rc6, rep6 = run_cli(V3_CLI, ["apply", "--target", str(tampered_dru_dir / target_pcb.name), "--patch", str(valid_patch), "--out", str(out_t6), "--lib-root", str(hw_root)])
        ok6 = (rc6 == 1 and rep6.get("failure_code") == "TARGET_MANIFEST_MISMATCH" and not out_t6.exists())
        results.append({"test_id": "T6_TAMPERED_DRU_REJECTED", "passed": ok6, "exit_code": rc6, "failure_code": rep6.get("failure_code")})

        # T7: Injected DRC error / short (0.04mm illegal width + edge violation) -> atomic rollback
        bad_err_patch = tdp / "bad_err_patch.json"
        pd7 = json.loads(valid_patch.read_text(encoding="utf-8"))
        pd7["added_tracks"].append({"net": "GND", "layer": "F.Cu", "width_mm": 0.04, "x1": 0.02, "y1": 0.02, "x2": 2.0, "y2": 0.02})
        bad_err_patch.write_text(json.dumps(pd7), encoding="utf-8")
        out_t7 = tdp / "out_t7.kicad_pcb"
        rc7, rep7 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(bad_err_patch), "--out", str(out_t7)])
        ok7 = (rc7 == 1 and rep7.get("rolled_back") is True and any("GATE2_NEW_DRC_ERRORS" in g for g in rep7.get("failed_gates", [])) and not out_t7.exists())
        results.append({"test_id": "T7_INJECTED_DRC_ERROR_ROLLED_BACK", "passed": ok7, "exit_code": rc7, "failed_gates": rep7.get("failed_gates")})

        # T8: Injected new DRC warning (floating `track_dangling` stub in open space) -> atomic rollback
        bad_warn_patch = tdp / "bad_warn_patch.json"
        pd8 = json.loads(valid_patch.read_text(encoding="utf-8"))
        pd8["added_zones"] = []
        pd8["added_tracks"] = [{"net": "3V3", "layer": "In2.Cu", "width_mm": 0.12, "x1": 14.0, "y1": 3.5, "x2": 15.5, "y2": 3.5}]
        bad_warn_patch.write_text(json.dumps(pd8), encoding="utf-8")
        out_t8 = tdp / "out_t8.kicad_pcb"
        rc8, rep8 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(bad_warn_patch), "--out", str(out_t8)])
        ok8 = (rc8 == 1 and rep8.get("rolled_back") is True and any("GATE3_NEW_DRC_WARNINGS" in g for g in rep8.get("failed_gates", [])) and not out_t8.exists())
        results.append({"test_id": "T8_INJECTED_NEW_WARNING_ROLLED_BACK", "passed": ok8, "exit_code": rc8, "failed_gates": rep8.get("failed_gates")})

        # T9: Unauthorized legacy rip-up & unauthorized blind/buried via -> immediate rejection
        unauth_rip_patch = tdp / "unauth_rip.json"
        pd9 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd9["removed_whitelisted_tracks"] = [{"net": "3V3", "layer": "F.Cu", "width_mm": 0.2, "x1": 1.0, "y1": 1.0, "x2": 2.0, "y2": 1.0}]
        unauth_rip_patch.write_text(json.dumps(pd9), encoding="utf-8")
        rc9a, rep9a = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(unauth_rip_patch), "--out", str(tdp / "out_9a.kicad_pcb")])

        unauth_bb_patch = tdp / "unauth_bb.json"
        pd9b = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd9b["added_vias"] = [{"net": "GND", "via_type": int(pcbnew.VIATYPE_BLIND_BURIED), "top_layer": "F.Cu", "bot_layer": "In1.Cu", "x": 15.0, "y": 3.5, "diameter_mm": 0.35, "drill_mm": 0.20}]
        unauth_bb_patch.write_text(json.dumps(pd9b), encoding="utf-8")
        rc9b, rep9b = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(unauth_bb_patch), "--out", str(tdp / "out_9b.kicad_pcb")])

        ok9 = (
            rc9a == 1 and rep9a.get("failure_code") == "RIPUP_WITHOUT_SIGNED_WHITELIST"
            and rc9b == 1 and rep9b.get("failure_code") == "UNAUTHORIZED_BLIND_BURIED_VIA"
        )
        results.append({
            "test_id": "T9_UNAUTHORIZED_RIPUP_AND_BBVIA_REJECTED",
            "passed": ok9,
            "ripup_code": rep9a.get("failure_code"),
            "bbvia_code": rep9b.get("failure_code"),
        })

    all_passed = all(r["passed"] for r in results)
    summary = {
        "suite": "EDA-03_PatchEngineV3_01QA_AdmissionSuite",
        "overall_status": "PASS" if all_passed else "FAIL",
        "passed_count": sum(1 for r in results if r["passed"]),
        "total_count": len(results),
        "results": results,
    }
    out_evid = EDA03_ROOT / "evidence" / "phase_a_patch_engine_v3_qa_admission.json"
    out_evid.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
