"""Directional source model in SI. Exact piecewise-periodic map, finite hold-up and terminal loss. No initial energy credit."""
from basis import *
import math,itertools
def bound(vf,E,C,R,I,pulse,ton=.0021):
 # Source pair. Fold DCIR, switch R and steering slope into per-path R. Ignore reverse leakage only when inside the explicit allocation.
 c=C*1e-6;z=R/2;tau=c*z;T=.05
 v=E-vf-I*z
 di=(1.827*(1/1e4+1/8200)+2*1.8/1e5) if pulse else 0
 q=.1e-6*1.827 if pulse else 0
 a,b=math.exp(-ton/tau),math.exp(-(T-ton)/tau)
 drop=(a*q/c+di*z*(1-a))/(1-a*b)
 bottom=v-drop;pre=v-b*drop
 def f(y):
  y=(y-q/c-v+di*z)*a+v-di*z
  return v+(y-v)*b
 # V18 & Vraw must be proved from zero first, *before* using periodic result.
 startup=(E-vf-I*z)/(1+z/100000)
 cold_req=2.60*(1+z/100000)+vf+I*z
 monitor_req=2.5375+vf+I*z
 # Simultaneous loss of both sources and WDO assertion. No recharge or application. Time to upper edge of minimum guard.
 hold=0 if bottom<=2.5375 else c*100000*math.log((bottom+I*100000)/(2.5375+I*100000))
 return dict(OCV=E,Ceff_uF=C,Rbranch=R,Vf_pair=vf,steady_uA=I*1e6,on_ms=1000*ton,diag=pulse,ready_low_V=startup,cold_strict_min_V=cold_req,run_min_V=monitor_req,start_allowed=startup>2.60,monitor_possible=v>=2.5375,before=pre,trough=bottom,grant_margin_mV=(bottom-2.65)*1e3,minimum_OCV_maintain_probe=2.65+vf+I*z+drop,period_delta_uJ=.5*C*(f(pre)**2-pre**2),first_period_delta_from_ready_low_uJ=.5*C*(f(startup)**2-startup**2),finite_only_to_guard_uJ=max(0,.5*C*(bottom**2-2.5375**2)),loss_hold_ms=1000*hold,Imean_cell_uA=(I+(di*ton+q)/T)*.5e6,loaded_rails='test boundary only')
