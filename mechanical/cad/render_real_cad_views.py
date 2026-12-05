#!/usr/bin/env python3
"""
ZYD HALO ME-02 — Real CAD B-Rep Orthographic/Isometric/Cutaway/Exploded Renderer.
Renders 100% REAL FreeCAD 1.1.3 B-Rep geometry directly from ZYD_HALO_ME02_Master_Assembly.FCStd
via native OCCT tessellation (.tessellate()) and vectorized NumPy z-buffer Phong shading.
NO AI concept art, NO placeholder sketches — every pixel comes directly from the live .FCStd model.

Outputs (mechanical/drawings/):
  1. CAD_VIEW_01_EXTERIOR_D09W01.png      — Real CAD exterior 3/4 iso + rear ribbed brow + side profile
  2. CAD_VIEW_02_INTERNAL_STACKUP_330FP.png — Real CAD internal stackup cutaway (330 FPs, PCB1/2/3, tandem FH35C, TH_SKIN_R, USB4505, 4 batteries, ribbed brow)
  3. CAD_VIEW_03_EXPLODED_ASSEMBLY.png    — Real CAD exploded assembly (SA01..SA05)
"""
import math
from pathlib import Path

import FreeCAD
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from FreeCAD import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
MECH_ROOT = SCRIPT_DIR.parent
FCSTD_PATH = SCRIPT_DIR / "ZYD_HALO_ME02_Master_Assembly.FCStd"
DWG_DIR = MECH_ROOT / "drawings"
DWG_DIR.mkdir(parents=True, exist_ok=True)


def part_style(name: str):
    """Return (rgb_0_to_1, alpha, shininess, edge_flag) by exact FreeCAD object name."""
    if "Front_Frame_Main" in name:
        return (0.18, 0.21, 0.26), 1.0, 40.0, True
    if "Front_Brow_Cover" in name or "Opt_Pocket_Cover" in name:
        return (0.28, 0.32, 0.38), 1.0, 35.0, True
    if "PC_Demo_Lens" in name:
        return (0.58, 0.80, 0.96), 0.34, 90.0, True
    if "Nose_Pad" in name:
        return (0.76, 0.80, 0.84), 0.92, 20.0, False
    if "Temple_" in name and "Outer_Body" in name:
        return (0.23, 0.26, 0.31), 1.0, 28.0, True
    if "Temple_" in name and "Inner_Cover" in name:
        return (0.32, 0.36, 0.42), 1.0, 28.0, True
    if "Mini_Temple" in name:
        return (0.20, 0.24, 0.30), 1.0, 28.0, True
    if "Hinge_" in name or "HNG_Pin" in name:
        return (0.76, 0.78, 0.82), 1.0, 80.0, True
    if "PCB1_Right_Main" in name or "PCB2_Left_Sub" in name or "PCB3_Right_Tail" in name:
        return (0.09, 0.42, 0.22), 1.0, 25.0, True
    if "FPC" in name:
        return (0.86, 0.52, 0.14), 1.0, 40.0, False
    if "BAT_" in name:
        return (0.16, 0.48, 0.76), 1.0, 45.0, True
    if "SPK_" in name:
        return (0.42, 0.46, 0.52), 1.0, 50.0, True
    if "Thermal_APG" in name:
        return (0.24, 0.24, 0.27), 1.0, 65.0, False
    if "Thermal_Skin_Liner" in name:
        return (0.86, 0.64, 0.56), 1.0, 12.0, False
    if "QR_Socket" in name:
        return (0.82, 0.66, 0.22), 1.0, 70.0, True
    if "QR_Magnets" in name:
        return (0.68, 0.72, 0.78), 1.0, 85.0, False
    if "QR_Slide_Latch" in name:
        return (0.90, 0.35, 0.22), 1.0, 35.0, False
    if "QR_IPX4_Seal" in name:
        return (0.12, 0.62, 0.58), 1.0, 15.0, False
    if "A1_OPT_ENGINE" in name:
        return (0.20, 0.76, 0.86), 0.30, 55.0, True
    if "CAM_OV5640" in name:
        return (0.12, 0.14, 0.18), 1.0, 65.0, True
    if "PRIVACY_LED" in name:
        return (0.18, 0.85, 0.40), 1.0, 70.0, False
    if "J_USB" in name:
        return (0.80, 0.82, 0.86), 1.0, 85.0, True
    if "J_FPC" in name or "J_TAIL" in name or "J_OPT" in name or "J_QR" in name:
        return (0.90, 0.84, 0.68), 1.0, 40.0, True
    if "TH_SKIN" in name:
        return (0.96, 0.22, 0.18), 1.0, 50.0, True
    if "U1" == name.split("_")[-1] or "U5" == name.split("_")[-1] or "U19" in name or "Q_SHED" in name:
        return (0.15, 0.16, 0.20), 1.0, 50.0, True
    if "MK1" in name or "MK2" in name:
        return (0.86, 0.72, 0.28), 1.0, 75.0, True
    if "ANT1" in name:
        return (0.92, 0.90, 0.82), 1.0, 45.0, True
    if "Fasteners" in name:
        return (0.72, 0.75, 0.80), 1.0, 70.0, False
    if "Passives_0201" in name:
        return (0.66, 0.52, 0.36), 1.0, 35.0, False
    # General PCB IC / MOSFET / Diode
    return (0.22, 0.24, 0.28), 1.0, 45.0, False


