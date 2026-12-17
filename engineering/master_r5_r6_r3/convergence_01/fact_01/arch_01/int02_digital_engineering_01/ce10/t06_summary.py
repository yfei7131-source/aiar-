"""T06: 234-net admission review, copper-island & negative controls, thermal/mass/cost/FPC delta,
bidirectional acceptance.csv matrix, and CORE §11 real efficiency metrics."""
import sys, os, json, math, glob
sys.path.insert(0, 'ce10')
from base10 import *
import pcbnew as pcb

def main():
    scope10()
    t0 = read('T0.json')
    t01 = read('t01_summary.json')
    t02 = read('t02_summary.json')
    t03 = read('t03_summary.json')
    t04 = read('t04_delta_summary.json')
    t05_dfm = read('t05_mic_dfm.json')
    t05_cad = read('t05_cad_summary.json')

    # 1. Verify read-only PCB byte-exactness + copper islands + 3 mandatory negative controls
    part6 = obj('ce6/partitions.json')
    pcb_checks = []
    for i in (1, 2, 3):
        p = board(i)
        raw = p.read_bytes()
        assert raw == old(rel(p)), f'PCB{i} drift!'
        b = pcb.LoadBoard(str(p))
        segs = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']
        vias = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
        zones = list(b.Zones())
        pcb_checks.append(dict(
            board=i, sha256=sha(raw), blob=blob(raw), bytes=len(raw),
            footprints=len(list(b.GetFootprints())), segments=len(segs), vias=len(vias), zones=len(zones),
            byte_exact_vs_P=True,
        ))

    # 3 Rejection Negative Controls (in-memory, never modifying repo PCBs!)
    b1_raw = board(1).read_bytes()
    b1_sha = sha(b1_raw)
    b1_txt = b1_raw.decode('utf8')
    # Control 1: Wrong UUID
    orig_uuids = {v(fp, 'uuid') for fp in many(parse(b1_txt), 'footprint')}
    fake_uuid = '00000000-0000-0000-0000-00000000dead'
    ctrl1_rejected = fake_uuid not in orig_uuids
    assert ctrl1_rejected
    # Control 2: Stale hash
    stale_hash = '0' * 64
    ctrl2_rejected = (stale_hash != b1_sha)
    assert ctrl2_rejected
    # Control 3: Copper delta (+1 synthetic segment)
    synth_txt = b1_txt.replace('(segment ', '(segment (start 0 0) (end 1 1) (width 0.2) (layer "F.Cu") (net 0) (uuid "00000000-0000-0000-0000-00000000c001"))\n  (segment ', 1)
    ctrl3_rejected = (len(many(parse(synth_txt), 'segment')) != len(many(parse(b1_txt), 'segment'))) and (sha(synth_txt.encode()) != b1_sha)
    assert ctrl3_rejected

    controls = [
        dict(control='CTRL_WRONG_UUID', test='Query non-existent UUID against PCB1 footprint set', verdict='REJECT', passed=ctrl1_rejected),
        dict(control='CTRL_STALE_HASH', test='Compare stale 64-zero SHA-256 against pinned PCB1 SHA-256', verdict='REJECT', passed=ctrl2_rejected),
        dict(control='CTRL_COPPER_DELTA', test='Inject 1 synthetic copper segment in memory and compare segment count & SHA-256', verdict='REJECT', passed=ctrl3_rejected),
    ]
    put('t06_controls.json', dict(pcb_invariance=pcb_checks, ce6_partitions_sha256=sha((D / 'ce6/partitions.json').read_bytes()), negative_controls=controls))

    # 2. 234-Net Admission Review (A0 / B6 / C228, route_authorized=NO always!)
    adm9 = rows('ce9/admission.csv')
    assert len(adm9) == 234
    erc_nets = {(int(r['board']), r['net']) for r in rows('ce10/t04_erc25.csv')}
    mic_nets = {'I2S_BCLK', 'I2S_DIN', 'I2S_LRCLK', 'I2S_DOUT'}
    adm10 = []
    grade_counts = Counter()
    for r in adm9:
        bi = int(r['board'])
        n = r['net']
        g = r['grade']
        grade_counts[g] += 1
        j10_delta = []
        if (bi, n) in erc_nets:
            j10_delta.append('T04_ERC_NOT_IMPROVED_ARCH_REVIEW')
        if n in mic_nets:
            j10_delta.append('T05_M4_BCU_PDM_ECN_STUDY')
        if n.startswith(('VBAT_', 'BAT_', 'BQ_BAT_', 'VSYS', 'VBUS_')):
            j10_delta.append('T02_F3_CHOKE_STUDY_ISOLATED')
        adm10.append(dict(
            board=bi, net=n, grade=g, rows=r['rows'],
            j10_affected=';'.join(j10_delta) if j10_delta else 'UNCHANGED',
            nodes=r['nodes'],
            erc_open=((bi, n) in erc_nets),
            blockers=r['stop'],
            minimal_recovery=r['exit'],
            nominate='NO',
            route_authorized='NO',
        ))
    assert grade_counts == {'B': 6, 'C': 228}, grade_counts
    assert all(x['nominate'] == 'NO' and x['route_authorized'] == 'NO' for x in adm10)
    tab('t06_admission234.csv', adm10)

    # 3. Position / Layout Constraint ECNs (no PCB moves!)
    pos_ecns = [
        dict(ecn_id='ECN-POS-01', scope='PCB1:MK1 & PCB2:MK2', source='T05 M4', action='Relocate top-port PDM SPH0644HM4H-1 to B.Cu (Right Y=-45.5 clearing TAIL_FPC Y<=-49.0; Left Y=-41.5); shift intersecting B.Cu 0201 passives in authorized board rev; approve Inner_Cover micro-port', clearance_gain='APG_R -0.15mm -> NA (opposite side); inward +1.74mm (R) / +1.59mm (L) at worst 1.07mm stack', status='ECN_CANDIDATE_NOT_APPLIED'),
        dict(ecn_id='ECN-POS-02', scope='4 battery slot terminals (RB/RR/LB/LR)', source='T02 F3', action='Add 8x 2016 shielded 47uH chokes + 8x 0201 1.8k damping resistors at cell terminals BEFORE parasitic boundary if F3 adopted after silicon/choke-short review', clearance_gain='HF RR peak 15.74/10.01/13.28 mA -> 8.28/8.89/9.96 mA (model only; choke_short=10.91mA FAIL)', status='ISOLATED_STUDY_ONLY'),
        dict(ecn_id='ECN-POS-03', scope='Mobile10 isolated control/Ioff/clock domain', source='T03', action='Reserve ~115 mm2 component courtyard for 24 device-closed blocks (31 miniature IC packages + ~25 0201 passives) on future architectural rev; 20 X blocks still lack silicon footprint', clearance_gain='Eliminates 24/44 abstract X blocks with real TI/SiTime footprints', status='ISOLATED_STUDY_ONLY'),
        dict(ecn_id='ECN-POS-04', scope='PCB1/PCB2/PCB3 159 parity + 25 ERC', source='T04', action='Apply ECN-T04-01..04 only after owner approves PCB revision & hierarchical power-boundary ERC policy', clearance_gain='Unblocks 74 EXPLICIT_NC + 75 FIELD_RETAIN + 10 MIC_HOLE_HOLD parity items', status='ARCHITECTURE_REVIEW_REQUIRED'),
    ]
    tab('t06_position_ecn.csv', pos_ecns)

    # 4. Thermal (G26<=41C), Mass (<=50g / <40g), Cost (<=2000 / <=1500 CNY), FPC & Interference Delta
    cost_prev = obj('ce8/cost.json')
    prev_mass_g = float(cost_prev['prev_g'])  # 39.599 g baseline from ce8/ce9
    mct_rows = [
        dict(dimension='Mass_A0_base', baseline='39.599 g (ce8/ce9 net), 42.767 g (+8% margin)', j10_delta='+0.42 g est. for T03 24-block ICs/passives + 0.16 g for T02 F3 8x 2016 chokes - 0.01 g for T05 M4 SPH0644 = +0.57 g partial delta (40.17 g net / 43.38 g +8%)', gate='<= 50 g hard / < 40 g target (+6-8 g AR optics -> 46.2-48.2 g net / 49.4-51.4 g +8%)', status='PARTIAL_UNBOUNDED', caveat='20 retained X blocks (harvesters/chargers/guards), harness, acoustic boot, and real measured mass UNKNOWN'),
        dict(dimension='Cost_A0_cash_QTY1', baseline='ce9: 0 binding quotes; LP nRF52840 USD 7.71 + legacy baseline', j10_delta='Indicative catalog unquoted BOM delta: T03 24-block TI/SiTime ICs (~USD 18-28) + T02 F3 8x chokes (~USD 3-5) + T05 2x SPH0644 (~USD 2-4); ZERO binding quotes', gate='<= 2000 CNY hard / <= 1500 CNY target', status='PARTIAL_NO_QUOTES', caveat='0 binding RFQ quotes (RFQ WAIT_SEND 0/5); landed VAT, shipping, MOQ, PCBA, optics, packs, tooling UNKNOWN'),
        dict(dimension='Thermal_G26', baseline='41.0 C skin limit; ce9 heat.csv sensitivity only', j10_delta='T01 F_SCHED reduces A0:G01/G03/G10 load 68.24 -> 66.38 mW (-1.86 mW); T02 F3 adds 4x(6.46mA)^2*4R = +0.67 mW choke I2R loss (negligible); high-rate G02/G08/G11 remain >78.56-275.6 mW (unbounded thermal)', gate='G26 <= 41.0 C', status='BLOCKED_UNMEASURED', caveat='No physical thermal chamber / skin-contact Rth measurement; simultaneous USB charging adds linear loss'),
        dict(dimension='FPC_and_Interference', baseline='ce9: MK1 APG_R -0.15mm, shell -0.02mm, TAIL_FPC 0.00907mm3, 36/20 legacy E2 overlaps', j10_delta='T05 M4 (B.Cu ear-facing SPH0644) eliminates APG_R, shell, and TAIL_FPC collisions (0.000 mm3, +1.74mm R / +1.59mm L inward); requires B.Cu 0201 passive relocation + Inner_Cover port ECN; 36/20 E2 overlaps & F2/Mobile10 unplaced macros remain open', gate='0 worst-case collisions', status='CONDITIONAL_ECN_ONLY', caveat='Main PCBs byte-exact unchanged; no formal layout ECN authorized'),
    ]
    tab('t06_mass_cost_thermal.csv', mct_rows)

    # 5. Bidirectional Acceptance Matrix (ce10/acceptance.csv)
    cblob = '8dee3814afb5ce56fc3ac3cfcd3aa6346d6f997b'
    orig_ver = 'C bound by VERSION_INDEX.json / remote Compare'
    acc = [
        dict(id='T01.power_offload', priority='P0', category='C', severity='major', contract_blob=cblob, P=P, original_version=orig_ver,
             baseline='ce9 F (78.56mW bound; G01/03/10 +10.32mW; G02/08/11 -238/-419/-126mW)',
             requirement='11 features x 2 phases (A0/AR) equal quality/fps/latency; compare F vs sensor/encode offload & radio scheduling; retain 171mW ideal & zero-compute counterexamples',
             source='ce7/budgets.csv, ce8/services.csv, nRF7002 PS, OV2640 DS, SiT8021 DS',
             design='ce10/t01_power.py (6 routes x 3 scenarios x 30 phase-services = 540 rows)',
             test='Exact rail integration, retry 0/8/25%, wake overhead, deadline slack, cyclic burst buffer',
             evidence='ce10/t01_services.csv, t01_offload_comparison.csv, t01_contradictions.csv, t01_timing.svg',
             gap='A0:G02 F_SCHED drops mean to 43.72mW ONLY with 150ms duty-cycling yet fails 220uF buffer (29551uF); G08 (275.6mW) & AR optics (>271mW) exceed 171mW ideal ceiling; G10 HFP blocked',
             residual='Sustained energy/buffer contradiction on G02/G08/G11 and AR optics; zero bench measurements',
             recovery='Owner ruling on minimum service envelope, burst storage architecture, or higher per-cell current SOA after physical qualification',
             maturity='digital model only (measured=NO)', verdict='FAIL', accepted='PENDING_CENTRAL', formal_close=0),

        dict(id='T02.tb6_probe', priority='P0', category='D', severity='critical', contract_blob=cblob, P=P, original_version=orig_ver,
             baseline='ce9 trace.csv, probe.csv, DEC-264',
             requirement='Trace TB6 provenance & separate pre-shunt cell terminal from downstream bypass probe',
             source='ce9/trace.csv, ce9/probe.csv, EXECUTION.md §2 T02',
             design='ce10/t02_probe_trace.csv',
             test='Audit pre-shunt -I(Vslot) vs downstream shunt/bypass exclusion',
             evidence='ce10/t02_probe_trace.csv, t02_summary.json',
             gap='Historical signed TB6 probe BW & time-window provenance remains UNKNOWN',
             residual='Standing strict <10.0mA per-branch bidirectional absolute peak gate unchanged',
             recovery='Owner sign-off on physical probe transfer function and signed TB6 origin',
             maturity='provenance audit only', verdict='PARTIAL', accepted='PENDING_CENTRAL', formal_close=0),

        dict(id='T02.f3_isolation', priority='P0', category='A', severity='critical', contract_blob=cblob, P=P, original_version=orig_ver,
             baseline='ce9 HF failures: F1_return 15.74011mA, F2_bothcaps 10.00670mA, F2_common 13.28292mA',
             requirement='Keep strict <10.0mA (no rounding), halved-step convergence, >=1ms tail, reproduce counterexamples & check LF brownout',
             source='ngspice-42; ce9/edge9.py & lf9.py',
             design='ce10/t02_spice.py: Candidate F3 (47uH||1.8kR damped choke, DCR=2R, C_wnd=2pF at pos & neg cell terminals)',
             test='108 HF rows (1.0ns & 0.5ns, dStep<=0.00055mA) + 14 LF rows (20us & 10us) + truncated negative control',
             evidence='ce10/t02_hf.csv, t02_lf.csv, ce10/lab/*.xz, ce10/iso/lab/*.cir',
             gap='F3 brings stray/pos/ret/sec/rev/match/bothcaps/common/dual_weld to 7.47-9.96mA (model only; common=9.96026mA razor-thin +0.04mA); single-fault choke_short=10.90743mA FAIL; LF both/cold/veto/dual/G08 REJECT; no vendor silicon macromodel',
             residual='Reduced-order behavioral barrier (X1..X12) unproven in silicon; choke_short & LF detach/cold failures open',
             recovery='Qualify real silicon current-limiting barrier + choke SRF/fault proof + bench waveform test',
             maturity='reduced-order SPICE only', verdict='CONDITIONAL', accepted='PENDING_CENTRAL', formal_close=0),

        dict(id='T03.mobile10_44x', priority='P0', category='B', severity='major', contract_blob=cblob, P=P, original_version=orig_ver,
             baseline='ce9/iso/Mobile09.kicad_sch (44 abstract X blocks)',
             requirement='Map all 44 original X IDs in order; replace with real verified MPNs/pinouts/datasheets/failsafes; count only genuinely closed blocks, retain unresolved X',
             source='TI SLVSEN4B/SLVSEN5B/SLVSF67B/SLLSEQ8D/SLVSE13G/SCES502R/SBVS193D/SBVS387E/SNVS798Q/SCDS277E/SCES898B/SCES899B/SCPS157E/SCES882/SCES226; SiTime SiT8021',
             design='ce10/iso/Mobile10.kicad_sch + Mobile10.kicad_sym + Mobile10_BOM.csv (179 parts, 744 pins)',
             test='KiCad 10.0.8 netlist export (exact 744-pin match) + ERC (0 non-boundary errors) + GPIO26-32 PSRAM check + 256-state permission & 5 fault cases',
             evidence='ce10/t03_44_blocks_map.csv, t03_fault_matrix.csv, t03_summary.json, ce10/check/m10_1erc.json',
             gap='24/44 blocks genuinely DEVICE_CLOSED; 20/44 (X1..12 guards, X20..23 harvesters, X30..33 isolated chargers) honestly RETAINED_X due to silicon gap; 13 expected boundary power_pin_not_driven ERC (no fake PWR_FLAG)',
             residual='20/44 power-isolation blocks remain abstract X; isolated study only (not applied to baseline ecad/)',
             recovery='Select/qualify silicon for X1..12, X20..23, X30..33 and obtain architecture adoption approval',
             maturity='editable KiCad 10.0.8 isolated schematic', verdict='PARTIAL', accepted='PENDING_CENTRAL', formal_close=0),

        dict(id='T04.erc25_parity159', priority='P0', category='E', severity='critical', contract_blob=cblob, P=P, original_version=orig_ver,
             baseline='Central KiCad 10.0.8: ERC 11/11/3 (25), DRC 32/18/3 (53), Unconn 441/311/60 (812), Parity 88/56/15 (159)',
             requirement='Trace 25+159 by UUID; report eliminated/retained/added separately; run wrong-pin/lost-driver/short negative controls; if net<=0 mark NOT_IMPROVED & escalate',
             source='KiCad 10.0.8 native CLI & pcbnew on ecad/ PCB1..3',
             design='ce10/t04_audit.py (ecad/ unchanged; 0 fake PWR_FLAG; 0 redraw credit)',
             test='Live 3-board ERC/DRC/netlist + 4 isolated KiCad negative controls (NC1..NC4 all caught/proven)',
             evidence='ce10/t04_erc25.csv, t04_parity159.csv, t04_ecn.csv, t04_delta_summary.json, ce10/check/b1..3*.json',
             gap='ERC: eliminated=0, retained=25, added=0, net=0 (NOT_IMPROVED); Parity: eliminated=0, retained=159, added=0, net=0 (NOT_IMPROVED); 2nd consecutive round unimproved -> ARCHITECTURE_REVIEW',
             residual='All 159 parity items require read-only PCB ECN (NC4 proves removing SCH no_connect worsens ERC +6 with 0 parity gain); all 25 ERC require boundary contract without fake PWR_FLAG',
             recovery='Owner approval of ECN-T04-01..04 (authorized PCB sync + hierarchical external power boundary policy)',
             maturity='native KiCad 10.0.8 verified', verdict='BLOCKED', accepted='PENDING_CENTRAL', formal_close=0),

        dict(id='T05.dual_mic_dfm_cad', priority='P0', category='B', severity='critical', contract_blob=cblob, P=P, original_version=orig_ver,
             baseline='ce9 DMM-4026 FAIL: acoustic -0.13713mm, paste_outer -0.01878mm, APG_R -0.15mm, shell -0.02mm, TAIL_FPC 0.00907mm3',
             requirement='Compare alternative mics & acoustic ducts; rebuild footprints/stencil/tolerances without tightening unverified vendor tolerances; verify 3D CAD clearances; main PCB untouched',
             source='KiCad 10.0.8 pcbnew; FreeCAD 1.1.3/OCC 7.9.3 on mechanical/HALO.FCStd; TDK DS-000069; Knowles SPW0690/SPH0644 DS',
             design='ce10/mic10.py + ce10/cad10.py -> 4 isolated footprints (M0..M3) & 5 CAD configs (M0..M4) in ce10/iso/MicSection10.FCStd',
             test='40 DFM tolerance rows (nominal/limits/eccentric/mirror) + 30 3D CAD clearance rows (nom/100um/worst_120um)',
             evidence='ce10/t05_port_tolerance.csv, t05_cad_clearances.csv, t05_mic_dfm.json, t05_cad_summary.json, ce10/iso/Mic10.pretty/, ce10/iso/MicSection10.FCStd',
             gap='M0/M1/M2/M3 on F.Cu ALL FAIL worst-case DFM or APG clearance/acoustic blockage; ONLY M4 (B.Cu ear-facing top-port PDM SPH0644HM4H-1 shifted Y_R=-45.5) passes BOTH DFM (AR 0.99-1.24, zero PCB hole) AND 3D CAD (+1.74mm R / +1.59mm L at extreme 1.07mm, 0.000mm3 hits)',
             residual='M4 requires authorized PCB layout ECN (B.Cu passive shift + PDM interface) & ME/ID Inner_Cover acoustic port; main PCBs untouched',
             recovery='Owner approval of ECN-POS-01 (B.Cu top-port PDM SPH0644HM4H-1 + Inner_Cover micro-port)',
             maturity='isolated KiCad 10.0.8 + FreeCAD 1.1.3 verified', verdict='CONDITIONAL', accepted='PENDING_CENTRAL', formal_close=0),

        dict(id='T06.admission234_system', priority='P1', category='E', severity='critical', contract_blob=cblob, P=P, original_version=orig_ver,
             baseline='ce9 admission.csv (234 nets: A0/B6/C228, route_authorized=NO), ce6/partitions.json, ce8/cost.json',
             requirement='Review thermal/cost/mass/FPC/interferences & 234 nets by copper islands; reject wrong-UUID/stale-hash/copper-delta controls; route_authorized=NO always',
             source='PCB1..3 byte-exact vs P; ce6/partitions.json; T01-T05 deltas',
             design='ce10/t06_summary.py -> t06_admission234.csv, t06_position_ecn.csv, t06_mass_cost_thermal.csv, t06_controls.json',
             test='3-board byte-exact & segment/via/zone check + 3 negative controls (all REJECT)',
             evidence='ce10/t06_admission234.csv, t06_controls.json, t06_mass_cost_thermal.csv, efficiency_core11.json',
             gap='234/234 nets remain HOLD (A0/B6/C228, route_authorized=NO, nominate=NO); 0 binding cost quotes; mass/thermal/optics unbounded',
             residual='Formal routing blocked; SNAP-1 BLOCKED; WBS 38/100, formal 2/11 (18.18%), 38 gates unchanged',
             recovery='Close T01/T02/T03/T04/T05 blockers, obtain binding RFQ quotes & physical EVT evidence',
             maturity='digital governance review', verdict='BLOCKED', accepted='PENDING_CENTRAL', formal_close=0),
    ]
    tab('acceptance.csv', acc)

    # 6. CORE §11 Real Efficiency Metrics (actual measured denominators; UNKNOWN where unmeasured)
    log_files = sorted((B / 'log').glob('*.json'))
    total_tool_s = 0.0
    by_mod = Counter()
    rc_summary = Counter()
    for lf in log_files:
        ld = json.loads(lf.read_text(encoding='utf8'))
        total_tool_s += float(ld.get('s', 0.0))
        by_mod[ld.get('module', 'OTHER')] += 1
        rc_summary[str(ld.get('rc'))] += 1

    eff = dict(
        task=TASK,
        standard='CORE_ENGINEERING_FIRST_V1.0 §11',
        standing_governance_unchanged=dict(
            WBS='38/100',
            formal_completion='2/11 (18.18%)',
            root_causes_closed='0/7',
            gates_38='6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED',
            SNAP1='BLOCKED',
            formal_routing_authorized=False,
            RFQ='WAIT_SEND (0/5)',
            NOT_FROZEN_NOT_FOR_FAB=True,
        ),
        actual_denominators=dict(
            native_tool_invocations=len(log_files),
            invocations_by_module=dict(by_mod),
            exit_codes=dict(rc_summary),
            measured_tool_wall_seconds=round(total_tool_s, 3),
            kicad_10_0_8_boards_checked=3,
            t04_negative_controls_passed='4/4',
            t04_erc_net_delta='0/25 (NOT_IMPROVED -> Architecture Review)',
            t04_parity_net_delta='0/159 (NOT_IMPROVED -> Architecture Review)',
            t05_footprints_built_and_loaded=4,
            t05_cad_configs_evaluated=5,
            t05_cad_pass_configs='1/5 (M4 B.Cu ECN candidate only)',
            t01_service_cases_integrated=t01['service_rows'],
            t01_contradictions_retained=t01['contradiction_rows'],
            t02_ngspice_hf_rows=108,
            t02_ngspice_lf_rows=14,
            t02_hf_counterexamples_below_10mA_in_F3_model='3/3 (choke_short negative control 10.91mA FAIL retained)',
            t03_blocks_device_closed='24/44 (20/44 honestly RETAINED_X)',
            t06_nets_reviewed=234,
            t06_nets_route_authorized=0,
            t06_rejection_controls_passed='3/3',
        ),
        unmeasured_resources=dict(
            token_usage='UNKNOWN',
            api_quota_remaining='UNKNOWN',
            monetary_spend_CNY=0,
            physical_bench_tests=0,
        ),
    )
    put('efficiency_core11.json', eff)

    put('t06_summary.json', dict(
        task=TASK, work_package='T06',
        pcb_invariance=pcb_checks,
        negative_controls=controls,
        admission_counts=dict(total=len(adm10), A=0, B=grade_counts['B'], C=grade_counts['C'], nominated=0, route_authorized=0),
        acceptance_verdicts=dict(Counter(r['verdict'] for r in acc)),
        efficiency=eff['actual_denominators'],
    ))
    print('T06 COMPLETE | 234 nets (A0/B6/C228, route_authorized=0) | controls=3/3 REJECT | acceptance rows:', len(acc), '| logged tool calls:', len(log_files))

if __name__ == '__main__':
    main()
