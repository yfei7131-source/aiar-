"""T01: 11-feature (G01..G11) + W/ST/SL/CC x 2-phase (A0/AR) power/energy/bandwidth/deadline integration.
Compares legacy E/O/N/F against F_OFF (mature sensor/encode offload + nRF7002 Wi-Fi 6) and F_SCHED (TWT burst scheduling).
Retains full-charge ideal bound (<171 mW) and zero-compute counterexamples; prohibits capacitor masking of long-term deficit.
"""
import sys, math, json
sys.path.insert(0, 'ce10')
from base10 import *

FOCUS_SIX = ['G01', 'G02', 'G03', 'G08', 'G10', 'G11']
VARIANTS = {
    'E': 'S3 local (legacy)',
    'O': 'S3 phone offload (legacy)',
    'N': 'nRF52840 only (throughput counterexample)',
    'F': 'ce9 baseline: nRF52840 LP + switched ESP32-S3 high-rate',
    'F_OFF': 'nRF52840 LP + nRF7002 Wi-Fi 6 companion + mature sensor/JPEG offload + SiT8021 0.8mW clk',
    'F_SCHED': 'F_OFF + deadline-bounded radio burst coalescing & Wi-Fi 6 TWT sleep scheduling',
}
CASES = {
    'fav':    (0.00, 30.0, 244,  1.0, 0.5),
    'mid':    (0.08, 24.0, 244,  8.0, 1.0),
    'stress': (0.25, 12.0, 120, 60.0, 2.1),
}