def build_camera(eye, target, up=(0.0, 0.0, 1.0)):
    eye = np.asarray(eye, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    up = np.asarray(up, dtype=np.float64)
    fwd = target - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, up)
    if np.linalg.norm(right) < 1e-6:
        right = np.cross(fwd, np.array([0.0, 1.0, 0.0]))
    right /= np.linalg.norm(right)
    cam_up = np.cross(right, fwd)
    cam_up /= np.linalg.norm(cam_up)
    return eye, right, cam_up, fwd


def tessellate_objects(objs_dict, include_fn, offsets=None, deflection=0.22, override_alpha=None):
    """Tessellate selected FreeCAD B-Rep shapes into triangle arrays + optional shift vectors."""
    meshes = []
    offsets = offsets or {}
    override_alpha = override_alpha or {}
    for name, shp in objs_dict.items():
        if not include_fn(name):
            continue
        if "NPTH_MARKER" in name or "ORIG_CONFLICT" in name or "REAR_HEADBAND" in name:
            continue
        rgb, alpha, shiny, draw_edge = part_style(name)
        if name in override_alpha:
            alpha = override_alpha[name]
        try:
            verts_fc, tris_fc = shp.tessellate(deflection)
        except Exception:
            continue
        if not verts_fc or not tris_fc:
            continue
        V = np.array([[v.x, v.y, v.z] for v in verts_fc], dtype=np.float64)
        F = np.array(tris_fc, dtype=np.int32)
        shift = offsets.get(name)
        if shift is not None:
            V = V + np.asarray(shift, dtype=np.float64)
        meshes.append({
            "name": name,
            "V": V,
            "F": F,
            "rgb": np.array(rgb, dtype=np.float64),
            "alpha": float(alpha),
            "shiny": float(shiny),
            "draw_edge": draw_edge,
        })
    return meshes


