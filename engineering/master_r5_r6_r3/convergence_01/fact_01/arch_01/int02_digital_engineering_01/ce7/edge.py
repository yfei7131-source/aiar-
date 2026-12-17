"""Independent high-bandwidth tests with explicit event sampling grids. Isolate single faults."""
from bank import *
def mesh(edges,h):
 # Force breakpoints (verify actual dt in samples, not relying on PWL compression)
 xx=range(min(edges)-250,max(edges)+300)
 t=[j*2+k for j in xx for k in range(0,2,h)]
 return 'Vgrid grid 0 pwl(0 0 '+' '.join(f'{x/2}n {i%2}' for i,x in enumerate(t))+')\nRgrid grid 0 1meg\n'
def run(k,h):
 # input differential slew from disconnected equipotential to stated OCV, fixed low reservoir or high backfeed fixture
 z=4.35 if k=='backfeed'else .05
 a=f'Vbus raw 0 {z}\n';ev=set()
 for j,s in enumerate(slots):
  E=[4.20,4.35,4.20,4.35][j] if k!='backfeed'else 3.2
  r=[.4,.55,.8,1.5][j]
  delay=0 if j<3 else 350
  edge=[10000,10200,10700,10900,11400] if j in [1,3]else [10000]
  if k=='stuck_open'and j==1:edge=[]
  x='';slew=100
  for p,f0 in enumerate(edge):
   f=f0+delay;ev.add(f);x+=f'{f}n {p%2} {f+slew}n {1-p%2} '
  cv=100 if k=='stray'and j==1 else 20
  lim=.0085 if k=='primary_short'and j==1 else .0075
  a+=f"""V{s} plus{s} 0 {E}
R{s} plus{s} src{s} {r}
Ve{s} e{s} 0 pwl(0 0 {x}30u {len(edge)%2})
Bopen{s} src{s} pad{s} V=(1-v(e{s}))*({E}-v(raw))
Bguard{s} pad{s} raw I=min({lim},max(0,(v(pad{s})-v(raw)-.08)/6))
C{s} pad{s} raw {cv}p
"""
 label='grid'+k+str(h)
 t,v,*i=solve(label,a+mesh(ev,h),'v(raw) '+' '.join('i(V'+s+')'for s in slots),.003,200e-9,model='Power')
 return metric(k,h,t,i,ev,label)
def charge(h):
 ev=[10000,10350]
 a=''
 for j,s in enumerate(slots):
  t0=ev[j%2];v=3.8;rc=[.35,.55,.9,1.2][j]
  # RB matched within 3mV, RR skip, LB NTC trips after reset, LR welded cut
  b=[3.797,0,3.797,3.797][j]
  cmd=['0','0','pulse(0 1 400u 1u 1u 500u 5m)','pulse(0 1 400u 1u 1u 2m 5m)'][j]
  a+=f"""V{s} plus{s} 0 {v}
R{s} plus{s} src{s} {rc}
Ve{s} e{s} 0 pwl(0 0 {t0}n 0 {t0+100}n 1)
Bsw{s} src{s} out{s} I=v(src{s},out{s})*(v(e{s})*4+1e-10)
C{s} out{s} 0 2.2u ic={b}
Vcmd{s} cmd{s} 0 {cmd}
Bcc{s} 0 out{s} I=v(cmd{s})*.010
"""
 label='chg'+str(h)
 t,v,*i=solve(label,a+mesh(ev,h),'v(outRR) '+' '.join('i(V'+s+')'for s in slots),.004,200e-9,extra='uic',model='Power')
 return metric('charge',h,t,i,ev,label)
def metric(k,h,t,i,ev,label):
 ps=[]
 for e in ev:
  jj=(t[:-1]<(e+120)*1e-9)&(t[1:]>(e-10)*1e-9)
  ps.append(max(np.diff(t)[jj])*1e9)
 assert max(ps)<=h*.51,(label,ps)
 rows0=[]
 for s,y in zip(slots,i):
  p=-1000*y;j=np.argmax(abs(p));q=t>=t[-1]-.001
  rows0.append(dict(test=k,case=label,slot=s,step_ns=h/2,observed_max_ns=max(ps),discharge_max_mA=max(p),charge_max_mA=max(-p),abs_mA=abs(p[j]),peak_us=t[j]*1e6,last_ms_pp_mA=np.ptp(p[q]),last_mA=p[-1],strict_sample='FAIL_SETPOINT_EQUAL' if k=='charge'and s in ('LB','LR') else 'FAIL'if abs(p[j])>=10 else 'BELOW_MODEL_ONLY',tail_s=t[-1]))
 return rows0
if __name__=='__main__':
 z=[]
 for test in ['base','stray','primary_short','stuck_open','backfeed','charge']:
  for h in [2,1]:
   a=charge(h) if test=='charge'else run(test,h);z.extend(a);print(test,[round(r['abs_mA'],7)for r in a],flush=True)
   tab('hf.csv',z)

