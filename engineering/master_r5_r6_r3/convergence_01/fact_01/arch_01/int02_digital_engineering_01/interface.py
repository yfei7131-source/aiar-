"""I1 requirements monitor. No sensor, capture path, output driver or firmware."""
from geo import *
from itertools import product
def monitor(state,lawful,consent,press,indicator_ok,rails_ok,watchdog,kill_ok,reset):
 # A new deliberate request is required after any reset or lost condition.
 if reset:return 'LOCKED'
 if not (rails_ok and watchdog and kill_ok):return 'FAULT'
 if state=='FAULT':return state
 if not lawful or not consent:return 'LOCKED'
 if state=='LOCKED':return 'READY' if not press else 'LOCKED'
 if state=='READY':return 'ANNOUNCE' if press else state
 if not indicator_ok:return 'FAULT'
 return 'PERMITTED'
def check_fpc(o):
 hw=doc('HW')['cross_board_connectors_live']
 for n in ['J_FPC_R1','J_FPC_R2','J_FPC_L1']:
  assert o[n]==hw[n] and set(o[n])==set(map(str,range(1,26)))
 for r in hw['J_TAIL_1_and_3']:
  assert o['J_TAIL_1'][r['pin']]==r['PCB1_J_TAIL_1']==o['J_TAIL_3'][r['pin']]==r['PCB3_J_TAIL_3']