def render_ortho_zbuffer(meshes, eye, target, up=(0, 0, 1), width=1100, height=700, pad_frac=0.07, bg_top=(0.965, 0.975, 0.99), bg_bot=(0.895, 0.92, 0.955), clip_box=None):
    """Vectorized orthographic z-buffer Phong renderer for real FreeCAD tessellated B-Rep triangles."""
    eye, right, cam_up, fwd = build_camera(eye, target, up)

    # Project all vertices to camera space (u, v, depth)
    all_u, all_v = [], []
    proj_meshes = []
    for m in meshes:
        V = m["V"]
        if clip_box is not None:
            # Keep triangles whose centroid is inside clip_box
            T_c = V[m["F"]].mean(axis=1)
            mask = (
                (T_c[:, 0] >= clip_box[0]) & (T_c[:, 0] <= clip_box[1]) &
                (T_c[:, 1] >= clip_box[2]) & (T_c[:, 1] <= clip_box[3]) &
                (T_c[:, 2] >= clip_box[4]) & (T_c[:, 2] <= clip_box[5])
            )
            F = m["F"][mask]
            if len(F) == 0:
                continue
        else:
            F = m["F"]
        rel = V - eye
        u = rel @ right
        v = rel @ cam_up
        d = rel @ fwd
        all_u.append(u[F].ravel())
        all_v.append(v[F].ravel())
        proj_meshes.append((m, V, F, u, v, d))

    if not proj_meshes:
        return np.ones((height, width, 3), dtype=np.float32), None

    u_cat = np.concatenate(all_u)
    v_cat = np.concatenate(all_v)
    umin, umax = float(u_cat.min()), float(u_cat.max())
    vmin, vmax = float(v_cat.min()), float(v_cat.max())
    du = max(1e-3, umax - umin)
    dv = max(1e-3, vmax - vmin)
    scale = min(width * (1.0 - 2 * pad_frac) / du, height * (1.0 - 2 * pad_frac) / dv)
    uc = 0.5 * (umin + umax)
    vc = 0.5 * (vmin + vmax)

    def world_to_px(pt):
        r = np.asarray(pt, dtype=np.float64) - eye
        pu = float(r @ right)
        pv = float(r @ cam_up)
        px = width * 0.5 + (pu - uc) * scale
        py = height * 0.5 - (pv - vc) * scale
        return px, py

    # Studio gradient background (full height x width x 3)
    grad = np.linspace(0.0, 1.0, height, dtype=np.float64)[:, None, None]
    bg_col = (1.0 - grad) * np.array(bg_top)[None, None, :] + grad * np.array(bg_bot)[None, None, :]
    img = np.broadcast_to(bg_col, (height, width, 3)).copy()
    zbuf = np.full((height, width), np.inf, dtype=np.float64)

    # Three-point studio lighting in camera frame -> world vectors
    L_key = (0.55 * right + 0.65 * cam_up - 0.52 * fwd)
    L_key /= np.linalg.norm(L_key)
    L_fill = (-0.70 * right + 0.25 * cam_up - 0.66 * fwd)
    L_fill /= np.linalg.norm(L_fill)
    L_rim = (0.10 * right - 0.55 * cam_up - 0.82 * fwd)
    L_rim /= np.linalg.norm(L_rim)
    V_dir = -fwd  # Orthographic view vector pointing toward camera

    # Render opaque meshes first, then translucent meshes back-to-front
    opaque = [pm for pm in proj_meshes if pm[0]["alpha"] >= 0.99]
    translucent = [pm for pm in proj_meshes if pm[0]["alpha"] < 0.99]

    def rasterize_pass(mesh_list, is_translucent=False):
        tris_x = []
        tris_y = []
        tris_z = []
        tris_col = []
        tris_alpha = []
        for m, V, F, u, v, d in mesh_list:
            p0 = V[F[:, 0]]
            p1 = V[F[:, 1]]
            p2 = V[F[:, 2]]
            n = np.cross(p1 - p0, p2 - p0)
            n_len = np.linalg.norm(n, axis=1, keepdims=True)
            valid = n_len[:, 0] > 1e-10
            if not np.any(valid):
                continue
            F = F[valid]
            n = n[valid] / n_len[valid]
            # Flip normal to face camera for two-sided rendering (handles any inverted shell face cleanly)
            ndv = n @ V_dir
            n[ndv < 0] *= -1.0

            # Phong shading (ambient + key diffuse + fill diffuse + rim + key specular)
            diff_key = np.clip(n @ L_key, 0.0, 1.0)
            diff_fill = np.clip(n @ L_fill, 0.0, 1.0)
            diff_rim = np.clip(n @ L_rim, 0.0, 1.0)
            H_key = L_key + V_dir
            H_key /= np.linalg.norm(H_key)
            spec = np.power(np.clip(n @ H_key, 0.0, 1.0), m["shiny"]) * 0.32

            lit = (0.28 + 0.58 * diff_key + 0.22 * diff_fill + 0.14 * diff_rim)[:, None] * m["rgb"][None, :] + spec[:, None]
            col = np.clip(lit, 0.0, 1.0)

            sx = width * 0.5 + (u[F] - uc) * scale
            sy = height * 0.5 - (v[F] - vc) * scale
            sz = d[F]
            tris_x.append(sx)
            tris_y.append(sy)
            tris_z.append(sz)
            tris_col.append(col)
            tris_alpha.append(np.full(len(F), m["alpha"], dtype=np.float64))

        if not tris_x:
            return
        SX = np.concatenate(tris_x, axis=0)
        SY = np.concatenate(tris_y, axis=0)
        SZ = np.concatenate(tris_z, axis=0)
        COL = np.concatenate(tris_col, axis=0)
        ALP = np.concatenate(tris_alpha, axis=0)

        # For translucent pass, sort triangles back-to-front by mean depth
        if is_translucent:
            order = np.argsort(-SZ.mean(axis=1))
            SX, SY, SZ, COL, ALP = SX[order], SY[order], SZ[order], COL[order], ALP[order]

        x0, x1, x2 = SX[:, 0], SX[:, 1], SX[:, 2]
        y0, y1, y2 = SY[:, 0], SY[:, 1], SY[:, 2]
        z0, z1, z2 = SZ[:, 0], SZ[:, 1], SZ[:, 2]
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)

        xmin = np.clip(np.floor(np.minimum(np.minimum(x0, x1), x2)).astype(np.int32), 0, width - 1)
        xmax = np.clip(np.ceil(np.maximum(np.maximum(x0, x1), x2)).astype(np.int32), 0, width - 1)
        ymin = np.clip(np.floor(np.minimum(np.minimum(y0, y1), y2)).astype(np.int32), 0, height - 1)
        ymax = np.clip(np.ceil(np.maximum(np.maximum(y0, y1), y2)).astype(np.int32), 0, height - 1)

        for i in range(len(denom)):
            den = denom[i]
            if abs(den) < 0.05:
                continue
            xa, xb = xmin[i], xmax[i]
            ya, yb = ymin[i], ymax[i]
            if xa > xb or ya > yb:
                continue
            inv_den = 1.0 / den
            gx = np.arange(xa, xb + 1, dtype=np.float64)[None, :] + 0.5
            gy = np.arange(ya, yb + 1, dtype=np.float64)[:, None] + 0.5
            w0 = ((y1[i] - y2[i]) * (gx - x2[i]) + (x2[i] - x1[i]) * (gy - y2[i])) * inv_den
            w1 = ((y2[i] - y0[i]) * (gx - x2[i]) + (x0[i] - x2[i]) * (gy - y2[i])) * inv_den
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            if not np.any(inside):
                continue
            zp = w0 * z0[i] + w1 * z1[i] + w2 * z2[i]
            sub_z = zbuf[ya:yb + 1, xa:xb + 1]
            vis = inside & (zp < sub_z)
            if not np.any(vis):
                continue
            if not is_translucent:
                sub_z[vis] = zp[vis]
                img[ya:yb + 1, xa:xb + 1][vis] = COL[i]
            else:
                a = ALP[i]
                sub_img = img[ya:yb + 1, xa:xb + 1]
                sub_img[vis] = a * COL[i] + (1.0 - a) * sub_img[vis]

    rasterize_pass(opaque, is_translucent=False)
    rasterize_pass(translucent, is_translucent=True)

    # Subtle depth-discontinuity silhouette outline for crisp mechanical CAD look
    z_clean = np.where(np.isfinite(zbuf), zbuf, np.nan)
    dz_x = np.abs(np.diff(z_clean, axis=1, prepend=z_clean[:, :1]))
    dz_y = np.abs(np.diff(z_clean, axis=0, prepend=z_clean[:1, :]))
    edge_mask = (np.nan_to_num(dz_x, nan=0.0) > 1.8) | (np.nan_to_num(dz_y, nan=0.0) > 1.8)
    img[edge_mask] *= 0.62

    return np.clip(img, 0.0, 1.0), world_to_px


