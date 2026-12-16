"""Two time scales. Branch probes precede Rcell. Explicitly separate attainable LF service from HF contact stress."""
from spice7 import *
slots='RB RR LB LR'.split()
def sig(t0,w):
 return 'pwl(0 0 '+' '.join(f'{t-w:.12g} {1-v} {t:.12g} {v}'for t,v in t0)+')'
def slow(g,h,corner='mid',boost=False):
 row=next(r for r in rows('ce7/budgets.csv') if r['phase']=='A0'and r['id']==g)
 part=[r for r in rows('ce7/curves.csv') if r['phase']=='A0'and r['id']==g];on,off=[float(p['total_mW'])/1000 for p in part]
 period=float(row['period_ms'])/1000;dt=float(row['peak_ms'])/1000
 e=.8448
 ocv,rs,lim,store,tC={
 'mid':([3.7]*4,[.4,.6]*2,.0075,.0047,25),
 'cold':([3.2]*4,[1.4,1.8]*2,.00675,.00376,-10),
 'mixed':([3.75,4.35,3.2,3.8],[.2,.9,1.1,.4],.00825,.00564,40),
 'monitor_lost':([4.2,4.35]*2,[.2,.3]*2,.0075,.0047,60)
 }[corner]
 a=f""".temp {tC}
C205 raw 0 {store} ic=0
D201 raw aon DM
.model DM D(IS=1e-7 N=1.1 RS=1)
C206 aon 0 22u ic=0
R201 aon 0 47k
Vok health 0 {'pwl(0 1 1.500 1 1.50001 0)'if corner=='monitor_lost' else '1'}
V1 ref 0 1
Suv ref uv raw 0 UV
.model UV SW(Ron=1 Roff=1e12 Vt=3.275 Vh=.275)
Ruv uv 0 1meg
Vtask w 0 pulse({off} {on} 1.2 2u 2u {dt-2e-6} {period})
Ben run 0 v=v(uv)*v(health)
Bbus raw 0 I=v(run)*v(w)/({e}*max(v(raw),2.9))
"""
 events=[[(.01,1)],[(.01,1),(1.51,0),(1.56,1),(1.61,0),(1.75,1),(1.76,0),(1.77,1),(1.78,0),(1.80,1)],[(.01,1)],[(.01,1),(1.41,0),(1.46,1),(1.61,0),(1.75,1),(1.76,0),(1.77,1),(1.781,0),(1.802,1)]]
 for j,k in enumerate(slots):
  a+=f"""V{k} oc{k} 0 {ocv[j]}
R{k} oc{k} z{k} {rs[j]}
Ve{k} e{k} 0 {sig(events[j],20e-6)}
B{k} z{k} raw I=v(e{k})*min({lim},max(0,(v(z{k})-v(raw)-.08)/6))
"""
 if boost:
  # total series drop 3 x (40mV + 3ohm*I), test extra local 22u and 3.3V 22u startup energy
  # EN logic-powered 100k retained; startup load approximation driven from positive edges
  a=a.replace('Vt=3.275 Vh=.275','Vt=2.85 Vh=.15').replace('-.08)/6','-.12)/9').replace('v(raw),2.9','v(raw),2.6')
  a+='''C401 raw 0 22u ic=0
R401 run 0 100k
Rdelay run delay 100k
Cdelay delay 0 30n ic=0
Bstart raw 0 I=max(0,v(run)-v(delay))*.05/max(v(raw),2.6)
'''
  store+=.000022
 label=('b2' if boost else '')+f'{g}{corner}{h}'
 t,v,va,run,wat,*i=solve(label,a,'v(raw) v(aon) v(run) v(w) '+' '.join('i(V'+k+')'for k in slots),2.4,h*1e-6,extra='uic',model='Power')
 p=sum([-a0*v0 for a0,v0 in zip(i,ocv)])
 def integ(z,mask):return np.trapezoid(z[mask],t[mask])
 r=[]
 for name,t1,t2 in [('all',0,2.4),('left',1.41,1.46),('right',1.51,1.56),('both',1.61,1.75),('restore',1.75,1.802),('last',2.2,2.4)]:
  mask=(t>=t1)&(t<=t2);vr=v[mask];ar=va[mask];dt1=np.ptp(t[mask])
  dE=.5*(store*(vr[-1]**2-vr[0]**2)+22e-6*(ar[-1]**2-ar[0]**2))
  ec=integ(p,mask);ed=integ(run*wat,mask)
  r.append(dict(case=label,id=g,corner=corner,step_us=h,window=name,t0_s=t1,t1_s=t2,first_on_s=t[run>.5][0]if any(run>.5)else 'NEVER',Vmin=min(vr),Vmax=max(vr),AONmin=min(ar),V_end=vr[-1],active_fraction=integ(run,mask)/dt1,request_mJ=integ(wat,mask)*1000,delivered_mJ=ed*1000,input_mJ=ec*1000,store_delta_mJ=dE*1000,loss_and_monitor_mJ=(ec-ed-dE)*1000,tail_mVpp=1000*np.ptp(v[t>=2.399]),**{k+'_abs_mA':max(abs(ii[mask]))*1e3 for k,ii in zip(slots,i)}))
 print(label,r[-1]['V_end'],r[-1]['active_fraction'],flush=True)
 return r
def campaign():
 ans=[]
 for g,k in [('G05','mid'),('G09','mid'),('W','mid'),('W','cold'),('W','mixed'),('W','monitor_lost')]:
  for h in [100,50]:
   ans.extend(slow(g,h,k));tab('power.csv',ans)
if __name__=='__main__':campaign()

