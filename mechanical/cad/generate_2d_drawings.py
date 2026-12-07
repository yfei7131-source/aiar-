#!/usr/bin/env python3
"""
ZYD HALO ME-01 — 2D Key-Dimension Engineering Drawing Generator (SVG + PNG + ASCII DXF R12).
Generates 5 multi-view dimensioned engineering drawing sheets directly from ME-01 parametric SSOT
and verification outputs into mechanical/drawings/.
"""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, Circle, Arc

MECH_ROOT = Path(__file__).resolve().parent.parent
DWG_DIR = MECH_ROOT / "drawings"
REP_DIR = MECH_ROOT / "reports"
DWG_DIR.mkdir(parents=True, exist_ok=True)


class SimpleDXFWriter:
    """Minimal, 100% compliant AutoCAD R12 (AC1009) ASCII DXF writer for 2D key dimensions."""

    def __init__(self):
        self.entities = []

    def add_line(self, x1, y1, x2, y2, layer="GEOM"):
        self.entities.append(
            f"0\nLINE\n8\n{layer}\n10\n{x1:.4f}\n20\n{y1:.4f}\n30\n0.0\n11\n{x2:.4f}\n21\n{y2:.4f}\n31\n0.0\n"
        )

    def add_rect(self, x, y, w, h, layer="GEOM"):
        self.add_line(x, y, x + w, y, layer)
        self.add_line(x + w, y, x + w, y + h, layer)
        self.add_line(x + w, y + h, x, y + h, layer)
        self.add_line(x, y + h, x, y, layer)

    def add_circle(self, cx, cy, r, layer="GEOM"):
        self.entities.append(
            f"0\nCIRCLE\n8\n{layer}\n10\n{cx:.4f}\n20\n{cy:.4f}\n30\n0.0\n40\n{r:.4f}\n"
        )

    def add_text(self, x, y, text, height=2.0, layer="DIM"):
        clean = "".join(c if 32 <= ord(c) < 127 else " " for c in text)
        self.entities.append(
            f"0\nTEXT\n8\n{layer}\n10\n{x:.4f}\n20\n{y:.4f}\n30\n0.0\n40\n{height:.3f}\n1\n{clean}\n"
        )

    def add_dim_h(self, x1, x2, y, text, layer="DIM"):
        self.add_line(x1, y, x2, y, layer)
        self.add_line(x1, y - 1.0, x1, y + 1.0, layer)
        self.add_line(x2, y - 1.0, x2, y + 1.0, layer)
        self.add_text((x1 + x2) / 2.0 - len(text) * 0.5, y + 1.2, text, 1.8, layer)

    def save(self, path: Path):
        header = (
            "0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1009\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n"
            "0\nSECTION\n2\nENTITIES\n"
        )
        footer = "0\nENDSEC\n0\nEOF\n"
        path.write_text(header + "".join(self.entities) + footer, encoding="ascii")


def draw_dim(ax, p1, p2, label, offset=0.0, horizontal=True, color="#1D4ED8", fontsize=8):
    x1, y1 = p1
    x2, y2 = p2
    if horizontal:
        ym = max(y1, y2) + offset if offset >= 0 else min(y1, y2) + offset
        ax.plot([x1, x1], [y1, ym], color=color, lw=0.6, ls="--")
        ax.plot([x2, x2], [y2, ym], color=color, lw=0.6, ls="--")
        ax.annotate("", xy=(x1, ym), xytext=(x2, ym), arrowprops=dict(arrowstyle="<->", color=color, lw=0.9))
        ax.text((x1 + x2) / 2.0, ym + (0.6 if offset >= 0 else -1.8), label, ha="center", va="bottom", color=color, fontsize=fontsize, fontweight="bold")
    else:
        xm = max(x1, x2) + offset if offset >= 0 else min(x1, x2) + offset
        ax.plot([x1, xm], [y1, y1], color=color, lw=0.6, ls="--")
        ax.plot([x2, xm], [y2, y2], color=color, lw=0.6, ls="--")
        ax.annotate("", xy=(xm, y1), xytext=(xm, y2), arrowprops=dict(arrowstyle="<->", color=color, lw=0.9))
        ax.text(xm + (0.8 if offset >= 0 else -0.8), (y1 + y2) / 2.0, label, ha="left" if offset >= 0 else "right", va="center", color=color, fontsize=fontsize, fontweight="bold", rotation=90)


def add_title_block(fig, sheet_no: str, title: str, subtitle: str):
    fig.suptitle(f"ZYD HALO ME-02 | {sheet_no} — {title}", fontsize=13, fontweight="bold", y=0.992, color="#0F172A")
    fig.text(
        0.5, 0.930,
        f"{subtitle} | Units: mm | Projection: 3rd Angle | Status: CANDIDATE / NOT FROZEN / NOT FOR FAB / WAIT_SNAP-1",
        ha="center", fontsize=8.5, color="#475569",
    )
    fig.text(
        0.99, 0.008,
        "ME-02-v2.5-IC01-R1D | MASTER 3d4ce327 (330 FPs) | D09-W01 af25bfe3 | FreeCAD 1.1.3 Native B-Rep | Physical Strength, Fatigue, Thermal & Comfort UNVERIFIED",
        ha="right", fontsize=7.5, color="#64748B",
    )


