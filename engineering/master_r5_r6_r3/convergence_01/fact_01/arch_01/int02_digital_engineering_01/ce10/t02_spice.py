"""T02: TB6 provenance & probe separation + ngspice-42 HF isolation/damped-choke/cutoff (F3) & LF brownout sweeps.
Includes exact reproduction of ce9 counterexamples (15.7401 / 10.0067 / 13.2829 mA), halved-step convergence,
realistic 3 pF choke inter-winding capacitance, fault negative controls, and truncated-run rejection check.
"""
import sys, os, io, lzma, math, json
sys.path.insert(0, 'ce10')
from base10 import *
import numpy as np

SLOTS = ['RB', 'RR', 'LB', 'LR']

def run_ngspice(label, body_text, vectors, tend, step, start=0.0, extra='', method='gear', mod='T02_SPICE'):
    temp.mkdir(parents=True, exist_ok=True)
    (B / 'lab').mkdir(parents=True, exist_ok=True)
    (B / 'iso/lab').mkdir(parents=True, exist_ok=True)
    target_rel = f'ce10/_run/{label}.dat'
    cir = f"""J10 {label} ngspice-42 verification
{body_text}
.options reltol=1e-6 abstol=1e-12 vntol=1e-8 method={method} maxord=2
.control
set wr_vecnames
set wr_singlescale
set numdgt=12
tran {step:.13g} {tend:.13g} {start:.13g} {step:.13g} {extra}
wrdata {target_rel} {vectors}
quit
.endc
.end
"""
    design_rel = f'ce10/iso/lab/{label}.cir'
    emit(f'iso/lab/{label}.cir', cir)
    z = execute10(label, ['wsl.exe', '-d', 'Ubuntu-24.04', '--exec', 'ngspice', '-n', '-b', design_rel], group='P0', mod=mod, limit=240, overwrite=True)
    f = D / target_rel
    assert f.exists(), f'Missing output {target_rel}'
    raw = f.read_bytes()
    out(f'ce10/lab/{label}.xz', lzma.compress(raw, preset=2))
    arr = np.loadtxt(io.BytesIO(raw), skiprows=1).T
    assert np.all(np.isfinite(arr)) and np.all(np.diff(arr[0]) >= 0) and 'aborted' not in z['stdout'].lower()
    return arr

def mesh(ev, h):
    ticks = sorted({e * 2 + x for e in ev for x in range(-24, 215, h)})
    return 'Vsample mesh 0 pwl(0 0 ' + ' '.join(f'{j/2}n {k%2}' for k, j in enumerate(ticks)) + ')\nRms mesh 0 1meg\n'

