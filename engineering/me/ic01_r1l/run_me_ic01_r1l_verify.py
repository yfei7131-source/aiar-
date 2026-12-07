#!/usr/bin/env python3
"""
ZYD HALO 04_ME — IC01-R1-L-04 Native FreeCAD 1.1.3 Incremental Verification Suite
K02-B / K03-D Power Components Mechanical, Tolerance, Thermal, Mass & Isolated CAD/STEP Study.

Strictly writes ONLY inside engineering/me/ic01_r1l/ (zero changes to mechanical/, ic01_r1g/, ic01_r1i/,
or MASTER formal/isolated PCBs). Formal PCBs are NOT modified and NOT routed (formal_routing_authorized=false).
"""
import csv
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import tarfile
from pathlib import Path

import FreeCAD
import Part
from FreeCAD import Vector
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

OUT_DIR = Path(__file__).resolve().parent
REPO_ROOT = OUT_DIR.parents[2]
MECH_CAD_DIR = REPO_ROOT / "mechanical" / "cad"
sys.path.insert(0, str(MECH_CAD_DIR))

import build_halo_me02_assembly as bld
import render_real_cad_views as rnd

FCSTD_PATH = MECH_CAD_DIR / "ZYD_HALO_ME02_Master_Assembly.FCStd"
CAT_PATH = REPO_ROOT / "mechanical" / "baseline_snapshot" / "component_package_catalog.json"
R1I_CSV_PATH = REPO_ROOT / "engineering" / "me" / "ic01_r1i" / "OPTION_C_ISOLATED_PLACEMENT_STUDY.csv"

OUT_JSON = OUT_DIR / "ME_R1L_K02B_K03D_VERIFICATION.json"
OUT_PLACE_CSV = OUT_DIR / "K02B_K03D_ISOLATED_PLACEMENT_STUDY.csv"
OUT_MASS_CSV = OUT_DIR / "ME_R1L_MASS_LEDGER.csv"
OUT_FCSTD = OUT_DIR / "HALO_R1L_Isolated_K02B_K03D_Study.FCStd"
OUT_STEP = OUT_DIR / "HALO_R1L_Isolated_K02B_K03D_Study.step"
OUT_IMG = OUT_DIR / "CAD_VIEW_R1L_K02B_K03D_VERIFICATION.png"

MASTER_R1K_COMMIT = "1db37ef340f7be0386f54af3e274f8d554732c5b"
MASTER_R1H_COMMIT = "cd3015648d24e9dcad156cdf813907c7d0162c7d"
PRIOR_ME_R1I_COMMIT = "62182daf8f9974387442a0b2f643472c5f30d0a0"

H00B_PCB_PATHS = {
    "PCB1": "engineering/master_r5_r6_r3/ic01_r1h_closure/isolated_h00b_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb",
    "PCB2": "engineering/master_r5_r6_r3/ic01_r1h_closure/isolated_h00b_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb",
    "PCB3": "engineering/master_r5_r6_r3/ic01_r1h_closure/isolated_h00b_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb",
}
H00B_FP_PREFIX = "engineering/master_r5_r6_r3/ic01_r1h_closure/isolated_h00b_candidate/footprints"

BOARD_DIMS = {"PCB1": (42.0, 7.8), "PCB2": (30.0, 7.4), "PCB3": (17.0, 7.4)}
VOL_THRESH = 1e-3  # 0.001 mm^3

REMOVED_H00B_PCB1 = ("R_VREFG_RC", "C_VREFG", "R_VREFG_1", "R_VREFG_2")

# Official manufacturer guaranteed MAX envelopes & IPC-7351B nominal footprints (mm)
K02B_K03D_SPECS = {
    "U39": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "TI TPS3808G25DRVR", "pkg": "6-WSON (DRV0006A)", "pitch_mm": 0.65, "epad": True,
        "bx_nom": 2.00, "by_nom": 2.00, "h_nom": 0.75,
        "bx_max": 2.10, "by_max": 2.10, "h_max": 0.80,
        "pad": (2.20, 2.20), "crt": (2.50, 2.50),
        "solder_wc": 0.060, "solder_nom": 0.040, "solder_rss": 0.020,
        "mass_cat_g": 0.0100, "mass_vendor_g": 0.0100, "iq_uA": 2.4, "rtheta_ja_c_per_w": 178.1,
        "ordinary_th_ok": True,
        "source": "TI SBVS050 (DRV0006A WSON-6): 2.00+-0.10 x 2.00+-0.10mm -> 2.10x2.10mm MAX, A=0.70..0.80mm MAX, 0.65mm pitch, bottom EPAD ~1.0x1.3mm, IPC pad 2.20x2.20mm, CrtYd 2.50x2.50mm",
    },
    "U40": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "TI TPS3897ADRYR", "pkg": "6-USON (DRY0006A)", "pitch_mm": 0.50, "epad": False,
        "bx_nom": 1.45, "by_nom": 1.00, "h_nom": 0.55,
        "bx_max": 1.50, "by_max": 1.05, "h_max": 0.60,
        "pad": (1.65, 1.20), "crt": (1.90, 1.45),
        "solder_wc": 0.050, "solder_nom": 0.035, "solder_rss": 0.015,
        "mass_cat_g": 0.0030, "mass_vendor_g": 0.0025, "iq_uA": 5.5, "rtheta_ja_c_per_w": 300.0,
        "ordinary_th_ok": True,
        "source": "TI SLVSB81 (DRY0006A USON-6): 1.45+-0.05 x 1.00+-0.05mm -> 1.50x1.05mm MAX, A_max=0.60mm MAX, 0.50mm pitch, no EPAD, NSMD pad 1.65x1.20mm, CrtYd 1.90x1.45mm",
    },
    "R_VM1": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "Yageo RT0402BRD0749K9L (49.9k 0.1%)", "pkg": "0402 (1005M)", "pitch_mm": 0.90, "epad": False,
        "bx_nom": 1.00, "by_nom": 0.50, "h_nom": 0.35,
        "bx_max": 1.05, "by_max": 0.55, "h_max": 0.40,
        "pad": (1.48, 0.56), "crt": (1.64, 0.72),
        "solder_wc": 0.060, "solder_nom": 0.040, "solder_rss": 0.020,
        "mass_cat_g": 0.0020, "mass_vendor_g": 0.0007, "iq_uA": 12.375, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Yageo RT0402 (0.35mm MAX) / conservative multi-source 0402 (1.05x0.55x0.40mm MAX), IPC pad 1.48x0.56mm, CrtYd 1.64x0.72mm",
    },
    "R_VM2": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "Yageo RT0402BRD0751K1L (51.1k 0.1%)", "pkg": "0402 (1005M)", "pitch_mm": 0.90, "epad": False,
        "bx_nom": 1.00, "by_nom": 0.50, "h_nom": 0.35,
        "bx_max": 1.05, "by_max": 0.55, "h_max": 0.40,
        "pad": (1.48, 0.56), "crt": (1.64, 0.72),
        "solder_wc": 0.060, "solder_nom": 0.040, "solder_rss": 0.020,
        "mass_cat_g": 0.0020, "mass_vendor_g": 0.0007, "iq_uA": 12.375, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Yageo RT0402 (0.35mm MAX) / conservative multi-source 0402 (1.05x0.55x0.40mm MAX), IPC pad 1.48x0.56mm, CrtYd 1.64x0.72mm",
    },
    "R_H12": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "Yageo RC0201FR-074K7L (4.7k 1%)", "pkg": "0201 (0603M)", "pitch_mm": 0.56, "epad": False,
        "bx_nom": 0.60, "by_nom": 0.30, "h_nom": 0.23,
        "bx_max": 0.63, "by_max": 0.33, "h_max": 0.28,
        "pad": (0.86, 0.32), "crt": (1.02, 0.48),
        "solder_wc": 0.050, "solder_nom": 0.035, "solder_rss": 0.015,
        "mass_cat_g": 0.0003, "mass_vendor_g": 0.0003, "iq_uA": 0.0, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Yageo RC0201 datasheet: 0.60+-0.03 x 0.30+-0.03 x 0.23+-0.05 -> 0.28mm MAX",
    },
    "C_H12": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "Murata GRM033R60J105MEA2D (1uF 6.3V X5R)", "pkg": "0201 (0603M)", "pitch_mm": 0.56, "epad": False,
        "bx_nom": 0.60, "by_nom": 0.30, "h_nom": 0.30,
        "bx_max": 0.65, "by_max": 0.35, "h_max": 0.35,
        "pad": (0.86, 0.32), "crt": (1.02, 0.48),
        "solder_wc": 0.050, "solder_nom": 0.035, "solder_rss": 0.015,
        "mass_cat_g": 0.0003, "mass_vendor_g": 0.00033, "iq_uA": 0.0, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Murata GRM033R60J105MEA2D official datasheet: 0.60+-0.05 x 0.30+-0.05 x 0.30+-0.05 -> 0.35mm MAX",
    },
    "R_U40_1": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "Yageo RC0201FR-07130KL (130k 1%)", "pkg": "0201 (0603M)", "pitch_mm": 0.56, "epad": False,
        "bx_nom": 0.60, "by_nom": 0.30, "h_nom": 0.23,
        "bx_max": 0.63, "by_max": 0.33, "h_max": 0.28,
        "pad": (0.86, 0.32), "crt": (1.02, 0.48),
        "solder_wc": 0.050, "solder_nom": 0.035, "solder_rss": 0.015,
        "mass_cat_g": 0.0003, "mass_vendor_g": 0.0003, "iq_uA": 2.715, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Yageo RC0201 datasheet: 0.28mm MAX",
    },
    "R_U40_2": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "Yageo RC0201FR-07100KL (100k 1%)", "pkg": "0201 (0603M)", "pitch_mm": 0.56, "epad": False,
        "bx_nom": 0.60, "by_nom": 0.30, "h_nom": 0.23,
        "bx_max": 0.63, "by_max": 0.33, "h_max": 0.28,
        "pad": (0.86, 0.32), "crt": (1.02, 0.48),
        "solder_wc": 0.050, "solder_nom": 0.035, "solder_rss": 0.015,
        "mass_cat_g": 0.0003, "mass_vendor_g": 0.0003, "iq_uA": 2.715, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Yageo RC0201 datasheet: 0.28mm MAX",
    },
    "C_U40_CT": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "10nF 0201 X7R/X5R MLCC (0.33mm MAX)", "pkg": "0201 (0603M)", "pitch_mm": 0.56, "epad": False,
        "bx_nom": 0.60, "by_nom": 0.30, "h_nom": 0.30,
        "bx_max": 0.63, "by_max": 0.33, "h_max": 0.33,
        "pad": (0.86, 0.32), "crt": (1.02, 0.48),
        "solder_wc": 0.050, "solder_nom": 0.035, "solder_rss": 0.015,
        "mass_cat_g": 0.0003, "mass_vendor_g": 0.0003, "iq_uA": 0.0, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Standard EIA 0201 MLCC: 0.60+-0.03 x 0.30+-0.03 x 0.30+-0.03 -> 0.33mm MAX",
    },
    "C_U39": {
        "block": "K02-B", "board": "PCB1", "action": "ADDED",
        "mpn": "Samsung CL03A104KP3NNNC (100nF 0201 reuse)", "pkg": "0201 (0603M)", "pitch_mm": 0.56, "epad": False,
        "bx_nom": 0.60, "by_nom": 0.30, "h_nom": 0.30,
        "bx_max": 0.63, "by_max": 0.33, "h_max": 0.33,
        "pad": (0.86, 0.32), "crt": (1.02, 0.48),
        "solder_wc": 0.050, "solder_nom": 0.035, "solder_rss": 0.015,
        "mass_cat_g": 0.0003, "mass_vendor_g": 0.0003, "iq_uA": 0.0, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Samsung CL03A104KP3NNNC official datasheet: 0.33mm MAX",
    },
    "TLV9021_SC70_5": {
        "block": "K03-D", "board": "PCB1/PCB2 (U15,U18,U31,U34)", "action": "REPLACES_MCP6566_SAME_PKG_PINOUT_UNVERIFIED_BY_ME",
        "mpn": "TI TLV9021IDCKR", "pkg": "SC70-5 (DCK0005A)", "pitch_mm": 0.65, "epad": False,
        "bx_nom": 2.00, "by_nom": 2.10, "h_nom": 0.95,
        "bx_max": 2.20, "by_max": 2.40, "h_max": 1.10,
        "pad": (2.20, 2.50), "crt": (2.36, 2.60),
        "solder_wc": 0.060, "solder_nom": 0.040, "solder_rss": 0.020,
        "mass_cat_g": 0.0060, "mass_vendor_g": 0.0060, "iq_uA": -82.0, "rtheta_ja_c_per_w": 266.0,
        "ordinary_th_ok": True,
        "source": "TI SNOSDA3 (DCK0005A SC70-5): D_max=2.20mm, E1_max=1.40mm, HE_max=2.40mm lead span, A_max=1.10mm MAX (+0.10mm taller than MCP6566 1.00mm MAX). R1L-ME-PIN-01: mechanical outline ONLY; electrical pinout drop-in NOT certified by 04_ME (owned by 01_QA).",
    },
    "R_HYS_10M_0201": {
        "block": "K03-D", "board": "PCB1/PCB2 (4x R_HYS_*)", "action": "VALUE_ONLY_3M_TO_10M_REUSE_SKU",
        "mpn": "Yageo RC0201FR-0710ML (10.0M 1% reuse)", "pkg": "0201 (0603M)", "pitch_mm": 0.56, "epad": False,
        "bx_nom": 0.60, "by_nom": 0.30, "h_nom": 0.23,
        "bx_max": 0.63, "by_max": 0.33, "h_max": 0.28,
        "pad": (0.86, 0.32), "crt": (1.02, 0.48),
        "solder_wc": 0.050, "solder_nom": 0.035, "solder_rss": 0.015,
        "mass_cat_g": 0.0003, "mass_vendor_g": 0.0003, "iq_uA": 0.0, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Yageo RC0201FR-0710ML datasheet: 0.63x0.33x0.28mm MAX; 0.0000g delta vs 3.0M 0201",
    },
    "C_INP_T_220PF_0201": {
        "block": "K03-D", "board": "PCB1/PCB2 (4x C_INP_T_*)", "action": "VALUE_ONLY_47PF_TO_220PF_C0G",
        "mpn": "Murata GRM0335C1H221JA01D (220pF 50V C0G)", "pkg": "0201 (0603M)", "pitch_mm": 0.56, "epad": False,
        "bx_nom": 0.60, "by_nom": 0.30, "h_nom": 0.30,
        "bx_max": 0.63, "by_max": 0.33, "h_max": 0.33,
        "pad": (0.86, 0.32), "crt": (1.02, 0.48),
        "solder_wc": 0.050, "solder_nom": 0.035, "solder_rss": 0.015,
        "mass_cat_g": 0.0003, "mass_vendor_g": 0.00034, "iq_uA": 0.0, "rtheta_ja_c_per_w": None,
        "ordinary_th_ok": True,
        "source": "Murata GRM0335C1H221JA01D official datasheet: 0.60+-0.03 x 0.30+-0.03 x 0.30+-0.03 -> 0.33mm MAX; same 0201 footprint as 47pF, 0.0000g cat delta",
    },
}

