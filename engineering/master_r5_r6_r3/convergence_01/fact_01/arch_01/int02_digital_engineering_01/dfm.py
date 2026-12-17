"""Persisted footprint measurements and conditional process calculations. No fabrication exports."""
from geo import *
from itertools import combinations
measure={};holes=[];apg=obj('checks/assembly.json')
N=obj('NATIVE.json')
def poly(t):return pos(t,'at')[:2]+pos(t,'size')+[t[1],t[3],sorted(one(t,'layers'))]
def interval(f,p):
 x,y=world(f,pos(p,'at'));w,h=pos(p,'size')
 if (pos(p,'at')+[0])[2]%180:w,h=h,w
 return [x-w/2,y-h/2,x+w/2,y+h/2]
for i in [1,2]:
 e=load(board(i));f=mapf(e)
 for r,g in f.items():
  k='PCB%d:'%i+r
  q=N['parts'][k]
  if not q['apertures']:continue
  lib=load(next((D/'ecad').rglob(g[1].split(':')[1]+'.kicad_mod')))
  assert sorted(map(poly,many(lib,'pad')))==sorted(map(poly,many(g,'pad')))
  pads=many(g,'pad');cu=[p for p in pads if p[1]];pa=[p for p in pads if not p[1]]
  assert all(one(p,'layers')==['F.Paste'] for p in pa)
  bound=lambda p:interval(g,p)
  gaps=[gap(bound(x),bound(y))for x,y in combinations(cu,2)if v(x,'net')!=v(y,'net') or not v(x,'net')]
  assert min(gaps)>=.09
  typ=q['part']
  if typ=='CSD85301Q2':
   assert sorted([t[1] for t in cu if pos(t,'at')[0]==0])==['3','6']
   for t in cu:
    x,y=map(abs,pos(t,'at')[:2])
    if x:assert x==.975 and pos(t,'size')==[.45,.3]
    else:assert y==.488 and pos(t,'size')==[.9,.625]
   assert len(pa)==2 and all(pos(t,'size')==[.85,.59] for t in pa)
   coverage=.85*.59/(.9*.625)
  elif typ=='ESP32-S3FH4R2':
   assert len(pa)==16 and len(cu)==57 and any(t[1]=='57' and pos(t,'size')==[5.7,5.7] for t in cu)
   coverage=16*1.1**2/5.7**2
  else:
   assert typ in ['BQ25170DSGR','TLV9022DSGR'] and len(pa)==2
   assert all(pos(t,'size')==([.9,1.6] if t[1]=='9' else [.5,.25])for t in cu)
   assert all(pos(t,'size')==[.9,.7] and abs(pos(t,'at')[1])==.45 for t in pa)
   coverage=2*.7/1.6
   if typ=='BQ25170DSGR':
    for v0 in [-.55,.55]:
     x,y=world(g,[0,v0]);envelope=(x-.2,y-.2,x+.2,y+.2)
     obs=[(gap(envelope,interval(bd,t)),nm,t[1])for nm,bd in f.items() if v(bd,'layer')=='B.Cu' for t in many(bd,'pad') if t[1]]
     holes.append(dict(uid=k,hypothetical_xy=[x,y],bottom_pad_AABB_nearest=min(obs),diameter_drill=[.4,.2],aperture_overlap=True,status='BLOCKED',reason='Unapproved via under paste. Clearance screen ignores net, tracks, plating and mask. No via placed.'))
  measure[k]=dict(land=g[1],terminals=len(cu),windows=len(pa),paste_rect_area_fraction=coverage,min_unlike_AABB_mm=min(gaps),if_mask_expanded_70um_each_web_mm=round(min(gaps)-.14,6),pad_shapes=[poly(p)for p in pads] if k in ['PCB1:U7','PCB1:U19','PCB1:Q1'] else 'see native padstack')