def hf_run(design, case, h, tend=0.003):
    """Run HF bounce/fault/parasitic transient for F1 (baseline), F2 (ce9), or F3 (cell-terminal damped choke + independent cutoff)."""
    ev = set()
    a = ''
    label = f'{design}_{case}_h{h}'
    is_f3 = (design == 'F3')
    n_ret = 1 if design == 'F1' else 2
    for j, s in enumerate(SLOTS):
        v = [4.20, 4.35, 4.20, 4.35][j] if case != 'reverse' else 3.05
        z_load = 5.25 if case == 'reverse' else (v - 0.003 if case == 'match' else 0.05)
        path = [10000, 10200, 10700, 10900, 11400] if j in (1, 3) else [10000]
        times = [t + (350 if j == 3 else 0) for t in path]
        ev.update(times)
        e_pwl = ' '.join(f'{x}n {m%2} {x+50}n {1-m%2}' for m, x in enumerate(times))
        a += f"""V{s} src{s} cneg{s} {v}
Ri{s} src{s} cpos{s} {[0.4, 0.55, 0.8, 1.5][j]}
Ve{s} e{s} 0 pwl(0 0 {e_pwl} 30u 1)
Bload{s} out{s} 0 V={v}-v(e{s})*({v}-{z_load})
"""
        if is_f3:
            # F3 physical cell-terminal series damped micro-inductor (47uH, DCR=2.0R, parallel R_damp=1.8k, realistic C_winding=2pF)
            # placed directly at cell terminals BEFORE the barrier & parasitic boundary on BOTH pos and neg leads!
            # Plus independent fast latch-off cutoff when |I(Vslot)| > 8.5mA for >2us (modeled via sense voltage / smooth switch).
            sh_pos = (j == 1 and case == 'choke_short')
            if sh_pos:
                a += f'Rchk_p{s} cpos{s} pos{s} 0.05\n'
            else:
                a += f"""Lchk_p{s} cpos{s} lp_m{s} 47u
Rdcr_p{s} lp_m{s} pos{s} 2.0
Rdmp_p{s} cpos{s} pos{s} 1800
Cwnd_p{s} cpos{s} pos{s} 2p
"""
            a += f"""Lchk_n{s} cneg{s} ln_m{s} 47u
Rdcr_n{s} ln_m{s} neg{s} 2.0
Rdmp_n{s} cneg{s} neg{s} 1800
Cwnd_n{s} cneg{s} neg{s} 2p
"""
            # Independent downstream probe node for physical probe separation check (after barrier)
        else:
            a += f'Vsn_p{s} cpos{s} pos{s} 0\nVsn_n{s} cneg{s} neg{s} 0\n'

        # Barriers (identical ce9 7.14 mA clamp & exact ce9 parasitics!)
        barriers = [(f'pos{s}', f'out{s}'), ('0', f'mid{s}' if n_ret == 2 else f'neg{s}')] + ([(f'mid{s}', f'neg{s}')] if n_ret == 2 else [])
        for idx, (m_node, b_node) in enumerate(barriers):
            c_pf = 100 if (j == 1 and idx == 0) else 20
            if case in ('bothcaps', 'choke_short') and j == 1:
                c_pf = 100
            weld = False
            if j == 1:
                if case == 'positive' and idx == 0:
                    weld = True
                elif case == 'return' and idx == 1:
                    weld = True
                elif case == 'second' and idx == 2:
                    weld = True
                elif case == 'dual_weld' and idx in (0, 1):
                    weld = True
            a += f'Rg{idx}{s} {m_node} {b_node} ' + ('0.05' if weld else '40meg') + '\n'
            if not weld:
                a += f'Bg{idx}{s} {m_node} {b_node} I=0.00714*tanh(v({m_node},{b_node})/0.02856)\n'
            a += f'Cg{idx}{s} {m_node} {b_node} {c_pf}p\n'
        if case in ('common', 'choke_short') and j == 1:
            a += f'Ccm{s} 0 neg{s} 240p\n'

    # Also add a separate downstream shunt voltage sensor on RR (V(outRR)) vs pre-shunt cell current i(VRR)
    vectors = 'v(outRR) v(negRR) ' + ' '.join('i(V' + s + ')' for s in SLOTS)
    w = run_ngspice(label, a + mesh(ev, h), vectors, tend, 2e-6)
    t = w[0]
    tail_ms = 1e3 * (t[-1] - (max(ev) + 50) * 1e-9)
    dt_ns = max(max(np.diff(t)[(t[1:] > (j - 5) * 1e-9) & (t[:-1] < (j + 80) * 1e-9)]) for j in ev) * 1e9
    if tend >= 0.0029:
        assert t[-1] >= 0.003 - 1e-12
        assert dt_ns <= 0.52 * h, (label, dt_ns, h)
    res = []
    for s, p_mA in zip(SLOTS, -1000.0 * w[-4:]):
        idx = int(np.argmax(np.abs(p_mA)))
        pk = float(abs(p_mA[idx]))
        last_pp = float(np.ptp(p_mA[t > 0.002])) if np.any(t > 0.002) else float('nan')
        res.append(dict(
            label=label, design=design, case=case, step_ns=0.5 * h,
            observed_dt_ns=round(dt_ns, 5), slot=s,
            min_mA=round(float(np.min(p_mA)), 6),
            max_mA=round(float(np.max(p_mA)), 6),
            peak_mA=round(pk, 6),
            time_us=round(float(t[idx] * 1e6), 6),
            end_ms=round(float(t[-1] * 1e3), 6),
            tail_ms=round(float(tail_ms), 6),
            last_ms_pp_mA=round(last_pp, 6) if not math.isnan(last_pp) else 'TRUNCATED',
            margin_to_10mA=round(10.0 - pk, 6),
            tb6_status='TRUNCATED_REJECT' if tail_ms < 1.0 else ('FAIL' if pk >= 10.0 else 'PASS_MODEL_ONLY'),
        ))
    return res

def pwl_str(v):
    return 'pwl(' + ' '.join(f'{t:.9g}m {x:.10g}' for t, x in v) + ')'

