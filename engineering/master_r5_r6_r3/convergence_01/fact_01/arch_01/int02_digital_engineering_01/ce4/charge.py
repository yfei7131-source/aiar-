"""Four independent DC cells in fixture section 03. Synthetic current envelope, no permission to charge."""
from analog import *
from itertools import product
def screen():
 h=obj('ce2/slots.json');w=[];truth=[]
 for j,t in enumerate(slots):
  x=h['slots'][t]
  lo,hi=(4306,4394) if j%2 else(4158,4242)
  for part in ('00','03'):
   r=x['PCM_screen'][part][1]['ovp_V']
   w.append(dict(slot=t,charger=x['charger'],PCM=x['protector'],identities=x['identity'],cell=('GRP220535' if j%2 else 'LP400718'),VSEL=j%2,dc_device='LTC4126 trial',reset_mA='fixed 7.5 conditional 6.5..8.5',vreg_mV=[lo,hi],PCM_trial=part,UVP_typ_mV=2300 if part=='03' else 2800,ovp_gap_min_mV=round(1000*r[0]-hi),ovp_gap_max_mV=round(1000*r[1]-lo),residual_OVP_uC_at_1p5s=12750,cc_thermal_mW_at5V3p8=10.2,limit='0..60 overlap only. No SOA or transient assurance. Keep separate TB6 port.',early_timer_CC_only_mAh=6.5*5.1,qualified=False))
  for seq,match,a1,a2,pcm,fault in product((0,1),(0,1),('ok','open','short','hot','cold'),('ok','open','short','hot','cold'),(0,1),('none','A_weld','B_weld','shared_short','logic_off')):
   A=(seq and match and pcm and fault!='logic_off')or fault in ('A_weld','shared_short')
   B2=(a2=='ok'and pcm and fault!='logic_off')or fault in ('B_weld','shared_short')
   allow=bool(A and B2 and pcm and a1 in ('ok','short'))
   unsafe=allow and not all((a1=='ok',a2=='ok',seq,match,pcm))
   truth.append(dict(slot=t,after_reset_proven=seq,pre_matched=match,TS1=a1,TS2=a2,PCM_on=pcm,fault=fault,A=int(A),B=int(B2),possible_CC=int(allow),inhibit_gap=int(unsafe)))
 tab('margin.csv',w);tab('charge/logic.csv',truth)
 record('charge/screen.json',dict(total=len(truth),uncontained=sum(x['inhibit_gap']for x in truth),assumption='TS1 short disables internal NTC, so a second healthy permissive cannot by itself prove TS1 wiring. No software CE. Any unqualified sensor requires both paths off. Default sequencing assumes last reset cleared. Test only ideal gates.',criteria=h['criteria'],inherited='ce3/margins.csv',pack=h['pack'][0]))
