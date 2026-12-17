"""T05 Part 2: FreeCAD 1.1.3 / OCC 7.9.3 3D clearance & section reconstruction for M0..M4 mic candidates."""
import sys, os, json, csv, math
from pathlib import Path
sys.path.insert(0, '.')
from joint import D, scope, sha, blob, out, dump, table, enc
from cad_ref import App, Part, bbox

B = D / 'ce10'
V = App.Vector

def common_vol(a, b):
    if not a.BoundBox.intersect(b.BoundBox):
        return 0.0
    return round(a.common(b).Volume, 7)

def hits(a, others):
    res = {}
    for k, q in others.items():
        v = common_vol(a, q)
        if v > 0.0:
            res[k] = v
    return res

def main():
    doc = App.openDocument(str(D / 'mechanical/HALO.FCStd'))
    solids = {o.CandidateUID: o.Shape for o in doc.Objects if hasattr(o, 'CandidateUID')}
    assert all(q.isValid() for q in solids.values())

    rows_out = []
    sec_doc = App.newDocument('MIC_ECN10')
    def add_shape(name, shp):
        f = sec_doc.addObject('Part::Feature', name)
        f.Label = name + ' / T05_ISO_ONLY'
        f.Shape = shp

    # Five configurations on both R (PCB1:MK1) and L (PCB2:MK2):
    # M0: Baseline DMM-4026-B-I2S-R (4.0x3.0x1.0+/-0.1, F.Cu, straight inward Ø0.70 duct at Z=-1.80)
    # M1: TDK ICS-43434 (3.50x2.65x0.98+/-0.10, F.Cu, straight inward Ø0.65 duct)
    # M2: Knowles SPW0690LM4H-1 (3.10x2.50x0.85+/-0.10, F.Cu, Z-stepped inward Ø0.85 boot at Z=-2.35 clearing TAIL_FPC Z>=-1.60)
    # M3: Knowles SPH0644HM4H-1 (3.50x2.65x0.85+/-0.10, F.Cu TOP-PORT outward facing APG — ZERO inward duct)
    # M4: Knowles SPH0644HM4H-1 (3.50x2.65x0.85+/-0.10, B.Cu EAR-FACING INWARD shifted Y_R=-45.5 clearing TAIL_FPC Y<=-49.0, Y_L=-41.5)
    configs = [
        ('M0_DMM4026_F_Cu_BASE',    'PUI DMM-4026-B-I2S-R',  'F.Cu', 'BOTTOM', 4.00, 3.00, 1.00, 0.10,  0.00, 0.35, 0.00, 'Straight inward Ø0.70 duct'),
        ('M1_ICS43434_F_Cu_BP',     'TDK ICS-43434',         'F.Cu', 'BOTTOM', 3.50, 2.65, 0.98, 0.10,  0.00, 0.325, 0.00, 'Straight inward Ø0.65 duct'),
        ('M2_SPW0690_F_Cu_BP_ZOFF', 'Knowles SPW0690LM4H-1', 'F.Cu', 'BOTTOM', 3.10, 2.50, 0.85, 0.10,  0.00, 0.425,-0.55, 'Z-shifted inward Ø0.85 boot (-0.55mm Z avoids TAIL_FPC)'),
        ('M3_SPH0644_F_Cu_TP',      'Knowles SPH0644HM4H-1', 'F.Cu', 'TOP',    3.50, 2.65, 0.85, 0.10,  0.00, 0.00, 0.00, 'Top-port outward (zero PCB hole; blocked by solid APG)'),
        ('M4_SPH0644_B_Cu_EAR_ECN', 'Knowles SPH0644HM4H-1', 'B.Cu', 'TOP_IN', 3.50, 2.65, 0.85, 0.10, +7.40, 0.00, 0.00, 'Top-port on B.Cu facing ear (R shifted Y=-45.5 outside TAIL_FPC; requires B.Cu passive shift + Inner_Cover port ECN)'),
    ]

    for i, sg, X_fcu, X_bcu, x_pcb, y_pcb in [(1, 1, 69.35, 68.55, 35.9, 2.1), (2, -1, -69.20, -68.40, 24.5, 2.0)]:
        hand = 'R' if sg > 0 else 'L'
        Y0 = -17.0 - x_pcb
        Z0 = sg * (y_pcb - (3.9 if sg > 0 else 3.7))
        axis_out = V(sg, 0, 0)
        apg = solids['REF_Thermal_APG_Spreader_' + hand]
        wall = solids['REF_A0_Temple_' + hand + '_Outer_Body']
        inner = solids['REF_A0_Temple_' + hand + '_Inner_Cover']
        liner = solids['REF_Thermal_Skin_Liner_' + hand]
        mic_uid = f'PCB{i}:MK{i}'
        other = {k: q for k, q in solids.items() if not k.startswith(('CE02', 'EA0')) and k not in (mic_uid, f'PCB{i}')}

        for cid, mpn, side_cu, ptype, bl, bw, hn, ht, y_shift_r, duct_r, duct_zoff, notes in configs:
            Y = Y0 + (y_shift_r if sg > 0 else 0.0)
            Z = Z0
            for mode, dl, dw, dh, st in [
                ('nom_70um',    0.0, 0.0, 0.0, 0.07),
                ('max_100um',   0.2, 0.2, ht,  0.10),
                ('worst_120um', 0.2, 0.2, ht,  0.12),
            ]:
                L, W, H = bl + dl, bw + dw, hn + dh
                if side_cu == 'F.Cu':
                    # Outward from X_fcu along +sg
                    x_start = X_fcu + sg * st - (H if sg < 0 else 0.0)
                    pkg = Part.makeBox(H, L, W, V(x_start, Y - L / 2.0, Z - W / 2.0))
                    apg_x = apg.BoundBox.XMin if sg == 1 else apg.BoundBox.XMax
                    front = Part.makeBox(3.0, L, W, V(X_fcu - (3.0 if sg < 0 else 0.0), Y - L / 2.0, Z - W / 2.0)).common(wall).BoundBox
                    wall_x = front.XMin if sg == 1 else front.XMax
                    signed_apg = round(sg * (apg_x - X_fcu) - H - st, 5)
                    signed_wall = round(sg * (wall_x - X_fcu) - H - st, 5)
                    signed_inward = 'NA_OUTWARD_MOUNT'
                else:
                    # Inward from X_bcu along -sg (ear-facing)
                    x_start = X_bcu - sg * st - (H if sg > 0 else 0.0)
                    pkg = Part.makeBox(H, L, W, V(x_start, Y - L / 2.0, Z - W / 2.0))
                    signed_apg = 'NA_BCU_OPPOSITE_SIDE'
                    signed_wall = 'NA_BCU_OPPOSITE_SIDE'
                    # Check clearance to Skin_Liner (if overlapping Y) or Inner_Cover
                    liner_x = liner.BoundBox.XMax if sg == 1 else liner.BoundBox.XMin
                    inner_x = inner.BoundBox.XMax if sg == 1 else inner.BoundBox.XMin
                    ref_in_x = liner_x if (liner.BoundBox.YMin <= Y + L/2 and liner.BoundBox.YMax >= Y - L/2) else inner_x
                    signed_inward = round(sg * (X_bcu - ref_in_x) - H - st, 5)

                pkg_hits = hits(pkg, other)
                duct_hits = {}
                duct_z_clear_tail = 'NA'
                if duct_r > 0.0:
                    # Inward acoustic boot/duct from B.Cu inward 2.2mm
                    zc = Z + (duct_zoff if sg > 0 else -duct_zoff)
                    # Cylinder starts at X_bcu - 2.2*sg and goes length 2.2 along +sg (ending at X_bcu)
                    duct = Part.makeCylinder(duct_r, 2.2, V(X_bcu - sg * 2.2, Y + 1.0, zc), axis_out)
                    duct_hits = hits(duct, other)
                    if sg > 0:
                        tail_bb = solids['REF_TAIL_FPC_10P_R'].BoundBox
                        duct_z_clear_tail = round(tail_bb.ZMin - (zc + duct_r), 5)

                # Acoustic path check
                if cid == 'M3_SPH0644_F_Cu_TP':
                    acoustic_path_status = 'BLOCKED_BY_SOLID_APG'
                elif cid == 'M4_SPH0644_B_Cu_EAR_ECN':
                    acoustic_path_status = 'CLEAR_INWARD_REQUIRES_INNER_COVER_PORT_AND_BCU_PASSIVE_ECN'
                elif duct_hits:
                    acoustic_path_status = 'COLLISION_INWARD_DUCT'
                else:
                    acoustic_path_status = 'CLEAR_INWARD_DUCT'

                mech_ok = (
                    (len(pkg_hits) == 0)
                    and (len(duct_hits) == 0)
                    and (isinstance(signed_apg, str) or signed_apg > 0.0)
                    and (isinstance(signed_wall, str) or signed_wall > 0.0)
                    and (isinstance(signed_inward, str) or signed_inward > 0.0)
                    and acoustic_path_status != 'BLOCKED_BY_SOLID_APG'
                )
                rows_out.append(dict(
                    candidate=cid,
                    mpn=mpn,
                    mic=mic_uid,
                    side=hand,
                    mount_layer=side_cu,
                    port_type=ptype,
                    mode=mode,
                    center_Y=round(Y, 3),
                    center_Z=round(Z, 3),
                    stack_H_mm=round(H + st, 4),
                    signed_APG_mm=signed_apg,
                    signed_outer_wall_mm=signed_wall,
                    signed_inward_liner_mm=signed_inward,
                    duct_Z_clear_to_TAIL_FPC_mm=duct_z_clear_tail,
                    pkg_collisions_mm3=pkg_hits,
                    duct_collisions_mm3=duct_hits,
                    acoustic_path_status=acoustic_path_status,
                    cad_3d_screen='PASS_CAD_ECN_CANDIDATE' if mech_ok else 'FAIL',
                    notes=notes,
                ))

            # Save representative worst-case section solids into MicSection10.FCStd for M0, M2, M4
            if cid in ('M0_DMM4026_F_Cu_BASE', 'M2_SPW0690_F_Cu_BP_ZOFF', 'M4_SPH0644_B_Cu_EAR_ECN'):
                H_w, st_w = hn + ht, 0.12
                L_w, W_w = bl + 0.2, bw + 0.2
                tag = f'{hand}_{cid[:2]}'
                if side_cu == 'F.Cu':
                    x0 = X_fcu + sg * st_w - (H_w if sg < 0 else 0.0)
                else:
                    x0 = X_bcu - sg * st_w - (H_w if sg > 0 else 0.0)
                add_shape(f'{tag}_PkgWorst', Part.makeBox(H_w, L_w, W_w, V(x0, Y - L_w/2, Z - W_w/2)))
                if duct_r > 0:
                    zc = Z + (duct_zoff if sg > 0 else -duct_zoff)
                    add_shape(f'{tag}_Duct', Part.makeCylinder(duct_r, 2.2, V(X_bcu - sg * 2.2, Y + 1.0, zc), axis_out))
        # Also add local slices of PCB, APG, Wall, Inner_Cover, TAIL_FPC (R)
        cut = Part.makeBox(9.0, 16.0, 8.0, V((X_fcu + X_bcu)/2 - 4.5, Y0 - 5.0, Z0 - 4.0))
        for nm, shp in [('PCB', solids[f'PCB{i}']), ('APG', apg), ('OuterWall', wall), ('InnerCover', inner), ('SkinLiner', liner)] + ([('TailFPC', solids['REF_TAIL_FPC_10P_R'])] if sg > 0 else []):
            inter = shp.common(cut)
            if not inter.isNull() and inter.Volume > 1e-7:
                add_shape(f'{hand}_{nm}', inter)

    sec_doc.recompute()
    assert all(o.Shape.isValid() and o.Shape.Volume > 0 for o in sec_doc.Objects)
    out_fc = str(B / 'iso/MicSection10.FCStd')
    sec_doc.saveAs(out_fc)
    n_objs = len(sec_doc.Objects)
    App.closeDocument(sec_doc.Name)
    # Reload check
    chk = App.openDocument(out_fc)
    assert len(chk.Objects) == n_objs and all(o.Shape.isValid() for o in chk.Objects)
    App.closeDocument(chk.Name)
    App.closeDocument(doc.Name)

    table('ce10/t05_cad_clearances.csv', rows_out)
    dump('ce10/t05_cad_summary.json', dict(
        freecad_version=App.Version()[:3],
        occ_version=Part.OCC_VERSION,
        source_cad=dict(path='mechanical/HALO.FCStd', sha256=sha((D / 'mechanical/HALO.FCStd').read_bytes()), native_solids=len(solids)),
        output_fcstd=dict(path='ce10/iso/MicSection10.FCStd', objects=n_objs, reload_valid=True, sha256=sha(Path(out_fc).read_bytes())),
        row_count=len(rows_out),
        worst_120um_summary=[
            dict(candidate=r['candidate'], side=r['side'], signed_APG_mm=r['signed_APG_mm'], signed_inward_liner_mm=r['signed_inward_liner_mm'], duct_hits=r['duct_collisions_mm3'], pkg_hits=r['pkg_collisions_mm3'], acoustic=r['acoustic_path_status'], screen=r['cad_3d_screen'])
            for r in rows_out if r['mode'] == 'worst_120um'
        ],
    ))
    print('T05 CAD COMPLETE | objects:', n_objs, '| rows:', len(rows_out))
    for r in rows_out:
        if r['mode'] == 'worst_120um':
            print(r['side'], r['candidate'], 'APG:', r['signed_APG_mm'], 'IN:', r['signed_inward_liner_mm'], 'pkg_hit:', r['pkg_collisions_mm3'], 'duct_hit:', r['duct_collisions_mm3'], '->', r['cad_3d_screen'])

if __name__ == '__main__':
    main()
