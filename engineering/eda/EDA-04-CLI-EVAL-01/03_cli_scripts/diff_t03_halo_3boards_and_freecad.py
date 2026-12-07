#!/usr/bin/env python3
"""Deep 12-dimension quantitative diff: KiCad 9.0.9 truth vs JLCEDA Pro 4.1.126 imported HALO 3 boards + FreeCAD 1.1.3 STEP check."""
from __future__ import annotations

import json
import math
import pathlib
import subprocess

SCRATCH = pathlib.Path("/mnt/c/Users/Admin（无密码）/.gemini/antigravity/brain/001a7b63-ac6e-4410-ad57-506c6b45994e/scratch/eda04_t03_truth")
FREECAD_CMD = "/mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd"


def measure_steps_in_freecad(step_paths: dict[str, str]) -> dict:
    """Invoke FreeCAD 1.1.3 headless to load each STEP file and measure exact 3D bounding box, solids, faces, volume."""
    fc_script = SCRATCH / "_measure_steps_fc.py"
    out_json = SCRATCH / "_freecad_steps.json"
    fc_script.write_text(
        "import json, Part\n"
        f"paths = {json.dumps(step_paths)}\n"
        "res = {}\n"
        "for k, p in paths.items():\n"
        "    try:\n"
        "        sh = Part.Shape()\n"
        "        sh.read(p)\n"
        "        bb = sh.BoundBox\n"
        "        res[k] = {\n"
        "            'ok': True,\n"
        "            'solids': len(sh.Solids),\n"
        "            'faces': len(sh.Faces),\n"
        "            'volume_mm3': round(sh.Volume, 4),\n"
        "            'x_len_mm': round(bb.XLength, 4),\n"
        "            'y_len_mm': round(bb.YLength, 4),\n"
        "            'z_len_mm': round(bb.ZLength, 4),\n"
        "        }\n"
        "    except Exception as e:\n"
        "        res[k] = {'ok': False, 'error': str(e)}\n"
        f"open({json.dumps(str(out_json))}, 'w', encoding='utf-8').write(json.dumps(res, indent=2))\n",
        encoding="utf-8",
    )
    cp = subprocess.run([FREECAD_CMD, str(fc_script)], capture_output=True, text=True, timeout=120)
    if out_json.exists():
        data = json.loads(out_json.read_text(encoding="utf-8"))
    else:
        data = {"error": "freecad_no_output", "rc": cp.returncode, "stderr": cp.stderr[-500:]}
    return {"freecad_rc": cp.returncode, "results": data}


