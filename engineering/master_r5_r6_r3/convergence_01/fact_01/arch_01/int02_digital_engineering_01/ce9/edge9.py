"""F1/F2: current sensing on both sides of the cell. Analysis-only, no vendor macromodel."""
from sp9 import *
def mesh(ev,h):
 ticks=sorted({e*2+x for e in ev for x in range(-24,215,h)})
 return 'Vsample mesh 0 pwl(0 0 '+' '.join(f'{j/2}n {k%2}'for k,j in enumerate(ticks))+')\nRms mesh 0 1meg\n'
def energy(k,n,h):
 ev=set();a='';label=f'F{n}_{k}{h}'
 for j,s in enumerate(slots):
  # Battery negative tied only through two-terminal return barrier(s), supply has no hidden ground.
  v=[4.20,4.35,4.20,4.35][j]if k!='reverse'else 3.05;z=5.25 if k=='reverse'else v-.003 if k=='match'else .05
  path=[10000,10200,10700,10900,11400]if j in [1,3]else[10000];times=[t+(350 if j==3 else 0) for t in path];ev.update(times)
  e=' '.join(f'{x}n {m%2} {x+50}n {1-m%2}'for m,x in enumerate(times))
  a+=f"""V{s} src{s} neg{s} {v}
Ri{s} src{s} p{s} {[.4,.55,.8,1.5][j]}
Ve{s} e{s} 0 pwl(0 0 {e} 30u 1)
Vsn{s} p{s} pos{s} 0
Bload{s} out{s} 0 V={v}-v(e{s})*({v}-{z})
"""
  for idx,(m,b)in enumerate([(f'pos{s}',f'out{s}'),('0',f'mid{s}'if n==2 else f'neg{s}')]+([(f'mid{s}',f'neg{s}')]if n==2 else [])):
   c=100 if j==1 and idx==0 else 20
   if k=='bothcaps'and j==1:c=100
   weld=j==1 and k==['positive','return','second'][idx]
   # Analysis port: saturated bidirectional transfer with 4 ohm slope and 40 Mohm leakage.
   a+=f'Rg{idx}{s} {m} {b} '+('.05'if weld else '40meg')+'\n'
   if not weld:a+=f'Bg{idx}{s} {m} {b} I=.00714*tanh(v({m},{b})/.02856)\n'
   a+=f'Cg{idx}{s} {m} {b} {c}p\n'
  if k=='common' and j==1:a+=f'Ccm{s} 0 neg{s} 240p\n'
 vectors='v(outRR) v(negRR) '+' '.join('i(V'+s+')' for s in slots)
 if (B/f'lab/{label}.xz').exists():
  src=(B/f'iso/lab/{label}.cir').read_text(encoding='utf8');assert a+mesh(ev,h) in src
  w=archived(label)
 else:w=solve(label,a+mesh(ev,h),vectors,.003,2e-6,model='POWER')
 t=w[0]
 assert t[-1]>=.003-1e-12
 dt=max(max(np.diff(t)[(t[1:]>(j-5)*1e-9)&(t[:-1]<(j+80)*1e-9)]) for j in ev)*1e9
 assert dt<=.51*h,dt
 ans=[]
 for s,p in zip(slots,-1000*w[-4:].copy()):
  idx=np.argmax(abs(p));peak=abs(p[idx])
  ans.append(dict(label=label,design='F'+str(n),case=k,step_ns=.5*h,observed_ns=dt,slot=s,min_mA=min(p),max_mA=max(p),peak_mA=peak,time_us=t[idx]*1e6,end_ms=t[-1]*1e3,tail_ms=1e3*(t[-1]-(max(ev)+50)*1e-9),last_ms_pp_mA=np.ptp(p[t>.002]),margin_mA=10-peak,status='FAIL'if peak>=10 else 'SAMPLE_ONLY'))
 return ans
def tests():
 answers=[]
 for n in (1,2):
  for k in (['stray','return','positive','reverse'] if n==1 else ['stray','return','positive','second','reverse','match','bothcaps','common']):
   x,y=[energy(k,n,h)for h in (2,1)]
   for p,q in zip(x,y):
    de=abs(p['peak_mA']-q['peak_mA'])
    for j in (p,q):
     j.update(step_difference_mA=de,convergence='REVIEW'if de>=.01 or de>=abs(j['margin_mA'])or j['last_ms_pp_mA']>.001 else 'NUMERIC_ONLY')
   answers+=x+y
   print(n,k,max(r['peak_mA']for r in y),max(r['step_difference_mA']for r in y),flush=True)
 tab('HF.csv',answers)
if __name__=='__main__':tests()