def save_sheet(fig, dxf: SimpleDXFWriter, stem: str):
    fig.savefig(DWG_DIR / f"{stem}.svg", bbox_inches="tight")
    fig.savefig(DWG_DIR / f"{stem}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    dxf.save(DWG_DIR / f"{stem}.dxf")


def make_dwg_01():
    dxf = SimpleDXFWriter()
    mass_rep = json.loads((REP_DIR / "ME02_MASS_COG_BUDGET_REPORT.json").read_text(encoding="utf-8")) if (REP_DIR / "ME02_MASS_COG_BUDGET_REPORT.json").exists() else {}
    p142 = mass_rep.get("pack_142_priority_mass_and_cog", {})
    cog = p142.get("center_of_gravity_a0_world_mm", mass_rep.get("center_of_gravity_a0_world_mm", [1.9, -41.2, -4.6]))
    a0_net = p142.get("a0_net_mass_g", mass_rep.get("a0_net_mass_g", 37.5))
    a0_m8 = p142.get("a0_mass_with_8pct_mfg_margin_g", mass_rep.get("a0_mass_with_8pct_mfg_margin_g", 40.5))

    fig, axes = plt.subplots(1, 3, figsize=(18, 6.2))
    add_title_block(fig, "DWG-01", "Master Overall Orthographic & Envelope Dimensions", f"D09-W01 PACK-142 W0-SLA | A0 Net {a0_net:.2f}g (+8%={a0_m8:.2f}g <= 50g) | CoG=({cog[0]:.1f}, {cog[1]:.1f}, {cog[2]:.1f}) mm")

    # 1. Front View (X-Z)
    ax = axes[0]
    ax.set_title("FRONT VIEW (X-Z)", fontsize=10, fontweight="bold")
    ax.add_patch(FancyBboxPatch((-72, -3.8), 144, 9.8, boxstyle="round,pad=0.3,rounding_size=1.2", fc="#E2E8F0", ec="#0F172A", lw=1.3))
    dxf.add_rect(-72, -3.8, 144, 9.8, "FRAME")
    for sgn in (-1, 1):
        xc = sgn * 34.0
        ax.add_patch(FancyBboxPatch((xc - 27.2, -36.2), 54.4, 40.4, boxstyle="round,pad=0,rounding_size=7.0", fc="#E2E8F0", ec="#0F172A", lw=1.3))
        ax.add_patch(FancyBboxPatch((xc - 25.0, -34.0), 50.0, 36.0, boxstyle="round,pad=0,rounding_size=5.8", fc="#DBEAFE", ec="#2563EB", lw=1.0, alpha=0.6))
        dxf.add_rect(xc - 25.0, -34.0, 50.0, 36.0, "LENS")
    # Camera + Privacy LED
    ax.add_patch(Circle((0, 2.15), 1.6, fc="#1E293B", ec="#0F172A"))
    ax.add_patch(Circle((4.6, 2.15), 0.8, fc="#22C55E", ec="#15803D"))
    dxf.add_circle(0, 2.15, 1.6, "CAM")
    ax.text(0, 8.2, "OV5640 Cam + Privacy LED", ha="center", fontsize=7.5, color="#0F172A")
    draw_dim(ax, (-72, 6.0), (72, 6.0), "144.0 Outer Width", offset=6.5)
    draw_dim(ax, (9, -34), (59, -34), "50.0 Lens", offset=-5.5)
    draw_dim(ax, (-9, -16), (9, -16), "18.0", offset=2.0)
    draw_dim(ax, (72, -36.2), (72, 6.0), "42.2 Rim / 40.0 Nom", offset=6.0, horizontal=False)
    ax.set_xlim(-92, 95)
    ax.set_ylim(-50, 22)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("X (mm, +Right)")
    ax.set_ylabel("Z (mm, +Up)")

    # 2. Top Plan View (X-Y) — Open + Folded Right Temple Overlay!
    ax = axes[1]
    ax.set_title("TOP PLAN VIEW (X-Y) — OPEN & 90° FOLDED", fontsize=10, fontweight="bold")
    ax.add_patch(patches.Rectangle((-72, -1.5), 144, 5.7, fc="#E2E8F0", ec="#0F172A", lw=1.2))
    # A1 optical pockets
    for sgn in (-1, 1):
        ox = 46.0 if sgn > 0 else -62.0
        ax.add_patch(patches.Rectangle((ox, -11.0), 16.0, 14.5, fc="#FEF3C7", ec="#D97706", lw=1.0, ls="--"))
        # Fixed temples
        tx = 64.5 if sgn > 0 else -71.5
        ax.add_patch(patches.Rectangle((tx, -105.0), 7.0, 92.5, fc="#CBD5E1", ec="#0F172A", lw=1.2))
        # Mini temples
        mx = 65.0 if sgn > 0 else -71.0
        ax.add_patch(patches.Rectangle((mx, -155.0), 6.0, 50.0, fc="#94A3B8", ec="#0F172A", lw=1.2))
        ax.plot(sgn * 65.6, -12.5, "ro", ms=4)
        dxf.add_rect(tx, -105.0, 7.0, 92.5, "TEMPLE")
        dxf.add_rect(mx, -155.0, 6.0, 50.0, "MINI")
    # 90-deg Folded Right Temple Overlay (clears A1 optical pocket at Y=-10.4!)
    ax.add_patch(patches.Rectangle((65.6 - 142.5, -18.9), 142.5, 7.0, fc="#FCA5A5", ec="#DC2626", lw=1.0, ls=":", alpha=0.35))
    ax.text(0, -25.0, "90° Folded Temple (Clears A1 Opt Y=-10.4 by +1.19mm!)", ha="center", fontsize=7, color="#B91C1C")
    # CoG Marker
    ax.plot(cog[0], cog[1], "k+", ms=10, mew=2)
    ax.text(cog[0] + 4, cog[1], f"CoG Y={cog[1]:.1f}", fontsize=7.5, fontweight="bold")
    draw_dim(ax, (-68, -155), (68, -155), "136.0 Temple CL", offset=-12.0)
    draw_dim(ax, (71.5, -105.5), (71.5, -13.0), "92.5 Fixed", offset=8.0, horizontal=False)
    draw_dim(ax, (71.0, -155.5), (71.0, -105.5), "50.0 QR Mini", offset=8.0, horizontal=False)
    ax.set_xlim(-92, 98)
    ax.set_ylim(-178, 18)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm, +Fwd / -Aft)")

    # 3. Right Side Elevation (Y-Z)
    ax = axes[2]
    ax.set_title("RIGHT SIDE ELEVATION (Y-Z)", fontsize=10, fontweight="bold")
    ax.add_patch(patches.Rectangle((-13.0, -5.0), 17.8, 11.0, fc="#E2E8F0", ec="#0F172A", lw=1.2))
    ax.add_patch(patches.Rectangle((-105.5, -5.0), 92.5, 10.0, fc="#CBD5E1", ec="#0F172A", lw=1.2))
    ax.add_patch(patches.Rectangle((-149.5, -4.0), 43.9, 8.0, fc="#94A3B8", ec="#0F172A", lw=1.2))
    ax.add_patch(patches.Rectangle((-155.5, -4.8), 6.5, 7.4, fc="#94A3B8", ec="#0F172A", lw=1.2))
    # Internal layout callouts
    ax.add_patch(patches.Rectangle((-59.0, -3.9), 42.0, 7.8, fc="#86EFAC", ec="#15803D", lw=0.9, alpha=0.85))
    ax.add_patch(patches.Rectangle((-80.35, -3.75), 19.0, 7.5, fc="#FDE047", ec="#CA8A04", lw=0.9, alpha=0.85))
    ax.add_patch(patches.Rectangle((-98.0, -3.7), 17.0, 7.4, fc="#93C5FD", ec="#1D4ED8", lw=0.9, alpha=0.85))
    ax.add_patch(patches.Rectangle((-149.0, -2.8), 38.0, 5.6, fc="#FDE047", ec="#CA8A04", lw=0.9, alpha=0.85))
    # USB-C downward exit arrow
    ax.annotate("USB-C Down\nY=-90.35", xy=(-90.35, -5.0), xytext=(-90.35, -18.0), ha="center", fontsize=7.5, color="#1D4ED8",
                arrowprops=dict(arrowstyle="->", color="#1D4ED8", lw=1.2))
    ax.text(-38.0, 0.0, "PCB1\n42mm", ha="center", va="center", fontsize=7, fontweight="bold")
    ax.text(-70.8, 0.0, "LP400718\n19mm", ha="center", va="center", fontsize=6.5, fontweight="bold")
    ax.text(-89.5, 0.0, "PCB3", ha="center", va="center", fontsize=6.5, fontweight="bold")
    ax.text(-130.0, 0.0, "GRP220535 (38mm)", ha="center", va="center", fontsize=6.5, fontweight="bold")
    draw_dim(ax, (-155.5, 5.0), (-13.0, 5.0), "142.5 Total Temple from Hinge (<=145)", offset=7.5)
    draw_dim(ax, (-105.5, -5.0), (-105.5, 5.0), "10.0", offset=10.0, horizontal=False)
    draw_dim(ax, (-155.5, -4.0), (-155.5, 4.0), "8.0", offset=-8.0, horizontal=False)
    ax.set_xlim(-175, 18)
    ax.set_ylim(-28, 22)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("Y (mm, -Aft)")
    ax.set_ylabel("Z (mm, +Up)")

    fig.tight_layout(rect=[0, 0.03, 1, 0.89])
    save_sheet(fig, dxf, "DWG_01_Master_Overall_Orthographic")


