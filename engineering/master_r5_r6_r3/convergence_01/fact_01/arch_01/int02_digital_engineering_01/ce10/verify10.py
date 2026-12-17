"""Offline self-verifier for HALO-INT02-JOINT-10 (runs on repo checkout OR unpacked engineering ZIP)."""
import sys, os, json, csv, io, lzma
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
C10 = BASE / 'ce10'

def rjson(relp):
    return json.loads((C10 / relp).read_text(encoding='utf8'))

def rcsv(relp):
    return list(csv.DictReader((C10 / relp).read_text(encoding='utf-8-sig').splitlines()))

def main():
    # 1. T0 admission
    t0 = rjson('T0.json')
    assert t0[0]['task'] == 'HALO-INT02-JOINT-10' and t0[-1]['result'] == 'ADMIT_DIGITAL_ONLY'
    assert len(t0[0]['bindings']) == 16

    # 2. T01 checks
    t01_s = rjson('t01_summary.json')
    t01_srv = rcsv('t01_services.csv')
    t01_cmp = rcsv('t01_offload_comparison.csv')
    t01_con = rcsv('t01_contradictions.csv')
    assert len(t01_srv) == 540 and len(t01_cmp) == 30 and len(t01_con) > 0
    assert (C10 / 't01_timing.svg').read_text(encoding='utf8').startswith('<svg ')
    assert abs(t01_s['bound_mid4_mW'] - 78.5567) < 0.02

    # 3. T02 checks (including raw compressed waveform sanity)
    t02_s = rjson('t02_summary.json')
    t02_hf = rcsv('t02_hf.csv')
    t02_lf = rcsv('t02_lf.csv')
    assert len(t02_hf) == 108 and len(t02_lf) == 14
    assert abs(t02_s['ce9_counterexamples_reproduced']['F1_return_RR_mA'] - 15.74011) < 0.01
    assert abs(t02_s['ce9_counterexamples_reproduced']['F2_bothcaps_RR_mA'] - 10.00670) < 0.01
    assert abs(t02_s['ce9_counterexamples_reproduced']['F2_common_RR_mA'] - 13.28292) < 0.01
    assert t02_s['F3_results_h0p5ns_RR']['choke_short']['status'] == 'FAIL'
    xz_files = list((C10 / 'lab').glob('*.xz'))
    assert len(xz_files) >= 30
    # Decompress sample waveform to confirm readability
    sample_raw = lzma.decompress((C10 / 'lab/F3_common_h1.xz').read_bytes())
    assert len(sample_raw) > 1000

    # 4. T03 checks
    t03_s = rjson('t03_summary.json')
    t03_44 = rcsv('t03_44_blocks_map.csv')
    t03_bom = rcsv('iso/Mobile10_BOM.csv')
    assert len(t03_44) == 44
    assert [int(r['original_order']) for r in t03_44] == list(range(1, 45))
    assert t03_s['device_closed_count'] == 24 and t03_s['retained_X_count'] == 20
    assert t03_s['mobile10_non_boundary_erc'] == 0 and t03_s['gpio_psram_conflicts'] == 0
    assert (C10 / 'iso/Mobile10.kicad_sch').exists() and (C10 / 'iso/Mobile10.kicad_sym').exists()
    assert len(t03_bom) == t03_s['total_mobile10_parts']

    # 5. T04 checks
    t04_s = rjson('t04_delta_summary.json')
    assert len(rcsv('t04_erc25.csv')) == 25 and len(rcsv('t04_parity159.csv')) == 159
    assert t04_s['erc_accounting']['net_reduction'] == 0 and t04_s['erc_accounting']['verdict'] == 'NOT_IMPROVED'
    assert t04_s['parity_accounting']['net_reduction'] == 0 and t04_s['parity_accounting']['verdict'] == 'NOT_IMPROVED'
    assert len(t04_s['negative_controls']) == 4 and all(c['caught'] for c in t04_s['negative_controls'])
    assert all(p['byte_exact_vs_P'] for p in t04_s['pcb_invariance'])

    # 6. T05 checks
    t05_d = rjson('t05_mic_dfm.json')
    t05_c = rjson('t05_cad_summary.json')
    assert len(t05_d['footprints']) == 4 and all(f['loaded_ok'] for f in t05_d['footprints'])
    assert len(rcsv('t05_port_tolerance.csv')) == 40 and len(rcsv('t05_cad_clearances.csv')) == 30
    assert t05_c['output_fcstd']['reload_valid'] and (C10 / 'iso/MicSection10.FCStd').exists()

    # 7. T06 checks
    t06_s = rjson('t06_summary.json')
    adm = rcsv('t06_admission234.csv')
    acc = rcsv('acceptance.csv')
    assert len(adm) == 234 and all(r['route_authorized'] == 'NO' and r['nominate'] == 'NO' for r in adm)
    assert all(c['passed'] and c['verdict'] == 'REJECT' for c in t06_s['negative_controls'])
    assert len(acc) == 7 and all(r['formal_close'] == '0' and r['accepted'] == 'PENDING_CENTRAL' for r in acc)
    assert (C10 / 'HANDOFF.md').exists() and (C10 / 'sources.md').exists()

    print('VERIFY10 PASS | T0/T01/T02/T03/T04/T05/T06 all invariants verified offline!')

if __name__ == '__main__':
    main()
