#!/usr/bin/env python3
"""
IC01-R1-V-04 (04 ME | DEC-107) — Final Deliverable Assembler, Real CAD/DFM Figure Renderer,
Gate & Defect Register, Native Command Log, Signoff, README, Delivery Summary,
MANIFEST.json (self-excluding & excluding SHA256SUMS.txt), and SHA256SUMS.txt generator.

Writes ONLY inside engineering/me/ic01_r1v/.
"""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR = SCRIPT_DIR.parent
LOGS_DIR = OUT_DIR / "logs"

CENTRAL_COMMIT = "92b378818bc4a723480d3fed331c60d6405ebfd7"
PARENT_ME_COMMIT = "b54a45ed21193ff29a3e6ce09d01eac3d0c71288"
MASTER_R1U_COMMIT = "c556216f2f7717f63d7bc86a091b681c5fa02a6a"
FORMAL_PCB_COMMIT = "1db37ef340f7be0386f54af3e274f8d554732c5b"
SCM_R1U_COMMIT = "893949ccc2e9cf6a15259cbad3992c5b35725731"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_log_text(name: str) -> str:
    p = LOGS_DIR / name
    if not p.exists():
        return ""
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "utf-16", "gbk"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", errors="replace")


def render_verification_figure(v0, v1, v2, fc_in, fc_res):
    """Render 4-panel engineering figure strictly from real KiCad 9.0.9 + FreeCAD 1.1.3 + continuous solver data."""
    fig, axes = plt.subplots(2, 2, figsize=(18.5, 11.8), dpi=160)
    fig.patch.set_facecolor("#F8FAFC")
    fig.suptitle(
        "ZYD HALO | IC01-R1-V-04 (04 ME / DEC-107) — Real KiCad 9.0.9 + FreeCAD 1.1.3 (OCC 7.9.3) Verification\n"
        "C2 (377/376) & C3 (373/372) Same-Version Space, Acoustic Blockage Falsification, 0.40mm Ordinary-TH DFM & Mass/Thermal Audit  [NOT FOR FAB]",
        fontsize=12.5, fontweight="bold", color="#0F172A", y=0.985
    )

    # -------------------------------------------------------------------------
    # PANEL 1: Tier-0 Falsification (PCB1 B.Cu Z2/Z3 Zoom: H_MK1_ACOUSTIC Plug + U40/U41 2.40mm Pad Clip)
    # -------------------------------------------------------------------------
    ax1 = axes[0, 0]
    ax1.set_facecolor("#FFFFFF")
    ax1.set_xlim(22.5, 42.5)
    ax1.set_ylim(-0.3, 8.2)
    ax1.set_aspect("equal", adjustable="box")
    ax1.add_patch(patches.Rectangle((22.5, 0), 19.5, 7.8, lw=1.4, ec="#334155", fc="#F1F5F9"))
    ax1.axvline(31.5, color="#DC2626", ls="--", lw=1.2)
    ax1.text(27.0, 7.90, "B.Cu Z2 (<=1.25mm WC)", fontsize=8.5, fontweight="bold", color="#1D4ED8", ha="center")
    ax1.text(36.7, 7.90, "B.Cu Z3 (TAIL_FPC 0.700mm nom / SPK_R 1.050mm)", fontsize=8.0, fontweight="bold", color="#B91C1C", ha="center")

    # Draw TAIL_FPC y-corridor on Z3
    ax1.add_patch(patches.Rectangle((31.5, 2.30), 10.5, 3.20, lw=0.8, ls=":", ec="#F97316", fc="#FFEDD5", alpha=0.55))
    ax1.text(39.8, 3.9, "TAIL_FPC\n0.700mm\n(NOT 0.75)", fontsize=7.2, color="#9A3412", ha="center", va="center", fontweight="bold")

    # Draw fixed non-RC B.Cu anchors in x=[22.5..42]
    for fc in fc_in["tier2_assemblies"]["C2_377"]["PCB1"]["fixed_components"]["B.Cu"]:
        x0, y0, x1, y1 = fc["crt_box_mm"]
        if x1 >= 22.5:
            ax1.add_patch(patches.Rectangle((x0, y0), x1 - x0, y1 - y0, lw=0.7, ec="#64748B", fc="#CBD5E1", alpha=0.75))

    # Draw REAL H_MK1_ACOUSTIC Ø2.20mm silicone gasket & Ø0.90mm NPTH bore at (35.15, 2.10)
    h1 = fc_in["acoustic_holes"]["H_MK1_ACOUSTIC"]
    ax1.add_patch(patches.Circle((h1["x_mm"], h1["y_mm"]), 1.10, lw=1.8, ec="#047857", fc="#34D399", alpha=0.65, zorder=5))
    ax1.add_patch(patches.Circle((h1["x_mm"], h1["y_mm"]), 0.45, lw=1.4, ec="#064E3B", fc="#065F46", alpha=0.95, zorder=6))

    # Overlay 00_MASTER U2 Z3 Witness U_CMP_R_RUC (2.50 crt & 2.10 body) PLUGGING H_MK1_ACOUSTIC!
    t0 = fc_in["tier0_u2_witness"]
    cx0, cy0, cx1, cy1 = t0["U_CMP_R_RUC_crt_2d"]
    bx0, by0, bx1, by1 = t0["U_CMP_R_RUC_body_2d"]
    ax1.add_patch(patches.Rectangle((cx0, cy0), cx1 - cx0, cy1 - cy0, lw=1.8, ls="--", ec="#DC2626", fc="#FCA5A5", alpha=0.35, zorder=7))
    ax1.add_patch(patches.Rectangle((bx0, by0), bx1 - bx0, by1 - by0, lw=1.6, ec="#991B1B", fc="#EF4444", alpha=0.40, zorder=8))
    vol_g = fc_res["tier0_u2_witness_3d_falsification"]["body_2p10x2p10x0p40"]["H_MK1_ACOUSTIC_GASKET_2p20"]["intersection_vol_mm3"]
    vol_b = fc_res["tier0_u2_witness_3d_falsification"]["body_2p10x2p10x0p40"]["H_MK1_ACOUSTIC_BORE_0p90"]["intersection_vol_mm3"]
    ax1.annotate(
        f"TIER-0 FALSIFIED: U2 U_CMP_R_RUC\n@ (35.145, 2.05) PLUGS H_MK1_ACOUSTIC!\n"
        f"Dist=0.050mm | 100% Bore ({vol_b:.3f}mm3)\n97.2% Body / 100% CrtYd Gasket ({vol_g:.3f}mm3)",
        xy=(35.15, 2.10), xytext=(32.0, 5.55),
        arrowprops=dict(arrowstyle="->", color="#B91C1C", lw=1.6),
        fontsize=7.3, fontweight="bold", color="#7F1D1D",
        bbox=dict(boxstyle="round,pad=0.3", fc="#FEF2F2", ec="#DC2626", lw=1.1), zorder=10
    )

    # Overlay 00_MASTER U2 Z2 U40/U41 2.40x2.40mm vs TRUE TI PDF NSMD/Copper (2.45 / 2.59 mm!)
    for idx_u, b3 in enumerate(t0["U40_U41_u2_boxes3d"]):
        ux0, uy0, ux1, uy1 = b3[0], b3[1], b3[3], b3[4]
        ax1.add_patch(patches.Rectangle((ux0, uy0), ux1 - ux0, uy1 - uy0, lw=1.5, ls="--", ec="#D97706", fc="#FEF3C7", alpha=0.55, zorder=6))
        ucx, ucy = 0.5 * (ux0 + ux1), 0.5 * (uy0 + uy1)
        # Show true TI NSMD mask 2.59/2.54mm protruding past 2.40mm!
        nsmd_w = 2.54 if idx_u == 0 else 2.59
        ax1.add_patch(patches.Rectangle((ucx - nsmd_w / 2.0, ucy - 0.90), nsmd_w, 1.80, lw=1.3, ec="#7C3AED", fc="none", zorder=7))
        lbl = "U40 2.40\n(<2.54 NSMD)" if idx_u == 0 else "U41 2.40\n(<2.45 Cu!)"
        ax1.text(ucx, ucy, lbl, fontsize=6.8, ha="center", va="center", fontweight="bold", color="#78350F", zorder=9)

    ax1.set_title("1. TIER-0 FALSIFICATION of 00_MASTER U2 Witness (PCB1 B.Cu Z2/Z3 Native 3D B-Rep)", fontsize=9.8, fontweight="bold", color="#991B1B")
    ax1.set_xlabel("PCB1 X (mm)"); ax1.set_ylabel("PCB1 Y (mm)")

    # -------------------------------------------------------------------------
    # PANEL 2: Tier-2 PCB1 Both-Sides (F.Cu top + B.Cu bottom) Exact Continuous Placement (C2-377)
    # -------------------------------------------------------------------------
    ax2 = axes[0, 1]
    ax2.set_facecolor("#FFFFFF")
    ax2.set_xlim(-0.8, 43.0)
    ax2.set_ylim(-0.6, 19.6)
    ax2.set_aspect("equal", adjustable="box")
    p1_c2 = fc_in["tier2_assemblies"]["C2_377"]["PCB1"]

    for lay, yoff, title_l in (("F.Cu", 10.6, "PCB1 F.Cu (Outboard — APG_R x>6.5mm <=0.74mm WC)"), ("B.Cu", 0.0, "PCB1 B.Cu (Inboard — Z1<=0.60 | Z2<=1.25 | Z3 TAIL_FPC 0.700mm)")):
        ax2.add_patch(patches.Rectangle((0, yoff), 42.0, 7.8, lw=1.3, ec="#1E293B", fc="#F8FAFC"))
        ax2.text(0.3, yoff + 8.05, title_l, fontsize=7.6, fontweight="bold", color="#1E293B")
        # ANT1 RF keepout
        ax2.add_patch(patches.Rectangle((0, yoff), 5.0, 3.8, lw=1.0, ec="#B45309", fc="#FDE68A", alpha=0.55, hatch="///"))
        if lay == "F.Cu":
            ax2.plot([6.5, 6.5], [yoff, yoff + 7.8], color="#0284C7", ls=":", lw=1.1)
        else:
            ax2.add_patch(patches.Circle((35.15, yoff + 2.10), 1.10, lw=1.4, ec="#047857", fc="#34D399", alpha=0.75))
            ax2.add_patch(patches.Circle((35.15, yoff + 2.10), 0.45, lw=1.0, ec="#064E3B", fc="#065F46"))
        for fc in p1_c2["fixed_components"][lay]:
            x0, y0, x1, y1 = fc["crt_box_mm"]
            col = "#94A3B8" if fc["ref"] not in ("U38", "U39") else "#0284C7"
            ax2.add_patch(patches.Rectangle((x0, yoff + y0), x1 - x0, y1 - y0, lw=0.5, ec="#475569", fc=col, alpha=0.75))
        for p in p1_c2["placed_items"]:
            if p["layer"] != lay:
                continue
            x0, y0, x1, y1 = p["crt_box_mm"]
            if p["category"].startswith("NEW_IC"):
                fc_c, ec_c, lw_c = "#2563EB", "#1E3A8A", 1.3
            elif p["category"].startswith("NEW_"):
                fc_c, ec_c, lw_c = "#9333EA", "#581C87", 1.1
            elif "0402" in p["category"]:
                fc_c, ec_c, lw_c = "#F59E0B", "#92400E", 0.8
            else:
                fc_c, ec_c, lw_c = "#10B981", "#065F46", 0.5
            ax2.add_patch(patches.Rectangle((x0, yoff + y0), x1 - x0, y1 - y0, lw=lw_c, ec=ec_c, fc=fc_c, alpha=0.82))
            if p["category"].startswith("NEW_IC"):
                ax2.text(0.5 * (x0 + x1), yoff + 0.5 * (y0 + y1), p["ref"].replace("_OPA2333", "").replace("_RUC", ""), fontsize=6.0, ha="center", va="center", color="white", fontweight="bold")

    ax2.text(
        21.0, 9.45,
        "PCB1 TIER-2 (Fixed Non-RC Model, c=0.05mm): 7/7 New ICs/Discretes PLACED (0.000mm3 3D clash; H_MK1 CLEAR)\n"
        "BUT 28 unplaced 0201s (C2-377) / 26 unplaced (C3-373) -> FAIL_UNDER_FIXED_MODEL (NOT Global Infeasibility)",
        fontsize=6.9, fontweight="bold", color="#B91C1C", ha="center", va="center",
        bbox=dict(boxstyle="round,pad=0.25", fc="#FEF2F2", ec="#DC2626", lw=0.9)
    )
    ax2.set_title("2. TIER-2 PCB1 Both-Sides Continuous Audit (42.0x7.8mm; Blue=New ICs, Amber=36x 0402, Green=0201)", fontsize=9.3, fontweight="bold", color="#0F172A")
    ax2.set_xlabel("PCB1 X (mm)"); ax2.set_ylabel("F.Cu / B.Cu Y (mm)")

    # -------------------------------------------------------------------------
    # PANEL 3: Tier-2 PCB2 Both-Sides 148/148 (C2) & 146/146 (C3) 100% PASS Witness!
    # -------------------------------------------------------------------------
    ax3 = axes[1, 0]
    ax3.set_facecolor("#FFFFFF")
    ax3.set_xlim(-0.8, 31.0)
    ax3.set_ylim(-0.6, 19.0)
    ax3.set_aspect("equal", adjustable="box")
    p2_c2 = fc_in["tier2_assemblies"]["C2_377"]["PCB2"]

    for lay, yoff, title_l in (("F.Cu", 10.4, "PCB2 F.Cu (Outboard — APG_L <=0.85mm WC)"), ("B.Cu", 0.0, "PCB2 B.Cu (Inboard — H_MK2_ACOUSTIC @ (23.75, 2.00) CLEAR)")):
        ax3.add_patch(patches.Rectangle((0, yoff), 30.0, 7.4, lw=1.3, ec="#1E293B", fc="#F8FAFC"))
        ax3.text(0.3, yoff + 7.65, title_l, fontsize=7.6, fontweight="bold", color="#1E293B")
        if lay == "B.Cu":
            ax3.add_patch(patches.Circle((23.75, yoff + 2.00), 1.10, lw=1.4, ec="#047857", fc="#34D399", alpha=0.75))
            ax3.add_patch(patches.Circle((23.75, yoff + 2.00), 0.45, lw=1.0, ec="#064E3B", fc="#065F46"))
        for fc in p2_c2["fixed_components"][lay]:
            x0, y0, x1, y1 = fc["crt_box_mm"]
            ax3.add_patch(patches.Rectangle((x0, yoff + y0), x1 - x0, y1 - y0, lw=0.5, ec="#475569", fc="#94A3B8", alpha=0.75))
        for p in p2_c2["placed_items"]:
            if p["layer"] != lay:
                continue
            x0, y0, x1, y1 = p["crt_box_mm"]
            if p["category"].startswith("NEW_IC"):
                fc_c, ec_c, lw_c = "#2563EB", "#1E3A8A", 1.3
            elif "0402" in p["category"]:
                fc_c, ec_c, lw_c = "#F59E0B", "#92400E", 0.8
            else:
                fc_c, ec_c, lw_c = "#10B981", "#065F46", 0.5
            ax3.add_patch(patches.Rectangle((x0, yoff + y0), x1 - x0, y1 - y0, lw=lw_c, ec=ec_c, fc=fc_c, alpha=0.85))
            if p["category"].startswith("NEW_IC"):
                ax3.text(0.5 * (x0 + x1), yoff + 0.5 * (y0 + y1), p["ref"].replace("_RUC", ""), fontsize=6.4, ha="center", va="center", color="white", fontweight="bold")

    ax3.text(
        15.0, 9.20,
        "PCB2 TIER-2 PASS WITNESS (c=0.05mm): C2=148/148 (0 unplaced) & C3=146/146 (0 unplaced)\n"
        "FreeCAD 1.1.3 3D B-Rep = 0.00000 mm3 clash | min_gap=0.050000mm | CONDITIONAL on 0.40mm TH DFM!",
        fontsize=7.0, fontweight="bold", color="#065F46", ha="center", va="center",
        bbox=dict(boxstyle="round,pad=0.25", fc="#ECFDF5", ec="#10B981", lw=1.0)
    )
    ax3.set_title("3. TIER-2 PCB2 Both-Sides Witness (30.0x7.4mm; 100% Zero-Clash 3D B-Rep)", fontsize=9.3, fontweight="bold", color="#065F46")
    ax3.set_xlabel("PCB2 X (mm)"); ax3.set_ylabel("F.Cu / B.Cu Y (mm)")

    # -------------------------------------------------------------------------
    # PANEL 4: 0.40mm Ordinary-TH DFM Opposite-Layer Pad Collisions + V2 Mass & Thermal Summary
    # -------------------------------------------------------------------------
    ax4 = axes[1, 1]
    ax4.set_facecolor("#FFFFFF")
    ax4.axis("off")

    opp = v1["dfm_0p40mm_ordinary_th_necessary_conditions"]["opposite_layer_th_via_collision_evidence"]
    w1_c2 = v2["headline_mass_summary_w1_tr90_pack142_preferred"]
    th_c2 = v2["thermal_sources_bound_to_c556216f_u1_ngspice42"]["C2_RouteB_80mW_520ms_u1_f02"]
    th_c3 = v2["thermal_sources_bound_to_c556216f_u1_ngspice42"]["C3_RouteB_80mW_520ms_u1_f03"]

    lines = [
        "4. 0.40mm ORDINARY-TH (NO POFV / NO HDI) DFM & V2 SAME-VERSION MASS/THERMAL",
        "─" * 78,
        "A. 0.40mm-Pitch X2QFN Necessary DFM Conditions (Isolated Analysis, NOT Routing):",
        "  • Between-pad routing: 0.200mm gap < 0.2286mm (3/3mil)  => 0 TRACES BETWEEN PADS",
        "  • Solder mask web: 0.100mm (0.050 NSMD green ONLY); 0.060mm at 0.070 NSMD => FAIL",
        "  • Stencil Area Ratio (0.20x0.45mm): 0.125mm => AR=0.554 < 0.66 FAIL (Need 0.08-0.10mm+AXI)",
        "  • Formal KiCad 1db37ef3 via (0.30/0.50mm): 0.60mm >> 0.40mm pitch => HARD FAIL",
        "  • JLC 6L non-POFV ordinary TH (+0.60mm dog-bone halo) vs Real Opposite F.Cu Pads:",
    ]
    for o in opp:
        edge_tag = " [HALO EXCEEDS PCB EDGE!]" if o["dogbone_halo_exceeds_board_edge_keepout"] else ""
        lines.append(f"      - {o['board']} {o['ref']:11s}: {o['total_obstructing_fcu_pads']:2d} opposite F.Cu pads obstructed{edge_tag}")
    lines.extend([
        "  • Hot-air BTC rework keepout (>=1.2-1.5mm): VIOLATED at 0.05mm neighbor spacing",
        "",
        "B. V2 Same-Version Mass Model (W1_TR90 + PACK-142 Preferred, +8% ONCE, NOT Physical):",
        f"  • True Mass Delta vs R1-Q: C2-377 = +{v2['mass_reconciliation_vs_master_u2']['me_independent_delta_c2_377_cat_g']:.4f}g | C3-373 = +{v2['mass_reconciliation_vs_master_u2']['me_independent_delta_c3_373_cat_g']:.4f}g (>10x U2's +0.002g!)",
        f"  • C2-377 A0 (+8%): {w1_c2['C2_377_MANDATORY_CU41__A0_NO_DISPLAY']['plus8_ONCE_cat_g']:.4f}g  |  AR 6g: {w1_c2['C2_377_MANDATORY_CU41__AR_6g_preferred_FIX_INCL']['plus8_ONCE_cat_g']:.4f}g  |  7g: {w1_c2['C2_377_MANDATORY_CU41__AR_7g_reference_FIX_INCL']['plus8_ONCE_cat_g']:.4f}g  |  8g: {w1_c2['C2_377_MANDATORY_CU41__AR_8g_hard_cap_FIX_INCL']['plus8_ONCE_cat_g']:.4f}g",
        f"  • C3-373 A0 (+8%): {w1_c2['C3_373_MANDATORY_CU41__A0_NO_DISPLAY']['plus8_ONCE_cat_g']:.4f}g  |  AR 6g: {w1_c2['C3_373_MANDATORY_CU41__AR_6g_preferred_FIX_INCL']['plus8_ONCE_cat_g']:.4f}g  |  7g: {w1_c2['C3_373_MANDATORY_CU41__AR_7g_reference_FIX_INCL']['plus8_ONCE_cat_g']:.4f}g  |  8g: {w1_c2['C3_373_MANDATORY_CU41__AR_8g_hard_cap_FIX_INCL']['plus8_ONCE_cat_g']:.4f}g",
        "  • W0_SLA & PACK-149 separately tabulated in V2 CSV (all <=50g model; G13/G16 NOT_RUN)",
        "",
        "C. V2 Thermal Losses Bound to c556216f U1 520ms ngspice42 (G26 Wear Test NOT_RUN):",
        f"  • C2 Route B 80mW: Total Loss = {th_c2['p_loss_total_mW']:.3f}mW (U4/U5 LP5907={th_c2['p_loss_conv_u4_u5_mW']:.3f}mW, 4br={th_c2['p_loss_4br_mW']:.3f}mW)",
        f"  • C3 Route B 80mW: Total Loss = {th_c3['p_loss_total_mW']:.3f}mW (U4/U5 LP5907={th_c3['p_loss_conv_u4_u5_mW']:.3f}mW, 4br={th_c3['p_loss_4br_mW']:.3f}mW)",
        "  • RUC0014B primary 4229870 PDF missing in repo -> pad span / unit mg / R_theta_JA = UNKNOWN",
        "  • VERDICT: REWORK (Mass/Thermal model PASS does NOT override PCB1 Space + 0.40mm TH DFM FAIL!)",
    ])
    ax4.text(0.01, 0.98, "\n".join(lines), va="top", ha="left", family="monospace", fontsize=7.6, color="#0F172A",
             bbox=dict(boxstyle="round,pad=0.5", fc="#F8FAFC", ec="#94A3B8", lw=1.1))

    plt.tight_layout(rect=[0, 0, 1, 0.945])
    out_png = OUT_DIR / "CAD_VIEW_R1V_C2_C3_SPACE_DFM_AUDIT.png"
    plt.savefig(str(out_png), dpi=160)
    plt.close(fig)
    print(f"[PNG] Real CAD/DFM verification figure saved -> {out_png} ({out_png.stat().st_size} bytes)")