def make_dwg_02():
    dxf = SimpleDXFWriter()
    fig, axes = plt.subplots(1, 5, figsize=(19, 5.6))
    add_title_block(fig, "DWG-02", "Temple Cross-Sections, Phase A Relief Study & PCB Fit", "Scale 10:1 | MECH-05 Clamshell (+/-0.10mm Ream) | ECO-ME-01A (+0.62 WC) vs M2 Mech-Only (-0.15 WC / MK1 Blocked)")

    sections = [
        ("A-A: PCB1 Front (U1 Zone)", "X=[64.5..71.5] | Z_in=8.10 vs 7.80 PCB1\nWC=+0.10mm PASS (MECH-05 Ream)\nC1/C4<=1.05, Q_REV<=0.95 (ECO-ME-05)", [
            (64.50, -5.0, 7.0, 10.0, "#CBD5E1", "#0F172A", ""),
            (65.40, -4.05, 5.15, 8.10, "#FFFFFF", "#475569", ""),
            (65.42, -3.6, 0.32, 7.2, "#FDE68A", "#D97706", ""),
            (70.42, -3.6, 0.10, 7.2, "#475569", "#0F172A", ""),
            (68.55, -3.90, 0.80, 7.80, "#22C55E", "#14532D", ""),
            (69.35, -3.50, 0.90, 7.00, "#1E293B", "#0F172A", ""),
            (67.45, -3.00, 1.10, 6.00, "#64748B", "#0F172A", ""),
        ]),
        ("B-B: PCB1 Rear + SPK_R", "ECO-ME-01A: J_TAIL_1->x=29.5 B.Cu\n0.000mm3 | +0.62mm WC | MK1 +2.25mm\n(M2 Mech-Only: 0mm3 but MK1 blocked)", [
            (64.50, -5.0, 7.0, 10.0, "#CBD5E1", "#0F172A", ""),
            (65.40, -4.05, 5.15, 8.10, "#FFFFFF", "#475569", ""),
            (65.50, -3.50, 2.00, 7.00, "#60A5FA", "#1D4ED8", "SPK_R 0712\n2.00x7.00"),
            (68.55, -3.90, 0.80, 7.80, "#22C55E", "#14532D", "PCB1"),
            (69.35, -3.00, 1.00, 6.00, "#1E293B", "#0F172A", "F.Cu<=1.0"),
            (68.22, -2.50, 0.33, 5.00, "#86EFAC", "#15803D", "0201 0.33"),
            (65.50, -5.00, 1.80, 1.00, "#DBEAFE", "#2563EB", "Nozzle"),
        ]),
        ("C-C: BAT_R_BASE + Tail FPC", "LP400718 (4.0x7.5) + TAIL_FPC (0.15)\n+0.35mm Swelling Foam Outboard", [
            (64.50, -5.0, 7.0, 10.0, "#CBD5E1", "#0F172A", ""),
            (65.40, -4.05, 5.15, 8.10, "#FFFFFF", "#475569", ""),
            (66.15, -3.75, 4.00, 7.50, "#FDE047", "#CA8A04", "LP400718\n4.0x7.5"),
            (65.60, -1.60, 0.15, 3.20, "#F97316", "#C2410C", "10P FPC"),
            (70.15, -3.60, 0.35, 7.20, "#FED7AA", "#EA580C", "Foam"),
        ]),
        ("D-D: PCB3 + USB4505 Down", "IC01-R1: GCT USB4505-GF-A (3.16mm H!)\n1.00mm offset -> X=[66.24..69.40]\nWidened Aperture 9.5x3.6 @ X=67.82", [
            (64.50, -5.0, 7.0, 10.0, "#CBD5E1", "#0F172A", ""),
            (65.40, -4.05, 5.15, 8.10, "#FFFFFF", "#475569", ""),
            (67.60, -3.70, 0.80, 7.40, "#22C55E", "#14532D", "PCB3"),
            (66.24, -4.90, 3.16, 6.50, "#94A3B8", "#0F172A", "USB4505\n3.16x6.50"),
            (66.02, -5.05, 3.60, 1.05, "#DBEAFE", "#1D4ED8", "3.60 Exit"),
        ]),
        ("E-E: Left BAT_L + SPK_L / Mini", "Left: GRP220550 (2.62) + SPK_L (2.00)\n+ L_QR_FPC (0.15) inside 5.15mm X_in\nWC=+0.03mm (+0.19 RSS)", [
            (-71.50, -5.0, 7.0, 10.0, "#CBD5E1", "#0F172A", ""),
            (-70.55, -4.05, 5.15, 8.10, "#FFFFFF", "#475569", ""),
            (-70.50, -2.10, 0.15, 4.20, "#F97316", "#C2410C", "FPC"),
            (-70.30, -2.80, 2.62, 5.60, "#FDE047", "#CA8A04", "GRP220550\n2.62x5.6"),
            (-67.50, -3.50, 2.00, 7.00, "#60A5FA", "#1D4ED8", "SPK_L\n2.00"),
            (-67.30, -5.00, 1.80, 1.00, "#DBEAFE", "#2563EB", "Nozzle"),
        ]),
    ]

    for idx, (title, sub, rects) in enumerate(sections):
        ax = axes[idx]
        ax.set_title(title, fontsize=9, fontweight="bold")
        x_base = rects[0][0]
        for rx, rz, rw, rh, fc, ec, lbl in rects:
            ax.add_patch(patches.Rectangle((rx, rz), rw, rh, fc=fc, ec=ec, lw=1.0))
            dxf.add_rect(rx - x_base + idx * 14.0, rz, rw, rh, f"SEC_{idx+1}")
            if lbl and rw >= 1.5:
                ax.text(rx + rw / 2, rz + rh / 2, lbl, ha="center", va="center", fontsize=6.5, fontweight="bold", color="#0F172A")
        ax.text(x_base + 3.5, -7.2, sub, ha="center", va="top", fontsize=7, color="#334155")
        ax.set_xlim(x_base - 1.5, x_base + 8.5)
        ax.set_ylim(-9.8, 6.8)
        ax.set_aspect("equal")
        ax.grid(True, alpha=0.25)
        ax.set_xlabel("X (mm)")
        if idx == 0:
            ax.set_ylabel("Z (mm)")

    fig.tight_layout(rect=[0, 0.03, 1, 0.89])
    save_sheet(fig, dxf, "DWG_02_Temple_CrossSections_PCB_Fit")


