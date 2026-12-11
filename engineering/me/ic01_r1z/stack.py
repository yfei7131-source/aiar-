from preflight import *
assert window==2
z=obj('Z1_DFM_CLEARANCE_AND_THERMAL_DELTA.json')
k=obj('KICAD_WITNESS.json')['objects']
refs={r['ref']:r for r in obj('OD_PCB1_LOCAL.json')}
affected=[]
for a in z['height_underestimates']:
 if a['uid'].startswith('PCB1:') and a['side']=='F.Cu':
  b=refs[a['uid'].split(':')[1]]['box']
  if b[0]>=6.5 and b[2]<=41.5:
   affected.append(dict(**a,box=b,nominal_gap_mm=round(1.07-a['Zmax'],4),WC_screen_mm=round(.74-a['Zmax'],4)))
assert {q['uid'] for q in affected}=={'PCB1:Q1','PCB1:Q2','PCB1:U9','PCB1:U10'}
global_x_gap=min(a[0] for a in k['TH_SKIN_R']['pads'])-max(a[2] for a in k['J_FPC_R1']['pads'])
assert abs(global_x_gap-1.02)<1e-6
dump('STACK_DELTA.json',dict(case='OD_RECON_367 PCB1 F.Cu only',assumptions='Reapply historical X0 new-part screen to inherited packages whose Z estimate changed. Nominal APG 1.070, screening budget 0.740 for x=6.5..41.5. Old y extent and actual APG footprint require registration. No new tolerances assumed. Screen failure is not proof of a physical clash.',affected=affected,NTC_to_FPC1_pad_array_projection_X=round(global_x_gap,4),measured_min_pad_bbox_gap=1.32))
print(len(affected),'fail conservative APG height screen')
