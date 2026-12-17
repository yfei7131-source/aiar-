"""Equal service event integrator. mA * V = mW. Throughput / delay and duty are explicit sensitivities."""
from base9 import *
six='G01 G02 G03 G08 G10 G11'.split()
sv={(b['phase'],b['id'],b['mode']):b for b in rows('ce8/services.csv')}
rest={(b['phase'],b['id']):b for b in rows('ce7/curves.csv')if b['segment']=='rest'}
variants={'E':'S3 local','O':'S3 phone','N':'52840 only, throughput counterexample','F':'52840 / switched S3 high-rate'}
cases={'fav':(0,30,244,1,.5),'mid':(.08,24,244,8,1),'stress':(.25,12,120,60,2.1)}
def profile(b,r,c):
 ph,g=b['phase'],b['id'];small=r in 'NF';sl=g=='SL';st=g in ['ST','SL']
 origin=sv[ph,g,'edge'];q=sv[ph,g,'edge' if r=='E'else'phone_plus']
 wifi=b['rf'].startswith('WIFI')and r!='N';cop=wifi and r=='F'
 C=float(b['base_mA']);T=float(b['period_ms'])
 # No loss of payload. Short source intervals are grouped into one radio burst, with the extra wait recorded.
 k=1 if wifi or T>=10 else math.ceil(10/T);W=T*k;retry,rate,mtu,delay,scale=cases[c];factor=1/(1-retry)
 ul,dl=[float(q[x])for x in ('upload_bps','downlink_bps')]
 assert ul>=float(origin['upload_bps']) and dl>=float(origin['downlink_bps'])
 ru=math.ceil(ul*W/8000-1e-9);rd=math.ceil(dl*W/8000-1e-9)
 up=dn=gap=0;pairs=0
 if wifi:
  # ESP-IDF laboratory application goodput proxy already includes ordinary link overhead.
  up=ru*8/(rate*1000);dn=rd*8/(rate*1000)
  pairs=math.ceil(ru/1400)+math.ceil(rd/1400)
 elif not sl:
  # 2M, 2+4+2+3 octets over air, 4 MIC and 4+3 L2CAP/ATT. Keep empty turn and 2 IFS.
  a,d=math.ceil(ru/mtu),math.ceil(rd/mtu);pairs=max(a,d)
  up=(ru+22*a+11*(pairs-a))*.004;dn=(rd+22*d+11*(pairs-d))*.004;gap=.30*pairs
 radio=up+dn+gap;wake=0 if sl else (.35 if wifi else .14)
 room=W-wake-radio*factor
 # The critical path from remote response and per-packet reassembly is a separate latency check, not free energy.
 frac=1 if r=='E'else float(q['compute_ms'])/max(1e-12,float(q['compute_ms'])+float(q['wait_ms']))
 idle=max(0,room);work=idle*frac;wait=idle-work
 extra=max(0,delay-wait)if not st and r!='E'else 0
 u=rest[ph,g];p33other=float(u['P33_mW'])-C*3.3
 cam=float(u['P18_mW'])*scale;loss=float(u['ldo_loss_mW'])*scale
 aud=float(u['VSYS_audio_mW']);opt=float(u['display_mW'])*scale;mon=float(u['monitor_mW'])
 # No codec or clock credit. LP CPU 3.5mA while scheduled. Also active on every RF event. Spare-clock proxy 2mW for I2S.
 nrf=small and not cop;clk=2 if small and ('MK' in q['glasses']or aud>0)else 0
 amps=dict(wake=5.2,tx=4.8,rx=5.2,ifs=5.2,compute=.00316 if sl else .015 if st else 3.5,wait=.015)if nrf else dict(wake=49.6,tx=291 if wifi else 176,rx=88 if wifi else 93,ifs=93,compute=C,wait=13.2)
 timing=[('wake',wake),('tx',up*factor),('rx',dn*factor),('ifs',gap*factor),('compute',work),('wait',wait)]
 events=[];elapsed=0
 for m,t in timing:
  if t<1e-11:continue
  a=amps[m];lc=3.5 if cop or (nrf and m not in ('compute','wait'))else 0
  soc=3*(a+lc) if nrf else 3.3*a+3*lc
  compute=3*lc+((3 if nrf else 3.3)*a if m in ('compute','wait')else 0)
  p=soc+p33other+cam+loss+aud+opt+mon+clk
  events.append(dict(phase=ph,id=g,route=r,scenario=c,event=m,t0_ms=elapsed,dt_ms=t,radio3V_mW=3*(a+lc) if nrf else lc*3,main3V3_mW=p33other+(0 if nrf else a*3.3),camera1V8_mW=cam,linear_drop_mW=loss,VSYS_audio_mW=aud,display_mW=opt,monitor_mW=mon,clock_mW=clk,compute_wait_mW=compute,total_mW=p,energy_mJ=p*t/1000))
  elapsed+=t
 energy=sum(x['energy_mJ']for x in events);p=energy*1000/W;peak=max(events,key=lambda x:x['total_mW'])
 cut=sum(t['compute_wait_mW']*t['dt_ms']for t in events)/W
 assert abs(elapsed-W-max(-room,0))<1e-6
 note='LINK_FAIL'if room<0 else 'PIPELINED_ONLY'if extra>1e-9 else 'CONDITIONAL'
 rec=dict(phase=ph,id=g,route=r,design=variants[r],scenario=c,title=q['title'],application=q['applicability'],start=q['start'],legacy_device_scope=q['glasses'],phone=q['phone'],cloud=q['cloud'],data=q['service'],voltage=q['rails']+(' + LP 3.0V' if small else ''),duration_s=q['duration_s'],logical_period_ms=T,logical_events=k,window_ms=W,service_ul_bps=origin['upload_bps'],service_dl_bps=origin['downlink_bps'],sent_bytes=ru,recv_bytes=rd,tx_ms=up*factor,rx_ms=dn*factor,gap_ms=gap*factor,wake_ms=wake,host_work_ms=work,buffer_wait_ms=wait,protocol='WIFI' if wifi else 'sleep' if sl else 'LE2',pairs_or_datagrams=pairs,retry_probability=retry,critical_ms=radio*factor+wake+work+(delay if not st and r!='E' else 0),extra_latency_ms=extra,oldest_batch_wait_ms=W-T,max_retry_for_airtime=1-radio/(W-wake) if radio else 'NA',scheduled_ms=elapsed,status=note,burst_peak_mW=peak['total_mW'],burst_occupancy_ms=peak['dt_ms'],peak_is='aggregate airtime envelope, no interleaving credit',demand_mJ_per_source_cycle=energy/k,mean_mW=p,Wh=p*float(q['duration_s'])/3600000,zero_compute_mW=p-cut,zero_compute_ideal_margin_mW=171-(p-cut),no_loss_full_margin_mW=171-p,prior_mW=q['mean_mW'],source='sources.md S1-S6 / P ce7,8. Radio + wait sequential; peripherals concurrent, CC = G04+05 counted once. Error UNKNOWN. Stress only if overbooked.',measured='NO',qualified='NO')
 return rec,events