def annotate_px(ax, w2p, pt_world, text, dx_px=55, dy_px=-35, color="#0F172A", fc="#FFFFFF"):
    px, py = w2p(pt_world)
    ax.annotate(
        text,
        xy=(px, py),
        xytext=(px + dx_px, py + dy_px),
        fontsize=8.0,
        fontweight="bold",
        color=color,
        bbox=dict(boxstyle="round,pad=0.25", fc=fc, ec=color, lw=0.9, alpha=0.92),
        arrowprops=dict(arrowstyle="->", color=color, lw=1.1, connectionstyle="arc3,rad=0.08"),
    )


def main():
    doc = FreeCAD.openDocument(str(FCSTD_PATH))
    objs = {o.Name: o.Shape for o in doc.Objects if o.TypeId == "Part::Feature" and hasattr(o, "Shape") and not o.Shape.isNull()}

    # ------------------------------------------------------------------
    # VIEW 01: REAL CAD EXTERIOR & D09-W01 RIBBED FRONT FRAME
    # ------------------------------------------------------------------
    ext_names_exclude = {"A1_OPT_ENGINE_RESV_R_TBD", "A1_OPT_ENGINE_RESV_L_TBD"}
    meshes_ext = tessellate_objects(objs, lambda n: n not in ext_names_exclude, deflection=0.24)
    img_iso, w2p_iso = render_ortho_zbuffer(meshes_ext, eye=(165, 145, 78), target=(0, -68, -8), width=1150, height=780)

    # Rear-3/4 view with Brow Cover hidden to expose REAL D09-W01 ribbed brow pockets & nasal bridge relief!
    rear_keep = lambda n: (
        n in ("A0_Front_Frame_Main", "A0_PC_Demo_Lens_R", "A0_PC_Demo_Lens_L", "Nose_Pad_Assy_R", "Nose_Pad_Assy_L",
              "BROW_FPC_2L", "CAM_OV5640_MOD_INTERIM", "A1_OPT_ENGINE_RESV_R_TBD", "A1_OPT_ENGINE_RESV_L_TBD",
              "A0_Hinge_Stator_Ti_R", "A0_Hinge_Stator_Ti_L")
    )
    meshes_rear = tessellate_objects(objs, rear_keep, deflection=0.20)
    img_rear, w2p_rear = render_ortho_zbuffer(meshes_rear, eye=(-95, -135, 58), target=(0, -2, -10), width=860, height=440)

    # Right side profile orthographic view
    img_side, w2p_side = render_ortho_zbuffer(meshes_ext, eye=(260, -76, -12), target=(0, -76, -12), width=860, height=340)

    fig = plt.figure(figsize=(18, 10.2), dpi=170, facecolor="#F8FAFC")
    gs = fig.add_gridspec(2, 2, width_ratios=[1.28, 1.0], height_ratios=[1.15, 1.0], wspace=0.05, hspace=0.12)
    ax_iso = fig.add_subplot(gs[:, 0])
    ax_rear = fig.add_subplot(gs[0, 1])
    ax_side = fig.add_subplot(gs[1, 1])

    ax_iso.imshow(img_iso)
    ax_iso.set_title("A. Real FreeCAD 1.1.3 B-Rep Exterior — Front 3/4 Isometric (Identical Silhouette)", fontsize=10.5, fontweight="bold", color="#0F172A", pad=6)
    ax_iso.axis("off")
    annotate_px(ax_iso, w2p_iso, (0, 4.5, 2.2), "Center-Brow OV5640 Cam\n+ HW Privacy LED", dx_px=-85, dy_px=-110, color="#1D4ED8")
    annotate_px(ax_iso, w2p_iso, (65.6, -13.0, 0.0), "Coaxial Ti Hidden Hinge\n(±5° Cant, 0.000mm Clash)", dx_px=65, dy_px=-60, color="#0F766E")
    annotate_px(ax_iso, w2p_iso, (68.0, -105.5, 0.0), "Dual Quick-Release Split\n(8-Pin Mag Pogo + N52)", dx_px=25, dy_px=-85, color="#B45309")
    annotate_px(ax_iso, w2p_iso, (68.0, -90.35, -5.0), "GCT USB4505-GF-A\nDownward Mid-Mount", dx_px=-120, dy_px=85, color="#7C3AED")

    ax_rear.imshow(img_rear)
    ax_rear.set_title("B. Rear-Inner 3/4 View (Brow Cover Hidden) — Real D09-W01 Ribbed Hollowing", fontsize=10.5, fontweight="bold", color="#0F172A", pad=6)
    ax_rear.axis("off")
    annotate_px(ax_rear, w2p_rear, (24.0, 1.0, 3.8), "4× Ribbed Brow Pockets/Side\n(1.8mm Ribs, ≥1.15mm Wall)", dx_px=-135, dy_px=-55, color="#B91C1C")
    annotate_px(ax_rear, w2p_rear, (-54.0, -4.0, 0.0), "Protected A1 Optical Bay\n(16×14.5×7.2mm TBD)", dx_px=-120, dy_px=65, color="#0284C7")
    annotate_px(ax_rear, w2p_rear, (4.5, 0.5, -4.0), "Twin Nasal Pockets\n(3.6mm Central Spine)", dx_px=65, dy_px=45, color="#0F766E")

    ax_side.imshow(img_side)
    ax_side.set_title("C. Right Side Profile (142.5mm Total Temple = 92.5mm Fixed + 50.0mm QR Mini)", fontsize=10.5, fontweight="bold", color="#0F172A", pad=6)
    ax_side.axis("off")
    annotate_px(ax_side, w2p_side, (68.0, -41.69, -4.5), "A0 PACK-142 CoG\nY=-41.69mm (62.2% Nose / 37.8% Ear)", dx_px=-115, dy_px=-70, color="#1D4ED8")
    annotate_px(ax_side, w2p_side, (68.0, -130.0, 0.0), "50mm Detachable Mini Temple\n(GRP220535, Unchanged 0.95mm Wall)", dx_px=-165, dy_px=55, color="#0F766E")

    fig.suptitle("ZYD HALO ME-02 | REAL CAD RENDER 01 — Exterior & D09-W01 Lightweight Structure (FreeCAD 1.1.3 B-Rep)", fontsize=13.5, fontweight="bold", color="#0F172A", y=0.985)
    fig.text(0.5, 0.012, "Source: mechanical/cad/ZYD_HALO_ME02_Master_Assembly.FCStd | MASTER 3d4ce327 (330 FPs) | D09-W01 af25bfe3 | CANDIDATE — NOT FROZEN / NOT FOR FAB", ha="center", fontsize=8.5, color="#475569")
    fig.savefig(DWG_DIR / "CAD_VIEW_01_EXTERIOR_D09W01.png", dpi=170, bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # VIEW 02: REAL CAD INTERNAL STACKUP CUTAWAY (330 FPs + THERMAL + D09-W01)
    # ------------------------------------------------------------------
    # Panel A: Right Temple Internal Cutaway (inboard view from X < 68 looking +X, showing B.Cu tandem FH35C, TH_SKIN_R, SPK_R, BAT_R, PCB3 USB4505!)
    r_cut_keep = lambda n: (
        n.startswith("PCB1_") or n.startswith("PCB3_") or
        n in ("SPK_R_0712_SLIM_INTERIM", "BAT_R_BASE_LP400718_INTERIM", "TAIL_FPC_10P_R",
              "Thermal_APG_Spreader_R", "QR_Socket_8Pin_Mag_R_INTERIM", "BAT_R_REM_GRP220535_INTERIM",
              "A0_Hinge_Stator_Ti_R", "A0_Hinge_Rotor_Ti_R", "HINGE_FPC_DYN_R",
              "A0_Temple_R_Outer_Body", "A0_Mini_Temple_R_Body")
    )
    meshes_rcut = tessellate_objects(objs, r_cut_keep, deflection=0.16, override_alpha={"A0_Temple_R_Outer_Body": 0.16, "A0_Mini_Temple_R_Body": 0.16})
    img_rcut, w2p_rcut = render_ortho_zbuffer(meshes_rcut, eye=(18.0, -78.0, 14.0), target=(68.5, -78.0, 0.0), width=1380, height=440)

    # Panel B: Left Temple Internal Cutaway (inboard view from X > -68 looking -X, showing PCB2 138 FPs, SPK_L, BAT_L, L_QR_FPC, BAT_L_REM)
    l_cut_keep = lambda n: (
        n.startswith("PCB2_") or
        n in ("SPK_L_0712_SLIM_INTERIM", "BAT_L_BASE_GRP220550_INTERIM", "L_QR_FPC_8P_L",
              "Thermal_APG_Spreader_L", "QR_Socket_8Pin_Mag_L_INTERIM", "BAT_L_REM_GRP220535_INTERIM",
              "A0_Hinge_Stator_Ti_L", "A0_Hinge_Rotor_Ti_L", "HINGE_FPC_DYN_L",
              "A0_Temple_L_Outer_Body", "A0_Mini_Temple_L_Body")
    )
    meshes_lcut = tessellate_objects(objs, l_cut_keep, deflection=0.16, override_alpha={"A0_Temple_L_Outer_Body": 0.16, "A0_Mini_Temple_L_Body": 0.16})
    img_lcut, w2p_lcut = render_ortho_zbuffer(meshes_lcut, eye=(-18.0, -78.0, 14.0), target=(-68.5, -78.0, 0.0), width=1380, height=420)

    fig = plt.figure(figsize=(18, 9.8), dpi=170, facecolor="#F8FAFC")
    gs = fig.add_gridspec(2, 1, hspace=0.14)
    ax_r = fig.add_subplot(gs[0, 0])
    ax_l = fig.add_subplot(gs[1, 0])

    ax_r.imshow(img_rcut)
    ax_r.set_title("A. Right Temple Internal Stackup Cutaway (Inboard View, Ghosted Outer Shell) — MASTER 3d4ce327 PCB1 (176 FPs) + PCB3 (16 FPs)", fontsize=10.5, fontweight="bold", color="#0F172A", pad=6)
    ax_r.axis("off")
    annotate_px(ax_r, w2p_rcut, (68.3, -27.0, 1.4), "Tandem J_FPC_R1 & R2\n(1.00mm Gap, ME-R1C-01 CLOSED)", dx_px=-185, dy_px=-85, color="#0F766E")
    annotate_px(ax_r, w2p_rcut, (68.3, -32.05, 0.30), "TH_SKIN_R (B.Cu 15.05, 3.60)\n4.850mm Aft of U1 | 2.26mm to Liner", dx_px=-125, dy_px=75, color="#DC2626")
    annotate_px(ax_r, w2p_rcut, (69.6, -52.9, 1.8), "MK1 + 360° GND Ring\n+ Local APG_R Cutout", dx_px=-30, dy_px=-88, color="#B45309")
    annotate_px(ax_r, w2p_rcut, (68.0, -70.8, 0.0), "BAT_R_BASE\nLP400718 (32mAh)", dx_px=-15, dy_px=82, color="#1D4ED8")
    annotate_px(ax_r, w2p_rcut, (68.0, -90.35, -1.6), "PCB3 GCT USB4505-GF-A\n(3.16mm + 4× TH Stakes)", dx_px=-40, dy_px=-85, color="#7C3AED")
    annotate_px(ax_r, w2p_rcut, (68.0, -130.0, 0.0), "BAT_R_REM GRP220535\n(39mAh Detachable)", dx_px=-135, dy_px=78, color="#1D4ED8")

    ax_l.imshow(img_lcut)
    ax_l.set_title("B. Left Temple Internal Stackup Cutaway (Inboard View, Ghosted Outer Shell) — MASTER 3d4ce327 PCB2 (138 FPs) + Dual-Track PACK-142/149", fontsize=10.5, fontweight="bold", color="#0F172A", pad=6)
    ax_l.axis("off")
    annotate_px(ax_l, w2p_lcut, (-68.4, -27.0, 0.0), "PCB2 (138 FPs, 30×7.4mm)\nJ_FPC_L1 & D_SUP_LB Clear (ME-R1C-03 CLOSED)", dx_px=30, dy_px=-85, color="#0F766E")
    annotate_px(ax_l, w2p_lcut, (-67.0, -55.0, 0.0), "Symmetric SPK_L_0712\n(Downward Acoustic Nozzle)", dx_px=-50, dy_px=82, color="#B45309")
    annotate_px(ax_l, w2p_lcut, (-69.0, -74.0, 0.0), "BAT_L_BASE Bay\nPACK-142 LP400718 / PACK-149 GRP220550", dx_px=-60, dy_px=-85, color="#1D4ED8")
    annotate_px(ax_l, w2p_lcut, (-68.0, -105.5, 0.0), "QR 8-Pin Mag Pogo\n(Pin-7 DET_INT# LMFB)", dx_px=-65, dy_px=78, color="#7C3AED")
    annotate_px(ax_l, w2p_lcut, (-68.0, -130.0, 0.0), "BAT_L_REM GRP220535\n(39mAh Detachable)", dx_px=-145, dy_px=-80, color="#1D4ED8")

    fig.suptitle("ZYD HALO ME-02 | REAL CAD RENDER 02 — Internal 330-Footprint ECAD-MCAD Stackup Cutaway (0 Collisions)", fontsize=13.5, fontweight="bold", color="#0F172A", y=0.985)
    fig.text(0.5, 0.012, "Rendered directly from ZYD_HALO_ME02_Master_Assembly.FCStd | 330 FPs (324 Solids + 6 Non-Solid Board Features) | Comp-vs-Mech: 0/2,678 | Comp-vs-Comp: 0/12,133", ha="center", fontsize=8.5, color="#475569")
    fig.savefig(DWG_DIR / "CAD_VIEW_02_INTERNAL_STACKUP_330FP.png", dpi=170, bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # VIEW 03: REAL CAD EXPLODED ASSEMBLY (SA01..SA05)
    # ------------------------------------------------------------------
    exp_offsets = {}
    for n in objs:
        if "Front_Frame_Main" in n:
            exp_offsets[n] = (0.0, 26.0, 0.0)
        elif "PC_Demo_Lens" in n:
            exp_offsets[n] = (0.0, 48.0, -6.0)
        elif "Nose_Pad" in n:
            exp_offsets[n] = (0.0, 18.0, -24.0)
        elif "Front_Brow_Cover" in n:
            exp_offsets[n] = (0.0, 4.0, 24.0)
        elif "BROW_FPC" in n or "CAM_OV5640" in n or "PRIVACY_LED" in n or "J_OPT" in n:
            exp_offsets[n] = (0.0, 15.0, 14.0)
        elif "A1_OPT_ENGINE" in n or "Opt_Pocket_Cover" in n:
            sx = 16.0 if "_R" in n else -16.0
            exp_offsets[n] = (sx, 14.0, -20.0)
        elif "Hinge_" in n or "HNG_Pin" in n or "HINGE_FPC" in n:
            sx = 12.0 if "_R" in n else -12.0
            exp_offsets[n] = (sx, 2.0, 0.0)
        elif "Temple_R_Outer_Body" in n:
            exp_offsets[n] = (34.0, -14.0, 0.0)
        elif "Temple_R_Inner_Cover" in n or "Thermal_Skin_Liner_R" in n:
            exp_offsets[n] = (-4.0, -14.0, 0.0)
        elif "Thermal_APG_Spreader_R" in n:
            exp_offsets[n] = (24.0, -14.0, 0.0)
        elif n.startswith("PCB1_") or n.startswith("PCB3_") or n in ("SPK_R_0712_SLIM_INTERIM", "BAT_R_BASE_LP400718_INTERIM", "TAIL_FPC_10P_R", "Fasteners_M1p2_Set_R"):
            exp_offsets[n] = (14.0, -14.0, 0.0)
        elif "Temple_L_Outer_Body" in n:
            exp_offsets[n] = (-34.0, -14.0, 0.0)
        elif "Temple_L_Inner_Cover" in n or "Thermal_Skin_Liner_L" in n:
            exp_offsets[n] = (4.0, -14.0, 0.0)
        elif "Thermal_APG_Spreader_L" in n:
            exp_offsets[n] = (-24.0, -14.0, 0.0)
        elif n.startswith("PCB2_") or n in ("SPK_L_0712_SLIM_INTERIM", "BAT_L_BASE_GRP220550_INTERIM", "L_QR_FPC_8P_L", "Fasteners_M1p2_Set_L"):
            exp_offsets[n] = (-14.0, -14.0, 0.0)
        elif "Mini_Temple_R" in n or ("_R" in n and ("QR_" in n or "BAT_R_REM" in n)):
            dy = -42.0 if "Cover" not in n else -42.0
            dx = 26.0 if "Body" in n else (4.0 if "Cover" in n else 15.0)
            exp_offsets[n] = (dx, dy, 0.0)
        elif "Mini_Temple_L" in n or ("_L" in n and ("QR_" in n or "BAT_L_REM" in n)):
            dx = -26.0 if "Body" in n else (-4.0 if "Cover" in n else -15.0)
            exp_offsets[n] = (dx, -42.0, 0.0)

    meshes_exp = tessellate_objects(objs, lambda n: True, offsets=exp_offsets, deflection=0.28)
    img_exp, w2p_exp = render_ortho_zbuffer(meshes_exp, eye=(220, 170, 135), target=(0, -68, -8), width=1600, height=920, pad_frac=0.06)

    fig, ax = plt.subplots(figsize=(18, 10.3), dpi=170, facecolor="#F8FAFC")
    ax.imshow(img_exp)
    ax.axis("off")
    annotate_px(ax, w2p_exp, (0, 50, -16), "SA01a: 2× PC Demo Lenses\n(Replaced by 6–8g Optical on A1)", dx_px=-200, dy_px=75, color="#0284C7")
    annotate_px(ax, w2p_exp, (-20, 28, 4), "SA01b: D09-W01 Ribbed Front Frame\n(-17.9% Vol: -1.91g SLA / -2.97g TR90)", dx_px=-230, dy_px=-75, color="#B91C1C")
    annotate_px(ax, w2p_exp, (0, 6, 26), "SA01c: 0.65mm Brow Cover + Brow FPC\n+ OV5640 Cam + 2× DF40C-20DP", dx_px=-120, dy_px=-75, color="#1D4ED8")
    annotate_px(ax, w2p_exp, (68, 10, -22), "SA01d: Dual A1 Optical Reservations\n(16×14.5×7.2mm, Independent Optical Repo)", dx_px=45, dy_px=75, color="#0F766E")
    annotate_px(ax, w2p_exp, (102, -62, 0), "SA02: Right Temple Outer Shell + APG_R\n+ PCB1 (176 FPs) + PCB3 (16 FPs) + SPK_R + LP400718", dx_px=35, dy_px=-85, color="#7C3AED")
    annotate_px(ax, w2p_exp, (-102, -62, 0), "SA03: Left Temple Outer Shell + APG_L\n+ PCB2 (138 FPs) + SPK_L + BAT_L_BASE", dx_px=-220, dy_px=-55, color="#0F766E")
    annotate_px(ax, w2p_exp, (92, -172, 0), "SA05: Dual Quick-Release Mini Temples\n(8-Pin Mag Pogo + N52 + POM Latch + 2× GRP220535)", dx_px=-45, dy_px=70, color="#B45309")

    fig.suptitle("ZYD HALO ME-02 | REAL CAD RENDER 03 — Full Exploded Mechanical Assembly (SA01–SA05, FreeCAD 1.1.3 B-Rep)", fontsize=13.5, fontweight="bold", color="#0F172A", y=0.975)
    fig.text(0.5, 0.015, "Source: ZYD_HALO_ME02_Master_Assembly.FCStd | 330 Real PCB Footprints + D09-W01 Ribbed Structure + Ti M1.2 Screws + Hollow Nose Pads | CANDIDATE — NOT FROZEN", ha="center", fontsize=8.5, color="#475569")
    fig.savefig(DWG_DIR / "CAD_VIEW_03_EXPLODED_ASSEMBLY.png", dpi=170, bbox_inches="tight")
    plt.close(fig)

    print("REAL_CAD_RENDERS_OK | CAD_VIEW_01_EXTERIOR_D09W01.png | CAD_VIEW_02_INTERNAL_STACKUP_330FP.png | CAD_VIEW_03_EXPLODED_ASSEMBLY.png")


if __name__ == "__main__":
    main()
