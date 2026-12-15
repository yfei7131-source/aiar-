"""EA05. Preserve the fixed H branch and observation point. Only the candidate paths are actuated."""
from waves import *
from bench import readnet
from bisect import bisect_left
dev=readnet()
assert obj('ce5/sentinel.json')==dev and set(obj('ce5/trace.json')['paths'])>=set(slots)
def part(k):
 return ' '.join('0'if x in ['G','Z']else x for x in dev[k]['pins'])
def val(k):
 return float(re.sub('[a-zA-Z]+$','',dev[k]['value']))*{'':1,'k':1e3,'Meg':1e6,'u':1e-6,'n':1e-9,'p':1e-12}[re.search('[a-zA-Z]*$',dev[k]['value'])[0]]
def lineage():
 for kind in ['ahead','veto']:
  for ref,m in obj('ce4/'+kind+'.json').items():
   w=dev[ref]
   assert m['value']==w['value']
   if ref.endswith('04') and ref.startswith('S') and kind=='veto':
    assert w['pins'][0]==m['pins'][0] and w['pins'][1]==dev[ref[:-1]+'7']['pins'][0] and m['pins'][1]==dev[ref[:-1]+'7']['pins'][1]
   else:assert w['pins']==m['pins'],ref
 assert len(slots)==4 and len(set(slots))==4
def seed(path):
 b=(D/('ce4/'+path+'.cir')).read_bytes()
 assert blob(b)==git('rev-parse',P+':'+scope+'/ce4/'+path+'.cir').decode().strip()
 return b.decode().split('.tran')[0].split('\n',1)[1]
def change(s,id,value):
 p,n=re.subn('^'+id+' .*$',lambda _:value,s,flags=re.M);assert n==1,id
 return p
def stamps(s):
 ev={0:'power'}
 for line in s.splitlines():
  if line.startswith('Vgrid') or not line.startswith('V') or 'PWL(' not in line:continue
  w=line.split('PWL(')[1].split(')')[0].split()
  for a,b,c,d in zip(w[::2],w[1::2],w[2::2],w[3::2]):
   if b!=d:
    t=float(a.rstrip('um'))*(1000 if a.endswith('m') else 1)
    ev[t]=ev.get(t,'')+' '+line.split()[0]+'='+d
 return ev
def measure(tag,s,stop,dt,extra,charge=False,ev=None):
 g='charge' if charge else 'power'
 keys=['i(v'+k.lower()+')'for k in slots]
 deck='EA05 '+tag+' isolated. NOT FOR FAB\n'+s+control(tag,dt,stop,keys+extra.split())
 path=B/g/(tag+'.raw.bp.xz')
 if path.exists():
  assert (B/g/(tag+'.cir')).read_text()==deck and obj('ce5/log/'+tag+'.json')['rc']==0
  b=unpack(path);c=cols(b);t=c['time'];assert abs(t[-1]*1e6-stop)<1e-6
  m=dict(deck=g+'/'+tag+'.cir',deck_sha256=sha(deck.encode()),raw=rel(path)[4:],uncompressed=info(b),variables=list(c),samples=len(t),start=t[0],stop_s=t[-1],maxstep_s=max(b-a for a,b in zip(t,t[1:])),rc=0)
 else:c,m=run(g,tag,deck,stop)
 if not charge:
  for k in keys:c[k]=tuple(-x for x in c[k])
 if ev==None:ev=stamps(s)
 ed=[(t,t,n)for t,n in sorted(ev.items())if t<stop]
 m.update(summary(c,keys,ed));m.update(signs='into' if charge else 'out of',step_ns=dt)
 return c,m
def at(c,node,us):
 return c['v('+node+')'][bisect_left(c['time'],us*1e-6)]
def segment(c,node,u,v):
 t=c['time'];return c['v('+node+')'][bisect_left(t,u*1e-6):bisect_left(t,v*1e-6)]
def after(c,key,at_us,level):
 t=c['time'];a=bisect_left(t,at_us*1e-6)
 last=next((i for i in range(len(t)-1,a-1,-1) if abs(c[key][i])>=level),a-1)
 if last<len(t)-1:return t[last+1]*1e6-at_us