def integrate():
 a=[];wave=[];d=[];bat=rows('ce7/battery.csv')
 for b in rows('ce7/budgets.csv'):
  for r in variants:
   for c in cases:
    x,y=profile(b,r,c);a.append(x);wave+=y
    for corner,eff in zip(['mid','cold_aged','unequal','full_event_only'],[.85,.74,.82,.9]):
     for st in ['four','left_out','right_out','both_out','recover']:
      m=[q for q in bat if q['corner']==corner and q['state']==st];assert m
      # 6.8 mA clamp minus 5% total, 0.12 V assumed headroom; independent harvest. No guarantee of equal sharing.
      ib=6.46 if r=='F'else 10
      vin=sum(float(q['OCV_V'])-.001*ib*float(q['DCIR_ohm'])-(.12 if r=='F'else 0) for q in m)
      p=ib*vin*eff;T=x['logical_period_ms'];W=x['window_ms'];mean=x['mean_mW'];margin=p-mean
      energy=sum(float(q['Wh_ocv'])for q in m)
      # Largest positive excursion of cumulative unmet energy over a cyclic window.
      arr=[(t['total_mW']-p)*t['dt_ms']/1000 for t in y]
      debt=max(sum((arr*2)[i:i+j])for i in range(len(arr))for j in range(len(arr)+1))
      d.append(dict(phase=x['phase'],id=x['id'],route=r,scenario=c,load_mW=mean,pack=corner,state=st,slots=len(m),source_bound_mW=p,margin_mW=margin,per_cycle_margin_mJ=margin*T/1000,peak_margin_mW=p-x['burst_peak_mW'],necessary_buffer_mJ=debt,at_3p6_to_3V_min_uF=2000*debt/(3.6**2-3**2)/eff,min_slot_mA_same_voltage=mean/(eff*vin),loss_mW=mean*(1/eff-1),maximum_extra_mW=margin,OCV_Wh=energy,optimistic_h=energy*1000*eff/mean if margin>0 and x['status']!='LINK_FAIL'and st!='recover' and corner!='full_event_only'else'NA',energy='FAIL' if margin<=0 else 'BOUND_ONLY',link=x['status'],verdict='NOT_QUALIFIED'))
 tab('services.csv',a);tab('rails.csv',wave);tab('margin.csv',d)
 sel=[t for t in d if t['phase']=='A0'and t['id']in six and t['pack']=='mid'and t['state']=='four'and t['scenario']=='mid']
 tab('six.csv',sel)
 for t in sel:
  if t['route']=='F':print(t['id'],[round(u['load_mW'],2)for u in sel if t['id']==u['id']],round(t['source_bound_mW'],3),round(t['margin_mW'],2),round(t['peak_margin_mW'],2),t['link'])
 limits=[]
 for b in rows('ce7/budgets.csv'):
  for r in variants:
   t=[e for e in a if e['id']==b['id']and e['route']==r and e['phase']==b['phase']]
   m=t[1];ok=[v['mean_mW']for v in t if v['status']!='LINK_FAIL']
   v=next(e for e in d if all(e[j]==m[j]for j in ['id','phase','route','scenario'])and e['state']=='four' and e['pack']=='mid')
   limits.append(dict(phase=m['phase'],id=m['id'],route=r,three_scenario_range_mW=[min(ok),max(ok)]if ok else'INFEASIBLE',admissible_airtime_cases=len(ok),net_mW=v['margin_mW'],minimum_cut_mW=max(0,-v['margin_mW']),required_eff_at_bound=.85*m['mean_mW']/v['source_bound_mW'],zero_compute_mid_margin=v['source_bound_mW']-m['zero_compute_mW'],break_even_extra_mJ_per_cycle=v['per_cycle_margin_mJ'],retry_limit_without_queue=m['max_retry_for_airtime'],all_measured=False))
 tab('limits.csv',limits)
if __name__=='__main__':integrate()
