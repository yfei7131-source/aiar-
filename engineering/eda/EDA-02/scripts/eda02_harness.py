#!/usr/bin/env python3
"""
ZYD HALO EDA-02 — T03 Three-Tier Verification, Locked-Copper Guard & IPC-D-356 Physical Audit Harness.

Runs inside WSL KiCad 9.0.9 Python (`python3 eda02_harness.py ...`):
  1. Forces copper zone refill via `pcbnew.ZONE_FILLER` BEFORE native KiCad 9.0.9 DRC
     (plus preserves exact .kicad_pro / .kicad_dru sidecar bytes, since KiCad 9.0.9
     kicad-cli lacks --refill-zones and SaveBoard expands .kicad_pro).
  2. Computes exact `locked_copper_mutated_count` against baseline_locked PCB
     (any non-whitelist baseline track or via deleted, narrowed, or moved -> counted!).
  3. Invokes QA-01 (`zyd_qa`) `diff_pcb_pair` + `diff_rules`.
  4. Exports platform-neutral Gerber + Excellon Drill + IPC-D-356 physical netlist
     and cross-audits IPC-D-356 pad/net continuity & physical integrity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pcbnew


def sha256_file(p: Path) -> Optional[str]:
    if not p.exists():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _track_sig(b: pcbnew.BOARD, t: Any) -> Tuple[Any, ...]:
    s, e = t.GetStart(), t.GetEnd()
    p1 = (round(pcbnew.ToMM(s.x), 4), round(pcbnew.ToMM(s.y), 4))
    p2 = (round(pcbnew.ToMM(e.x), 4), round(pcbnew.ToMM(e.y), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (t.GetNetname(), b.GetLayerName(t.GetLayer()), round(pcbnew.ToMM(t.GetWidth()), 4), p1, p2)


def _via_sig(v: Any) -> Tuple[Any, ...]:
    p = v.GetPosition()
    return (
        v.GetNetname(),
        round(pcbnew.ToMM(p.x), 4),
        round(pcbnew.ToMM(p.y), 4),
        round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4),
        round(pcbnew.ToMM(v.GetDrill()), 4),
    )


def force_refill_zones_kicad9(pcb_path: Path, base_pcb_for_sidecars: Optional[Path] = None) -> Dict[str, Any]:
    """
    Refill all zones natively using KiCad 9.0.9 ZONE_FILLER ONLY on a verified ephemeral isolated
    tempdir copy outside all repositories and Git worktrees (`V320-PATH-01` & `V320-API-03`).
    """
    _v3_dir = Path(__file__).resolve().parents[2] / "EDA-03" / "tools"
    if str(_v3_dir) not in sys.path:
        sys.path.insert(0, str(_v3_dir))
    import halo_trust_core as _htc
    ok_sb, err_sb, det_sb = _htc.validate_isolated_sandbox_path(pcb_path)
    if not ok_sb:
        raise PermissionError(f"DIRECT_FORMAL_OR_NON_SANDBOX_PCB_WRITE_PROHIBITED ({err_sb}): {det_sb}")
    src_sc = base_pcb_for_sidecars or pcb_path
    sidecars = {}
    for suf in (".kicad_pro", ".kicad_dru"):
        sp = src_sc.with_suffix(suf)
        if sp.exists():
            sidecars[suf] = sp.read_bytes()

    b = pcbnew.LoadBoard(str(pcb_path))
    zones = list(b.Zones())
    filled = 0
    if zones:
        filler = pcbnew.ZONE_FILLER(b)
        filler.Fill(b.Zones())
        filled = sum(1 for z in b.Zones() if z.IsFilled())
        pcbnew.SaveBoard(str(pcb_path), b)
        for suf, raw in sidecars.items():
            pcb_path.with_suffix(suf).write_bytes(raw)
    return {"zone_count": len(zones), "zones_filled": filled}


def check_locked_copper_integrity(
    base_pcb: Path,
    cand_pcb: Path,
    reroute_whitelist_nets: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Strictly verify zero unauthorized mutations of baseline tracks, vias, footprints, and pad-nets."""
    wl = reroute_whitelist_nets or set()
    b0 = pcbnew.LoadBoard(str(base_pcb))
    b1 = pcbnew.LoadBoard(str(cand_pcb))

    t0_all = Counter(_track_sig(b0, t) for t in b0.GetTracks() if t.GetClass() == "PCB_TRACK")
    t1_all = Counter(_track_sig(b1, t) for t in b1.GetTracks() if t.GetClass() == "PCB_TRACK")
    v0_all = Counter(_via_sig(v) for v in b0.GetTracks() if v.GetClass() == "PCB_VIA")
    v1_all = Counter(_via_sig(v) for v in b1.GetTracks() if v.GetClass() == "PCB_VIA")

    # Non-whitelist removed/mutated baseline tracks & vias
    t_mut = Counter({k: cnt for k, cnt in (t0_all - t1_all).items() if k[0] not in wl})
    v_mut = Counter({k: cnt for k, cnt in (v0_all - v1_all).items() if k[0] not in wl})

    # Added tracks & vias
    t_add = t1_all - t0_all
    v_add = v1_all - v0_all

    # Copper length delta
    len0 = sum(pcbnew.ToMM(t.GetLength()) for t in b0.GetTracks() if t.GetClass() == "PCB_TRACK")
    len1 = sum(pcbnew.ToMM(t.GetLength()) for t in b1.GetTracks() if t.GetClass() == "PCB_TRACK")

    # Blind/buried vias count
    bb_vias_after = sum(
        1 for v in b1.GetTracks()
        if v.GetClass() == "PCB_VIA" and v.GetViaType() in (pcbnew.VIATYPE_BLIND_BURIED, pcbnew.VIATYPE_MICROVIA)
    )

    # Footprint position/pad-net integrity
    fp0 = {f.GetReference(): (round(pcbnew.ToMM(f.GetPosition().x), 3), round(pcbnew.ToMM(f.GetPosition().y), 3), round(f.GetOrientationDegrees(), 1), b0.GetLayerName(f.GetLayer())) for f in b0.GetFootprints()}
    fp1 = {f.GetReference(): (round(pcbnew.ToMM(f.GetPosition().x), 3), round(pcbnew.ToMM(f.GetPosition().y), 3), round(f.GetOrientationDegrees(), 1), b1.GetLayerName(f.GetLayer())) for f in b1.GetFootprints()}
    moved_fps = [r for r in sorted(set(fp0) & set(fp1)) if fp0[r] != fp1[r]]
    missing_fps = sorted(set(fp0) - set(fp1))
    pads0 = {(f.GetReference(), p.GetNumber()): p.GetNetname() for f in b0.GetFootprints() for p in f.Pads()}
    pads1 = {(f.GetReference(), p.GetNumber()): p.GetNetname() for f in b1.GetFootprints() for p in f.Pads()}
    pad_mismatches = [list(k) for k in sorted(set(pads0) | set(pads1)) if pads0.get(k) != pads1.get(k)]

    # Rule file SHA-256 check
    dru_ok = sha256_file(base_pcb.with_suffix(".kicad_dru")) == sha256_file(cand_pcb.with_suffix(".kicad_dru"))
    pro_ok = sha256_file(base_pcb.with_suffix(".kicad_pro")) == sha256_file(cand_pcb.with_suffix(".kicad_pro"))

    mutated_total = sum(t_mut.values()) + sum(v_mut.values())
    return {
        "locked_copper_mutated_count": mutated_total,
        "locked_tracks_mutated": sum(t_mut.values()),
        "locked_vias_mutated": sum(v_mut.values()),
        "mutated_nets_sample": sorted(set([k[0] for k in t_mut] + [k[0] for k in v_mut]))[:20],
        "added_tracks": sum(t_add.values()),
        "added_vias": sum(v_add.values()),
        "blind_buried_vias_after": bb_vias_after,
        "copper_length_before_mm": round(len0, 3),
        "copper_length_after_mm": round(len1, 3),
        "added_copper_mm": round(len1 - len0, 3),
        "footprints_moved": moved_fps,
        "footprints_missing": missing_fps,
        "pad_net_mismatches_count": len(pad_mismatches),
        "kicad_dru_identical": dru_ok,
        "kicad_pro_identical": pro_ok,
        "parity_or_mech_broken": bool(moved_fps or missing_fps or pad_mismatches or not dru_ok or not pro_ok),
    }