def power(mode,dt):
 short=mode in ('fast','feed','bypass','ideal','tame','barrier')
 fault=mode in ('shed','weld','double','collapse')
 base='packshort' if mode in ('bypass','ideal','tame','barrier')else 'pack' if short or mode in ('cycle','interlock') else 'qualfine'
 s=seed('power/'+base)
 stop=2400 if short else 1350000
 # Derive each new shunt from an exported symbol. 0,2pF and 20pF are stress points.
 cf={'ideal':0,'fast':0,'bypass':10,'feed':10,'barrier':10,'tame':1}.get(mode,1)
 for j,k in enumerate(slots,1):
  rn=f'R{j}01';cn=f'C{j}06';a=f'ctrl{k}'
  assert val(rn)==499 and part(rn) in s and val(cn)==2e-12 and part(cn)==f'B_{k} LAND_{k}'
  s+=f'{cn} {part(cn)} {val(cn)*cf+1e-21:.12g}\n'
  if mode in ('barrier','serviceT','watchT'):
   o=obj('ce5/limit.json');r=o['R'+str(j)];c=o['S'+str(j)]
   assert o['J'+str(j)]['pins']==dev[f'S{j}01']['pins']==[r['pins'][0],c['pins'][1]] and r['pins'][1]==c['pins'][0]
   s=s.replace(f'BS{j}01 LAND_{k} TIP_{k} I=V(LAND_{k},TIP_{k})',f'BS{j}01 DROP_{k} TIP_{k} I=V(DROP_{k},TIP_{k})')
   s+=f"Rinsert{j} {' '.join(r['pins'])} {float(r['value'])*(.99 if short else 1.01)}\n"
  if short and j%2==0:
   s=change(s,'Vcontact'+k,f'Vcontact{k} {a} 0 PWL(0 0 300u 0 300.1u 1)')
  if mode=='sag'and j%2==1:s=change(s,'V'+k,f'V{k} oc{k} 0 PWL(0 0 100u 3.3 650m 3.3 651m 3.2)')
  if mode=='collapse'and j%2==1:s=change(s,'Vcontact'+k,f'Vcontact{k} {a} 0 PWL(0 1 611m 1 611.0001m 0)')
 if short:
  # Force time breakpoints throughout 100 ns contact. No change of electrical stimulus.
  n=200 if dt==1000 else 400
  s+='Vgrid grid 0 PWL(0 0 '+' '.join(f'{300+.1*i/n:.9f}u {i%2}' for i in range(n+1))+')\n'
 if mode=='cold':s=s.replace('100u 3.3)','100u 3.2)')
 if mode in ('defer','interlock','brief'):
  # Defer one whole period after READY. Soft command edges. Interlock trace represents conservative missing-bases policy.
  s=change(s,'Vcmd','Vcmd req 0 PULSE(0 1 610m 100u 100u 1.9m 50m)')
  if mode=='brief':s=s.replace('1.9m 50m)','1.1m 50m)')
  if mode=='interlock':
   s=change(s,'Brequest','Brequest go 0 V=v(req)*((time<.65)+(time>1.155))')
 if mode in ('hot','lowbias'):
  s=s.replace('10000.0+(10000.0-10000.0)','5300.0+(5300.0-5300.0)').replace('1.773','1.827').replace('78u*','43u*')
  if mode=='lowbias':s=s.replace('1.645e-05','9.4e-06')
 if mode=='leak':s=s.replace('50u*','120u*').replace('0.25)/2','0.30)/2')
 # Remove any unsupported diagnostic grants. Watch-only after a sag. Deliberate pulse for qualification stress only.
 if mode in ('cold','sag','leak','watchT'):s=change(s,'Vcmd','Vcmd req 0 0');s=change(s,'Vready','Vready ready 0 0')
 if fault:
  s=change(s,'Vcmd','Vcmd req 0 PWL(0 0 610m 0 610.01m 1)')
  s=change(s,'Vwd','Vwd wd 0 PWL(0 1 611m 1 611.01m 0)')
  if mode in ('weld','double'):s=s.replace('*(v(aen))','*(v(ready))')
  if mode=='double':s=s.replace('*(v(ben))','*(v(ready))')
 # WDO and ready lines, watchdog initial strap stress for 381us. Pull-downs modeled on raw reflected 1.8 V logic.
 assert part('R14')=='AEN 0' and part('R15')=='BEN 0' and part('S3')=='PROBE 0 KILL'
 s+=f'''Bpd RAW 0 I=min(1.8,max(0,v(raw)))*(v(aen)/{val('R14')}+v(ben)/{val('R15')})
Binit RAW 0 I=v(raw)*((1-v(ready))/{val('R3')}+(time<.000381)/{val('R1')})
Bkill kill 0 V=(1-v(wd))*min(1,max(0,(v(raw)-1.6)*5))
BS3 PROBE 0 I=v(PROBE)*(1e-9+.01*v(kill))
'''
 ev=stamps(s)
 if not short and mode not in ['cold','sag','leak','watchT'] and not fault:
  for i in range(610000 if mode in ('defer','interlock','brief') else 360000 if base=='pack' else 560000,stop,50000):ev[i]='request'
 tag=mode+str(dt)
 c,m=measure(tag,s,stop,dt,'v(raw) v(v18) v(probe) v(ben) v(wd) v(tip_rr) v(land_rr)',ev=ev)
 m.update(seed=base,cfeed_pF=cf*2,final_RAW=c['v(raw)'][-1],final_V18=c['v(v18)'][-1])
 if not short:
  m.update(raw_559=at(c,'raw',558900),rail_559=at(c,'v18',558900),min_RAW=min(segment(c,'raw',560000,stop+1)),min_V18=min(segment(c,'v18',560000,stop+1)),max_probe=max(c['v(probe)']),end_probe=c['v(probe)'][-1])
  if fault:m.update(trip_to_100mV_us=after(c,'v(probe)',611000,.1),residual_1ms=at(c,'probe',612000),raw_1ms=at(c,'raw',612000))
  else:
   cr=19.9 if mode=='lowbias'else 34
   m['cycles']=[dict(t_us=t,raw_min=min(segment(c,'raw',t,t+50000)),dU_raw_uJ=cr*(at(c,'raw',t+50000)**2-at(c,'raw',t)**2)/2,V18min=min(segment(c,'v18',t,t+50000))) for t in range(560000,1300000,50000)]
 print(tag,round(max(z['abs_peak_mA'] for z in m['branches']),5),*[round(m.get(k,0)or 0,6)for k in ['raw_559','min_RAW','min_V18','residual_1ms','trip_to_100mV_us']])
 return tag,m
def batch(cases,g,fn):
 lineage();out={}
 for name,steps in cases.items():
  for dt in steps:
   k,x=fn(name,dt);out[k]=x;record(g+'/campaign.json',out)
if __name__=='__main__':
 batch({**{s:[1000,500]for s in ['barrier','fast','ideal','feed','bypass','tame']},**{s:[80000,40000]if s in ['brief','cycle','serviceT','dual','double','shed','defer','interlock'] else [50000] for s in ['brief','serviceT','watchT','defer','interlock','dual','cold','sag','cycle','hot','lowbias','leak','shed','weld','double','collapse']}},'power',power)
