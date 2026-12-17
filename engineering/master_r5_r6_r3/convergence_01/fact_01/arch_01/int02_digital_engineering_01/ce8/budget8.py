"""Same-function event scheduling. Units mW, ms, mJ, Wh, V, mA. No missing condition is a pass."""
from base8 import *
td='research/INT-02/CR01-R5-R6-R3/HALO-INT02-JOINT-08/'
six='G01 G02 G03 G08 G10 G11'.split()
# Service payloads per second in each direction. G10: equal workload pressure only; FH4R2 has no BR/EDR.
# BLE LE2 70% and WiFi 54 60% are assumptions; padded minimum event durations retained.
#       upload   downlink   offload extra tx/rx          CPU fraction during non-RF wait, measured UNKNOWN
service={
'G01':(256000,256000,8000,8000,.55),'G02':(262144,8192,8192,8192,.42),
'G03':(256000,256000,8000,8000,.55),'G04':(640,2560,640,640,.64),
'G05':(32000,800,1600,800,.48),'G06':(1600,64000,800,1600,.64),
'G07':(640,2560,640,640,.64),'G08':(3932160,8192,32768,8192,.55),
'G09':(256,512,256,256,.78),'G10':(256000,256000,8000,8000,.55),
'G11':(16384,8000000,8192,65536,.70),'CC':(32640,3360,2240,1440,.58),
'W':(0,512,0,0,1),'ST':(0,256,0,0,1),'SL':(0,0,0,0,1)}
def original():
 f=rows('ce7/routes.csv');sel=[x for x in f if x['phase']=='A0'and x['id'].startswith('G')]
 assert len(sel)==len({tuple(x[k]for k in ('id','route','corner','state'))for x in sel})==880
 z=list(csv.DictReader(git('show',Z+':'+td+'A0_MARGIN.csv').decode().splitlines()));records=[]
 for q in z:
  g=q['function'];a=[x for x in sel if x['id']==g]
  assert len(a)==80
  m=[float(w['ceiling_rail_mW'])-float(w['demand_mW'])for w in a]
  diff=max(abs(s-float(x['margin_mW']))for s,x in zip(m,a))
  assert diff<1e-6 and max(abs(float(q['demand_mW'])-float(x['demand_mW']))for x in a)<=5.001e-6
  assert sum(x<0 for x in m)==int(q['negative_count']) and abs(max(m)-float(q['best_of_80_margin_mW']))<=5.001e-6
  for r in 'ABCD':
   y=next(t for t,x in zip(m,a) if x['route']==r and x['corner']=='mid'and x['state']=='four')
   assert abs(y-float(q[r+'_margin']))<=5.001e-6
  records.append(dict(**q,recomputed_max_error_mW=diff,needed_at_A_mid_four_mW=max(0,-float(q['A_margin'])),needed_even_at_best_mW=max(0,-max(m)),old_only='P ce7/routes.csv. Not ongoing capability or corrected airtime'))
 assert [a['function']for a in records if a['negative_count']=='80']==six
 tab('legacy880.csv',records)
def profile(b,mode,rate=1,camera=1,opt=1):
 g=b['id'];T=float(b['period_ms']);cpu=float(b['base_mA']);off=mode=='phone_plus'
 tx,rx,extra,extra_r,f=service[g]
 if off:tx+=extra;rx+=extra_r
 wifi=b['rf'].startswith('WIFI');bps=(54e6*.60 if wifi else 2e6*.70)*rate
 tt=T*tx/bps;tr=T*rx/bps
 if b['rf'].endswith('TX'):tt=max(tt,float(b['peak_ms']))
 else:tr=max(tr,float(b['peak_ms']))
 # one wake per scheduled cycle. Sleep keeps the given RTC current, no RF. Explicit phone wait + in-flight service.
 tw=0 if g=='SL'else(.18 if wifi else .08)
 free=max(0,T-tt-tr-tw);active=free*(f if off else 1);wait=free-active
 other=basecurves[b['phase'],g];p33other=float(other['P33_mW'])-3.3*cpu
 p18=float(other['P18_mW'])*camera;pldo=float(other['ldo_loss_mW'])*camera
 aud=float(other['VSYS_audio_mW']);disp=float(other['display_mW'])*opt
 guard=float(other['monitor_mW']);carried=0;tc=[]
 for typ,dt,amp in [('wake',tw,49.6),('uplink',tt,291 if wifi else 176),('downlink',tr,88 if wifi else 93),('compute',active,cpu),('wait',wait,13.2)]:
  if dt<1e-10:continue
  p33=3.3*amp+p33other
  total=p33+p18+pldo+aud+disp+guard
  tc.append(dict(mode=mode,id=g,phase=b['phase'],component=typ,t0_ms=carried,t1_ms=carried+dt,dt_ms=dt,P33_mW=p33,P18_mW=p18,ldo_loss_mW=pldo,VSYS_audio_mW=aud,display_mW=disp,monitor_mW=guard,power_mW=total))
  carried+=dt
 mean=sum(x['power_mW']*x['dt_ms']for x in tc)/T
 peak=max(tc,key=lambda x:x['power_mW'])
 return tc,dict(mode=mode,id=g,phase=b['phase'],upload_bps=tx,downlink_bps=rx,assumed_goodput_bps=bps,period_ms=T,compute_ms=active,wake_ms=tw,wait_ms=wait,TX_ms=tt,RX_ms=tr,mean_mW=mean,peak_mW=peak['power_mW'],width_ms=peak['dt_ms'],period_mJ=mean*T/1000,duration_s=b['duration_s'],Wh=mean*float(b['duration_s'])/3600000,schedule='INFEASIBLE'if carried>T+1e-7 else'MODEL_ONLY')
