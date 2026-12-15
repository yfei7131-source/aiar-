"""Real sensed TS1 and TS2 inhibit, functional fail-low latch at Veto.net pins. Conditional timing."""
import analog as p
import veto
from charge import *
def verify(fine=False):
 p.a=veto.readnet()
 assert p.a==obj('ce4/veto.json')
 r={};w=[]
 trials=[('healthy',''),('bootshort','ts_short'),('primary','ts_short'),('secondary','aux_short'),('line','ts_open'),('overheat','hot'),('ut','aux_open'),('veto_weld','shared')]
 for tag,fault in ([('primary','ts_short')] if fine else trials):
  k=('fine_'if fine else 'hw_')+tag;s,e,z=dc(k,fault=fault,dt=5000 if fine else 10000)
  if tag=='bootshort':s=s.replace('Verr err 0 PWL(0 0 52m 0 52.01m 1)','Verr err 0 1')
  extra=''
  for j,t in enumerate(slots):
   n=100*(j+1);nt,tr,res,g,_,aux,ts,u,bias=port('U'+str(n+5))
   assert port('R'+str(n+9))==[bias,ts]
   old=next(l for l in s.splitlines() if l.startswith('V'+g+' '))
   s=s.replace(old,f'Vqual{t} qual{t} 0 PWL(0 0 36m 0 36.01m 1)')
   cond=f'(v({ts})<.38*v({bias}))+(v({ts})>.73*v({bias}))+(v({nt})<.38*v({aux}))+(v({nt})>.73*v({aux}))'
   extra+=f"""Bbias{t} {bias} 0 V=max(v({u}),min(v({aux}),max(0,v(BAT_{t})-.1)))
Bfault{t} 0 trip{t} I=.001*v(qual{t})*min(1,{cond})*max(0,1-v(trip{t}))
Chold{t} trip{t} 0 10n
Rhold{t} trip{t} 0 1T
Bgate{t} {g} 0 V=v(qual{t})*max(0,1-2*v(trip{t}))
"""
   if tag=='veto_weld':s=s.replace('v('+g+')','1')
  s=s.replace('.tran ',extra+'.tran ').replace('v(n_rb)\nquit','v(n_rb) v(veto_rb) v(triprb)\nquit')
  c,m=run('charge',k,s,z);d=stats(c,m,e,True);t=c['time']
  m['pre_mA']=c['i(vrb)'][bisect_left(t,.051)]*1e3;m['late_mA']=c['i(vrb)'][-1]*1e3
  m['post_52us_to_last_over_100uA']=[max([0]+[(t[i]-.052)*1e6 for i,v in enumerate(c['i(v'+h.lower()+')'])if abs(v)>.0001])for h in slots]
  m['after52_uC']=1e6*integral(t[bisect_left(t,.052):],[max(v,0)for v in c['i(vrb)'][bisect_left(t,.052):]])
  print(k,m['worst_mA'],m['pre_mA'],m['late_mA'],max(m['post_52us_to_last_over_100uA']),m['after52_uC'])
  r[k]=m;w+=d
 file='charge/fine' if fine else 'charge/veto'
 tab(file+'.csv',w);record(file+'.json',r)
if __name__=='__main__':verify();verify(True)
