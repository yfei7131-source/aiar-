"""EA03 charger experiment. Nominal and fault behaviours are explicit test injections, no vendor transient models."""
from facts import tags
from trace import *
def margins():
 old=obj('ce2/slots.json')['slots'];a=obj('ce3/FACT.json')['physical'];mx=[];fault=[];ts=[]
 for i,t in enumerate(tags):
  h=old[t];part=h['protector'];V=4350 if i%2 else 4200
  assert h['programmed_V']*1000==V and a[part]['value']==h['identity'][0]
  for key,acc,amp,deflt,addr,box in [('BQ25170',.008,h['CC_mA'][2],'resistor','pins',4),('BQ25155',.005,7.875,10,'0x6B',3.2),('BQ25180',.005,U,10,'0x6A',1.76)]:
   for sku,nom,uv,ocd in [('00',4275,2800,100),('03',4425,2300,160)]:
    ov=[nom-20,nom+20];reg=[V*(1-acc),V*(1+acc)]
    mx.append(dict(slot=t,cell=h['cell'],charger=key,address=addr,powerup_mA=deflt,cc_max_at_applicable_point=amp,all_T_mA=U,body_only_sqmm=box,PCM_position=part,sch=a[part]['value'],exact=a[part]['pcb_MPN'],PCM_trial=sku,VREG_mV=V,ovpmin_minus_regmax_mV=round(ov[0]-reg[1],4),ovpmax_minus_regmin_mV=round(ov[1]-reg[0],4),UVP_mV=uv,OCD_mV=ocd,OV_delay_ms_max=1500,overshoot_charge_uC_for_7p875mA_1p5s=11812.5,at5p25V_cell3V_charge_path_only_mW=round((5.25-3)*amp,4) if amp!=U else U,verdict='INCOMPATIBLE_REG' if ov[1]<reg[0] else 'HOLD_SOA_TIMING',evidence='TI datasheet screen only. 0..60 PCM. 155 CC only TJ=25C >5mA. 180 no tolerance below 40mA. See sources.'))
  # TS return must be local to charger, not routed through PCM. Hot and cold thresholds in this study deliberately conservative, not TI defaults.
  for temp in (-10,0,10,25,40,45,60,'open','short'):
   rt=1e12 if temp=='open' else .01 if temp=='short' else 1e4*math.exp(3435*(1/(temp+273.15)-1/298.15))
   for off in [0,.1,-.1]:
    # NTC branch to displaced return, fixed resistor to charger ground
    fl=[(ib*1e-6+off/(rt*rn))/(1/(1e4*rf)+1/(rt*rn))for ib,rf,rn in itertools.product([78.4,81.6],[.99,1.01],[.99,1.01])]
    ts.append(dict(slot=t,degC=temp,return_V=off,Vmin=min(fl),Vmax=max(fl),possibly_in_trial_window=max(fl)>=.31 and min(fl)<=.51,OPEN_0p9_detected=min(fl)>.9,physical='UNVERIFIED'))
  for reason in ['host_lost','address_collision','not_read_back','watchdog_reset','hot','NTC_open','NTC_short','Tref_displaced','PCM_open','VSS_lost','pack_reversed','pack_short','VIN_dead_IO_high','ghost_BAT','CE_short_low','disconnect_weld','both_welded','normal','pwr_on','wrong_slot_4V35','cell_SOA_unverified']:
   # AND of independent requirements; no implementation on the product.
   bit=1<<i;mask=15 if reason=='address_collision' else bit
   read=reason not in ('host_lost','not_read_back','watchdog_reset','pwr_on') and mask==bit
   Vcode=(V-3600)//10+(15 if reason=='wrong_slot_4V35' and not i%2 else -15 if reason=='wrong_slot_4V35' else 0)
   ok=read and Vcode==(V-3600)//10 and reason in ('normal','CE_short_low','disconnect_weld')
   # Demand inhibit on detected stuck states, two independent series permissions.
   request=ok and reason=='normal'
   ce_low=request or reason in ('CE_short_low','both_welded')
   connected=request or reason in ('disconnect_weld','both_welded')
   fault.append(dict(slot=t,fault=reason,device='0x6B',isolator_mask=mask,readable=read,voltage_trial_code=Vcode,CE_low=ce_low,link=connected,charging_logic=ce_low and connected,common_cause_counterexample=ce_low and connected and not request,latent_risk='A welded link can discharge into BAT capacitor without CE. CE cannot switch off a battery path. Reset during closure tested separately. Detection not assured.',release=False))
 assert sum(x['common_cause_counterexample']for x in fault)==4
 tab('margins.csv',mx);tab('thermal_return.csv',ts);tab('charge_logic.csv',fault)
 return dict(scanned=len(mx),windows=len(ts),modeled_fault_requirements=len(fault),inrush='Electrical BAT capacitance connect test. 1u effective changed independently to 2u. No actual switched cell. Positive I(Vpack) is charging. Unilateral 7.875mA or nominal reset 10mA source approximates CC while connected only. Four independent cell sources. Shared USB applied ideal.',registers='Not firmware. BQ25155 PMID 4.5V reset leaves only 150mV at RR/LR vs recommended >=200mV. Try 4.7V after checking VIN drop, PMID and thermal limits; 0x37[7:5]=100, bit0 inhibit before permit. VBAT 0x12 60/75, 0x13 code 6, 0x14 range bit 0. Confirm TS_EN, limits, timers, ID 0x35, no faults and exactly one bus channel before permission. I2C WDT expires to defaults. External CE high before valid input plus independently normally-open cell switch. Internal 900k pulldown vs 47k to 1.8 gives 1.71V nominal vs VIH 1.35V only if logic power present. VIO sequence and pin short not proven.',analogs='TS pin 10k || NTC. Mathematical 3435K +/-1% R25, no beta drift. ADC 0.31..0.51V diagnostic window not charger thresholds. 10k fixed shunt alone at sensor open is <0.9V; require independent open and thermal interlock, four separate thermal returns. BQ25180 TS/MR shared. No real cell limits. Output switch control in ngspice is an imposed timeline to isolate mechanisms. Recharge path needs match AND state latch. Not proof of hardware response.',hot='At 5.25V, 3V, 7.875mA charge loss 17.72mW each, sum 70.88mW plus device bias. RR/LR drop and thermal foldback unknown. BQ25155 74.4 C/W JEDEC ~1.32K per isolated package, BQ25180 107.1 C/W JEDEC. Neither establishes G26.',timing='00/03 OVP delay up to 1.5s, input load may contribute extra current. At 7.875mA alone this adds 11.8125mC, voltage rise needs real differential capacity. UVP and short-circuit trip plus PCM release cannot be qualified without the complete cell, FET, polarity and independent temperature interface.')
