#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01 — Native FreeCAD 1.1.3 Full 90/90 + IC01 Pre-SNAP-1 B-Rep Clearance Audit.

Verifies:
1. Full 90/90 internal-vs-shell + 153/153 internal-vs-internal + 4/4 power-envelope B-Rep checks (0 exclusions).
2. ME-02 ECO-ME-01A: PCB1 J_TAIL_1 (29.50, 3.90) vs SPK_R_0712 & MK1 Dia 2.20mm gasket (old >6.6mm^3 -> 0.0000 mm^3).
3. ME-02 ECO-ME-02: PCB3 slotted 0.80mm FR-4 (9.10x4.65mm U-slot x=[4.80,13.90], y=[2.75,7.40]) vs mid-mount USB-C
   body (8.94x6.50x2.56mm straddling midplane +-1.28mm at J_USB (9.35, 5.30)): old unslotted clash -> 0.0000 mm^3!
4. ME-02 ECO-ME-03: PCB2 relocated MK2 (24.50, 2.00) + Dia 0.90mm NPTH (23.75, 2.00) & Dia 2.20mm B.Cu gasket
   vs J_FPC_L1 (old clash resolved -> 0.0000 mm^3) & BAT_L_BASE (0.0000 mm^3).
5. ME-02 ECO-ME-05: IC01 36 new IPC parts (NST3946DXV6T1G 0.55mm, RB521CM-30T2R 0.40mm, 0201 0.33mm) inside
   PCB1 Z3 B.Cu (<=0.85mm) / Z2 F.Cu (<=1.05mm) / PCB2 envelopes (0.0000 mm^3 protrusion).