assert len(measure)==10 and len(holes)==8
cv=obj('ECAD_DELTA.json')['courtyard']
assert sum(t['before']['screened']for t in cv.values())==12741
assert sum(len(t['before']['violations'])for t in cv.values())==53
assert len([x for x in cv['1']['after']['violations'] if x[0]==.04 and 'TH_SKIN_R'in x])==2
gap_budget=round(15.5-14.6-.72-2*.05-2*.05,5)
assert gap_budget==-.02
m=prev('DIGITAL_FEASIBILITY')['C1'];air=[z for z in apg['near_0p30_mm']if 'APG'in z[1]]
physical=dict(skin_corridor_deficit_mm=-gap_budget,skin='0.90 clear centerline corridor minus 0.72 sensor plus combined stroke debit 0.05 per pair leaves 0.080 for two gaps. Need 0.100. Translation within the overlap cannot solve. FPC datum and sensor functional position stay fixed. No courtyard shrink.',geometry='Centerline axis-aligned same-face rect distances minus half stroke each. Negative means intrusion in this screen. No non-rectangular manufacturing inference.',gage='P1 right-hand transform datum test only. With x toward tail, v down and obverse toward outside, x cross v must point inward. Old right body positions imply opposite handedness. Do not change housing to fit. Confirm datum and drawings, handed flex and keys, stack, acoustic gasket. Historical PCB3 name 6L conflicts with actual 4 copper layers.',FPC='Static flex context only. Fixed left and right dynamic hinge shapes fail OCC validity. Bend, strain, heat and contact transforms unqualified.',APG=air,margin_screen={z[0]:[round(z[2]-t,6) for t in [.05,.10,.15]] for z in air},debit_mm_hypothetical=[.05,.10,.15],prior_APG_WC_mm=-.08,T02=m['thermal'],mass=m['variants'],limit=m['mass_rule'],actual_weight_g=U,actual_skin_C=U,assembly='BLOCKED')
dfm=dict(version=version,drawings=dict(source_map='FACT_COST.json sources by part, revision, access and SHA-256. Local render log P1_pdfium. Geometric calculations use rectangles, rounded corners excluded from area fractions.',CSD='csd85301q2 p10 SLPS521A 7.2/7.3. Copper and paste separately modeled. Four same-net drain pads per device still require copper, current and thermal validation.',DSG='BQ25170 p3, pp32–34 4218900/E 08/2022. TLV9022 DSG0008A pp59–61 same drawing, public cross-check https://www.ti.com/lit/ds/symlink/tlv9022.pdf . Example masks/stencil only. EP thermal connection and vendor-approved process missing.',S3='Espressif S3 v2.2 pp77–78 permits adapting D2/E2 for FH4R2. 5.7 nominal GND EP only. 4x4 1.10 mm apertures on 1.40 pitch are an exploratory stencil, not vendor release. ADC and RF fanout blocked.',asc='https://www.espressif.com/sites/default/files/chips-dxf/ESP32-S3_Footprint.asc',asc_lines='Public web text QFN56_0P4_7B L151,348–406,410,414,522. Local ASC HTTP 403. Full ASC SHA UNKNOWN. Scale from 600000 units / 0.4mm. Radial 5137500 units, terminal 975000 by 330000. No file imported.',S3_edge_test=dict(radial_center_mm=3.425,terminal=[.65,.22],transverse_span_mm=7.5,edge_each_mm=.15,required_each_mm=.2,width_shortfall_mm=.10,status='FAIL_IF_APPLIED. Existing .36x.20 perimeter at 3.30 held, cannot adopt full reference by translation. No waiver.',old_EP_mm=3.4)),measurements=measure,via_screen=holes,process=dict(stencil_assumed_mm=.125,DSG_lead_area_ratio_rect=.5*.25/(2*.125*(.5+.25)),CSD_lead_area_ratio_rect=.45*.30/(2*.125*(.45+.30)),etch_min_mm=.09,physical_stack=U,flags='No change to board or fab rules. Mask web sensitivity independent of actual openings. Via, stencil release, drill tolerances, plating, stack materials and impedance require manufacturer evidence. Four existing VBAT_SW width warnings unmodified. 54 R6R2 warnings remain after 36 rigid frame corrections. See LAND_FRAME_DELTA.json. No assumed 3D links.',copper_layers=[6,6,4],thickness_mm=.8),mechanical=physical)
dump('DFM.json',dfm)
print('libraries',len(measure),'via screen',len(holes),'obstacle under 0.09',sum(z['bottom_pad_AABB_nearest'][0]<.09 for z in holes),'air',min(q[2] for q in air))
