#!/usr/bin/env python3
"""
ZYD HALO EDA-01 — Quality Verification Adapter (Agent 1 Hook + Native KiCad 9.0.9 DRC/ERC + Structural Diff).

Policy (per EDA-01 contract):
  - Invoke Agent 1's independent QA interface (`zyd_qa`) whenever available.
  - When Agent 1's CLI/interface is not yet published/ready, explicitly record status
    and run native KiCad 9.0.9 `kicad-cli pcb drc` / `kicad-cli sch erc` + structural
    preservation checks without re-building a full independent QA system.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def sha256_file(p: Path) -> Optional[str]:
    if not p.exists():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_agent1_interface(qa_repo: Optional[Path] = None) -> Dict[str, Any]:
    """Check whether Agent 1's QA CLI/module is ready to invoke."""
    candidates: List[Path] = []
    if qa_repo:
        candidates.append(qa_repo)
    # Standard sibling locations relative to repo root
    here = Path(__file__).resolve()
    candidates.extend([
        here.parents[3] / "engineering" / "qa",
        Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_qa01_repo/engineering/qa"),
        Path(r"D:\AI-AR眼镜\产品设计\AI眼镜\_qa01_repo\engineering\qa"),
    ])
    for c in candidates:
        if c.exists() and (c / "zyd_qa").exists():
            has_cli = (c / "zyd_qa" / "cli.py").exists() or (c / "zyd_qa" / "__main__.py").exists()
            return {
                "found_path": str(c),
                "cli_ready": has_cli,
                "status": "READY" if has_cli else "PARTIAL_NO_CLI_FALLBACK_NATIVE_KICAD",
            }
    return {
        "found_path": None,
        "cli_ready": False,
        "status": "NOT_READY_FALLBACK_NATIVE_KICAD",
    }