def model():
 a=prev('INTERFACE_BUDGET');ref=prev('NATIVE_READBACK')['connectors']
 parts=obj('NATIVE.json')['parts']
 pins={k:parts[vv['board']+':'+k]['nets']for k,vv in ref.items()};check_fpc(pins)
 outp={};total=0
 for k,g in ref.items():
  i=int(g['board'][-1]);f=mapf(load(board(i)))[k]
  pads={p[1]:p for p in many(f,'pad') if p[1]}
  expected={str(p['pad']):('' if p['net']=='NO_NET' else p['net']) for p in g['pins']}
  assert expected==pins[k] and set(pads)==set(expected) and v(f,'layer')==g['side']
  q=[]
  for p in g['pins']:
   n=str(p['pad']);xy=world(f,pos(pads[n],'at'))
   assert math.dist(xy,p['xy'])<1e-5
   q.append([n,expected[n],xy]);total+=1
  outp[k]=dict(board=g['board'],side=g['side'],pin_net_xy=q)
 assert total==111
 u=parts['PCB1:U1']['nets'];idle=sorted(int(t)for t in u if not u[t])
 rs=a['A4']['resources'];assert idle==rs['no_net_pads']
 remain=set(idle)-set(rs['reserved_in_package'])
 unstrapped=remain-{x[0] for x in rs['straps_pad_GPIO']};assert unstrapped=={41,42} and len(remain)==5 and 28 not in remain
 for x in a['A4']['same_name_links']:
  assert u[str(x['U1_pad'])]==pins[x['connector']][str(x['pin'])]==x['name']
 shared=set(pins['J_FPC_L1'].values())&(set(pins['J_FPC_R1'].values())|set(pins['J_FPC_R2'].values()));shared.discard('')
 assert sorted(shared)==prev('NATIVE_READBACK')['brow']['shared']
 rows=[]
 for hand,g in a['A3']['sides'].items():
  data=g['rows'];po=pins['J_POGO_'+hand]
  assert [po[str(k)]for k in range(1,9)]==[t['board_net']for t in data]
  assert po['5']=='DET_'+hand+'_REM' and po['7']==po['8']=='GND'
  for d in ['make','break']:
   for first,last in product(data,data):
    if (first['make_group']-last['make_group'])*(1 if d=='make' else -1)>=0:continue
    rows.append(dict(side=hand,event=d,a=first['pad'],b=last['pad'],net_a=first['board_net'],net_b=last['board_net'],lead_min_mm=U,skew_max_s=U,verified=False))
 table('CONTACT_ORDER.csv',rows)
 # Worst offset budget for the recessed pair only. No geometrical inference from numbering.
 budget=[]
 for angle,vel in product([0,1,1.5,2],[50,250,1000]):
  m=.13-math.hypot(3*1.27,1.27)*math.sin(math.radians(angle))
  budget.append(dict(tilt_deg=angle,withdrawal_mm_s=vel,remaining_mm=m,exclusive_us_if_all_other_errors_zero=1e6*m/vel if m>0 else 'NO_ORDER_GUARANTEE'))
 states=['LOCKED','READY','ANNOUNCE','PERMITTED','FAULT'];counts=Counter()
 for s in states:
  for inp in product([False,True],repeat=8):
   q=monitor(s,*inp);counts[s+'->'+q]+=1
   law,user,key,vis,pwr,wd,cut,rst=inp
   if q=='PERMITTED':assert s in ('ANNOUNCE','PERMITTED') and all((law,user,vis,pwr,wd,cut,not rst))
   if rst or not user or not vis or not cut:assert q!='PERMITTED'
   if s=='FAULT' and not rst:assert q=='FAULT'
 assert counts['ANNOUNCE->PERMITTED'] and counts['PERMITTED->FAULT'] and counts['PERMITTED->LOCKED']
 trace=['LOCKED']
 for key,led,user in [(1,0,1),(0,0,1),(1,0,1),(0,1,1),(0,1,0),(1,1,1)]:trace.append(monitor(trace[-1],True,user,key,led,1,1,1,0))
 assert trace==['LOCKED','LOCKED','READY','ANNOUNCE','PERMITTED','LOCKED','LOCKED']
 modes=[dict(w=w,h=h,fps=f,bpp=b,payload_Mbit_s=w*h*f*b/1e6,DVP8_min_clock_MHz=w*h*f*b/8e6,buffer_bytes=w*h*b//8,serial_min_Mbit_s_if_80pct=w*h*f*b/.8e6)for w,h,f,b in [(320,240,15,8),(640,480,30,16),(1280,720,30,16)]]
 dump('ICD.json',dict(version=version,native=outp,pins=total,shared_names_only=sorted(shared),release='BLOCKED',Pogo=dict(prior=a['A3'],four_segments=['PCB land verified','flex fanout UNKNOWN','keyed plug hand UNKNOWN','target + pack termination UNKNOWN'],layers_signed=False,handedness='Global axes and contact key absent for both hands. Board 5 DET to target 7 would leave 5040 permutations per side, 25401600 joint before geometry. No interchange assumption.',pair_tests=len(rows),bounds=budget,limits='Sensitivity speeds only. Debits including contact height, preload, bounce, wear and compliance still UNKNOWN. Require two-sided force vs travel, aged mOhm, sweat, fatigue, ground before power. No hotplug permission.'),camera=dict(prior=a['A4'],budget_hypotheses_only=modes,exclusions='No blanking or packet overhead in DVP floor. Serial efficiency illustrative. No sensor, legal allocation, channel rate, frame buffering or clock proof.',pins_short={'data_only_even_with_straps':8-len(remain),'data_and_XCLK_PWDN_RESET_without_straps':11-len(unstrapped)},readiness=False),privacy=dict(status='REQUIREMENTS_MODEL_ONLY',checks=sum(counts.values()),transitions=counts,trace=trace,independent_path='A separate normally disabled hardware supervisor must prove affirmative informed consent and visibly recognizable outward indication before energy or clock. Independent series power and clock inhibits with feedback, reset asserted, I/O isolated, prevent backfeed. Loss of light, monitor disagreement, withdrawal, brownout or watchdog loss immediately inhibit both, invalidate buffers, indicate through rundown. Verify no light false positives, timeout, shorted enable, stuck clock, single-fault residual energy and reset lockout. User release then fresh action required. Firmware cannot override. No truth assumed for these inputs from PCB nets.',missing='No qualified circuit, fault coverage, indicator intensity, termination delay or measured isolation. No implementation or capture.')))
 print(total,len(rows),len(shared),sum(counts.values()),trace)
if __name__=='__main__':model()
