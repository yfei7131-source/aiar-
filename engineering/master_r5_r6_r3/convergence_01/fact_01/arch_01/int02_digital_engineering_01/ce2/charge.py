"""Four ISET ports, pack temperature references and protector time-domain discrimination.
Behavioral sensitivities, never a TI transistor model, not a basis to energize."""
from core import *
import gzip,itertools
def simulate(name,d):
 p='ce2/c2/'+name+'.cir'
 out(p,d+f'\nquit\n.endc\n.end\n')
 r=native(name,linux('ngspice','-n','-b',p))
 assert not re.search('(?i)aborted|timestep too small|fatal|error:',r['stdout']+r['stderr'])
 b=(D/f'delivery/ce2/{name}.dat').read_bytes()
 out('ce2/c2/'+name+'.dat.gz',gzip.compress(b,mtime=0))
 x=[list(map(float,r.split())) for r in b.splitlines()[1:]]
 assert all(all(map(math.isfinite,y)) for y in x)
 return x
def c2():
 check()
 p=obj('NATIVE.json')['parts'];links=obj('POWER.json')['charge']['links']
 h='* CE02 Incremental impedance seen at four ISET pins, ideal AC port. RC is a hypothesis.\n'
 t='* CE02 synthetic independent charge channels. Forced OCV ramp, no cell dynamics.\n.options reltol=0.0001\n'
 cols=[];signals=[];rows={};corners=[]
 for ix,(k,f) in enumerate(links.items()):
  uid=f['PCB']; u=uid+f['charger'];reg=4.2 if k.endswith('B') else 4.35
  R=f['ISET_ohm'];vs=f['VSET_ohm'];prot=uid+f['protector']
  assert p[u]['nets']['2']=='ISET_'+k and p[u]['nets']['7']=='VSET_'+k and p[u]['nets']['3']=='NTC_'+k
  assert p[uid+'R_BP_'+k]['part']=='330R' and p[uid+'C_BP_'+k]['part']=='100nF'
  limits=[270000/R/1.01,300000/R,330000/R/.99];reglim=[reg*.992,reg*1.008]
  assert limits[0]>10 and limits[2]<50
  ov={}
  for code,base in [('00',4.275),('03',4.425)]:
   ov[code]=[dict(T_C=tc,ovp_V=[base-e,base+e],ovpmin_minus_regmax_mV=round((base-e-reglim[1])*1000,5),ovpmax_minus_regmin_mV=round((base+e-reglim[0])*1000,5)) for tc,e in [('25',.01),('0..60',.02)]]
  rows[k]=dict(charger=u,protector=prot,FET=uid+f['FET'],identity=[p[prot]['part'],p[prot]['property_mpn']],hold=f['identity_hold'],ISET_ohm=R,VSET_ohm=vs,REG_V=reglim,CC_mA=limits,programmed_V=reg,PCM_screen=ov,ideal_pre_mA=.2*limits[1],ideal_term_mA=.1*limits[1],conditional_dissipation_mW_at_5V_3V=2*limits[2],cell='LP400718' if k.endswith('B') else 'GRP220535',cell_signed=False,NTC='NTC_'+k,cell_negative='BAT_'+k+'_N',verified_soA=U,decision='HOLD')
  h+=f'I{k} 0 iset_{k} AC 1u\nRiset{k} iset_{k} 0 {R}\nRz{k} iset_{k} z{k} 1000\nCz{k} z{k} 0 10n\n'
  cols.append(f'vm(iset_{k})')
  # Ramp crosses regulated output, then sustained externally forced fault. Timer starts at threshold.
  rlo=reglim[0];rhi=reglim[1]
  t+=f'''Vreg{k} reg{k} 0 {rhi}
Vcell{k} cell{k} neg{k} PWL(0 3.8 .2 {rlo-0.05} .4 {rlo} .6 {rhi} 2.5 {rhi} 2.7 4.5 4.8 4.5)
Vneg{k} neg{k} 0 PWL(0 0 4.3 0 4.31 0.1 4.8 0.1)
Rbp{k} cell{k} bat{k} 330
Cbp{k} bat{k} neg{k} 100n
Vntc{k} sense{k} 0 PWL(0 .38 1 .38 1.01 1.2 1.4 1.2 1.41 .38 2.3 .38 2.31 .1 2.4 .1 2.41 .38 4.8 .38)
Bts{k} ts{k} 0 V=v(sense{k})+v(neg{k})
Bpermit{k} ok{k} 0 V=(v(ts{k})>.2)*(v(ts{k})<.99)
'''
  for code,v,delay in [('00',4.295,1.5),('03',4.405,1.)]:
   name=k+code
   t+=f'''Bint{name} 0 clk{name} I=(v(bat{k},neg{k})>{v})?1:-v(clk{name})/0.001
Cint{name} clk{name} 0 1 ic=0
Btrip{name} trip{name} 0 V=(v(clk{name})>{delay})
Bcc{name} 0 cell{k} I=v(ok{k})*(1-v(trip{name}))*{300/R}*max(0,min(1,(v(reg{k})-v(cell{k}))/0.025))
'''
  signals.extend([f'v(cell{k})',f'v(ts{k})',f'v(ok{k})',f'v(trip{k}00)',f'v(trip{k}03)',f'i(Vcell{k})'])
  for c,r in itertools.product([5e-9,10e-9,15e-9],[990,1000,1010]):
   for hz in [10,1000,10000,100000]:
    for r0 in [.99*R,1.01*R]:
     gain=abs(1/(1+r0/(r+1/(2j*math.pi*hz*c))))
     corners.append(dict(slot=k,C_F=c,R_ohm=r,RI_ohm=r0,f_Hz=hz,Z_ratio=gain,pole_Hz=1/(2*math.pi*c*(r+r0)),zero_Hz=1/(2*math.pi*c*r)))
 opts='.control\nset wr_vecnames\nset wr_singlescale\nset numdgt=12\nrun\n'
 x=simulate('iset4',h+'.ac dec 20 10 1Meg\n'+opts+'wrdata delivery/ce2/iset4.dat '+' '.join(cols))
 y=simulate('protect4',t+'.tran .5m 4.8 0 .5m uic\n'+opts+'wrdata delivery/ce2/protect4.dat '+' '.join(signals))
 assert y[-1][0]>=4.799 and len(x)==101
 for j,(k,r) in enumerate(rows.items()):
  R=r['ISET_ohm'];r['relative_Z_10kHz']=x[60][j+1]/(R*1e-6)
  assert max(abs(a[j+1]/(R*1e-6)-abs(1/(1+R/(1000+1/(2j*math.pi*a[0]*1e-8))))) for a in x)<1e-8
  r['trip_s_at_00_late_03_early']=[next((a[0] for a in y if a[1+6*j+n]>.5),None) for n in [3,4]]
  r['TS_gate_at_0p1_1p1_2p35_3p0']=[min(y,key=lambda a:abs(a[0]-s))[3+6*j] for s in [.1,1.1,2.35,3]]
  assert r['TS_gate_at_0p1_1p1_2p35_3p0']==[1,0,0,1]
  assert (r['trip_s_at_00_late_03_early'][0]<2.5)==k.endswith('R')
 table('ce2/c2/passive.csv',corners)
 # Analytical 103AT-like beta sensitivity, no NTC chosen
 nt=[]
 for v0,iset,R25,beta in itertools.product([-.1,0,.1],[36.5,39.5],[9900,10100],[3435*.99,3435*1.01]):
  for state,limits in obj('POWER.json')['charge']['thresholds'].items():
   for V in limits['mV']:
    R=(V/1000-v0)*1e6/iset
    tc=1/(1/298.15+math.log(R/R25)/beta)-273.15 if R>0 else U
    nt.append(dict(event=state,offset_V=v0,TSbias_uA=iset,R25=R25,B=beta,threshold_mV=V,R=R,trip_degC=tc))
 table('ce2/c2/ntc.csv',nt)
 record('slots.json',dict(version=version,slots=rows,total_5V3V_linear_mW=sum(e['conditional_dissipation_mW_at_5V_3V'] for e in rows.values()),pack=obj('FACT_COST.json')['pack'],criteria=obj('POWER.json')['charge']['criteria'],model='Incremental passive transimpedance, 1uA AC test. 1k + 10nF series shunt, nominal and 0.5–1.5C sensitivity, chosen here, not TI values. protect4 has two parallel hypothetical independent CC decisions per forced voltage source for trip timing only, not summable cell current. 25mV taper arbitrary. TS inhibit window is conservative static screen, no hysteresis model. 330 ohm/100nF copied from four boards. Negative rail forced offset. No electrochemistry, thermal or transistor/proprietary loop behavior.',failures=['Any sustained full CC at same node/time exceeds 10mA. 330/0.01 = 33kohm plus tolerance exceeds ISET range. No compliant guarantee by resistor-only change.','NTC return to cell negative can float on PCM disconnect. 3-pad base has no independent TS return. A +0.1V return can mask a hot condition. No added wire, ground bypass, shared thermistor or TS bypass.','OVP time window does not constrain overcharge energy without max fault source and cell curve. UVP03 at 2.3V is not approval.','Rds data not a full-temperature bound. 10mA through assumed 78mOhm gives 0.78mV, far below minimum magnitude 85mV OCC/OCD. Short and reversed pack containment and startup require vendor evidence.']))
 print([(k,r['trip_s_at_00_late_03_early'],r['relative_Z_10kHz']) for k,r in rows.items()])
if __name__=='__main__':c2()
