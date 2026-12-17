"""Independent optimistic energy account. No brownout service credit. Iterate events, then exploit identical steady cycles."""
from base9 import *
def compute():
 ss=rows('ce9/services.csv');b=rows('ce9/margin.csv');u=rows('ce9/rails.csv')
 r=[]
 for s in ss:
  if s['scenario']!='mid'or s['route']!='F':continue
  key=s['phase'],s['id'];by=lambda e:(e['phase'],e['id'])==key and e['scenario']=='mid'and e['route']=='F'
  ev=[(float(e['dt_ms']),float(e['total_mW']))for e in u if by(e)]
  W=float(s['window_ms']);assert abs(sum(q[0]for q in ev)-W)<1e-6
  for m in filter(by,b):
   supply=float(m['source_bound_mW'])
   C=110 if m['pack']=='cold_aged'else 220;M=.0005*C*(3.6**2-3**2)
   N=max(2,math.ceil(max(2400,float(s['duration_s'])*1e3)/W))
   steps=[(supply-p)*dt/1000 for dt,p in ev]
   free=M;first=None;wasted=0
   for j in range(N):
    init=free;t0=W*j;loss=0
    for (dt,p),gain in zip(ev,steps):
     if free+gain < -1e-10 and first is None:first=t0+free*1000/(p-supply)
     loss+=max(0,-(free+gain));free=min(M,max(0,free+gain));t0+=dt
    wasted+=loss
    if abs(free-init)<1e-12:
     wasted+=(N-j-1)*loss;break
   r.append(dict(phase=key[0],id=key[1],pack=m['pack'],state=m['state'],Ceff_uF=C,window_ms=W,iterations=j+1,cycles=N,duration_s=N*W/1000,demand_mJ=N*W*float(s['mean_mW'])/1e3,missing_mJ=wasted,first_empty_ms=first if first!=None else 'NONE',last_cycle_mJ=free-init,final_available_mJ=free,verdict='FAIL' if first!=None or sum(steps)<0 else 'CONDITIONAL',scope='constant state, infinite SOC source, no rescue by USB or load shedding. Recover = restored steady input only; transitions see LF.'))
 tab('period.csv',r);print(len(r),max(v['iterations']for v in r))
if __name__=='__main__':compute()
