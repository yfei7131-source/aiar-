from base7 import *
def thermal():
 a=[];s=[]
 for row in rows('ce7/routes.csv'):
  if row['state'] not in ('four','both_out')or row['corner']!='mid':continue
  p=(float(row['demand_mW'])+float(row['loss_mW']))*.001
  for temp in (25,35,40):
   rmax=(41-temp)/p
   a.append(dict(phase=row['phase'],id=row['id'],rail=row['state'],route=row['route'],T_ambient_C=temp,assumed_heat_W=p,max_Rtheta_K_W=rmax,Tskin_at20K_W=temp+20*p,Tskin_at60K_W=temp+60*p,Tskin_at120K_W=temp+120*p,scenario=row['result'],physical='UNKNOWN; hypothetical continuous all-heat, no thermal network or contact time data'))
 tab('thermal.csv',a)
 for v in [4.75,5.25]:
  for cur in [5,10]:
   loss=4*((v-3)*cur+v*1.)
   s.append(dict(VIN=v,model='4 linear channels, Vbat=3, IQ=1mA per channel assumption',mA=cur,heat_mW=loss,Rmax35=6000/loss,at60KW_C=35+.06*loss,actual='UNKNOWN, no spreading credit or concurrent audio'))
 tab('charge_heat.csv',s)
def sensitivity():
 f=rows('ce7/budgets.csv');curves=rows('ce7/curves.csv');o=[]
 for b in f:
  key=b['phase'],b['id'];t=[r for r in curves if (r['phase'],r['id'])==key]
  cpu=3.3*float(b['base_mA'])*sum((float(r['t1_ms'])-float(r['t0_ms']))/float(r['period_ms']) for r in t if r['segment']=='rest')
  for capacity,frac in [(1,1),(1,.5),(1,.15),(1.5,.15)]:
   for n in [4,2]:
    # Optimistic repartition ceiling. Same RF and peripherals. Moving work may increase traffic.
    p=float(b['average_mW'])-cpu*(1-frac);e=(142 if n==4 else 80)*capacity*3.7
    o.append(dict(phase=b['phase'],id=b['id'],n=n,catalog_mAh_scale=capacity,rest_CPU_fraction=frac,unchanged_event_mW=b['peak_mW'],demand_mW=p,rail_margin_mW=n*3.7*10*.92-p,conditional_h=e*.92/p if p<n*3.7*10*.92 else 'NA',mode='D sensitivity only. Same service and RF assumed, no chip/cell change. Upper energy estimate ignores ESR, pulse and cold constraints.'))
 tab('D_joint.csv',o)
 fault=[]
 route={
 'A':['unchanged power path','buck 3.318V target inaccessible at 3.2 even before losses','no per-cell guard proven','38.1/58.1mA history not interchangeable with TB6','0 new devices; uses existing boards','missing shunts and wrong mic lands remain','qty1 UNKNOWN','FAIL'],
 'B':['isolated RAW store, guarded OR and AON + boosted business B2','B fails 3.2 cold. B2 starts W. G05 and G09 interrupted','stray RR 11.803; B2 single short 10.650mA','OFF after monitor loss model only. Charging path must be redesigned','4.7mF + AON + 4 guard paths. B2 U401 6.25mm2 body plus L/C; 3 functional stops/channel','No package for barrier or approved storage. 214x22u nominal => 918.06mm2 at study envelope. Not minimum.','UNKNOWN, guard custom','FAIL'],
 'C':['BQ25180 per slot, four distinct buses, no parallel SYS','starts charging enabled 10mA reset, 4.2V default','under 40mA guaranteed precision absent; BATFET not TB6 protection','TS/MR per cell, bus reset, cut weld, charger return not qualified','4x1.6x1.1 nominal package abstract 7.04mm2 vs 16mm2 4 WSON bodies, >=12 caps, cut/control excluded','DSBGA footprint, inspection, NTC and bus isolation unresolved','4x USD3.01 distributor snapshot IC only. UNKNOWN landed','FAIL'],
 'D':['counterfactual offload only, same G01..11 service','CPU fraction does not address dropout or radio peak','full power bound shared, missing high-Z fault containment','capacity cannot waive contact, reverse or monitor faults','1.5x capacity assumes unchanged V and form factor without evidence; GRP220535 box 466.48mm3 each. +50% at equal density needs 233.24mm3 each','weight, compute and HD interface change not authorized','UNKNOWN','CONDITIONAL']}
 tab('trade.csv',[dict(zip(['route','design','startup','TB6','fault','area','assembly','cost','result'],[k]+v))for k,v in route.items()])
 for k in route:
  for name,ev,scope0 in [
  ('4/L/R/both/recovery','power.csv boost.csv','LF explicit event, no measured switch current'),
  ('cold / full / unequal / aged','power.csv runtime.csv','voltage, ESR and capacitance proxies, not OCV curves'),
  ('sync / async bounce','hf.csv power.csv','slew source differential, no contact physics'),
  ('stray / single short','hf.csv ladder.csv','local peak, return to steady tail'),
  ('reverse / stuck','hf.csv','imposed RAW clamp / open RR'),
  ('monitor failure','power.csv','health 1->0. False-healthy not captured'),
  ('precharge / welded','hf.csv chg','3mV match vs RR bypass and LB/LR 10mA'),
  ('reset / TS hot / loss','slots.csv ../ce6/energy.json','bounds and inherited temperature tests. No WSON/DSBGA model'),
  ('sensor listener','../ce4/V.json','retain negative example. No reclassification')]:
   direct=k=='B' and name not in ['reset / TS hot / loss','sensor listener']and not name.startswith('precharge')
   fault.append(dict(route=k,fault=name,comparison='same strict battery gate and G loads, routes.csv',evidence=ev if direct or name.startswith(('reset','sensor','precharge'))else'../ce6/energy.json + routes.csv (legacy context, not new waveform)',scope=scope0 if direct else 'conditional bounds / related inherited evidence only. No device-specific claim',native_new='PARTIAL' if direct else 'NOT_RUN',fail_closed='UNPROVEN',exit='same-board fault waveforms with parasitics, contact timings, certified delay, peak and SOA required'))
 tab('faults.csv',fault)
if __name__=='__main__':thermal();sensitivity()
