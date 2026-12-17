"""Derive traceability, release holds and CORE §11 denominators from saved native evidence."""
from j import *
a=rows(J/'A_cycles.csv');s=rows(J/'F_stats.csv');slot=rows(J/'C_slots.csv')
controls=rows(J/'C_privacy.csv')
assert len(controls)==80 and sum(q['unsafe_power']=='True' for q in controls)==40
assert len(slot)==32
bp=rows(J/'B_stress.csv')
def by(p,**kw):
 x,=[r for r in rows(J/p) if all(r[k]==v for k,v in kw.items())];return x
def peak(p,k):return float(by(p,key=k,slot='RR')['peak_mA'])
def close(x,y):assert abs(x-y)<1e-5
for k,x in [('p_short',9.086032),('common',8.812927),('hot_minL',9.744288)]:close(peak('B_hf.csv','B_F4_'+k+'_h1_FULL3ms'),x)
for k,x in [('front120',12.968709),('front240',18.047302),('overdrive',13.904476)]:close(peak('B_stress.csv','B4_'+k+'_h1_FULL3ms'),x)
for k,x in [('parity',149),('DRC',0),('opens',0),('ERC',0)]:assert sum(int(r['net']) for r in s if r['kind']==k)==x
for name in ('G02','G08','G11'):
 q=by('A_cycles.csv',case=f'A0_{name}_F_SCHED_stagger_fixed_8');assert q['F4_result']!='MODEL_ONLY'
hs=[
 ('Mass','ce10/t06_mass_cost_thermal.csv at P','39.599 g inherited estimate, 40.17 g earlier partial scenario. Neither includes a qualified F4 or final STORE.','Extra 8 inductors vs F3 plus 8 dampers, four veto blocks, bias/bypass parts and acoustic interfaces unweighed. A0 50g limit, <40g goal and 6..8g optical allocation unverified.','PARTIAL'),
 ('Cost','Mobile11_BOM, C_blocks','0 binding offers. QTY1 fully burdened CNY UNKNOWN.','1500 target and 2000 cap not demonstrated. RFQ WAIT_SEND 0/5.','BLOCKED'),
 ('Thermal','B.py and L.py nominal F4 impedance','4 * 6.46mA^2 * 11.3 ohm = %.4f mW, vs %.4f mW at F3 4 ohm, DC path only.'%(4*6.46**2*11.3/1000,4*6.46**2*4/1000),'No conversion or simultaneous charge temperature bound. G26 41 C skin point unchanged.','BLOCKED'),
 ('FPC','E_exclusions, E_section, D_power','Right M4 projection crosses J_TAIL_1. CE02 axis is reference geometry. Left local solids do not include every board-side blocker.','Keep eyebrow FPC and detachable interfaces. Need a compatible placement, bend envelope, independently qualified harness and acoustic stack.','FAIL'),
 ('Power parts','A_cycles, B_lf, C2_endpoints','C9 has no selected MPN. Offload radio and JPEG sensor not populated on Mobile11.','No mixed-revision functional credit. Lower bound is not routable capacitance.','FAIL')]
tab(J/'F_system.csv',[dict(dimension=k,source=x,result=y,gap=z,status=t) for k,x,y,z,t in hs])
tol=[]
for side in ['R','L']:
 for part in ['M0','M4']:
  for case,offset,height in [('nominal',0,.07),('max_solder',0,.12),('eccentric',math.hypot(.15,.15),.12),('mirror',1.538,.12)]:
   g=part=='M0';H=height+((1.0 if g else .85)+(0 if case=='nominal' else .10))
   tol.append(dict(side=side,part=part,corner=case,height_mm=H,radial_error_mm=offset,radial_path_mm=(.45-(.125 if case=='nominal' else .15) if g else .7-(.25 if case=='nominal' else .275))-offset if (not g or case!='mirror') else 'NOT_TESTED',pad_to_hole_mm=.075 if g else 'NO_PCB_HOLE',board_min_mm=.2 if g else 'NO_PCB_HOLE',status='FAIL_KICAD' if g else 'FAIL_PLACEMENT',machining_limits='UNKNOWN',geometry='M0 fixed NPTH. M4 hypothetical inner aperture, no changes to product.' ))
