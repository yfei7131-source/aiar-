"""Resource proof only. Does not access hardware or contain imaging control code."""
from core import *
import itertools
pinsIO={**dict(zip(range(5,20),range(15))),**dict(zip(range(21,29),[15,16,17,18,19,20,21,26])),**dict(zip(range(30,46),[27,28,29,30,31,32,48,47,33,34,35,36,37,38,39,40])),**dict(zip(range(47,53),range(41,47)))}
def derive():
 check();orig=obj('ICD.json');p=obj('NATIVE.json')['parts'];s=p['PCB1:U1'];n=s['nets'];rows=[]
 assert s['part']==doc('HW')['mcu_sku_lock']['part_number'] and len(set(pinsIO.values()))==45
 for pin in range(1,58):
  g=pinsIO.get(pin);net=n[str(pin)]
  cat='NON_IO' if g==None else 'IN_PACKAGE' if 26<=g<=32 else 'STRAP' if g in (0,3,45,46) else 'ASSIGNED' if net else 'REVIEW_ONLY'
  role='n/a'
  if g!=None:
   role='in' if net.startswith(('ADC','CAM_','DET_','IMU','BTN_','WET_','HW_SHED','U2_INT','I2S_DIN','U0RXD')) else 'bidir' if net.startswith(('USB','I2C')) else 'out' if net.startswith(('SPI_','U0TX','I2S_')) else 'reset' if net=='BOOT0' else 'reserved' if cat=='IN_PACKAGE' else 'unallocated'
  rows.append(dict(pad=pin,gpio=g,net=net,category=cat,direction_intent_at_host=role,approved_new=0))
 table('ce2/GPIO.csv',rows)
 avail=[r['gpio'] for r in rows if r['category']=='REVIEW_ONLY'];optim=[r['gpio'] for r in rows if r['category'] in ['REVIEW_ONLY','STRAP'] and not r['net']]
 assert avail==[36,37] and len(optim)==5
 # Preserve optical SPI, all assigned non-camera pins incl SHED and U2 IRQ. Count only.
 sync=[pinsIO[int(k)] for k,v in n.items() if v.startswith('CAM_')]
 assert sync==[14,15,16]
 tests=[]
 for label,pool,need in [('DVP8 plus clock/reset/pwdn',optim,11),('DVP8 even local sequencing',optim,8),('DVP8 even local sequencing no straps',avail,8),('serial 4 + one inhibit after changing only three current camera signals',sync+avail,5),('serial 4 + inhibit and independent fault input',sync+avail,6),('serial 4 only existing camera conductors',sync,4)]:
  tests.append(dict(model=label,host_pool=pool,need=need,short=max(0,need-len(pool)),injections=math.perm(len(pool),need),approved=False))
 # Dedicated serial would need one additional physical conductor even before interlocks.
 # Counterexample for re-use of 2 existing optical nets: no common module or tri-state proof.
 options=[]
 for b in orig['camera']['budget_hypotheses_only']:
  P=b['w']*b['h']*b['fps']*b['bpp']
  options.append(dict(frame=[b['w'],b['h'],b['fps'],b['bpp']],payload_bps=P,dvp8_clock_MHz_if_20pct_blank=P/8/.8/1e6,serialized_compression_needed_at_8MHz_eff80=P/6.4e6,double_buffer_B=2*b['buffer_bytes'],fit_in_2MiB_before_other_consumers=2*b['buffer_bytes']<=2**21,max_encoded_bytes_at_80pct=math.floor(800000/b['fps'])))
 # Rigid-grid test and sequence enumeration: no inferred physical net assignments.
 order=list(csv.DictReader(open('CONTACT_ORDER.csv',encoding='utf8')))
 assert len(order)==84
 pins={};events=[];seq={}
 for side in 'LR':
  name='J_POGO_'+side;w=orig['native'][name]
  port=p[w['board']+':'+name]['nets'];assert port['5']=='DET_'+side+'_REM' and port['7']==port['8']=='GND'
  pos=[r[2] for r in w['pin_net_xy']]
  def area(q):return max(abs((b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])) for a,b,c in itertools.combinations(q,3))
  targets=[[1.27*(i%4),1.27*(i//4)] for i in range(8)]
  assert area(pos)<1e-7 and area(targets)>4
  pins[side]=dict(layers=['board tail lands','flex breakout and bend','spring/key field','receptacle cell termination'],XY_mm=[pos,None,targets,None],twice_max_triangle_mm2=[area(pos),area(targets)],signed_mappings=0,unknowns='handed keys, pin 1 and view normals, compression/wear, carrier/coplanarity, shear, conductor return, retention and seal, drawings absent',identity_recess_net=port['7'],reverse_recess_net=port['2'])
  for event in ['make','break']:
   pairs=[]
   for row in order:
    if row['side']!=side or row['event']!=event:continue
    a,b=int(row['a']),int(row['b']);pairs.append((a,b))
    assert port[str(a)]==row['net_a'] and port[str(b)]==row['net_b']
    # Only detector hypothetically routed to #7. Other lengths equal, no sequencing credit.
    lead=.13 if 5 in (a,b) else 0
    events.append(dict(**row,assume_DET5_to_recess7_mm=lead,lower_bound_1deg_before_other_errors=lead-math.hypot(3.81,1.27)*math.sin(math.pi/180),lower_bound_2deg_before_other_errors=lead-math.hypot(3.81,1.27)*math.sin(math.pi/90),physical_signoff='BLOCKED'))
   count=0
   for perm in itertools.permutations(range(1,9)):
    if all(perm.index(a)<perm.index(b) for a,b in pairs):count+=1
   assert len(pairs)==21 and count==48
   seq[side+'_'+event]=dict(permutations=40320,partial_order_compatible=count,guaranteed=0)
 table('ce2/contact84.csv',events)
 f=orig['native']
 def wires(k):return {int(x):v for x,v,_ in f[k]['pin_net_xy']}
 mapping=[]
 for source,dest in [('J_TAIL_1','J_TAIL_3'),('J_FPC_R1','J_FPC_L1'),('J_FPC_R2','J_FPC_L1')]:
  a,b=wires(source),wires(dest)
  for h,N in a.items():
   if N:
    m=[j for j,v in b.items() if v==N]
    mapping.append(dict(source=source,pin=h,net=N,dest=dest,same_name_options=m,mirror_bad=b[len(b)+1-h]!=N,straight_bad=b[h]!=N,decision='NAME_ONLY'))
 table('ce2/FPC.csv',mapping)
 # Proof obligations only. Any broken condition must inhibit. A failed series path alone is insufficient to enable.
 fault=[]
 for fault_id in ['none','switch_A_weld','switch_B_weld','both_weld_common','clock_pin_backfeed','indicator_open','invisible','watchdog_timeout','reset','withdraw','wet_half_mate','sense_stuck']:
  for request in [False,True]:
   safe=request and fault_id in ('none','switch_A_weld','switch_B_weld')
   # Evaluate off state as well as demanded state. Failure to diagnose a welded switch is not certified.
   weld1=fault_id in ('switch_A_weld','both_weld_common');weld2=fault_id in ('switch_B_weld','both_weld_common')
   A=(safe and fault_id=='none') or weld1;B2=(safe and fault_id=='none') or weld2
   potential=(A and B2) or fault_id=='clock_pin_backfeed'
   fault.append(dict(fault=fault_id,abstract_demand=request,required_inhibit=not (request and fault_id=='none'),possible_energy=potential,counterexample=potential and not (request and fault_id=='none'),physical='NOT_RUN'))
 table('ce2/privacy.csv',fault)
 record('ICD.json',dict(version=version,parent=orig['version'],connector_facts=orig['native'],mapping='FPC.csv name matching only. Bare boards cannot prove a cable. contact84.csv assumes recessed DET for screening only.',pogo=pins,order_counts=seq,resources=tests,camera=options,privacy=orig['camera']['prior']['privacy'],fault_model='Two monitored independent series cuts assumed, no common-cause immunity. Detection ideal except injected counterexamples. Power + clock + IO isolation, <50mV verify, fail-closed indication until discharged, external legal/physical visibility, fresh consent after fault all required. No implementation.',serial='Arducam Mega SPI comparison only, 8MHz, 56..136mA 3MP listed. 184.8..448.8mW at assumed 3.3V before conversions; overhead and peak unknown. Resource count does not validate mux, return, timing, optics, privacy or mechanical fit.',capture=False,status='BLOCKED'))
 print(seq,tests[-3],options[0])
if __name__=='__main__':derive()
