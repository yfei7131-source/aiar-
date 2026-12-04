#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01) — Deterministic & Adversarial Admission Test Suite (`test_patch_engine_v3_admission.py`).

Self-verification suite delivered to `01_QA` (`QA-02`) for independent Phase A / IC01-1 admission verification
of `halo_patch_engine_v3.py` (`v3.1.0-ic01`) and `apply_halo_v2_patch.py`.
GOVERNANCE NOTE: Passing this suite is `06_EDA` pre-submission evidence ONLY — `06_EDA` NEVER self-signs
`QA_ADMISSION.json`; independent sign-off belongs exclusively to `01_QA`.

Executes 13 real native KiCad 9.0.9 (`ZONE_FILLER` + `kicad-cli pcb drc --schematic-parity --severity-exclusions`) tests:
  T1.  CLI `--pcb` + `--dry-run` (no `--out` required) compatibility (`rc=2`, `NOT_RUN`, `qa_admission_self_signed=False`).
  T2.  Positive atomic apply on valid 6L board with schematic + libraries (`rc=0`, `PASS`, pre/post refill SHA, normalized diff, net ledger).
  T3.  Tampered target `.kicad_pcb` SHA-256 -> immediate rejection (`rc=1`, `TARGET_PCB_SHA256_MISMATCH`, zero bytes written).
  T4.  Tampered associated `.kicad_sch` SHA-256 -> immediate rejection (`rc=1`, `TARGET_MANIFEST_MISMATCH`, zero bytes written).
  T5.  Missing `.kicad_sch` preventing `--schematic-parity` -> explicit `BLOCKED` (`rc=3`, never substitutes plain DRC).
  T6.  Tampered `.kicad_dru` rule relaxation -> immediate rejection (`rc=1`, `TARGET_MANIFEST_MISMATCH`).
  T7.  Injected DRC error/short -> atomic rollback (`rc=1`, `GATE2_NEW_DRC_ERRORS`, output untouched).
  T8.  Injected new DRC warning (`track_dangling` stub) -> atomic rollback (`rc=1`, `GATE3_NEW_DRC_WARNINGS`, output untouched).
  T9.  Injected unauthorized legacy rip-up & blind/buried via -> immediate rejection (`rc=1`).
  T10. Authorized rip-up causing unconnected regression -> atomic rollback (`rc=1`, `GATE4_UNCONNECTED_REGRESSION`, output untouched).
  T11. Candidate mutation audit (`verify`): footprint move, pad-net tampering, and forbidden `008004` passive -> rejected by Gate 6/7/8.
  T12. `01_QA` bit-for-bit canonical `netlist_sha256` alignment (`PCB1 = 3e478a9e...`) + `--whitelist-nets` out-of-whitelist rejection (`GATE5`).
  T13. Strict SI/PI thin-power daisy-chain guard (`--strict-sipi`) & `05_SCM` process via-in-pad / `0.40 mm` ring guard (`--enforce-process-rules`).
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

# Exact canonical netlist SHA-256 published by 01_QA in A_EDA02_ADMISSION_AND_REPLAY_AUDIT.json (agent/qa-02 @ 90aae2d8)
QA02_PCB1_CANONICAL_NETLIST_SHA256 = "3e478a9e3cc01282dd0c26bb3d659804edc4d2c05ea83f463298d40889b76691"

sys.path.insert(0, str(TOOLS_DIR))
import halo_patch_engine_v3 as hp3  # noqa: E402


def run_cli(script: Path, args: list[str]) -> tuple[int, dict]:
    cp = subprocess.run([sys.executable, str(script)] + args, capture_output=True, text=True)
    # Strip any wxWidgets Debug lines before first '{'
    raw = cp.stdout
    idx = raw.find("{")
    try:
        payload = json.loads(raw[idx:]) if idx >= 0 else {"raw_stdout": raw, "raw_stderr": cp.stderr}
    except Exception:
        payload = {"raw_stdout": cp.stdout, "raw_stderr": cp.stderr}
    return cp.returncode, payload


