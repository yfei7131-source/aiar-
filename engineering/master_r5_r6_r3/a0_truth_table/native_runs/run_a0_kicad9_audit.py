#!/usr/bin/env python3
import hashlib, json, subprocess, sys
from collections import Counter
from pathlib import Path
import pcbnew

work = Path(sys.argv[1])
cases = [
    ("PCB1_with_libs",         work / "with_libs" / "PCB1",         "PCB1_Right_Main_r6r2"),
    ("PCB2_A_exec_with_libs",  work / "with_libs" / "PCB2_A_exec",  "PCB2_Left_Sub_30mm_r6r2"),
    ("PCB2_B_deliv_with_libs", work / "with_libs" / "PCB2_B_deliv", "PCB2_Left_Sub_30mm_r6r2"),
    ("PCB3_with_libs",         work / "with_libs" / "PCB3",         "PCB3_Right_Tail_USBC_r6r2"),
    ("PCB1_no_libs",           work / "no_libs" / "PCB1",           "PCB1_Right_Main_r6r2"),
    ("PCB2_A_exec_no_libs",    work / "no_libs" / "PCB2_A_exec",    "PCB2_Left_Sub_30mm_r6r2"),
]

def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def board_stats(b):
    tracks = [t for t in b.GetTracks() if isinstance(t, pcbnew.PCB_TRACK) and not isinstance(t, pcbnew.PCB_VIA)]
    vias = [t for t in b.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
    zones = list(b.Zones())
    fps = list(b.GetFootprints())
    net_tracks = Counter(t.GetNetname() for t in tracks)
    net_vias = Counter(v.GetNetname() for v in vias)
    return {
        "footprints": len(fps),
        "tracks": len(tracks),
        "vias": len(vias),
        "zones": len(zones),
        "tracks_by_net": dict(net_tracks),
        "vias_by_net": dict(net_vias),
    }

kicad_ver = subprocess.check_output(["kicad-cli", "--version"], text=True).strip()
results = {
    "kicad_cli_version": kicad_ver,
    "pcbnew_version": pcbnew.Version(),
    "cases": {},
}

for key, cdir, stem in cases:
    pcb_in = cdir / f"{stem}.kicad_pcb"
    sch_in = cdir / f"{stem}.kicad_sch"
    pre_hash = sha256(pcb_in)
    pre_size = pcb_in.stat().st_size

    # Controlled KiCad 9 native ZONE_FILLER -> save verification copy
    board = pcbnew.LoadBoard(str(pcb_in))
    stats = board_stats(board)
    filler = pcbnew.ZONE_FILLER(board)
    zones = board.Zones()
    fill_ok = filler.Fill(zones) if len(zones) > 0 else True
    pcb_vf = cdir / f"{stem}_zonefilled.kicad_pcb"
    # Important: to run --schematic-parity cleanly with matching stem, we keep original intact AND
    # save verification copy; if zones==0, also verify DRC on both original and zonefilled copy!
    pcbnew.SaveBoard(str(pcb_vf), board)
    post_hash = sha256(pcb_vf)
    post_size = pcb_vf.stat().st_size

    # Run kicad-cli DRC with --severity-all --all-track-errors --schematic-parity on matching stem
    # (and on zonefilled copy with --severity-all --all-track-errors)
    drc_parity_out = cdir / f"{key}_drc_parity.json"
    cmd_drc_parity = [
        "kicad-cli", "pcb", "drc",
        "--format", "json", "--severity-all", "--all-track-errors", "--schematic-parity",
        "--units", "mm", "-o", str(drc_parity_out), str(pcb_in)
    ]
    p_drc_p = subprocess.run(cmd_drc_parity, capture_output=True, text=True)

    drc_zf_out = cdir / f"{key}_drc_zonefilled.json"
    cmd_drc_zf = [
        "kicad-cli", "pcb", "drc",
        "--format", "json", "--severity-all", "--all-track-errors",
        "--units", "mm", "-o", str(drc_zf_out), str(pcb_vf)
    ]
    p_drc_zf = subprocess.run(cmd_drc_zf, capture_output=True, text=True)

    # Run ERC once per with_libs board
    erc_summary = None
    if key.endswith("_with_libs") and key != "PCB2_B_deliv_with_libs":
        erc_out = cdir / f"{key}_erc.json"
        cmd_erc = ["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_out), str(sch_in)]
        p_erc = subprocess.run(cmd_erc, capture_output=True, text=True)
        ed = json.loads(erc_out.read_text(encoding="utf-8"))
        e_viols = [v for sh in ed.get("sheets", []) for v in sh.get("violations", [])]
        erc_summary = {
            "cmd": " ".join(cmd_erc),
            "exit_code": p_erc.returncode,
            "total": len(e_viols),
            "by_severity": dict(Counter(v.get("severity") for v in e_viols)),
            "by_type": dict(Counter(f"{v.get('severity')}:{v.get('type')}" for v in e_viols)),
        }

    def summarize_drc(jp: Path):
        d = json.loads(jp.read_text(encoding="utf-8"))
        viols = d.get("violations", [])
        unconn = d.get("unconnected_items", [])
        parity = d.get("schematic_parity", [])
        return {
            "violations_total": len(viols),
            "by_severity": dict(Counter(v.get("severity") for v in viols)),
            "by_type": dict(Counter(f"{v.get('severity')}:{v.get('type')}" for v in viols)),
            "shorts": sum(1 for v in viols if "short" in str(v.get("type", "")).lower()),
            "errors": sum(1 for v in viols if v.get("severity") == "error"),
            "warnings": sum(1 for v in viols if v.get("severity") == "warning"),
            "unconnected": len(unconn),
            "schematic_parity_count": len(parity),
            "schematic_parity_by_type": dict(Counter(f"{v.get('severity')}:{v.get('type')}" for v in parity)),
            "track_dangling_details": [
                {"desc": v.get("description"), "items": [it.get("description") for it in v.get("items", [])]}
                for v in viols if v.get("type") == "track_dangling"
            ],
        }

    results["cases"][key] = {
        "pcb_in": str(pcb_in.relative_to(work)),
        "pre_fill_size": pre_size,
        "pre_fill_sha256": pre_hash,
        "post_fill_size": post_size,
        "post_fill_sha256": post_hash,
        "zone_fill_ok": bool(fill_ok),
        "board_stats": {k: v for k, v in stats.items() if k not in ("tracks_by_net", "vias_by_net")},
        "tracks_by_net": stats["tracks_by_net"],
        "vias_by_net": stats["vias_by_net"],
        "drc_parity_cmd": " ".join(cmd_drc_parity),
        "drc_parity_rc": p_drc_p.returncode,
        "drc_parity": summarize_drc(drc_parity_out),
        "drc_zonefilled_cmd": " ".join(cmd_drc_zf),
        "drc_zonefilled_rc": p_drc_zf.returncode,
        "drc_zonefilled": summarize_drc(drc_zf_out),
        "erc": erc_summary,
    }

# Compute exact net-by-net copper diff between PCB2_A_exec and PCB2_B_deliv
ta = results["cases"]["PCB2_A_exec_with_libs"]["tracks_by_net"]
tb = results["cases"]["PCB2_B_deliv_with_libs"]["tracks_by_net"]
va = results["cases"]["PCB2_A_exec_with_libs"]["vias_by_net"]
vb = results["cases"]["PCB2_B_deliv_with_libs"]["vias_by_net"]
all_nets = sorted(set(ta) | set(tb) | set(va) | set(vb))
pcb2_diff = []
for n in all_nets:
    if ta.get(n, 0) != tb.get(n, 0) or va.get(n, 0) != vb.get(n, 0):
        pcb2_diff.append({
            "net": n,
            "tracks_A": ta.get(n, 0),
            "tracks_B": tb.get(n, 0),
            "tracks_delta": tb.get(n, 0) - ta.get(n, 0),
            "vias_A": va.get(n, 0),
            "vias_B": vb.get(n, 0),
            "vias_delta": vb.get(n, 0) - va.get(n, 0),
        })
results["pcb2_A_vs_B_copper_diff"] = pcb2_diff

out_json = work / "a0_native_kicad9_results.json"
out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")
for k, v in results["cases"].items():
    dp = v["drc_parity"]
    dz = v["drc_zonefilled"]
    print(f"{k:24s} | trk={v['board_stats']['tracks']:4d} via={v['board_stats']['vias']:3d} | PARITY_DRC: err={dp['errors']} warn={dp['warnings']} unconn={dp['unconnected']} sch_par={dp['schematic_parity_count']} | ZF_DRC: err={dz['errors']} warn={dz['warnings']} unconn={dz['unconnected']} | types={dp['by_type']}")
print(f"\nPCB2 A->B net copper diffs ({len(pcb2_diff)} nets):")
for row in pcb2_diff:
    print(f"  {row['net']:18s} | trk {row['tracks_A']:3d} -> {row['tracks_B']:3d} ({row['tracks_delta']:+3d}) | via {row['vias_A']:2d} -> {row['vias_B']:2d} ({row['vias_delta']:+2d})")