def current():
 global basecurves
 basecurves={(x['phase'],x['id']):x for x in rows('ce7/curves.csv')if x['segment']=='rest'}
 services=[];curves=[];reduction=[]
 for b in rows('ce7/budgets.csv'):
  for mode in ['edge','phone_plus']:
   a,m=profile(b,mode);curves+=a
   hi=profile(b,mode,.75,2.1,2.1)[1];lo=profile(b,mode,1.15,.5,.5)[1]
   if mode=='edge':edge=m['mean_mW']
   services.append(dict(**m,title=b['title'],applicability=b['applicability'],glasses=b['glasses'],phone=b['phone']+(' + extra preprocessing and buffering'if mode!='edge'else''),cloud=b['cloud'],service=b['data'],rails=b['rails'],start=b['start'],concurrency='mutually exclusive TX/RX/Wake/CPU, other rails on. CC combines G04/05 once.',scenario_lo_mW=lo['mean_mW'],stress_mW=hi['mean_mW'],stress_schedule=hi['schedule'],scope='P S1-S4 and service assumptions. No validated battery load, codec, link throughput, latency or duration. Error UNKNOWN.',saving_vs_edge_mW=edge-m['mean_mW'],verified='NO'))
   assert m['schedule']=='MODEL_ONLY'
 tab('services.csv',services);tab('events.csv',curves)
 cell=rows('ce7/battery.csv')
 z=[];eq=[]
 for m in services:
  p=m['mean_mW'];g=m['id']
  for y in rows0[m['phase'],g]:
   c=y['corner'];s=y['state'];ar=y['route'];eta=float(y['eta'])
   base=float(y['ceiling_rail_mW']);gap=base-p;T=m['period_ms']
   fit=[w for w in cell if w['corner']==c and w['state']==s];available=sum(float(t['Wh_ocv'])for t in fit)
   iq=dict(A=0,B=.3,C=.6,D=0)[ar]
   src=(p+iq)/eta
   q=sum(float(t['available_mAh']) for t in fit)
   v=available*1000/q;R=sum(float(t['DCIR_ohm'])*(float(t['available_mAh'])/q)**2 for t in fit)
   i=2*src/(v+math.sqrt(v*v-.004*R*src));ib=max(i*float(t['available_mAh'])/q for t in fit)
   good=ib<min(float(y['slot_limit_mA']),10)and gap>0 and c!='full_event_only' and s!='recover'and 'FAIL_BUCK'not in y['result']
   z.append(dict(phase=m['phase'],id=g,mode=m['mode'],route=ar,corner=c,state=s,mean_mW=p,battery_input_mW=src,loss_mW=src-p,minimum_reduction_mW=max(-gap,0),margin_mW=gap,margin_mJ_per_period=gap*T/1000,peak_deficit_mW=max(0,m['peak_mW']-base),peak_window_ms=m['width_ms'],available_Wh=available,DCIR_mW=i*i*R/1000,worst_share_mean_mA=ib,conditional_h=q/i if good else'NA',reason='FAIL_PERIOD' if gap<=0 else 'HOLD pulse/rail/recovery/functional evidence',sustained_pass='NO'))
   if m['mode']=='phone_plus'and c=='mid'and s=='four'and g in six:
    raw=m['mean_mW']+m['saving_vs_edge_mW']
    reduction.append(dict(phase=m['phase'],id=g,route=ar,pre_offload_mW=raw,ceiling_mW=base,required_strictly_more_mW=max(0,raw-base),required_pct=100*max(0,1-base/raw),modeled_net_reduction_mW=m['saving_vs_edge_mW'],residual_mW=max(0,-gap),actual='UNKNOWN. Same payload, extra control and wait. Bench unavailable'))
   if ar=='A':
    for nr in (1,2):
     # Independent guards model E1/E2. Maximum power transfer with zero diode drop, best possible point and low R.
     lim=sum(250*float(w['OCV_V'])**2/(nr*607.6+float(w['DCIR_ohm']))for w in fit)
     rail=.85*lim
     # E USB path, service only when separate USB contract and conversion verified.
     usb=4.75*400*.86-3
     eq.append(dict(phase=m['phase'],id=g,mode=m['mode'],variant='E'+str(nr),corner=c,state=s,ideal_R_limit_mW=lim,rail_at85_mW=rail,mean_mW=p,battery_period_mJ=(rail-p)*T/1000,usb_400mA_ceiling_mW=usb,usb_period_mJ=(usb-p)*T/1000,usb_peak_margin_mW=usb-m['peak_mW'],required_USB_mean_mA=(p+3)/(.86*4.75),required_USB_peak_mA=(m['peak_mW']+3)/(.86*4.75),usage='USB physically present only. Ideal screening, no CC/thermal/UVLO qualification, short/wet must veto. No untethered credit.'))
 assert len(z)==4800 and len(eq)==2400 and len(reduction)==48
 tab('ABCD.csv',z);tab('reduction.csv',reduction);tab('E_boundary.csv',eq)
 print([(r['id'],round(r['pre_offload_mW'],2),round(r['modeled_net_reduction_mW'],2),round(r['residual_mW'],2))for r in reduction if r['phase']=='A0' and r['route']=='A'])
 print('phone',[(r['id'],round(r['mean_mW'],2),round(r['peak_mW'],2))for r in services if r['phase']=='A0'and r['mode']=='phone_plus'])
 print('worst usb',min(t['usb_peak_margin_mW'] for t in eq))
rows0=defaultdict(list)
for r in rows('ce7/routes.csv'):rows0[r['phase'],r['id']].append(r)
if __name__=='__main__':original();current()