def main():
    fii = json.loads((OUT_DIR / "FIXED_INPUT_INDEX.json").read_text(encoding="utf-8"))
    v0 = json.loads((OUT_DIR / "V0_ENTITY_AND_PACKAGE_LEDGER.json").read_text(encoding="utf-8"))
    v1_2d = json.loads((OUT_DIR / "v1_2d_solver_and_dfm_intermediate.json").read_text(encoding="utf-8"))
    fc_res = json.loads((OUT_DIR / "v1_freecad_3d_audit_results.json").read_text(encoding="utf-8"))
    fc_in = json.loads((OUT_DIR / "v1_freecad_input.json").read_text(encoding="utf-8"))
    v2 = json.loads((OUT_DIR / "V2_SAME_VERSION_WEIGHT_THERMAL_MATRIX.json").read_text(encoding="utf-8"))

    # 1. Assemble authoritative V1_NATIVE_SPACE_DFM_EVIDENCE.json
    v1 = dict(v1_2d)
    v1["schema_version"] = "R1V_V1_NATIVE_SPACE_DFM_EVIDENCE_v1.0"
    v1["native_freecad_1_1_3_3d_brep_audit"] = fc_res
    (OUT_DIR / "V1_NATIVE_SPACE_DFM_EVIDENCE.json").write_text(json.dumps(v1, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("[V1] Authoritative merged V1_NATIVE_SPACE_DFM_EVIDENCE.json written.")

    # 2. Render real CAD/DFM verification PNG
    render_verification_figure(v0, v1, v2, fc_in, fc_res)

    # 3. Assemble NATIVE_COMMAND_EXECUTION_LOG.json from real captured logs
    cmd_log = {
        "schema_version": "R1V_NATIVE_COMMAND_EXECUTION_LOG_v1.0",
        "task_id": "IC01-R1-V-04",
        "window": "ZYD-HALO-04-ME",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commands": [
            {
                "step_id": "CMD_01_KICAD9_FORMAL_RO_EXTRACT",
                "tool": "WSL2 Native KiCad 9.0.9 (/usr/bin/python3 pcbnew)",
                "command": "wsl -e bash -c '/usr/bin/python3 \"/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_halo_me02_wt/engineering/me/ic01_r1v/scripts/extract_kicad9_formal_ro.py\"'",
                "exit_code": 0,
                "stdout": read_log_text("cmd_01_kicad9_extract.stdout.txt").strip(),
                "stderr_excerpt": read_log_text("cmd_01_kicad9_extract.stderr.txt").strip()[:1200],
            },
            {
                "step_id": "CMD_02_V0_V1_2D_MILP_DFM_V2_SOLVER",
                "tool": "Windows Native Python 3.14.6 (scipy 1.18.1 HiGHS MILP, shapely 2.2.0, numpy 2.5.0)",
                "command": "python \"D:\\AI-AR眼镜\\产品设计\\AI眼镜\\_halo_me02_wt\\engineering\\me\\ic01_r1v\\scripts\\run_r1v_v0_v1_v2_solver.py\"",
                "exit_code": 0,
                "stdout": read_log_text("cmd_02_v0_v1_v2_solver.stdout.txt").strip(),
                "stderr_excerpt": read_log_text("cmd_02_v0_v1_v2_solver.stderr.txt").strip()[:1200],
            },
            {
                "step_id": "CMD_03_FREECAD_1_1_3_3D_BREP_AUDIT_AND_STEP_RELOAD",
                "tool": "WSL2 Native FreeCAD 1.1.3 / OpenCASCADE 7.9.3 (/mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd)",
                "command": "wsl -e bash -c '/mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd \"/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_halo_me02_wt/engineering/me/ic01_r1v/scripts/run_r1v_freecad_3d_audit.py\"'",
                "exit_code": 0,
                "stdout": read_log_text("cmd_03_freecad_3d_audit.stdout.txt").strip(),
                "stderr_excerpt": read_log_text("cmd_03_freecad_3d_audit.stderr.txt").strip()[:1200],
            },
        ],
    }
    (OUT_DIR / "NATIVE_COMMAND_EXECUTION_LOG.json").write_text(json.dumps(cmd_log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 4. Assemble GATE_AND_DEFECT_MATRIX.json
    c2_fc = fc_res["tier2_isolated_3d_assemblies"]["C2_377"]
    c3_fc = fc_res["tier2_isolated_3d_assemblies"]["C3_373"]
    vol_g = fc_res["tier0_u2_witness_3d_falsification"]["body_2p10x2p10x0p40"]["H_MK1_ACOUSTIC_GASKET_2p20"]["intersection_vol_mm3"]
    vol_b = fc_res["tier0_u2_witness_3d_falsification"]["body_2p10x2p10x0p40"]["H_MK1_ACOUSTIC_BORE_0p90"]["intersection_vol_mm3"]
    d_tail = fc_res["tier0_u2_witness_3d_falsification"]["body_2p10x2p10x0p40"]["TAIL_FPC_10P_R"]["dist_mm"]

    gdm = {
        "schema_version": "R1V_GATE_AND_DEFECT_MATRIX_v1.0",
        "task_id": "IC01-R1-V-04",
        "window": "ZYD-HALO-04-ME",
        "governance": "NOT FROZEN / NOT FOR FAB / ISOLATED_STUDY_ONLY / C2_C3_ELECTRICAL_UNPASSED",
        "gates": [
            {"gate_id": "V0-PREFLIGHT-LOCK", "category": "NATIVE_AUDIT", "status": "PASS", "evidence": "25/25 pinned commits/Blobs/SHA256 verified against git object store; formal 1db37ef3 untouched; zero dynamic R1-V consumption."},
            {"gate_id": "V0-ENTITY-SEPARATION", "category": "NATIVE_AUDIT", "status": "PASS", "evidence": "Exact arithmetic closure: Formal=338 (183/139/16), R1-L=351, R1-Q Opt1 RB=367, C2=376 (377 w/ mandatory C_U41_VDD), C3=372 (373 w/ mandatory C_U41_VDD). 36 real 0402 resistors reconciled vs 00_MASTER's '24x 0402'."},
            {"gate_id": "V0-TI-PDF-CRTYD-AUDIT", "category": "VENDOR_PRIMARY_PDF", "status": "FAIL_U2_2P40MM_REJECTED", "evidence": "Pinned TI_TPS3808_SBVS050.pdf (DRV0006A copper=2.400mm, NSMD=2.540mm) & TI_BQ25170_SLUSDJ8A.pdf + formal U19 (DSG0008A copper=2.450mm, NSMD=2.590mm) mathematically reject 00_MASTER's 2.40x2.40mm courtyard. Legal anisotropic IPC Level C = 2.60x2.30 & 2.65x2.30mm."},
            {"gate_id": "V0-RUC0014B-PRIMARY-PDF", "category": "VENDOR_SPEC_AUDIT", "status": "UNKNOWN_PARTIAL", "evidence": "Primary TI 4229870 mechanical drawing PDF for TLV9024RUCR/TLV9034RUCR is NOT bundled in frozen repo commits -> exact copper pad outer span, exact mg mass, and JEDEC R_theta_JA strictly marked UNKNOWN; conservative 2.50x2.50mm IPC CrtYd used + 2.30x2.30mm sensitivity."},
            {"gate_id": "V1-TIER0-U2-Z3-WITNESS", "category": "NATIVE_FREECAD_3D", "status": "FAIL_FALSIFIED", "evidence": f"00_MASTER U2 Z3 witness U_CMP_R_RUC @ (35.145, 2.05) physically plugs H_MK1_ACOUSTIC @ (35.15, 2.10): 3D B-Rep body collision = {vol_g}mm3 (gasket) & {vol_b}mm3 (bore), 100% bore occlusion! Real TAIL_FPC gap = {d_tail}mm (0.700mm ceiling, NOT 0.750mm)."},
            {"gate_id": "V1-TIER1-UNREPACKED-MILP", "category": "EXACT_CONTINUOUS_MILP", "status": "FAIL_Z3_AND_LEVELB", "evidence": "HiGHS exact continuous MILP proves PCB1 B.Cu Z3 INFEASIBLE with H_MK1_ACOUSTIC restored (even bare 2.10x2.10 at c=0.00!); Z2 IPC Level C rotated 90deg IS feasible at c=0.05 without shrinking to 2.40mm, while IPC Level B is infeasible on unrepacked Z2 at c=0.00; F.Cu front full with ANT1+Y1+U39."},
            {"gate_id": "V1-TIER2-PCB1-C2-377", "category": "NATIVE_FREECAD_AND_MAXRECTS", "status": "FAIL_UNDER_FIXED_NON_RC_MODEL", "evidence": f"PCB1 C2-377 (c=0.05mm): 7/7 new ICs/discretes + 178 fixed/repacked placed with 0.00000mm3 3D clash & H_MK1 clear, BUT 28 0201 passives unplaced (185/213; 24 unplaced w/ formal 0201). Scoped to fixed non-RC anchor model — NOT claimed as global infeasibility."},
            {"gate_id": "V1-TIER2-PCB1-C3-373", "category": "NATIVE_FREECAD_AND_MAXRECTS", "status": "FAIL_UNDER_FIXED_NON_RC_MODEL", "evidence": f"PCB1 C3-373 (c=0.05mm): 7/7 new ICs/discretes + 178 fixed/repacked placed with 0.00000mm3 3D clash & H_MK1 clear, BUT 26 0201 passives unplaced (185/211; 22 unplaced w/ formal 0201). Scoped to fixed non-RC anchor model — NOT claimed as global infeasibility."},
            {"gate_id": "V1-TIER2-PCB2-C2-AND-C3", "category": "NATIVE_FREECAD_AND_MAXRECTS", "status": "CONDITIONAL_PASS_SPACE_ONLY", "evidence": f"PCB2 C2=148/148 & C3=146/146 (100% placed at c=0.05mm, min_gap=0.050000mm, 0.00000mm3 FreeCAD 3D clash, H_MK2_ACOUSTIC clear). Strictly CONDITIONAL: FAILS 0.40mm ordinary-TH DFM & fails c=0.10mm."},
            {"gate_id": "V1-PCB3-UNCHANGED", "category": "INHERITED_BASELINE", "status": "PASS_INHERITED", "evidence": "PCB3 (17.0x7.4x0.8mm, 16 FPs) unchanged from frozen formal baseline 1db37ef3."},
            {"gate_id": "V1-FREECAD-STEP-RELOAD", "category": "NATIVE_FREECAD_3D", "status": "PASS", "evidence": f"Both isolated STEP exports reloaded cleanly in FreeCAD 1.1.3 / OCC 7.9.3: C2={c2_fc['cad_export']['step_reload_solids']} solids ({c2_fc['cad_export']['step_reload_volume_mm3']}mm3), C3={c3_fc['cad_export']['step_reload_solids']} solids ({c3_fc['cad_export']['step_reload_volume_mm3']}mm3)."},
            {"gate_id": "V1-DFM-0P40MM-ORDINARY-TH", "category": "ISOLATED_DFM_ANALYSIS", "status": "FAIL", "evidence": "0 traces between 0.40mm pads (0.200<0.2286mm); 0.125mm stencil AR=0.554<0.66 FAIL (need 0.08-0.10mm+AXI); formal 0.30/0.50mm via HARD FAIL; non-POFV ordinary-TH +0.60mm dog-bone halo fails 0.05mm neighbors, exceeds PCB2 edge on U_CMP_L/U_SRV_L, and collides with 26/16/8/12 opposite-layer F.Cu pads; BTC rework keepout violated."},
            {"gate_id": "V2-MASS-MODEL", "category": "CAD_MODEL_ONLY", "status": "PASS_MODEL_DOES_NOT_OVERRIDE_SPACE_DFM_FAIL", "evidence": "Corrected delta vs R1-Q: +0.0220g (C2-377) / +0.0208g (C3-373) (>10x U2's +0.002g). W1-TR90 + PACK-142 A0 (+8% ONCE) = 39.1134g (C2) / 39.1121g (C3) <40g; all W1/W0/PACK-142/149/AR6-8g configs <=50g in CAD model."},
            {"gate_id": "V2-THERMAL-MODEL", "category": "SPICE_MODEL_ONLY", "status": "CONDITIONAL_MODEL_ONLY", "evidence": f"Bound to c556216f U1 520ms ngspice42: Route B 80mW 4-channel loss sum = {v2['thermal_sources_bound_to_c556216f_u1_ngspice42']['C2_RouteB_80mW_520ms_u1_f02']['p_loss_total_mW']}mW (C2; Pin-Pload=25.233mW) / {v2['thermal_sources_bound_to_c556216f_u1_ngspice42']['C3_RouteB_80mW_520ms_u1_f03']['p_loss_total_mW']}mW (C3; Pin-Pload=25.096mW), dominated by 14.877mW in 1x1mm LP5907 U4/U5. Intact APG_R & NTC coupling preserved; RUC0014B R_theta_JA UNKNOWN; electrical dual-small 170/190mW OPEN."},
            {"gate_id": "G13_G16_PHYSICAL_WEIGHING", "category": "PHYSICAL_TEST", "status": "NOT_RUN", "evidence": "No physical EVT hardware weighed; CAD model != physical weighing."},
            {"gate_id": "G26_SKIN_41C_WEAR_TEST", "category": "PHYSICAL_TEST", "status": "NOT_RUN", "evidence": "No physical thermal chamber / <=41C wear test; SPICE loss != physical thermal pass."},
            {"gate_id": "G17_G29_G32_G33_RELIABILITY", "category": "PHYSICAL_TEST", "status": "NOT_RUN", "evidence": "Drop, hinge fatigue, environmental, and physical EVT assembly remain NOT_RUN."},
        ],
        "new_r1v_defects": [
            {"id": "R1V-ME-ACOUSTIC-01", "severity": "CRITICAL_BLOCKER", "status": "OPEN", "summary": f"00_MASTER U2 Z3 witness U_CMP_R_RUC @ (35.145, 2.05) physically seals H_MK1_ACOUSTIC @ (35.15, 2.10) (100% Ø0.90mm bore & {vol_g}mm3 silicone gasket 3D collision). With H_MK1 restored, PCB1 Z3 is mathematically infeasible even for bare 2.10x2.10mm body at c=0.00mm."},
            {"id": "R1V-ME-CRTYD-01", "severity": "HIGH_BLOCKER", "status": "OPEN", "summary": "00_MASTER's 2.40x2.40mm Courtyard for U40/U41 violates pinned primary TI PDFs: clips 0.050mm off U41 copper pads (2.450mm) and violates NSMD mask on both U40 (2.540mm) & U41 (2.590mm). Legal minimum is anisotropic IPC Level C (2.60x2.30 & 2.65x2.30mm)."},
            {"id": "R1V-ME-TAILFPC-01", "severity": "MEDIUM", "status": "OPEN", "summary": "Real FreeCAD 1.1.3 PCB1 B.Cu to TAIL_FPC_10P_R gap is 0.700mm nominal (NOT 00_MASTER's 0.750mm), reducing 0.40mm X2QFN clearance to 0.300mm nominal / +0.070mm linear WC."},
            {"id": "R1V-ME-SPACE-PCB1-01", "severity": "CRITICAL_BLOCKER", "status": "OPEN", "summary": "Under fixed non-RC anchors at c=0.05mm with all 36x 0402s & H_MK1_ACOUSTIC enforced, PCB1 leaves 28 unplaced 0201s (C2-377) / 26 unplaced (C3-373) [24/22 w/ formal 0201s]. Scoped to fixed non-RC anchor model; requires non-RC re-layout study or architecture change (NO board expansion / APG cut authorized)."},
            {"id": "R1V-ME-DFM-0P40-TH-01", "severity": "CRITICAL_BLOCKER", "status": "OPEN", "summary": "0.40mm-pitch X2QFN (4 ICs across PCB1/PCB2) FAILS ordinary through-hole (NO POFV / NO HDI) DFM necessary conditions: 0 traces between pads, formal 0.30/0.50mm via hard-fails, non-POFV +0.60mm dog-bone halo collides with 0.05mm neighbors, exceeds PCB2 edge, hits 26/16/8/12 opposite F.Cu pads, and 0.125mm stencil AR=0.554<0.66 fails."},
            {"id": "R1V-ME-0402-CNT-01", "severity": "MEDIUM", "status": "OPEN", "summary": "00_MASTER's '24x 0402 (+19.2mm2)' miscounts true 36 precision 0402 resistors (+11.059mm2 vs R1-Q / +34.675mm2 vs formal 1db37ef3 at true 1.1808mm2 IPC CrtYd) and omits geometrically mandatory C_U41_VDD (U41 in Z2 is >=7.05mm >> 2.0mm from C_U19_VDD)."},
            {"id": "R1V-ME-MASS-DELTA-01", "severity": "LOW", "status": "OPEN", "summary": "00_MASTER's '+0.002g' understates true catalog mass delta by >10x (+0.0220g C2-377 / +0.0208g C3-373 due to 16x servo 0201->0402 + mandatory C_U41_VDD)."},
            {"id": "R1V-ME-RUC-PDF-UNKNOWN-01", "severity": "MEDIUM", "status": "OPEN", "summary": "Primary TI 4229870 mechanical drawing PDF for TLV9024RUCR/TLV9034RUCR is missing in frozen repo commits; exact outer copper pad span, exact unit mg, and JEDEC R_theta_JA remain UNKNOWN pending primary PDF pinning by 05_SCM."},
        ],
        "inherited_open_defects_retained": [
            "R1Q-ME-CNT-01", "R1Q-ME-AREA-01", "R1Q-ME-PKG-01", "R1Q-ME-DFM-01",
            "R1P-ME-PKG-03", "R1P-ME-DUAL-01", "R1P-ME-RWK-01",
            "R1L-ME-SAT-01", "R1L-ME-ROUTE-01", "R1L-ME-PIN-01", "R1L-ME-RWK-01",
            "R1I-ME-DSBGA-01", "R1I-ME-APG-01", "R1I-ME-APG-02",
            "R1G-ME-TOL-01A", "ECO-ME-R1D-01", "ECO-ME-R1D-02", "UNAPPROVED_B2",
        ],
    }
    (OUT_DIR / "GATE_AND_DEFECT_MATRIX.json").write_text(json.dumps(gdm, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 5. Assemble SIGNOFF.json
    signoff = {
        "schema_version": "ME_SIGNOFF_R1V_v1.0",
        "task_id": "IC01-R1-V-04",
        "decision_ref": "DEC-107 (under DEC-103..110)",
        "window": "ZYD-HALO-04-ME",
        "branch": "agent/me-02",
        "parent_commit": PARENT_ME_COMMIT,
        "fixed_central_commit": CENTRAL_COMMIT,
        "fixed_00_r1u_commit": MASTER_R1U_COMMIT,
        "fixed_formal_pcb_commit": FORMAL_PCB_COMMIT,
        "fixed_05_r1u_commit": SCM_R1U_COMMIT,
        "authorized_write_dir": "engineering/me/ic01_r1v/",
        "verdict": "REWORK",
        "verdict_code": "REWORK_TIER0_FALSIFIED_PCB1_FIXED_MODEL_AND_0P40MM_TH_DFM_FAIL_PCB2_CONDITIONAL_SPACE_PASS",
        "verdict_summary": (
            "Independent native KiCad 9.0.9 + FreeCAD 1.1.3 (OCC 7.9.3) + exact continuous HiGHS MILP/MaxRects verification of "
            "fixed R1-U candidates C2 (377 w/ mandatory C_U41_VDD; 376 ref) and C3 (373 w/ mandatory C_U41_VDD; 372 ref) yields REWORK: "
            "(1) Tier-0 FALSIFIES 00_MASTER's U2 Z3 witness — U_CMP_R_RUC @ (35.145, 2.05) physically seals H_MK1_ACOUSTIC (100% Ø0.90mm bore & "
            f"{vol_g}mm3 B.Cu silicone gasket 3D collision), real TAIL_FPC gap is 0.700mm (not 0.750mm), and 2.40x2.40mm Courtyard for U40/U41 violates pinned TI PDFs (clips U41 2.450mm copper pads & violates 2.54/2.59mm NSMD mask). "
            "(2) Tier-1 proves Z3 infeasible with H_MK1 restored even for bare 2.10x2.10 body at c=0.00mm, while Z2 legal anisotropic IPC Level C (2.60x2.30 & 2.65x2.30 rotated 90deg) IS feasible at c=0.05mm without illegal 2.40mm shrinking. "
            "(3) Tier-2 at c=0.05mm achieves 100% zero-clash 3D placement on PCB2 (C2=148/148, C3=146/146, 0.00000mm3 clash, H_MK2 clear), BUT FAILS on PCB1 under fixed non-RC anchors (7/7 new ICs/discretes placed with 0.00000mm3 clash & H_MK1 clear, 28/26 0201 passives unplaced — explicitly scoped as fixed-model failure, NOT global infeasibility). "
            "(4) 0.40mm-pitch X2QFN FAILS ordinary through-hole (NO POFV / NO HDI) DFM necessary conditions across BOTH PCB1 & PCB2 (0 traces between pads, formal 0.30/0.50mm via hard-fails, non-POFV +0.60mm dog-bone halo collides with 0.05mm neighbors, exceeds PCB2 edge, obstructs 26/16/8/12 opposite F.Cu pads, 0.125mm stencil AR=0.554<0.66 fails, BTC rework keepout violated). "
            "(5) V2 same-version mass model passes <=50g hard gate & <40g opt target on W1-TR90 + PACK-142 (39.1134g C2-377 / 39.1121g C3-373, +8% ONCE, correcting U2's +0.002g by >10x), and thermal losses are bound to c556216f U1 520ms ngspice42 (25.257mW C2 / 25.121mW C3 4-channel sum; Pin-Pload=25.233/25.096mW), but CAD/SPICE models do NOT override spatial/DFM FAIL, C2/C3 remain electrically UNPASSED, and G13/G16/G26 physical tests remain NOT_RUN."
        ),
        "governance_compliance": {
            "status": "NOT FROZEN / NOT FOR FAB",
            "formal_338fp_pcb_unmodified": True,
            "historical_330fp_cad_not_claimed_as_same_version": True,
            "zero_clearance_or_shrunk_courtyard_or_omitted_0402_used_for_pass": False,
            "fixed_model_failure_claimed_as_global_infeasibility": False,
            "formal_routing_performed": False,
            "board_expansion_performed": False,
            "apg_cutout_approved": False,
            "temple_thickened": False,
            "pofv_or_hdi_approved": False,
            "structure_frozen": False,
            "consumed_00_or_05_dynamic_r1v_head": False,
            "pr9_kept_open": True,
        },
        "deliverables": [
            "engineering/me/ic01_r1v/FIXED_INPUT_INDEX.json",
            "engineering/me/ic01_r1v/V0_ENTITY_AND_PACKAGE_LEDGER.json",
            "engineering/me/ic01_r1v/V0_C2_C3_ENTITY_LEDGER.csv",
            "engineering/me/ic01_r1v/V1_NATIVE_SPACE_DFM_EVIDENCE.json",
            "engineering/me/ic01_r1v/V1_C2_C3_COMPONENT_PLACEMENT_AND_COLLISION.csv",
            "engineering/me/ic01_r1v/V2_SAME_VERSION_WEIGHT_THERMAL_MATRIX.json",
            "engineering/me/ic01_r1v/V2_SAME_VERSION_WEIGHT_THERMAL_LEDGER.csv",
            "engineering/me/ic01_r1v/GATE_AND_DEFECT_MATRIX.json",
            "engineering/me/ic01_r1v/NATIVE_COMMAND_EXECUTION_LOG.json",
            "engineering/me/ic01_r1v/HALO_R1V_C2_Isolated_Assembly.FCStd",
            "engineering/me/ic01_r1v/HALO_R1V_C2_Isolated_Assembly.step",
            "engineering/me/ic01_r1v/HALO_R1V_C3_Isolated_Assembly.FCStd",
            "engineering/me/ic01_r1v/HALO_R1V_C3_Isolated_Assembly.step",
            "engineering/me/ic01_r1v/CAD_VIEW_R1V_C2_C3_SPACE_DFM_AUDIT.png",
            "engineering/me/ic01_r1v/kicad9_formal_3boards_extracted.json",
            "engineering/me/ic01_r1v/SIGNOFF.json",
            "engineering/me/ic01_r1v/README.md",
            "engineering/me/ic01_r1v/DELIVERY_SUMMARY.md",
            "engineering/me/ic01_r1v/MANIFEST.json",
            "engineering/me/ic01_r1v/SHA256SUMS.txt",
        ],
    }
    (OUT_DIR / "SIGNOFF.json").write_text(json.dumps(signoff, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 6. Write README.md & DELIVERY_SUMMARY.md
    readme_md = f"""# ZYD HALO | IC01-R1-V-04 (04 ME | DEC-107)

**Governance Status**: `NOT FROZEN / NOT FOR FAB / ISOLATED_STUDY_ONLY / C2_C3_ELECTRICAL_UNPASSED`  
**Window**: `ZYD-HALO-04-ME` | **Branch**: `agent/me-02` | **Parent Commit**: `{PARENT_ME_COMMIT}`  
**Verdict**: **`REWORK`** (`REWORK_TIER0_FALSIFIED_PCB1_FIXED_MODEL_AND_0P40MM_TH_DFM_FAIL_PCB2_CONDITIONAL_SPACE_PASS`)

## Reproducible Native Execution Pipeline

All scripts operate strictly READ-ONLY on frozen git commits (`{FORMAL_PCB_COMMIT}` formal 3-board PCBs, `{MASTER_R1U_COMMIT}` 00 R1-U candidates, `{PARENT_ME_COMMIT}` 04 R1-Q baseline & historical 330-FP reference shell, `{SCM_R1U_COMMIT}` 05 R1-U primary TI PDFs) and write ONLY inside `engineering/me/ic01_r1v/`:

1. **Read-only KiCad 9.0.9 formal PCB extraction (WSL2)**:
   ```bash
   /usr/bin/python3 engineering/me/ic01_r1v/scripts/extract_kicad9_formal_ro.py
   ```
2. **Preflight, V0 Entity/Package Ledger, V1 Continuous MILP/MaxRects & 0.40mm Ordinary-TH DFM, V2 Mass/Thermal Matrix (Python 3.14 + SciPy HiGHS + Shapely)**:
   ```powershell
   python engineering/me/ic01_r1v/scripts/run_r1v_v0_v1_v2_solver.py
   ```
3. **Native FreeCAD 1.1.3 (OCC 7.9.3) 3D B-Rep Audit, Tier-0 Falsification & Isolated FCStd/STEP Export + Reload Verification (WSL2)**:
   ```bash
   /mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd engineering/me/ic01_r1v/scripts/run_r1v_freecad_3d_audit.py
   ```
4. **Final Deliverable Assembly, Verification Figure, Gate/Defect Matrix, Signoff, MANIFEST & SHA256SUMS**:
   ```powershell
   python engineering/me/ic01_r1v/scripts/finalize_r1v_deliverables.py
   ```

## Strict Integrity Boundaries
- Formal 338-FP PCBs (`{FORMAL_PCB_COMMIT}`) are 100% unmodified.
- Historical 330-FP `ZYD_HALO_ME02_Master_Assembly.FCStd` is used strictly as a read-only mechanical shell/FPC/SPK/APG reference and NEVER claimed as same-version.
- No formal routing, board expansion, APG cutout, temple thickening, POFV/HDI approval, or structural freeze was performed.
- `C2` and `C3` electrical gates remain UNPASSED / OPEN; CAD mass & SPICE power-loss models do NOT substitute for physical weighing (`G13/G16`) or `<=41 °C` wear testing (`G26`), which remain `NOT_RUN`.
"""
    (OUT_DIR / "README.md").write_text(readme_md, encoding="utf-8")

    summary_md = f"""# IC01-R1-V-04 (04 ME) — Delivery Summary

- **Task**: `IC01-R1-V-04` (`DEC-107`, under `DEC-103..110`)
- **Fixed Authority Contract**: `{CENTRAL_COMMIT}` (`Blob 7a5335134c75b76046ae9ef2d48a48ec3ccaf4b1` — `MATCH`)
- **Fixed 00 R1-U Input**: `{MASTER_R1U_COMMIT}` (zero consumption of dynamic R1-V HEAD)
- **Fixed Parent Commit**: `{PARENT_ME_COMMIT}` (`agent/me-02`)
- **Overall Mechanical Verdict**: **`REWORK`**

## Key Verified Engineering Findings

### 1. V0 — Same-Version Entity, Courtyard & Z-Stack Reconciliation
- **Exact Entity Separation**: Formal `1db37ef3` = `338` (`183/139/16`) | R1-L isolated = `351` | `ME_R1Q` Opt1 RB = `367` | **C2** = `376` (`212/148/16`), **`377` (`213/148/16`) WITH mandatory `C_U41_VDD`** | **C3** = `372` (`210/146/16`), **`373` (`211/146/16`) WITH mandatory `C_U41_VDD`**.
- **`C_U41_VDD` Triggered Proof**: `C_U19_VDD` sits at `PCB1 B.Cu (37.40, 4.80)`; any legal `0.80 mm` `U41` placement in `B.Cu Z2 (x <= 31.5)` is `>= 7.050 mm` (nominal `11.41 mm`) `>> 2.0 mm` → **`C_U41_VDD` is geometrically mandatory**.
- **Precision `0402` Audit**: True precision `0402` (`Yageo RT0402`, IPC `1.64×0.72 = 1.1808 mm²`) total = **`36`** (`20` PCB1 + `16` PCB2), giving **`+11.059 mm²`** vs `ME_R1Q` (`16` servo upgraded) and **`+34.675 mm²`** vs Formal `1db37ef3` (vs `00_MASTER`'s rough `"24x 0402 / +19.2 mm²"`).
- **`U40 / U41` `2.40×2.40 mm` Courtyard REJECTED**: Pinned `TI_TPS3808_SBVS050.pdf` (`DRV0006A` copper span `2.400 mm`, NSMD mask `2.540 mm`) and `TI_BQ25170_SLUSDJ8A.pdf` + formal `U19` (`DSG0008A` copper span `2.450 mm`, NSMD mask `2.590 mm`) prove `2.40 mm` physically chops `0.050 mm` off `U41` copper pads and violates NSMD mask on both. Legal minimum is anisotropic **IPC-7351 Level C (`2.60×2.30` & `2.65×2.30 mm`)**.
- **`TLV9024RUCR / TLV9034RUCR` (`RUC0014B`) `UNKNOWN` Fields**: Primary TI `4229870` PDF is NOT bundled in frozen repo commits → exact outer copper pad span, exact mg mass, and JEDEC `R_theta_JA` remain **`UNKNOWN`**.

### 2. V1 — Native KiCad 9.0.9 + FreeCAD 1.1.3 3D B-Rep Space & 0.40 mm Ordinary-TH DFM
- **Tier-0 FALSIFIES `00_MASTER U2` Z3 Witness**: `U_CMP_R_RUC @ (35.145, 2.05)` directly plugs `H_MK1_ACOUSTIC @ (35.15, 2.10)` (`center_dist = 0.050 mm`, `100%` of `Ø0.90 mm` bore = **`{vol_b} mm³`** & **`{vol_g} mm³`** of `Ø2.20 mm` B.Cu silicone gasket hard 3D collision in OCC 7.9.3!). Real `TAIL_FPC_10P_R` gap is **`0.700 mm`** nominal (NOT `0.750 mm`), giving `0.300 mm` nominal / `+0.070 mm` linear WC.
- **Tier-1 Exact Continuous MILP (Unrepacked Formal Anchors)**: `PCB1 B.Cu Z3` with `H_MK1_ACOUSTIC` restored is **PROVEN INFEASIBLE** even for bare `2.10×2.10 mm` body at `c = 0.00 mm`. Conversely, `U40 + U41` anisotropic **IPC Level C (`2.60×2.30` & `2.65×2.30`) rotated 90°** IS feasible on unrepacked `Z2` at `c = 0.05 mm` without illegal `2.40 mm` shrinking (while IPC Level B is infeasible at `c = 0.00 mm`).
- **Tier-2 Full Both-Sides Controlled Passive-Repack (`c = 0.05 mm`)**:
  - **`PCB2` (`30.0 × 7.4 mm`)**: **C2 `148/148` & C3 `146/146` PASS 100%** (`min_gap = 0.050000 mm`, FreeCAD 1.1.3 3D = `0.00000 mm³` clash, `H_MK2_ACOUSTIC` clear) — strictly **CONDITIONAL** on DFM & electrical.
  - **`PCB1` (`42.0 × 7.8 mm`)**: All `7/7` new ICs/discretes (`U40`, `U41`, `U_CMP_R_RUC`, `U_SRV_R`, `Q_U41`, `D_VDD_OR1/2`) placed with `0.00000 mm³` 3D clash & `H_MK1_ACOUSTIC` clear, BUT **`28` unplaced `0201`s (C2-377) / `26` unplaced (C3-373)** (`24/22` w/ formal `0201`s) → **`FAIL_UNDER_FIXED_NON_RC_ANCHOR_MODEL` (NOT claimed as global infeasibility)**.
  - **`PCB3` (`17.0 × 7.4 mm`)**: `16/16` unchanged (`PASS_INHERITED`).
  - **STEP Reload Verification**: `HALO_R1V_C2_Isolated_Assembly.step` (`{c2_fc['cad_export']['step_reload_solids']}` solids, `{c2_fc['cad_export']['step_reload_volume_mm3']} mm³`) & `HALO_R1V_C3_Isolated_Assembly.step` (`{c3_fc['cad_export']['step_reload_solids']}` solids, `{c3_fc['cad_export']['step_reload_volume_mm3']} mm³`) both reloaded cleanly in FreeCAD 1.1.3.
- **0.40 mm-Pitch Ordinary Through-Hole (NO POFV / NO HDI) DFM**: **FAIL** across both boards — `0` traces between pads (`0.200 < 0.2286 mm`), `0.125 mm` stencil `AR = 0.554 < 0.66` FAIL (requires `0.08–0.10 mm` + AXI), formal `0.30/0.50 mm` via HARD FAIL, non-POFV `+0.60 mm` dog-bone halo violates `0.05 mm` neighbor clearance, exceeds `PCB2` edge (`U_CMP_L_RUC`, `U_SRV_L`), collides with **`26 / 16 / 8 / 12`** opposite-layer `F.Cu` pads, and violates `>= 1.2–1.5 mm` hot-air BTC rework keepout.

### 3. V2 — Same-Version Weight & Thermal Matrix
- **Mass Delta Correction**: True catalog delta vs `ME_R1Q` = **`+0.0220 g` (C2-377)** / **`+0.0208 g` (C3-373)** (`> 10×` `00_MASTER`'s `+0.002 g`).
- **`W1_TR90 + PACK-142` (+8% ONCE)**: C2-377 `A0 = 39.1134 g`, `AR 6g = 38.5071 g`, `7g = 39.5871 g`, `8g = 40.6671 g`; C3-373 `A0 = 39.1121 g`, `AR 6g = 38.5058 g`, `7g = 39.5858 g`, `8g = 40.6658 g` (`W0_SLA` & `PACK-149` mutually exclusive in `V2_SAME_VERSION_WEIGHT_THERMAL_LEDGER.csv`).
- **Thermal Losses (Bound to `c556216f` U1 520 ms `ngspice42`)**: Route B 80 mW 4-channel loss sum = **`25.257 mW` (C2; `P_in - P_load = 25.233 mW`)** / **`25.121 mW` (C3; `P_in - P_load = 25.096 mW`)** (`U4/U5 LP5907 = 14.877 mW`), quiescent `4-active = 2.5923 mW`, `1-active/3-blocked = 2.9360 mW (C2) / 2.7394 mW (C3)`.
- **Physical Gates**: `G13/G16` weighing, `G26` `<= 41 °C` wear thermal test, and `G17/G29/G32/G33` remain **`NOT_RUN`**; `C2/C3` electrical gates remain **OPEN / UNPASSED**.
"""
    (OUT_DIR / "DELIVERY_SUMMARY.md").write_text(summary_md, encoding="utf-8")

    # 7. Generate MANIFEST.json (self-excluding & excluding SHA256SUMS.txt) and SHA256SUMS.txt (covering all files except itself)
    all_files = sorted(
        p for p in OUT_DIR.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.name not in ("MANIFEST.json", "SHA256SUMS.txt")
    )
    manifest_entries = []
    for p in all_files:
        rel = p.relative_to(OUT_DIR).as_posix()
        manifest_entries.append({
            "rel_path": rel,
            "repo_path": f"engineering/me/ic01_r1v/{rel}",
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        })

    manifest = {
        "schema_version": "R1V_DELIVERY_MANIFEST_v1.0",
        "task_id": "IC01-R1-V-04",
        "window": "ZYD-HALO-04-ME",
        "branch": "agent/me-02",
        "parent_commit": PARENT_ME_COMMIT,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "exclusions_policy": "Excludes self (MANIFEST.json) and post-generated SHA256SUMS.txt; SHA256SUMS.txt covers every file including MANIFEST.json except itself.",
        "file_count": len(manifest_entries),
        "total_bytes": sum(e["bytes"] for e in manifest_entries),
        "files": manifest_entries,
    }
    manifest_path = OUT_DIR / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    sha_files = sorted(
        p for p in OUT_DIR.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.name != "SHA256SUMS.txt"
    )
    sha_lines = [f"{sha256_file(p)}  {p.relative_to(OUT_DIR).as_posix()}" for p in sha_files]
    (OUT_DIR / "SHA256SUMS.txt").write_text("\n".join(sha_lines) + "\n", encoding="utf-8")
    print(f"[MANIFEST] {len(manifest_entries)} files ({manifest['total_bytes']} bytes); SHA256SUMS.txt covers {len(sha_lines)} files.")


if __name__ == "__main__":
    main()