def make_dwg_03():
    dxf = SimpleDXFWriter()
    fig, axes = plt.subplots(1, 2, figsize=(16, 6.2))
    add_title_block(fig, "DWG-03", "Hidden Coaxial Ti-6Al-4V Micro-Hinge, 0°/90° Stops & Dynamic FPC", "Coaxial Pin Dia 1.00 / Bore 1.05 at P_R=(65.60,-13.00) | +/-5° Cant | IPC-2223 12um Neutral-Axis RA Cu (Strain <=0.324%)")

    # Left subplot: Top Plan X-Y detail at Right Hinge
    ax = axes[0]
    ax.set_title("TOP PLAN DETAIL (X-Y): RIGHT HINGE + ANT1 RF KEEPOUT", fontsize=10, fontweight="bold")
    # Optical pocket
    ax.add_patch(patches.Rectangle((46.0, -10.4), 16.0, 14.5, fc="#FEF3C7", ec="#D97706", lw=1.1, ls="--"))
    ax.text(54.0, -3.0, "A1 Optical\nEngine Pocket\n(Y_back=-10.4)", ha="center", va="center", fontsize=8, color="#92400E")
    # Endpiece lug
    ax.add_patch(patches.Rectangle((64.5, -11.3), 7.0, 12.8, fc="#E2E8F0", ec="#0F172A", lw=1.1))
    # Open Temple
    ax.add_patch(patches.Rectangle((64.5, -36.0), 7.0, 22.6, fc="#CBD5E1", ec="#0F172A", lw=1.1))
    # 90 deg folded temple outline
    ax.add_patch(patches.Rectangle((42.0, -18.9), 23.6, 7.0, fc="#FCA5A5", ec="#DC2626", lw=1.1, ls=":", alpha=0.45))
    ax.text(53.0, -15.4, "90° Folded Temple\n(+1.19mm clear of A1 Opt!)", ha="center", va="center", fontsize=7.5, color="#B91C1C")
    # Coaxial Hinge Pin & Knuckle
    ax.add_patch(Circle((65.60, -13.00), 1.25, fc="#94A3B8", ec="#0F172A", lw=1.2))
    ax.add_patch(Circle((65.60, -13.00), 0.50, fc="#EF4444", ec="#7F1D1D", lw=1.0))
    dxf.add_circle(65.60, -13.00, 0.50, "HINGE_PIN")
    dxf.add_circle(65.60, -13.00, 1.25, "HINGE_KNUCKLE")
    # Dynamic FPC curve
    fx = [63.8, 67.8, 69.5, 69.8, 69.6, 68.2, 68.2]
    fy = [1.6, 0.8, -3.0, -10.5, -13.0, -16.0, -22.5]
    ax.plot(fx, fy, color="#EA580C", lw=2.5, label="Dynamic FPC (12um RA Cu, R>=1.85mm)")
    # PCB1 + ANT1 RF Keepout
    ax.add_patch(patches.Rectangle((68.55, -35.0), 0.80, 18.0, fc="#22C55E", ec="#14532D", lw=1.0))
    ax.add_patch(patches.Rectangle((69.35, -22.0), 1.30, 5.0, fc="#FEE2E2", ec="#DC2626", lw=1.2, ls="--"))
    ax.text(72.2, -19.5, "ANT1 Keepout\n(No Metal/APG/FPC)", fontsize=7.5, color="#DC2626")
    ax.annotate("Pivot (65.6, -13.0)\n+2.6mm aft of Opt", xy=(65.6, -13.0), xytext=(72.5, -8.0), fontsize=7.5, color="#1D4ED8",
                arrowprops=dict(arrowstyle="->", color="#1D4ED8"))
    ax.legend(loc="lower left", fontsize=8)
    ax.set_xlim(42, 82)
    ax.set_ylim(-37, 8)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")

    # Right subplot: Vertical Section Y-Z of Coaxial Clevis-Knuckle-Pin
    ax = axes[1]
    ax.set_title("VERTICAL SECTION (Y-Z): COAXIAL CLEVIS-KNUCKLE-PIN", fontsize=10, fontweight="bold")
    # Stator top & bottom ears
    ax.add_patch(patches.Rectangle((-13.8, 1.65), 6.0, 1.55, fc="#64748B", ec="#0F172A", lw=1.1, label="Ti-6Al-4V Fixed Stator"))
    ax.add_patch(patches.Rectangle((-13.8, -3.20), 6.0, 1.55, fc="#64748B", ec="#0F172A", lw=1.1))
    ax.add_patch(patches.Rectangle((-9.6, -3.20), 1.8, 6.40, fc="#64748B", ec="#0F172A", lw=1.1))
    # Rotor central knuckle
    ax.add_patch(patches.Rectangle((-16.1, -1.45), 4.85, 2.90, fc="#38BDF8", ec="#0369A1", lw=1.1, label="Ti-6Al-4V Moving Rotor"))
    ax.add_patch(patches.Rectangle((-16.1, -3.10), 1.50, 6.20, fc="#38BDF8", ec="#0369A1", lw=1.1))
    # Coaxial Pin
    ax.add_patch(patches.Rectangle((-13.0, -3.20), 1.00, 6.40, fc="#F87171", ec="#7F1D1D", lw=1.1, label="Dia 1.00mm Hardened Pin"))
    draw_dim(ax, (-13.0, 3.20), (-12.0, 3.20), "Dia 1.00 / Bore 1.05", offset=1.2)
    draw_dim(ax, (-16.1, -3.10), (-16.1, 3.10), "6.20 Tang", offset=-1.5, horizontal=False)
    draw_dim(ax, (-7.8, -3.20), (-7.8, 3.20), "6.40 Pin", offset=1.5, horizontal=False)
    ax.legend(loc="lower right", fontsize=8)
    ax.set_xlim(-20, -4)
    ax.set_ylim(-5.5, 6.0)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("Y (mm)")
    ax.set_ylabel("Z (mm)")

    fig.tight_layout(rect=[0, 0.03, 1, 0.89])
    save_sheet(fig, dxf, "DWG_03_Hidden_Hinge_FPC_Kinematics")