def dc(tag,mode='DC',fault='',dt=10000,high=False,short=False):
 ev=[(0,'POR'),(300,'pre')] if short else [(0,'POR'),(300,'pre'),(30000,'match'),(35000,'release'),(40000,'power'),(52000,'fault'),(64000,'reset'),(70000,'input_again'),(92000,'settle')]
 end=2500 if short else 110000
 s=start(tag)+'Vbus vbus 0 5\nVaux aux 0 1.8\nVerr err 0 PWL(0 0 52m 0 52.01m 1)\n'
 for j,t in enumerate(slots):
  n=(j+1)*100;K=lambda c,k:c+str(n+k)
  p,b=port(K('J',2));ts,en,_,sel,_,_,ac,bat,_,_,u,ot,z=port(K('U',3))
  assert ac==en==z=='0' and sel==(bat if j%2 else '0')
  v=((4.35 if j%2 else 4.2) if high else [3.8,3.65,3.4,3.8][j])
  r=[.44,1.0478,1.1323,.48][j]
  s+=f'V{t} chem_{t} {b} {v}\nRcell{t} chem_{t} {p} {r}\n'
  q=port(K('Q',1));assert q[0]=='0' and q[3]==b and q[2]==q[5]
  s+=f'Rds{t} {b} {q[2]} .04\nBch{t} {q[2]} 0 I=v({q[2]})*(1e-8+25*'+('(1-v(err))' if fault=='pcm'else'1')+')\n'
  for i in (5,6,7,8,9,11,13):s+=pas(K('R',i),.99 if i in (7,8) else 1)
  for i in range(2,6):s+=pas(K('C',i),2 if i==3 and high else 1)
  s+=f'Roff{t} {ot} 0 1G\nRbleed{t} {bat} 0 100Meg\n'
  for i in (10,12):
   k=K('R',i);h,l=port(k)
   val2={'ts_open':1e10,'ts_short':.1,'shared':.1,'hot':3800}.get(fault,10000) if i==10 else {'aux_open':1e10,'aux_short':.1,'hot':3800,'shared':.1}.get(fault,10000)
   s+=f'B{k} {h} {l} I=v({h},{l})/({unit(k)}+({val2}-{unit(k)})*v(err))\nRret{k} {l} 0 .01\n'
  for i in (3,4,5,6):
   k=K('S',i);g=port(k)[2]
   shape={3:[(0,0),(300,0),(310,1),(35000,1),(35010,0)],4:[(0,0),(30000,0),(30010,1)],5:[(0,0),(40000,0),(40010,1),(64000,1),(64010,0),(70000,0),(70010,1)],6:[(0,0),(39000,0),(39010,1)]}[i]
   if fault=='hard'and i==4:shape=[(0,0),(300,0),(300.05,1)]
   if fault=='unproved' and i in (4,5):shape=[(0,0),(end,0)]
   if fault in ('pcm','aux_open','aux_short','hot')and i==6:shape.extend([(52050,1),(52060,0)])
   if fault=='shared' and i==6:shape=[(0,1),(end,1)]
   s+=f'V{g} {g} 0 '+pw(shape)+'\n'+sw(k,'v('+g+')',.15 if i in (3,4)else .5,1e12)
  # Only the fixed-current ceiling under test. Smooth headroom loss and CV turn-down, not an IC macro.
  cc={'DC':8.5,'reset155':10,'reset180':10,'max155':10.5,'base170':obj('ce2/slots.json')['slots'][t]['CC_mA'][-1]}[mode]
  cv=(4.394 if j%2 else 4.242)if mode=='DC'else 4.20
  qualify=f'((v({ts})<.15)+((v({ts})>.364*v({u}))*(v({ts})<.75*v({u}))))' if mode=='DC' else '1'
  s+=f'Bcc{t} {u} {bat} I={cc}m*min(1,max(0,(v({u},{bat})-.08)/.12))*min(1,max(0,({cv}-v({bat}))/.015))*{qualify}\n'
 return s+control(tag,dt,end,['i(v'+k.lower()+')'for k in slots]+['v(bat_'+k.lower()+')'for k in slots]+['v(dc_'+k.lower()+')'for k in slots]+['v(ts_rb)','v(nt_rb)','v(n_rb)']),ev,end
tests={'dc':{},'dcstep':dict(dt=5000),'full':dict(high=True),'skip':dict(short=True,fault='hard',dt=100),'skip2':dict(short=True,fault='hard',dt=50),'reset155':dict(mode='reset155'),'max155':dict(mode='max155'),'reset180':dict(mode='reset180'),'original':dict(mode='base170')}
for f in ['pcm','aux_open','aux_short','ts_open','ts_short','hot','unproved','shared']:tests['c'+f]=dict(fault=f)
def charge():
 screen();w=[];r={}
 for k,p in tests.items():
  k='v_'+k;s,e,z=dc(k,**p)
  assert len(set(re.findall(r'^V\w+ (\w+)',s.lower(),re.I|re.M)))==sum(v.startswith('V') for v in s.splitlines())
  if (tmp/(k+'.json')).exists():
   m,d=obj('ce4/_run/'+k+'.json');assert sha(s.encode())==m['deck_sha256']
  else:
   c,m=run('charge',k,s,z);d=stats(c,m,e,True);t=c['time']
   m['parameters']=p
   if z>100000:
    at=lambda u:bisect_left(t,u*.001)
    m['before_match_mV']=[1000*([3.8,3.65,3.4,3.8][j] if not p.get('high')else(4.35 if j%2 else 4.20))-1000*c['v(bat_'+sl.lower()+')'][at(29.99)] for j,sl in enumerate(slots)]
    m['RB_mA_at_50_53_65_75_109ms']=[1e3*c['i(vrb)'][at(u)] for u in [50,53,65,75,109]]
    m['tail_RB_uA_delta']=1e6*(c['i(vrb)'][-1]-c['i(vrb)'][at(100)])
   record('_run/'+k+'.json',[m,d])
  print(k,round(m['worst_mA'],7),*[round(x,3)for x in m.get('RB_mA_at_50_53_65_75_109ms',[])])
  r[k]=m;w+=d
 tab('charge/peaks.csv',w);record('charge/results.json',r)
if __name__=='__main__':charge()