def experiment(k,pre=True,C=1,live=False,hot=False,cefail=False):
 # Charge port initially empty. Header BAT cap and reversible port switch. Series 2 x 560 ohm limited precharge.
 s='''* Four-slot BAT ports with independent TS returns. Only stimulated behaviours. Time-compressed watchdog event.
.option method=gear reltol=.0002 abstol=1e-11 vntol=1e-6
.model series SW(Ron=.15 Roff=1e10 Vt=.5 Vh=.01)
VS rail 0 5
'''
 probes=[]
 for j,t in enumerate(tags):
  V=[3.2,4.12,3.7,4.25][j];r=[.44,.55,.4,.48][j]
  # normal read at 20ms, permission from 22ms, reset at 25ms. Changing time deliberately exposes finite link delay.
  end=25.15 if live else 24.98
  hold=25.08 if live else 24.95
  limit=.010 if cefail else .007875
  s+=f'''Vpack{t} p{t} 0 {V}
Rd{t} p{t} cell{t} {r}
Cbat{t} bat{t} 0 {C}u ic=0
Vprep{t} pre{t} 0 PWL(0 0 1m 0 1.01m {int(pre)} 20.5m {int(pre)} 20.51m 0)
Spre{t} cell{t} n{t} pre{t} 0 series
RpA{t} n{t} mid{t} 560
RpB{t} mid{t} bat{t} 560
Vbulk{t} arm{t} 0 PWL(0 0 20m 0 20.01m 1 {end}m 1 {end+.010}m 0)
Sbulk{t} cell{t} bat{t} arm{t} 0 series
Vcc{t} sel{t} 0 PWL(0 0 22m 0 22.01m {limit} 25m {limit} 25.001m .010 {max(25.002,hold)}m .010 25.2m 0)
Ven{t} en{t} 0 PWL(0 0 21m 0 21.01m 1 {hold}m 1 {hold+.01}m 0)
Itherm{t} 0 ts{t} 80u
Rf{t} ts{t} 0 10k
Rntc{t} ts{t} rt{t} {3700 if hot and j==1 else 10000}
Vreturn{t} rt{t} 0 {0.100 if hot and j==3 else 0}
Bcc{t} rail bat{t} I=v(sel{t})*v(en{t})*(v(ts{t})>.31)*(v(ts{t})<.51)
'''
  probes+=['i(vpack'+t.lower()+')','v(bat'+t.lower()+')','v(ts'+t.lower()+')']
 return s+control(k,5000,30000,probes).replace('5000n\n.control','5000n uic\n.control')
def run4():
 check();o=margins();tests={}
 for k,cfg in [('direct',dict(pre=False)),('pre',{}),('tolerance',dict(C=2)),('reset',dict(live=True)),('TS',dict(hot=True)),('stuck',dict(cefail=True))]:
  key='chg'+k
  cc,r=run('charge',key,experiment(key,**cfg),30000)
  r['branches']={};tt=cc['time']
  for t in tags:
   z=cc['i(vpack'+t.lower()+')'];w=sign(z)
   for field,lo,hi in [('pre',.001,.020),('link',.020,.021),('cc',.023,.024),('reset',.025,.0252)]:
    seg=[x for x,y in zip(z,tt) if lo<=y<hi];w[field+'_mA']=max(map(abs,seg))*1000
   w['TS_V']=cc['v(ts'+t.lower()+')'][-1]
   w['match_error_before_mV']=(cc['v(bat'+t.lower()+')'][next(i for i,x in enumerate(tt) if x>=.020)]-dict(RB=3.2,RR=4.12,LB=3.7,LR=4.25)[t])*1000
   w['strict']=w['abs_peak_mA']<10
   r['branches'][t]=w
  r['input']=cfg;tests[k]=r;print(k,[(round(v['abs_peak_mA'],6),v['strict'])for v in r['branches'].values()])
 o['tests']=tests;record('charge.json',o)
if __name__=='__main__':run4()