def make_dwg_04():
    dxf = SimpleDXFWriter()
    fig, axes = plt.subplots(1, 2, figsize=(16, 6.0))
    add_title_block(fig, "DWG-04", "Dual Quick-Release 8-Pin Magnetic Pogo & Rear Headband Interface", "Split Plane Y=-105.50mm | MECH-11 Mold-Free 2x4 Pogo | Pin 7 Recessed 0.18mm | D03 Rear Headband Compatible")

    # Left: Longitudinal Section Y-Z at Y=-105mm Split
    ax = axes[0]
    ax.set_title("LONGITUDINAL SECTION (Y-Z): QUICK-RELEASE JUNCTION", fontsize=10, fontweight="bold")
    ax.add_patch(patches.Rectangle((-105.0, -5.0), 15.0, 10.0, fc="#CBD5E1", ec="#0F172A", lw=1.2))
    ax.add_patch(patches.Rectangle((-104.7, -3.2), 5.2, 6.4, fc="#FEF08A", ec="#A16207", lw=1.0, label="8-Pin Mag Socket (RFQ-03)"))
    # Pogo pins showing Pin 7 recess
    for i, pz in enumerate([-1.905, -0.635, 0.635, 1.905]):
        plen = 0.30 if i == 2 else 0.48
        col = "#DC2626" if i == 2 else "#D97706"
        ax.add_patch(patches.Rectangle((-104.7 - plen, pz - 0.18), plen, 0.36, fc=col, ec="#0F172A", lw=0.6))
    # N52 magnets & slide latch & IPX4 seal
    ax.add_patch(patches.Rectangle((-104.6, 2.3), 1.4, 0.9, fc="#6366F1", ec="#312E81", label="N52SH Anti-Reverse Magnets"))
    ax.add_patch(patches.Rectangle((-104.6, -3.2), 1.4, 0.9, fc="#6366F1", ec="#312E81"))
    ax.add_patch(patches.Rectangle((-104.6, -4.45), 4.2, 0.85, fc="#10B981", ec="#065F46", label="Tactile Slide-Latch Pawl"))
    ax.add_patch(patches.Rectangle((-105.05, -3.4), 0.35, 6.8, fc="#F43F5E", ec="#881337", label="IPX4 Silicone Perimeter Seal"))
    # Mini Temple & GRP220535
    ax.add_patch(patches.Rectangle((-150.0, -4.0), 44.9, 8.0, fc="#94A3B8", ec="#0F172A", lw=1.2))
    ax.add_patch(patches.Rectangle((-108.5, -3.0), 3.3, 6.0, fc="#E0E7FF", ec="#3730A3", lw=1.0))
    ax.add_patch(patches.Rectangle((-148.5, -2.8), 38.0, 5.6, fc="#FDE047", ec="#CA8A04", lw=1.0, label="GRP220535 31mAh (38mm w/ PCM)"))
    ax.annotate("Pin 7 DET_INT#\nRecessed 0.18mm", xy=(-105.0, 0.635), xytext=(-101.0, 7.0), fontsize=8, color="#DC2626", fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="#DC2626"))
    draw_dim(ax, (-148.5, -4.0), (-110.5, -4.0), "38.0 Cell w/ PCM (<=39.5)", offset=-3.8)
    ax.legend(loc="lower left", fontsize=7.2)
    ax.set_xlim(-154, -88)
    ax.set_ylim(-12, 11)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("Y (mm)")
    ax.set_ylabel("Z (mm)")

    # Right: 8-Pin Matrix End-Face View (X-Z) + Rear Headband Concept
    ax = axes[1]
    ax.set_title("8-PIN MATRIX FACE (X-Z) & D03 REAR HEADBAND DOCKING", fontsize=10, fontweight="bold")
    ax.add_patch(patches.Rectangle((-2.4, -3.2), 4.8, 6.4, fc="#FEF9C3", ec="#0F172A", lw=1.2))
    dxf.add_rect(-2.4, -3.2, 4.8, 6.4, "QR_FACE")
    labels = ["1:VBAT1", "2:VBAT2", "3:GND1", "4:GND2", "5:SDA", "6:SCL", "7:DET*", "8:VBUS5V"]
    idx = 0
    for dx in (-0.635, 0.635):
        for dz in (-1.905, -0.635, 0.635, 1.905):
            col = "#EF4444" if idx == 6 else "#F59E0B"
            ax.add_patch(Circle((dx, dz), 0.35, fc=col, ec="#0F172A", lw=0.9))
            dxf.add_circle(dx, dz, 0.35, "POGO")
            ha = "right" if dx < 0 else "left"
            ax.text(dx + (-0.55 if dx < 0 else 0.55), dz, labels[idx], ha=ha, va="center", fontsize=7.5, fontweight="bold")
            idx += 1
    ax.add_patch(Circle((0, 2.75), 0.45, fc="#6366F1", ec="#1E1B4B"))
    ax.add_patch(Circle((0, -2.75), 0.45, fc="#6366F1", ec="#1E1B4B"))
    ax.text(0, 3.65, "N52 Magnet (N-key)", ha="center", fontsize=7.5, color="#312E81")
    ax.text(0, -3.95, "N52 Magnet (S-key)", ha="center", fontsize=7.5, color="#312E81")
    ax.text(0, -5.2, "*Pin 7 DET_INT#: 0.18mm recessed Last-Make / First-Break\nRear Headband 600mAh (D03) docks directly onto this identical 8-pin interface\n(Accessory mass tracked separately, excluded from <=50g glasses body)",
            ha="center", va="top", fontsize=7.8, bbox=dict(boxstyle="round", fc="#F1F5F9", ec="#94A3B8"))
    ax.set_xlim(-5.8, 5.8)
    ax.set_ylim(-7.5, 4.8)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("Local X (mm, 1.27mm Pitch)")
    ax.set_ylabel("Local Z (mm, 1.27mm Pitch)")

    fig.tight_layout(rect=[0, 0.03, 1, 0.89])
    save_sheet(fig, dxf, "DWG_04_QuickRelease_8Pin_RearHeadband")