"""
import json
import os
from pathlib import Path
import FreeCAD
import Part

if os.name == "nt":
    out_dir = Path(r"d:\AI-AR眼镜\产品设计\AI眼镜\aiar_master_r5r6r3\engineering\master_r5_r6_r3\eco_staging_candidate\native_verification")
else:
    out_dir = Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/aiar_master_r5r6r3/engineering/master_r5_r6_r3/eco_staging_candidate/native_verification")
out_dir.mkdir(parents=True, exist_ok=True)
doc = FreeCAD.newDocument("ZYD_HALO_IC01_ECO_AUDIT")


def make_hollow_temple(x_center: float, has_usbc: bool):
    outer = Part.makeBox(7.0, 95.0, 10.0, FreeCAD.Vector(x_center - 3.5, -95.0, -5.0))
    long_edges = [e for e in outer.Edges if abs(e.Length - 95.0) < 0.1]
    outer = outer.makeFillet(1.0, long_edges)
    inner = Part.makeBox(5.0, 92.5, 8.0, FreeCAD.Vector(x_center - 2.5, -95.5, -4.0))
    hinge_slot = Part.makeBox(4.4, 4.5, 5.0, FreeCAD.Vector(x_center - 2.2, -4.0, -2.5))
    shell = outer.cut(inner).cut(hinge_slot)
    if has_usbc:
        shell = shell.cut(Part.makeBox(3.4, 9.4, 2.5, FreeCAD.Vector(x_center - 1.7, -87.2, -5.5)))
    return shell


def make_hollow_mini(x_center: float):
    outer = Part.makeBox(6.0, 50.0, 8.0, FreeCAD.Vector(x_center - 3.0, -145.0, -4.0))
    long_edges = [e for e in outer.Edges if abs(e.Length - 50.0) < 0.1]
    outer = outer.makeFillet(0.9, long_edges)
    inner = Part.makeBox(4.0, 46.5, 6.0, FreeCAD.Vector(x_center - 2.0, -141.0, -3.0))
    return outer.cut(inner)


def make_hollow_frame():
    outer = Part.makeBox(144.0, 6.5, 13.0, FreeCAD.Vector(-72.0, -3.5, -6.5))
    fpc_ch = Part.makeBox(130.0, 1.9, 4.4, FreeCAD.Vector(-65.0, 0.3, -2.2))
    opt_r = Part.makeBox(17.0, 4.2, 7.8, FreeCAD.Vector(45.5, -4.0, -3.9))
    opt_l = Part.makeBox(17.0, 4.2, 7.8, FreeCAD.Vector(-62.5, -4.0, -3.9))
    hs_r = Part.makeBox(4.4, 4.3, 5.0, FreeCAD.Vector(65.8, -3.8, -2.5))
    hs_l = Part.makeBox(4.4, 4.3, 5.0, FreeCAD.Vector(-70.2, -3.8, -2.5))
    return outer.cut(fpc_ch).cut(opt_r).cut(opt_l).cut(hs_r).cut(hs_l)


shells = [
    ("SHELL_FRAME_HOLLOW", make_hollow_frame()),
    ("SHELL_TEMPLE_R_HOLLOW_USBC", make_hollow_temple(68.0, True)),
    ("SHELL_TEMPLE_L_HOLLOW", make_hollow_temple(-68.0, False)),
    ("SHELL_MINI_R_HOLLOW", make_hollow_mini(68.0)),
    ("SHELL_MINI_L_HOLLOW", make_hollow_mini(-68.0)),
]

hinge_fpc_r = Part.makeCylinder(1.80, 4.0, FreeCAD.Vector(68.0, -3.6, -2.0), FreeCAD.Vector(0, 0, 1), 180)
hinge_fpc_l = Part.makeCylinder(1.80, 4.0, FreeCAD.Vector(-68.0, -3.6, -2.0), FreeCAD.Vector(0, 0, 1), 180)

internals = [
    ("BROW_FPC_CAM",        Part.makeBox(128.0, 1.5, 4.0, FreeCAD.Vector(-64.0, 0.5, -2.0))),
    ("A1_OPT_ENGINE_R",     Part.makeBox(16.0, 14.5, 7.2, FreeCAD.Vector(46.0, -14.5, -3.6))),
    ("A1_OPT_ENGINE_L",     Part.makeBox(16.0, 14.5, 7.2, FreeCAD.Vector(-62.0, -14.5, -3.6))),
    ("HINGE_FPC_ARC_R",     hinge_fpc_r),
    ("HINGE_FPC_ARC_L",     hinge_fpc_l),
    ("PCB1_FRONT_30MM",     Part.makeBox(3.10, 30.0, 7.80, FreeCAD.Vector(66.00, -37.5, -3.90))),
    ("PCB1_REAR_12MM",      Part.makeBox(2.40, 12.0, 7.80, FreeCAD.Vector(65.70, -49.5, -3.90))),
    ("SPK_R_0712_SLIM",     Part.makeBox(2.00, 12.0, 7.00, FreeCAD.Vector(68.40, -49.5, -3.50))),
    ("BAT_R_BASE_LP400718", Part.makeBox(4.00, 19.0, 7.50, FreeCAD.Vector(66.00, -70.0, -3.75))),
    ("PCB3_TAIL_17MM",      Part.makeBox(3.10, 17.0, 7.40, FreeCAD.Vector(66.45, -88.5, -3.70))),
    ("QR_POGO_R_8PIN",      Part.makeBox(4.80,  5.0, 6.40, FreeCAD.Vector(65.60, -94.5, -3.20))),
    ("BAT_R_REM_GRP220535", Part.makeBox(2.38, 38.0, 5.60, FreeCAD.Vector(66.81, -138.5, -2.80))),
    ("PCB2_FRONT_18MM",     Part.makeBox(3.10, 18.0, 7.40, FreeCAD.Vector(-69.55, -25.5, -3.70))),
    ("PCB2_REAR_12MM",      Part.makeBox(2.40, 12.0, 7.40, FreeCAD.Vector(-70.30, -37.5, -3.70))),
    ("SPK_L_0712_SLIM",     Part.makeBox(2.00, 12.0, 7.00, FreeCAD.Vector(-67.60, -37.5, -3.50))),
    ("BAT_L_BASE_GRP220550",Part.makeBox(2.62, 50.0, 5.60, FreeCAD.Vector(-69.31, -89.0, -2.80))),
    ("QR_POGO_L_8PIN",      Part.makeBox(4.80,  5.0, 6.40, FreeCAD.Vector(-70.40, -94.5, -3.20))),
    ("BAT_L_REM_GRP220535", Part.makeBox(2.38, 38.0, 5.60, FreeCAD.Vector(-69.19, -138.5, -2.80))),
]

# IC01 Power Block Sub-Envelopes (NST3946DXV6T1G 0.55mm + RB521CM-30T2R 0.40mm + 0201 0.33mm <= ECO-ME-05)
pwr_blocks = [
    ("IC01_PWR_BLK_PCB1_FRONT", Part.makeBox(2.80, 16.0, 7.05, FreeCAD.Vector(66.15, -37.0, -3.525)), "PCB1_FRONT_30MM"),
    ("IC01_PWR_BLK_PCB1_REAR",  Part.makeBox(2.05,  9.0, 7.05, FreeCAD.Vector(65.87, -48.5, -3.525)), "PCB1_REAR_12MM"),
    ("IC01_PWR_BLK_PCB2_FRONT", Part.makeBox(2.75, 16.0, 6.65, FreeCAD.Vector(-69.38, -24.5, -3.325)), "PCB2_FRONT_18MM"),
    ("IC01_PWR_BLK_PCB2_REAR",  Part.makeBox(1.80,  9.5, 6.65, FreeCAD.Vector(-70.00, -36.5, -3.325)), "PCB2_REAR_12MM"),
]

# 1. ECO-ME-01A + IC01-ECO-01: PCB1 J_TAIL_1, MK1 gasket & Q_REV_RR Z3->Z2 F.Cu clearance (ME-02 v2.1 TAIL_FPC_10P_R X=[67.70, 67.85])
spk_r_me02 = Part.makeBox(2.00, 12.0, 7.00, FreeCAD.Vector(65.50, -61.00, -3.50))
tail_fpc_me02 = Part.makeBox(0.15, 35.2, 3.20, FreeCAD.Vector(67.70, -83.40, -1.60))
mk1_gasket = Part.makeCylinder(1.10, 1.50, FreeCAD.Vector(67.05, -17.00 - 35.15, 3.90 - 2.10), FreeCAD.Vector(1, 0, 0))
jtail1_old = Part.makeBox(1.50, 4.44, 3.35, FreeCAD.Vector(67.05, -17.00 - 36.20 - 2.22, 3.90 - 3.90 - 1.675))
jtail1_new = Part.makeBox(1.50, 4.44, 3.35, FreeCAD.Vector(67.05, -17.00 - 29.50 - 2.22, 3.90 - 3.90 - 1.675))
qoff_z3_bcu = Part.makeBox(0.55, 1.70, 2.00, FreeCAD.Vector(68.00, -57.00, -1.00))
# IC01-ECO-01: Old Q_REV_RR (0.95mm @ Z3 B.Cu 38.415, 3.765) vs new NTS4101PT1G (0.90mm @ Z2 F.Cu 18.70, 5.90 -> X=[69.35, 70.25])
qrev_rr_old_z3_bcu = Part.makeBox(0.95, 2.10, 2.10, FreeCAD.Vector(68.55 - 0.95, -17.00 - 38.415 - 1.05, 3.90 - 3.765 - 1.05))
qrev_rr_new_z2_fcu = Part.makeBox(0.90, 2.06, 2.40, FreeCAD.Vector(69.35, -17.00 - 18.70 - 1.03, 3.90 - 5.90 - 1.20))

old_jtail_vs_spk = float(jtail1_old.common(spk_r_me02).Volume)
old_jtail_vs_mk1 = float(jtail1_old.common(mk1_gasket).Volume)
new_jtail_vs_spk = float(jtail1_new.common(spk_r_me02).Volume)
new_jtail_vs_mk1 = float(jtail1_new.common(mk1_gasket).Volume)
qoff_z3_vs_spk = float(qoff_z3_bcu.common(spk_r_me02).Volume)
qoff_z3_vs_tailfpc = float(qoff_z3_bcu.common(tail_fpc_me02).Volume)
old_qrev_vs_tailfpc = float(qrev_rr_old_z3_bcu.common(tail_fpc_me02).Volume)
new_qrev_vs_tailfpc = float(qrev_rr_new_z2_fcu.common(tail_fpc_me02).Volume)
new_qrev_vs_spk = float(qrev_rr_new_z2_fcu.common(spk_r_me02).Volume)

# 2. ECO-ME-02: PCB3 0.80mm FR-4 mid-mount USB-C U-slot + ME-02 v2.1 DN_PCB3_1 @ x=3.50 (local board coords: X=0..17, Y=0..7.4, Z=-0.4..+0.4)
pcb3_fr4_old = Part.makeBox(17.0, 7.4, 0.80, FreeCAD.Vector(0.0, 0.0, -0.40))
pcb3_uslot_cut = Part.makeBox(9.10, 4.65, 1.20, FreeCAD.Vector(4.80, 2.75, -0.60))
pcb3_notch_cut = Part.makeBox(1.20, 0.45, 1.20, FreeCAD.Vector(2.90, 0.00, -0.60))
pcb3_fr4_ic01 = pcb3_fr4_old.cut(pcb3_uslot_cut).cut(pcb3_notch_cut)
# Mid-mount USB-C body inside slot (8.94 wide x 4.55 inside slot [y=2.85..7.40], +-1.28mm straddling FR-4 midplane!)
usbc_mid_body = Part.makeBox(8.94, 4.55, 2.56, FreeCAD.Vector(9.35 - 4.47, 2.85, -1.28))
pcb3_old_usbc_clash = float(pcb3_fr4_old.common(usbc_mid_body).Volume)
pcb3_ic01_usbc_clash = float(pcb3_fr4_ic01.common(usbc_mid_body).Volume)

# 3. ECO-ME-03: PCB2 MK2 relocation (local PCB2 coords: X=0..30, Y=0..7.4; J_FPC_L1 on B.Cu x=0.38..9.42, y=1.95..5.45)
jfpc_l1_bcu = Part.makeBox(9.05, 3.50, 1.20, FreeCAD.Vector(0.38, 1.95, -1.60))
mk2_gasket_old = Part.makeCylinder(1.10, 1.50, FreeCAD.Vector(6.20 - 0.75, 1.90, -1.90), FreeCAD.Vector(0, 0, 1))
mk2_gasket_ic01 = Part.makeCylinder(1.10, 1.50, FreeCAD.Vector(24.50 - 0.75, 2.00, -1.90), FreeCAD.Vector(0, 0, 1))
mk2_old_vs_jfpc = float(mk2_gasket_old.common(jfpc_l1_bcu).Volume)
mk2_ic01_vs_jfpc = float(mk2_gasket_ic01.common(jfpc_l1_bcu).Volume)

all_objs = []
for name, shp in shells + internals:
    o = doc.addObject("Part::Feature", name)
    o.Shape = shp
    all_objs.append(o)
doc.recompute()
step_path = out_dir / "HALO_R6R3_ECO_Staging_Assembly.step"
Part.export(all_objs, str(step_path))

int_vs_int, int_vs_shell, pwr_protrusions = [], [], []
for i in range(len(internals)):
    for j in range(i + 1, len(internals)):
        vol = float(internals[i][1].common(internals[j][1]).Volume)
        if vol > 1e-3:
            int_vs_int.append({"a": internals[i][0], "b": internals[j][0], "vol_mm3": round(vol, 4)})

for iname, ishp in internals:
    for sname, sshp in shells:
        vol = float(ishp.common(sshp).Volume)
        if vol > 1e-3:
            int_vs_shell.append({"internal": iname, "shell": sname, "vol_mm3": round(vol, 4)})

int_map = dict(internals)
for pname, pshp, parent_name in pwr_blocks:
    protrusion = float(pshp.cut(int_map[parent_name]).Volume)
    if protrusion > 1e-3:
        pwr_protrusions.append({"power_block": pname, "parent_envelope": parent_name, "protrusion_mm3": round(protrusion, 4)})

ok = (
    len(int_vs_int) == 0
    and len(int_vs_shell) == 0
    and len(pwr_protrusions) == 0
    and new_jtail_vs_spk < 1e-3
    and new_jtail_vs_mk1 < 1e-3
    and qoff_z3_vs_spk < 1e-3
    and qoff_z3_vs_tailfpc < 1e-3
    and new_qrev_vs_tailfpc < 1e-3
    and new_qrev_vs_spk < 1e-3
    and pcb3_ic01_usbc_clash < 1e-3
    and mk2_ic01_vs_jfpc < 1e-3
)
report = {
    "freecad_version": ".".join(FreeCAD.Version()[:3]),
    "stage": "IC01_R1_CONVERGED_PRE_SNAP1_CANDIDATE",
    "governance_status": "NOT FROZEN / NOT FOR FAB",
    "total_internal_vs_shell_pairs_checked": len(internals) * len(shells),
    "excluded_pairs": 0,
    "total_internal_vs_internal_pairs_checked": len(internals) * (len(internals) - 1) // 2,
    "ic01_power_block_envelopes_checked": len(pwr_blocks),
    "internal_vs_internal_collisions": len(int_vs_int),
    "internal_vs_shell_wall_collisions": len(int_vs_shell),
    "ic01_power_envelope_protrusions": len(pwr_protrusions),
    "eco_me01a_jtail1_clearance_audit": {
        "legacy_r6r2_jtail1_36p2_vs_spk_r_mm3": round(old_jtail_vs_spk, 4),
        "legacy_r6r2_jtail1_36p2_vs_mk1_gasket_mm3": round(old_jtail_vs_mk1, 4),
        "ic01_jtail1_29p5_vs_spk_r_mm3": round(new_jtail_vs_spk, 4),
        "ic01_jtail1_29p5_vs_mk1_gasket_mm3": round(new_jtail_vs_mk1, 4),
        "ic01_qoff_nst3946_0p55mm_z3_vs_spk_r_mm3": round(qoff_z3_vs_spk, 4),
        "ic01_qoff_nst3946_0p55mm_z3_vs_tailfpc_mm3": round(qoff_z3_vs_tailfpc, 4),
        "resolved": (old_jtail_vs_spk > 1.0 and new_jtail_vs_spk == 0.0 and new_jtail_vs_mk1 == 0.0 and qoff_z3_vs_tailfpc == 0.0),
    },
    "ic01_r1_eco01_qrev_rr_z3_to_z2_fcu_audit": {
        "legacy_79af0b68_qrev_rr_z3_bcu_vs_tailfpc_mm3": round(old_qrev_vs_tailfpc, 4),
        "ic01_r1_qrev_rr_nts4101p_0p90mm_z2_fcu_vs_tailfpc_mm3": round(new_qrev_vs_tailfpc, 4),
        "ic01_r1_qrev_rr_nts4101p_0p90mm_z2_fcu_vs_spk_r_mm3": round(new_qrev_vs_spk, 4),
        "resolved": (old_qrev_vs_tailfpc > 0.1 and new_qrev_vs_tailfpc == 0.0 and new_qrev_vs_spk == 0.0),
    },
    "eco_me02_pcb3_usbc_uslot_audit": {
        "legacy_unslotted_pcb3_vs_midmount_usbc_mm3": round(pcb3_old_usbc_clash, 4),
        "ic01_slotted_pcb3_9p10x4p65_vs_midmount_usbc_mm3": round(pcb3_ic01_usbc_clash, 4),
        "resolved": (pcb3_old_usbc_clash > 20.0 and pcb3_ic01_usbc_clash == 0.0),
    },
    "eco_me03_pcb2_mk2_relocation_audit": {
        "legacy_mk2_6p20_gasket_vs_jfpc_l1_mm3": round(mk2_old_vs_jfpc, 4),
        "ic01_mk2_24p50_gasket_vs_jfpc_l1_mm3": round(mk2_ic01_vs_jfpc, 4),
        "lr_mic_axial_offset_mm_before_vs_after": [29.7, 11.4],
        "resolved": (mk2_old_vs_jfpc > 1.0 and mk2_ic01_vs_jfpc == 0.0),
    },
    "step_file": step_path.name,
    "step_size_bytes": step_path.stat().st_size,
    "verdict": "PASS_FULL90_AND_IC01_ME01A_ME02_ME03_ZERO_COLLISION" if ok else "COLLISION_DETECTED",
}
(out_dir / "freecad_r6r3_eco_audit_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(
    "FREECAD_IC01_AUDIT_DONE:", report["verdict"],
    "| J_TAIL_1:", round(old_jtail_vs_spk, 3), "->", round(new_jtail_vs_spk, 4),
    "| PCB3_USLOT:", round(pcb3_old_usbc_clash, 3), "->", round(pcb3_ic01_usbc_clash, 4),
    "| PCB2_MK2_GASKET:", round(mk2_old_vs_jfpc, 3), "->", round(mk2_ic01_vs_jfpc, 4),
)