def export_and_audit_physical_fab(base_pcb: Path, cand_pcb: Path, fab_dir: Path) -> Dict[str, Any]:
    """Export platform-neutral Gerber + Drill + IPC-D-356 and verify pad/net physical integrity."""
    fab_dir.mkdir(parents=True, exist_ok=True)
    gerb_dir = fab_dir / "gerbers"
    gerb_dir.mkdir(exist_ok=True)
    drill_dir = fab_dir / "drill"
    drill_dir.mkdir(exist_ok=True)
    d356_cand = fab_dir / f"{cand_pcb.stem}.d356"
    d356_base = fab_dir / f"{base_pcb.stem}_base.d356"

    r_g = subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "--output", str(gerb_dir), str(cand_pcb)], capture_output=True, text=True, timeout=120)
    r_dr = subprocess.run(["kicad-cli", "pcb", "export", "drill", "--output", str(drill_dir), str(cand_pcb)], capture_output=True, text=True, timeout=120)
    r_i1 = subprocess.run(["kicad-cli", "pcb", "export", "ipcd356", "--output", str(d356_cand), str(cand_pcb)], capture_output=True, text=True, timeout=120)
    r_i0 = subprocess.run(["kicad-cli", "pcb", "export", "ipcd356", "--output", str(d356_base), str(base_pcb)], capture_output=True, text=True, timeout=120)

    def parse_d356(path: Path) -> Dict[str, Any]:
        if not path.exists():
            return {"ok": False, "records": 0, "pad_nets": {}}
        pad_nets: Dict[Tuple[str, str], str] = {}
        via_records = 0
        total_3xx = 0
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith(("317", "327", "367")):
                total_3xx += 1
                net = line[3:17].strip()
                ref = line[20:26].strip()
                pin = line[27:31].strip()
                xy = line[41:57].strip()
                if ref == "VIA":
                    via_records += 1
                elif ref:
                    pad_nets[(ref, pin, xy)] = net
        return {"ok": True, "records": total_3xx, "via_records": via_records, "pad_nets": pad_nets}

    p0 = parse_d356(d356_base)
    p1 = parse_d356(d356_cand)
    pad_diffs = [
        {"pad": list(k), "base": p0["pad_nets"].get(k), "cand": p1["pad_nets"].get(k)}
        for k in sorted(set(p0["pad_nets"]) | set(p1["pad_nets"]))
        if p0["pad_nets"].get(k) != p1["pad_nets"].get(k)
    ]

    gerber_files = sorted(f.name for f in gerb_dir.iterdir() if f.is_file())
    drill_files = sorted(f.name for f in drill_dir.iterdir() if f.is_file())
    ok = (r_g.returncode == 0 and r_dr.returncode == 0 and r_i1.returncode == 0 and len(pad_diffs) == 0 and len(gerber_files) >= 6)
    return {
        "status": "PASS" if ok else "FAIL",
        "gerber_count": len(gerber_files),
        "drill_count": len(drill_files),
        "ipc_d356_records_base": p0["records"],
        "ipc_d356_records_cand": p1["records"],
        "ipc_d356_via_records_base": p0.get("via_records", 0),
        "ipc_d356_via_records_cand": p1.get("via_records", 0),
        "ipc_d356_pad_net_mismatches": len(pad_diffs),
        "ipc_d356_path": str(d356_cand),
    }


