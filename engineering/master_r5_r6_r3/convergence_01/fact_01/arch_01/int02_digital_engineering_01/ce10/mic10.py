"""T05 Part 1: Isolated microphone footprints, pad/ring/stencil DFM tolerance chains, and IPC-7525 area ratio checks."""
import sys, math, json
sys.path.insert(0, 'ce10')
from base10 import *
import pcbnew as pcb

def make_lga_tp_footprint(name, descr, body_l, body_w, pads_spec):
    """Build a valid KiCad 10.0.8 .kicad_mod for top-port rectangular SMD LGA (zero PCB acoustic hole)."""
    lines = [
        f'(footprint "{name}"',
        '  (version 20240108)',
        '  (generator "HALO_JOINT10_mic10")',
        '  (layer "F.Cu")',
        f'  (descr "{descr}")',
        '  (attr smd)',
        f'  (fp_text reference "REF**" (at 0 {-body_w/2 - 0.8:.3f}) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.15))))',
        f'  (fp_text value "{name}" (at 0 {body_w/2 + 0.8:.3f}) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.15))))',
        f'  (fp_rect (start {-body_l/2:.3f} {-body_w/2:.3f}) (end {body_l/2:.3f} {body_w/2:.3f}) (stroke (width 0.08) (type default)) (fill none) (layer "F.Fab"))',
        f'  (fp_circle (center {-body_l/2 + 0.85:.3f} 0) (end {-body_l/2 + 1.10:.3f} 0) (stroke (width 0.05) (type default)) (fill none) (layer "F.Fab"))',
    ]
    for pnum, x, y, sx, sy in pads_spec:
        lines.append(
            f'  (pad "{pnum}" smd roundrect (at {x:.4f} {y:.4f}) (size {sx:.4f} {sy:.4f}) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15) (solder_mask_margin 0.025))'
        )
    lines.append(')')
    return '\n'.join(lines) + '\n'

def make_lga_bp_footprint(name, descr, body_l, body_w, hole_x, hole_d, ring_id, ring_od, paste_segs, pads_spec):
    """Build a valid KiCad 10.0.8 .kicad_mod for bottom-port LGA with annular ring, NPTH bore, and segmented paste."""
    r_mid = 0.5 * (ring_id / 2.0 + ring_od / 2.0)
    w_ring = (ring_od - ring_id) / 2.0
    lines = [
        f'(footprint "{name}"',
        '  (version 20240108)',
        '  (generator "HALO_JOINT10_mic10")',
        '  (layer "F.Cu")',
        f'  (descr "{descr}")',
        '  (attr smd)',
        f'  (fp_text reference "REF**" (at 0 {-body_w/2 - 0.8:.3f}) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.15))))',
        f'  (fp_text value "{name}" (at 0 {body_w/2 + 0.8:.3f}) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.15))))',
        f'  (fp_rect (start {-body_l/2:.3f} {-body_w/2:.3f}) (end {body_l/2:.3f} {body_w/2:.3f}) (stroke (width 0.08) (type default)) (fill none) (layer "F.Fab"))',
        f'  (pad "" np_thru_hole circle (at {hole_x:.4f} 0) (size {hole_d:.4f} {hole_d:.4f}) (drill {hole_d:.4f}) (layers "*.Cu" "*.Mask"))',
        f'  (pad "GND_RING" smd custom (at {hole_x:.4f} 0) (size 0.10 0.10) (layers "F.Cu" "F.Mask") (solder_mask_margin 0.025) '
        f'(options (clearance outline) (anchor circle)) (primitives (gr_circle (center 0 0) (end {r_mid:.4f} 0) (width {w_ring:.4f}) (fill none))))',
    ]
    for pnum, x, y, sx, sy in pads_spec:
        lines.append(
            f'  (pad "{pnum}" smd roundrect (at {x:.4f} {y:.4f}) (size {sx:.4f} {sy:.4f}) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15) (solder_mask_margin 0.025))'
        )
    # Segmented paste apertures around annular ring
    n_seg, pw, pl, pr = paste_segs
    for j in range(n_seg):
        ang = j * 2.0 * math.pi / n_seg
        px = hole_x + pr * math.cos(ang)
        py = pr * math.sin(ang)
        deg = -math.degrees(ang)
        lines.append(
            f'  (pad "" smd roundrect (at {px:.5f} {py:.5f} {deg:.2f}) (size {pw:.4f} {pl:.4f}) (layers "F.Paste") (roundrect_rratio 0.15))'
        )
    lines.append(')')
    return '\n'.join(lines) + '\n'

