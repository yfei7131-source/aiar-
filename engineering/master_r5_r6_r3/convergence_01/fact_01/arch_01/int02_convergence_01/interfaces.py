"""Interfaces. Abstract requirements and counterexamples only. No acquisition code."""
from stage import *
import itertools
def pogo(n):
 c=n['connectors'];sides={}
 for side in 'LR':
  r='J_POGO_'+side;ps=c[r]['pins']
  assert [p['pad'] for p in ps]==list(range(1,9)) and c[r]['side']=='F.Cu'
  assert all(math.isclose(y['xy'][1]-x['xy'][1],.7) and x['xy'][0]==y['xy'][0] for x,y in zip(ps,ps[1:]))
  assert ps[4]['net']=='DET_'+side+'_REM' and ps[6]['net']==ps[7]['net']=='GND'
  assert ps[2]['net']=='BAT_'+side+'R_N'
  chain=[]
  for p in ps:
   i=p['pad'];route=[]
   for sink in (('J_FPC_L1','J_FPC_R2') if side=='L' else ('J_TAIL_3','J_TAIL_1')):
    route.extend(sink+'.'+str(k['pad']) for k in c[sink]['pins'] if k['net']==p['net'])
   chain.append(dict(pad=i,board_net=p['net'],same_name_only=route,fpc_pad=U,plug_contact=U,target_face=U,make_group=next(j for j,g in enumerate([[7,8],[3],[1,2,4,6],[5]]) if i in g),identity_hypothesis=i,reversal_hypothesis=9-i))
  sides[side]=dict(board=c[r]['board'],face='F.Cu',xy_first_last_mm=[ps[0]['xy'],ps[-1]['xy']],rows=chain,mating_transform=U,signed_chain_count=0)
 assert sides['L']['rows'][4]['same_name_only']==['J_FPC_L1.10','J_FPC_R2.8']
 assert sides['R']['rows'][4]['same_name_only']==['J_TAIL_3.8','J_TAIL_1.8']
 span=math.hypot(3*1.27,1.27);r=.18-.05
 return dict(status='UNKNOWN_WAIT_EVIDENCE',sides=sides,geometry='Both 1x8 0.70 mm PCB flex lands span 4.90 mm. 2x4 RFQ 1.27 mm mating field spans 3.81 by 1.27. A rigid rotation or reflection cannot convert collinear pads to two rows. Require signed fanout and plug and target face views with pin 1, axes, key, layer, bend and insertion direction for EACH hand.',ambiguity='Identity connects recessed 7 to ground. Full 1D reversal connects it to VBAT pad 2. Neither establishes the 2D fanout. 7! = 5040 unfiltered permutations remain even if 5 maps to 7. No physical selection. Right DF40C plug/socket property conflict in FACT_DELTA.',sequence='Groups are a conservative verification proposal. Make in ascending order, break in reverse with DET first to break, ground pair last. Require all intergroup pairs in each direction. Both ground pins and BAT_N before intermediate pins. Keep power inhibited through wet, skew, bounce and partial engagement. Never rely on firmware to isolate removal.',worst_case=dict(source='evidence.POGO and s4 ICD draft. RFQ targets only.',recess_mm=[.13,.23],nominal_stroke_mm=.48,corner_diagonal_mm=round(span,6),DET_best_possible_tilt_bound_deg_exclusive_at_zero_other_errors=round(math.degrees(math.asin(r/span)),5),example_debit_mm_at_2deg=round(span*math.sin(math.radians(2)),5),other_error_budget_mm_at_1deg=round(r-span*math.sin(math.radians(1)),5),rule='For each pair each direction use the guaranteed signed travel difference minus span*sin(tilt), coplanarity, carrier, flex, preload, wear and dynamic bounce/skew allowances. Require remainder >0 and for early break remainder/v_max > worst detection + isolation time. Recess alone supplies no ground lead. Verify remaining stroke/force and aged contact R under current, pulse energy and ingress.',measured_min_margin=U,force_stroke=U,bounce=U,consequence='2 degrees is a counterexample to an unconstrained tilt assumption, not measured tilt. Even nominal 0.48 - 0.23 = 0.25 mm is only an arithmetic residual if both share a datum.'))