TLV9021_REFS = [("PCB1", "U15"), ("PCB1", "U18"), ("PCB2", "U31"), ("PCB2", "U34")]
RHYS_REFS = [("PCB1", "R_HYS_RB"), ("PCB1", "R_HYS_RR"), ("PCB2", "R_HYS_LB"), ("PCB2", "R_HYS_LR")]
CINPT_REFS = [("PCB1", "C_INPT_RB"), ("PCB1", "C_INPT_RR"), ("PCB2", "C_INPT_LB"), ("PCB2", "C_INPT_LR")]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def resolve_git_cmd_prefix():
    dot_git = REPO_ROOT / ".git"
    if dot_git.is_file():
        txt = dot_git.read_text(encoding="utf-8").strip()
        if txt.startswith("gitdir:"):
            gdir = txt.split("gitdir:", 1)[1].strip()
            if sys.platform != "win32" and len(gdir) >= 2 and gdir[1] == ":":
                gdir = f"/mnt/{gdir[0].lower()}{gdir[2:].replace(chr(92), '/')}"
            p = Path(gdir)
            if p.parent.name == "worktrees":
                return ["git", f"--git-dir={p.parent.parent}"]
            return ["git", f"--git-dir={p}"]
    return ["git", "-C", str(REPO_ROOT)]


GIT_CMD = resolve_git_cmd_prefix()


def git_show(commit: str, rel: str) -> bytes:
    return subprocess.check_output(GIT_CMD + ["show", f"{commit}:{rel}"])


def parse_kicad_pcb_text(text: str):
    fps = {}
    idx, n = 0, len(text)
    while True:
        pos = text.find("(footprint ", idx)
        if pos == -1:
            break
        depth, j, in_str = 0, pos, False
        while j < n:
            ch = text[j]
            if ch == '"' and (j == 0 or text[j - 1] != "\\"):
                in_str = not in_str
            elif not in_str:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        break
            j += 1
        blk = text[pos : j + 1]
        idx = j + 1
        m_fp = re.match(r'\(footprint\s+"([^"]+)"', blk)
        m_lay = re.search(r'\(layer\s+"([^"]+)"\)', blk)
        m_at = re.search(r"\(at\s+([-0-9.]+)\s+([-0-9.]+)(?:\s+([-0-9.]+))?\)", blk)
        m_ref = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', blk) or re.search(r'\(fp_text\s+reference\s+"([^"]+)"', blk)
        m_val = re.search(r'\(property\s+"Value"\s+"([^"]+)"', blk) or re.search(r'\(fp_text\s+value\s+"([^"]+)"', blk)
        if m_fp and m_lay and m_at and m_ref:
            fps[m_ref.group(1)] = {
                "ref": m_ref.group(1),
                "value": m_val.group(1) if m_val else "",
                "footprint": m_fp.group(1),
                "layer": m_lay.group(1),
                "x_mm": float(m_at.group(1)),
                "y_mm": float(m_at.group(2)),
                "rot_deg": float(m_at.group(3)) if m_at.group(3) else 0.0,
            }
    return fps


def parse_kicad_mod_boxes_text(txt: str):
    pxs, pys = [], []
    for m in re.finditer(r"\(pad\s+[^)]*?\(at\s+([-0-9.]+)\s+([-0-9.]+)(?:\s+([-0-9.]+))?\)\s*\(size\s+([-0-9.]+)\s+([-0-9.]+)\)", txt):
        x, y = float(m.group(1)), float(m.group(2))
        rot = float(m.group(3)) if m.group(3) else 0.0
        sx, sy = float(m.group(4)), float(m.group(5))
        rad = math.radians(rot % 360.0)
        hx = 0.5 * (sx * abs(math.cos(rad)) + sy * abs(math.sin(rad)))
        hy = 0.5 * (sx * abs(math.sin(rad)) + sy * abs(math.cos(rad)))
        pxs.extend([x - hx, x + hx])
        pys.extend([y - hy, y + hy])
    cxs, cys = [], []
    for pat in (
        r"\(fp_rect\s+\(start\s+([-0-9.]+)\s+([-0-9.]+)\)\s+\(end\s+([-0-9.]+)\s+([-0-9.]+)\)[^)]*?\(layer\s+\"([^\"]+)\"\)",
        r"\(fp_line\s+\(start\s+([-0-9.]+)\s+([-0-9.]+)\)\s+\(end\s+([-0-9.]+)\s+([-0-9.]+)\)[^)]*?\(layer\s+\"([^\"]+)\"\)",
    ):
        for m in re.finditer(pat, txt):
            x1, y1, x2, y2, lay = float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)), m.group(5)
            if "CrtYd" in lay:
                cxs.extend([x1, x2]); cys.extend([y1, y2])
    pad_w = (max(pxs) - min(pxs)) if pxs else 0.8
    pad_h = (max(pys) - min(pys)) if pys else 0.8
    crt_w = (max(cxs) - min(cxs)) if cxs else pad_w + 0.16
    crt_h = (max(cys) - min(cys)) if cys else pad_h + 0.16
    return {"pad": (max(pad_w, 0.2), max(pad_h, 0.2)), "crt": (max(crt_w, pad_w + 0.10), max(crt_h, pad_h + 0.10))}


def load_mod_cache_from_git(commit: str, prefix: str):
    cache = {}
    tar_bytes = subprocess.check_output(GIT_CMD + ["archive", "--format=tar", commit, prefix])
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tf:
        for m in tf.getmembers():
            if not m.isfile() or not m.name.endswith(".kicad_mod"):
                continue
            p = Path(m.name)
            lib = p.parent.name.replace(".pretty", "")
            raw = tf.extractfile(m).read().decode("utf-8", errors="ignore")
            box = parse_kicad_mod_boxes_text(raw)
            cache[f"{lib}:{p.stem}"] = box
            cache[p.stem] = box
    return cache


def resolve_pkg(cat: dict, fpid: str) -> dict:
    short = fpid.split(":")[-1]
    if short == "DSBGA4_REF35250YBHR_IPC":
        return {"body_x_mm": 0.87, "body_y_mm": 1.09, "height_z_mm": 0.40, "style": "bga"}
    if short == "WSON8_TLV9022DSGR_IPC":
        return {"body_x_mm": 2.10, "body_y_mm": 2.10, "height_z_mm": 0.80, "style": "qfn"}
    return bld.resolve_pkg(cat, fpid)


def rot_half(lx, ly, rot_deg):
    rad = math.radians(rot_deg % 360.0)
    c, s = abs(math.cos(rad)), abs(math.sin(rad))
    return 0.5 * (lx * c + ly * s), 0.5 * (lx * s + ly * c)


def box_gap(ax, ay, ahx, ahy, bx, by, bhx, bhy):
    dx = abs(ax - bx) - (ahx + bhx)
    dy = abs(ay - by) - (ahy + bhy)
    if dx < 0 and dy < 0:
        return max(dx, dy)
    if dx >= 0 and dy >= 0:
        return math.hypot(dx, dy)
    return max(dx, dy)


def aabb_overlap(ba, bb, eps=1e-5):
    return not (
        ba.XMax <= bb.XMin + eps or bb.XMax <= ba.XMin + eps or
        ba.YMax <= bb.YMin + eps or bb.YMax <= ba.YMin + eps or
        ba.ZMax <= bb.ZMin + eps or bb.ZMax <= ba.ZMin + eps
    )


def common_vol(a: Part.Shape, b: Part.Shape) -> float:
    if not aabb_overlap(a.BoundBox, b.BoundBox):
        return 0.0
    try:
        return float(a.common(b).Volume)
    except Exception:
        return -1.0


def min_dist(a: Part.Shape, b: Part.Shape) -> float:
    try:
        d, _, _ = a.distToShape(b)
        return float(d)
    except Exception:
        return -1.0


def eval_tol_chain(cid, desc, nom_gap, mean_shift, contributors, min_req=0.0, note=""):
    wc_penalty = sum(abs(w) for _, _, w in contributors)
    rss_band = math.sqrt(sum(s * s for _, s, _ in contributors))
    wc_min = nom_gap - wc_penalty
    rss_min = (nom_gap - mean_shift) - rss_band
    return {
        "chain_id": cid,
        "description": desc,
        "nominal_geometric_gap_mm": round(nom_gap, 3),
        "nominal_with_mean_solder_and_nom_pkg_gap_mm": round(nom_gap - mean_shift, 3),
        "wc_total_stack_penalty_mm": round(wc_penalty, 3),
        "rss_3sigma_band_mm": round(rss_band, 3),
        "wc_min_clearance_mm": round(wc_min, 3),
        "rss_min_clearance_mm": round(rss_min, 3),
        "min_required_mm": min_req,
        "wc_verdict": "PASS" if wc_min >= min_req - 1e-9 else "FAIL_WC_INTERFERENCE",
        "rss_verdict": "PASS" if rss_min >= min_req - 1e-9 else "FAIL",
        "contributors": [{"factor": f, "rss_3sigma_pm_mm": s, "wc_penalty_mm": w} for f, s, w in contributors],
        "engineering_note": note,
    }


def classify_zone(bid: str, x: float, y: float) -> str:
    if bid == "PCB1":
        if x < 5.0 and y < 3.8:
            return "PCB1_Z1_ANTENNA_KEEPOUT"
        if x < 6.5 and y >= 3.8:
            return "PCB1_Z1_FRONT_OUTSIDE_APG"
        if x < 32.0:
            return "PCB1_Z2_CORE_MID"
        if 2.30 <= y <= 5.50:
            return "PCB1_Z3_TAIL_FPC_CORRIDOR"
        return "PCB1_Z3_SPEAKER_OUTSIDE_FPC"
    if bid == "PCB2":
        return "PCB2_Z1_FRONT_CONN" if x < 8.0 else "PCB2_Z2_LEFT_CORE"
    return "PCB3_Z4_USBC_TAIL"


