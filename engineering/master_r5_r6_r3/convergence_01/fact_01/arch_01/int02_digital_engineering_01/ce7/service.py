"""Intersect electrical budget with transport windows and finite pack state. Run on an unpacked COPY."""
from base7 import *
def rates():
 # Assumed one-way payload rates only. TX and RX overhead, ACK, codec, retries and MCU stack not free in practice.
 speed={'G01':256000,'G02':32768*8,'G03':16000*16,'G04':32*8*10,'G05':32000,'G06':64000,'G07':64*8*5,'G08':32768*8*15,'G09':64*8,'G11':8000000,'CC':32000}
 a=[];p={}
 for r in rows('ce7/budgets.csv'):
  phase,g=r['phase'],r['id']; base=float(r['average_mW']);p[phase,g]=base
  if g not in speed:continue
  phy=2000000 if r['rf'].startswith('BLE') else 54000000
  T=float(r['period_ms']); win=float(r['peak_ms']); cap=phy*win/T
  duty=max(speed[g]/phy,win/T)
  mean=base+3.3*(float(r['rf_mA'])-float(r['base_mA']))*(duty-win/T)
  p[phase,g]=mean
  def cam(free):
   # CR06 ICD serial experiment: 2 passes, each 128 x (256 + 4) bytes, 25us per packet, 5ms task.
   return 2*128*260*8/1000/(free-2*128*.025-5)
  a.append(dict(phase=phase,id=g,payload_bps=speed[g],direction=r['rf'],raw_bps=phy,period_ms=T,window_ms=win,capacity_bps=cap,channel_time_min_ms=T*speed[g]/phy,required_fraction_of_raw=speed[g]/cap,original='FAIL_EVEN_RAW'if cap<speed[g]else'OVERHEAD_OPEN',revised_event_ms=T*duty,revised_average_mW=mean,energy_mWh=mean*float(r['duration_s'])/3600,if_camera_pipelined_MHz=cam(T)if g in ('G02','G08')else'NA',if_camera_serial_MHz=cam(T-win)if g in ('G02','G08')else'NA',boundary='S1 pp73,75. PHY assumption only. G01/G03 16k x16 uplink only, CC excludes return. G10 HFP BLOCKED, no link. Camera CE6 ICD assumptions. No physical test.'))
 assert len(a)==22 and {g for ph,g in p if p[ph,g]>next(float(q['average_mW']) for q in rows('ce7/budgets.csv')if (q['phase'],q['id'])==(ph,g))}=={'G01'}
 tab('transport.csv',a)
 return p
def supply(p):
 x=rows('ce7/battery.csv');data=[];stat={}
 for r in rows('ce7/routes.csv'):
  name,c,s,ph,g=[r[k] for k in ['route','corner','state','phase','id']]
  f=[w for w in x if (w['corner'],w['state'])==(c,s)]
  q=sum(float(w['available_mAh'])for w in f)
  v=sum(float(w['OCV_V'])*float(w['available_mAh'])for w in f)/q
  R=sum(float(w['DCIR_ohm'])*(float(w['available_mAh'])/q)**2 for w in f)
  iq={'A':0,'B':.3,'C':.6,'D':0}[name]
  e=(p[ph,g]+iq)/float(r['eta'])
  # v * I[mA] - R * I[mA]**2/1000 = input mW. Fixed load sharing, ideal buffer.
  i=2*e/(v+math.sqrt(v*v-.004*R*e))
  ib=max(i*float(w['available_mAh'])/q for w in f)
  head=float(r['ceiling_rail_mW'])-p[ph,g]
  good=ib<min(10,float(r['slot_limit_mA'])) and head>0 and s!='recover' and c!='full_event_only' and 'FAIL_BUCK' not in r['result']
  data.append(dict(phase=ph,id=g,route=name,corner=c,state=s,adjusted_mW=p[ph,g],margin_mW=head,net_mJ_per_period=head*float(next(w['period_ms'] for w in periods if w['id']==g))*.001,hottest_slot_mean_mA=ib,conditional_h=q/i if good else 'NA',scope='Energy and DCIR only. Excludes real start, fault, link, gate and cell guarantees. Never a functional pass.'))
  if g.startswith('G') and head>0:stat.setdefault((name,c,s,ph),[]).append(g)
 assert len(data)==2400
 tab('route_runtime.csv',data)
 print('positive average margin only, no peak or interface credit')
 for k in 'ABCD':
  for ph in ['A0','AR']:print(k,ph,[stat.get((k,'mid',s,ph),[])for s in ['four','both_out']])
if __name__=='__main__':
 periods=rows('ce7/budgets.csv')
 supply(rates())
