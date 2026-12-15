"""Independent KCL checks and a short, finer electrical reset witness. Current in mA, time us, R ohm, C uF."""
from trace import *
from facts import tags
def analytic(v0,v1,t,tau,ramp=1.0):
 if t<0:return v0
 x=min(t,ramp)
 return v0+(v1-v0)*(x-tau*(-math.expm1(-x/tau))*math.exp(-(t-x)/tau))/ramp
def reset(key,target):
 # Steady pre-event CC, then the same 1 us transition as chgreset. Isolate from the later contact opening.
 deck="""* Four-slot CC transition with matched BAT reservoir, exact passive circuit. CC is an input, not an IC.
.option method=gear reltol=1e-7 abstol=1e-13 vntol=1e-10
VUSB usb 0 5
"""
 probes=[]
 for tag,rr,E in zip(tags,[.44,.55,.4,.48],[3.2,4.12,3.7,4.25]):
  deck+=f"""Vpack{tag} cell{tag} 0 {E}
Rseries{tag} cell{tag} bat{tag} {rr+.15}
Cbat{tag} bat{tag} 0 1u
Icc{tag} usb bat{tag} PWL(0 7.875m 2u 7.875m 3u {target}m 82u {target}m)
"""
  probes.append('i(vpack'+tag.lower()+')')
 return deck+control(key,10,82,probes)
def threshold(i,tau):
 if i<=10:return None
 lo=0;hi=80
 for _ in range(70):
  mid=(lo+hi)*.5
  if analytic(7.875,i,mid,tau)>=10:hi=mid
  else:lo=mid
 return hi
def derive():
 data=[];sense=[];r=obj('ce3/native/results.json')
 for j,t in enumerate(tags):
  # Only valid for hypothetical shunts. Nominal 1.25 V and 100 V/V. Input offset has a comparable effect at 10mA.
  d=obj('ce3/FACT.json')['branches'][t]
  R=d['device_chain'][d['shunt']]['SI'];z=.010*R*100
  sense.append(dict(slot=t,shunt_ohm_study=R,at10mA_mV=z*1000,RTI250uV_equiv_mA=.25/R,static_equiv_mA=1250/(100*R),R_for_8mA_ideal=1.5625,saturation='Headroom, dynamics and absolute accuracy not qualified. The 2.15/3.3mV signals are below the cited 5mV gain-test point.',aggregate_sensor='two branches share gauge. No rank-4 raw observation in native product.',RC_us=d['tau_s']*1e6))
  for name,m in r.items():
   if t not in m['probe_detail']:continue
   w=m['probe_detail'][t];y=m['branches'][j]
   data.append(dict(test=name,slot=t,terminal_abs_mA=y['abs_peak_mA'],local_shunt_abs_mA=w['shunt']['abs_peak_mA'],terminal_last_mA=y['last_mA'],local_shunt_last_mA=w['shunt']['last_mA'],input_first_over_1V25_us=w['first_err_1p25us'],source_balance_nJ=w['source_balance_nJ'],strict_terminal=y['abs_peak_mA']<10))
 tab('measurement.csv',data);record('sense.json',sense)
 # Mixed OCV cases enforce two different slot ceilings. Idle and safety power proxies remain unchanged.
 v=[];modes=rows('ce3/modes.csv')
 for label,vc in [('full',[4.20,4.35,4.20,4.35]),('base_only',[4.2,0,4.2,0]),('asymmetric',[3.2,3.35,3.8,4.35]),('matched_bases',[3.7,0,3.7,0]),('low_bases',[3.2,0,3.2,0])]:
  for z in [8,10]:
   cap=sum((e-z*1e-3*rr)*z for e,rr in zip(vc,[1.1323,1.0478]*2)if e)
   hi=max(vc);N=sum(int(bool(a))for a in vc)
   for item in modes:
    if int(item['n'])!=N or item['OCV']!='3.7':continue
    p=float(item['terminal_proxy_mW'])
    v.append(dict(scenario=label,OCV_RB_RR_LB_LR=vc,mode=item['mode'],branch_screen_mA=z,terminal_ceiling_mW=cap,reference_demand_at_3p7_mW=p,headroom_mW=cap-p,bus_reachable_even_ideal=max(vc)>=3.318,direct_equal_sharing_not_assumed=True,lower_bound_demand_over_OCV_mA=p/sum(vc),input_basis='held 3.7V reference demand only, independent transfer optimistic upper. Series OR can only reduce access. 10mA is strict and unattainable. RF is peak only.'))
 tab('boundary.csv',v)
 # USB fault current through a resistor in series on BAT. Data only, not a placement.
 guards=[]
 for rr in [560,1100]:
  for j,t in enumerate(tags):
   reg=[4.2,4.35][j%2];iterm=.75 # 10% of 7.5mA typical, actual accuracy UNKNOWN at this operating point
   guards.append(dict(slot=t,each_ohm=rr,one_of_two_shorted_mA_5V25=5250/(rr*.99),one_shorted_reversed_pack_mA=1000*(5.25+reg)/(rr*.99),both_intact_I_at_cell3V_mA=(reg-3)*1000/(2*rr),estimated_cell_V_at_CV_termination=reg-2*rr*.001*iterm,desired_CC_mA=7.5,term_current_mA_proxy=iterm,verdict='Continuous series resistors cannot sustain CC. Termination approximation only. Keep precharge separate. Cell reversal not protected by BAT measurement.'))
 tab('charge_barrier.csv',guards)
 # Ideal timer thresholds are not allowable reaction times.
 return dict(first10us_at_hi={t:threshold(10.5,d+.15)for t,d in zip(tags,[.44,.55,.40,.48])},cap=1,notes='Reduced linear network only. Precharge uses the battery port. Reset source 10mA nominal, +5% at the cited 25C condition is a sensitivity input only. After valid CC includes finite 1us ramp with no subsequent switch release. In the exact nominal passive network I stays below 10 at any finite time, converging to 10. No tolerance margin, not a safety proof. The 5us Gear full-trajectory reset overshoot is not physical evidence. Common cause and precharged contact failures still apply. No full-temperature guarantee.')
def run_bound():
 check();results=derive()
 for key,target in [('detail_nom',10),('detail_hi',10.5)]:
  c,m=run('charge',key,reset(key,target),82);a={}
  for t,rs in zip(tags,[.44,.55,.4,.48]):
   curr=c['i(vpack'+t.lower()+')']
   e=max(abs(i*1e3-analytic(7.875,target,s*1e6-2,rs+.15)) for s,i in zip(c['time'],curr))
   a[t]=dict(peak_mA=max(curr)*1000,worst_mA_difference=e,over10us=next((s*1e6-2 for s,i in zip(c['time'],curr)if i*1e3>10.0001),None))
  m['detail']=a;results[key]=m;print(key,a)
 record('reset.json',results)
if __name__=='__main__':run_bound()