def make_dwg_05():
    dxf = SimpleDXFWriter()
    fig, axes = plt.subplots(1, 2, figsize=(16, 6.0))
    add_title_block(fig, "DWG-05", "Adjustable A1 Optical Reservation, Brow Camera & Symmetric Acoustics", "D07 Zero-Board-Respin | Optical Tech/FOV/Mass TBD (NOT FROZEN) | Symmetric Near-Ear Acoustics")

    # Left: Front Brow Horizontal Cut (X-Y) showing Optical Pockets + DF40C-20DP + Center Camera FOV
    ax = axes[0]
    ax.set_title("BROW HORIZONTAL SECTION (X-Y): CAMERA FOV & A1 OPTICAL BAYS", fontsize=10, fontweight="bold")
    ax.add_patch(patches.Rectangle((-72, -1.5), 144, 5.7, fc="#E2E8F0", ec="#0F172A", lw=1.2))
    ax.add_patch(patches.Rectangle((-64, 1.5), 128, 0.35, fc="#F97316", ec="#9A3412", lw=0.8, label="Brow FPC (2L 0.18mm)"))
    # Camera + 75-deg FOV cone
    ax.add_patch(patches.Rectangle((-3.25, 0.2), 6.5, 4.0, fc="#1E293B", ec="#0F172A", label="OV5640 Cam + Privacy LED"))
    ax.plot([0, -25], [4.2, 36.0], "g--", lw=1.0)
    ax.plot([0, 25], [4.2, 36.0], "g--", lw=1.0)
    ax.text(0, 22, "Unobstructed\n75° Camera FOV", ha="center", fontsize=8, color="#15803D", fontweight="bold")
    # 2x DF40C-20DP & Adjustable A1 Optical Engine Pockets
    for sgn in (-1, 1):
        ox = 46.0 if sgn > 0 else -62.0
        ax.add_patch(patches.Rectangle((ox, -11.0), 16.0, 14.5, fc="#FEF3C7", ec="#D97706", lw=1.2, ls="--"))
        ax.add_patch(patches.Rectangle((ox - 1.5, -12.0), 19.0, 16.5, fc="none", ec="#F59E0B", lw=0.7, ls=":"))
        dxf.add_rect(ox, -11.0, 16.0, 14.5, "A1_OPT_TBD")
        dx_c = 41.5 if sgn > 0 else -41.5
        ax.add_patch(patches.Rectangle((dx_c - 3.2, -0.5), 6.4, 1.5, fc="#3B82F6", ec="#1E3A8A"))
    ax.text(54.0, -5.0, "A1 Opt Bay\n16x14.5x7.2\n(±2mm Adj\nTBD!)", ha="center", va="center", fontsize=7.2, color="#92400E", fontweight="bold")
    ax.text(-54.0, -5.0, "A1 Opt Bay\n16x14.5x7.2\n(±2mm Adj\nTBD!)", ha="center", va="center", fontsize=7.2, color="#92400E", fontweight="bold")
    ax.text(41.5, 7.5, "DF40C-20DP", ha="center", fontsize=7.5, color="#1E3A8A")
    ax.text(-41.5, 7.5, "DF40C-20DP", ha="center", fontsize=7.5, color="#1E3A8A")
    ax.set_xlim(-78, 78)
    ax.set_ylim(-20, 38)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")

    # Right: Acoustic & I/O Symmetry Audit Map (Left vs Right Temples along Y)
    ax = axes[1]
    ax.set_title("SYMMETRY AUDIT: SPEAKERS, NEAR-EAR MICS & USB-C", fontsize=10, fontweight="bold")
    # Right bar (top) & Left bar (bottom)
    ax.add_patch(patches.Rectangle((-105, 5), 92.5, 10, fc="#CBD5E1", ec="#0F172A"))
    ax.add_patch(patches.Rectangle((-105, -15), 92.5, 10, fc="#CBD5E1", ec="#0F172A"))
    ax.text(-108, 10, "RIGHT\nTemple", ha="right", va="center", fontsize=8.5, fontweight="bold")
    ax.text(-108, -10, "LEFT\nTemple", ha="right", va="center", fontsize=8.5, fontweight="bold")
    # Symmetric Speakers at Y=-61.0..-49.0
    ax.add_patch(patches.Rectangle((-61.0, 6), 12.0, 8, fc="#60A5FA", ec="#1D4ED8", lw=1.2))
    ax.add_patch(patches.Rectangle((-61.0, -14), 12.0, 8, fc="#60A5FA", ec="#1D4ED8", lw=1.2))
    ax.axvline(-55.0, color="#1D4ED8", ls="--", lw=0.9)
    ax.text(-55.0, 18.0, "SPK L/R SYMMETRIC\nY=-55.0mm (ECO-ME-01A Optimal Bay)", ha="center", fontsize=7.8, color="#1D4ED8", fontweight="bold")
    # Microphones: MK1 port Y=-52.15, MK2 CLOSED in 284696a2 at x_pcb2=24.50 (port Y=-40.75 -> 11.4mm offset!)
    ax.plot(-52.15, 10, "go", ms=8, label="MK1 Port (H_MK1: Y=-52.15, 0 gasket viols)")
    ax.plot(-23.2, -10, "rs", ms=7, alpha=0.45, label="MK2 Legacy R6-R2 (Y=-23.2, 29.7mm offset)")
    ax.plot(-40.75, -10, "g^", ms=9, label="MK2 284696a2 CLOSED (H_MK2: Y=-40.75, 11.4mm offset!)")
    ax.annotate("", xy=(-40.75, -10), xytext=(-23.2, -10), arrowprops=dict(arrowstyle="->", color="#15803D", lw=1.4))
    # USB-C on Right
    ax.add_patch(patches.Rectangle((-95.10, 4.0), 9.5, 3.0, fc="#F59E0B", ec="#92400E", lw=1.2))
    ax.text(-90.35, 1.5, "GCT USB4505 (3.16mm)\n9.5x3.6 Aperture Y=-90.35", ha="center", va="top", fontsize=7.0, color="#92400E", fontweight="bold")
    ax.legend(loc="lower left", fontsize=7.5)
    ax.set_xlim(-118, -5)
    ax.set_ylim(-25, 25)
    ax.grid(True, alpha=0.25)
    ax.set_xlabel("Y World Coordinate (mm, Hinge=-13.0 -> QR=-105.5)")

    fig.tight_layout(rect=[0, 0.03, 1, 0.89])
    save_sheet(fig, dxf, "DWG_05_Optical_Reservation_Camera_Acoustics")