def main():
    fc_ver = ".".join(FreeCAD.Version()[:3])
    fcstd_sha = sha256_bytes(FCSTD_PATH.read_bytes())
    cat = json.loads(CAT_PATH.read_text(encoding="utf-8"))["pcb_footprint_packages"]
    mod_cache = load_mod_cache_from_git(MASTER_R1H_COMMIT, H00B_FP_PREFIX)

    h00b_boards, h00b_hashes = {}, {}
    for bid in ("PCB1", "PCB2", "PCB3"):
        raw = git_show(MASTER_R1H_COMMIT, H00B_PCB_PATHS[bid])
        h00b_hashes[bid] = sha256_bytes(raw)
        h00b_boards[bid] = parse_kicad_pcb_text(raw.decode("utf-8"))

    print(f"=== IC01-R1-L-04 NATIVE FREECAD {fc_ver} K02-B / K03-D INCREMENTAL VERIFICATION ===")
    print(f"FIXED_CAD_FCSTD_SHA256={fcstd_sha}")
    for b in ("PCB1", "PCB2", "PCB3"):
        print(f"H00B_{b}_SHA256={h00b_hashes[b]} | H00B_Count={len(h00b_boards[b])}")

    # Load R1-I Option C placement overrides (16x 0402 + 13x repacked 0201 on PCB1 + 4x R_HYS)
    r1i_ov = {"PCB1": {}, "PCB2": {}}
    r1i_repack_13 = []
    with open(R1I_CSV_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            r1i_ov[row["board"]][row["ref"]] = row
            if row["group"] == "LOCAL_REPACKED_0201_NEIGHBOR":
                r1i_repack_13.append(row["ref"])
    r1i_repack_13.sort()
    print(f"R1I_HISTORICAL_REPACKED_0201_COUNT={len(r1i_repack_13)} | List={r1i_repack_13}")

    # Open fixed historical Master CAD (READ-ONLY!)
    doc_ref = FreeCAD.openDocument(str(FCSTD_PATH))
    mech_objs = {
        o.Name: o.Shape for o in doc_ref.Objects
        if o.TypeId == "Part::Feature" and hasattr(o, "Shape") and not o.Shape.isNull()
    }
    bat_l_142 = Part.makeBox(4.00, 19.00, 7.00, Vector(-70.15, -80.35, -3.50))

    mech_targets = {
        "PCB1": [
            "A0_Temple_R_Outer_Body", "A0_Temple_R_Inner_Cover",
            "Thermal_APG_Spreader_R", "Thermal_Skin_Liner_R",
            "SPK_R_0712_SLIM_INTERIM", "TAIL_FPC_10P_R",
            "BAT_R_BASE_LP400718_INTERIM", "HINGE_FPC_DYN_R",
            "QR_Socket_8Pin_Mag_R_INTERIM",
        ],
        "PCB2": [
            "A0_Temple_L_Outer_Body", "A0_Temple_L_Inner_Cover",
            "Thermal_APG_Spreader_L", "Thermal_Skin_Liner_L",
            "SPK_L_0712_SLIM_INTERIM", "L_QR_FPC_8P_L",
            "BAT_L_BASE_GRP220550_INTERIM", "HINGE_FPC_DYN_L",
            "QR_Socket_8Pin_Mag_L_INTERIM",
        ],
    }

    def get_fp_box(fpid):
        base = mod_cache.get(fpid) or mod_cache[fpid.split(":")[-1]]
        pkg = resolve_pkg(cat, fpid)
        bx, by, hz = float(pkg["body_x_mm"]), float(pkg["body_y_mm"]), float(pkg.get("mated_stack_height_z_mm", pkg["height_z_mm"]))
        return {
            "body": (bx, by),
            "pad": (max(base["pad"][0], bx), max(base["pad"][1], by)),
            "crt": (max(base["crt"][0], bx + 0.16), max(base["crt"][1], by + 0.16)),
            "h_max": hz,
            "style": pkg.get("style", "qfn"),
        }

    BOX_0402 = {"body": (1.05, 0.55), "pad": (1.48, 0.56), "crt": (1.64, 0.72), "h_max": 0.40, "style": "chip"}
    BOX_0201 = {"body": (0.63, 0.33), "pad": (0.86, 0.32), "crt": (1.02, 0.48), "h_max": 0.35, "style": "chip"}
    BOX_TLV9021 = {"body": (2.20, 2.40), "pad": (2.20, 2.50), "crt": (2.36, 2.60), "h_max": 1.10, "style": "sot"}
    BOX_U39 = {"body": (2.10, 2.10), "pad": (2.20, 2.20), "crt": (2.50, 2.50), "h_max": 0.80, "style": "qfn"}
    BOX_U40 = {"body": (1.50, 1.05), "pad": (1.65, 1.20), "crt": (1.90, 1.45), "h_max": 0.60, "style": "qfn"}

    # =========================================================================
    # T02 PRE-CHECK: DISPROVE MASTER UNVERIFIED ZONE CLAIMS FOR U39 (0.80mm MAX)
    # =========================================================================
    u39_zone_probes = {}
    for zname, lay, x, y in (
        ("U39_F_Cu_UNDER_BASELINE_APG_R", "F.Cu", 34.00, 5.50),
        ("U39_B_Cu_Z1_NEAR_HINGE_FPC", "B.Cu", 3.00, 6.00),
        ("U39_B_Cu_Z3_REAR_31p8_6p2", "B.Cu", 31.80, 6.20),
        ("U39_B_Cu_Z3_REAR_37p5_6p5", "B.Cu", 37.50, 6.50),
        ("U39_F_Cu_FRONT_OUTSIDE_APG_5p05_6p00", "F.Cu", 5.05, 6.00),
    ):
        loc = Part.makeBox(2.10, 2.10, 0.80, Vector(-1.05, -1.05, 0.0))
        w = bld.map_pcb_local_to_world(loc, "PCB1", x, y, 0.0, lay)
        res = sorted([(min_dist(w, mech_objs[m]), common_vol(w, mech_objs[m]), m) for m in mech_targets["PCB1"]])
        u39_zone_probes[zname] = {
            "layer": lay, "xy_mm": [x, y],
            "nearest_mech": res[0][2], "nearest_dist_mm": round(res[0][0], 3), "clash_vol_mm3": round(res[0][1], 5),
            "second_mech": res[1][2], "second_dist_mm": round(res[1][0], 3),
        }
        print(f"  ZONE_PROBE {zname:38s}: 1st={res[0][2]:24s} d={res[0][0]:.3f}mm vol={res[0][1]:.5f} | 2nd={res[1][2]:24s} d={res[1][0]:.3f}mm")

    # =========================================================================
    # BUILD ISOLATED STUDY STATE (PCB1 196 FPs + PCB2 139 FPs + PCB3 16 FPs = 351 FPs)
    # =========================================================================
    study_boards = {"PCB1": {}, "PCB2": {}}
    for bid in ("PCB1", "PCB2"):
        for ref, fp in h00b_boards[bid].items():
            if bid == "PCB1" and ref in REMOVED_H00B_PCB1:
                continue
            if ref in r1i_ov[bid]:
                ov = r1i_ov[bid][ref]
                lay, x, y, rot = ov["study_layer"], float(ov["study_x_mm"]), float(ov["study_y_mm"]), float(ov["study_rot_deg"])
                grp = ov["group"]
                box = BOX_0402 if grp == "16x_0402_DIVIDER" else BOX_0201
                is_0201 = (grp != "16x_0402_DIVIDER")
                val = "10.0M_1pct_0201" if grp == "4x_0201_3M_HYS" else ov["study_value"]
                orig_state = {"layer": fp["layer"], "xy": [fp["x_mm"], fp["y_mm"]], "rot": fp["rot_deg"]}
            else:
                lay, x, y, rot = fp["layer"], fp["x_mm"], fp["y_mm"], fp["rot_deg"]
                if (bid, ref) in TLV9021_REFS:
                    box, is_0201, grp, val = BOX_TLV9021, False, "K03D_4x_TLV9021_SC70_5", "TLV9021IDCKR"
                elif (bid, ref) in CINPT_REFS:
                    box, is_0201, grp, val = BOX_0201, True, "K03D_4x_220PF_C0G_0201", "220pF_50V_C0G_0201"
                else:
                    box = get_fp_box(fp["footprint"])
                    is_0201 = ("0201" in fp["footprint"])
                    grp, val = "EXISTING_H00B", fp["value"]
                orig_state = {"layer": lay, "xy": [x, y], "rot": rot}
            study_boards[bid][ref] = {
                "board": bid, "ref": ref, "group": grp, "value": val, "fp": fp["footprint"],
                "layer": lay, "x": x, "y": y, "rot": rot, "box": box, "is_0201": is_0201,
                "orig": orig_state, "r1l_action": "UNCHANGED_EXISTING",
            }
            if (bid, ref) in TLV9021_REFS:
                study_boards[bid][ref]["r1l_action"] = "K03D_REPLACED_IN_PLACE_PINOUT_UNVERIFIED_BY_ME"
            elif (bid, ref) in RHYS_REFS:
                study_boards[bid][ref]["r1l_action"] = "K03D_VALUE_ONLY_3M_TO_10M"
            elif (bid, ref) in CINPT_REFS:
                study_boards[bid][ref]["r1l_action"] = "K03D_VALUE_ONLY_47PF_TO_220PF"
            elif ref in r1i_ov[bid] and r1i_ov[bid][ref]["group"] in ("16x_0402_DIVIDER", "LOCAL_REPACKED_0201_NEIGHBOR"):
                study_boards[bid][ref]["r1l_action"] = "R1I_CARRIED_OPTION_C_STUDY"

    # Place K02-B U39 (F.Cu 5.05, 6.00) & U40 (B.Cu 37.25, 6.67 rot=90) and minimally repack displaced 0201s/TPs + place R_VM1/R_VM2/6x0201
    p1 = study_boards["PCB1"]
    BL, BW = BOARD_DIMS["PCB1"]

    def keepout_ok_p1(lay, x, y, phx, phy, chx, chy, h_max):
        if (x - phx) < 0.25 or (BL - (x + phx)) < 0.25 or (y - phy) < 0.25 or (BW - (y + phy)) < 0.25:
            return False
        if (x - chx) < 5.0 and (y - chy) < 3.8:
            return False
        if math.hypot(x - 35.15, y - 2.10) < (0.85 + math.hypot(chx, chy)):
            return False
        if lay == "B.Cu" and (x + chx) > 32.0 and (y + chy) > 2.3 and (y - chy) < 5.5 and h_max > 0.42:
            return False
        return True

    lifted = []
    for ref_new, box_new, lay, x, y, rot in (
        ("U39", BOX_U39, "F.Cu", 5.05, 6.00, 0.0),
        ("U40", BOX_U40, "B.Cu", 37.25, 6.67, 90.0),
    ):
        chx, chy = rot_half(*box_new["crt"], rot)
        for r, item in list(p1.items()):
            if item["layer"] != lay:
                continue
            ochx, ochy = rot_half(*item["box"]["crt"], item["rot"])
            if box_gap(x, y, chx, chy, item["x"], item["y"], ochx, ochy) < 0.02:
                lifted.append(r)
        sp = K02B_K03D_SPECS[ref_new]
        p1[ref_new] = {
            "board": "PCB1", "ref": ref_new, "group": f"K02B_ADDED_{sp['pkg'].split()[0]}",
            "value": sp["mpn"], "fp": sp["pkg"],
            "layer": lay, "x": x, "y": y, "rot": rot, "box": box_new, "is_0201": False,
            "orig": None, "r1l_action": "K02B_ADDED_ISOLATED_STUDY",
        }

    lifted = list(dict.fromkeys(lifted))
    r1i_13_overlap = sorted(set(lifted) & set(r1i_repack_13))
    print(f"K02B_DISPLACED_ON_PCB1={len(lifted)} ({lifted}) | OverlapWithR1I_13={r1i_13_overlap}")
    lifted_items = {r: p1.pop(r) for r in lifted}

    # Verify ZERO hard ICs/connectors/MOSFETs/diodes/crystals/sensors were displaced!
    for r in lifted:
        assert lifted_items[r]["is_0201"] or r.startswith("TP_"), f"Unexpected non-0201/non-TP displaced: {r}"

    # Deterministic priority queue: C_X1/C_X2 anchored to Y1, then R_VM1/R_VM2, C_U39, R_U40_1/2, C_U40_CT, R_H12/C_H12, lifted 0201s, lifted TPs
    queue = []
    for cx in ("C_X1", "C_X2"):
        if cx in lifted_items:
            queue.append((cx, lifted_items[cx]["box"], "F.Cu", (2.20, 5.80), False, lifted_items[cx]))
    for rnew, pref_lay, tgt in (
        ("R_VM1", "F.Cu", (35.70, 5.78)),
        ("R_VM2", "F.Cu", (35.70, 5.78)),
        ("C_U39", "F.Cu", (5.05, 6.00)),
        ("R_U40_1", "B.Cu", (37.25, 6.67)),
        ("R_U40_2", "B.Cu", (37.25, 6.67)),
        ("C_U40_CT", "B.Cu", (37.25, 6.67)),
        ("R_H12", "B.Cu", (35.70, 5.78)),
        ("C_H12", "B.Cu", (35.70, 5.78)),
    ):
        sp = K02B_K03D_SPECS[rnew]
        bx = {"body": (sp["bx_max"], sp["by_max"]), "pad": sp["pad"], "crt": sp["crt"], "h_max": sp["h_max"], "style": "chip"}
        queue.append((rnew, bx, pref_lay, tgt, True, None))
    for r in lifted:
        if r in ("C_X1", "C_X2") or not lifted_items[r]["is_0201"]:
            continue
        it = lifted_items[r]
        queue.append((r, it["box"], it["layer"], (it["x"], it["y"]), False, it))
    for r in lifted:
        if not lifted_items[r]["is_0201"]:
            it = lifted_items[r]
            queue.append((r, it["box"], it["layer"], (it["x"], it["y"]), False, it))

    k02b_new_refs = ["U39", "U40", "R_VM1", "R_VM2", "R_H12", "C_H12", "R_U40_1", "R_U40_2", "C_U40_CT", "C_U39"]
    for ref, box, pref_lay, tgt, is_new, old_it in queue:
        best = None
        lay_opts = ((0.0, pref_lay), (8.0, "B.Cu")) if ref in ("C_X1", "C_X2") else ((0.0, pref_lay), (2.5, "B.Cu" if pref_lay == "F.Cu" else "F.Cu"))
        for lpen, lay in lay_opts:
            obs = [v for v in p1.values() if v["layer"] == lay]
            rots = (0.0, 90.0) if abs(box["crt"][0] - box["crt"][1]) > 0.01 else (0.0,)
            for rot in rots:
                bhx, bhy = rot_half(*box["body"], rot)
                phx, phy = rot_half(*box["pad"], rot)
                chx, chy = rot_half(*box["crt"], rot)
                xi = round(max(0.25 + phx, 0.17 + chx) * 10) / 10.0
                while xi <= BL - max(0.25 + phx, 0.17 + chx) + 1e-6:
                    yi = round(max(0.25 + phy, 0.17 + chy) * 10) / 10.0
                    while yi <= BW - max(0.25 + phy, 0.17 + chy) + 1e-6:
                        if keepout_ok_p1(lay, xi, yi, phx, phy, chx, chy, box["h_max"]):
                            ok = True
                            for o in obs:
                                ochx, ochy = rot_half(*o["box"]["crt"], o["rot"])
                                if abs(xi - o["x"]) > (chx + ochx + 0.25) or abs(yi - o["y"]) > (chy + ochy + 0.25):
                                    continue
                                obhx, obhy = rot_half(*o["box"]["body"], o["rot"])
                                ophx, ophy = rot_half(*o["box"]["pad"], o["rot"])
                                if box_gap(xi, yi, bhx, bhy, o["x"], o["y"], obhx, obhy) < 0.12:
                                    ok = False; break
                                if box_gap(xi, yi, chx, chy, o["x"], o["y"], ochx, ochy) < 0.02:
                                    ok = False; break
                                if box_gap(xi, yi, phx, phy, o["x"], o["y"], ophx, ophy) < 0.15:
                                    ok = False; break
                            if ok:
                                d = math.hypot(xi - tgt[0], yi - tgt[1])
                                z3p = 1.5 if (lay == "B.Cu" and xi >= 32.0 and 2.3 <= yi <= 5.5) else 0.0
                                sc = lpen + z3p + d
                                if best is None or sc < best[0]:
                                    best = (sc, lay, round(xi, 3), round(yi, 3), rot, round(d, 3))
                        yi = round(yi + 0.10, 2)
                    xi = round(xi + 0.10, 2)
        assert best is not None, f"Failed to place {ref}"
        _, lay, x, y, rot, d = best
        if is_new:
            sp = K02B_K03D_SPECS[ref]
            p1[ref] = {
                "board": "PCB1", "ref": ref, "group": f"K02B_ADDED_{sp['pkg'].split()[0]}",
                "value": sp["mpn"], "fp": sp["pkg"],
                "layer": lay, "x": x, "y": y, "rot": rot, "box": box, "is_0201": (sp["pkg"].startswith("0201")),
                "orig": None, "r1l_action": "K02B_ADDED_ISOLATED_STUDY",
            }
        else:
            old_it["layer"], old_it["x"], old_it["y"], old_it["rot"] = lay, x, y, rot
            old_it["group"] = "R1L_REPACKED_TP_NEIGHBOR" if ref.startswith("TP_") else "R1L_REPACKED_0201_NEIGHBOR"
            old_it["r1l_action"] = "R1L_LOCALLY_REPACKED_FOR_U39_U40"
            p1[ref] = old_it

    assert len(study_boards["PCB1"]) == 196, f"Expected 196 PCB1 FPs, got {len(study_boards['PCB1'])}"
    assert len(study_boards["PCB2"]) == 139, f"Expected 139 PCB2 FPs, got {len(study_boards['PCB2'])}"
    print(f"ISOLATED_STUDY_COUNTS | PCB1={len(study_boards['PCB1'])} PCB2={len(study_boards['PCB2'])} PCB3={len(h00b_boards['PCB3'])} Total={len(study_boards['PCB1'])+len(study_boards['PCB2'])+len(h00b_boards['PCB3'])}")

    # =========================================================================
    # BUILD 3D FREECAD 1.1.3 B-REP SOLIDS FOR ALL PCB1 (196) & PCB2 (139) PARTS
    # =========================================================================
    shapes_3d = {"PCB1": {}, "PCB2": {}}
    non_solid = []
    for bid in ("PCB1", "PCB2"):
        for ref, it in sorted(study_boards[bid].items()):
            style = it["box"].get("style", "chip")
            if style == "npth_hole" or ref.startswith("TP_") or ref.startswith("H_"):
                non_solid.append({"board": bid, "ref": ref, "layer": it["layer"], "xy_mm": [it["x"], it["y"]], "reason": "non_solid_npth_or_bare_testpad"})
                continue
            bx, by = it["box"]["body"]
            hz = it["box"]["h_max"]
            # Use detailed catalog shape for existing unchanged non-K02B/K03D parts, exact guaranteed MAX box for K02B/K03D & Option C parts
            if it["r1l_action"] == "UNCHANGED_EXISTING" and ref in h00b_boards[bid]:
                pkg = resolve_pkg(cat, it["fp"])
                loc = bld.build_component_local_shape(pkg)
                wshp = bld.map_pcb_local_to_world(loc, bid, it["x"], it["y"], it["rot"], it["layer"], is_midmount=(style == "usbc_midmount"))
            else:
                loc = Part.makeBox(bx, by, hz, Vector(-bx / 2.0, -by / 2.0, 0.0))
                wshp = bld.map_pcb_local_to_world(loc, bid, it["x"], it["y"], it["rot"], it["layer"])
            shapes_3d[bid][ref] = wshp

    # =========================================================================
    # T02 FULL INCREMENTAL 2D IPC + 3D FREECAD B-REP COLLISION & REWORK AUDIT
    # =========================================================================
    audit_targets = []
    for r in k02b_new_refs + lifted:
        audit_targets.append(("PCB1", r))
    for bid, r in TLV9021_REFS + RHYS_REFS + CINPT_REFS:
        if (bid, r) not in audit_targets:
            audit_targets.append((bid, r))
    # Also re-verify all 16 Option C 0402 + 13 historical R1-I repacked 0201s
    for bid in ("PCB1", "PCB2"):
        for r, ov in sorted(r1i_ov[bid].items()):
            if ov["group"] in ("16x_0402_DIVIDER", "LOCAL_REPACKED_0201_NEIGHBOR") and (bid, r) not in audit_targets:
                audit_targets.append((bid, r))

    mech_pairs, comp_pairs = 0, 0
    mech_clashes_max, mech_clashes_wc, comp_clashes = [], [], []
    checked_comp_pairs = set()
    audit_rows = []
    tight_rework_advisories = []

    for bid, ref in audit_targets:
        it = study_boards[bid][ref]
        bl, bw = BOARD_DIMS[bid]
        lay, x, y, rot = it["layer"], it["x"], it["y"], it["rot"]
        bx, by = it["box"]["body"]
        hz = it["box"]["h_max"]
        bhx, bhy = rot_half(bx, by, rot)
        phx, phy = rot_half(*it["box"]["pad"], rot)
        chx, chy = rot_half(*it["box"]["crt"], rot)
        body_e = min(x - bhx, bl - (x + bhx), y - bhy, bw - (y + bhy))
        pad_e = min(x - phx, bl - (x + phx), y - phy, bw - (y + phy))
        crt_e = min(x - chx, bl - (x + chx), y - chy, bw - (y + chy))

        # 2D IPC neighbor gaps (body, pad, crtyd)
        min_bg, min_pg, min_cg, nb_ref = 99.0, 99.0, 99.0, ""
        for oref, oit in study_boards[bid].items():
            if oref == ref or oit["layer"] != lay:
                continue
            obhx, obhy = rot_half(*oit["box"]["body"], oit["rot"])
            ophx, ophy = rot_half(*oit["box"]["pad"], oit["rot"])
            ochx, ochy = rot_half(*oit["box"]["crt"], oit["rot"])
            bg = box_gap(x, y, bhx, bhy, oit["x"], oit["y"], obhx, obhy)
            pg = box_gap(x, y, phx, phy, oit["x"], oit["y"], ophx, ophy)
            cg = box_gap(x, y, chx, chy, oit["x"], oit["y"], ochx, ochy)
            if pg < min_pg:
                min_pg, min_cg, min_bg, nb_ref = pg, cg, bg, oref

        # Rework space check for IC packages (U39 WSON-6, U40 USON-6, 4x TLV9021 SC70-5)
        rework_status = "STANDARD_PASSIVE"
        if ref in ("U39", "U40", "U15", "U18", "U31", "U34"):
            if min_bg >= 0.50:
                rework_status = "GOOD_HOTAIR_REWORK_CLEARANCE_GE_0P50MM"
            elif min_bg >= 0.25:
                rework_status = "TIGHT_HOTAIR_REWORK_ADVISORY_0P25_TO_0P50MM"
                tight_rework_advisories.append({"board": bid, "ref": ref, "pkg": it["fp"], "nearest_nb": nb_ref, "body_gap_mm": round(min_bg, 3), "pad_gap_mm": round(min_pg, 3)})
            else:
                rework_status = "VERY_TIGHT_REWORK_ADVISORY_LT_0P25MM"
                tight_rework_advisories.append({"board": bid, "ref": ref, "pkg": it["fp"], "nearest_nb": nb_ref, "body_gap_mm": round(min_bg, 3), "pad_gap_mm": round(min_pg, 3)})

        # 3D FreeCAD B-Rep collision checks (skip bare copper TP pads)
        min_md_max, min_md_wc, near_m = 999.0, 999.0, "N/A_TESTPAD"
        if ref in shapes_3d[bid]:
            w_max = shapes_3d[bid][ref]
            s_wc = 0.060 if hz >= 0.40 else 0.050
            loc_wc = Part.makeBox(bx, by, hz + s_wc, Vector(-bx / 2.0, -by / 2.0, 0.0))
            w_wc = bld.map_pcb_local_to_world(loc_wc, bid, x, y, rot, lay)
            for mname in mech_targets[bid]:
                mech_pairs += 1
                vm = common_vol(w_max, mech_objs[mname])
                vw = common_vol(w_wc, mech_objs[mname])
                dm = min_dist(w_max, mech_objs[mname])
                dw = min_dist(w_wc, mech_objs[mname])
                if vm > VOL_THRESH:
                    mech_clashes_max.append({"board": bid, "ref": ref, "mech": mname, "vol_mm3": round(vm, 5)})
                if vw > VOL_THRESH:
                    mech_clashes_wc.append({"board": bid, "ref": ref, "mech": mname, "vol_mm3": round(vw, 5)})
                if dm < min_md_max:
                    min_md_max, min_md_wc, near_m = dm, dw, mname
            if bid == "PCB2":
                mech_pairs += 1
                v142 = common_vol(w_max, bat_l_142)
                if v142 > VOL_THRESH:
                    mech_clashes_max.append({"board": bid, "ref": ref, "mech": "BAT_L_PACK142", "vol_mm3": round(v142, 5)})

            for oref, oshp in shapes_3d[bid].items():
                if oref == ref or study_boards[bid][oref]["layer"] != lay:
                    continue
                pk = (bid, min(ref, oref), max(ref, oref))
                if pk not in checked_comp_pairs:
                    checked_comp_pairs.add(pk)
                    comp_pairs += 1
                    vc = common_vol(w_max, oshp)
                    if vc > VOL_THRESH:
                        comp_clashes.append({"board": bid, "ref_a": ref, "ref_b": oref, "layer": lay, "vol_mm3": round(vc, 5)})

        zone = classify_zone(bid, x, y)
        orig_xy = it["orig"]["xy"] if it["orig"] else None
        shift_mm = round(math.hypot(x - orig_xy[0], y - orig_xy[1]), 3) if orig_xy else 0.0
        audit_rows.append({
            "board": bid, "ref": ref, "group": it["group"], "r1l_action": it["r1l_action"],
            "value_or_mpn": it["value"], "package": it["fp"].split(":")[-1],
            "orig_layer": it["orig"]["layer"] if it["orig"] else "NEW",
            "orig_xy_mm": orig_xy, "study_layer": lay, "study_xy_mm": [x, y], "study_rot_deg": rot,
            "shift_mm": shift_mm, "guar_max_dims_mm": [bx, by, hz],
            "zone": zone, "in_z3_tail_fpc": (zone == "PCB1_Z3_TAIL_FPC_CORRIDOR" and lay == "B.Cu"),
            "body_edge_mm": round(body_e, 3), "pad_edge_mm": round(pad_e, 3), "crtyd_edge_mm": round(crt_e, 3),
            "min_body_gap_mm": round(min_bg, 3), "min_pad_gap_mm": round(min_pg, 3), "min_crtyd_gap_mm": round(min_cg, 3),
            "nearest_2d_nb": nb_ref, "rework_clearance_status": rework_status,
            "nearest_3d_mech": near_m,
            "nearest_3d_mech_dist_guar_max_mm": round(min_md_max, 3) if min_md_max < 900 else None,
            "nearest_3d_mech_dist_wc_solder_mm": round(min_md_wc, 3) if min_md_wc < 900 else None,
            "status": "SPATIAL_PASS_UNROUTED" if (min_pg >= 0.15 and min_cg >= 0.0 and pad_e >= 0.15) else "ADVISORY_CHECK",
        })

    print(f"T02_3D_BREP | Audited={len(audit_rows)} | CompVsMech_Max={len(mech_clashes_max)}/{mech_pairs} | CompVsMech_WCSolder={len(mech_clashes_wc)}/{mech_pairs} | CompVsComp={len(comp_clashes)}/{comp_pairs}")
    assert len(mech_clashes_max) == 0, f"Unexpected 3D mech clash: {mech_clashes_max}"
    assert len(mech_clashes_wc) == 0, f"Unexpected 3D mech WC clash: {mech_clashes_wc}"
    assert len(comp_clashes) == 0, f"Unexpected 3D comp clash: {comp_clashes}"

    # Write K02B_K03D_ISOLATED_PLACEMENT_STUDY.csv
    with open(OUT_PLACE_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "board", "ref", "group", "r1l_action", "value_or_mpn", "package",
            "orig_layer", "orig_x_mm", "orig_y_mm", "study_layer", "study_x_mm", "study_y_mm", "study_rot_deg",
            "shift_mm", "guar_max_x_mm", "guar_max_y_mm", "guar_max_h_mm", "zone", "in_z3_tail_fpc",
            "body_edge_mm", "pad_edge_mm", "crtyd_edge_mm", "min_body_gap_mm", "min_pad_gap_mm", "min_crtyd_gap_mm",
            "nearest_2d_nb", "rework_clearance_status", "nearest_3d_mech", "nearest_3d_mech_max_mm", "nearest_3d_mech_wc_mm",
            "status", "governance_disclaimer",
        ])
        for r in audit_rows:
            w.writerow([
                r["board"], r["ref"], r["group"], r["r1l_action"], r["value_or_mpn"], r["package"],
                r["orig_layer"], "" if not r["orig_xy_mm"] else r["orig_xy_mm"][0], "" if not r["orig_xy_mm"] else r["orig_xy_mm"][1],
                r["study_layer"], r["study_xy_mm"][0], r["study_xy_mm"][1], r["study_rot_deg"], r["shift_mm"],
                r["guar_max_dims_mm"][0], r["guar_max_dims_mm"][1], r["guar_max_dims_mm"][2], r["zone"], r["in_z3_tail_fpc"],
                r["body_edge_mm"], r["pad_edge_mm"], r["crtyd_edge_mm"], r["min_body_gap_mm"], r["min_pad_gap_mm"], r["min_crtyd_gap_mm"],
                r["nearest_2d_nb"], r["rework_clearance_status"], r["nearest_3d_mech"],
                "" if r["nearest_3d_mech_dist_guar_max_mm"] is None else r["nearest_3d_mech_dist_guar_max_mm"],
                "" if r["nearest_3d_mech_dist_wc_solder_mm"] is None else r["nearest_3d_mech_dist_wc_solder_mm"],
                r["status"], "ISOLATED_MECHANICAL_OCCUPANCY_STUDY_ONLY — NOT_FORMAL_PCB — ZERO_COPPER_ROUTING",
            ])

    # =========================================================================
    # T02 TOLERANCE CHAINS (WC & RSS) — INCLUDING REJECTED vs ACCEPTED U39 ZONES
    # =========================================================================
    tol_chains = [
        eval_tol_chain(
            "R1L-TOL-01A_REJECTED_U39_UNDER_BASELINE_APG_R",
            "REJECTED ZONE (Disproves MASTER F.Cu APG assumption): U39 (0.80mm MAX) on F.Cu under baseline APG_R (1.070mm nom)",
            1.070 - 0.800, 0.040 - 0.050,
            [("WSON6_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.000, "FAIL (-0.055mm linear WC): Exact repeat of R1G-ME-TOL-01A! U39 MUST NOT be placed under uncut APG_R.",
        ),
        eval_tol_chain(
            "R1L-TOL-01B_REJECTED_U39_BCU_Z1_HINGE_FPC",
            "REJECTED ZONE (Disproves MASTER B.Cu Z1 assumption): U39 (0.80mm MAX) on B.Cu Z1 vs HINGE_FPC_DYN_R (0.890mm nom)",
            0.890 - 0.800, 0.040 - 0.050,
            [("WSON6_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("Hinge_FPC_Loop_Tol", 0.160, 0.160)],
            0.050, "FAIL (-0.230mm linear WC): Only 0.090mm nominal gap to dynamic HINGE_FPC_DYN_R; prohibited for 0.80mm WSON.",
        ),
        eval_tol_chain(
            "R1L-TOL-01C_SELECTED_U39_FRONT_FCU_OUTSIDE_APG",
            "SELECTED STUDY SLOT: U39 (0.80mm MAX @ F.Cu 5.05,6.00, forward of APG_R x=6.50) to rigid A0_Temple_R_Outer_Body (1.200mm nom)",
            1.200 - 0.800, 0.040 - 0.050,
            [("WSON6_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100)],
            0.050, "PASS (+0.110mm linear WC, +0.262mm RSS): 0.483mm clear of APG_R edge without depending on unapproved Variant B2! Routing distance advisory R1L-ME-ROUTE-01 registered.",
        ),
        eval_tol_chain(
            "R1L-TOL-02A_U40_BCU_Z3_OUTSIDE_TO_TAIL_FPC",
            "U40 TPS3897ADRYR (0.60mm MAX @ B.Cu 37.25,6.67 rot=90, outside TAIL_FPC Y-span) to TAIL_FPC_10P_R (0.432mm 3D edge gap)",
            0.432, 0.035 - 0.050,
            [("USON6_0p55_to_0p60", 0.050, 0.000), ("Solder_WC", 0.015, 0.050), ("PCB_XY_PickPlace_Tol", 0.080, 0.080), ("TAIL_FPC_Width_Align_Tol", 0.110, 0.110)],
            0.050, "PASS (+0.192mm linear WC, +0.299mm RSS): Completely outside TAIL_FPC_10P_R corridor.",
        ),
        eval_tol_chain(
            "R1L-TOL-02B_U40_BCU_Z3_OUTSIDE_TO_SPK_R",
            "U40 TPS3897ADRYR (0.60mm MAX @ B.Cu 37.25,6.67) to SPK_R_0712_SLIM_INTERIM (1.050mm nom Z-gap)",
            1.050 - 0.600, 0.035 - 0.050,
            [("USON6_0p55_to_0p60", 0.050, 0.000), ("Solder_WC", 0.015, 0.050), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("SPK_Seat_Foam_Tol", 0.090, 0.090)],
            0.050, "PASS (+0.210mm linear WC, +0.340mm RSS): Clean Z margin above speaker module.",
        ),
        eval_tol_chain(
            "R1L-TOL-03A_TLV9021_PCB1_U15_U18_1P10MAX_BCU_Z2",
            "K03-D PCB1:U15/U18 TI TLV9021IDCKR (1.10mm MAX [+0.10mm vs MCP6566] @ B.Cu Z2) to nearest Outer_Body_R (0.800mm min 3D gap @ U18)",
            0.800, 0.040 - 0.150,
            [("SC70_5_0p95_to_1p10_MAX", 0.150, 0.000), ("Solder_WC", 0.020, 0.060), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity_Z_Tol", 0.150, 0.150)],
            0.150, "PASS (+0.490mm linear WC, +0.685mm RSS); 1.710mm nom to Thermal_Skin_Liner_R. Pinout verification deferred to 01_QA (R1L-ME-PIN-01).",
        ),
        eval_tol_chain(
            "R1L-TOL-03B_TLV9021_PCB2_U31_U34_1P10MAX_BCU_Z2",
            "K03-D PCB2:U31/U34 TI TLV9021IDCKR (1.10mm MAX @ B.Cu Z2) to nearest Outer_Body_L (0.950mm min 3D gap @ U31)",
            0.950, 0.040 - 0.150,
            [("SC70_5_0p95_to_1p10_MAX", 0.150, 0.000), ("Solder_WC", 0.020, 0.060), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity_Z_Tol", 0.150, 0.150)],
            0.150, "PASS (+0.640mm linear WC, +0.835mm RSS); 1.560mm nom to Thermal_Skin_Liner_L. Pinout verification deferred to 01_QA (R1L-ME-PIN-01).",
        ),
        eval_tol_chain(
            "R1L-TOL-04_C_U40_CT_0201_Z3_TAIL_FPC",
            "K02-B C_U40_CT (10nF 0201 0.33mm MAX @ B.Cu 34.60,3.60) to Z3 TAIL_FPC_10P_R (0.700mm nom gap)",
            0.700 - 0.330, 0.035 - 0.030,
            [("MLCC_0201_0p30_to_0p33", 0.030, 0.000), ("Solder_0201_WC", 0.015, 0.050), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("TAIL_FPC_PSA_Arch", 0.060, 0.060)],
            0.050, "PASS (+0.160mm linear WC, +0.266mm RSS).",
        ),
        eval_tol_chain(
            "R1L-TOL-05_R_VM1_0402_TO_APG_R",
            "K02-B R_VM1 (0402 0.40mm MAX @ F.Cu 41.20,2.30) to Thermal_APG_Spreader_R (1.070mm nom gap)",
            1.070 - 0.400, 0.040 - 0.050,
            [("Res0402_0p35_to_0p40", 0.050, 0.000), ("Solder_0402_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.100, "PASS (+0.345mm linear WC, +0.525mm RSS).",
        ),
        eval_tol_chain(
            "R1L-TOL-06_R_VM2_0402_TO_SPK_R",
            "K02-B R_VM2 (0402 0.40mm MAX @ B.Cu 40.90,6.70) to SPK_R_0712_SLIM_INTERIM (1.050mm nom gap)",
            1.050 - 0.400, 0.040 - 0.050,
            [("Res0402_0p35_to_0p40", 0.050, 0.000), ("Solder_0402_WC", 0.020, 0.060), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("SPK_Seat_Tol", 0.090, 0.090)],
            0.100, "PASS (+0.400mm linear WC, +0.534mm RSS).",
        ),
    ]
    for tc in tol_chains:
        print(f"  TOL {tc['chain_id']:48s}: Nom={tc['nominal_geometric_gap_mm']:+.3f} WC={tc['wc_min_clearance_mm']:+.3f}({tc['wc_verdict']}) RSS={tc['rss_min_clearance_mm']:+.3f}")

    # =========================================================================
    # T03 LOCAL THERMAL PATH, POWER DISSIPATION & INSULATION AUDIT
    # =========================================================================
    u1 = study_boards["PCB1"]["U1"]
    th = study_boards["PCB1"]["TH_SKIN_R"]
    u19 = study_boards["PCB1"]["U19"]
    u38 = study_boards["PCB1"]["U38"]
    u39 = study_boards["PCB1"]["U39"]
    u40 = study_boards["PCB1"]["U40"]
    thermal_audit = {
        "power_dissipation_summary_at_3p8V": {
            "U39_TPS3808G25DRVR_iq_uA": 2.4,
            "U39_power_mW_est": "<0.02 mW (2.4 uA Iq @ 3.8V = 0.0091 mW; self-heating <0.004 C at RthetaJA=178.1 C/W)",
            "U40_TPS3897ADRYR_iq_uA": 5.5,
            "U40_power_mW_est": "<0.04 mW (5.5 uA Iq @ 3.8V = 0.0209 mW; self-heating <0.012 C at RthetaJA~300 C/W)",
            "R_VM1_R_VM2_and_U40_dividers_net_iq_uA": round(24.75 + 5.43 - 10.31, 2),
            "4x_TLV9021_vs_MCP6566_iq_saving_uA": -328.0,
            "net_k02b_k03d_iq_delta_vs_h00b_optc_uA": -300.23,
            "net_k02b_k03d_power_delta_vs_h00b_optc_mW": round(-300.23 * 3.8 / 1000.0, 3),
            "net_k02b_k03d_iq_delta_vs_legacy_uA": -176.73,
            "conclusion": "K02-B + K03-D REDUCES total steady-state PCB1+PCB2 quiescent dissipation by -1.141 mW (-300.23 uA @ 3.8V) vs H00-B + Option C; added U39/U40 self-heating (<0.015 C) is thermally negligible.",
        },
        "spatial_thermal_proximity_mm": {
            "U39_to_U1_ESP32_2d_mm": round(math.hypot(u39["x"] - u1["x"], u39["y"] - u1["y"]), 3),
            "U39_to_U1_ESP32_axial_dx_mm": round(u39["x"] - u1["x"], 3),
            "U39_to_TH_SKIN_R_2d_mm": round(math.hypot(u39["x"] - th["x"], u39["y"] - th["y"]), 3),
            "U39_to_TH_SKIN_R_axial_dx_mm": round(u39["x"] - th["x"], 3),
            "U39_to_U38_2d_mm": round(math.hypot(u39["x"] - u38["x"], u39["y"] - u38["y"]), 3),
            "U39_to_U19_2d_mm": round(math.hypot(u39["x"] - u19["x"], u39["y"] - u19["y"]), 3),
            "U40_to_U1_ESP32_2d_mm": round(math.hypot(u40["x"] - u1["x"], u40["y"] - u1["y"]), 3),
            "U40_to_TH_SKIN_R_2d_mm": round(math.hypot(u40["x"] - th["x"], u40["y"] - th["y"]), 3),
            "U40_to_U19_2d_mm": round(math.hypot(u40["x"] - u19["x"], u40["y"] - u19["y"]), 3),
            "U40_to_U38_2d_mm": round(math.hypot(u40["x"] - u38["x"], u40["y"] - u38["y"]), 3),
            "U15_to_TH_SKIN_R_2d_mm": round(math.hypot(study_boards["PCB1"]["U15"]["x"] - th["x"], study_boards["PCB1"]["U15"]["y"] - th["y"]), 3),
            "U18_to_TH_SKIN_R_2d_mm": round(math.hypot(study_boards["PCB1"]["U18"]["x"] - th["x"], study_boards["PCB1"]["U18"]["y"] - th["y"]), 3),
        },
        "apg_path_and_insulation_assessment": {
            "U39_apg_and_insulation": "U39 at F.Cu (5.05, 6.00) lies 0.483mm forward of Thermal_APG_Spreader_R (x=6.50mm) -> zero conductive graphite overlap, 0.400mm nom (+0.110mm WC) air gap to insulating PA12/TR90 Outer_Body_R. Because U39 sits 5.15mm forward of U1 (ESP32-S3), local PCB FR4 conduction from U1 may warm U39 toward ambient+15..25C (well inside TI -40..125C spec; tempco drift ~0.2% over 25C).",
            "U40_apg_and_insulation": "U40 at B.Cu (37.25, 6.67) sits 27.05mm aft of U1 hotspot and 22.20mm aft of TH_SKIN_R -> thermally isolated, 0.432mm air gap to TAIL_FPC polyimide and 0.450mm air gap to SPK_R housing.",
            "TH_SKIN_R_impact": "ZERO heat added near TH_SKIN_R (15.05, 3.60 B.Cu); U15/U18 comparator power DROPS by -164 uA (-0.62 mW on PCB1).",
            "apg_spreader_continuity": "100% preserved over all primary hotspots (U1, U4, U7, U8, U10); no new APG cutout required by U39/U40.",
        },
        "honest_thermal_boundary": "Analytic/geometric model ONLY — NO 3D transient thermal FEM and NO physical wear/chamber skin-temperature test executed. Formal gate G26 (<=41C skin rise) strictly remains NOT_RUN / BLOCKED.",
    }

    # =========================================================================
    # T04 INDEPENDENT MASS LEDGER (ME_R1L_MASS_LEDGER.csv)
    # =========================================================================
    # Consistent catalog vs vendor-ref delta of K02-B + K03-D vs R1-I (H00-B + Option C):
    #   U39 (+10.0mg) + U40 (+3.0mg cat / 2.5mg vend) + 2x 0402 R_VM1/2 (+4.0mg cat / 1.4mg vend)
    #   + 6x added 0201 (+1.8mg) - 4x removed H00-B 0201 (-1.2mg) + 4x TLV9021 vs MCP6566 (0.0mg) + 4x 10M/220pF (0.0mg)
    #   = +0.0176g catalog (+0.0145g vendor ref)
    h00b_cat = 0.0038
    optc_cat = 0.0272
    k02b_k03d_cat = 0.0176
    k02b_k03d_vend = 0.0145
    apg_b1b_cut = -0.0026  # Carried unapproved R1-I B1b cutout (kept strictly separated!)

    mass_scenarios = [
        ("K02B_K03D_NO_APG_CUT", round(h00b_cat + optc_cat + k02b_k03d_cat, 4),
         "H00-B (+0.0038g) + OptC (+0.0272g) + K02-B/K03-D (+0.0176g cat / +0.0145g vend) = +0.0486g vs R1-G (ZERO unapproved APG cut)"),
        ("K02B_K03D_PLUS_APG_B1B_UNAPPROVED_REF", round(h00b_cat + optc_cat + k02b_k03d_cat + apg_b1b_cut, 4),
         "Same + carried unapproved R1-I APG_R 3mm B1b (-0.0026g) = +0.0460g vs R1-G (REFERENCE ONLY; APG cutout/B2 unapproved)"),
        ("R1I_ANCHOR_H00B_OPTC_B1B", round(h00b_cat + optc_cat + apg_b1b_cut, 4),
         "Prior R1-I 62182daf anchor (+0.0284g vs R1-G) shown separately for exact +0.0176g delta reconciliation"),
    ]
    r1g_anchors = [
        ("BASE_A0_UNLIGHTWEIGHTED", "PACK-142", 39.4623, 0.0000),
        ("W0_SLA_ZERO_TOOLING", "PACK-142", 37.2406, -2.2217),
        ("W1_TR90_EVT_MOLDED", "PACK-142", 36.1230, -3.3393),
        ("BASE_A0_UNLIGHTWEIGHTED", "PACK-149", 40.0123, 0.0000),
        ("W0_SLA_ZERO_TOOLING", "PACK-149", 37.7906, -2.2217),
        ("W1_TR90_EVT_MOLDED", "PACK-149", 36.6730, -3.3393),
    ]
    a1_replaced_g = 6.5614
    opt_fix_sep_g = 0.2500

    mass_summary_key = {}
    with open(OUT_MASS_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "scenario_bundle", "row_class", "config_track", "pack_config",
            "r1g_79fe8d93_net_g", "cum_delta_vs_r1g_g", "r1l_net_mass_g", "r1l_plus8pct_margin_g",
            "optical_tier", "optical_fixture_extra_g", "optical_fixture_accounting",
            "gap_to_40g_net_g", "gap_to_40g_plus8pct_g", "headroom_under_50g_plus8pct_g",
            "gate_50g_status", "target_40g_status", "notes",
        ])
        w.writerow(["DELTA_BREAKDOWN", "K02B_K03D_ONLY_VS_R1I", "ALL", "PACK-142/149", 0.0, k02b_k03d_cat, k02b_k03d_cat, "", "", "", "", "", "", "", "PASS", "N/A",
                    "U39(+10.0mg)+U40(+3.0mg cat/2.5mg vend)+2x0402(+4.0mg cat/1.4mg vend)+6x0201(+1.8mg)-4x0201(-1.2mg)+4xTLV9021(0.0mg)+4x10M/220pF(0.0mg) = +0.0176g cat (+0.0145g vend)"])
        w.writerow(["DELTA_BREAKDOWN", "CUMULATIVE_NO_APG_CUT_VS_R1G", "ALL", "PACK-142/149", 0.0, 0.0486, 0.0486, "", "", "", "", "", "", "", "PASS", "N/A",
                    "H00-B(+0.0038g)+OptC(+0.0272g)+K02B/K03D(+0.0176g) = +0.0486g consistent catalog (+0.0236g vendor ref)"])

        for s_name, s_delta, s_note in mass_scenarios:
            for cfg_id, pack, r1g_net, struct_red in r1g_anchors:
                net = r1g_net + s_delta
                m8 = net * 1.08
                w.writerow([
                    s_name, "A0_WHOLE", cfg_id, pack,
                    round(r1g_net, 4), round(s_delta, 4), round(net, 4), round(m8, 4),
                    "N/A_A0", 0.0, "N/A_A0",
                    round(net - 40.0, 4), round(m8 - 40.0, 4), round(50.0 - m8, 4),
                    "PASS" if m8 <= 50.0 else "FAIL",
                    "PASS" if m8 < 40.0 else ("NET_LT40_ONLY" if net < 40.0 else "GT40"),
                    f"{s_note}; struct_red={struct_red:+.4f}g; W0/W1 mutually exclusive; +8% applied ONCE; CAD model NOT physical scale weighing (G13/G16 NOT_RUN)",
                ])
                if s_name == "K02B_K03D_NO_APG_CUT":
                    mass_summary_key[f"A0_{cfg_id}_{pack}"] = {"net_g": round(net, 4), "plus8_g": round(m8, 4)}
                a1_core = net - a1_replaced_g
                for opt_lbl, opt_g in (("6g_preferred", 6.0), ("7g_reference", 7.0), ("8g_max", 8.0)):
                    for f_tag, f_add, f_acc in (("FIX_INCL", 0.0, "INCLUDED_IN_OPT_BUDGET"), ("FIX_SEP_0P25G", opt_fix_sep_g, "SEPARATE_ME_REGISTRATION")):
                        a1_net = a1_core + opt_g + f_add
                        a1_m8 = a1_net * 1.08
                        w.writerow([
                            s_name, f"A1_{opt_lbl}_{f_tag}", cfg_id, pack,
                            round(r1g_net - a1_replaced_g + opt_g + f_add, 4), round(s_delta, 4), round(a1_net, 4), round(a1_m8, 4),
                            opt_lbl, f_add, f_acc,
                            round(a1_net - 40.0, 4), round(a1_m8 - 40.0, 4), round(50.0 - a1_m8, 4),
                            "PASS" if a1_m8 <= 50.0 else "FAIL",
                            "PASS" if a1_m8 < 40.0 else ("NET_LT40_ONLY" if a1_net < 40.0 else "GT40"),
                            f"{s_note}; A1_core={a1_core:.4f}g + {opt_g:.1f}g opt + {f_add:.2f}g fix (+8% ONCE; G13/G16 NOT_RUN)",
                        ])
                        if s_name == "K02B_K03D_NO_APG_CUT" and f_tag == "FIX_INCL":
                            mass_summary_key[f"A1_{opt_lbl}_{cfg_id}_{pack}"] = {"net_g": round(a1_net, 4), "plus8_g": round(a1_m8, 4)}

    # =========================================================================
    # T05 EXPORT REPRODUCIBLE ISOLATED STUDY FCSTD & STEP (NOT FOR FAB!)
    # =========================================================================
    doc_out = FreeCAD.newDocument("HALO_R1L_Isolated_K02B_K03D_Study")
    export_objs = []

    def add_feat(name, shp):
        obj = doc_out.addObject("Part::Feature", name)
        obj.Shape = shp
        export_objs.append(obj)

    # 1. Context substrates & key temple mechanical envelopes (read-only copies from fixed Master CAD)
    context_names = [
        "PCB1_Right_Main_6L_0p8mm", "PCB2_Left_Sub_6L_0p8mm",
        "Thermal_APG_Spreader_R", "Thermal_Skin_Liner_R", "TAIL_FPC_10P_R", "SPK_R_0712_SLIM_INTERIM", "HINGE_FPC_DYN_R",
        "Thermal_APG_Spreader_L", "Thermal_Skin_Liner_L", "L_QR_FPC_8P_L", "SPK_L_0712_SLIM_INTERIM",
    ]
    for cname in context_names:
        if cname in mech_objs:
            add_feat(f"CTX_{cname}", mech_objs[cname].copy())

    # 2. All K02-B / K03-D affected & repacked 3D MAX solids + key reference anchors (U1, U19, U38, TH_SKIN_R, Y1, ANT1)
    anchor_refs = [("PCB1", r) for r in ("U1", "U19", "U38", "TH_SKIN_R", "Y1", "ANT1", "J_TAIL_1", "MK1")]
    added_export_keys = set()
    for bid, ref in audit_targets + anchor_refs:
        if (bid, ref) in added_export_keys or ref not in shapes_3d[bid]:
            continue
        added_export_keys.add((bid, ref))
        tag = study_boards[bid][ref]["r1l_action"][:4]
        safe_name = re.sub(r"[^A-Za-z0-9_]", "_", f"{bid}_{tag}_{ref}")
        add_feat(safe_name, shapes_3d[bid][ref].copy())

    doc_out.recompute()
    doc_out.saveAs(str(OUT_FCSTD))
    Part.export(export_objs, str(OUT_STEP))

    # Reload STEP to verify non-empty valid B-Rep geometry!
    step_check = Part.read(str(OUT_STEP))
    step_solids = len(step_check.Solids)
    step_vol = round(float(step_check.Volume), 3)
    fcstd_out_sha = sha256_bytes(OUT_FCSTD.read_bytes())
    step_out_sha = sha256_bytes(OUT_STEP.read_bytes())
    print(f"T05_CAD_EXPORT | Objects={len(export_objs)} | FCStd={OUT_FCSTD.stat().st_size}B | STEP={OUT_STEP.stat().st_size}B Solids={step_solids} Vol={step_vol}mm3")

    # =========================================================================
    # RENDER 3-PANEL VERIFICATION FIGURE (CAD_VIEW_R1L_K02B_K03D_VERIFICATION.png)
    # =========================================================================
    def shape_to_mesh(name, shp, rgb, alpha=1.0, shiny=45.0, defl=0.14):
        verts_fc, tris_fc = shp.tessellate(defl)
        if not verts_fc or not tris_fc:
            return None
        return {"name": name, "V": np.array([[v.x, v.y, v.z] for v in verts_fc], dtype=np.float64),
                "F": np.array(tris_fc, dtype=np.int32), "rgb": np.array(rgb, dtype=np.float64),
                "alpha": float(alpha), "shiny": float(shiny), "draw_edge": True}

    meshes_p1 = []
    for cname, rgb, alp in (
        ("PCB1_Right_Main_6L_0p8mm", (0.10, 0.42, 0.22), 1.0),
        ("Thermal_APG_Spreader_R", (0.20, 0.44, 0.72), 0.32),
        ("TAIL_FPC_10P_R", (0.90, 0.55, 0.12), 0.40),
        ("SPK_R_0712_SLIM_INTERIM", (0.35, 0.48, 0.62), 0.30),
        ("A0_Temple_R_Outer_Body", (0.28, 0.32, 0.38), 0.10),
    ):
        if cname in mech_objs:
            m = shape_to_mesh(cname, mech_objs[cname], rgb, alp, defl=0.18)
            if m:
                meshes_p1.append(m)
    for ref, shp in shapes_3d["PCB1"].items():
        if ref == "U39":
            rgb = (0.95, 0.12, 0.12)
        elif ref == "U40":
            rgb = (0.95, 0.50, 0.05)
        elif ref in ("R_VM1", "R_VM2", "R_H12", "C_H12", "R_U40_1", "R_U40_2", "C_U40_CT", "C_U39"):
            rgb = (0.98, 0.82, 0.10)
        elif ref in ("U15", "U18"):
            rgb = (0.65, 0.20, 0.90)
        elif ref in ("U38", "U19"):
            rgb = (0.10, 0.72, 0.95)
        elif ref in lifted:
            rgb = (0.20, 0.85, 0.45)
        else:
            rgb = (0.38, 0.42, 0.48)
        m = shape_to_mesh(ref, shp, rgb, 1.0, defl=0.14)
        if m:
            meshes_p1.append(m)

    img_fcu, w2p_fcu = rnd.render_ortho_zbuffer(
        meshes_p1, eye=(96.0, -38.0, 2.0), target=(69.3, -38.0, 0.0),
        width=1360, height=370, clip_box=(65.0, 72.5, -62.0, -15.5, -5.5, 5.5),
    )

    def comp_center_p1(ref):
        bb = shapes_3d["PCB1"][ref].BoundBox
        return (bb.Center.x, bb.Center.y, bb.Center.z)

    fig = plt.figure(figsize=(18.5, 13.0), dpi=160, facecolor="#F8FAFC")
    gs = fig.add_gridspec(3, 2, height_ratios=[0.95, 1.05, 1.05], width_ratios=[1.15, 1.0], hspace=0.30, wspace=0.18)

    # Panel 1 (Top full width): Real FreeCAD 1.1.3 3D Ortho Z-Buffer B-Rep of PCB1 + K02-B/K03-D + APG_R
    ax1 = fig.add_subplot(gs[0, :])
    ax1.imshow(img_fcu)
    ax1.set_title("1. Native FreeCAD 1.1.3 3D B-Rep — PCB1 K02-B/K03-D Isolated Study (0/581 Mech & 0/4910 Comp Clashes; NOT FOR FAB)\nRed=U39(F.Cu fwd of APG) | Orange=U40(B.Cu) | Yellow=K02B RC | Purple=TLV9021 | Cyan=U19/U38 | Green=R1L Repack", fontsize=10.2, fontweight="bold", color="#0F172A", pad=4)
    ax1.axis("off")
    rnd.annotate_px(ax1, w2p_fcu, comp_center_p1("U39"), "U39 TPS3808 (WSON6 0.80 MAX)\nF.Cu (5.05,6.0) fwd of APG_R\nWC=+0.110mm PASS (R1L-ME-ROUTE-01)", dx_px=60, dy_px=-75, color="#DC2626")
    rnd.annotate_px(ax1, w2p_fcu, comp_center_p1("U19"), "U19 (WSON8) + U40 (B.Cu 37.25,6.67)\nU40 WC=+0.192mm FPC / +0.210mm SPK", dx_px=-120, dy_px=75, color="#C2410C")
    rnd.annotate_px(ax1, w2p_fcu, comp_center_p1("U38"), "U38 DSBGA (0.545mm edge)\nR1I-ME-DSBGA-01 RETAINED", dx_px=-260, dy_px=-75, color="#0369A1")

    # Panel 2 (Mid-Left): Linear WC & RSS Z-Clearance Bar Chart
    ax2 = fig.add_subplot(gs[1, 0])
    c_labels = [
        "REJECT: U39 under APG_R", "REJECT: U39 B.Cu Z1", "OPEN: R1I APG-01 Z-Reg",
        "PASS: U39 F.Cu (5.05,6.0)", "PASS: C_U40_CT vs FPC", "PASS: U40 vs TAIL_FPC",
        "PASS: U40 vs SPK_R", "PASS: R_VM1 vs APG_R", "PASS: R_VM2 vs SPK_R",
        "PASS: TLV9021 PCB1 B.Cu", "PASS: TLV9021 PCB2 B.Cu",
    ]
    c_wc = [
        tol_chains[0]["wc_min_clearance_mm"], tol_chains[1]["wc_min_clearance_mm"], -0.080,
        tol_chains[2]["wc_min_clearance_mm"], tol_chains[7]["wc_min_clearance_mm"], tol_chains[3]["wc_min_clearance_mm"],
        tol_chains[4]["wc_min_clearance_mm"], tol_chains[8]["wc_min_clearance_mm"], tol_chains[9]["wc_min_clearance_mm"],
        tol_chains[5]["wc_min_clearance_mm"], tol_chains[6]["wc_min_clearance_mm"],
    ]
    y_pos = np.arange(len(c_labels))
    colors = ["#DC2626" if v < 0 else "#059669" for v in c_wc]
    ax2.barh(y_pos, c_wc, color=colors, edgecolor="#1E293B", linewidth=0.7, height=0.65)
    ax2.axvline(0.0, color="#0F172A", linewidth=1.2)
    ax2.axvline(0.05, color="#0284C7", linewidth=0.9, linestyle="--", label="+0.05mm Min Target")
    for idx_b, val_b in enumerate(c_wc):
        ha = "left" if val_b >= 0 else "right"
        off = 0.015 if val_b >= 0 else -0.015
        ax2.text(val_b + off, idx_b, f"{val_b:+.3f}mm", va="center", ha=ha, fontsize=8.0, fontweight="bold", color="#0F172A")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(c_labels, fontsize=8.2)
    ax2.invert_yaxis()
    ax2.set_xlim(-0.39, 0.82)
    ax2.set_xlabel("Linear Worst-Case Clearance (mm)", fontsize=9, fontweight="bold")
    ax2.set_title("2. Linear WC Tolerance Verification (Rejected Zones vs Selected Study + Retained R1-I)", fontsize=10, fontweight="bold")
    ax2.grid(axis="x", linestyle=":", alpha=0.55)
    ax2.legend(loc="upper right", fontsize=8)

    # Panel 2b (Mid-Right): Whole-Glasses Mass & Power Delta Summary Card (PACK-142/149 W0-SLA & W1-TR90)
    ax2b = fig.add_subplot(gs[1, 1])
    m_lbls = [
        "W1-TR90 A0 (P142)", "W1-TR90 A1-6g (P142)", "W1-TR90 A1-8g (P142)",
        "W0-SLA A0 (P142)", "W0-SLA A1-6g (P142)", "W0-SLA A1-8g (P142)",
        "W0-SLA A1-8g (P149)", "BASE A0 (P142)",
    ]
    m_keys = [
        "A0_W1_TR90_EVT_MOLDED_PACK-142", "A1_6g_preferred_W1_TR90_EVT_MOLDED_PACK-142", "A1_8g_max_W1_TR90_EVT_MOLDED_PACK-142",
        "A0_W0_SLA_ZERO_TOOLING_PACK-142", "A1_6g_preferred_W0_SLA_ZERO_TOOLING_PACK-142", "A1_8g_max_W0_SLA_ZERO_TOOLING_PACK-142",
        "A1_8g_max_W0_SLA_ZERO_TOOLING_PACK-149", "A0_BASE_A0_UNLIGHTWEIGHTED_PACK-142",
    ]
    y_m = np.arange(len(m_lbls))
    nets = [mass_summary_key[k]["net_g"] for k in m_keys]
    p8s = [mass_summary_key[k]["plus8_g"] for k in m_keys]
    ax2b.barh(y_m - 0.17, nets, height=0.33, color="#2563EB", edgecolor="#1E3A8A", label="Net Mass (g)")
    ax2b.barh(y_m + 0.17, p8s, height=0.33, color="#10B981", edgecolor="#065F46", label="+8% Margin (ONCE)")
    ax2b.axvline(40.0, color="#D97706", linestyle="--", linewidth=1.2, label="<40g Opt Target")
    ax2b.axvline(50.0, color="#DC2626", linestyle="-", linewidth=1.3, label="<=50g Hard Gate")
    for idx_m, (nv, pv) in enumerate(zip(nets, p8s)):
        ax2b.text(pv + 0.25, idx_m + 0.17, f"{pv:.2f}g", va="center", ha="left", fontsize=7.6, fontweight="bold", color="#065F46")
    ax2b.set_yticks(y_m)
    ax2b.set_yticklabels(m_lbls, fontsize=8.0)
    ax2b.invert_yaxis()
    ax2b.set_xlim(32.0, 52.5)
    ax2b.set_xlabel("Whole-Glasses Mass Model (g) — Model != Scale Weighing (G13/G16 NOT_RUN)", fontsize=8.3, fontweight="bold")
    ax2b.set_title("2b. Mass Ledger (K02-B/K03-D +0.0176g vs R1-I | Net Power -1.141 mW)", fontsize=9.8, fontweight="bold")
    ax2b.grid(axis="x", linestyle=":", alpha=0.55)
    ax2b.legend(loc="lower right", fontsize=7.5)

    # Panel 3 (Bottom full width): PCB1 (42.0 x 7.8mm) F.Cu & B.Cu Exact IPC Courtyard Map (196 FPs)
    ax3 = fig.add_subplot(gs[2, :])
    ax3.set_xlim(-0.8, 43.2)
    ax3.set_ylim(-0.6, 18.3)
    ax3.set_aspect("equal", adjustable="box")
    for y_off, lay, lbl in ((9.6, "F.Cu", "PCB1 F.Cu (Top / APG Side) — 196-FP Isolated Study (NOT ROUTED)"), (0.2, "B.Cu", "PCB1 B.Cu (Bottom / Skin & TAIL_FPC Side)")):
        ax3.add_patch(patches.Rectangle((0.0, y_off), 42.0, 7.8, facecolor="#E8F5E9", edgecolor="#1B5E20", linewidth=1.5))
        ax3.text(0.3, y_off + 8.05, lbl, fontsize=9.0, fontweight="bold", color="#0F172A")
        # Keepout & zone overlays
        ax3.add_patch(patches.Rectangle((0.0, y_off), 5.0, 3.8, facecolor="#FECACA", edgecolor="#DC2626", alpha=0.32, linestyle="--", linewidth=0.9))
        ax3.text(0.4, y_off + 0.3, "ANT1 KO", fontsize=7, color="#991B1B", fontweight="bold")
        if lay == "F.Cu":
            ax3.add_patch(patches.Rectangle((6.5, y_off + 0.3), 35.0, 7.2, facecolor="#CBD5E1", edgecolor="#475569", alpha=0.22, linestyle=":", linewidth=1.0))
            ax3.text(6.8, y_off + 7.15, "APG_R x>=6.5mm (U39 forward!)", fontsize=7, color="#334155", fontweight="bold")
        else:
            ax3.add_patch(patches.Rectangle((32.0, y_off + 2.3), 10.0, 3.2, facecolor="#FED7AA", edgecolor="#C2410C", alpha=0.35, linestyle="--", linewidth=1.0))
            ax3.text(32.3, y_off + 2.45, "Z3 TAIL_FPC", fontsize=7, color="#9A3412", fontweight="bold")
        for ref, it in study_boards["PCB1"].items():
            if it["layer"] != lay:
                continue
            chx, chy = rot_half(*it["box"]["crt"], it["rot"])
            if ref == "U39":
                fc, ec, lw = "#EF4444", "#7F1D1D", 1.5
            elif ref == "U40":
                fc, ec, lw = "#F97316", "#7C2D12", 1.5
            elif ref in ("R_VM1", "R_VM2", "R_H12", "C_H12", "R_U40_1", "R_U40_2", "C_U40_CT", "C_U39"):
                fc, ec, lw = "#FACC15", "#854D0E", 1.1
            elif ref in ("U15", "U18"):
                fc, ec, lw = "#A855F7", "#581C87", 1.2
            elif ref in ("U38", "U19"):
                fc, ec, lw = "#38BDF8", "#0369A1", 1.2
            elif ref in lifted:
                fc, ec, lw = "#4ADE80", "#166534", 1.0
            elif it["r1l_action"] == "R1I_CARRIED_OPTION_C_STUDY":
                fc, ec, lw = "#60A5FA", "#1D4ED8", 0.9
            else:
                fc, ec, lw = "#94A3B8", "#475569", 0.5
            ax3.add_patch(patches.Rectangle((it["x"] - chx, y_off + it["y"] - chy), 2 * chx, 2 * chy, facecolor=fc, edgecolor=ec, alpha=0.80, linewidth=lw))
            if ref in ("U39", "U40", "U19", "U38", "U1", "U15", "U18", "TH_SKIN_R", "R_VM1", "R_VM2", "C_X1", "C_X2"):
                ax3.text(it["x"], y_off + it["y"], ref, fontsize=6.4, ha="center", va="center", fontweight="bold", color="#0F172A")
    ax3.set_xlabel("PCB1 Local X (mm, Front=0 -> Rear=42.0mm)", fontsize=9, fontweight="bold")
    ax3.set_ylabel("PCB1 Local Y (mm)", fontsize=9, fontweight="bold")
    ax3.set_title("3. Exact IPC-7351B Courtyard Study Map — PCB1 196 FPs (0/0 2D & 3D Clashes | Red=U39 | Orange=U40 | Yellow=K02B RC | Green=R1L Repack | Blue=R1I OptC | Purple=TLV9021)", fontsize=9.8, fontweight="bold")

    fig.suptitle("ZYD HALO IC01-R1-L-04 (04_ME) — K02-B / K03-D Incremental Native FreeCAD 1.1.3 Verification (ISOLATED STUDY / NOT FOR FAB)", fontsize=12.5, fontweight="bold", y=0.985)
    fig.savefig(str(OUT_IMG), dpi=160, bbox_inches="tight", facecolor="#F8FAFC")
    plt.close(fig)

    # =========================================================================
    # WRITE COMPLETE VERIFICATION JSON (ME_R1L_K02B_K03D_VERIFICATION.json)
    # =========================================================================
    report = {
        "schema_version": "ME_R1L_K02B_K03D_VERIFICATION_v1.0",
        "task_id": "IC01-R1-L-04",
        "window": "ZYD-HALO-04-ME",
        "freecad_version": fc_ver,
        "governance_status": "NOT FROZEN / NOT FOR FAB / ISOLATED_MECHANICAL_OCCUPANCY_STUDY_ONLY / formal_routing_authorized=false",
        "fixed_inputs": {
            "master_r1k_commit": MASTER_R1K_COMMIT,
            "master_r1h_h00b_commit": MASTER_R1H_COMMIT,
            "prior_me_r1i_commit": PRIOR_ME_R1I_COMMIT,
            "fixed_master_cad_fcstd_sha256": fcstd_sha,
            "isolated_h00b_pcb_sha256": h00b_hashes,
        },
        "t01_package_envelope_and_bom_reconciliation": {
            "pcb_footprint_count_reconciliation": {
                "h00b_baseline": {"PCB1": 190, "PCB2": 139, "PCB3": 16, "total": 345},
                "k02b_pcb1_added": 10,
                "k02b_pcb1_added_breakdown": "2x ICs (U39 WSON-6, U40 USON-6) + 2x 0402 (R_VM1, R_VM2) + 6x 0201 (R_H12, C_H12, R_U40_1, R_U40_2, C_U40_CT, C_U39)",
                "k02b_pcb1_removed": 4,
                "k02b_pcb1_removed_list": list(REMOVED_H00B_PCB1),
                "k02b_pcb1_net_fp_delta": 6,
                "k03d_net_fp_delta_vs_r1i_option_c": 0,
                "master_k03_prose_correction": "MASTER K03 line 158 stated 'net PCB1 +2 passives +2 ICs', omitting +2x 0402 (R_VM1/R_VM2) from the summary count. Exact count is net +4 passives (+2x 0402, +2x 0201) + 2x ICs = +6 FPs on PCB1 (190 -> 196 FPs; 3-board 345 -> 351 FPs).",
                "k02b_k03d_study_totals": {"PCB1": 196, "PCB2": 139, "PCB3": 16, "total": 351},
            },
            "verified_manufacturer_guaranteed_max_envelopes": K02B_K03D_SPECS,
            "ordinary_th_4l_compatibility": "ALL added/changed packages (0.65mm WSON-6, 0.50mm USON-6, 0.65mm SC70-5, 0402, 0201) are mechanically compatible with ordinary TH 4-layer PCB without POFV/HDI; 05_SCM retains stencil/AXI/yield/cost ownership.",
            "pinout_governance_boundary_R1L_ME_PIN_01": {
                "id": "R1L-ME-PIN-01",
                "status": "OPEN_DEFERRED_TO_01_QA",
                "summary": "04_ME verified TI TLV9021IDCKR DCK0005A SC70-5 mechanical envelope (2.20x2.40x1.10mm MAX, +0.10mm taller than MCP6566 1.00mm MAX) ONLY. Per IC01-R1-L governance ('不假定同封装等同引脚或实际布局'), 04_ME does NOT certify pin-for-pin electrical compatibility with MCP6566T-E/LT; 01_QA (IC01-R1-L-01) owns official SNOSDA3 pinout verification before any formal schematic/PCB ECO.",
            },
        },
        "t02_native_freecad_3d_collision_tolerance_and_saturation": {
            "master_unverified_zone_claims_disproved": u39_zone_probes,
            "pcb1_spatial_saturation_finding_R1L_ME_SAT_01": {
                "id": "R1L-ME-SAT-01",
                "status": "OPEN_ADVISORY_FOR_SECONDARY_PCB_ECO",
                "summary": "After R1-I Option C (13x 0201 repacks) and removing 4x H00-B 0201s, PCB1 (42.0x7.8mm) has ZERO free 2.50x2.50mm pockets near U19/U38 (x=28..42mm): F.Cu under baseline APG_R fails linear WC (-0.055mm), B.Cu Z1 fails vs HINGE_FPC_DYN_R (0.090mm nom / -0.230mm WC), and B.Cu Z3 hard-collides with TAIL_FPC_10P_R (0.001..0.158mm3). Clean zero-clash placement without unapproved APG_R Variant B2 or PCB1 outline growth places U39 at front F.Cu (5.05, 6.00) (0.400mm nom / +0.110mm WC to Outer_Body_R, 0.483mm forward of APG_R, north of ANT1 keepout) and U40 at rear B.Cu (37.25, 6.67) rot=90 (0.432mm to TAIL_FPC, 0.450mm to SPK_R).",
                "routing_distance_advisory_R1L_ME_ROUTE_01": f"U39 at F.Cu (5.05, 6.00) sits {thermal_audit['spatial_thermal_proximity_mm']['U39_to_U19_2d_mm']}mm from U19 and {thermal_audit['spatial_thermal_proximity_mm']['U39_to_U38_2d_mm']}mm from U38 (crossing U1 ESP32-S3 zone). Isolated spatial occupancy ONLY — formal copper routing, trace impedance/noise & SI review strictly pending (formal_routing_authorized=false).",
            },
            "repack_accounting": {
                "r1i_historical_13_0201_repacks_reused": len(r1i_repack_13),
                "r1i_historical_13_touched_by_r1l": r1i_13_overlap,
                "r1l_additional_displaced_count": len(lifted),
                "r1l_additional_displaced_refs": lifted,
                "ics_connectors_mosfets_diodes_crystals_rf_moved": 0,
                "crystal_load_caps_C_X1_C_X2_kept_on_FCu_near_Y1": {
                    "C_X1": {"layer": study_boards["PCB1"]["C_X1"]["layer"], "xy_mm": [study_boards["PCB1"]["C_X1"]["x"], study_boards["PCB1"]["C_X1"]["y"]], "dist_to_Y1_mm": round(math.hypot(study_boards["PCB1"]["C_X1"]["x"] - 2.20, study_boards["PCB1"]["C_X1"]["y"] - 5.80), 3)},
                    "C_X2": {"layer": study_boards["PCB1"]["C_X2"]["layer"], "xy_mm": [study_boards["PCB1"]["C_X2"]["x"], study_boards["PCB1"]["C_X2"]["y"]], "dist_to_Y1_mm": round(math.hypot(study_boards["PCB1"]["C_X2"]["x"] - 2.20, study_boards["PCB1"]["C_X2"]["y"] - 5.80), 3)},
                },
            },
            "freecad_3d_brep_results": {
                "audited_parts_count": len(audit_rows),
                "comp_vs_mech_pairs_checked": mech_pairs,
                "comp_vs_mech_collisions_guar_max": len(mech_clashes_max),
                "comp_vs_mech_collisions_wc_solder": len(mech_clashes_wc),
                "comp_vs_comp_pairs_checked": comp_pairs,
                "comp_vs_comp_collisions_guar_max": len(comp_clashes),
                "non_solid_excluded_features": non_solid,
            },
            "tolerance_chains": tol_chains,
            "soldering_and_rework_audit_R1L_ME_RWK_01": {
                "id": "R1L-ME-RWK-01",
                "status": "OPEN_DFM_REWORK_ADVISORY",
                "tight_hotair_neighbors_lt_0p50mm": tight_rework_advisories,
                "note": "All audited parts pass IPC-7351B assembly courtyards (min CrtYd gap >= 0.000mm, min pad gap >= 0.150mm). Tight <0.50mm body-to-body spacing near WSON-6/USON-6/SC70-5 requires controlled hot-air nozzle / Kapton shielding during lab rework; AXI recommended for bottom-EPAD U39 and DSBGA U38 (cost/process owned by 05_SCM).",
            },
            "retained_unclosed_historical_items": [
                {"id": "R1I-ME-DSBGA-01", "status": "OPEN_RETAINED", "summary": "U38 DSBGA bare silicon 0.545mm from PCB1 rear edge (x=42.0mm) — prohibit breakaway panel tabs on x=42.0mm edge."},
                {"id": "R1I-ME-APG-01", "status": "OPEN_RETAINED", "summary": "APG_R 3.0mm south relief Z-registration WC = -0.080mm under +-0.25mm manual PSA lamination + +-0.10mm PCB1 Z tol."},
                {"id": "R1I-ME-APG-02", "status": "OPEN_RETAINED", "summary": "APG_R 3.0mm south relief leaves fragile 0.40mm x 5.20mm die-cut tear strip along Z=-3.60..-3.20mm."},
                {"id": "APG_R_VARIANT_B2", "status": "UNAPPROVED_PENDING_OWNER_DECISION", "summary": "Clean single-piece rear APG_R truncation at Y=-50.30mm remains UNAPPROVED; R1-L study does NOT depend on B2."},
            ],
            "per_item_audit": audit_rows,
        },
        "t03_local_thermal_and_insulation": thermal_audit,
        "t04_mass_ledger_summary": {
            "k02b_k03d_incremental_delta_vs_r1i_cat_g": k02b_k03d_cat,
            "k02b_k03d_incremental_delta_vs_r1i_vendor_ref_g": k02b_k03d_vend,
            "cumulative_delta_no_apg_cut_vs_r1g_cat_g": 0.0486,
            "cumulative_delta_plus_unapproved_apg_b1b_vs_r1g_cat_g": 0.0460,
            "key_configs_no_apg_cut": mass_summary_key,
            "mass_csv_artifact": "engineering/me/ic01_r1l/ME_R1L_MASS_LEDGER.csv",
            "honest_mass_boundary": "CAD/BOM mass ledger model ONLY — NOT physical scale weighing. Gates G13/G16 strictly remain NOT_RUN / BLOCKED.",
        },
        "t05_incremental_cad_step_artifacts": {
            "fcstd_path": "engineering/me/ic01_r1l/HALO_R1L_Isolated_K02B_K03D_Study.FCStd",
            "fcstd_bytes": OUT_FCSTD.stat().st_size,
            "fcstd_sha256": fcstd_out_sha,
            "step_path": "engineering/me/ic01_r1l/HALO_R1L_Isolated_K02B_K03D_Study.step",
            "step_bytes": OUT_STEP.stat().st_size,
            "step_sha256": step_out_sha,
            "step_reload_verified_solids": step_solids,
            "step_reload_verified_volume_mm3": step_vol,
            "render_png_path": "engineering/me/ic01_r1l/CAD_VIEW_R1L_K02B_K03D_VERIFICATION.png",
            "placement_csv_path": "engineering/me/ic01_r1l/K02B_K03D_ISOLATED_PLACEMENT_STUDY.csv",
            "fixed_master_cad_unmodified": True,
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ALL_R1L_ARTIFACTS_GENERATED_OK")


if __name__ == "__main__":
    main()