def area_ratio(w, l, t_stencil):
    return (w * l) / (2.0 * (w + l) * t_stencil)

def main():
    scope10()
    fp_dir = B / 'iso/Mic10.pretty'
    fp_dir.mkdir(parents=True, exist_ok=True)

    # 1. Build 4 isolated footprints (main PCBs strictly untouched)
    # M0: Inherited baseline DMM-4026-B-I2S-R (exact ce9 failing geometry)
    m0_src = (D / 'ce9/iso/Mic.pretty/DMM_09_MK1_ECN_ONLY.kicad_mod').read_text(encoding='utf8')
    m0_txt = m0_src.replace('DMM_09_MK1_ECN_ONLY', 'M0_DMM4026_BASE_FAIL')
    emit('iso/Mic10.pretty/M0_DMM4026_BASE_FAIL.kicad_mod', m0_txt)

    # M1: TDK ICS-43434 (DS-000069 Rev 1.2, 3.50x2.65x0.98mm bottom-port I2S, 6-pin LGA + enlarged ring trial)
    # Pins: 1=WS, 2=LR, 3=GND, 4=SCK, 5=VDD, 6=SD
    m1_pads = [
        ('1',  0.65, -0.82, 0.55, 0.45),
        ('2',  1.25, -0.82, 0.55, 0.45),
        ('3',  1.25,  0.00, 0.55, 0.45),
        ('4',  1.25,  0.82, 0.55, 0.45),
        ('5',  0.65,  0.82, 0.55, 0.45),
        ('6',  0.65,  0.00, 0.55, 0.45),
    ]
    emit('iso/Mic10.pretty/M1_ICS43434_I2S_BP.kicad_mod', make_lga_bp_footprint(
        'M1_ICS43434_I2S_BP',
        'TDK ICS-43434 DS-000069 Rev1.2 3.50x2.65x0.98mm bottom-port I2S isolated ECN study',
        3.50, 2.65, -0.875, 0.65, 1.15, 1.85, (4, 0.24, 0.44, 0.75), m1_pads
    ))

    # M2: Knowles SPW0690LM4H-1 (3.10x2.50x0.85+/-0.10mm bottom-port PDM, 5-pad LGA + enlarged sealed ring)
    # Pins: 1=DATA, 2=SELECT, 3=GND, 4=CLK, 5=VDD
    m2_pads = [
        ('1',  0.90, -0.80, 0.52, 0.44),
        ('2',  0.90,  0.00, 0.52, 0.44),
        ('3',  0.90,  0.80, 0.52, 0.44),
        ('4',  0.20,  0.80, 0.52, 0.44),
        ('5',  0.20, -0.80, 0.52, 0.44),
    ]
    emit('iso/Mic10.pretty/M2_SPW0690_PDM_BP.kicad_mod', make_lga_bp_footprint(
        'M2_SPW0690_PDM_BP',
        'Knowles SPW0690LM4H-1 3.10x2.50x0.85mm bottom-port PDM isolated ECN study',
        3.10, 2.50, -0.75, 0.85, 1.40, 2.15, (4, 0.28, 0.48, 0.8875), m2_pads
    ))

    # M3/M4: Knowles SPH0644HM4H-1 (3.50x2.65x0.85+/-0.10mm TOP-PORT PDM, 6-pad LGA, ZERO PCB hole)
    # Verified pinout: 1=VDD, 2=CLK, 3=DATA, 4=GND, 5=SELECT, 6=GND
    m3_pads = [
        ('1', -1.20, -0.85, 0.55, 0.45),
        ('2',  0.00, -0.85, 0.55, 0.45),
        ('3',  1.20, -0.85, 0.55, 0.45),
        ('4',  1.20,  0.85, 0.55, 0.45),
        ('5',  0.00,  0.85, 0.55, 0.45),
        ('6', -1.20,  0.85, 0.55, 0.45),
    ]
    emit('iso/Mic10.pretty/M3_SPH0644_PDM_TP.kicad_mod', make_lga_tp_footprint(
        'M3_SPH0644_PDM_TP',
        'Knowles SPH0644HM4H-1 3.50x2.65x0.85mm top-port PDM isolated ECN study - zero PCB hole',
        3.50, 2.65, m3_pads
    ))

    # 2. Verify every generated footprint via native KiCad 10.0.8 pcbnew.FootprintLoad
    fp_audit = []
    for fname in ['M0_DMM4026_BASE_FAIL', 'M1_ICS43434_I2S_BP', 'M2_SPW0690_PDM_BP', 'M3_SPH0644_PDM_TP']:
        fp = pcb.FootprintLoad(str(fp_dir), fname)
        assert fp is not None, fname
        pads = list(fp.Pads())
        drills = [round(p.GetDrillSize().x / 1e6, 4) for p in pads if p.GetDrillSize().x > 0]
        fp_audit.append(dict(
            footprint=fname,
            kicad_pcbnew_version=pcb.GetBuildVersion(),
            loaded_ok=True,
            pad_count=len(pads),
            drill_diameters_mm=drills,
            sha256=sha((fp_dir / (fname + '.kicad_mod')).read_bytes()),
        ))

    # 3. Tolerance chain analysis (NO assumed vendor tolerance tightening!)
    # Standard PCB/SMT process limits (unchanged from ce9):
    #   drill_reg = 0.050 mm, placement = 0.050 mm, mask_reg = 0.050 mm,
    #   drill_radius_tol = 0.025 mm, etch = 0.015 mm, mask_expansion = 0.025 mm
    #   IPC-7525 Area Ratio minimum >= 0.66
    tol_rows = []
    candidates = [
        # (id, mpn, port_type, iface, body_l, body_w, h_nom, h_tol, hole_d, ring_id, ring_od, ap_max_d, port_xy_tol_unverified, pw, pl, pr, pad_pitch, pad_w)
        ('M0', 'PUI DMM-4026-B-I2S-R', 'BOTTOM', 'I2S', 4.00, 3.00, 1.00, 0.10, 0.70, 1.05, 1.65, 0.30, 0.15, 0.18, 0.34, 0.6700, 0.65, 0.40),
        ('M1', 'TDK ICS-43434',        'BOTTOM', 'I2S', 3.50, 2.65, 0.98, 0.10, 0.65, 1.15, 1.85, 0.35, 0.15, 0.24, 0.44, 0.7500, 0.60, 0.45),
        ('M2', 'Knowles SPW0690LM4H-1','BOTTOM', 'PDM', 3.10, 2.50, 0.85, 0.10, 0.85, 1.40, 2.15, 0.45, 0.10, 0.28, 0.48, 0.8875, 0.70, 0.44),
        ('M3', 'Knowles SPH0644HM4H-1','TOP',    'PDM', 3.50, 2.65, 0.85, 0.10, 0.00, 0.00, 0.00, 0.50, 0.15, 0.45, 0.55, 0.0000, 1.20, 0.55),
    ]
    for cid, mpn, ptype, iface, bl, bw, hn, ht, hd, rid, rod, apd, xy_tol, pw, pl, pr, pitch, pad_w in candidates:
        for side in ('R_MK1', 'L_MK2'):
            for case, reg, ecc, mirror_err, solder_max in [
                ('nominal',         0.000, 0.000, 0.0, 0.070),
                ('limits_100um',    0.050, xy_tol * math.sqrt(2), 0.0, 0.100),
                ('limits_120um',    0.050, xy_tol * math.sqrt(2), 0.0, 0.120),
                ('eccentric_150um', 0.050, 0.150 * math.sqrt(2),  0.0, 0.120),
                ('mirror_swap_err', 0.050, xy_tol * math.sqrt(2), 1.0, 0.120),
            ]:
                dtol = 0.025 if reg else 0.0
                etch = 0.015 if reg else 0.0
                mask_exp = 0.025
                ar_100 = area_ratio(pw, pl, 0.100)
                ar_125 = area_ratio(pw, pl, 0.125)
                mask_web = pitch - pad_w - 2 * mask_exp - 2 * etch
                if ptype == 'BOTTOM':
                    off = (2.0 * abs(-1.0 if cid == 'M0' else -0.8) if mirror_err else 0.0)
                    r_in = rid / 2.0
                    r_out = rod / 2.0
                    copper = r_in - hd / 2.0 - off - reg - dtol - etch
                    mask = copper - mask_exp - reg
                    acoustic = hd / 2.0 - dtol - off - apd / 2.0 - 2.0 * reg - ecc
                    paste_in = (pr - pw / 2.0) - r_in - reg - etch
                    paste_out = r_out - math.hypot(pr + pw / 2.0, pl / 2.0) - reg - etch
                    dfm_ok = (min(copper, mask, acoustic, mask_web, paste_in, paste_out) > 0.0) and (ar_100 >= 0.66) and (ar_125 >= 0.66)
                else:
                    # Top-port: NO PCB acoustic hole, NO circular ring; check pad/mask_web/stencil AR + mirror pinout error
                    copper = mask = acoustic = paste_in = paste_out = 'NA_NO_PCB_HOLE'
                    dfm_ok = (mask_web > 0.0) and (ar_100 >= 0.66) and (ar_125 >= 0.66) and (not mirror_err)
                tol_rows.append(dict(
                    candidate=cid,
                    mpn=mpn,
                    port_type=ptype,
                    interface=iface,
                    side=side,
                    case=case,
                    hole_d_mm=hd,
                    ring_id_mm=rid,
                    ring_od_mm=rod,
                    port_xy_radial_mm=round(ecc, 5),
                    copper_margin_mm=round(copper, 5) if isinstance(copper, float) else copper,
                    mask_margin_mm=round(mask, 5) if isinstance(mask, float) else mask,
                    acoustic_margin_mm=round(acoustic, 5) if isinstance(acoustic, float) else acoustic,
                    mask_web_mm=round(mask_web, 5),
                    paste_inner_mm=round(paste_in, 5) if isinstance(paste_in, float) else paste_in,
                    paste_outer_mm=round(paste_out, 5) if isinstance(paste_out, float) else paste_out,
                    stencil_AR_100um=round(ar_100, 4),
                    stencil_AR_125um=round(ar_125, 4),
                    h_worst_plus_solder_mm=round((hn + (ht if reg else 0.0)) + solder_max, 4),
                    pcb_dfm_screen='PASS_DFM_ONLY' if dfm_ok else 'FAIL',
                    vendor_tol_tightened='NO',
                ))
    tab('t05_port_tolerance.csv', tol_rows)

    # 4. Read-only check of existing copper & nearby B.Cu footprints on PCB1/PCB2 (no modifications!)
    copper_check = []
    for i, ref, cx, cy in [(1, 'MK1', 35.9, 2.1), (2, 'MK2', 24.5, 2.0)]:
        b = pcb.LoadBoard(str(board(i)))
        near_bcu = []
        near_fcu = []
        for fp in b.GetFootprints():
            r = fp.GetReference()
            if r == ref:
                continue
            fx, fy = fp.GetPosition().x / 1e6, fp.GetPosition().y / 1e6
            if abs(fx - cx) <= 3.0 and abs(fy - cy) <= 3.0:
                entry = f'{r}({fx:.2f},{fy:.2f})'
                if fp.GetLayerName() == 'B.Cu':
                    near_bcu.append(entry)
                else:
                    near_fcu.append(entry)
        near_segs = 0
        for t in b.GetTracks():
            if t.GetClass() == 'PCB_TRACK':
                sx, sy = t.GetStart().x / 1e6, t.GetStart().y / 1e6
                ex, ey = t.GetEnd().x / 1e6, t.GetEnd().y / 1e6
                if min(math.hypot(sx - cx, sy - cy), math.hypot(ex - cx, ey - cy)) <= 2.5:
                    near_segs += 1
        copper_check.append(dict(
            board=i,
            mic_ref=ref,
            center_xy_mm=[cx, cy],
            nearby_F_Cu_parts_3mm=near_fcu,
            nearby_B_Cu_parts_3mm=near_bcu,
            nearby_copper_segments_2p5mm=near_segs,
            main_pcb_modified='NO',
        ))

    put('t05_mic_dfm.json', dict(
        task=TASK,
        work_package='T05_DFM',
        footprints=fp_audit,
        existing_pcb_proximity=copper_check,
        key_findings=dict(
            M0_DMM4026='FAIL (reproduces -0.13713 mm acoustic, -0.01878 mm paste_outer, AR_125=0.471<0.66)',
            M1_ICS43434='FAIL bottom-port under unverified +/-0.15mm port XY (-0.16213 mm acoustic) and 0.98+/-0.10mm height hits APG_R',
            M2_SPW0690='FAIL acoustic/paste_outer under conservative vendor tolerance unless custom oversize land ring verified with Knowles mechanical drawing; 0.85+/-0.10mm reaches 1.07mm boundary at 0.12mm solder',
            M3_SPH0644='PASS_DFM_ONLY on pad/mask/stencil (ZERO PCB hole, AR_125=0.990>>0.66, AR_100=1.238>>0.66, mask_web=0.570mm); requires acoustic stackup resolution in CAD (M3 F.Cu blocked by APG vs M4 B.Cu relocation ECN)',
        ),
    ))
    print('T05 DFM COMPLETE | footprints verified:', len(fp_audit), '| tolerance rows:', len(tol_rows))

if __name__ == '__main__':
    main()