def make_dwg_06():
    dxf = SimpleDXFWriter()
    audit_path = REP_DIR / "ME02_IC01_R1D_MASTER_3d4ce327_AUDIT.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else {}
    d09 = audit.get("m02_d09_w01_actual_cad_reduction", {})
    w0_d = d09.get("W0_SLA_zero_tooling_delta_breakdown_g", {}).get("TOTAL_NET_REDUCTION_g", -2.18)
    w1_d = d09.get("W1_TR90_evt_molded_delta_breakdown_g", {}).get("TOTAL_NET_REDUCTION_g", -3.33)
    vol_b = d09.get("front_frame_vol_baseline_mm3", 9410.0)
    vol_l = d09.get("front_frame_vol_d09w01_mm3", 7800.0)

    fig, axes = plt.subplots(1, 2, figsize=(16.5, 6.2))
    add_title_block(
        fig, "DWG-06", "D09-W01 Ribbed Hollow Front Frame Lightweighting & Section Stiffness",
        f"Front Frame Vol: {vol_b:.1f} -> {vol_l:.1f} mm3 | W0-SLA Delta={w0_d:.2f}g | W1-TR90 Delta={w1_d:.2f}g | Identical Exterior Silhouette",
    )

    # Left: Rear Elevation (X-Z) showing 4x ribbed pockets/side + optical roof pockets + twin bridge pockets
    ax = axes[0]
    ax.set_title("REAR ELEVATION (X-Z, BROW COVER REMOVED): D09-W01 RIBBED POCKETS", fontsize=10, fontweight="bold")
    ax.add_patch(patches.Rectangle((-72, -3.8), 144, 9.8, fc="#E2E8F0", ec="#0F172A", lw=1.2))
    ax.add_patch(patches.Rectangle((-10, -6.5), 20, 10.0, fc="#E2E8F0", ec="#0F172A", lw=1.0))
    dxf.add_rect(-72, -3.8, 144, 9.8, "BROW")
    # FPC channel
    ax.add_patch(patches.Rectangle((-66, -2.2), 132, 4.4, fc="#FEF3C7", ec="#D97706", lw=0.8, alpha=0.65, label="Brow FPC Channel (Z=-2.2..+2.2)"))
    # 4x ribbed brow pockets per side
    for sgn in (1.0, -1.0):
        for i, (x0, x1) in enumerate(((6.2, 13.8), (15.6, 23.6), (25.4, 33.4), (35.2, 43.2))):
            px = x0 if sgn > 0 else -x1
            lbl = "Upper Brow Ribbed Pockets (1.8mm ribs, >=1.15mm wall)" if (sgn > 0 and i == 0) else None
            ax.add_patch(patches.Rectangle((px, 2.20), x1 - x0, 2.65, fc="#FCA5A5", ec="#B91C1C", lw=1.0, label=lbl))
            dxf.add_rect(px, 2.20, x1 - x0, 2.65, "D09_POCKET")
        px_opt = 46.5 if sgn > 0 else -61.8
        ax.add_patch(patches.Rectangle((px_opt, 3.80), 15.3, 1.05, fc="#93C5FD", ec="#1D4ED8", lw=1.0, label="Opt-Bay Roof Relief (1.15mm top wall)" if sgn > 0 else None))
        dxf.add_rect(px_opt, 3.80, 15.3, 1.05, "D09_OPT_ROOF")
        px_br = 1.8 if sgn > 0 else -7.6
        ax.add_patch(patches.Rectangle((px_br, -5.30), 5.8, 2.80, fc="#86EFAC", ec="#15803D", lw=1.0, label="Twin Bridge Pockets (3.6mm Central Spine)" if sgn > 0 else None))
        dxf.add_rect(px_br, -5.30, 5.8, 2.80, "D09_BRIDGE")
    ax.add_patch(patches.Rectangle((-3.4, 0.2), 6.8, 3.9, fc="#1E293B", ec="#0F172A", label="OV5640 Cam Pocket (Protected)"))
    draw_dim(ax, (6.2, 4.85), (13.8, 4.85), "7.6", offset=3.0)
    draw_dim(ax, (13.8, 4.85), (15.6, 4.85), "1.8 Rib", offset=6.2, color="#B91C1C")
    draw_dim(ax, (-1.8, -5.3), (1.8, -5.3), "3.6 Spine", offset=-3.8, color="#15803D")
    ax.set_xlim(-78, 78)
    ax.set_ylim(-18, 16)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.34), ncol=2, fontsize=7.0)
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Z (mm)")

    # Right: Cross-Section A-A at X=20.0mm (Y-Z) showing Brow Wall Thickness, 0.65mm Cover & Lower Rim Relief
    ax = axes[1]
    ax.set_title("SECTION A-A (X=20mm & X=34mm RIM): WALLS & 0.65mm BROW COVER", fontsize=10, fontweight="bold")
    # Baseline outline (dashed)
    ax.add_patch(patches.Rectangle((-1.5, -3.8), 6.3, 9.8, fc="none", ec="#94A3B8", lw=1.0, ls="--", label="Pre-D09-W01 Solid Envelope"))
    # Lightweight Brow solid cross-section
    ax.add_patch(patches.Rectangle((3.65, -3.8), 1.15, 9.8, fc="#CBD5E1", ec="#0F172A", lw=1.1, label="D09-W01 Ribbed Brow Shell (>=1.15mm)"))
    ax.add_patch(patches.Rectangle((-1.5, 4.85), 6.3, 1.15, fc="#CBD5E1", ec="#0F172A", lw=1.1))
    ax.add_patch(patches.Rectangle((-1.5, -3.8), 5.15, 1.60, fc="#CBD5E1", ec="#0F172A", lw=1.1))
    # Pocket highlight
    ax.add_patch(patches.Rectangle((-0.55, 2.20), 4.20, 2.65, fc="#FEE2E2", ec="#DC2626", lw=1.0, ls=":", label="D09-W01 Upper Hollow Pocket"))
    # Brow Cover (0.65mm vs 0.90mm)
    ax.add_patch(patches.Rectangle((-1.50, -2.65), 0.65, 7.30, fc="#60A5FA", ec="#1D4ED8", lw=1.1, label="0.65mm Snap Brow Cover (-0.17g SLA / -0.22g TR90)"))
    # Brow FPC
    ax.add_patch(patches.Rectangle((1.75, -1.90), 0.20, 3.80, fc="#F97316", ec="#9A3412", lw=1.0, label="Brow FPC (Protected)"))
    draw_dim(ax, (3.65, 6.0), (4.80, 6.0), "1.15 Front", offset=1.2)
    draw_dim(ax, (4.80, 4.85), (4.80, 6.00), "1.15 Top", offset=1.0, horizontal=False)
    draw_dim(ax, (-1.50, -2.65), (-0.85, -2.65), "0.65 Cov", offset=-1.8, color="#1D4ED8")
    ax.set_xlim(-4.5, 8.8)
    ax.set_ylim(-7.5, 9.5)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.36), ncol=1, fontsize=7.0)
    ax.set_xlabel("Y (mm, +Front)")
    ax.set_ylabel("Z (mm, +Up)")

    fig.tight_layout(rect=[0, 0.03, 1, 0.89])
    save_sheet(fig, dxf, "DWG_06_D09W01_Ribbed_Lightweight_Front_Frame")


def main():
    make_dwg_01()
    make_dwg_02()
    make_dwg_03()
    make_dwg_04()
    make_dwg_05()
    make_dwg_06()
    print("DRAWINGS_GENERATED:", len(list(DWG_DIR.glob("*"))), "files in", DWG_DIR)


if __name__ == "__main__":
    main()
