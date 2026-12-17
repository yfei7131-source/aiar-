"""Left wet sensing off-state fixed point, independent of the four live branch models. No alternate part selected."""
from waves import *
from bisect import bisect_left
def check_loop():
 h=obj('ce6/FACT.json')['physical']
 def verify(k,pins,val):
  item=h[k];assert item['value']==val and list(item['nets'].values())==pins
 verify('PCB2:D1',['WET_PAD_L','GND','DET_L_REM','DET_L_REM','V5_POGO_L','WET_PAD_L'],'USBLC6-2SC6')
 verify('PCB2:U27',['WET_EN_L','GND','WET_PAD_L','VTH_1V65','3V3'],'TLV7031DCKR')
 verify('PCB2:U28',['VBUS_5V','GND','WET_EN_L','','V5_POGO_L','V5_POGO_L'],'TPS22919DCKR')
 verify('PCB2:R_WET_SNS_L',['3V3','WET_PAD_L'],'100k_1pct')
 verify('PCB1:R_DETL_PU',['3V3','DET_L_REM'],'10k_1pct')
 verify('PCB2:R_VTH_L1',['3V3','VTH_1V65'],'100k_1pct')
 verify('PCB2:R_VTH_L2',['VTH_1V65','GND'],'100k_1pct')
 verify('PCB2:C_VTH_L',['VTH_1V65','GND'],'100nF')
 outp={}
 for dt in [10000,5000]:
  tag='wet'+str(dt)
  # U28 forced off condition. Output is tested for consistency with ideal U27 request, not a closed-loop transient.
  net=f"""CR06 left off-state consistency check. NOT FOR FAB
.options method=gear reltol=1e-7
Vhost vcc 0 3.3
R1 vcc th 100k
R2 th 0 100k
C1 th 0 100n
Vdry dry 0 pwl(0 0 10m 0 10.1m 1)
"""
  probes=['v(th)'];tests=[]
  for j,(d,r,det,iso) in enumerate([(.2,24,1,0),(.65,24,1,0),(1.1,24,1,0),(1.1,240,1,0),(.65,24,0,0),(.65,24,1,1)]):
   net+=f"""Rw{j} vcc pad{j} 100k
Rd{j} vcc det{j} {10000 if det else 1e10}
Rpd{j} v5_{j} 0 {r}
Bwet{j} pad{j} 0 I=V(pad{j})*(1e-10+.001*(1-V(dry)))
Bclw{j} pad{j} v5_{j} I={1-iso}*max(0,V(pad{j},v5_{j})-{d})/10
Bcld{j} det{j} v5_{j} I={1-iso}*max(0,V(det{j},v5_{j})-{d})/10
"""
   probes+=['v(pad'+str(j)+')','v(det'+str(j)+')','v(v5_'+str(j)+')']
   tests.append(dict(drop=d,QOD=r,det10k=det,uncoupled_control=iso))
  c,m=run('lab',tag,net+control(tag,dt,80000,probes),80000)
  for j,row in enumerate(tests):
   q,y,w=[c[n]for n in probes[1+j*3:4+j*3]]
   margin=q[-1]-c['v(th)'][-1]
   row.update(wet_V=q[0],dry_V=q[-1],out_off_V=w[-1],det_off_V=y[-1],Vplus_minus_ref=margin,persists_if_off=margin<0,last_1ms_spread=max(q[bisect_left(c['time'],.079):])-min(q[bisect_left(c['time'],.079):]))
   assert (margin<0)==(not row['uncoupled_control'])
  outp[tag]=dict(proof=m,points=tests)
 assert max(abs(u['dry_V']-v['dry_V']) for u,v in zip(*(h['points']for h in outp.values())))<1e-5
 record('clamp.json',outp);print(tests[1],tests[-1])
if __name__=='__main__':check_loop()