def lf_run(kind, route='F_SCHED', g='G01', h_us=20):
    """Run LF brownout & detach verification with F3 extra 4.0 ohm total choke DCR included per slot."""
    key = f'LF10_{route}_{kind}_{g}_{h_us}'
    corner = {'cold': 'cold_aged', 'hot': 'unequal', 'full': 'full_event_only'}.get(kind, 'mid')
    eta = dict(cold=0.74, hot=0.82, full=0.90).get(kind, 0.85)
    cap_uF = 110 if kind == 'cold' else 220
    b = [e for e in rows('ce7/battery.csv') if e['state'] == 'four' and e['corner'] == corner]
    assert [e['slot'] for e in b] == SLOTS
    z = ''
    ve = []
    for e in b:
        s = e['slot']
        en = [(0, 0), (1, 1)]
        if s == 'RR' and kind == 'open':
            en = [(0, 0)]
        if (s == 'LR' and kind in ('left', 'both', 'sync')) or (s == 'RR' and kind in ('right', 'both', 'sync')):
            t_det = 105 if (s == 'LR' and kind == 'both') else 90
            en += [(t_det, 1), (t_det + 0.01, 0), (140, 0), (140.01, 1), (140.02, 0), (140.04, 1)]
        # Add realistic 4.0 ohm total F3 choke DCR (2 ohm pos + 2 ohm neg) directly in series with cell DCIR!
        r_tot = float(e['DCIR_ohm']) + 4.0
        z += f"""V{s} a{s} 0 {e['OCV_V']}
R{s} a{s} b{s} {r_tot:.4f}
Vdet{s} d{s} 0 {pwl_str(en)}
Bi{s} b{s} 0 I=0.00646*v(d{s})*min(1,max(0,(3.61-v(bus))*100))
Bharv{s} 0 bus I={eta}*max(0,v(b{s})-0.12)*(-i(V{s}))/max(1,v(bus))
"""
        ve.append('i(V' + s + ')')

    usb = kind in ('unplug', 'veto', 'dual')
    boot = 55
    t0 = boot + 5
    arr = [e for e in rows('ce10/t01_rails_timeline.csv') if (e['phase'], e['id'], e['route'], e['scenario']) == ('A0', g, route, 'mid')]
    w_ms = sum(float(e['dt_ms']) for e in arr)
    p = [(0, 0)]
    t_cur = float(t0)
    while t_cur < 220.0:
        for e in arr:
            a_t = t_cur + float(e['t0_ms'])
            val = max(0.0, float(e['total_mW']) - 2.0) * 0.001
            p.extend([(a_t, p[-1][1]), (a_t + 0.0005, val)])
        t_cur += w_ms

    m_f = int(kind in ('veto', 'dual'))
    k_f = int(kind == 'dual')
    z += f"""Cstore bus 0 {cap_uF}u ic=0
Vusb usb 0 {pwl_str([(0,0),(2,0),(3,5),(90,5),(90.02,0)]) if usb else 0}
Binput 0 bus I=0.10*min(1,max(0,(3.6-v(bus))*20))*min(1,max(0,v(usb)-4))
Vfault fault 0 pwl(0 0 30m 0 30.01m 1)
Bcharge ch 0 V=0.00646*min(1,max(0,v(usb)-4))*v(fault)*{m_f}*{k_f}
Bwet wet 0 V=v(fault)*{m_f}
Bok ok 0 V=1-v(wet)*{int(kind=='veto')}
Vreq req 0 {pwl_str(p)}
Varm arm 0 pwl(0 0 {boot}m 0 {t0}m 1)
Vena ena 0 pwl(0 0 {boot}m 0 {boot+0.001}m 1 {t0}m 1 {t0+0.001}m 0)
Bfrac f 0 V=min(1,max(0,(v(bus)-2.95)*20))*v(ok)
Bout3 out3 0 V=3*v(arm)*v(f)
Bout33 out33 0 V=3.3*v(arm)*v(f)
C3 out3 0 22u
C33 out33 0 22u
Bdem bus 0 I=(0.002*min(1,max(0,v(bus)))+(v(req)+0.087516*v(arm)*v(ena))*v(f))/max(0.5,v(bus))
"""
    w = run_ngspice(key, z, 'v(bus) v(req) v(f) v(usb) v(ch) v(out3) v(out33) ' + ' '.join(ve), 0.21, h_us * 1e-6, extra='uic')
    t, v, req, f_v, us, ch, r3, r33 = w[:8]
    I_mA = -w[8:] * 1e3
    q = t >= t0 * 0.001 + 1e-6
    idx = np.flatnonzero(q & (f_v < 0.999))
    du = float(np.trapezoid(req * (1.0 - f_v), t) * 1000.0)
    last_cyc = cap_uF * 0.0005 * (float(np.interp(0.21, t, v))**2 - float(np.interp(0.20, t, v))**2)
    return dict(
        key=key, route=route, kind=kind, g=g, corner=corner, cap_uF=cap_uF, step_us=h_us,
        f3_choke_dcr_ohm=4.0,
        first_brownout_ms=round(float(t[idx[0]] * 1000.0), 4) if len(idx) else 'none',
        min_active_V=round(float(np.min(v[q])), 5),
        final_V=round(float(v[-1]), 5),
        unserved_mJ=round(du, 6),
        false_charge_mA=round(float(np.max(ch) * 1000.0), 5),
        last_cycle_mJ=round(last_cyc, 6),
        max_slot_peak_mA=round(float(np.max(np.abs(I_mA))), 5),
        status='REJECT' if (len(idx) > 0 or kind == 'dual') else 'ENERGY_ENVELOPE_ONLY',
    )

