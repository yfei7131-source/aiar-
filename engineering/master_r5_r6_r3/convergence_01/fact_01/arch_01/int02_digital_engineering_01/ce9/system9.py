"""Bound the optimistic conversion model with fixed host work, finite charge, caps and explicit fault logic."""
from base9 import *
def analyze():
 from work9 import sv, six
 m=[];heat=[];q=[];ctrl=[]
 f=rows('ce9/services.csv');limits=rows('ce9/margin.csv')
 rails=rows('ce9/rails.csv');batt=rows('ce7/battery.csv')
 for t in f:
  k=t['id'];ph=t['phase'];r=t['route'];c=t['scenario']
  if not k.startswith('G')and k!='CC':continue
  e=[j for j in rails if (j['id'],j['route'],j['phase'],j['scenario'])==(k,r,ph,c)]
  s=sv[ph,k,'edge' if r=='E' else 'phone_plus']
  W=float(t['window_ms']);mean=float(t['mean_mW']);local=float(s['compute_ms'])*int(t['logical_events'])
  room=W-sum(float(j['dt_ms']) for j in e if j['event']not in ('wait','compute'))
  busy=float(t['host_work_ms']);wait=float(t['buffer_wait_ms'])
  # Signed serial deadline slack. Do not assume that the spare time shrinks the computation itself.
  delta=local-busy
  work=next((float(j['total_mW'])for j in e if j['event']=='compute'),None)
  idle=next((float(j['total_mW'])for j in e if j['event']=='wait'),None)
  alt=mean+delta*(work-idle)/W if local<=room and work and idle else mean if abs(delta)<1e-8 and room>=local else 'UNPROVEN'
  latency=float(t['extra_latency_ms']);extra={'fav':1,'mid':8,'stress':60}[c]if r!='E'else 0
  m.append(dict(phase=ph,id=k,route=r,corner=c,work_ms_held_P=local,room_ms=room,queue_free_ms=room-local,unbuffered_slack_ms=room-local-extra,required_rate_ratio=local/room if room>0 else 'OVERBOOKED',fixed_work_mW=alt,baseline_mean_mW=mean,baseline_slip=latency,proof='Conditional same task time, cross-ISA cycles/IPC and real client/cloud UNKNOWN'))
  if c!='mid' or r!='F':continue
  lm=next(o for o in limits if (o['id'],o['phase'],o['route'],o['scenario'],o['state'],o['pack'])==(k,ph,r,c,'four','mid'))
  p=float(lm['source_bound_mW']); debt=float(lm['necessary_buffer_mJ'])
  for C in [110,220]:
   full=.0005*C*(3.6**2-3**2);bank=full;age=0;first='NONE';lost=0
   for _ in range(3):
    for u in e:
     dt=float(u['dt_ms']);dp=float(u['total_mW'])-p
     if dp>0 and dp*dt/1000>bank and first=='NONE':first=age+bank*1000/dp
     bank-=dp*dt/1000;lost+=max(0,-bank);bank=min(full,max(0,bank));age+=dt
   q.append(dict(phase=ph,id=k,focus=k in six,load_mW=mean,peak_mW=t['burst_peak_mW'],source_max_mW=p,avg_margin=p-mean,peak_margin=lm['peak_margin_mW'],fixed_work_mW=alt,serial_slack_ms=room-local-extra,buffer_need_mJ=debt,Ceff_uF=C,usable_mJ=full,net_mJ_3_cycles=3*(p-mean)*W*.001,first_empty_ms=first,unserved_mJ_3_cycles=lost,ideal_steady_bound=mean<p,energy_result='FAIL'if first!='NONE'or mean>=p else'CONDITIONAL',technical='NO QUALIFICATION; fixed P work, latency, peak, safety and ROM capability separate',ideal_limit_171_noCPU_mW=t['zero_compute_ideal_margin_mW']))
  for tcase,eta in [('mid',.85),('cold_aged',.74),('unequal',.82),('full_event_only',.9)]:
   u=[v for v in batt if v['corner']==tcase and v['state']=='four']
   ri=sum(.00646**2*float(x['DCIR_ohm'])*1000 for x in u);guard=.12*6.46*4
   for amb in [35,40]:
    for charge in [0,1]:
     dc=charge*sum(6.46*(5.25-float(x['OCV_V'])) for x in u)
     h=mean/eta+ri+guard+dc
     heat.append(dict(phase=ph,id=k,corner=tcase,battery_T_C=u[0]['T_C'],ambient_C=amb,stress_USB_charge=charge,loss_charge_proxy_mW=dc,guard_drop_proxy_mW=guard,RI_mW=ri,soc_rail_peak_mW=max(float(x['main3V3_mW'])+float(x['radio3V_mW'])for x in e),all_heat_mW=h,Rth_limit_KperW=(41-amb)*1000/h,T_20=amb+.02*h,T_60=amb+.06*h,notes='Separate ambient and pack sensitivities, all energy dissipated if forced delivered, simultaneous charge adds 4 linear losses not extra mobile power. G26 unproven'))
 tab('fixed_work.csv',m);tab('storage.csv',q);tab('heat.csv',heat)
 import itertools
 for usb,dry,consent,lit,temp,wedged,failed,common in itertools.product([0,1],repeat=8):
  # X50 series switches; X66 independent LED/consent check; a shared false indication is the negative control.
  a=(usb and (dry or failed or common)) or wedged
  b=(dry and temp) or common
  charge=bool(usb and a and b)
  see=bool((dry or common) and (consent or failed or common)and (lit or common)and(consent or common))
  ctrl.append(dict(usb=usb,dry=dry,consent=consent,led_ok=lit,temp=temp,stuck_primary=wedged,false_primary=failed,false_common=common,charge=charge,cam=see,bad_charge=bool(charge and not(dry and temp)),bad_camera=bool(see and not(consent and lit and dry)),class0='logic intent only. No capture. A short after both barriers is unprotected'))
 assert not any(u['bad_charge']or u['bad_camera'] for u in ctrl if not u['false_common'])
 assert any(u['bad_charge'] for u in ctrl) and any(u['bad_camera'] for u in ctrl)
 tab('permission.csv',ctrl)
 # Cold dwell in front of bus. No DC reachability if AON required before all harvester enables.
 b=[]
 for k in rows('ce7/slots.csv'):
  for u in [m for m in batt if m['slot']==k['slot']and m['state']=='four']:
   V=float(u['OCV_V']);T=2.2*(V-.12)/6.46
   b.append(dict(slot=k['slot'],corner=u['corner'],voltage=V,precharge_2u2_ms_if_6p46=T,source_energy_cap_uJ=1.1*(V-.12)**2,charger=k['charger'],ISET_k=k['ISET_k'],parent_hi_mA=k['hi_mA'],pcm=k['identity'],parent_vguard_mV=k['ovp_guard_mV_25C'],new_charge_requirement_mA='6.8 +/- 5 percent. Requalification required, cannot rely on current ISET',block='NO self-start if AON only; independent POR, PCM, sensors, thermal veto, fail-off and cell SOA unqualified'))
 tab('start.csv',b)
 v=obj('ce8/cost.json');assert v['quotes']==0
 # Geometric and cash sensitivities. No supplier quotes and no credit for deleted parts.
 f2=rows('ce9/iso/parts.csv')
 w=[]
 for opt in [0,6,8]:
  for growth in [0,.08]:
   for height in [.8,1.2]:
    extra=(7*7*height+next(q['envelope_mm3']for q in v['candidates']if q['case']=='compact'and q['scope']=='local'))*.006
    x=v['prev_g']*(1+growth)+opt+extra
    w.append(dict(optics_g=opt,growth=growth,LP_height_trial=height,LP_plus_11_compact_g_6mg_mm3=extra,partial_mass_g=x,remaining_50=50-x,remaining_40=40-x,unbounded='guards, isolated converters, magnetics, store, harness, acoustics and DFM',qualified=False))
 tab('grams.csv',w)
 put('cost.json',dict(parent=v,source='P ce8/cost.json + sources.md. No binding quote; cash intervals conditional on all other missing items',native_delta_units=0,new_PCB_cost_change='No layout change; actual total UNKNOWN',iso_by_section=Counter(u['section']for u in f2),abstract_X=sum(u['ref'].startswith('X')for u in f2),LP_listing_USD=7.71,FX_sensitivity=[dict(CNY_per_USD=e,LP_CNY=7.71*e,remaining_2000=1610-7.71*e,remaining_1500=1110-7.71*e)for e in [7,8]],includes_tax_freight_attrition_MOQ_test=False,isolated='No purchase, must include landed VAT, assembly, loss, test, tooling, accessory and packs once; old 240+150 conditional only.'))
 print('bad',sum(r['bad_charge']for r in ctrl),sum(r['bad_camera']for r in ctrl))
 for u in q:
  if u['phase']=='A0'and u['focus']and u['Ceff_uF']==220:print(u['id'],u['fixed_work_mW'],u['first_empty_ms'],u['serial_slack_ms'])
if __name__=='__main__':analyze()