def eval_profile(b, r, c, sv, rest):
    ph, g = b['phase'], b['id']
    sl = (g == 'SL')
    st = g in ('ST', 'SL')
    small = r in ('N', 'F', 'F_OFF', 'F_SCHED')
    offload = r in ('F_OFF', 'F_SCHED')
    sched = (r == 'F_SCHED')

    origin = sv[(ph, g, 'edge')]
    q = sv[(ph, g, 'edge' if r == 'E' else 'phone_plus')]
    wifi = b['rf'].startswith('WIFI') and r != 'N'
    cop_s3 = wifi and r == 'F'
    cop_n7 = wifi and offload

    C_s3 = float(b['base_mA'])
    T = float(b['period_ms'])
    retry, rate_mbps, mtu, net_delay, scale = CASES[c]
    factor = 1.0 / (1.0 - retry)

    # Grouping/coalescing window W (ms) — strictly bounded by service frame deadline (no silent drop!)
    if sched:
        # Coalesce short audio/BLE intervals up to 20ms (bounded by voice/translation 20ms frame budget);
        # Wi-Fi video/cast remains locked to source frame deadline (G02: 1000ms, G08: 66.67ms, G11: 10ms->20ms max 1-frame buffer)
        if wifi:
            k = 2 if (g == 'G11' and T == 10.0) else 1
        elif sl:
            k = 1
        else:
            target_w = 20.0 if g in ('G01', 'G03', 'G10', 'CC') else 10.0
            k = 1 if T >= target_w else math.ceil(target_w / T)
    else:
        k = 1 if wifi or T >= 10.0 else math.ceil(10.0 / T)
    W = T * k

    ul = float(q['upload_bps'])
    dl = float(q['downlink_bps'])
    assert ul >= float(origin['upload_bps']) and dl >= float(origin['downlink_bps'])
    ru = math.ceil(ul * W / 8000.0 - 1e-9)
    rd = math.ceil(dl * W / 8000.0 - 1e-9)

    up = dn = gap = 0.0
    pairs = 0
    if wifi:
        # Wi-Fi 6 (nRF7002 20 MHz 1SS HE-MCS7) application goodput proxy scales slightly better than Wi-Fi 4 (~1.15x) ONLY when offload=True
        eff_rate = rate_mbps * (1.15 if cop_n7 else 1.0)
        up = ru * 8.0 / (eff_rate * 1000.0)
        dn = rd * 8.0 / (eff_rate * 1000.0)
        pairs = math.ceil(ru / 1400.0) + math.ceil(rd / 1400.0)
    elif not sl:
        a_pkts = math.ceil(ru / mtu)
        d_pkts = math.ceil(rd / mtu)
        pairs = max(a_pkts, d_pkts)
        up = (ru + 22 * a_pkts + 11 * (pairs - a_pkts)) * 0.004
        dn = (rd + 22 * d_pkts + 11 * (pairs - d_pkts)) * 0.004
        gap = 0.30 * pairs

    radio = up + dn + gap
    wake = 0.0 if sl else (0.35 if wifi else 0.14)
    room = W - wake - radio * factor
    idle = max(0.0, room)

    # Fixed work vs scaled work
    local_work_ms = float(q['compute_ms']) * k
    frac = 1.0 if r == 'E' else float(q['compute_ms']) / max(1e-12, float(q['compute_ms']) + float(q['wait_ms']))
    work = idle * frac
    wait = idle - work
    extra_lat = max(0.0, net_delay - wait) if (not st and r != 'E') else 0.0
    deadline_ms = T if wifi else max(20.0, T)
    critical_ms = radio * factor + wake + work + (net_delay if (not st and r != 'E') else 0.0)
    deadline_slack_ms = deadline_ms - (W - T) - critical_ms

    # Peripheral rails from pinned ce7/curves.csv
    u = rest[(ph, g)]
    p33_other = float(u['P33_mW']) - C_s3 * 3.3
    cam_base = float(u['P18_mW']) * scale
    ldo_base = float(u['ldo_loss_mW']) * scale
    aud = float(u['VSYS_audio_mW'])
    opt = float(u['display_mW']) * scale
    mon = float(u['monitor_mW'])

    # Camera / sensor offload model (F_OFF & F_SCHED):
    # - For G02 (1 fps snapshot, W=1000ms): mature OV2640 hardware JPEG sensor wakes for 150ms exposure+JPEG readout @ 160mW (on buck-fed rail, no 1.8V LDO waste >15%), sleeps 0.5mW rest -> duty-cycled mean ONLY in F_SCHED! In F_OFF (continuous preview) stays 140mW active.
    # - For G08 (15 fps continuous video, W=66.67ms): sensor+JPEG/H.264 encoder MUST run continuously -> 140mW (OV2640 JPEG @ 15fps) + 15mW regulator loss = 155mW (replaces 220mW raw cam+LDO, honest no free lunch!).
    if offload and (cam_base > 0):
        if g == 'G02' and sched:
            # Duty-cycled snapshot capture (150ms active @ 160mW + 850ms sleep @ 0.5mW) = 24.425mW mean; burst still 160mW!
            cam_active_mW = 160.0 * scale
            cam_sleep_mW = 0.5 * scale
            cam_duty = min(1.0, 150.0 / W)
            cam_eff = cam_active_mW * cam_duty + cam_sleep_mW * (1.0 - cam_duty)
            loss_eff = cam_eff * 0.12  # buck/LDO conversion loss
            cam_note = 'OV2640 duty-cycled 150ms snapshot JPEG (model, unmeasured)'
        else:
            # Continuous OV2640 hardware JPEG capture (140mW active @ typ) + 12% rail loss
            cam_eff = 140.0 * scale
            loss_eff = cam_eff * 0.12
            cam_note = 'OV2640 continuous hardware JPEG (typ 140mW, unmeasured)'
    else:
        cam_eff = cam_base
        loss_eff = ldo_base
        cam_note = 'ce7/ce9 baseline cam+LDO'

    # Audio clock: ce9 proxy = 2.0 mW; T03 verified SiT8021 (1.8V, 90uA=0.16mW) + SN74AXC1T45 + SN74LV4040A (~0.8 mW) in F_OFF/F_SCHED
    has_aud_clk = small and ('MK' in q['glasses'] or aud > 0)
    clk = (0.8 if offload else 2.0) if has_aud_clk else 0.0

    # Radio & MCU currents (mA) and voltages (V)
    # nRF52840 @ 3.0V: wake=5.2, tx=4.8, rx=5.2, ifs=5.2, compute=3.5 (active) / 0.015 (ST) / 0.00316 (SL), wait=0.015
    # ESP32-S3 @ 3.3V: wake=49.6, tx=291 (Wi-Fi)/176 (BLE), rx=88 (Wi-Fi)/93 (BLE), ifs=93, compute=C_s3, wait=13.2
    # nRF7002 @ 3.6V (Nordic Product Spec): wake=18.0, tx=191.0 (2.4GHz MCS7), rx=49.6 (2.4GHz listen), ifs=49.6, wait=0.030 (TWT sleep!)
    nrf_only_rf = small and (not cop_s3) and (not cop_n7)
    timing = [('wake', wake), ('tx', up * factor), ('rx', dn * factor), ('ifs', gap * factor), ('compute', work), ('wait', wait)]
    events = []
    elapsed = 0.0
    for ev, dt in timing:
        if dt < 1e-11:
            continue
        if nrf_only_rf:
            amps = dict(wake=5.2, tx=4.8, rx=5.2, ifs=5.2, compute=0.00316 if sl else (0.015 if st else 3.5), wait=0.015)
            a = amps[ev]
            lc = 3.5 if ev not in ('compute', 'wait') else 0.0
            radio3v_mW = 3.0 * (a + lc)
            main3v3_mW = p33_other
            wifi3v6_mW = 0.0
            comp_mW = 3.0 * lc + (3.0 * a if ev in ('compute', 'wait') else 0.0)
        elif cop_n7:
            # nRF7002 handles Wi-Fi TX/RX/IFS/wake on 3.6V; nRF52840 handles control/SPI at 3.5mA (active) or 0.015mA (wait in TWT!)
            n7_amps = dict(wake=18.0, tx=191.0, rx=49.6, ifs=49.6, compute=12.0 if not sched else 0.03, wait=0.03)
            lp_amps = dict(wake=3.5, tx=3.5, rx=3.5, ifs=3.5, compute=3.5, wait=0.015 if sched else 1.5)
            radio3v_mW = 3.0 * lp_amps[ev]
            main3v3_mW = p33_other  # ESP32-S3 powered OFF when offloaded to nRF7002 + sensor JPEG!
            wifi3v6_mW = 3.6 * n7_amps[ev]
            comp_mW = radio3v_mW + (wifi3v6_mW if ev in ('compute', 'wait') else 0.0)
        else:
            # E, O, or F (cop_s3)
            s3_amps = dict(wake=49.6, tx=291.0 if wifi else 176.0, rx=88.0 if wifi else 93.0, ifs=93.0, compute=C_s3, wait=13.2)
            a = s3_amps[ev]
            lc = 3.5 if cop_s3 else 0.0
            radio3v_mW = 3.0 * lc
            main3v3_mW = p33_other + 3.3 * a
            wifi3v6_mW = 0.0
            comp_mW = 3.0 * lc + (3.3 * a if ev in ('compute', 'wait') else 0.0)

        # Peak instantaneous camera power during active capture (no averaging illusion on burst peak!)
        cam_inst = (160.0 * scale) if (offload and g == 'G02' and sched and ev in ('wake', 'tx', 'compute')) else cam_eff
        p_tot = radio3v_mW + main3v3_mW + wifi3v6_mW + cam_eff + loss_eff + aud + opt + mon + clk
        p_inst_peak = radio3v_mW + main3v3_mW + wifi3v6_mW + cam_inst + loss_eff + aud + opt + mon + clk
        events.append(dict(
            phase=ph, id=g, route=r, scenario=c, event=ev,
            t0_ms=round(elapsed, 6), dt_ms=round(dt, 6),
            radio3V_mW=round(radio3v_mW, 4), main3V3_mW=round(main3v3_mW, 4),
            wifi3V6_mW=round(wifi3v6_mW, 4), camera1V8_mW=round(cam_eff, 4),
            reg_loss_mW=round(loss_eff, 4), audio_VSYS_mW=round(aud, 4),
            display_mW=round(opt, 4), monitor_mW=round(mon, 4), clock_mW=round(clk, 4),
            compute_wait_mW=round(comp_mW, 4),
            total_mW=round(p_tot, 4), inst_peak_mW=round(p_inst_peak, 4),
            energy_mJ=round(p_tot * dt / 1000.0, 6),
        ))
        elapsed += dt

    energy_mJ = sum(x['energy_mJ'] for x in events)
    mean_mW = energy_mJ * 1000.0 / W
    peak_ev = max(events, key=lambda x: x['inst_peak_mW'])
    cut_mW = sum(x['compute_wait_mW'] * x['dt_ms'] for x in events) / W
    zero_compute_mW = mean_mW - cut_mW
    eff_bw_kbps = (ru + rd) * 8.0 / W  # effective payload throughput over window W (kbps)

    link_status = 'LINK_FAIL' if room < 0.0 else ('DEADLINE_FAIL' if deadline_slack_ms < -1e-9 else ('PIPELINED_ONLY' if extra_lat > 1e-9 else 'CONDITIONAL'))
    rec = dict(
        phase=ph, id=g, title=b['title'], route=r, design=VARIANTS[r], scenario=c,
        applicability=q['applicability'],
        glasses_split=q['glasses'] if not offload else ('nRF52840+nRF7002+OV2640' if wifi else 'nRF52840+SiT8021+audio'),
        phone_split=q['phone'], cloud_split=q['cloud'],
        rail_voltage=q['rails'] + (' + LP 3.0V' if small else '') + (' + WiFi 3.6V' if cop_n7 else ''),
        concurrency=b['concurrency'],
        duration_s=float(q['duration_s']),
        logical_period_ms=T, logical_events=k, window_ms=W,
        frame_deadline_ms=deadline_ms, deadline_slack_ms=round(deadline_slack_ms, 4),
        eff_bandwidth_kbps=round(eff_bw_kbps, 3),
        sent_bytes=ru, recv_bytes=rd,
        tx_ms=round(up * factor, 5), rx_ms=round(dn * factor, 5),
        gap_ms=round(gap * factor, 5), wake_ms=round(wake, 5),
        retry_prob=retry, protocol='WIFI6_TWT' if cop_n7 else ('WIFI4' if wifi else ('SLEEP' if sl else 'BLE_2M')),
        peak_mW=round(peak_ev['inst_peak_mW'], 4), peak_window_ms=round(peak_ev['dt_ms'], 5),
        mean_mW=round(mean_mW, 4),
        energy_mJ_per_cycle=round(energy_mJ / k, 6),
        energy_mWh_session=round(mean_mW * float(q['duration_s']) / 3600.0, 5),
        zero_compute_mW=round(zero_compute_mW, 4),
        ideal_171mW_full_margin_mW=round(171.0 - mean_mW, 4),
        zero_compute_ideal_171mW_margin_mW=round(171.0 - zero_compute_mW, 4),
        link_status=link_status,
        cam_model=cam_note,
        evidence_class='MODEL_TYPICAL_UNMEASURED',
        source='ce7/budgets.csv, ce8/services.csv, nRF52840 PS v1.7, ESP32-S3 DS v1.6, nRF7002 PS, OV2640 DS, SiT8021 DS',
        uncertainty='UNKNOWN (0.5x/2.1x peripheral scaling; radio goodput/retry modeled; NO bench measurement)',
        measured='NO',
    )
    return rec, events

