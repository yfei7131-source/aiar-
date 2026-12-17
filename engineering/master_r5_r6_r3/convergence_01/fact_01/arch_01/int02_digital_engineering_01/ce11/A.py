"""Same payload, fixed work, cycle integration. All mW at load rails. Unmeasured, no sensor operation."""
from j import *
bat=rows('ce7/battery.csv')
def source(i=6.46,r=0,eta=.85):
 return eta*i*sum(float(b['OCV_V'])-.001*i*(float(b['DCIR_ohm'])+r)-.12 for b in bat if b['state']=='four' and b['corner']=='mid')
mid=source();f4=source(r=11.3);ideal=10*sum(float(b['OCV_V']) for b in bat if b['state']=='four' and b['corner']=='full_event_only')
assert round(mid,2)==78.56 and abs(ideal-171)<1e-8
rail=['radio3V_mW','main3V3_mW','wifi3V6_mW','camera1V8_mW','reg_loss_mW','audio_VSYS_mW','display_mW','monitor_mW','clock_mW']
prior=rows('ce10/t01_rails_timeline.csv')
services=rows('ce8/services.csv')
def cycle(ph,g,rt,placement,cpu='fixed',retry=.08):
 old={q['event']:q for q in prior if (q['phase'],q['id'],q['route'])==(ph,g,rt)}
 s,=[q for q in services if (q['phase'],q['id'],q['mode'])==(ph,g,'phone_plus')]
 T=float(s['period_ms']);up,down=[math.ceil(float(s[k])*T/8000-1e-9) for k in ('upload_bps','downlink_bps')]
 speed=24000*(1 if rt=='F' else 1.15)
 tx,rx=[v*8/speed for v in (up,down)]
 enc=float(s['compute_ms']) if cpu=='fixed' else float(old['compute']['dt_ms'])
 cam=g=='G02' and rt=='F_SCHED'
 # Offload JPEG integration and exposure split is a sensitivity proxy only, combined duration fixed.
 # Process one frame, preserve service work from ce8 irrespective of retry. RF wake after compute.
 segments=[('compute',enc),('wake',.35),('tx',tx),('tx_retry',tx*retry/(1-retry)),('rx',rx),('rx_retry',rx*retry/(1-retry))]
 busy=sum(dt for k,dt in segments)
 start={'stagger':150.,'overlap':0.,'tx_overlap':0.}[placement] if g=='G02' else 0
 if placement=='tx_overlap':segments=segments[1:]+segments[:1]
 assert busy+start<=T+1e-8
 rf=[];t=start
 for what,dt in segments:
  if dt>0:rf.append((t,t+dt,what));t+=dt
 cuts=sorted({0.,T,*[t for a,b,k in rf for t in (a,b)],*([100.,150.] if g=='G02' else [])})
 name=f'{ph}_{g}_{rt}_{placement}_{cpu}_{int(100*retry)}'
 table=[]
 for a,b in zip(cuts,cuts[1:]):
  m=(a+b)/2;state=next((k for u,v,k in rf if u<=m<v),'wait');z=old[state.split('_')[0]]
  power={k:float(z[k]) for k in rail}
  sensor='off' if g=='G11' else 'continuous_capture_codec'
  if g=='G02':
   sensor='exposure_proxy' if m<100 else ('jpeg_readout_proxy' if m<150 else ('sleep' if cam else 'preview'))
  if cam:
   power['camera1V8_mW']=160. if m<150 else .5;power['reg_loss_mW']=.12*power['camera1V8_mW']
  load=sum(power.values());table.append(dict(case=name,start_ms=a,end_ms=b,ms=b-a,host_radio=state,sensor=sensor,**power,total_mW=load,mJ=load*(b-a)/1000))
 if cam:assert abs(sum(x['ms'] for x in table if x['camera1V8_mW']==160)-150)<1e-6
 assert abs(sum(x['ms'] for x in table)-T)<1e-6
 energy=sum(x['mJ'] for x in table);mean=energy*1000/T
 lat=start+busy+8
 r=dict(case=name,phase=ph,id=g,route=rt,alignment=placement,work=cpu,retry=retry,T_ms=T,fps_or_events_s=1000/T,tx_B=up,rx_B=down,net_kbps=(up+down)*8/T,radio_ms=busy-enc,compute_ms=enc,latency_ms=lat,slack_ms=T-lat,equivalence='SCHEDULE_PROXY' if lat<=T and placement=='stagger' and cpu=='fixed' else 'COUNTERFACTUAL_OR_DEADLINE_FAIL',mean_mW=mean,peak_mW=max(x['total_mW'] for x in table),cycle_mJ=energy,usable220_mJ=.5*220*.001*(3.6**2-3**2)*.85,device_set='U90+U91 and sensor header only' if rt=='F' else 'nRF7002+OV2640 route absent from Mobile11; G11 sensor off')
 for tag,src in [('mid',mid),('F4',f4),('ideal_exclusive',ideal)]:
  d=[(z['total_mW']-src)*z['ms']/1000 for z in table]
  debt=max(sum((d*2)[a:a+n]) for a in range(len(d)) for n in range(len(d)+1))
  assert abs(sum(d)-(mean-src)*T/1000)<1e-9
  need=2000*debt/(3.6**2-3**2)/.85
  r.update({tag+'_source_mW':src,tag+'_margin_mW':src-mean,tag+'_max_cyclic_mJ':debt,tag+'_min_uF':need if mean<src else 'UNBOUNDED',tag+'_result':'SUSTAINED_FAIL' if mean>=src else 'BURST_FAIL' if need>220 else 'MODEL_ONLY'})
 return r,table
if __name__=='__main__':
 t=[];r=[]
 for ph,g,rt in itertools.product(['A0','AR'],['G02','G08','G11'],['F','F_OFF','F_SCHED']):
  for position in (['stagger','overlap','tx_overlap'] if g=='G02' else ['stagger']):
   for cpu,retry in [('fixed',.08),('fixed',0),('fixed',.25)]+([('legacy',.08)] if rt=='F_SCHED' and g=='G02' else []):
    a,b=cycle(ph,g,rt,position,cpu,retry);t.extend(b);r.append(a)
    if ph=='A0' and retry==.08 and (position=='stagger' or rt=='F_SCHED'):print(a['case'],*[round(a[x],4) for x in ('mean_mW','peak_mW','mid_max_cyclic_mJ','slack_ms')],a['mid_min_uF'])
 tab(J/'A_events.csv',t);tab(J/'A_cycles.csv',r)
 dump(J/'A_bounds.json',dict(mid_mW=mid,F4_mW=f4,full_strict_less_mW=ideal,renewable_220_mJ=r[0]['usable220_mJ'],prior_err='J10 G02 F_SCHED 415.110467 ms compute charged peak despite 150 ms sensor; 29551.03 uF A0 mid obsolete. Legacy full 150 ms sensor corrected at unchanged work, additional fixed-work comparator. No 20 ms coalescing on G11; audio/display/duty and missing radio not licensed as functionality. G08 latency optimistic pipeline excluding uncharacterized sensor delay. 8 ms transport, 24/27.6 Mbps modeled. Not an equivalence proof.'))

