"""Conditional envelope for the new U91 audio link under old fixed workloads.
No addition is credited as savings. Energy at the output of the same 85% conversion proxy.
"""
from j import *
bat=rows('ce7/battery.csv');events=rows('ce11/A_events.csv');cycles=rows('ce11/A_cycles.csv')
fields=list(events[0])[6:-2];assert len(fields)==9
def supply(corner,state,amp=6.46):
 a=[r for r in bat if (r['corner'],r['state'])==(corner,state)]
 assert len(a) in [2,3,4]
 # F6 four 0.95R DCR sections and old 0.5R veto per branch
 return .85*amp*sum(float(q['OCV_V'])-.001*amp*(float(q['DCIR_ohm'])+4*.95+.5)-.12 for q in a)
def deficit(load,capacity):
 d=[(p-capacity)*ms/1000 for ms,p in load];n=len(d)
 return max([0.]+[sum((d*2)[k:k+span]) for k in range(n) for span in range(1,n+1)])
def assess():
 out=[];byrail=[];traces=[]
 for c in cycles:
  # fixed same data and work, with additional simultaneous audio RX and TX clock traffic
  if c['work']!='fixed':continue
  a=[e for e in events if e['case']==c['case']];T=float(c['T_ms']);assert abs(sum(float(x['ms']) for x in a)-T)<1e-4
  base=sum(float(x['mJ']) for x in a);assert abs(base-float(c['cycle_mJ']))<1e-7
  for cap in (20,70,140):
   # Clock lines: BCLK, WS, max toggling serial data in each direction. No hidden audio credit.
   mic=2*3.3*1.0
   toggles=3.072+.048+2*1.536
   cio=.001*cap*3.3**2*toggles
   # OE pull down and PLAY, MUTE, SDI, SDO, ADI high loss envelope
   static=3.3**2*(1/10+5/100)
   extra=mic+cio+static
   load=[]
   for e in a:
    span=float(e['ms']);p=sum(float(e[k]) for k in fields)
    assert abs(p-float(e['total_mW']))<1e-6
    load.append((span,p+extra))
    traces.append(dict(case=c['case'],pF=cap,start=e['start_ms'],end=e['end_ms'],event=e['host_radio'],**{k:e[k] for k in fields},AUD33_mic_mW=mic,C_switch_mW=cio,bias_envelope_mW=static,total_mW=p+extra,mJ=(p+extra)*span/1000))
   E=sum(ms*p/1000 for ms,p in load);mean=1000*E/T;pk=max(p for _,p in load)
   assert abs(mean-float(c['mean_mW'])-extra)<1e-5
   integ={k.replace('mW','mJ'):sum(float(e['ms'])*float(e[k])/1000 for e in a) for k in fields}
   byrail.append(dict(case=c['case'],pF=cap,**integ,audio_increment_mJ=extra*T/1000,cycle_mJ=E))
   for corner,state in [('mid','four'),('cold_aged','four'),('unequal','four'),('mid','left_out'),('mid','right_out'),('mid','both_out'),('full_event_only','four')]:
    source=supply(corner,state);debt=deficit(load,source);f=debt/(.0005*.85*(3.6**2-3.0**2));gap=mean-source
    latency=float(c['latency_ms']);late=latency>T
    out.append(dict(case=c['case'],pF=cap,state=state,corner=corner,period=T,net_kbps=c['net_kbps'],latency_ms=latency,slack_ms=T-latency,source_mW=source,mean_mW=mean,peak_mW=pk,delta_mW=extra,deficit_mW=gap,beyond_ideal_mW=mean-171,cyclic_deficit_mJ=debt,usable220_mJ=.37026,min_uF=f if gap<0 else 'UNBOUNDED',rth35_limit_K_W=6000/mean,all_local20_C=35+.020*mean,all_local60_C=35+.060*mean,result='SUSTAINED_FAIL' if gap>=0 else 'ENERGY_FAIL' if f>220 else 'DEADLINE_FAIL' if late else 'CONDITIONAL_ONLY'))
   if cap==70 and c['case'].endswith('F_SCHED_stagger_fixed_8'):
    print(c['case'],*[round(float(out[-7][k]),4) for k in ('mean_mW','peak_mW','source_mW','deficit_mW','cyclic_deficit_mJ','all_local20_C')],out[-7]['min_uF'])
 tab(J/'A_intervals.csv',traces);tab(J/'A_rail.csv',byrail);tab(J/'A_envelope.csv',out)
def compare():
 res=[]
 for key in ['G02','G08','G11']:
  q,=[x for x in cycles if x['case']=='A0_'+key+'_F_SCHED_stagger_fixed_8']
  T=float(q['T_ms']);up=int(q['tx_B'])*.008/T;dn=int(q['rx_B'])*.008/T
  fixed=float(q['latency_ms'])-float(q['radio_ms'])
  for rate in [2,24,27.6,54,72.2]:
   air=(up+dn)/rate/.92
   txrx=3.3*(283*up+91*dn)/rate/.92
   res.append(dict(service=key,offered_Mbps=up+dn,rate_sensitivity_Mbps=rate,utilization=air,transfer_ms=T*air,non_radio_ms=fixed,radio_budget_ms=T-fixed,S3_3V3_mW_if_same_HT_power=txrx,latency_lower_ms=fixed+air*T,remaining_to_171_mW=171-txrx,admission='NO',bounds='optimistic, TX 18.5 dBm HT20 proxy; not BLE consumption. Overload if utilization >=1, no codec, phone or wake power credit'))
 tab(J/'A_air.csv',res)
def faults():
 out=[]
 for case in set(q['case'] for q in rows(J/'A_F5.csv')):
  for v0 in ['F5','F6']:
   z=[q for q in rows(J/f'A_{v0}.csv') if q['case']==case]
   assert len(z)==8 and all(float(q['tail_ms'])>=1 for q in z)
   q=max(z,key=lambda x:float(x['peak_mA']))
   out.append(dict(design=v0,case=case,worst=q['slot'],peak_mA=q['peak_mA'],net_margin_mA=q['margin_mA'],negative_min_mA=min(float(x['lo_mA']) for x in z),max_pair_delta_mA=max(float(x['half_diff_mA']) for x in z),fail_branches=sum(a['verdict']=='FAIL' and a['mesh_ns']=='0.5' for a in z)))
 tab(J/'A_faults.csv',sorted(out,key=lambda q:(q['case'],q['design'])))
if __name__=='__main__':assess();compare();faults()