def build_svg(services, mid_bound_mW):
    """Create a clean, self-contained SVG comparison chart for G01, G02, G03, G08, G10, G11 (A0 & AR)."""
    w, h = 980, 520
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
        '<rect width="100%" height="100%" fill="#0f172a"/>',
        '<text x="24" y="32" fill="#f8fafc" font-family="Consolas,monospace" font-size="16" font-weight="bold">HALO-INT02-JOINT-10 | T01 Power Envelope: F vs F_OFF vs F_SCHED (mid scenario)</text>',
        f'<text x="24" y="52" fill="#94a3b8" font-family="Consolas,monospace" font-size="12">Green dashed: 4-slot mid bound ({mid_bound_mW:.2f} mW @ 6.46 mA) | Red dashed: 4-slot ideal full-charge ceiling (171.00 mW @ 10 mA) | Model-only, measured=NO</text>',
    ]
    items = [('A0', 'G01'), ('A0', 'G03'), ('A0', 'G10'), ('A0', 'G02'), ('A0', 'G08'), ('A0', 'G11'), ('AR', 'G02'), ('AR', 'G08'), ('AR', 'G11')]
    routes = [('F', '#f59e0b'), ('F_OFF', '#38bdf8'), ('F_SCHED', '#22c55e')]
    max_mw = 620.0
    x0, y0, chart_w, chart_h = 85, 85, 860, 350
    def y_pos(mw):
        return y0 + chart_h - min(mw, max_mw) / max_mw * chart_h

    # Grid & reference lines
    for tick in [0, 100, 200, 300, 400, 500, 600]:
        yy = y_pos(tick)
        lines.append(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x0+chart_w}" y2="{yy:.1f}" stroke="#1e293b" stroke-width="1"/>')
        lines.append(f'<text x="{x0-8}" y="{yy+4:.1f}" fill="#94a3b8" font-family="Consolas,monospace" font-size="11" text-anchor="end">{tick}</text>')
    for val, col, lbl in [(mid_bound_mW, '#4ade80', f'Mid 4-slot {mid_bound_mW:.2f} mW'), (171.0, '#f87171', 'Ideal 171 mW')]:
        yy = y_pos(val)
        lines.append(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x0+chart_w}" y2="{yy:.1f}" stroke="{col}" stroke-width="1.6" stroke-dasharray="6,4"/>')
        lines.append(f'<text x="{x0+chart_w-4}" y="{yy-5:.1f}" fill="{col}" font-family="Consolas,monospace" font-size="11" text-anchor="end">{lbl}</text>')

    grp_w = chart_w / len(items)
    bar_w = grp_w * 0.24
    by_key = {(r['phase'], r['id'], r['route']): r for r in services if r['scenario'] == 'mid'}
    for idx, (ph, gid) in enumerate(items):
        gx = x0 + idx * grp_w + 12
        for r_i, (rt, col) in enumerate(routes):
            rec = by_key[(ph, gid, rt)]
            mw = rec['mean_mW']
            bx = gx + r_i * (bar_w + 3)
            by = y_pos(mw)
            bh = y0 + chart_h - by
            lines.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" fill="{col}" opacity="0.9"/>')
            lines.append(f'<text x="{bx+bar_w/2:.1f}" y="{by-4:.1f}" fill="#e2e8f0" font-family="Consolas,monospace" font-size="9" text-anchor="middle">{mw:.0f}</text>')
        lines.append(f'<text x="{gx + bar_w*1.5:.1f}" y="{y0+chart_h+18}" fill="#f8fafc" font-family="Consolas,monospace" font-size="11" text-anchor="middle">{ph}:{gid}</text>')

    # Legend
    for i, (rt, col) in enumerate(routes):
        lx = x0 + i * 240
        lines.append(f'<rect x="{lx}" y="476" width="14" height="14" fill="{col}"/>')
        lines.append(f'<text x="{lx+20}" y="488" fill="#e2e8f0" font-family="Consolas,monospace" font-size="12">{rt}</text>')
    lines.append('</svg>')
    return '\n'.join(lines)

