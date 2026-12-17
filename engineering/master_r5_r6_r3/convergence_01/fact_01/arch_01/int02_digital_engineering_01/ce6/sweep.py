"""Independent-variable tests. One deck per point, all four cell currents retained."""
from waves import *
from bisect import bisect_left
index={}
def grid(a,ns,n):
 return 'Vgrid grid 0 PWL(0 0 '+' '.join(f'{a+i*ns/1000:.10f}u {i%2}'for i in range(n+1))+')\n'
def case(tag,seed,dt,cp=None,grid_ns=None,method=None,tol=None,solo=False,hold=False,long=False):
 fam='power' if cp is not None or hold else 'charge';meta=obj('ce5/'+fam+'/campaign.json')[seed]
 p=D/'ce5'/meta['deck'];b=p.read_bytes();assert sha(b)==meta['deck_sha256'];base=b.decode().split('.tran ')[0].split('\n',1)[1]
 stop=round(meta['stop_s']*1e6);probes=meta['variables'][1:]
 if long:
  stop=350000
  base+=grid(300.101,grid_ns*2,round(100/(grid_ns*2))).replace('Vgrid grid','Vafter after')
 if hold:
  base=re.sub(r'(V[RL]B oc[RL]B 0 PWL\(0 0 100u 3\.3)\)',r'\g<1> 650m 3.3 651m 3.2)',base)
  assert base.count('651m 3.2')==2 and '559m 0 559.01m 1'in base
  probes=probes+['v(ready)','v(trip)','v(req)']
 elif cp is not None:
  assert base.count('2.0000000001e-11')==4
  base=re.sub('^C(.)06 .*$',lambda t:t[0].rsplit(' ',1)[0]+f" {(cp if not solo or t[1]=='2' else 0)*1e-12:g}",base,flags=re.M)
  base=re.sub('^Vgrid .*\n',grid(300,grid_ns,round(100/grid_ns)),base,flags=re.M)
  probes=probes+['v(b_rr)','v(mid_rr)']
 elif grid_ns:base+=grid(300,grid_ns,round(50/grid_ns))
 if method:base=re.sub(r'method=\w+ reltol=\S+',f'method={method} reltol={tol}',base)
 deck=f'CR06 {tag} in isolation from {seed}. NOT FOR FAB\n'+base+control(tag,dt,stop,probes)
 z=B/'lab'/(tag+'.json')
 if z.exists():
  m=obj(rel(z));assert m['deck_sha256']==sha(deck.encode());index[tag]=m;return max(t['abs_peak_mA']for t in m['branches'])
 c,m=run('lab',tag,deck,stop);t=c['time']
 if fam=='power':
  for k in probes[:4]:c[k]=[-q for q in c[k]]
 events=[e['edge']for e in meta['events']]
 if hold:events=sorted(events+[[650000,651000,'both bases 3.30 to 3.20V']])
 m.update(summary(c,probes[:4],events))
 m.update(seed=seed,seed_SHA=meta['deck_sha256'],signs=meta['signs'],cfeed_pF=cp,RR_only=solo,options=base.splitlines()[0],grid_ns=grid_ns,dt_ns=dt)
 assert t[-1]*1e6-m['events'][-1]['edge'][1]>1000
 for j,k in enumerate(probes[:4]):
  a=c[k];h=max(range(len(a)),key=lambda i:abs(a[i]))
  m['branches'][j].update(peak_us=t[h]*1e6)
  if cp is not None and j==1:
   ohm=(c['v(mid_rr)'][h]-c['v(land_rr)'][h])/494.01
   m.update(R202_mA=ohm*1e3,displacement_by_KCL_mA=(a[h]-ohm)*1e3,peak_V=[c[l][h]for l in ('v(b_rr)','v(land_rr)','v(tip_rr)')])
  if stop==110000:
   l=bisect_left(t,.052-1e-13);beyond=[t[x]for x in range(l,len(t))if abs(a[x])>=1e-5]
   m['branches'][j].update(positive_uC52=integral(t[l:],[max(0,y)for y in a[l:]])*1e6,last_ge10uA_after52_us=(beyond[-1]-.052)*1e6 if beyond else None,reset64_mA=1000*max(map(abs,a[bisect_left(t,.06399):])),charge_cap52_uC=2.2*c['v(dc_rb)'][l]if not j else None)
 pk=max(x['abs_peak_mA']for x in m['branches'])
 record('lab/'+tag+'.json',m);index[tag]=m;print(tag,pk,flush=True);return pk
def simulate():
 check()
 for dt,g in [(500,.25),(250,.125)]:
  l,h=2.,20.
  for _ in range(8):
   p=(l+h)/2
   pk=case('p%g_%d'%(p,dt),'bypass500',dt,p,g)
   if pk>=10:h=p
   else:l=p
  print('local bracket in pF',dt,l,h)
 case('rr20','bypass500',250,20,.125,solo=True)
 case('all20','bypass500',250,20,.125)
 for method,tol in [('gear','2e-7'),('trap','2e-5')]:
  for step in (5000,2500):
   case(method+str(step),'gear2500',step,method=method,tol=tol)
 for step in [50,25]:
  case('short'+str(step),'skipweld50',step,grid_ns=step/100)
 case('hot2500','guardhot5000',2500)
 case('tail1250','weldB2500',1250)
 for dt in (40000,20000):case('running'+str(dt),'brief40000',dt,hold=True)
 for dt in [20000,10000]:case('extended'+str(dt),'bypass500',dt,20,.125 if dt==10000 else .25,long=True)
 record('lab/index.json',{k:m['raw']for k,m in index.items()})
if __name__=='__main__':simulate()