def run_qa01_diff(base_pcb: Path, cand_pcb: Path, base_drc: Path, cand_drc: Path, out_json: Path) -> Dict[str, Any]:
    qa_repo = Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_qa01_repo/engineering/qa")
    if not (qa_repo / "zyd_qa").exists():
        return {"invoked": False, "status": "NOT_FOUND"}
    cmd = [
        sys.executable, "-m", "zyd_qa", "diff",
        "--base-pcb", str(base_pcb),
        "--cand-pcb", str(cand_pcb),
        "--base-drc", str(base_drc),
        "--cand-drc", str(cand_drc),
        "--base-dru", str(base_pcb.with_suffix(".kicad_dru")),
        "--cand-dru", str(cand_pcb.with_suffix(".kicad_dru")),
        "--base-pro", str(base_pcb.with_suffix(".kicad_pro")),
        "--cand-pro", str(cand_pcb.with_suffix(".kicad_pro")),
        "--out", str(out_json),
        "--quiet",
    ]
    env = dict(__import__("os").environ)
    env["PYTHONPATH"] = str(qa_repo) + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=120)
    if out_json.exists():
        data = json.loads(out_json.read_text(encoding="utf-8"))
        return {
            "invoked": True,
            "returncode": r.returncode,
            "overall_status": data.get("overall_status"),
            "summaries": [c.get("summary") for c in data.get("checks", [])],
            "report_path": str(out_json),
        }
    return {"invoked": True, "returncode": r.returncode, "overall_status": "ERROR", "stderr": r.stderr[:400]}


