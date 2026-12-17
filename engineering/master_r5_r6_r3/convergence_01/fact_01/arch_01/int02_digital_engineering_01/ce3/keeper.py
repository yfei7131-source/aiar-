"""EA03 A0: physically impedance-bounded isolated monitor. No claim of ESP operation."""
from trace import *
from facts import tags
trials={'wake':{},'one_left':dict(one=True),'dropout':dict(v=2.6),'barrier_short':dict(short=True,v=4.35),'return':dict(back=True,v=4.2),'overload':dict(extra=.008),'bus_short':dict(fail=True,v=4.35)}
def deck(tag,v=3.2,short=False,one=False,fail=False,back=False,extra=.0004):
 # 2.40 V = (1+499/100)*.4; 2.20 V = (1+450/100)*.4. Channel B is active low release.
 s='''* EA03 retention supervisor only. Contacts in series with two current barriers, unilateral precharge and a separate bidirectional disconnect.
.option method=gear reltol=.0001 abstol=1e-11 vntol=1e-6
.model stop SW(Ron=.25 Roff=1e10 Vt=.5 Vh=.05)
.model dpass D(IS=10n N=1.15 RS=1.5)
.model arm SW(Ron=1 Roff=1e10 Vt=2.30 Vh=.10)
'''
 probes=[];ev=[[0,20,'insert'],[90000,90020,'RR removed'],[92000,92020,'LR removed'],[100000,100020,'LB isolation request'],[110000,110020,'diagnostic load'],[130000,130020,'end diagnostic'],[160000,160020,'rejoin']]
 for j,t in enumerate(tags):
  u=(2.7 if back and t=='RB' else min(v,4.2) if t.endswith('B') else v)
  a='in'+t;r=494.01 if short else 499
  x='1' if t=='RB' or (t=='LB' and not one) else '0'
  start={'RB':100,'RR':90,'LR':92,'LB':100}[t]
  s+=f'''V{t} src{t} 0 PWL(0 0 20u {u})
Rcell{t} src{t} {a} {1.1323 if j%2==0 else 1.0478}
Ra{t} {a} m{t} {.001 if short and t=='LR' else r}
Rb{t} m{t} o{t} {r}
Viso{t} k{t} 0 PWL(0 1 {start}m 1 {start+.020}m {x} 160m {x} 160.02m 1)
Siso{t} o{t} p{t} k{t} 0 stop
Dpass{t} p{t} keep dpass
'''
  if back and t=='RB':s+='Rrev pRB keep 0.05\n'
  probes.append('i(v'+t.lower()+')')
 s+='''Cres cap 0 47u
Resr keep cap .1
Rhigh keep hi 499k
Rlow hi 0 100k
Rhigh2 keep lo 450k
Rlow2 lo 0 100k
Bmonitor keep 0 I=130u*min(1,max(0,v(keep)/1.8))
Vgrant one 0 1
Ssuper one granted keep 0 arm
Rlogic granted 0 100k
Vrequest req 0 PWL(0 0 110m 0 110.02m 1 130m 1 130.02m 0)
'''
 s+=f'Bextra keep 0 I={extra}*V(granted)*V(req)\n'
 if fail:s+='Rshort keep 0 .02\n'
 probes+=['v(keep)','v(granted)','v(cap)','v(hi)','v(lo)']
 return s+control(tag,20000,230000,probes),ev
def main():
 check();results={}
 for name,spec in trials.items():
  k='keep_'+name;s,ev=deck(k,**spec);c,m=run('keeper',k,s,230000)
  keys=['i(v'+t.lower()+')'for t in tags]
  for q in keys:c[q]=[-i for i in c[q]]
  t=c['time'];u=c['v(keep)'];en=c['v(granted)']
  switches=[[a*1000,'enable' if x>.5 else 'cut'] for a,x,y in zip(t[1:],en[1:],en)if (x>.5)!=(y>.5)]
  m.update(summary(c,keys,ev))
  m.update(scenario=spec,hold_min_V=min(b for a,b in zip(t,u)if .090<=a<=.160),final_V=u[-1],post_bounce_ms=(t[-1]-.16002)*1e3,enable_crossings=switches,retention_observed_after90ms=min(b for a,b in zip(t,u)if a>=.09)>1.8,cap_end_uJ=.5*47*c['v(cap)'][-1]**2)
  results[name]=m
  print(name,max(x['abs_peak_mA'] for x in m['branches']),m['hold_min_V'],m['final_V'],len(switches))
 proof=[]
 for top in [499,450]:
  proof.append(dict(top_k=top,rise_lo=.396*(1+.99*top/101)-.000025*1.01*top,rise_hi=.404*(1+1.01*top/99)+.000025*1.01*top,fall_lo=.387*(1+.99*top/101)-.000025*1.01*top,fall_hi=.400*(1+1.01*top/99)+.000025*1.01*top))
 record('keeper.json',dict(cases=results,limits=dict(one_remaining_ohm=.99*499,worst_mA_at4p50=4500/(.99*499),headroom_mA=10-4500/(.99*499),worst_resistor_mW=4.5**2/(.99*499)*1000,load_screen_uA_at2p45V_one_leg=1e6*(3.2-2.45-.4)/(2*499*1.01+1.1323+1)),thresholds=proof,boundary='Separate supervisor only. Two 499 ohm 1% series barriers per cell before ANY bypass capacitor. If rails stay within 0..4.5 V and one resistor remains, abs I <=9.11mA in either direction. Conditional bound excludes leakage, auxiliary cell currents and parasitic feedthrough. No unapproved tie or charging path. At 3.2 V and 2.45 V reservoir require forward drop <=0.4 V and small enough disconnect resistance. Thermal drift, real parasitics, opening every path, cell reversals, negative transients, switch startup and diode leakage not bounded by this proof. Check pulse rating >41mW before hardware.',design='47uF effective trial. TPS3700 DDC with two separate threshold dividers and active-low high-level permit, independent OFF dominates. 130uA total monitor+logic+leakage hypothesis plus dividers. SPICE arm hysteresis models state logic, ideal external bias, no claim of actual delay. Inhibit until POR plus 450us and both validity checks. Repeated automatic restart during overload is forbidden and is retained as counterexample, requires latched trip. No application MCU or camera, no normal audio. Independent 4-leg switches denote bilateral disconnect. No reverse exception to TB6.'))
if __name__=='__main__':main()
