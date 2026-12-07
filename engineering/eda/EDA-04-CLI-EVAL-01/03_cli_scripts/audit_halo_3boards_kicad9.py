#!/usr/bin/env python3
"""Read-only native KiCad 9.0.9 audit of fixed formal HALO 3-board commit 50de3204 in isolated /tmp."""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import tempfile

WT = pathlib.Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_halo_eda01_repo")
OUT = pathlib.Path("/mnt/c/Users/Admin（无密码）/.gemini/antigravity/brain/001a7b63-ac6e-4410-ad57-506c6b45994e/scratch/eda04_halo_3boards_kicad9_baseline.json")
C_MAIN = "50de3204cc1cda7d2b44dd3dcf0ca77b46478bc0"
C_ANCHOR = "bbb4ee3d46d0f6fe2199a4b716148a5e0646220f"
PREFIX = "engineering/master_r5_r6_r3/eco_staging_candidate/"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> int:
    import pcbnew

    # List all files under eco_staging_candidate at C_MAIN and C_ANCHOR
    def tree_map(commit: str) -> dict[str, str]:
        out = subprocess.check_output(["git", "-C", str(WT), "ls-tree", "-r", commit, PREFIX], text=True)
        m = {}
        for ln in out.splitlines():
            meta, p = ln.split("\t", 1)
            m[p] = meta.split()[2]
        return m

    tm_main = tree_map(C_MAIN)
    tm_anc = tree_map(C_ANCHOR)

    tmpd = pathlib.Path(tempfile.mkdtemp(prefix="halo_3board_audit_"))
    try:
        file_inventory = []
        anchor_mismatches = []
        for rel in sorted(tm_main.keys()):
            raw = subprocess.check_output(["git", "-C", str(WT), "show", f"{C_MAIN}:{rel}"])
            dst = tmpd / rel[len(PREFIX):]
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(raw)
            same = (tm_anc.get(rel) == tm_main[rel])
            if not same:
                anchor_mismatches.append(rel)
            file_inventory.append({
                "repo_path": rel,
                "bytes": len(raw),
                "sha256": sha256_bytes(raw),
                "git_blob_sha1": tm_main[rel],
                "identical_to_bbb4ee3d_anchor": same,
            })

        # Set up isolated fp-lib-table / sym-lib-table in kicad_project if present
        kp = tmpd / "kicad_project"
        boards_spec = [
            ("PCB1", "PCB1_Right_Main_r6r3_eco_staging"),
            ("PCB2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
            ("PCB3", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
        ]
        board_reports = {}
        totals = {
            "footprints": 0,
            "pads": 0,
            "tracks": 0,
            "vias": 0,
            "zones": 0,
            "nets": 0,
            "drc_errors": 0,
            "drc_warnings": 0,
            "drc_unconnected": 0,
            "erc_errors": 0,
            "erc_warnings": 0,
        }

        for bkey, stem in boards_spec:
            pcb_p = kp / f"{stem}.kicad_pcb"
            sch_p = kp / f"{stem}.kicad_sch"
            pro_p = kp / f"{stem}.kicad_pro"
            dru_p = kp / f"{stem}.kicad_dru"
            net_p = kp / f"{stem}.net"

            board = pcbnew.LoadBoard(str(pcb_p))
            fps = list(board.GetFootprints())
            tracks_all = list(board.GetTracks())
            tracks = [t for t in tracks_all if t.GetClass() in ("PCB_TRACK", "PCB_ARC")]
            vias = [t for t in tracks_all if t.GetClass() == "PCB_VIA"]
            zones = list(board.Zones())
            nets = board.GetNetInfo().NetsByNetcode()
            non_empty_nets = [n for code, n in nets.items() if code != 0]

            bbox = board.GetBoardEdgesBoundingBox()
            w_mm = round(pcbnew.ToMM(bbox.GetWidth()), 3)
            h_mm = round(pcbnew.ToMM(bbox.GetHeight()), 3)
            copper_layers = board.GetCopperLayerCount()

            pad_cnt = 0
            fp_libs = {}
            pkg_buckets = {"01005": 0, "0201": 0, "0402": 0, "0603": 0, "DSBGA_BGA": 0, "QFN_LGA_DFN": 0, "FPC_CONN": 0, "OTHER": 0}
            for fp in fps:
                pad_cnt += len(list(fp.Pads()))
                fpid = fp.GetFPIDAsString()
                lib = fpid.split(":")[0] if ":" in fpid else ""
                fp_libs[lib] = fp_libs.get(lib, 0) + 1
                up = fpid.upper()
                if "01005" in up:
                    pkg_buckets["01005"] += 1
                elif "0201" in up:
                    pkg_buckets["0201"] += 1
                elif "0402" in up:
                    pkg_buckets["0402"] += 1
                elif "0603" in up:
                    pkg_buckets["0603"] += 1
                elif "DSBGA" in up or "BGA" in up or "WLP" in up:
                    pkg_buckets["DSBGA_BGA"] += 1
                elif any(k in up for k in ("QFN", "LGA", "DFN", "WSON", "SON", "UDFN")):
                    pkg_buckets["QFN_LGA_DFN"] += 1
                elif any(k in up for k in ("FH35", "DF40", "FPC", "USB", "POGO")):
                    pkg_buckets["FPC_CONN"] += 1
                else:
                    pkg_buckets["OTHER"] += 1

            # Run native kicad-cli pcb drc
            drc_out = tmpd / f"{bkey}_drc.json"
            cp_drc = subprocess.run(
                ["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--units", "mm", "-o", str(drc_out), str(pcb_p)],
                capture_output=True, text=True, timeout=60,
            )
            drc_doc = json.loads(drc_out.read_text(encoding="utf-8")) if drc_out.exists() else {}
            viols = drc_doc.get("violations", [])
            unconn = drc_doc.get("unconnected_items", [])
            drc_err = sum(1 for v in viols if v.get("severity") == "error")
            drc_warn = sum(1 for v in viols if v.get("severity") == "warning")
            viol_by_type = {}
            for v in viols:
                k = f"{v.get('severity')}:{v.get('type')}"
                viol_by_type[k] = viol_by_type.get(k, 0) + 1

            # Run native kicad-cli sch erc
            erc_out = tmpd / f"{bkey}_erc.json"
            cp_erc = subprocess.run(
                ["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_out), str(sch_p)],
                capture_output=True, text=True, timeout=60,
            )
            erc_doc = json.loads(erc_out.read_text(encoding="utf-8")) if erc_out.exists() else {}
            erc_viols = [v for sh in erc_doc.get("sheets", []) for v in sh.get("violations", [])]
            erc_err = sum(1 for v in erc_viols if v.get("severity") == "error")
            erc_warn = sum(1 for v in erc_viols if v.get("severity") == "warning")

            # Also export native KiCad netlist from sch for reference
            sch_net_out = tmpd / f"{bkey}_exported.net"
            cp_net = subprocess.run(
                ["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(sch_net_out), str(sch_p)],
                capture_output=True, text=True, timeout=60,
            )

            brep = {
                "board_key": bkey,
                "stem": stem,
                "files_sha256": {
                    "kicad_pcb": sha256_bytes(pcb_p.read_bytes()),
                    "kicad_sch": sha256_bytes(sch_p.read_bytes()),
                    "kicad_pro": sha256_bytes(pro_p.read_bytes()),
                    "kicad_dru": sha256_bytes(dru_p.read_bytes()),
                    "net": sha256_bytes(net_p.read_bytes()) if net_p.exists() else None,
                },
                "pcb_format_version": board.GetFileFormatVersionAtLoad(),
                "copper_layer_count": copper_layers,
                "outline_bbox_mm": {"width_mm": w_mm, "height_mm": h_mm},
                "footprints_count": len(fps),
                "pads_count": pad_cnt,
                "tracks_count": len(tracks),
                "vias_count": len(vias),
                "zones_count": len(zones),
                "non_empty_nets_count": len(non_empty_nets),
                "footprint_libraries": fp_libs,
                "package_buckets": pkg_buckets,
                "drc": {
                    "exit_code": cp_drc.returncode,
                    "errors": drc_err,
                    "warnings": drc_warn,
                    "unconnected_items": len(unconn),
                    "violations_by_type": viol_by_type,
                },
                "erc": {
                    "exit_code": cp_erc.returncode,
                    "errors": erc_err,
                    "warnings": erc_warn,
                },
                "sch_netlist_export_rc": cp_net.returncode,
            }
            board_reports[bkey] = brep
            totals["footprints"] += len(fps)
            totals["pads"] += pad_cnt
            totals["tracks"] += len(tracks)
            totals["vias"] += len(vias)
            totals["zones"] += len(zones)
            totals["nets"] += len(non_empty_nets)
            totals["drc_errors"] += drc_err
            totals["drc_warnings"] += drc_warn
            totals["drc_unconnected"] += len(unconn)
            totals["erc_errors"] += erc_err
            totals["erc_warnings"] += erc_warn

        report = {
            "schema": "halo_3boards_kicad9_native_baseline_v1",
            "fixed_formal_commit": C_MAIN,
            "fixed_copper_anchor_commit": C_ANCHOR,
            "kicad_cli_version": subprocess.check_output(["kicad-cli", "--version"], text=True).strip(),
            "pcbnew_version": pcbnew.Version(),
            "eco_staging_file_count": len(file_inventory),
            "anchor_mismatches_count": len(anchor_mismatches),
            "anchor_mismatches": anchor_mismatches,
            "all_formal_files_identical_to_bbb4ee3d_anchor": (len(anchor_mismatches) == 0),
            "historical_reference_baseline": {
                "footprints": 338, "tracks": 86, "vias": 0, "unconnected": 815, "drc_warnings": 189
            },
            "live_native_kicad9_totals": totals,
            "boards": board_reports,
            "file_inventory": file_inventory,
        }
        OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({
            "anchor_identical": report["all_formal_files_identical_to_bbb4ee3d_anchor"],
            "file_count": len(file_inventory),
            "totals": totals,
            "per_board": {
                k: {
                    "fps": v["footprints_count"], "pads": v["pads_count"], "tracks": v["tracks_count"],
                    "vias": v["vias_count"], "layers": v["copper_layer_count"],
                    "bbox_mm": v["outline_bbox_mm"], "drc": v["drc"], "erc": v["erc"],
                    "pkgs": v["package_buckets"],
                } for k, v in board_reports.items()
            },
        }, indent=2, ensure_ascii=False))
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