def main() -> int:
    results = []
    with tempfile.TemporaryDirectory(prefix="eda03_ic01_qa_adm_") as td:
        tdp = Path(td)
        with zipfile.ZipFile(R2_ZIP, "r") as zf:
            zf.extractall(tdp / "r2")

        hw_root = tdp / "r2" / "01_hardware_kicad"
        kproj = hw_root / "kicad_project"
        exec_pcb2 = tdp / "r2/06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        shutil.copy2(exec_pcb2, kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb")
        target_pcb = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
        pcb1_target = kproj / "PCB1_Right_Main_r6r2.kicad_pcb"

        # Clean 1-zone solid GND pour candidate on In4.Cu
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
        ok1 = (
            rc1 == 2
            and rep1.get("status") == "NOT_RUN"
            and rep1.get("manifest_verified") is True
            and rep1.get("qa_admission_self_signed") is False
            and rep1["baseline_drc"]["warnings"] == 59
        )
        results.append({"test_id": "T1_CLI_PCB_ALIAS_DRY_RUN", "passed": ok1, "exit_code": rc1, "observed": rep1.get("status"), "baseline_warnings": rep1.get("baseline_drc", {}).get("warnings")})

        # T2: Positive atomic apply via `--target`
        out_clean = tdp / "out_ok" / "PCB2_patched.kicad_pcb"
        rc2, rep2 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(valid_patch), "--out", str(out_clean)])
        ok2 = (
            rc2 == 0
            and rep2.get("status") == "PASS"
            and rep2.get("qa_admission_self_signed") is False
            and out_clean.exists()
            and rep2["hashes"]["cand_pre_refill_sha256"] != rep2["hashes"]["cand_post_refill_sha256"]
            and rep2["drc_after_err_short_warn_unconn"][0] == 0
            and rep2["drc_after_err_short_warn_unconn"][2] == 59
            and rep2["drc_after_err_short_warn_unconn"][3] <= 72
            and rep2["drc_normalized_diff"]["delta_by_bucket"]["exclusion"]["delta"] == 0
            and rep2["drc_normalized_diff"]["delta_by_bucket"]["warning"]["new_instances"] == 0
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

        # T7: Injected DRC error / short -> atomic rollback
        bad_err_patch = tdp / "bad_err_patch.json"
        pd7 = json.loads(valid_patch.read_text(encoding="utf-8"))
        pd7["added_tracks"].append({"net": "GND", "layer": "F.Cu", "width_mm": 0.04, "x1": 0.02, "y1": 0.02, "x2": 2.0, "y2": 0.02})
        bad_err_patch.write_text(json.dumps(pd7), encoding="utf-8")
        out_t7 = tdp / "out_t7.kicad_pcb"
        rc7, rep7 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(bad_err_patch), "--out", str(out_t7)])
        ok7 = (rc7 == 1 and rep7.get("rolled_back") is True and any("GATE2_NEW_DRC_ERRORS" in g for g in rep7.get("failed_gates", [])) and not out_t7.exists())
        results.append({"test_id": "T7_INJECTED_DRC_ERROR_ROLLED_BACK", "passed": ok7, "exit_code": rc7, "failed_gates": rep7.get("failed_gates")})

        # T8: Injected new DRC warning (floating `track_dangling` stub) -> atomic rollback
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

        # T10: Signed rip-up that causes an unconnected regression (removes a live net's tracks without re-routing) -> GATE4 rollback!
        b_orig = pcbnew.LoadBoard(str(target_pcb))
        # Pick a connected non-power signal net with tracks on PCB2 and remove ALL its tracks under a signed test whitelist
        net_tracks: dict[str, list[dict]] = {}
        for tr in b_orig.GetTracks():
            if tr.GetClass() == "PCB_TRACK":
                nn = tr.GetNetname()
                if nn and nn not in ("GND", "VSYS", "VBUS_5V", "3V3"):
                    s, e = tr.GetStart(), tr.GetEnd()
                    net_tracks.setdefault(nn, []).append({
                        "net": nn,
                        "layer": b_orig.GetLayerName(tr.GetLayer()),
                        "width_mm": round(pcbnew.ToMM(tr.GetWidth()), 4),
                        "x1": round(pcbnew.ToMM(s.x), 4),
                        "y1": round(pcbnew.ToMM(s.y), 4),
                        "x2": round(pcbnew.ToMM(e.x), 4),
                        "y2": round(pcbnew.ToMM(e.y), 4),
                    })
        victim_net = sorted(net_tracks.keys(), key=lambda k: -len(net_tracks[k]))[0]
        reg_patch = tdp / "unconn_regress_patch.json"
        pd10 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd10["added_zones"] = []
        pd10["added_tracks"] = []
        pd10["authorized_ripup_whitelist"] = {
            "approval_id": "TEST_WL_UNCONN_REGRESS",
            "approved_by": "TEST_HARNESS",
            "authorized_tracks": net_tracks[victim_net],
            "authorized_vias": [],
        }
        pd10["removed_whitelisted_tracks"] = net_tracks[victim_net]
        reg_patch.write_text(json.dumps(pd10), encoding="utf-8")
        out_t10 = tdp / "out_t10.kicad_pcb"
        rc10, rep10 = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(reg_patch), "--out", str(out_t10)])
        ok10 = (
            rc10 == 1
            and rep10.get("rolled_back") is True
            and any("GATE4_UNCONNECTED_REGRESSION" in g for g in rep10.get("failed_gates", []))
            and not out_t10.exists()
        )
        results.append({
            "test_id": "T10_UNCONNECTED_REGRESSION_ROLLED_BACK",
            "passed": ok10,
            "exit_code": rc10,
            "victim_net": victim_net,
            "drc_before": rep10.get("drc_before_err_short_warn_unconn"),
            "drc_after": rep10.get("drc_after_err_short_warn_unconn"),
            "failed_gates": rep10.get("failed_gates"),
        })

        # T11: Independent candidate `verify` detects footprint move, pad-net mutation, AND forbidden `008004` passive
        cand_mut = tdp / "PCB2_mutated_fp_net_008004.kicad_pcb"
        bm = pcbnew.LoadBoard(str(target_pcb))
        fps = sorted(bm.GetFootprints(), key=lambda f: f.GetReference())
        # (a) Move first footprint by +0.50mm
        p0 = fps[0].GetPosition()
        fps[0].SetPosition(pcbnew.VECTOR2I(p0.x + pcbnew.FromMM(0.5), p0.y))
        # (b) Change second footprint value to forbidden 008004 token
        fps[1].SetValue("100nF_008004_FORBIDDEN")
        # (c) Reassign pad 1 of third footprint to a different net
        alt_net = bm.FindNet("3V3")
        for pad in fps[2].Pads():
            if pad.GetNetname() != "3V3":
                pad.SetNet(alt_net)
                break
        pcbnew.SaveBoard(str(cand_mut), bm)
        rc11, rep11 = run_cli(V3_CLI, ["verify", "--base", str(target_pcb), "--candidate", str(cand_mut), "--lib-root", str(hw_root)])
        fg11 = rep11.get("failed_gates", [])
        ok11 = (
            rc11 == 1
            and any("GATE6_RULES_FOOTPRINTS_OR_KEEPOUTS_CHANGED" in g for g in fg11)
            and any("GATE7_NETLIST_PARITY_CHANGED" in g and "qa_nl_ok=False" in g for g in fg11)
            and any("GATE8_FORBIDDEN_008004_PASSIVE" in g for g in fg11)
        )
        results.append({
            "test_id": "T11_FP_MOVE_PADNET_AND_008004_DETECTED",
            "passed": ok11,
            "exit_code": rc11,
            "failed_gates": fg11,
        })

        # T12: Bit-for-bit `01_QA` canonical `netlist_sha256` alignment on PCB1 + `--whitelist-nets` enforcement
        b_pcb1 = pcbnew.LoadBoard(str(pcb1_target))
        pcb1_manifest = hp3.build_target_manifest(pcb1_target, b_pcb1, explicit_lib_root=hw_root)
        qa_hash_match = pcb1_manifest["qa_admission_target_hashes"]["netlist_sha256"] == QA02_PCB1_CANONICAL_NETLIST_SHA256
        out_t12 = tdp / "out_t12.kicad_pcb"
        # Apply valid_patch (which adds GND zone) with --whitelist-nets 3V3 -> must reject via GATE5?
        # Note: valid_patch touches GND via zone; let's add a tiny valid GND track to test track/via whitelist enforcement!
        wl_patch = tdp / "wl_out_patch.json"
        pd12 = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd12["added_tracks"] = [{"net": "GND", "layer": "In4.Cu", "width_mm": 0.20, "x1": 14.0, "y1": 3.5, "x2": 15.0, "y2": 3.5}]
        wl_patch.write_text(json.dumps(pd12), encoding="utf-8")
        rc12, rep12 = run_cli(
            V3_CLI,
            ["apply", "--target", str(target_pcb), "--patch", str(wl_patch), "--out", str(out_t12), "--whitelist-nets", "3V3"],
        )
        ok12 = (
            qa_hash_match
            and rc12 == 1
            and rep12.get("rolled_back") is True
            and any("GATE5_UNAUTHORIZED_COPPER_MUTATION" in g and "out_wl=['GND']" in g for g in rep12.get("failed_gates", []))
            and not out_t12.exists()
        )
        results.append({
            "test_id": "T12_QA02_CANONICAL_HASH_AND_WHITELIST_GATE",
            "passed": ok12,
            "pcb1_qa02_netlist_sha_exact_match": qa_hash_match,
            "pcb1_computed_netlist_sha256": pcb1_manifest["qa_admission_target_hashes"]["netlist_sha256"],
            "whitelist_exit_code": rc12,
            "failed_gates": rep12.get("failed_gates"),
        })

        # T13: Strict SI/PI thin-power daisy-chain guard + 05_SCM process via-in-pad & 0.40mm ring guard
        thin_pwr_patch = tdp / "thin_pwr_patch.json"
        pd13a = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        # Add 3.5mm of 0.10mm thin GND trace inside the In4.Cu GND zone (so DRC errors=0, warnings=0, but SI/PI thin-daisy FAILS!)
        pd13a["added_tracks"] = [{"net": "GND", "layer": "In4.Cu", "width_mm": 0.10, "x1": 10.0, "y1": 3.5, "x2": 13.5, "y2": 3.5}]
        thin_pwr_patch.write_text(json.dumps(pd13a), encoding="utf-8")
        out_t13a = tdp / "out_t13a.kicad_pcb"
        rc13a, rep13a = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(thin_pwr_patch), "--out", str(out_t13a), "--strict-sipi"])

        # Find an SMD GND pad on PCB2 and inject a 0.35/0.20mm via directly on that SMD pad
        smd_gnd_xy = None
        for fp in b_orig.GetFootprints():
            for pad in fp.Pads():
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and pad.GetNetname() == "GND":
                    pos = pad.GetPosition()
                    smd_gnd_xy = (round(pcbnew.ToMM(pos.x), 4), round(pcbnew.ToMM(pos.y), 4))
                    break
            if smd_gnd_xy:
                break
        vip_patch = tdp / "vip_patch.json"
        pd13b = copy.deepcopy(json.loads(valid_patch.read_text(encoding="utf-8")))
        pd13b["added_vias"] = [{"net": "GND", "via_type": int(pcbnew.VIATYPE_THROUGH), "top_layer": "F.Cu", "bot_layer": "B.Cu", "x": smd_gnd_xy[0], "y": smd_gnd_xy[1], "diameter_mm": 0.35, "drill_mm": 0.20}]
        vip_patch.write_text(json.dumps(pd13b), encoding="utf-8")
        out_t13b = tdp / "out_t13b.kicad_pcb"
        rc13b, rep13b = run_cli(V3_CLI, ["apply", "--target", str(target_pcb), "--patch", str(vip_patch), "--out", str(out_t13b), "--enforce-process-rules"])

        ok13 = (
            rc13a == 1
            and any("GATE8_THIN_POWER_DAISY_CHAIN" in g for g in rep13a.get("failed_gates", []))
            and not out_t13a.exists()
            and rc13b == 1
            and any("GATE8_NEW_VIA_IN_PAD_FORBIDDEN" in g for g in rep13b.get("failed_gates", []))
            and any("GATE8_VIA_BELOW_PROCESS_MIN" in g for g in rep13b.get("failed_gates", []))
            and not out_t13b.exists()
        )
        results.append({
            "test_id": "T13_STRICT_SIPI_AND_SCM_PROCESS_GUARDS",
            "passed": ok13,
            "thin_power_failed_gates": rep13a.get("failed_gates"),
            "via_in_pad_failed_gates": rep13b.get("failed_gates"),
        })

    all_passed = all(r["passed"] for r in results)
    summary = {
        "suite": "EDA-03_IC01_PatchEngineV3_01QA_AdmissionSuite",
        "engine_version": hp3.ENGINE_VERSION,
        "qa_admission_self_signed": False,
        "requires_independent_01_qa_signoff": True,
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
