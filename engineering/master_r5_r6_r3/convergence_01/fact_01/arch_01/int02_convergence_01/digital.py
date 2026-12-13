"""Digital screens. Units V, mA, kOhm, mm. No solver, CAD write, physical or production claims."""
from facts import *
from itertools import combinations,product
def electrical(F,sl):
 for tag,z in sl.items():
  m=pmap(F[z['PCB']+':'+z['charger']])
  assert m==dict(zip('123456789',['VBUS_5V','ISET_'+tag,'NTC_'+tag,'GND','','','VSET_'+tag,'VBAT_SW_'+tag,'GND']))
 def eq(v,t,b,h,driver):return v*(1+t/b)+t*(v-driver)/h
 def corner(d):
  a=[eq(v,20*t,13.7*b,10000*h,d) for v,t,b,h in product((1.248,1.252),(.999,1.001),(.999,1.001),(.99,1.01))]
  return [round(k(a),7) for k in (min,max)]
 assert F['PCB1:R_SHED_HYS']['value']=='10M_1pct'
 sh=dict(source='PCB1 U19.2/3 + R_SHED_V1/V2/HYS and REF3312 net label. tlv9022 pp4,11-12.',formula='Vsys = Vs*(1+Rt/Rb) + Rt*(Vs-Vout)/Rh (KCL). Vs at comparison. Ideal stiff outputs 3.3/0 are comparison endpoints only.',trip_nominal_if_high=round(eq(1.25,20,13.7,10000,3.3),7),release_nominal_if_low=round(eq(1.25,20,13.7,10000,0),7),hysteresis_mV=6.6,conditional_falling_range=corner(3.3),conditional_rising_range=corner(0),assumptions='16 corners/state. Rtop and Rbottom ±0.1%, feedback ±1%, Vs 1.25 V ±2 mV sensitivity only. TI offset endpoints specified at 1.8 and 5 V over -40..125°C. No interpolation guarantee. R tolerances unbound. Overlap across different units is not negative hysteresis in one unit.',limitations='Need actual reference tolerance, bias, intrinsic hysteresis, output loading, 10k pullup, partial power and propagation at 10/20 mV. No inferred low-overdrive MAX from 25°C typical ±100 mV. Do not mix divider/reference domains.',device_delay_MAX_ns=U)
 # Independent measurement rows with side sums, not a timing claim.
 ranks={}
 for i,j in combinations(range(4),2):
  labels=('RB','RR','LB','LR')
  # Distinct sides break both null modes, observing the same side twice leaves the other unobserved.
  ranks[labels[i]+'+'+labels[j]]=len({i//2,j//2})+2
 def sums(t):return [t[0]+t[1],t[2]+t[3]]
 a=[6,6,6,6];b=[11,1,6,6];assert sums(a)==sums(b) and max(a)<10<=max(b)
 gauge=dict(channels=['RB','RR','LB','LR'],example_mA=[a,b],same_gauge_mA=sums(a),opposite_peak_decisions=True,ideal_rank_with_additional_simultaneous_branch_pair=ranks,limit='Ideal rank only. Gauge charge blindness and bandwidth invalidate real-time deduction. Require four independent signed, time-aligned paths.')
 ts={}
 for k,vl,vh in [('cold_rise',990,1090),('cold_exit',830,930),('hot_fall',176,200),('hot_exit',208,232),('disable',40,60),('enable',65,85)]:
  ts[k]=dict(mV=[vl,vh],resistance_kohm=[round(vl/39.5,6),round(vh/36.5,6)])
 t=dict(source='bq25170 SLUSDJ8A pp3,7,14',VTS='I_bias*R_NTC+Vreturn. Threshold extremes divided by opposite bias extrema 36.5..39.5 uA. Assumes direct NTC to charger GND, no parallel/series, offset or leakage.',thresholds=ts,guaranteed_interior_after_both_exit_thresholds_ideal_only_kohm=[round(232/36.5,6),round(830/39.5,6)],offset_10mV_equivalent_kohm_at_38uA=round(10/38,6),limit='No conversion to degC without approved pack sensor response. Check return when protection FET opens. GND and BAT_N distinct. STAT and PG unassigned in all four charger footprints. No firmware status credit. Output short-mode current 12..20 mA below VBAT_SHORT, not an approved cell current. ITERM 10% typical, do not interpolate MAX for 15/19.1k.')
 return dict(HW_SHED=sh,observability=gauge,TS=t,graph=[['A1.cell_limit','A2.protection','A3.connector','VSYS','U19','shed'],['A4.consent','independent_indication','independent_rail_and_clock_gate','sensor'],['VBUS','charger','cell','TS_return','protection'],['heat_sources','skin','G26']],actual_loop='WAIT_EVIDENCE')
def clearance(F):
 out={}
 for b in ('PCB1','PCB2','PCB3'):
  ff={k:f for k,f in F.items() if k.startswith(b+':') and len(f['cr'])==1}
  assert all((z['at']+[0])[2] in (0,90) for z in ff.values())
  gaps=[]
  for i,j in combinations(sorted(ff),2):
   if ff[i]['side']!=ff[j]['side']:continue
   a,c=ff[i]['cr'][0],ff[j]['cr'][0];w=(a['width']+c['width'])/2
   d=[max(x[0]-y[1],y[0]-x[1],0) for x,y in zip(a['xy'],c['xy'])]
   # signed screening only for disjoint rectangle centrelines. No assumption on enclosed graphics.
   gaps.append((round(math.hypot(*d)-w,6),i,j,round(math.hypot(*d),6)))
  a=[g for g in sorted(gaps) if g[0]<.05]
  out[b]=dict(single_rect=len(ff),excluded=[k for k,f in F.items() if k.startswith(b+':') and k not in ff],same_side_pairs=len(gaps),min_screen=sorted(gaps)[0],below_050=a)
 assert len([g for g in out['PCB1']['below_050'] if 'PCB1:TH_SKIN_R' in g and g[0]==.04])==2
 return out
def land(F,n):
 fit=doc('ARCH')['mechanical']['fit'];out=clearance(F)
 f=F['PCB1:U1'];ep=[p for p in f['pads'] if p['id']=='57'];assert len(ep)==1 and ep[0]['size']==[3.4,3.4]
 assert n['boards']['PCB1']['counts']['via']==0
 z=obj('FACT_DELTA.json')['U1_package'];s=z['EP_XY_each']
 qfn=dict(unit='mm',package=z,stage_land=ep[0],land_to_package_EP_rectangle_area_pct=[round(100*3.4**2/x**2,3) for x in (max(s),min(s))],centered_side_difference=[round((x-3.4)/2,3) for x in (min(s),max(s))],limit='Metal rectangle ratio only. Package drawing is not a PCB land prescription. No joint coverage, paste ratio or thermal acceptance inferred. Obtain exact SKU application pattern, thermal path, void limits and inspection.',transverse_nominal_body_to_edge_per_side=(7.8-7)/2,nominal_centered_thickness_to_top_from_opposite_bare_plane_excluding_solder=[1.6,1.7])
 dr=[]
 for uid in ['PCB1:Q1','PCB1:Q2','PCB2:Q5','PCB2:Q6']:
  pads=F[uid]['pads'];center=[p for p in pads if p['at'][0]==0];edge=[p for p in pads if p['at'][0]!=0]
  assert len(center)==2 and all(p['size']==[.52,.66] and abs(p['at'][1])==.45 for p in center)
  assert len(edge)==6 and all(p['size']==[.46,.32] and abs(p['at'][0])==.825 for p in edge)
  dr.append(dict(uid=uid,center_ids=[p['id'] for p in center],native_drain_area_per_mm2=.52*.66,row_center_span_mm=1.65))
 comp=dict(source='TI SLPS521A p1 top view and p10 sections 7.2/7.3',native=dr,order_S1_G1_D2_S2_G2_D1=[1,2,3,4,5,6],stage_vs_TI=dict(terminal_land=[[.46,.32],[.45,.30]],rows_center_span=[1.65,1.95],center_drain_land=[[.52,.66],[.90,.625]],drain_abs_y=[.45,.488],drain_area_difference_pct=round(100*(.52*.66/(.9*.625)-1),3),TI_example_center_stencil=[.85,.59]),consequence='Flag drawing mismatch on both sides. Check mask, drain connection, pad solder area, placement window, heat and yield. No automatic change to staged CAD, no as-built claim.')
 def wson(r):
  f=F[r];pads={p['id']:p for p in f['pads']}
  x,y=pads['1']['size'];w,h=pads['9']['size'];pitch=abs(pads['1']['at'][1]-pads['2']['at'][1])
  gap=abs(pads['1']['at'][0])-x/2-w/2
  return dict(uid=r,EP=[w,h],pitch=pitch,adjacent_copper=pitch-y,lead_EP=round(gap,5),web_if_both_70um_expanded=[round(t-.14,4) for t in (pitch-y,gap)],aperture_AR_if_rect_full_at_100_125um=[round(x*y/(2*t*(x+y)),5) for t in (.1,.125)])
 ws=[wson(r) for r in ['PCB1:U19','PCB1:U7','PCB1:U8','PCB2:U22','PCB2:U23']]
 via=[]
 for d,p in [(.2,.4),(.3,.5)]:
  via.append(dict(hole_pad=[d,p],annulus_nominal=round((p-d)/2,4),pair_space_at_half_pitch=round(.5-p,4),aspect_if_0p8=round(.8/d,4),if_ink_plug_min_center_to_other_opening_edge=round(.35+p/2,4)))
 return dict(courtyard=out,legend='[gap,uid1,uid2,centerline]. Same-face single axis-aligned CrtYd rect pairs. Euclidean AABB lower distance minus half of each stroke. A nonpositive screen needs review. No body or copper inference.',slot=dict(available=fit['available_slot_mm'],required=fit['required_slot_mm'],deficit=.02,status='FAIL',reason='Both .04 at center. Translation alone cannot give .05 on both sides. No board expansion.'),U1=qfn,CSD85301Q2=comp,WSON=ws,TH_cases=via,scope='Separate 0.20/0.40 RFQ and 0.30/0.50 historical holes/pads. Aspect based on nominal thickness only. Ink plug assumes 0.35 measured from annular edge, obtain written definition. No registration/finished hole guarantee. No POFV, VIP or upgraded process assumed.',thermal_path='BQ25170 p3 requires soldered pad with vias to solid GND. Zero staged vias and zones. Named EP net cannot meet this alone. Need ordinary TH escape corridor, backside land/keepout and stack signoff. Do not route.',DFM='BLOCKED')
def mechanical(F,sl):
 arch=doc('ARCH');m=ledger();variants={}
 for v,t in arch['inventory']['by_variant'].items():
  a=t['body_model_mass_g_with_legacy_allowance_once']
  assert abs(t['net_model_mass_g']*1.08-a)<.00012
  spatial={}
  for b in ('PCB1','PCB2','PCB3'):
   q=[x for (w,k),(_,x) in m.items() if v==w and b==x['board'] and x['assembly'].startswith('MOUNTED')]
   known=[x for x in q if all(type(xi) in (int,float) for xi in x['geometry']['body_max_XYZ'])]
   clean=[x for x in known if x['electrical']['scope']=='FORMAL_SOURCE_MATCH' and x['uid'] in F and F[x['uid']]['mpn']==x['exact_MPN']!=U]
   spatial[b]=dict(mounts=len(q),known_body=len(known),narrow_matching_subset=len(clean),sum_body_rectangles_mm2=round(sum(math.prod(x['geometry']['body_max_XYZ'][:2]) for x in clean),4),max_Z_subset_mm=max([x['geometry']['body_max_XYZ'][2] for x in clean],default=U))
  variants[v]=dict(indexed=spatial,modeled_g=a,remaining_to_50_g=round(50-a,4),exclusive_to_40_g=round(40-a,4),if_external_binocular_mass_added_once_g=[round(a+6,4),round(a+8,4)],actual_g=U)
 loss={k:round((5-3.2)*x['current_mA'][2],6) for k,x in sl.items()};total=sum(loss.values())
 return dict(variants=variants,mass_rule='ARCH body proxy includes 8% once. A0 no display. Binocular 6..8 g is a separate sensitivity only when excluded from body, no configuration transfer. Require weighed full configuration, swelling, contact stack and flex bend.',space='Subset sums exclude unknowns, exchanged and unbound entries. No packing feasibility or installed positions inferred. PP lacks matching placements. M09 FAIL unchanged.',prior_heights_OD_only=arch['mechanical']['OD_X1_height_reviews'],WSON_0p8_margin_screen_mm=arch['mechanical']['fit']['WSON_0p8_residual_mm'],thermal=dict(assumptions='Sensitivity point only. All chargers simultaneously at upper programmed current, IN 5 V, OUT 3.2 V. Dissipation proxy (IN-OUT)*I excluding IQ, other losses and foldback. Not an upper limit of the product.',each_mW=loss,total_mW=round(total,6),effective_uniform_transfer_max_K_per_W_if_no_other_heat={str(t):round((41-t)*1000/total,4) for t in [25,35,40]},criterion='For each touch point, sum_i Z_skin_i(t)*P_i for steps or transient convolution, plus environment and uncertainty <=41 C. Include compute/RF, audio, charge, PCM, flex, pogo and cell I²R with simultaneous duty and contact. 520 ms model cannot prove soak. APG historical -0.080 mm WC remains open. No power credit if baseline already >=41.',skin_actual_C=U,status='T02 OPEN'))
if __name__=='__main__':
 F=boards();n=obj('NATIVE_READBACK.json');sl=obj('SAFETY_AND_INTERFACE_DELTA.json')['A2']['slots']
 e=electrical(F,sl);c=mechanical(F,sl);d=land(F,n)
 print('U19',e['HW_SHED']['conditional_falling_range'],e['HW_SHED']['conditional_rising_range'],'TS',e['TS']['guaranteed_interior_after_both_exit_thresholds_ideal_only_kohm'])
 for k,z in d['courtyard'].items():print(k,z['same_side_pairs'],len(z['below_050']),z['min_screen'])
 print('U1 EP ratio',d['U1']['land_to_package_EP_rectangle_area_pct'],'CSD delta %',d['CSD85301Q2']['stage_vs_TI']['drain_area_difference_pct'],'thermal example mW',c['thermal']['total_mW'])
 dump('DIGITAL_FEASIBILITY.json',dict(B1=e,C1=c,D1=d,scope='Read-only native staging and linked analytical subset. Independent native CAD, bench and production release NOT_RUN.'))
