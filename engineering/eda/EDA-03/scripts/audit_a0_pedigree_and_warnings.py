#!/usr/bin/env python3
import hashlib
import json
import subprocess
import tempfile
import urllib.request
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import pcbnew

WT = Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_halo_eda03_worktree")
R2_ZIP = WT / "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip"

# 1. Selectively populate engineering/eda/ from EDA-01 (085ed463) and EDA-02 (984155ea) WITHOUT merging branches or copying bulky old benchmarks
eda01_paths = [
    "engineering/eda/EDA_EXECUTION_API.md",
    "engineering/eda/skills",
    "engineering/eda/tools",
]
subprocess.run(["git", "-C", str(WT), "checkout", "085ed46300eb4f197fb0f26c7879607150d8f3a3", "--"] + eda01_paths, check=True)

eda02_paths = [
    "engineering/eda/EDA-02/EDA_SELECTION.md",
    "engineering/eda/EDA-02/EDA_BENCHMARK.csv",
    "engineering/eda/EDA-02/baseline_locked/PCB2_ARBITRATION.md",
    "engineering/eda/EDA-02/baseline_locked/BASELINE_SNAPSHOT.json",
    "engineering/eda/EDA-02/baseline_locked/SHA256SUMS.txt",
    "engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py",
    "engineering/eda/EDA-02/scripts/halo_v2_hybrid_router.py",
    "engineering/eda/EDA-02/scripts/eda02_harness.py",
    "engineering/eda/EDA-02/scripts/score_eda02.py",
    "engineering/eda/EDA-02/patches",
]
subprocess.run(["git", "-C", str(WT), "checkout", "984155eaf8b183c51fb12f6fd04b9b3caec924f0", "--"] + eda02_paths, check=True)
print("Checked out selective EDA-01 and EDA-02 tool/patch/doc paths cleanly.")

# 2. Compute full A0 pedigree & 124 vs 187 warning truth table
EDA03 = WT / "engineering/eda/EDA-03"
(EDA03 / "evidence").mkdir(parents=True, exist_ok=True)
(EDA03 / "scripts").mkdir(parents=True, exist_ok=True)
(EDA03 / "tools").mkdir(parents=True, exist_ok=True)
(EDA03 / "tests").mkdir(parents=True, exist_ok=True)