def run_native_kicad_drc(
    pcb_path: Path,
    out_json: Path,
    kicad_cli: str = "kicad-cli",
) -> Dict[str, Any]:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    ver_r = subprocess.run([kicad_cli, "--version"], capture_output=True, text=True, timeout=20)
    ver = (ver_r.stdout or ver_r.stderr).strip().splitlines()[0] if (ver_r.stdout or ver_r.stderr) else "unknown"

    cmd = [
        kicad_cli, "pcb", "drc",
        "--severity-all",
        "--format", "json",
        "--output", str(out_json),
        str(pcb_path),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if not out_json.exists():
        return {
            "ok": False,
            "kicad_version": ver,
            "returncode": r.returncode,
            "stderr": r.stderr,
            "error": "DRC JSON not generated",
        }
    data = json.loads(out_json.read_text(encoding="utf-8"))
    violations = data.get("violations", [])
    unconnected = data.get("unconnected_items", [])
    errors = [v for v in violations if v.get("severity") == "error"]
    warnings = [v for v in violations if v.get("severity") == "warning"]
    shorts = [v for v in errors if "short" in v.get("type", "").lower()]
    err_types = Counter(v.get("type", "unknown") for v in errors)
    warn_types = Counter(v.get("type", "unknown") for v in warnings)

    return {
        "ok": True,
        "kicad_version": ver,
        "returncode": r.returncode,
        "drc_json": str(out_json),
        "errors": len(errors),
        "shorts": len(shorts),
        "warnings": len(warnings),
        "unconnected": len(unconnected),
        "error_types": dict(err_types),
        "warning_types": dict(warn_types),
        "error_details": [
            {
                "type": v.get("type"),
                "description": v.get("description"),
                "items": [
                    {"description": it.get("description"), "pos": it.get("pos")}
                    for it in v.get("items", [])
                ],
            }
            for v in errors
        ],
    }


def run_native_kicad_erc(
    sch_path: Path,
    out_json: Path,
    kicad_cli: str = "kicad-cli",
) -> Dict[str, Any]:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        kicad_cli, "sch", "erc",
        "--severity-all",
        "--format", "json",
        "--output", str(out_json),
        str(sch_path),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if not out_json.exists():
        return {"ok": False, "returncode": r.returncode, "stderr": r.stderr}
    data = json.loads(out_json.read_text(encoding="utf-8"))
    sheets = data.get("sheets", [])
    viols = [v for s in sheets for v in s.get("violations", [])]
    errs = [v for v in viols if v.get("severity") == "error"]
    warns = [v for v in viols if v.get("severity") == "warning"]
    return {
        "ok": True,
        "returncode": r.returncode,
        "erc_json": str(out_json),
        "errors": len(errs),
        "warnings": len(warns),
        "error_types": dict(Counter(v.get("type", "unknown") for v in errs)),
    }


def count_unconnected_in_region(
    drc_json_path: Path,
    region: Optional[Tuple[float, float, float, float]],
) -> Dict[str, Any]:
    data = json.loads(drc_json_path.read_text(encoding="utf-8"))
    all_u = data.get("unconnected_items", [])
    if region is None:
        return {"total_unconnected": len(all_u), "region_unconnected": len(all_u), "by_net": {}}

    xmin, ymin, xmax, ymax = region
    in_reg = []
    by_net: Counter[str] = Counter()
    for u in all_u:
        items = u.get("items", [])
        if len(items) == 2:
            p0, p1 = items[0].get("pos", {}), items[1].get("pos", {})
            x0, y0 = p0.get("x", -1e9), p0.get("y", -1e9)
            x1, y1 = p1.get("x", -1e9), p1.get("y", -1e9)
            if xmin <= x0 <= xmax and ymin <= y0 <= ymax and xmin <= x1 <= xmax and ymin <= y1 <= ymax:
                in_reg.append(u)
                d0 = items[0].get("description", "")
                net = d0.split("[")[-1].split("]")[0] if "[" in d0 and "]" in d0 else "UNKNOWN"
                by_net[net] += 1
    return {
        "total_unconnected": len(all_u),
        "region_unconnected": len(in_reg),
        "region_by_net": dict(by_net),
    }


def _track_sig(board: Any, t: Any) -> Tuple[Any, ...]:
    import pcbnew
    s, e = t.GetStart(), t.GetEnd()
    p1 = (round(pcbnew.ToMM(s.x), 4), round(pcbnew.ToMM(s.y), 4))
    p2 = (round(pcbnew.ToMM(e.x), 4), round(pcbnew.ToMM(e.y), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (t.GetNetname(), board.GetLayerName(t.GetLayer()), round(pcbnew.ToMM(t.GetWidth()), 4), p1, p2)


def _via_sig(board: Any, v: Any) -> Tuple[Any, ...]:
    import pcbnew
    p = v.GetPosition()
    return (
        v.GetNetname(),
        round(pcbnew.ToMM(p.x), 4),
        round(pcbnew.ToMM(p.y), 4),
        round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4),
        round(pcbnew.ToMM(v.GetDrill()), 4),
    )


def compute_structural_diff(before_pcb: Path, after_pcb: Path) -> Dict[str, Any]:
    """Verify baseline preservation & exact added/modified/removed engineering diff."""
    import pcbnew

    b0 = pcbnew.LoadBoard(str(before_pcb))
    b1 = pcbnew.LoadBoard(str(after_pcb))

    fp0 = {f.GetReference(): (f.GetValue(), b0.GetLayerName(f.GetLayer()),
                              round(pcbnew.ToMM(f.GetPosition().x), 4),
                              round(pcbnew.ToMM(f.GetPosition().y), 4),
                              round(f.GetOrientationDegrees(), 2),
                              len(list(f.Pads())))
           for f in b0.GetFootprints()}
    fp1 = {f.GetReference(): (f.GetValue(), b1.GetLayerName(f.GetLayer()),
                              round(pcbnew.ToMM(f.GetPosition().x), 4),
                              round(pcbnew.ToMM(f.GetPosition().y), 4),
                              round(f.GetOrientationDegrees(), 2),
                              len(list(f.Pads())))
           for f in b1.GetFootprints()}

    pads0 = {(f.GetReference(), p.GetNumber()): p.GetNetname() for f in b0.GetFootprints() for p in f.Pads()}
    pads1 = {(f.GetReference(), p.GetNumber()): p.GetNetname() for f in b1.GetFootprints() for p in f.Pads()}

    t0 = Counter(_track_sig(b0, t) for t in b0.GetTracks() if t.GetClass() == "PCB_TRACK")
    t1 = Counter(_track_sig(b1, t) for t in b1.GetTracks() if t.GetClass() == "PCB_TRACK")
    v0 = Counter(_via_sig(b0, v) for v in b0.GetTracks() if v.GetClass() == "PCB_VIA")
    v1 = Counter(_via_sig(b1, v) for v in b1.GetTracks() if v.GetClass() == "PCB_VIA")

    tracks_removed = sum((t0 - t1).values())
    tracks_added = sum((t1 - t0).values())
    tracks_preserved = sum((t0 & t1).values())
    vias_removed = sum((v0 - v1).values())
    vias_added = sum((v1 - v0).values())
    vias_preserved = sum((v0 & v1).values())

    # Rule files SHA-256 check (.kicad_dru and .kicad_pro)
    dru0 = before_pcb.with_suffix(".kicad_dru")
    dru1 = after_pcb.with_suffix(".kicad_dru")
    pro0 = before_pcb.with_suffix(".kicad_pro")
    pro1 = after_pcb.with_suffix(".kicad_pro")

    dru_identical = (sha256_file(dru0) == sha256_file(dru1)) if dru0.exists() and dru1.exists() else None
    pro_identical = (sha256_file(pro0) == sha256_file(pro1)) if pro0.exists() and pro1.exists() else None

    moved_fps = [
        {"ref": ref, "before": fp0[ref], "after": fp1[ref]}
        for ref in sorted(set(fp0) & set(fp1))
        if fp0[ref] != fp1[ref]
    ]

    layers0 = [b0.GetLayerName(l) for l in b0.GetEnabledLayers().CuStack()]
    layers1 = [b1.GetLayerName(l) for l in b1.GetEnabledLayers().CuStack()]

    return {
        "before_pcb": str(before_pcb),
        "after_pcb": str(after_pcb),
        "before_sha256": sha256_file(before_pcb),
        "after_sha256": sha256_file(after_pcb),
        "rules_preserved": {
            "kicad_dru_sha256_before": sha256_file(dru0),
            "kicad_dru_sha256_after": sha256_file(dru1),
            "kicad_dru_identical": dru_identical,
            "kicad_pro_sha256_before": sha256_file(pro0),
            "kicad_pro_sha256_after": sha256_file(pro1),
            "kicad_pro_identical": pro_identical,
        },
        "copper_layers_before": layers0,
        "copper_layers_after": layers1,
        "copper_layers_identical": layers0 == layers1,
        "footprints_before": len(fp0),
        "footprints_after": len(fp1),
        "footprints_missing": sorted(set(fp0) - set(fp1)),
        "footprints_added": sorted(set(fp1) - set(fp0)),
        "footprints_moved_or_modified": moved_fps,
        "pad_net_bindings_before": len(pads0),
        "pad_net_bindings_after": len(pads1),
        "pad_net_mismatches": [
            {"pad": list(k), "before": pads0.get(k), "after": pads1.get(k)}
            for k in sorted(set(pads0) | set(pads1))
            if pads0.get(k) != pads1.get(k)
        ],
        "tracks": {
            "before": sum(t0.values()),
            "after": sum(t1.values()),
            "preserved": tracks_preserved,
            "added": tracks_added,
            "removed_or_modified": tracks_removed,
            "preservation_ratio": round(tracks_preserved / max(1, sum(t0.values())), 6),
        },
        "vias": {
            "before": sum(v0.values()),
            "after": sum(v1.values()),
            "preserved": vias_preserved,
            "added": vias_added,
            "removed_or_modified": vias_removed,
            "preservation_ratio": round(vias_preserved / max(1, sum(v0.values())), 6),
        },
        "zones": {
            "before": len(list(b0.Zones())),
            "after": len(list(b1.Zones())),
            "after_filled": sum(1 for z in b1.Zones() if z.IsFilled()),
            "after_nets": [z.GetNetname() for z in b1.Zones()],
        },
    }


def invoke_agent1_diff(
    a1_info: Dict[str, Any],
    before_pcb: Path,
    after_pcb: Path,
    before_drc: Path,
    after_drc: Path,
    out_json: Path,
) -> Dict[str, Any]:
    """Directly invoke Agent 1's `python3 -m zyd_qa diff` CLI when available."""
    if not a1_info.get("cli_ready") or not a1_info.get("found_path"):
        return {"invoked": False, "status": a1_info.get("status", "NOT_READY")}
    qa_root = Path(a1_info["found_path"])
    cmd = [
        sys.executable, "-m", "zyd_qa", "diff",
        "--base-pcb", str(before_pcb),
        "--cand-pcb", str(after_pcb),
        "--base-drc", str(before_drc),
        "--cand-drc", str(after_drc),
        "--out", str(out_json),
        "--quiet",
    ]
    base_dru, cand_dru = before_pcb.with_suffix(".kicad_dru"), after_pcb.with_suffix(".kicad_dru")
    if base_dru.exists() and cand_dru.exists():
        cmd.extend(["--base-dru", str(base_dru), "--cand-dru", str(cand_dru)])
    base_pro, cand_pro = before_pcb.with_suffix(".kicad_pro"), after_pcb.with_suffix(".kicad_pro")
    if base_pro.exists() and cand_pro.exists():
        cmd.extend(["--base-pro", str(base_pro), "--cand-pro", str(cand_pro)])

    env = dict(__import__("os").environ)
    env["PYTHONPATH"] = str(qa_root) + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=120)
    if out_json.exists():
        parsed = json.loads(out_json.read_text(encoding="utf-8"))
        return {
            "invoked": True,
            "returncode": r.returncode,
            "report_path": str(out_json),
            "overall_status": parsed.get("overall_status"),
            "checks": [
                {"name": c.get("name"), "status": c.get("status"), "summary": c.get("summary")}
                for c in parsed.get("checks", [])
            ],
        }
    return {
        "invoked": True,
        "returncode": r.returncode,
        "error": (r.stderr or r.stdout)[:500],
    }


def verify_before_after(
    before_pcb: Path,
    after_pcb: Path,
    out_dir: Path,
    region: Optional[Tuple[float, float, float, float]] = None,
    qa_repo: Optional[Path] = None,
    kicad_cli: str = "kicad-cli",
    allow_track_modifications: int = 0,
    allow_via_relocations: int = 0,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    a1 = detect_agent1_interface(qa_repo)
    drc_before = run_native_kicad_drc(before_pcb, out_dir / "drc_before.json", kicad_cli)
    drc_after = run_native_kicad_drc(after_pcb, out_dir / "drc_after.json", kicad_cli)
    diff = compute_structural_diff(before_pcb, after_pcb)
    a1_diff = invoke_agent1_diff(
        a1, before_pcb, after_pcb,
        out_dir / "drc_before.json", out_dir / "drc_after.json",
        out_dir / "agent1_zyd_qa_diff.json",
    )

    reg_before = count_unconnected_in_region(out_dir / "drc_before.json", region) if drc_before.get("ok") else {}
    reg_after = count_unconnected_in_region(out_dir / "drc_after.json", region) if drc_after.get("ok") else {}

    gate_failures: List[str] = []
    if not drc_after.get("ok"):
        gate_failures.append("native_drc_failed_to_run")
    if drc_after.get("shorts", 1) > 0:
        gate_failures.append(f"shorts_detected:{drc_after.get('shorts')}")
    if drc_after.get("errors", 999) > drc_before.get("errors", 0):
        gate_failures.append(f"drc_errors_regressed:{drc_before.get('errors')}->{drc_after.get('errors')}")
    if diff["rules_preserved"]["kicad_dru_identical"] is False:
        gate_failures.append("kicad_dru_modified")
    if diff["rules_preserved"]["kicad_pro_identical"] is False:
        gate_failures.append("kicad_pro_modified")
    if diff["footprints_missing"] or diff["pad_net_mismatches"]:
        gate_failures.append("footprint_or_pad_net_integrity_broken")
    if diff["tracks"]["removed_or_modified"] > allow_track_modifications:
        gate_failures.append(
            f"unexpected_track_removal:{diff['tracks']['removed_or_modified']}>{allow_track_modifications}"
        )
    if diff["vias"]["removed_or_modified"] > allow_via_relocations:
        gate_failures.append(
            f"unexpected_via_removal:{diff['vias']['removed_or_modified']}>{allow_via_relocations}"
        )

    return {
        "agent1_interface": a1,
        "agent1_diff_invocation": a1_diff,
        "drc_before": drc_before,
        "drc_after": drc_after,
        "unconnected_delta_total": drc_after.get("unconnected", 0) - drc_before.get("unconnected", 0),
        "drc_error_delta": drc_after.get("errors", 0) - drc_before.get("errors", 0),
        "region_filter_mm": list(region) if region else None,
        "region_unconnected_before": reg_before.get("region_unconnected"),
        "region_unconnected_after": reg_after.get("region_unconnected"),
        "region_unconnected_delta": (
            (reg_after.get("region_unconnected", 0) - reg_before.get("region_unconnected", 0))
            if region is not None else None
        ),
        "structural_diff": diff,
        "gate_failures": gate_failures,
        "gate_passed": len(gate_failures) == 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="ZYD HALO QA Bridge (Agent 1 Hook + Native KiCad 9.0.9 DRC)")
    ap.add_argument("--before", type=Path, required=True)
    ap.add_argument("--after", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--region", default=None, help="xmin,ymin,xmax,ymax in mm")
    ap.add_argument("--qa-repo", type=Path, default=None)
    ap.add_argument("--kicad-cli", default="kicad-cli")
    ap.add_argument("--allow-track-mod", type=int, default=0)
    ap.add_argument("--allow-via-reloc", type=int, default=0)
    args = ap.parse_args()

    _v3_dir = Path(__file__).resolve().parents[1] / "EDA-03" / "tools"
    if str(_v3_dir) not in sys.path:
        sys.path.insert(0, str(_v3_dir))
    import halo_trust_core as _htc
    ok_d, err_d, det_d = _htc.validate_auxiliary_output_path(
        args.out_dir / "qa_diff_report.json", input_paths=[args.before, args.after], purpose="qa_bridge_out_dir"
    )
    if not ok_d:
        print(json.dumps({"status": "FAIL", "exit_code": 1, "failure_code": err_d, "detail": det_d}, indent=2, ensure_ascii=False))
        return 1
    reg = tuple(float(v) for v in args.region.split(",")) if args.region else None
    rep = verify_before_after(
        args.before, args.after, args.out_dir, reg,
        args.qa_repo, args.kicad_cli, args.allow_track_mod, args.allow_via_reloc,
    )
    _htc.safe_write_auxiliary_file(
        args.out_dir / "qa_diff_report.json",
        json.dumps(rep, indent=2, ensure_ascii=False),
        input_paths=[args.before, args.after],
        purpose="qa_bridge_report",
    )
    print(json.dumps({
        "agent1_status": rep["agent1_interface"]["status"],
        "gate_passed": rep["gate_passed"],
        "gate_failures": rep["gate_failures"],
        "errors_before_after": [rep["drc_before"].get("errors"), rep["drc_after"].get("errors")],
        "unconnected_before_after": [rep["drc_before"].get("unconnected"), rep["drc_after"].get("unconnected")],
        "region_unconnected_before_after": [rep["region_unconnected_before"], rep["region_unconnected_after"]],
    }, indent=2, ensure_ascii=False))
    return 0 if rep["gate_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