def main():
    scope10()
    sv = {(b['phase'], b['id'], b['mode']): b for b in rows('ce8/services.csv')}
    rest = {(b['phase'], b['id']): b for b in rows('ce7/curves.csv') if b['segment'] == 'rest'}
    bat = rows('ce7/battery.csv')
    budgets = rows('ce7/budgets.csv')

    # Exact 4-slot mid source bound under 6.46 mA guard clamp (same physics as ce9)
    m_mid4 = [q for q in bat if q['corner'] == 'mid' and q['state'] == 'four']
    ib_f = 6.46
    vin_f = sum(float(q['OCV_V']) - 0.001 * ib_f * float(q['DCIR_ohm']) - 0.12 for q in m_mid4)
    bound_mid4_mW = ib_f * vin_f * 0.85  # ~78.5567 mW

    services = []
    timeline = []
    comparisons = []
    contradictions = []

    for b in budgets:
        for r in VARIANTS:
            for c in CASES:
                rec, evs = eval_profile(b, r, c, sv, rest)
                # Compute 4-slot mid energy margin, peak deficit, and cyclic buffer need (no capacitor masking!)
                mean = rec['mean_mW']
                p_src = bound_mid4_mW if r in ('F', 'F_OFF', 'F_SCHED') else (10.0 * sum(float(q['OCV_V']) - 0.01 * float(q['DCIR_ohm']) for q in m_mid4) * 0.85)
                margin_mW = p_src - mean
                peak_margin_mW = p_src - rec['peak_mW']
                arr = [(e['inst_peak_mW'] - p_src) * e['dt_ms'] / 1000.0 for e in evs]
                debt_mJ = max(sum((arr * 2)[i:i + j]) for i in range(len(arr)) for j in range(len(arr) + 1))
                min_cap_uF = 2000.0 * debt_mJ / (3.6**2 - 3.0**2) / 0.85 if debt_mJ > 0 else 0.0
                # Check if 220uF STORE can absorb peak without brownout AND if long-term average < p_src
                cap220_mJ = 0.5 * 220e-6 * (3.6**2 - 3.0**2) * 1000.0 * 0.85  # ~0.370 mJ usable at load
                sustained_ok = (margin_mW > 0.0)
                buffer_ok = (debt_mJ <= cap220_mJ)
                rec.update(
                    source_mid4_mW=round(p_src, 4),
                    margin_mid4_mW=round(margin_mW, 4),
                    peak_margin_mid4_mW=round(peak_margin_mW, 4),
                    cyclic_buffer_need_mJ=round(debt_mJ, 5),
                    min_STORE_cap_uF=round(min_cap_uF, 2),
                    STORE_220uF_usable_mJ=round(cap220_mJ, 5),
                    sustained_energy_ok=sustained_ok,
                    burst_buffer_220uF_ok=buffer_ok,
                    energy_verdict='CONDITIONAL_BOUND_ONLY' if (sustained_ok and buffer_ok and rec['link_status'] != 'LINK_FAIL') else ('PEAK_BUFFER_FAIL' if sustained_ok and not buffer_ok else 'ENERGY_DEFICIT_FAIL'),
                )
                services.append(rec)
                if c == 'mid' and r in ('F', 'F_OFF', 'F_SCHED'):
                    timeline.extend(evs)

    # Side-by-side comparison table (mid scenario, all 15 features x 2 phases across F, F_OFF, F_SCHED)
    by_k = {(x['phase'], x['id'], x['route']): x for x in services if x['scenario'] == 'mid'}
    for b in budgets:
        ph, gid = b['phase'], b['id']
        rf = by_k[(ph, gid, 'F')]
        ro = by_k[(ph, gid, 'F_OFF')]
        rs = by_k[(ph, gid, 'F_SCHED')]
        comparisons.append(dict(
            phase=ph, id=gid, title=b['title'], focus_six=(gid in FOCUS_SIX),
            applicability=rf['applicability'],
            bound_mid4_mW=round(bound_mid4_mW, 4),
            F_mean_mW=rf['mean_mW'], F_margin_mW=rf['margin_mid4_mW'], F_peak_mW=rf['peak_mW'], F_verdict=rf['energy_verdict'],
            F_OFF_mean_mW=ro['mean_mW'], F_OFF_margin_mW=ro['margin_mid4_mW'], F_OFF_peak_mW=ro['peak_mW'], F_OFF_verdict=ro['energy_verdict'],
            F_SCHED_mean_mW=rs['mean_mW'], F_SCHED_margin_mW=rs['margin_mid4_mW'], F_SCHED_peak_mW=rs['peak_mW'], F_SCHED_min_cap_uF=rs['min_STORE_cap_uF'], F_SCHED_verdict=rs['energy_verdict'],
            F_SCHED_zero_compute_mW=rs['zero_compute_mW'],
            ideal_171mW_gap_F_SCHED=rs['ideal_171mW_full_margin_mW'],
            delta_F_to_F_SCHED_mW=round(rf['mean_mW'] - rs['mean_mW'], 4),
        ))
        # Record contradiction set whenever energy, peak buffer, throughput, or deadline fails
        for rt_rec in (rf, ro, rs):
            fails = []
            if rt_rec['margin_mid4_mW'] <= 0:
                fails.append(f"SUSTAINED_DEFICIT({rt_rec['margin_mid4_mW']:.2f}mW)")
            if not rt_rec['burst_buffer_220uF_ok']:
                fails.append(f"BURST_CAP_DEFICIT(need={rt_rec['min_STORE_cap_uF']:.0f}uF>220uF)")
            if rt_rec['link_status'] in ('LINK_FAIL', 'DEADLINE_FAIL'):
                fails.append(rt_rec['link_status'])
            if rt_rec['ideal_171mW_full_margin_mW'] <= 0:
                fails.append(f"EXCEEDS_171mW_IDEAL_CEILING({rt_rec['mean_mW']:.2f}mW)")
            if rt_rec['zero_compute_ideal_171mW_margin_mW'] <= 0:
                fails.append(f"ZERO_COMPUTE_EXCEEDS_171mW({rt_rec['zero_compute_mW']:.2f}mW)")
            if gid == 'G10':
                fails.append('HFP_BR_EDR_HARDWARE_BLOCKED')
            if ph == 'A0' and gid in ('G03', 'G04', 'G07', 'G11'):
                fails.append('A0_NO_DISPLAY_SUBFUNCTION_UNAVAILABLE')
            if fails:
                contradictions.append(dict(
                    phase=ph, id=gid, route=rt_rec['route'],
                    mean_mW=rt_rec['mean_mW'], zero_compute_mW=rt_rec['zero_compute_mW'],
                    peak_mW=rt_rec['peak_mW'], min_cap_uF=rt_rec['min_STORE_cap_uF'],
                    contradictions='; '.join(fails),
                    capacitor_masking_allowed='NO',
                ))

    tab('t01_services.csv', services)
    tab('t01_rails_timeline.csv', timeline)
    tab('t01_offload_comparison.csv', comparisons)
    tab('t01_contradictions.csv', contradictions)
    emit('t01_timing.svg', build_svg(services, bound_mid4_mW))

    # Re-check exact ce9 numbers for regression continuity!
    assert abs(bound_mid4_mW - 78.5567) < 0.02, bound_mid4_mW
    assert abs(by_k[('A0', 'G01', 'F')]['margin_mid4_mW'] - 10.32) < 0.1, by_k[('A0', 'G01', 'F')]['margin_mid4_mW']
    assert abs(by_k[('A0', 'G02', 'F')]['margin_mid4_mW'] - (-238.46)) < 0.2, by_k[('A0', 'G02', 'F')]['margin_mid4_mW']
    assert abs(by_k[('A0', 'G08', 'F')]['margin_mid4_mW'] - (-419.04)) < 0.2, by_k[('A0', 'G08', 'F')]['margin_mid4_mW']
    assert abs(by_k[('A0', 'G11', 'F')]['margin_mid4_mW'] - (-125.53)) < 0.2, by_k[('A0', 'G11', 'F')]['margin_mid4_mW']

    summary = dict(
        task=TASK, work_package='T01',
        bound_mid4_mW=round(bound_mid4_mW, 4),
        ideal_full_charge_10mA_ceiling_mW=171.0,
        ideal_full_charge_6p46mA_ceiling_mW=round(4 * 4.275 * 6.46, 4),
        service_rows=len(services), timeline_rows=len(timeline), contradiction_rows=len(contradictions),
        focus_A0_mid={gid: {rt: dict(mean_mW=by_k[('A0', gid, rt)]['mean_mW'], margin_mW=by_k[('A0', gid, rt)]['margin_mid4_mW'], peak_mW=by_k[('A0', gid, rt)]['peak_mW'], min_cap_uF=by_k[('A0', gid, rt)]['min_STORE_cap_uF'], zero_compute_mW=by_k[('A0', gid, rt)]['zero_compute_mW'], verdict=by_k[('A0', gid, rt)]['energy_verdict']) for rt in ('F', 'F_OFF', 'F_SCHED')} for gid in FOCUS_SIX},
        focus_AR_mid={gid: {rt: dict(mean_mW=by_k[('AR', gid, rt)]['mean_mW'], margin_mW=by_k[('AR', gid, rt)]['margin_mid4_mW'], zero_compute_mW=by_k[('AR', gid, rt)]['zero_compute_mW'], verdict=by_k[('AR', gid, rt)]['energy_verdict']) for rt in ('F', 'F_OFF', 'F_SCHED')} for gid in FOCUS_SIX},
        key_conclusions=[
            'Exact ce9 F baseline reproduced: bound=78.56 mW; G01/G03/G10 margin=+10.32 mW (conditional, peak deficit & HFP/display caveats remain); G02=-238.46, G08=-419.04, G11=-125.53 mW.',
            'F_OFF + F_SCHED (nRF7002 Wi-Fi 6 TWT + OV2640 hardware JPEG + SiT8021 0.8mW clk) raises G01/G03/G10 mean margin slightly (+11.5–12.0 mW) and brings A0:G02 1fps snapshot mean BELOW 78.56 mW ONLY under 150ms sensor duty-cycling — BUT its >850 mW Wi-Fi+sensor burst fails the 220 uF STORE buffer (PEAK_BUFFER_FAIL) and continuous preview fails sustained energy.',
            'A0/AR:G08 (continuous 15fps video) and AR:G02/G03/G08/G11 (with 200 mW binocular AR optics) remain PHYSICALLY CONTRADICTED even under F_SCHED, exceeding BOTH the 78.56 mW 6.46mA mid bound AND the 171 mW ideal full-charge 10mA ceiling (zero-compute counterexamples retained).',
        ],
    )
    put('t01_summary.json', summary)
    print('T01 COMPLETE | services:', len(services), '| contradictions:', len(contradictions))
    for gid in FOCUS_SIX:
        print(f"A0:{gid}  F={by_k[('A0',gid,'F')]['mean_mW']:6.2f} ({by_k[('A0',gid,'F')]['margin_mid4_mW']:+7.2f}) | F_OFF={by_k[('A0',gid,'F_OFF')]['mean_mW']:6.2f} ({by_k[('A0',gid,'F_OFF')]['margin_mid4_mW']:+7.2f}) | F_SCHED={by_k[('A0',gid,'F_SCHED')]['mean_mW']:6.2f} ({by_k[('A0',gid,'F_SCHED')]['margin_mid4_mW']:+7.2f}, cap={by_k[('A0',gid,'F_SCHED')]['min_STORE_cap_uF']:6.0f}uF, {by_k[('A0',gid,'F_SCHED')]['energy_verdict']})")

if __name__ == '__main__':
    main()