def audit_candidate_board(
    base_pcb: Path,
    cand_pcb: Path,
    out_dir: Path,
    whitelist_nets: Optional[Set[str]] = None,
    export_fab: bool = True,
) -> Dict[str, Any]:
    """Read-only T03 audit: stages `cand_pcb` into an isolated temp copy so input PCBs are NEVER mutated (V311-CLI-02 + V320-PATH-02)."""
    import tempfile as _tf
    _v3_dir = Path(__file__).resolve().parents[2] / "EDA-03" / "tools"
    if str(_v3_dir) not in sys.path:
        sys.path.insert(0, str(_v3_dir))
    import halo_trust_core as _htc
    ok_od, err_od, det_od = _htc.validate_auxiliary_output_path(
        out_dir / "t03_audit_report.json", input_paths=[base_pcb, cand_pcb], purpose="eda02_harness_audit_out_dir"
    )
    if not ok_od:
        raise PermissionError(f"{err_od}: {det_od}")
    out_dir.mkdir(parents=True, exist_ok=True)
    with _tf.TemporaryDirectory(prefix="eda02_ro_audit_") as _td:
        _stage_dir = Path(_td)
        staged_cand = _stage_dir / cand_pcb.name
        shutil.copy2(cand_pcb, staged_cand)
        for _suf in (".kicad_pro", ".kicad_dru", ".kicad_sch"):
            _src_sc = cand_pcb.with_suffix(_suf)
            if not _src_sc.exists():
                _src_sc = base_pcb.with_suffix(_suf)
            if _src_sc.exists():
                shutil.copy2(_src_sc, staged_cand.with_suffix(_suf))
        # 1. Force zone refill ONLY on the isolated temporary copy (input `cand_pcb` bytes stay 100% immutable!)
        refill_info = force_refill_zones_kicad9(staged_cand, base_pcb)

        # 2. Native KiCad 9.0.9 DRC on base & isolated staged candidate
        drc_base_p = out_dir / "drc_base.json"
        drc_cand_p = out_dir / "drc_cand.json"
        subprocess.run(["kicad-cli", "pcb", "drc", "--severity-all", "--all-track-errors", "--format", "json", "--output", str(drc_base_p), str(base_pcb)], check=True, capture_output=True)
        subprocess.run(["kicad-cli", "pcb", "drc", "--severity-all", "--all-track-errors", "--format", "json", "--output", str(drc_cand_p), str(staged_cand)], check=True, capture_output=True)

        def summarize_drc(p: Path) -> Dict[str, Any]:
            d = json.loads(p.read_text(encoding="utf-8"))
            errs = [v for v in d.get("violations", []) if v.get("severity") == "error"]
            warns = [v for v in d.get("violations", []) if v.get("severity") == "warning"]
            shorts = [v for v in errs if "short" in v.get("type", "").lower()]
            return {
                "errors": len(errs),
                "shorts": len(shorts),
                "warnings": len(warns),
                "unconnected": len(d.get("unconnected_items", [])),
                "error_types": dict(Counter(v.get("type") for v in errs)),
                "warning_types": dict(Counter(v.get("type") for v in warns)),
            }

        d0 = summarize_drc(drc_base_p)
        d1 = summarize_drc(drc_cand_p)

        # 3. Locked-copper & rule immutability audit
        lock_rep = check_locked_copper_integrity(base_pcb, staged_cand, whitelist_nets)

        # 4. QA-01 independent anti-gaming diff
        qa01 = run_qa01_diff(base_pcb, staged_cand, drc_base_p, drc_cand_p, out_dir / "qa01_diff.json")

        # 5. Platform-neutral Gerber + Drill + IPC-D-356 physical audit
        fab = export_and_audit_physical_fab(base_pcb, staged_cand, out_dir / "fab_audit") if export_fab else None

        rep = {
            "base_pcb": str(base_pcb),
            "cand_pcb": str(cand_pcb),
            "read_only_isolated_audit": True,
            "zone_refill": refill_info,
            "drc_base": d0,
            "drc_cand": d1,
            "delta": {
                "unconnected_delta": d1["unconnected"] - d0["unconnected"],
                "net_resolved": max(0, d0["unconnected"] - d1["unconnected"] - d1["shorts"]),
                "new_drc_errors": max(0, d1["errors"] - d0["errors"]),
                "new_drc_warnings": max(0, d1["warnings"] - d0["warnings"]),
                "new_shorts": max(0, d1["shorts"] - d0["shorts"]),
            },
            "locked_copper_audit": lock_rep,
            "qa01_diff": qa01,
            "physical_fab_audit": fab,
        }
        _htc.safe_write_auxiliary_file(
            out_dir / "t03_audit_report.json",
            json.dumps(rep, indent=2, ensure_ascii=False),
            input_paths=[base_pcb, cand_pcb],
            purpose="eda02_harness_audit_report",
        )
        return rep


def main() -> int:
    ap = argparse.ArgumentParser(description="ZYD HALO EDA-02 T03 Verification Harness")
    ap.add_argument("--base", type=Path, required=True)
    ap.add_argument("--cand", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--whitelist-nets", default="")
    ap.add_argument("--no-fab", action="store_true")
    args = ap.parse_args()
    wl = set(x.strip() for x in args.whitelist_nets.split(",") if x.strip())
    rep = audit_candidate_board(args.base, args.cand, args.out_dir, wl, export_fab=not args.no_fab)
    print(json.dumps({
        "unconnected": [rep["drc_base"]["unconnected"], rep["drc_cand"]["unconnected"]],
        "drc_errors": [rep["drc_base"]["errors"], rep["drc_cand"]["errors"]],
        "new_shorts": rep["delta"]["new_shorts"],
        "locked_copper_mutated": rep["locked_copper_audit"]["locked_copper_mutated_count"],
        "qa01_status": rep["qa01_diff"].get("overall_status"),
        "fab_status": rep["physical_fab_audit"]["status"] if rep["physical_fab_audit"] else "SKIPPED",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