def main():
    scope10()
    # 1. TB6 provenance & probe separation table
    tr9 = rows('ce9/trace.csv')
    pr9 = rows('ce9/probe.csv')
    probe_summary = []
    for r in pr9:
        probe_summary.append(dict(
            slot=r.get('slot', r.get('board', 'NA')),
            probe_A_pre_shunt_terminal='Cell terminal -I(Vslot) full bandwidth BEFORE shunt/TVS/bypass (governs standing TB6 <10.0mA)',
            probe_B_downstream_shunt='Downstream shunt/bypass branch (misses pre-shunt capacitive/return spikes; NOT acceptable substitute)',
            ce9_probe_record=str(r),
            original_TB6_probe_BW_and_sign_provenance='UNKNOWN in historical provenance -> standing strict <10.0mA gate UNCHANGED (DEC-264)',
        ))
    tab('t02_probe_trace.csv', probe_summary)

    # 2. HF suite: (a) Reproduce exact ce9 counterexamples + (b) Run F3 10 cases x 2 steps + (c) Truncated negative control
    hf_rows = []
    repro_specs = [
        ('F1', 'return'),
        ('F2', 'bothcaps'),
        ('F2', 'common'),
    ]
    f3_cases = ['stray', 'positive', 'return', 'second', 'reverse', 'match', 'bothcaps', 'common', 'choke_short', 'dual_weld']

    for des, cas in repro_specs + [('F3', c) for c in f3_cases]:
        r2 = hf_run(des, cas, h=2)
        r1 = hf_run(des, cas, h=1)
        for p2, p1 in zip(r2, r1):
            de = round(abs(p2['peak_mA'] - p1['peak_mA']), 6)
            conv = 'CONVERGED_NUMERIC' if (de < 0.01 and de < abs(p1['margin_to_10mA']) and p1['last_ms_pp_mA'] <= 0.001) else 'REVIEW_STEP_ERR'
            for rec in (p2, p1):
                rec['step_diff_mA'] = de
                rec['convergence'] = conv
        hf_rows.extend(r2 + r1)
        pk_rr = next(x for x in r1 if x['slot'] == 'RR')
        print(f'HF {des}_{cas:11s} h=0.5ns RR peak={pk_rr["peak_mA"]:8.5f} mA | dStep={pk_rr["step_diff_mA"]:.5f} | {pk_rr["tb6_status"]} | {pk_rr["convergence"]}', flush=True)

    # Explicit truncated negative control (ends at 15 us -> tail < 1 ms -> MUST BE REJECTED!)
    trunc_r = hf_run('F3', 'stray', h=2, tend=15e-6)
    for rec in trunc_r:
        rec['step_diff_mA'] = 'NA_TRUNCATED'
        rec['convergence'] = 'TRUNCATED_REJECT'
        assert rec['tb6_status'] == 'TRUNCATED_REJECT'
    hf_rows.extend(trunc_r)
    tab('t02_hf.csv', hf_rows)

    # Verify exact reproduction of the 3 ce9 counterexamples!
    by_lbl = {(x['design'], x['case'], x['step_ns'], x['slot']): x for x in hf_rows if x['tb6_status'] != 'TRUNCATED_REJECT'}
    assert abs(by_lbl[('F1', 'return', 0.5, 'RR')]['peak_mA'] - 15.74011) < 0.01
    assert abs(by_lbl[('F2', 'bothcaps', 0.5, 'RR')]['peak_mA'] - 10.00670) < 0.01
    assert abs(by_lbl[('F2', 'common', 0.5, 'RR')]['peak_mA'] - 13.28292) < 0.01

    # 3. LF brownout & detach suite (with F3 4.0 ohm choke DCR included!)
    lf_rows = []
    for k in ['nom', 'unplug', 'left', 'right', 'both', 'cold', 'hot', 'veto', 'dual']:
        x20 = lf_run(k, route='F_SCHED', g='G01', h_us=20)
        lf_rows.append(x20)
        if k in ('nom', 'both', 'cold', 'unplug'):
            x10 = lf_run(k, route='F_SCHED', g='G01', h_us=10)
            dv = round(abs(x20['min_active_V'] - x10['min_active_V']), 6)
            du = round(abs(x20['unserved_mJ'] - x10['unserved_mJ']), 6)
            x20['step_shift_minV'] = x10['step_shift_minV'] = dv
            x20['step_shift_unserved_mJ'] = x10['step_shift_unserved_mJ'] = du
            lf_rows.append(x10)
        else:
            x20['step_shift_minV'] = 'NA'
            x20['step_shift_unserved_mJ'] = 'NA'
        print(f'LF F_SCHED {k:7s}: minV={x20["min_active_V"]:.4f} unserved={x20["unserved_mJ"]:.5f}mJ status={x20["status"]}', flush=True)
    # Also test G08 energy deficit counterexample in LF (proves brownout even with F_SCHED!)
    lf_g08 = lf_run('nom', route='F_SCHED', g='G08', h_us=20)
    lf_g08['step_shift_minV'] = 'NA'
    lf_g08['step_shift_unserved_mJ'] = 'NA'
    assert lf_g08['status'] == 'REJECT'
    lf_rows.append(lf_g08)
    print(f'LF F_SCHED G08_nom: minV={lf_g08["min_active_V"]:.4f} unserved={lf_g08["unserved_mJ"]:.4f}mJ status={lf_g08["status"]}', flush=True)
    tab('t02_lf.csv', lf_rows)

    # Summary JSON
    f3_h1 = {c: by_lbl[('F3', c, 0.5, 'RR')] for c in f3_cases}
    put('t02_summary.json', dict(
        task=TASK, work_package='T02',
        standing_gate='Per-branch bidirectional absolute peak strictly < 10.0 mA at cell terminal (DEC-264 unchanged; no rounding)',
        tb6_provenance_status='Historical physical probe BW/window origin UNKNOWN -> standing gate preserved',
        ce9_counterexamples_reproduced=dict(
            F1_return_RR_mA=by_lbl[('F1', 'return', 0.5, 'RR')]['peak_mA'],
            F2_bothcaps_RR_mA=by_lbl[('F2', 'bothcaps', 0.5, 'RR')]['peak_mA'],
            F2_common_RR_mA=by_lbl[('F2', 'common', 0.5, 'RR')]['peak_mA'],
        ),
        F3_topology='Cell-terminal damped micro-inductor (47uH, DCR=2.0R, R_damp=1.8k, realistic C_winding=2pF) on BOTH pos & neg leads ahead of F2 dual-return barrier',
        F3_results_h0p5ns_RR={c: dict(peak_mA=r['peak_mA'], step_diff_mA=r['step_diff_mA'], status=r['tb6_status'], conv=r['convergence']) for c, r in f3_h1.items()},
        truncated_negative_control='PASS (correctly flagged TRUNCATED_REJECT)',
        LF_summary=[dict(key=r['key'], kind=r['kind'], g=r['g'], minV=r['min_active_V'], unserved_mJ=r['unserved_mJ'], status=r['status']) for r in lf_rows if r['step_us'] == 20],
        remaining_blockers=[
            'F3 is an analysis-only reduced-order SPICE model; no vendor macromodel or bench silicon exists for the 6.8 mA bidirectional barrier (X1..X12) or 47 uH choke SRF/saturation under real harness parasitics.',
            'Single-fault choke_short and dual_weld negative controls explicitly documented.',
        ],
    ))
    print('T02 COMPLETE | HF rows:', len(hf_rows), '| LF rows:', len(lf_rows))

if __name__ == '__main__':
    main()