def camera(n):
 pins=n['ic']['U1']['pins'];c=n['connectors'];nc=[int(i) for i,v in pins.items() if not v]
 assert n['ic']['U1']['value']=='ESP32-S3FH4R2'
 assert set(nc)=={8,28,30,31,32,33,34,35,41,42,51,52}
 assert n['ic']['U5']['pins']=={'1':'1V8','2':'GND','3':'3V3','4':'3V3'}
 b=next(t for t in csv.DictReader(io.StringIO(raw('BOM').decode('utf-8-sig'),newline='')) if t['id']=='U5-13')
 links=[]
 for r,pp,i,g in [('J_FPC_R2',1,19,14),('J_FPC_R2',2,21,15),('J_FPC_R2',3,22,16),('J_FPC_R1',12,23,17),('J_FPC_R1',13,24,18)]:
  j=c[r]['pins'][pp-1];assert j['net']==pins[str(i)] and 'U1.'+str(i) in j['same_board_peers']
  links.append(dict(name=j['net'],connector=r,pin=pp,U1_pad=i,GPIO=g,PCB1_segments=j['board_segments_of_net'],sensor_pin=U))
 names={z['net'] for k,f in c.items() if k.startswith('J_FPC') for z in f['pins']}|set(pins.values())
 absent=['CAM_D'+str(z) for z in range(8)]+['CAM_XCLK','CAM_PWDN','CAM_RESET','AVDD','DVDD','DOVDD']
 assert not names.intersection(absent)
 # Independent predicates of a paper interlock; no I/O, no sensor or MCU actions.
 tests=['informed_local_authorization_present','legal_context_and_consent','no_revocation','visible_preindication_verified','indicator_current_window_ok','no_short_or_occlusion','cable_intact','rails_monitored','reset_clear','independent_watchdog_ok','shed_clear','no_backfeed']
 traces=Counter()
 for bits in itertools.product((0,1),repeat=len(tests)):
  request_permitted=all(bits[:3]);healthy=all(bits[3:])
  verdict='eligible_for_later_review' if request_permitted and healthy else 'require_off'
  assert (verdict=='require_off')==any(x==0 for x in bits)
  traces[verdict]+=1
 return dict(status='BLOCKED',bom_expression=b['mpn'],module_MPN=U,authoritative_pinout=U,same_name_links=links,missing_explicit_ICD_names=absent,absence_limit='String audit of connector and U1 assignments. No alias or unseen sensor assumed.',resources=dict(source='s3 public ESP32-S3 v2.2 pp13,16-17,21-22,26,31-33',no_net_pads=sorted(nc),reserved_in_package=[28,30,31,32,33,34,35],correction='Pad 28 GPIO26 SPICS1 selects in-package Quad PSRAM. Not available despite NO_NET. Pads 8,51,52 are straps. No strap reuse without reset-level proof.',straps_pad_GPIO=[[8,3],[51,45],[52,46]],unstrapped_review_only=[[41,36],[42,37]],approved_new_GPIO=[],optimistic_upper_including_straps=5,unstrapped_upper=2,DVP_minimum_new_data=8,shortfall_data_even_including_straps=3,shortfall_data_XCLK_PWDN_RESET_including_straps=6,alternatives=['Even an oscillator and local reset leave an 8-bit parallel bus deficit. NO_NET connector pads cannot create GPIO.','Serialized bridge or reassignment needs separate architecture authorization, pinout, bandwidth, rail, privacy and timing proofs. No new candidate.']),rails='R1.10/11 expose 1V8/3V3, R1.3/25 and R2.25 GND. U5.3 and .4 at 3V3. No proof of independent switchable sensor rails, logic levels, SCCB pullups, rail sequence, reset polarity, oscillator, line timing, crosstalk or sensor return paths.',privacy=dict(trace='R2.10 to U2.4 plus R_PRIV_PD.1 on same named net only. Readback cannot independently cut energy or prove visibility.',contract='Require informed, affirmative, revocable authorization and lawful context. Clearly recognizable lens and visible status to user and bystanders before any energy/clock and until off is verified. Preserve exterior and no brow-center LED. If legal basis, indication or diagnostics uncertain, prohibit capture. No automatic restart.',fail_safe='Independent hardware must inhibit all sensor rails and clocks by default, prevent data-line backfeed and force <0.05 V rails and XCLK off at withdrawal, shed or any fault. Indicator open/short, blocked visibility, reset/hang, half-mate and stuck-on power/clock path require independent fault containment. Verify decay and response upper bounds, no indicator gap, latch until fresh consent. Bounds and circuitry UNKNOWN.',predicates=tests,abstract_truth_table_counts=dict(traces),level='Requirements consistency only. Every invalid state requires off. Unknown inputs fail closed. Single all-true combination authorizes no capture.',actual_hardware='NOT_RUN',acquisition_implemented=False))
if __name__=='__main__':
 n=obj('NATIVE_READBACK.json');p=pogo(n);c=camera(n)
 print('L/R mapping rows',[len(t['rows']) for t in p['sides'].values()],p['worst_case'])
 print(c['same_name_links'],c['resources'],c['privacy']['abstract_truth_table_counts'])
 dump('INTERFACE_BUDGET.json',dict(S2_sha256=sha((D/'NATIVE_READBACK.json').read_bytes()),A3=p,A4=c))