tab(J/'E_tol.csv',tol)
m=[
('A1','G02 1 Hz 150 ms exposure + codec','ce10/t01_power.py, t01_rails_timeline and ce8/services','A.py A_events.csv A_cycles.csv','96 mid-rate windows, equal payload, retry and phase controls','Corrected A0 43.733mW / 702.954mW peak, 15.763mJ gap vs 0.37026mJ. Legacy-Cpu energy matches.','A0 equivalent continuous preview and C9 FAIL. Supply and waveform must be measured on same device set.','FAIL'),
('A2','G08 15 fps, G11 10ms','ce10/t01_services.csv, ce7/battery.csv','A_bounds.json A_cycles.csv','4 slots, exclusive ideal 171 mW, F4 losses, fixed CPU','G08 275.778mW, G11 71.285mW and -4.905ms slack.','No unlimited storage credit. G11 cadence fails even if LF simplified envelope serves the request.','FAIL'),
('B1','Replay peaks and reject truncation','ce10/t02_hf.csv, iso/lab, lab','B.py B_hf.csv B_wave_inventory.csv log/B_no_overwrite.txt','pre-shunt -I(Vslot) both polarities, two edge grids, 3ms/15us','All 3 old failures and F3 short reproduced, common verified, separate truncation refused.','Native model replication only. BW provenance open.','PASS_SCOPED'),
('B2','TB6 strictly <10mA each branch','ce10/t02_spice.py, t02_probe_trace.csv','iso/spice wave B_hf.csv B_stress.csv stress.py','F4 split sections, tolerance, return and bypass, independent veto and stuck control','Short 9.086mA. 120pF both leads ahead of filter 12.969mA, 240pF 18.047mA. Late sense 13.904mA.','F3/F4 not safe. Require real terminal C matrix, cutoff dynamics, SOA, sensor bandwidth and independent fault proof.','FAIL'),
('B3','Energy reachability','A_events.csv, ce7/battery.csv','L.py B_lf.csv wave','14 periodic cases x 2 steps, 4 slots, precharge, unplug, asymmetric removals/recovery, cold, DCIR, disabled, open','13/14 fine-step scenarios lose service including deliberate monitor trip. G11 only conditional.','Voltage proxy is optimistic, no active isolated converter or output regulation proof.','FAIL'),
('C1','44 block IDs, physical pin and driver review','ce10/t03_44_blocks_map.csv and Mobile10','C_sources.csv C_blocks.csv C2_endpoints.csv C_refs.json C2_refs.json iso/rev2 raw/C11b.net','vendor pin tables and native KiCad. 24 reviewed before retained cases','225 components 834 connected, no annotation warning. 13 supply ERC still open. 20 retained X, 20 unproven, 4 returned.','LP ballout, oscillator order code, DVP timing and radio/sensor equivalence remain open.','PARTIAL'),
('C2','Cold start, charge, USB, privacy','C2.py, A, B, per-slot inputs','audit.py C_slots.csv C_faults.csv C_privacy.csv','32 DC bounds and 80 logic combinations including stage faults','40 unsafe model states, no sensor operated. Charge headroom, bias-open and reverse veto incomplete.','No isolated qualified silicon for X1..12,20..23,30..33. Need independent fail-dark interlock and source chain.','FAIL'),
('D1','Eliminate only NC and audit differences','ce10/t04_parity159.csv and t04_ecn.csv','D.py D_allow.csv D_invariance.json D_controls.json ecad/kicad_project raw/D* raw/F*','two native views, whitelisted UUID/hash and pad audit, reverse patch','159 to 10, 149 eliminated 0 new. 74 NC, 75 field reports.','10 microphone pins require ECN. No net changes on copper.','PASS_SCOPED'),
('D2','25 supply issues','ce10/t04_erc25.csv','D_power.csv raw/*S.net','all nets, actual pin types and source hypotheses','25 retained. Zero local power_out on each flagged net.','No PWR_FLAG. Need verified cross-board harness, domains and sources.','FAIL'),
('E1','10 mic differences, >0 clearance and DFM','ce10/t05_port_tolerance.csv, PUI p6-7','E_allow.json iso/PUI1 iso/PUI2 raw/E1.json raw/E2.json E_tol.csv','isolated same fixed hole. Reject conflicts','0.075 vs 0.200mm; PCB1 dangling ground. 443/312 opens.','Two rejected trials only. No NPTH or trace edit authorized.','FAIL'),
('E2','M4 PDM and zero intersections','MicSection10 mechanical/HALO.FCStd, Knowles rev B','E_cad.json E_section.csv E_exclusions.json iso/Section11.FCStd iso/Study.pretty','full available 114 shapes, aperture and offset controls, 0.1mm PCB grid restricted local search','R/L 1.74/1.59mm axial. R 0.1089 mm3 overlap with axis reference. Both board sites blocked.','No permission to relocate fixed objects. Need PDM chain, vendor tolerances, gasket, FPC and acoustic validation.','FAIL'),
('F1','Same rules per-item regression and route veto','ce10/t06_admission234.csv and J11 section 2','F.py F_nets.csv F_items.csv F_stats.csv F_delta.json F_negative.json','10.0.8 P and tested copies, all severities. Endpoints, wrong pin, driver, cross-net and copper digest controls','25/53/812 unchanged, 7+7 changed open representatives. 234 no authorizations.','No improvement beyond D. 6 B-grade nets remain blocked.','PASS_SCOPED'),
('F2','Product ceilings, heat and FPC','ce10/t06_mass_cost_thermal.csv','F_system.csv','delta BOM, DC loss and OCC fit limits','Partial mass and cost, no thermal proof.','No product release or promotion.','BLOCKED')]
tab(J/'MATRIX.csv',[dict(id=k,criterion=r,source_at_P_or_named=a,design_and_evidence_at_C=b,method_limits=c,result=d,exit_gap=e,status=f,layer='DIGITAL_ONLY') for k,r,a,b,c,d,e,f in m])
R=[get(p) for p in (J/'log').glob('*.json')];t=sum(a['s'] for a in R)
eff=dict(scope='J11 logged native children, elapsed seconds only; code generation, shell setup, packaging and sync time not covered. Priorities per invocation. No token extrapolation.',logged=len(R),covered_s=round(t,4),seconds={k:round(sum(a['s'] for a in R if a['category']==k),4) for k in ['P0','P1']},P0_pct=round(sum(a['s'] for a in R if a['category']=='P0')*100/t,2),P2_P3='UNKNOWN',total_coverage='UNKNOWN',closed_unique=0,accepted_packages='0/6 pending central review',measured_product_attainment='0/6 physical package demonstrations, all unmeasured',digital_coverage='12/13 grouped matrix rows with digital checks; F2 lacks product validation',reuse='16/16 pinned P inputs, plus dependency index',gratuitous_repeats='0/110 recorded native runs; total research fraction UNKNOWN',accepted_per_hour='UNKNOWN',closures_per_hour='UNKNOWN',archive='1 required. Verified fraction reported outside A after actual readback.',speedup='UNKNOWN')
dump(J/'CORE11.json',eff);print(eff['P0_pct'],len(R),len(m))
