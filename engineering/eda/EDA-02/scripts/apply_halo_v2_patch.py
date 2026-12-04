#!/usr/bin/env python3
"""
ZYD HALO EDA-02 — Upgraded Selective Incremental KiCad Patch Exporter & Applier (`halo_eda_patch_v2`).

Fixes EDA-01 `patch_engine.py` limitation where exported copper zones dropped `pad_connection`
(`ZONE_CONNECTION_FULL` vs thermal relief) and `island_removal_mode`, causing false `starved_thermal`
rollbacks on dense 0201/0402 SMT boards.

Usage:
  python3 apply_halo_v2_patch.py export --base BASE.kicad_pcb --after AFTER.kicad_pcb --out PATCH.json
  python3 apply_halo_v2_patch.py apply  --target BASE.kicad_pcb --patch PATCH.json --out OUT.kicad_pcb [--nets GND,VSYS] [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pcbnew


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _track_key(b: pcbnew.BOARD, t: Any) -> Tuple[Any, ...]:
    s, e = t.GetStart(), t.GetEnd()
    p1 = (round(pcbnew.ToMM(s.x), 4), round(pcbnew.ToMM(s.y), 4))
    p2 = (round(pcbnew.ToMM(e.x), 4), round(pcbnew.ToMM(e.y), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (t.GetNetname(), b.GetLayerName(t.GetLayer()), round(pcbnew.ToMM(t.GetWidth()), 4), p1, p2)


def _via_key(v: Any) -> Tuple[Any, ...]:
    p = v.GetPosition()
    return (
        v.GetNetname(),
        round(pcbnew.ToMM(p.x), 4),
        round(pcbnew.ToMM(p.y), 4),
        round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4),
        round(pcbnew.ToMM(v.GetDrill()), 4),
    )


def _zone_dict(b: pcbnew.BOARD, z: Any) -> Dict[str, Any]:
    ol = z.Outline().Outline(0)
    pts = [[round(pcbnew.ToMM(ol.CPoint(i).x), 4), round(pcbnew.ToMM(ol.CPoint(i).y), 4)] for i in range(ol.PointCount())]
    pad_conn = "solid" if z.GetPadConnection() == pcbnew.ZONE_CONNECTION_FULL else "thermal"
    return {
        "name": z.GetZoneName(),
        "net": z.GetNetname(),
        "layer": b.GetLayerName(z.GetLayer()),
        "clearance_mm": round(pcbnew.ToMM(z.GetLocalClearance()), 4),
        "min_thickness_mm": round(pcbnew.ToMM(z.GetMinThickness()), 4),
        "priority": int(z.GetAssignedPriority()),
        "pad_connection": pad_conn,
        "island_removal": "always",
        "polygon_mm": pts,
    }


def export_patch_v2(base_pcb: Path, after_pcb: Path, out_patch: Path, patch_name: str) -> Dict[str, Any]:
    b0 = pcbnew.LoadBoard(str(base_pcb))
    b1 = pcbnew.LoadBoard(str(after_pcb))

    t0 = Counter(_track_key(b0, t) for t in b0.GetTracks() if t.GetClass() == "PCB_TRACK")
    t1 = Counter(_track_key(b1, t) for t in b1.GetTracks() if t.GetClass() == "PCB_TRACK")
    v0 = Counter(_via_key(v) for v in b0.GetTracks() if v.GetClass() == "PCB_VIA")
    v1 = Counter(_via_key(v) for v in b1.GetTracks() if v.GetClass() == "PCB_VIA")

    removed_t = sum((t0 - t1).values())
    removed_v = sum((v0 - v1).values())
    assert removed_t == 0 and removed_v == 0, f"Refusing to export patch with deleted legacy copper ({removed_t} tracks, {removed_v} vias)!"

    added_tracks = []
    for k, cnt in sorted((t1 - t0).items()):
        net, lay, w, p1, p2 = k
        for _ in range(cnt):
            added_tracks.append({"net": net, "layer": lay, "width_mm": w, "x1": p1[0], "y1": p1[1], "x2": p2[0], "y2": p2[1]})

    added_vias = []
    for k, cnt in sorted((v1 - v0).items()):
        net, x, y, d, dr = k
        for _ in range(cnt):
            added_vias.append({"net": net, "x": x, "y": y, "diameter_mm": d, "drill_mm": dr})

    z0_sigs = {json.dumps(_zone_dict(b0, z), sort_keys=True) for z in b0.Zones() if not z.GetIsRuleArea()}
    added_zones = []
    for z in b1.Zones():
        if z.GetIsRuleArea():
            continue
        zd = _zone_dict(b1, z)
        if json.dumps(zd, sort_keys=True) not in z0_sigs:
            added_zones.append(zd)

    nets_touched = sorted({x["net"] for x in added_tracks} | {x["net"] for x in added_vias} | {x["net"] for x in added_zones})
    patch = {
        "schema": "halo_eda_patch_v2",
        "patch_name": patch_name,
        "base_pcb_name": base_pcb.name,
        "base_pcb_sha256": sha256_file(base_pcb),
        "summary": {
            "added_tracks": len(added_tracks),
            "added_vias": len(added_vias),
            "added_zones": len(added_zones),
            "removed_legacy_tracks": 0,
            "removed_legacy_vias": 0,
            "nets_touched": nets_touched,
        },
        "added_tracks": added_tracks,
        "added_vias": added_vias,
        "added_zones": added_zones,
    }
    out_patch.parent.mkdir(parents=True, exist_ok=True)
    out_patch.write_text(json.dumps(patch, indent=2, ensure_ascii=False), encoding="utf-8")
    return patch


def _run_drc(pcb_path: Path) -> Tuple[int, int, int, int]:
    with tempfile.TemporaryDirectory(prefix="hv2_pdrc_") as td:
        out = Path(td) / "drc.json"
        subprocess.run(
            ["kicad-cli", "pcb", "drc", "--severity-all", "--all-track-errors", "--format", "json", "-o", str(out), str(pcb_path)],
            check=True, capture_output=True
        )
        d = json.loads(out.read_text(encoding="utf-8"))
        errs = [v for v in d.get("violations", []) if v.get("severity") == "error"]
        warns = [v for v in d.get("violations", []) if v.get("severity") == "warning"]
        shorts = [v for v in errs if "short" in v.get("type", "").lower()]
        return len(errs), len(shorts), len(warns), len(d.get("unconnected_items", []))


def apply_patch_v2(
    target_pcb: Path,
    patch_path: Path,
    output_pcb: Path,
    nets_filter: Optional[Set[str]] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    patch = json.loads(patch_path.read_text(encoding="utf-8"))
    pro_b = target_pcb.with_suffix(".kicad_pro").read_bytes()
    dru_b = target_pcb.with_suffix(".kicad_dru").read_bytes()

    drc_before = _run_drc(target_pcb)
    b = pcbnew.LoadBoard(str(target_pcb))

    existing_t = Counter(_track_key(b, t) for t in b.GetTracks() if t.GetClass() == "PCB_TRACK")
    existing_v = Counter(_via_key(v) for v in b.GetTracks() if v.GetClass() == "PCB_VIA")

    app_t = app_v = app_z = 0
    for tr in patch.get("added_tracks", []):
        if nets_filter and tr["net"] not in nets_filter:
            continue
        ni = b.FindNet(tr["net"])
        if not ni:
            continue
        p1, p2 = (round(tr["x1"], 4), round(tr["y1"], 4)), (round(tr["x2"], 4), round(tr["y2"], 4))
        if p2 < p1:
            p1, p2 = p2, p1
        k = (tr["net"], tr["layer"], round(tr["width_mm"], 4), p1, p2)
        if existing_t.get(k, 0) > 0:
            continue
        seg = pcbnew.PCB_TRACK(b)
        seg.SetNet(ni)
        seg.SetLayer(b.GetLayerID(tr["layer"]))
        seg.SetWidth(pcbnew.FromMM(tr["width_mm"]))
        seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(tr["x1"]), pcbnew.FromMM(tr["y1"])))
        seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(tr["x2"]), pcbnew.FromMM(tr["y2"])))
        b.Add(seg)
        app_t += 1

    for vi in patch.get("added_vias", []):
        if nets_filter and vi["net"] not in nets_filter:
            continue
        ni = b.FindNet(vi["net"])
        if not ni:
            continue
        k = (vi["net"], round(vi["x"], 4), round(vi["y"], 4), round(vi["diameter_mm"], 4), round(vi["drill_mm"], 4))
        if existing_v.get(k, 0) > 0:
            continue
        v = pcbnew.PCB_VIA(b)
        v.SetNet(ni)
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(vi["x"]), pcbnew.FromMM(vi["y"])))
        v.SetWidth(pcbnew.FromMM(vi["diameter_mm"]))
        v.SetDrill(pcbnew.FromMM(vi["drill_mm"]))
        b.Add(v)
        app_v += 1

    for zd in patch.get("added_zones", []):
        if nets_filter and zd["net"] not in nets_filter:
            continue
        ni = b.FindNet(zd["net"])
        if not ni:
            continue
        z = pcbnew.ZONE(b)
        z.SetNet(ni)
        z.SetLayer(b.GetLayerID(zd["layer"]))
        z.SetZoneName(zd.get("name", ""))
        z.SetLocalClearance(pcbnew.FromMM(zd.get("clearance_mm", 0.14)))
        z.SetMinThickness(pcbnew.FromMM(zd.get("min_thickness_mm", 0.10)))
        z.SetAssignedPriority(int(zd.get("priority", 0)))
        if zd.get("pad_connection") == "solid":
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        else:
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline()
        o.NewOutline()
        for px, py in zd["polygon_mm"]:
            o.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        b.Add(z)
        app_z += 1

    if dry_run:
        return {"dry_run": True, "would_apply": {"tracks": app_t, "vias": app_v, "zones": app_z}}

    if list(b.Zones()):
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())

    output_pcb.parent.mkdir(parents=True, exist_ok=True)
    pcbnew.SaveBoard(str(output_pcb), b)
    output_pcb.with_suffix(".kicad_pro").write_bytes(pro_b)
    output_pcb.with_suffix(".kicad_dru").write_bytes(dru_b)

    drc_after = _run_drc(output_pcb)
    passed = (drc_after[0] <= drc_before[0] and drc_after[1] == 0)
    rolled_back = False
    if not passed:
        import shutil
        shutil.copy2(target_pcb, output_pcb)
        output_pcb.with_suffix(".kicad_pro").write_bytes(pro_b)
        output_pcb.with_suffix(".kicad_dru").write_bytes(dru_b)
        rolled_back = True

    return {
        "dry_run": False,
        "patch_name": patch.get("patch_name"),
        "applied": {"tracks": app_t, "vias": app_v, "zones": app_z},
        "drc_before_err_short_warn_unconn": list(drc_before),
        "drc_after_err_short_warn_unconn": list(drc_after),
        "passed": passed,
        "rolled_back": rolled_back,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    pe_p = sub.add_parser("export")
    pe_p.add_argument("--base", type=Path, required=True)
    pe_p.add_argument("--after", type=Path, required=True)
    pe_p.add_argument("--out", type=Path, required=True)
    pe_p.add_argument("--name", default="halo_v2_patch")
    pa_p = sub.add_parser("apply")
    pa_p.add_argument("--target", type=Path, required=True)
    pa_p.add_argument("--patch", type=Path, required=True)
    pa_p.add_argument("--out", type=Path, required=True)
    pa_p.add_argument("--nets", default="")
    pa_p.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.cmd == "export":
        rep = export_patch_v2(args.base, args.after, args.out, args.name)
        print(json.dumps(rep["summary"], indent=2))
    else:
        nf = {x.strip() for x in args.nets.split(",") if x.strip()} or None
        rep = apply_patch_v2(args.target, args.patch, args.out, nf, args.dry_run)
        print(json.dumps(rep, indent=2))
        if not args.dry_run and not rep["passed"]:
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