def budget():
 overhead=rows('ce4/rails.csv');Iraw=sum(float(x['subtotal_uA'])for x in overhead if x['rail']=='RAW')
 hot=sum(float(x['subtotal_uA'])for x in overhead if x['rail']=='V18'and 'diagnostic'not in x['function'])
 assert Iraw==50 and hot<180
 cells=[(r['slot'],r['PCM'])for r in rows('ce4/margin.csv') if r['PCM_trial']==('00' if r['slot'][1]=='B'else '03')]
 assert len(cells)==4
 ports=obj('ce5/trace.json')['paths']
 table=[]
 for cell,pcm in cells:
  item=obj('ce5/FACT.json')['physical'][pcm];assert ports[cell][0][1]=='VBAT_SW_'+cell
  assert item['nets']['4']=='BAT_'+cell+'_N'
  table.append(dict(port=cell,PCM=pcm,source=ports[cell],path='studies substitute isolated cell, never connect VSYS',sign='power out positive, charge in positive',native=item['value'],state=next(x['state'] for x in rows('ce5/BOM.csv')if x['uid']==pcm)))
 tab('ports.csv',table)
 # Nominal 25C dynamic model plus allocated high-current, hot, leakage and capacitance bounds.
 i25=(Iraw+78+1.773e6*(2/34900+1/465000+1/500000))*1e-6
 cases=[bound(vf,E,C,1013.3123+extra,I,p)for vf,E,C,extra,I,p in itertools.product([.5,.60],[3.2,3.3,3.35],[34,19.9],[0,474.7],[i25,.00023,.0003],[False,True])]
 cases.extend([bound(.5,3.30,C,1013.3123,i25,True,.0013)for C in (34,19.9)])
 tab('bounds.csv',cases);print([(q['trough'],q['minimum_OCV_maintain_probe'])for q in cases[-2:]])
 standard=bound(.5,3.3,34,1013.3123,i25,True)
 print(standard)
 w=obj('ce5/power/campaign.json')['defer40000'];assert w['min_RAW']>=standard['trough']-.0005
 # KVL loss accounting at representative off point. Diode slope counted in R. LDO charge domain draws equal current + budget.
 i=i25/2;R=1013.3123;raw=3.30-.5-R*i
 power=dict(cell_pair=6.6*i,dcir=2*1.1323*i*i,resistors=2*1007.98*i*i,contact_plus_switch=2*.20*i*i,steering=2*(.50+4*i)*i,RAW=raw*50e-6,V18=1.773*(i25-50e-6),LDO=(raw-1.773)*(i25-50e-6))
 assert abs(2*power['cell_pair']-sum(power.values()))<1e-10
 record('energy.json',dict(reduced=cases[-2],period_map=standard,instantaneous_watch_W=power,derating=cases[0]['Ceff_uF'],hot_allocated_uA=hot,delta_vs_ngspice_mV=1000*(w['min_RAW']-standard['trough']),overheads=overhead,field_remaining_Wh='UNKNOWN: require paired OCV/SOC vs age and T, self-discharge, loaded cutoff and reserve. Per available 1mAh on EACH base only conditional operating hours below.',hours_per_usable_mAh=1000/standard['Imean_cell_uA'],state='No continuous eligibility. Bench envelope conditional. 381us strap current not a guaranteed waveform.'))
 # Two barriers. Inhibit on stale checks, detach, unsupported operating point or brownout. Evaluate with independent state.
 v=[]
 for pre,match,ntc,aux,alive,timeout,lock,weld in itertools.product([0,1],repeat=8):
  good=match and pre and ntc and aux and alive and not timeout and not lock
  v.append(dict(proof=pre,matched=match,NTC_valid=ntc,aux=aux,watch=alive,timeout=timeout,latched=lock,BAT_switch_weld=weld,request_DC=bool(good),request_BAT=bool(good),may_pass_residual=bool(weld or good),physical_proof=False))
 tab('inhibit.csv',v)
 r=[]
 for t in rows('ce4/margin.csv'):
  if t['dc_device']!='LTC4126 trial':continue
  k=t['slot'];g=obj('ce5/charge/campaign.json')
  q=g['qualify2500']['details'][k];w=g['weldB2500']['details'][k]
  assert int(t['ovp_gap_min_mV'])==({'00':4255,'03':4405}[t['PCM_trial']]-(4242 if k[1]=='B'else 4394))
  r.append(dict(**t,terminal_uC=q['latched_uC'],single_weld_uC=w['latched_uC'],terminal_us=q['tail_below_10uA_us'],weld_us=w['tail_below_10uA_us'],isolated_cap_max_V=q['maxBAT'],terminal_evidence='8.5mA behavioral, fault 52ms. NOT a PCM model or charge approval'))
 tab('protection.csv',r)
 emit('supervision.dot','''digraph supervision {
 rankdir=LR
 node [shape=box]
 Cold -> Prove [label="RAW > 2.60, 1V8 valid"]
 Prove -> Watch [label="WD initialized, self-test, manual"]
 Watch -> Test [label="fresh 2.65V margin, 50ms guard, both bases"]
 Test -> Watch [label="end 2.1ms envelope"]
 Watch -> Watch [label="3.20V previously running only if RAW >= 2.5375"]
 {Test Watch Prove} -> Lock [label="rail fault, wet, heat, loss of supervision or contact uncertainty"]
 Lock -> Cold [label="manual only, workload and charge OFF"]
}''')
if __name__=='__main__':budget()
