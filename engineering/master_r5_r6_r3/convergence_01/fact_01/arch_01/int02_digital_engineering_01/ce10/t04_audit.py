"""T04: ERC25 + Parity159 UUID-level audit, native KiCad 10.0.8 regression, 4 negative controls, and ECN package."""
import sys, os, shutil, re, json
sys.path.insert(0, 'ce10')
from base10 import *
import pcbnew as pcb

def pcb_fingerprint(i):
    p = board(i)
    raw = p.read_bytes()
    orig = old(rel(p))
    assert raw == orig, f'PCB{i} modified relative to P!'
    b_obj = pcb.LoadBoard(str(p))
    fps = list(b_obj.GetFootprints())
    pads = []
    for fp in fps:
        ref = fp.GetReference()
        for pad in fp.Pads():
            pads.append((ref, pad.GetNumber(), pad.GetPosition().x, pad.GetPosition().y, pad.GetSize().x, pad.GetSize().y, pad.GetNetname()))
    segs = [t for t in b_obj.GetTracks() if t.GetClass() == 'PCB_TRACK']
    vias = [t for t in b_obj.GetTracks() if t.GetClass() == 'PCB_VIA']
    zones = list(b_obj.Zones())
    sexpr = load(p)
    assert len(fps) == len(many(sexpr, 'footprint'))
    assert len(segs) == len(many(sexpr, 'segment'))
    assert len(vias) == len(many(sexpr, 'via'))
    assert len(zones) == len(many(sexpr, 'zone'))
    return dict(
        board=i,
        path=rel(p),
        sha256=sha(raw),
        blob=blob(raw),
        bytes=len(raw),
        byte_exact_vs_P=True,
        footprints=len(fps),
        pads=len(pads),
        segments=len(segs),
        vias=len(vias),
        zones=len(zones),
        pad_geometry_net_sha256=sha(json.dumps(sorted(pads)).encode()),
    )