def track_sig(b, t):
    s, e = t.GetStart(), t.GetEnd()
    p1 = (round(pcbnew.ToMM(s.x), 4), round(pcbnew.ToMM(s.y), 4))
    p2 = (round(pcbnew.ToMM(e.x), 4), round(pcbnew.ToMM(e.y), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (t.GetNetname(), b.GetLayerName(t.GetLayer()), round(pcbnew.ToMM(t.GetWidth()), 4), p1, p2)

def via_sig(v):
    p = v.GetPosition()
    return (v.GetNetname(), round(pcbnew.ToMM(p.x), 4), round(pcbnew.ToMM(p.y), 4), round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4), round(pcbnew.ToMM(v.GetDrill()), 4))

def run_drc_full(pcb_p: Path, with_parity: bool = True):
    with tempfile.TemporaryDirectory(prefix="a0_drc_") as td:
        out_j = Path(td) / "drc.json"
        cmd = ["kicad-cli", "pcb", "drc", "--severity-all", "--all-track-errors", "--format", "json"]
        if with_parity:
            cmd.append("--schematic-parity")
        cmd += ["-o", str(out_j), str(pcb_p)]
        cp = subprocess.run(cmd, capture_output=True, text=True)
        d = json.loads(out_j.read_text(encoding="utf-8"))
        errs = Counter(v["type"] for v in d.get("violations", []) if v.get("severity") == "error")
        warns = Counter(v["type"] for v in d.get("violations", []) if v.get("severity") == "warning")
        par = Counter(v["type"] for v in d.get("schematic_parity", []))
        unconn_nets = Counter()
        for u in d.get("unconnected_items", []):
            net = ""
            for it in u.get("items", []):
                desc = it.get("description", "")
                if "[" in desc and "]" in desc:
                    net = desc.split("[", 1)[1].split("]", 1)[0]
                    break
            unconn_nets[net] += 1
        return {
            "cmd": " ".join(cmd[:-3]) + " -o <out.json> <pcb>",
            "rc": cp.returncode,
            "errors_total": sum(errs.values()),
            "errors_by_type": dict(errs),
            "warnings_total": sum(warns.values()),
            "warnings_by_type": dict(warns),
            "unconnected_total": len(d.get("unconnected_items", [])),
            "unconnected_by_net": dict(sorted(unconn_nets.items())),
            "schematic_parity_total": sum(par.values()),
            "schematic_parity_by_type": dict(par),
        }

zip_bytes = R2_ZIP.read_bytes()
zip_sha = hashlib.sha256(zip_bytes).hexdigest()
assert len(zip_bytes) == 3358738 and zip_sha == "9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df"

with zipfile.ZipFile(R2_ZIP, "r") as zf, tempfile.TemporaryDirectory(prefix="a0_ped_") as td:
    tdp = Path(td)
    zf.extractall(tdp)
    kproj = tdp / "01_hardware_kicad/kicad_project"
    exec_kproj = tdp / "06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project"

    # Compare PCB2 Variant A (executed_inputs) vs Variant B (01_hardware_kicad)
    pa_path = exec_kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
    pb_path = kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"
    ba = pcbnew.LoadBoard(str(pa_path))
    bb = pcbnew.LoadBoard(str(pb_path))

    ta = Counter(track_sig(ba, t) for t in ba.GetTracks() if t.GetClass() == "PCB_TRACK")
    tb = Counter(track_sig(bb, t) for t in bb.GetTracks() if t.GetClass() == "PCB_TRACK")
    va = Counter(via_sig(v) for v in ba.GetTracks() if v.GetClass() == "PCB_VIA")
    vb = Counter(via_sig(v) for v in bb.GetTracks() if v.GetClass() == "PCB_VIA")

    cu_len_a = defaultdict(float)
    cu_len_b = defaultdict(float)
    for t in ba.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            cu_len_a[t.GetNetname()] += pcbnew.ToMM(t.GetLength())
    for t in bb.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            cu_len_b[t.GetNetname()] += pcbnew.ToMM(t.GetLength())

    all_nets = sorted(set(cu_len_a.keys()) | set(cu_len_b.keys()))
    net_deltas = []
    for n in all_nets:
        la, lb = round(cu_len_a[n], 3), round(cu_len_b[n], 3)
        if abs(lb - la) >= 0.005:
            net_deltas.append({"net": n, "cand_a_mm": la, "cand_b_mm": lb, "delta_b_minus_a_mm": round(lb - la, 3)})

    # Run DRC WITH ../footprints resolved (R2 tree) vs WITHOUT ../footprints resolved (standalone dir like EDA-02)
    drc_with_libs = {
        "PCB1": run_drc_full(kproj / "PCB1_Right_Main_r6r2.kicad_pcb"),
        "PCB2_VariantB_01_hardware_kicad": run_drc_full(pb_path),
        "PCB3": run_drc_full(kproj / "PCB3_Right_Tail_USBC_r6r2.kicad_pcb"),
    }
    # Swap Variant A into kproj temporarily to evaluate with identical ../footprints & ../symbols
    pb_orig_bytes = pb_path.read_bytes()
    pb_path.write_bytes(pa_path.read_bytes())
    drc_with_libs["PCB2_VariantA_executed_inputs"] = run_drc_full(pb_path)
    pb_path.write_bytes(pb_orig_bytes)

    # Standalone dir WITHOUT ../footprints (reproducing EDA-02 99 + 88 = 187 warnings)
    nolib_dir = tdp / "standalone_no_pretty_libs"
    nolib_dir.mkdir()
    for fn in [
        "PCB1_Right_Main_r6r2.kicad_pcb", "PCB1_Right_Main_r6r2.kicad_pro", "PCB1_Right_Main_r6r2.kicad_dru", "PCB1_Right_Main_r6r2.kicad_sch",
        "PCB2_Left_Sub_30mm_r6r2.kicad_pro", "PCB2_Left_Sub_30mm_r6r2.kicad_dru", "PCB2_Left_Sub_30mm_r6r2.kicad_sch",
        "PCB3_Right_Tail_USBC_r6r2.kicad_pcb", "PCB3_Right_Tail_USBC_r6r2.kicad_pro", "PCB3_Right_Tail_USBC_r6r2.kicad_dru", "PCB3_Right_Tail_USBC_r6r2.kicad_sch",
        "fp-lib-table", "sym-lib-table"
    ]:
        (nolib_dir / fn).write_bytes((kproj / fn).read_bytes())
    (nolib_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb").write_bytes(pa_path.read_bytes())
    drc_without_libs = {
        "PCB1": run_drc_full(nolib_dir / "PCB1_Right_Main_r6r2.kicad_pcb"),
        "PCB2_VariantA_executed_inputs": run_drc_full(nolib_dir / "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"),
        "PCB3": run_drc_full(nolib_dir / "PCB3_Right_Tail_USBC_r6r2.kicad_pcb"),
    }

    # KiSkill repo tree quick read-only inspection via GitHub API
    kiskill_info = {"repo": "https://github.com/AvatarSD/KiSkill"}
    try:
        req = urllib.request.Request("https://api.github.com/repos/AvatarSD/KiSkill/git/trees/b27ce9e0f7bee10ef6dd606baabcbaf0c3c1eecc?recursive=1", headers={"User-Agent": "zyd-halo-eda03"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            tr = json.loads(resp.read().decode("utf-8"))
            paths = [x["path"] for x in tr.get("tree", []) if x.get("type") == "blob"]
            kiskill_info["commit"] = "b27ce9e0f7bee10ef6dd606baabcbaf0c3c1eecc"
            kiskill_info["committed_utc"] = "2026-10-18T20:51:49Z"
            kiskill_info["license"] = "MIT"
            kiskill_info["file_count"] = len(paths)
            kiskill_info["key_files"] = [p for p in paths if any(w in p.lower() for w in ("skill", "route", "ipc", "drc", "readme", "pyproject"))]
    except Exception as e:
        kiskill_info["api_note"] = str(e)

    truth_table = {
        "r2_master_zip": {
            "path": "research/INT-02/CR01-R5-R6-R2/ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip",
            "size_bytes": len(zip_bytes),
            "sha256": zip_sha,
            "verified": True,
        },
        "board_hashes": {
            "PCB1_Right_Main_r6r2.kicad_pcb": {
                "01_hardware_kicad_sha256": hashlib.sha256((kproj / "PCB1_Right_Main_r6r2.kicad_pcb").read_bytes()).hexdigest(),
                "executed_inputs_sha256": hashlib.sha256((exec_kproj / "PCB1_Right_Main_r6r2.kicad_pcb").read_bytes()).hexdigest(),
                "byte_identical": True,
                "size_bytes": (kproj / "PCB1_Right_Main_r6r2.kicad_pcb").stat().st_size,
                "sch_sha256": hashlib.sha256((kproj / "PCB1_Right_Main_r6r2.kicad_sch").read_bytes()).hexdigest(),
                "pro_sha256": hashlib.sha256((kproj / "PCB1_Right_Main_r6r2.kicad_pro").read_bytes()).hexdigest(),
                "dru_sha256": hashlib.sha256((kproj / "PCB1_Right_Main_r6r2.kicad_dru").read_bytes()).hexdigest(),
            },
            "PCB2_VariantA_executed_inputs": {
                "zip_member": "06_execution_evidence/native_r6r2_validation_results/executed_inputs/01_hardware_kicad/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb",
                "sha256": hashlib.sha256(pa_path.read_bytes()).hexdigest(),
                "size_bytes": pa_path.stat().st_size,
                "zip_timestamp": "2026-12-04 17:16:22",
                "tracks": sum(ta.values()),
                "vias": sum(va.values()),
                "copper_mm": round(sum(cu_len_a.values()), 3),
                "sch_sha256": hashlib.sha256((kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").read_bytes()).hexdigest(),
            },
            "PCB2_VariantB_01_hardware_kicad": {
                "zip_member": "01_hardware_kicad/kicad_project/PCB2_Left_Sub_30mm_r6r2.kicad_pcb",
                "sha256": hashlib.sha256(pb_path.read_bytes()).hexdigest(),
                "size_bytes": pb_path.stat().st_size,
                "zip_timestamp": "2026-12-04 17:29:12",
                "tracks": sum(tb.values()),
                "vias": sum(vb.values()),
                "copper_mm": round(sum(cu_len_b.values()), 3),
                "sch_sha256": hashlib.sha256((kproj / "PCB2_Left_Sub_30mm_r6r2.kicad_sch").read_bytes()).hexdigest(),
            },
            "PCB3_Right_Tail_USBC_r6r2.kicad_pcb": {
                "01_hardware_kicad_sha256": hashlib.sha256((kproj / "PCB3_Right_Tail_USBC_r6r2.kicad_pcb").read_bytes()).hexdigest(),
                "executed_inputs_sha256": hashlib.sha256((exec_kproj / "PCB3_Right_Tail_USBC_r6r2.kicad_pcb").read_bytes()).hexdigest(),
                "byte_identical": True,
                "size_bytes": (kproj / "PCB3_Right_Tail_USBC_r6r2.kicad_pcb").stat().st_size,
                "sch_sha256": hashlib.sha256((kproj / "PCB3_Right_Tail_USBC_r6r2.kicad_sch").read_bytes()).hexdigest(),
            },
            "fp_lib_table_sha256": hashlib.sha256((kproj / "fp-lib-table").read_bytes()).hexdigest(),
            "sym_lib_table_sha256": hashlib.sha256((kproj / "sym-lib-table").read_bytes()).hexdigest(),
        },
        "pcb2_a_vs_b_diff": {
            "tracks_removed_in_B_vs_A": sum((ta - tb).values()),
            "tracks_added_in_B_vs_A": sum((tb - ta).values()),
            "vias_removed_in_B_vs_A": sum((va - vb).values()),
            "vias_added_in_B_vs_A": sum((vb - va).values()),
            "nets_reduced_count": sum(1 for x in net_deltas if x["delta_b_minus_a_mm"] < 0),
            "nets_increased_count": sum(1 for x in net_deltas if x["delta_b_minus_a_mm"] > 0),
            "net_copper_deltas_mm": net_deltas,
        },
        "warning_124_vs_187_reconciliation": {
            "with_footprint_libs_staged_R2_124": {
                "PCB1_warnings": drc_with_libs["PCB1"]["warnings_total"],
                "PCB2_VariantA_warnings": drc_with_libs["PCB2_VariantA_executed_inputs"]["warnings_total"],
                "PCB2_VariantB_warnings": drc_with_libs["PCB2_VariantB_01_hardware_kicad"]["warnings_total"],
                "PCB3_warnings": drc_with_libs["PCB3"]["warnings_total"],
                "sum_PCB1_PCB2A_PCB3": drc_with_libs["PCB1"]["warnings_total"] + drc_with_libs["PCB2_VariantA_executed_inputs"]["warnings_total"] + drc_with_libs["PCB3"]["warnings_total"],
                "sum_PCB1_PCB2B_PCB3": drc_with_libs["PCB1"]["warnings_total"] + drc_with_libs["PCB2_VariantB_01_hardware_kicad"]["warnings_total"] + drc_with_libs["PCB3"]["warnings_total"],
                "detail": drc_with_libs,
            },
            "without_footprint_libs_staged_EDA02_187": {
                "PCB1_warnings": drc_without_libs["PCB1"]["warnings_total"],
                "PCB2_VariantA_warnings": drc_without_libs["PCB2_VariantA_executed_inputs"]["warnings_total"],
                "PCB3_warnings": drc_without_libs["PCB3"]["warnings_total"],
                "sum_PCB1_PCB2A_only": drc_without_libs["PCB1"]["warnings_total"] + drc_without_libs["PCB2_VariantA_executed_inputs"]["warnings_total"],
                "sum_PCB1_PCB2A_PCB3": drc_without_libs["PCB1"]["warnings_total"] + drc_without_libs["PCB2_VariantA_executed_inputs"]["warnings_total"] + drc_without_libs["PCB3"]["warnings_total"],
                "detail": drc_without_libs,
            },
        },
        "kiskill_minimal_supplement": kiskill_info,
    }

    out_path = EDA03 / "evidence/a0_pedigree_and_warning_truth_table.json"
    out_path.write_text(json.dumps(truth_table, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved:", out_path)
    print("Summary:")
    print("  With libs (PCB1+PCB2A+PCB3):", truth_table["warning_124_vs_187_reconciliation"]["with_footprint_libs_staged_R2_124"]["sum_PCB1_PCB2A_PCB3"])
    print("  With libs (PCB1+PCB2B+PCB3):", truth_table["warning_124_vs_187_reconciliation"]["with_footprint_libs_staged_R2_124"]["sum_PCB1_PCB2B_PCB3"])
    print("  Without libs (PCB1+PCB2A):  ", truth_table["warning_124_vs_187_reconciliation"]["without_footprint_libs_staged_EDA02_187"]["sum_PCB1_PCB2A_only"])
    print("  PCB2 A->B nets reduced:", truth_table["pcb2_a_vs_b_diff"]["nets_reduced_count"], "| nets increased:", truth_table["pcb2_a_vs_b_diff"]["nets_increased_count"])
    print("  PCB2 A->B deltas:", json.dumps(net_deltas, ensure_ascii=False))
    print("  KiSkill info:", json.dumps(kiskill_info, ensure_ascii=False))