def main() -> int:
    truth = json.loads((SCRATCH / "halo_3boards_truth.json").read_text(encoding="utf-8"))
    imp_raw = json.loads((SCRATCH / "halo_3boards_lceda_import_raw.json").read_text(encoding="utf-8"))

    # Measure all 6 STEP files (3 KiCad + 3 JLCEDA) in FreeCAD 1.1.3!
    step_map = {}
    for bkey in ("PCB1", "PCB2", "PCB3"):
        k_step = SCRATCH / f"{bkey}_kicad9.step"
        l_step = SCRATCH / f"{bkey}_lceda.step"
        if k_step.exists():
            step_map[f"{bkey}_kicad9"] = str(k_step)
        if l_step.exists():
            step_map[f"{bkey}_lceda"] = str(l_step)
    fc_data = measure_steps_in_freecad(step_map)

    diff_report = {
        "schema": "eda04_t03_halo_3boards_compatibility_diff_v1",
        "kicad_version": "9.0.9",
        "lceda_version": "4.1.126.e878aa07",
        "freecad_version": "1.1.3",
        "online_backup_files_after": imp_raw.get("online_backup_files_after"),
        "freecad_step_comparison": fc_data,
        "boards": {},
    }

    for bkey in ("PCB1", "PCB2", "PCB3"):
        kt = truth[bkey]
        lb = imp_raw["boards"][bkey]
        val = ((lb.get("inspect_imported") or {}).get("json") or {}).get("value") or {}
        pa = val.get("pcbAudit") or {}
        sa = val.get("schAudit") or {}
        reopen = ((lb.get("reopen_verify") or {}).get("json") or {}).get("value") or {}

        # 1. RefDes comparison (PCB & SCH)
        k_comps = kt["components"]
        l_comps = {c["des"]: c for c in (pa.get("components") or []) if c.get("des")}
        k_refs = set(k_comps.keys())
        l_refs = set(l_comps.keys())
        missing_in_lceda = sorted(k_refs - l_refs)
        extra_in_lceda = sorted(l_refs - k_refs)

        # Filter SCH designators (exclude power flags / net flags / sheet symbols without standard component RefDes)
        sch_all_des = sa.get("designators") or []
        sch_part_des = sorted({
            d["des"] for d in sch_all_des
            if d.get("des") and not str(d["des"]).startswith("#") and d.get("ctype") in (None, "part", "Part", 1)
        })
        sch_by_ctype: dict[str, int] = {}
        for d in sch_all_des:
            ct = str(d.get("ctype"))
            sch_by_ctype[ct] = sch_by_ctype.get(ct, 0) + 1

        # 2. Pin/pad count & pad-net connectivity diff per component
        pad_count_mismatches = []
        pin_net_mismatches = []
        coord_deltas_mm = []
        rot_mismatches = []
        layer_mismatches = []
        key_pkg_checks = []

        # Determine common coordinate offset (KiCad uses Y-down mm; EasyEDA uses Y-up mil -> y_lceda_mm ≈ offset_y - y_kicad_mm)
        shared_refs = sorted(k_refs & l_refs)
        dx_vals, dy_sum_vals, dy_diff_vals = [], [], []
        for r in shared_refs:
            kc, lc = k_comps[r], l_comps[r]
            if lc["x_mm"] is not None and lc["y_mm"] is not None:
                dx_vals.append(lc["x_mm"] - kc["x_mm"])
                dy_sum_vals.append(lc["y_mm"] + kc["y_mm"])
                dy_diff_vals.append(lc["y_mm"] - kc["y_mm"])
        med_dx = sorted(dx_vals)[len(dx_vals) // 2] if dx_vals else 0.0
        # Pick whichever Y convention (Y-flipped vs Y-same) has smaller spread
        spread_sum = max(dy_sum_vals) - min(dy_sum_vals) if dy_sum_vals else 999
        spread_diff = max(dy_diff_vals) - min(dy_diff_vals) if dy_diff_vals else 999
        y_inverted = spread_sum < spread_diff
        med_dy = (sorted(dy_sum_vals)[len(dy_sum_vals) // 2] if y_inverted else sorted(dy_diff_vals)[len(dy_diff_vals) // 2]) if dy_sum_vals else 0.0

        l_net_pins: dict[str, list[str]] = {}
        for r in shared_refs:
            kc, lc = k_comps[r], l_comps[r]
            if kc["pad_count"] != lc["pad_count"]:
                pad_count_mismatches.append({"ref": r, "fpid": kc["fpid"], "kicad_pads": kc["pad_count"], "lceda_pads": lc["pad_count"]})

            # Compare pad->net map (normalize pad numbers & nets)
            k_pnet = {}
            for p in kc["pads"]:
                k_pnet.setdefault(str(p["num"]), set()).add(str(p["net"] or ""))
            l_pnet = {}
            for p in (lc.get("pads") or []):
                pnum = str(p.get("num") or "")
                pnet = str(p.get("net") or "")
                l_pnet.setdefault(pnum, set()).add(pnet)
                if pnet:
                    l_net_pins.setdefault(pnet, []).append(f"{r}.{pnum}")
            for pnum in sorted(set(k_pnet.keys()) | set(l_pnet.keys())):
                kn = sorted(k_pnet.get(pnum, set()))
                ln = sorted(l_pnet.get(pnum, set()))
                if kn != ln:
                    pin_net_mismatches.append({"ref": r, "pin": pnum, "kicad_net": kn, "lceda_net": ln})

            # Coordinate delta after rigid origin/Y-axis alignment
            if lc["x_mm"] is not None and lc["y_mm"] is not None:
                ex = abs((lc["x_mm"] - kc["x_mm"]) - med_dx)
                ey = abs(((lc["y_mm"] + kc["y_mm"]) - med_dy) if y_inverted else ((lc["y_mm"] - kc["y_mm"]) - med_dy))
                err = round(math.hypot(ex, ey), 4)
                coord_deltas_mm.append((err, r, kc["x_mm"], kc["y_mm"], lc["x_mm"], lc["y_mm"]))

            # Rotation delta (mod 360)
            if lc["rot"] is not None:
                kr = kc["rot_deg"] % 360
                lr = float(lc["rot"]) % 360
                drot = min(abs(kr - lr), 360 - abs(kr - lr))
                if drot > 0.1:
                    rot_mismatches.append({"ref": r, "kicad_rot": kc["rot_deg"], "lceda_rot": lc["rot"], "delta_deg": round(drot, 2)})

            # Layer check (KiCad F.Cu <-> JLCEDA layer 1, B.Cu <-> layer 2)
            exp_lid = 1 if kc["layer"] == "F.Cu" else (2 if kc["layer"] == "B.Cu" else None)
            if exp_lid is not None and lc["layer"] != exp_lid:
                layer_mismatches.append({"ref": r, "kicad_layer": kc["layer"], "lceda_layer": lc["layer"]})

            # Track DSBGA / QFN / FPC / 0201 / 0402 representatives
            up = kc["fpid"].upper()
            if any(tag in up for tag in ("DSBGA", "ESP32", "BMI270", "BQ25170", "FH35", "DF40", "USB4110")):
                key_pkg_checks.append({
                    "ref": r, "fpid": kc["fpid"],
                    "kicad_pads": kc["pad_count"], "lceda_pads": lc["pad_count"],
                    "pad_match": kc["pad_count"] == lc["pad_count"],
                })

        for k in l_net_pins:
            l_net_pins[k] = sorted(l_net_pins[k])

        # Netlist comparison (by exact pin-set signature, catching renamed nets or broken connections!)
        k_net_names = set(kt["net_pins"].keys())
        l_net_names = set(l_net_pins.keys())
        k_pinset_to_net = {tuple(v): k for k, v in kt["net_pins"].items() if len(v) > 1}
        l_pinset_to_net = {tuple(v): k for k, v in l_net_pins.items() if len(v) > 1}
        matched_multi_pin_nets = len(set(k_pinset_to_net.keys()) & set(l_pinset_to_net.keys()))
        missing_multi_pin_nets = [
            {"kicad_net": k_pinset_to_net[ps], "pins": list(ps)[:8], "pin_count": len(ps)}
            for ps in sorted(set(k_pinset_to_net.keys()) - set(l_pinset_to_net.keys()))
        ]

        # Copper layer active count from JLCEDA stackup / layers
        active_cu_layers = [
            l for l in (pa.get("copperLayersMeta") or [])
            if l.get("status") in (1, 2, True) or l.get("id") in (1, 2)
        ]

        coord_deltas_mm.sort(reverse=True)
        max_coord_err = coord_deltas_mm[0][0] if coord_deltas_mm else None

        fc_k = (fc_data.get("results") or {}).get(f"{bkey}_kicad9") or {}
        fc_l = (fc_data.get("results") or {}).get(f"{bkey}_lceda") or {}
        step_dim_delta = None
        if fc_k.get("ok") and fc_l.get("ok"):
            step_dim_delta = {
                "dx_mm": round(abs(fc_l["x_len_mm"] - fc_k["x_len_mm"]), 4),
                "dy_mm": round(abs(fc_l["y_len_mm"] - fc_k["y_len_mm"]), 4),
                "dz_mm": round(abs(fc_l["z_len_mm"] - fc_k["z_len_mm"]), 4),
                "kicad_bbox_mm": [fc_k["x_len_mm"], fc_k["y_len_mm"], fc_k["z_len_mm"]],
                "lceda_bbox_mm": [fc_l["x_len_mm"], fc_l["y_len_mm"], fc_l["z_len_mm"]],
            }

        diff_report["boards"][bkey] = {
            "1_component_counts": {
                "kicad_pcb_comps": len(k_refs),
                "lceda_pcb_comps": len(l_refs),
                "pcb_refdes_exact_match": (len(missing_in_lceda) == 0 and len(extra_in_lceda) == 0),
                "missing_in_lceda": missing_in_lceda,
                "extra_in_lceda": extra_in_lceda,
                "lceda_sch_raw_primitives": sa.get("rawCompCount"),
                "lceda_sch_by_ctype": sch_by_ctype,
                "lceda_sch_nonflag_designators_count": len(sch_part_des),
            },
            "2_pin_and_pad_mapping": {
                "kicad_total_pads": kt["total_pads"],
                "lceda_total_pads": pa.get("totalPadsStandalone"),
                "pad_count_mismatches_count": len(pad_count_mismatches),
                "pad_count_mismatches": pad_count_mismatches[:15],
                "pin_net_mismatches_count": len(pin_net_mismatches),
                "pin_net_mismatches_sample": pin_net_mismatches[:20],
            },
            "3_electrical_netlist": {
                "kicad_non_empty_nets": len(k_net_names),
                "lceda_non_empty_nets": len(l_net_names),
                "kicad_multi_pin_nets": len(k_pinset_to_net),
                "lceda_multi_pin_nets": len(l_pinset_to_net),
                "exact_pinset_matched_nets": matched_multi_pin_nets,
                "missing_or_altered_multi_pin_nets_count": len(missing_multi_pin_nets),
                "missing_or_altered_sample": missing_multi_pin_nets[:12],
                "nets_only_in_kicad_sample": sorted(k_net_names - l_net_names)[:12],
                "nets_only_in_lceda_sample": sorted(l_net_names - k_net_names)[:12],
            },
            "4_5_6_custom_and_fine_packages": {
                "key_packages_checked": key_pkg_checks,
                "all_key_packages_pad_exact": all(x["pad_match"] for x in key_pkg_checks),
            },
            "7_geometry_and_coordinates": {
                "y_axis_inverted_between_tools": y_inverted,
                "origin_shift_mm": {"dx": round(med_dx, 4), "dy": round(med_dy, 4)},
                "max_component_coord_error_mm": max_coord_err,
                "top5_coord_deltas_mm": coord_deltas_mm[:5],
                "rotation_mismatches_count": len(rot_mismatches),
                "rotation_mismatches_sample": rot_mismatches[:10],
                "layer_mismatches_count": len(layer_mismatches),
                "layer_mismatches_sample": layer_mismatches[:10],
                "kicad_outline_mm": kt["outline_mm"],
                "lceda_api_outline_mm": pa.get("outlineMm"),
            },
            "8_9_copper_tracks_vias_and_stackup": {
                "kicad_tracks": kt["tracks_count"],
                "lceda_tracks": pa.get("copperTracksCount"),
                "kicad_vias": kt["vias_count"],
                "lceda_vias": pa.get("viasCount"),
                "kicad_copper_layers": kt["copper_layers"],
                "lceda_active_copper_layers_count": len(active_cu_layers),
                "lceda_active_copper_layers": active_cu_layers,
                "lceda_stackup_entries": pa.get("stackupCount"),
            },
            "10_drc_and_rules": {
                "kicad_dru_custom_rules_present": bool(kt["kicad_dru_text"].strip()),
                "lceda_rule_config_name": pa.get("ruleConfigName"),
                "lceda_drc_detailed": pa.get("drcDetailed"),
                "lceda_format_validate": lb.get("format_validate"),
            },
            "11_step_freecad_geometry": {
                "step_dim_delta": step_dim_delta,
                "kicad_step_freecad": fc_k,
                "lceda_step_freecad": fc_l,
            },
            "12_save_reopen_consistency": {
                "saved_ok": pa.get("saved"),
                "wait_persist_ready": pa.get("waitP"),
                "reopen_counts": reopen,
                "reopen_exact_match": (
                    reopen.get("compCount") == pa.get("componentCount")
                    and reopen.get("linesTotal") == pa.get("linesTotal")
                    and reopen.get("viasCount") == pa.get("viasCount")
                ),
            },
        }

    out_p = SCRATCH / "halo_3boards_compatibility_diff.json"
    out_p.write_text(json.dumps(diff_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # Compact executive printout
    brief = {}
    for bkey in ("PCB1", "PCB2", "PCB3"):
        b = diff_report["boards"][bkey]
        brief[bkey] = {
            "refdes_exact": b["1_component_counts"]["pcb_refdes_exact_match"],
            "pad_mismatches": b["2_pin_and_pad_mapping"]["pad_count_mismatches_count"],
            "pin_net_mismatches": b["2_pin_and_pad_mapping"]["pin_net_mismatches_count"],
            "multi_pin_nets_matched": f"{b['3_electrical_netlist']['exact_pinset_matched_nets']}/{b['3_electrical_netlist']['kicad_multi_pin_nets']}",
            "max_coord_err_mm": b["7_geometry_and_coordinates"]["max_component_coord_error_mm"],
            "rot_mismatches": b["7_geometry_and_coordinates"]["rotation_mismatches_count"],
            "layer_mismatches": b["7_geometry_and_coordinates"]["layer_mismatches_count"],
            "tracks_k_vs_l": f"{b['8_9_copper_tracks_vias_and_stackup']['kicad_tracks']} vs {b['8_9_copper_tracks_vias_and_stackup']['lceda_tracks']}",
            "layers_k_vs_l": f"{b['8_9_copper_tracks_vias_and_stackup']['kicad_copper_layers']} vs {b['8_9_copper_tracks_vias_and_stackup']['lceda_active_copper_layers_count']}",
            "drc_by_rule": (b["10_drc_and_rules"]["lceda_drc_detailed"] or {}).get("byRule"),
            "step_delta": b["11_step_freecad_geometry"]["step_dim_delta"],
            "reopen_exact": b["12_save_reopen_consistency"]["reopen_exact_match"],
        }
    print(json.dumps(brief, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