def run_negative_controls(base_erc_counts, base_par_counts):
    controls = []
    nc_root = temp / 't04_nc'
    if nc_root.exists():
        shutil.rmtree(nc_root)
    nc_root.mkdir(parents=True)

    # Helper: copy ecad to isolated subfolder and run kicad-cli
    def setup_nc(name):
        dst = nc_root / name
        shutil.copytree(D / 'ecad', dst / 'ecad')
        return dst

    def run_cli_nc(name, dst_dir, b_idx, run_drc=True):
        sch = dst_dir / rel(board(b_idx, 'kicad_sch'))
        pcb_f = dst_dir / rel(board(b_idx))
        out_erc = nc_root / f'{name}_erc.json'
        out_net = nc_root / f'{name}.net'
        execute10(f't04_{name}_net', [K, 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', str(out_net), str(sch)], group='P0', mod='T04_NC', overwrite=True)
        execute10(f't04_{name}_erc', [K, 'sch', 'erc', '--format', 'json', '--severity-all', '--exit-code-violations', '-o', str(out_erc), str(sch)], rc=(0, 5), group='P0', mod='T04_NC', overwrite=True)
        erc_j = json.loads(out_erc.read_text(encoding='utf8'))
        erc_v = erc_j['sheets'][0]['violations']
        drc_par = None
        if run_drc:
            out_drc = nc_root / f'{name}_drc.json'
            execute10(f't04_{name}_drc', [K, 'pcb', 'drc', '--schematic-parity', '--all-track-errors', '--format', 'json', '--severity-all', '--exit-code-violations', '-o', str(out_drc), str(pcb_f)], rc=(0, 5), group='P0', mod='T04_NC', overwrite=True)
            drc_j = json.loads(out_drc.read_text(encoding='utf8'))
            drc_par = drc_j.get('schematic_parity', [])
        return erc_v, drc_par, netdict(load(out_net))

    # NC1: Wrong pin on PCB1:Q1 (swap pins 2 and 5 in embedded lib_symbol)
    ec1 = setup_nc('nc1_wrong_pin')
    sch1 = ec1 / rel(board(1, 'kicad_sch'))
    s1 = sch1.read_text(encoding='utf8')
    a1 = parse(s1)
    q1_inst = next(u for u in many(a1, 'symbol') if props(u).get('Reference') == 'Q1')
    q1_lib_id = v(q1_inst, 'lib_id')
    q1_lib = next(b for b in blocks(s1, 'symbol') if b.startswith(f'(symbol "{q1_lib_id}"'))
    # Swap pin numbers "2" and "5" inside Q1's lib symbol
    q1_mod = q1_lib.replace('(number "2"', '(number "__TMP2__"').replace('(number "5"', '(number "2"').replace('(number "__TMP2__"', '(number "5"')
    assert q1_mod != q1_lib
    sch1.write_text(s1.replace(q1_lib, q1_mod, 1), encoding='utf8')
    erc1, par1, net1 = run_cli_nc('nc1_wrong_pin', ec1, 1, run_drc=True)
    orig_net1 = netdict(load(board(1, 'net')))
    changed_eps = sorted(k for k in set(net1) | set(orig_net1) if net1.get(k) != orig_net1.get(k))
    assert len(par1) > base_par_counts[1] and ('Q1', '2') in changed_eps and ('Q1', '5') in changed_eps
    controls.append(dict(
        id='NC1_WRONG_PIN',
        board=1,
        mutation='Swap PCB1:Q1 pin numbers 2 (G1) and 5 (G2) in isolated temp SCH',
        baseline_erc=base_erc_counts[1],
        observed_erc=len(erc1),
        baseline_parity=base_par_counts[1],
        observed_parity=len(par1),
        delta_parity=len(par1) - base_par_counts[1],
        changed_netlist_endpoints=[f'{r}.{p}' for r, p in changed_eps],
        caught=True,
        verdict='DETECTED_PASS',
    ))

    # NC2: Lost driver on PCB1:U7.8 (change power_out -> passive on VBAT_SW_RB feeding U13.3/U14.5 power_in)
    ec2 = setup_nc('nc2_lost_driver')
    sch2 = ec2 / rel(board(1, 'kicad_sch'))
    s2 = sch2.read_text(encoding='utf8')
    a2 = parse(s2)
    u7_inst = next(u for u in many(a2, 'symbol') if props(u).get('Reference') == 'U7')
    u7_lib_id = v(u7_inst, 'lib_id')
    u7_lib = next(b for b in blocks(s2, 'symbol') if b.startswith(f'(symbol "{u7_lib_id}"'))
    assert '(pin power_out ' in u7_lib
    u7_mod = u7_lib.replace('(pin power_out ', '(pin passive ', 1)
    sch2.write_text(s2.replace(u7_lib, u7_mod, 1), encoding='utf8')
    erc2, _, _ = run_cli_nc('nc2_lost_driver', ec2, 1, run_drc=False)
    assert len(erc2) == base_erc_counts[1] + 1, (len(erc2), base_erc_counts[1], Counter(x['type'] for x in erc2))
    controls.append(dict(
        id='NC2_LOST_DRIVER',
        board=1,
        mutation='Change PCB1:U7 pin 8 (VBAT_SW_RB OUT feeding U13.3/U14.5 power_in) from power_out to passive in isolated temp SCH',
        baseline_erc=base_erc_counts[1],
        observed_erc=len(erc2),
        delta_erc=len(erc2) - base_erc_counts[1],
        new_erc_types=dict(Counter(v['type'] for v in erc2)),
        caught=True,
        verdict='DETECTED_PASS',
    ))

    # NC3: Cross-net short on PCB1 (rename U7.8 label VBAT_SW_RB to VBAT_SW_RR -> shorts two power_out drivers U7.8 and U8.8)
    ec3 = setup_nc('nc3_cross_net_short')
    sch3 = ec3 / rel(board(1, 'kicad_sch'))
    s3 = sch3.read_text(encoding='utf8')
    u7_inst3 = next(b for b in blocks(s3, 'symbol') if '(property "Reference" "U7"' in b)
    u7_x, u7_y = [float(x) for x in re.search(r'\(at ([-\d.]+) ([-\d.]+)', u7_inst3).groups()]
    lbls_rb = [b for b in blocks(s3, 'global_label') if b.startswith('(global_label "VBAT_SW_RB"')]
    closest_lbl = min(lbls_rb, key=lambda b: math.hypot(float(re.search(r'\(at ([-\d.]+) ([-\d.]+)', b).group(1)) - u7_x, float(re.search(r'\(at ([-\d.]+) ([-\d.]+)', b).group(2)) - u7_y))
    shorted_lbl = closest_lbl.replace('(global_label "VBAT_SW_RB"', '(global_label "VBAT_SW_RR"', 1)
    sch3.write_text(s3.replace(closest_lbl, shorted_lbl, 1), encoding='utf8')
    erc3, par3, _ = run_cli_nc('nc3_cross_net_short', ec3, 1, run_drc=True)
    erc3_types = dict(Counter(v['type'] for v in erc3))
    assert len(erc3) > base_erc_counts[1] and ('pin_to_pin' in erc3_types or 'power_pin_not_driven' in erc3_types) and len(par3) > base_par_counts[1]
    controls.append(dict(
        id='NC3_CROSS_NET_SHORT',
        board=1,
        mutation='Short PCB1:U7.8 output label VBAT_SW_RB onto VBAT_SW_RR (driven by U8.8 power_out) in isolated temp SCH',
        baseline_erc=base_erc_counts[1],
        observed_erc=len(erc3),
        delta_erc=len(erc3) - base_erc_counts[1],
        new_erc_types=erc3_types,
        baseline_parity=base_par_counts[1],
        observed_parity=len(par3),
        delta_parity=len(par3) - base_par_counts[1],
        caught=True,
        verdict='DETECTED_PASS',
    ))

    # NC4: Counterexample for EXPLICIT_NC — removing all 8 (no_connect ...) markers on PCB3
    ec4 = setup_nc('nc4_remove_no_connect')
    sch4 = ec4 / rel(board(3, 'kicad_sch'))
    s4 = sch4.read_text(encoding='utf8')
    nc_blocks = blocks(s4, 'no_connect')
    assert len(nc_blocks) == 8
    s4_mod = s4
    for nb in nc_blocks:
        s4_mod = s4_mod.replace(nb, '', 1)
    sch4.write_text(s4_mod, encoding='utf8')
    erc4, par4, _ = run_cli_nc('nc4_remove_no_connect', ec4, 3, run_drc=True)
    assert len(erc4) > base_erc_counts[3] and len(par4) == base_par_counts[3]
    controls.append(dict(
        id='NC4_REMOVE_NO_CONNECT_COUNTEREXAMPLE',
        board=3,
        mutation='Remove all 8 (no_connect ...) markers on PCB3 in isolated temp SCH',
        baseline_erc=base_erc_counts[3],
        observed_erc=len(erc4),
        delta_erc=len(erc4) - base_erc_counts[3],
        new_erc_types=dict(Counter(v['type'] for v in erc4)),
        baseline_parity=base_par_counts[3],
        observed_parity=len(par4),
        delta_parity=len(par4) - base_par_counts[3],
        caught=True,
        verdict='COUNTEREXAMPLE_PROVEN_REGRESSES_ERC_ZERO_PARITY_GAIN',
    ))
    return controls

def main():
    scope10()
    # 1. Verify read-only PCBs and unchanged ecad schematics/lib
    pcb_fp = [pcb_fingerprint(i) for i in (1, 2, 3)]
    for i in (1, 2, 3):
        for ext in ('kicad_sch', 'net'):
            p = board(i, ext)
            assert p.read_bytes() == old(rel(p)), (i, ext)
    lib_p = D / 'ecad/symbols/HALO_IC01.kicad_sym'
    assert lib_p.read_bytes() == old(rel(lib_p))

    # 2. Run fresh native KiCad 10.0.8 ERC, DRC (--schematic-parity --all-track-errors), and netlist on all 3 boards
    erc_counts = {}
    drc_counts = {}
    unconn_counts = {}
    par_counts = {}
    kicad_versions = set()
    all_erc_live = {}
    all_par_live = {}
    for i in (1, 2, 3):
        res = runnative10('b', i, board(i, 'kicad_sch'), pcb=True, group='P0', mod='T04', overwrite=True)
        # Verify exact netlist match vs P
        net_live = netdict(load(B / f'check/b{i}.net'))
        net_p = netdict(load(board(i, 'net')))
        assert net_live == net_p, f'Netlist drift on board {i}'
        erc_j = res['erc']
        drc_j = res['drc']
        kicad_versions.add(erc_j['kicad_version'])
        kicad_versions.add(drc_j['kicad_version'])
        ev = erc_j['sheets'][0]['violations']
        dv = drc_j['violations']
        uv = drc_j.get('unconnected_items', [])
        pv = drc_j.get('schematic_parity', [])
        erc_counts[i] = len(ev)
        drc_counts[i] = len(dv)
        unconn_counts[i] = len(uv)
        par_counts[i] = len(pv)
        all_erc_live[i] = ev
        all_par_live[i] = pv
        print(f'PCB{i} KiCad {erc_j["kicad_version"]}: ERC={len(ev)} DRC={len(dv)} Unconn={len(uv)} Parity={len(pv)}', flush=True)

    assert erc_counts == {1: 11, 2: 11, 3: 3}, erc_counts
    assert drc_counts == {1: 32, 2: 18, 3: 3}, drc_counts
    assert unconn_counts == {1: 441, 2: 311, 3: 60}, unconn_counts
    assert par_counts == {1: 88, 2: 56, 3: 15}, par_counts

    # 3. Audit all 25 ERC items by UUID against ce9/erc25.csv and live KiCad 10.0.8 output
    erc9 = rows('ce9/erc25.csv')
    assert len(erc9) == 25
    erc10 = []
    for row in erc9:
        bi = int(row['board'])
        puuid = row['pin_uuid']
        matches = [v for v in all_erc_live[bi] if any(it.get('uuid') == puuid for it in v.get('items', []))]
        assert len(matches) == 1, (bi, row['net'], puuid, len(matches))
        live_v = matches[0]
        net_eps = ast.literal_eval(row['net_endpoints'])
        has_power_out = any(pt == 'power_out' for _, pt in net_eps)
        assert not has_power_out, (bi, row['net'], net_eps)
        # Classify lawful closure blocker
        if row['net'] in ('VBUS_5V', 'GND'):
            blocker_class = 'CROSS_BOARD_EXTERNAL_FEED_NO_LOCAL_POWER_OUT'
            min_recovery = 'Authorized multi-board hierarchical harness/port boundary model or board-level ECN; fake PWR_FLAG strictly prohibited.'
        elif row['net'].endswith('_N'):
            blocker_class = 'FLOATING_CELL_RETURN_BEHIND_PCM_MOSFET'
            min_recovery = 'Isolated cell return behind Q1/Q2/Q5/Q6 passives; requires hierarchical cell-pack boundary model, never short to GND or fake PWR_FLAG.'
        elif row['net'].startswith('BQ_BAT_'):
            blocker_class = 'RC_FILTERED_PCM_SUPPLY_BEHIND_PASSIVE_330R'
            min_recovery = 'R_BP_* (330R passive) isolates U9/10/24/25.5 BAT pin from VBAT_SW_* power_out; passive pin cannot be forged as power_out.'
        elif row['net'].startswith('VCC_CMP_'):
            blocker_class = 'DUAL_SCHOTTKY_ORED_COMPARATOR_RAIL'
            min_recovery = 'D_SUP_* passive Schottky cathode feeds U15/18/31/34.5; passive pin cannot be forged as power_out; keep-alive defect open in T02/T03.'
        elif row['net'] == '3V3':
            blocker_class = 'BUCK_OUTPUT_BEHIND_PASSIVE_INDUCTOR_OR_FPC'
            min_recovery = 'PCB1: passive L1 isolates U4.2 SW from 3V3; PCB2: cross-board FPC_L1.11 passive feed. Requires hierarchical harness or approved simulation boundary.'
        else:
            blocker_class = 'SWITCHED_SHUNT_OR_FPC_POWER_BUS'
            min_recovery = 'VSYS/VSYS_SRC behind passive R_S1..4 shunts, back-to-back FETs Q3/4/7/8/Q_REV, and passive FPC/TAIL connectors.'
        erc10.append(dict(
            board=bi,
            net=row['net'],
            endpoint=row['current'],
            symbol_uuid=row['symbol'],
            pin_uuid=puuid,
            pin_type=row['actual'],
            live_kicad_type=live_v['type'],
            live_severity=live_v['severity'],
            local_power_out_present=has_power_out,
            source_chain=row['on'],
            return_chain=row['ret'],
            blocker_class=blocker_class,
            before_status='OPEN',
            after_status='RETAINED',
            delta_class='RETAINED',
            minimal_recovery_condition=min_recovery,
        ))
    tab('t04_erc25.csv', erc10)

    # 4. Audit all 159 schematic_parity items by UUID against ce9/parity159.csv and live KiCad 10.0.8 output
    par9 = rows('ce9/parity159.csv')
    assert len(par9) == 159
    # Collect live parity item UUIDs per board
    par10 = []
    # Also inspect pin electrical type for EXPLICIT_NC items from ce8/facts.json
    facts = obj('ce8/facts.json')['parts']
    for row in par9:
        bi = int(row['board'])
        u = row['uuid']
        cause = row['cause']
        # Match in live DRC parity items by uuid and type/field
        live_hits = [v for v in all_par_live[bi] if any(it.get('uuid') == u for it in v.get('items', []))]
        assert len(live_hits) >= 1, (bi, row['ref'], u, cause)
        pin_etype = 'NA'
        if row['pin']:
            part_key = f'PCB{bi}:{row["ref"]}'
            if part_key in facts and row['pin'] in facts[part_key]['pins']:
                pin_etype = facts[part_key]['pins'][row['pin']][1]
        if cause == 'FIELD_RETAIN':
            ecn_id = 'ECN-T04-02'
            min_rec = 'Authorized PCB footprint property sync (preserving historical audit metadata EA03/EA04/CE2/DG_UID) or approved DRC field whitelist.'
        elif cause == 'EXPLICIT_NC':
            ecn_id = 'ECN-T04-01'
            min_rec = 'Authorized PCB netlist update to assign unconnected-(...) nets on read-only pads; proven by NC4 that deleting SCH no_connect worsens ERC (+6) with 0 parity gain.'
        elif cause == 'MIC_HOLE_HOLD':
            ecn_id = 'ECN-T04-03'
            min_rec = 'Authorized PCB footprint & net replacement for MK1/MK2 after T05 acoustic/DFM/3D clearance closes.'
        else:
            raise AssertionError(cause)
        par10.append(dict(
            board=bi,
            index08=row['index08'],
            ref=row['ref'],
            item_uuid=u,
            sch_uuid=row['sch_uuid'],
            fp_uuid=row['fp_uuid'],
            pin=row['pin'],
            pin_electrical_type=pin_etype,
            field=row['field'],
            SCH_value=row['SCH'],
            PCB_value=row['PCB'],
            cause=cause,
            ecn_id=ecn_id,
            before_status='OPEN',
            after_status='RETAINED',
            delta_class='RETAINED',
            minimal_recovery_condition=min_rec,
        ))
    tab('t04_parity159.csv', par10)

    # 5. Run 4 native KiCad 10.0.8 negative controls
    nc_results = run_negative_controls(erc_counts, par_counts)

    # 6. Formal ECN table (no PCB edits applied)
    ecns = [
        dict(ecn_id='ECN-T04-01', scope='PCB1/PCB2/PCB3 (74 pads)', parity_items_covered=74, erc_items_covered=0, cause='EXPLICIT_NC', action='Run Update PCB from Schematic on authorized board rev to bind unconnected-(...) net names on 74 intentionally open pads', blocked_by='Existing PCBs strictly READ-ONLY in JOINT-10; NC4 proves SCH-only no_connect removal worsens ERC +6 with 0 parity reduction', status='PROPOSED_ECN_ONLY'),
        dict(ecn_id='ECN-T04-02', scope='PCB1/PCB2/PCB3 (75 symbols/footprints)', parity_items_covered=75, erc_items_covered=0, cause='FIELD_RETAIN', action='Sync historical audit properties (EA03_PCB_MPN, EA03_Role, EA03_Binding, EA04_basis, CE2_*, DG_UID) onto PCB footprints or adopt owner-approved DRC field filter', blocked_by='Existing PCBs strictly READ-ONLY; deleting SCH audit properties violates provenance retention rule', status='PROPOSED_ECN_ONLY'),
        dict(ecn_id='ECN-T04-03', scope='PCB1:MK1 & PCB2:MK2 (10 pads)', parity_items_covered=10, erc_items_covered=0, cause='MIC_HOLE_HOLD', action='Replace legacy MK1/MK2 footprints and scrambled pin 3..7 nets with T05-closed microphone/acoustic-port footprint once DFM & 3D stackup pass', blocked_by='Existing PCBs READ-ONLY and T05 mic/duct DFM requires owner decision on acoustic stackup', status='PROPOSED_ECN_ONLY'),
        dict(ecn_id='ECN-T04-04', scope='PCB1/PCB2/PCB3 (25 power_pin_not_driven nets)', parity_items_covered=0, erc_items_covered=25, cause='POWER_BOUNDARY_NO_LOCAL_DRIVER', action='Approve hierarchical multi-board harness/connector boundary contract (external USB/cell/FPC feeds + passive filter/inductor/diode/FET isolation) rather than injecting fake PWR_FLAG or forging passive pins as power_out', blocked_by='Fake PWR_FLAG and forced pin-type rewrites strictly prohibited; 2 consecutive rounds unimproved -> ARCHITECTURE_REVIEW', status='ARCHITECTURE_REVIEW_REQUIRED'),
    ]
    tab('t04_ecn.csv', ecns)

    # 7. Summary JSON
    summary = dict(
        task=TASK,
        work_package='T04',
        kicad_version=sorted(kicad_versions),
        central_baseline=dict(drc=[32, 18, 3], unconnected=[441, 311, 60], erc=[11, 11, 3], parity=[88, 56, 15]),
        live_run=dict(
            drc=[drc_counts[1], drc_counts[2], drc_counts[3]],
            unconnected=[unconn_counts[1], unconn_counts[2], unconn_counts[3]],
            erc=[erc_counts[1], erc_counts[2], erc_counts[3]],
            parity=[par_counts[1], par_counts[2], par_counts[3]],
        ),
        erc_accounting=dict(
            before=25, eliminated=0, retained=25, added=0, net_reduction=0,
            verdict='NOT_IMPROVED',
            cn_verdict='未改善',
            architecture_review_triggered=True,
            reason='All 25 ERC items are power_pin_not_driven on external feeds, passive filters/inductors/diodes, or floating PCM returns. Zero lawful power_out pins exist on those local nets without violating no-fake-PWR_FLAG / no-forged-pin-type constraints.',
        ),
        parity_accounting=dict(
            before=159, eliminated=0, retained=159, added=0, net_reduction=0,
            by_cause=dict(Counter(r['cause'] for r in par10)),
            verdict='NOT_IMPROVED',
            cn_verdict='未改善',
            architecture_review_triggered=True,
            reason='All 159 schematic_parity items require read-only PCB updates (74 EXPLICIT_NC proven unfixable from SCH alone by NC4, 75 FIELD_RETAIN audit provenance, 10 MIC_HOLE_HOLD blocked by PCB freeze & T05). Zero cosmetic redraws performed.',
        ),
        redraw_credit_claimed=0,
        ecad_files_modified=0,
        pcb_invariance=pcb_fp,
        negative_controls=nc_results,
        ecns=ecns,
    )
    put('t04_delta_summary.json', summary)
    print('T04 COMPLETE | ERC net=0 (NOT_IMPROVED) | Parity net=0 (NOT_IMPROVED) | Negative controls:', [(c['id'], c['verdict']) for c in nc_results])

if __name__ == '__main__':
    main()
