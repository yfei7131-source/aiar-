"""E1, E2. No hardware driver. Port injection and slow system experiments are distinct."""
from trace8 import *
def grid(times,h):
 tt=sorted({e*2+j for e in times for j in range(-60,301,h)})
 return 'Vmesh mesh 0 pwl(0 0 '+' '.join(f'{z/2}n {j%2}' for j,z in enumerate(tt))+')\nRm mesh 0 1meg\n'
def summarize(label,test,n,h,w,ev,cut):
 t=w[0];out0=[]
 tm=max([max(np.diff(t)[(t[:-1]<(e+105)*1e-9)&(t[1:]>(e-5)*1e-9)])*1e9 for e in ev],default=0)
 assert tm<h*.51 and t[-1]-cut>.001
 for s,i in zip(slots,w[-4:]):
  d=-i*1e3;j=np.argmax(abs(d));p=d[j]
  out0.append(dict(case=label,variant='E'+str(n),test=test,slot=s,h=h,observed_edge_ns=tm if ev else 'LF',max_mA=max(d),min_mA=min(d),abs_mA=abs(p),margin_mA=10-abs(p),at_us=t[j]*1e6,end_ms=t[-1]*1000,tail_ms=1000*(t[-1]-cut),last_ms_pp_mA=np.ptp(d[t>=t[-1]-.001]),final_mA=d[-1],status='FAIL' if abs(p)>=10 else 'MODEL_SAMPLE_ONLY'))
 return out0
def hf(n,k,h):
 # Forced contact differential from open (zero difference) to actual difference. Parasitic spans complete barrier.
 ev=set();a='';full=k!='reverse'
 for j,s in enumerate(slots):
  v=[4.2,4.35,4.2,4.35][j]if full else [3.2,3.0,3.3,3.4][j]
  r=[.4,.55,.8,1.5][j];matched=k=='prematch'
  z=5.25 if not full else (v-.003 if matched else .05)
  x='';cv=100 if k=='stray' and j==1 else 20
  slew=50 if k=='stray' else 100
  for u,t in enumerate([10000,10200,10700,10900,11400]if j in (1,3) else [10000]):
   t+=350 if j==3 else 0;ev.add(t);x+=f'{t}n {u%2} {t+slew}n {1-u%2} '
  a+=f"""V{s} p{s} 0 {v}
R{s} p{s} z{s} {r}
Ve{s} e{s} 0 pwl(0 0 {x}30u 1)
Bcontact{s} z{s} pad{s} V=(1-v(e{s}))*({v}-{z})
Va{s} bus{s} 0 {z}
Ra{s} pad{s} mid{s} {'.05'if k=='short' and j==1 else '607.6'}
Rb{s} mid{s} bus{s} {'607.6'if n==2 else '0.001'}
C{s} pad{s} bus{s} {cv}p
"""
 label=f'F{n}{k}{h}'
 w=solve(label,a+grid(ev,h),'v(padRR) '+' '.join('i(V'+s+')'for s in slots),.003,1e-6,model='Power')
 return summarize(label,k,n,h,w,ev,max(ev)*1e-9+1e-7)
def lf(n,k,h):
 # Voltages, contact rise/fall in ms. The two removables RR/LR are the only removable slots.
 a='.model OR8 D(Is=2n n=1.25 rs=.18)\n'
 # Independent normally open switches. Command lost at 90 ms. Simulate false-good listener separately.
 def event(start,end):
  return f'pwl(0 0 {start}m 0 {start+.02}m 1 {end}m 1 {end+.02}m 0)'
 a+=f"""Vusb usb 0 4.75
Vcmd cmd 0 {event(65,90)}
Vtwo veto 0 {event(66,91)}
Vbad bad 0 {event(65,155)}
Bpri usb x I=v(usb,x)*({'10'if k=='weld' else '10*v(bad)' if k in ('blind','common') else '10*v(cmd)'}+1n)
Bsec x rail I=v(x,rail)*(10*v({'bad'if k=='common'else 'veto'})+1n)
Cusb rail 0 10u
Rload rail 0 20
Caon aon 0 22u
Rmon aon 0 47k
"""
 for j,s in enumerate(slots):
  v=dict(cold=3.05,hot=4.35).get(k,[3.75,4.25,3.2,3.55][j])
  r=dict(cold=2,hot=.12).get(k,[.4,.55,.8,1.5][j])
  off= k=='open'and j==1
  p='0' if off else 'pwl(0 0 1m 0 1.02m 1'
  if not off:
   if j==1:p+=' 45m 1 45.02m 0 70m 0 70.02m 1 80m 1 80.02m 0 100m 0 100.02m 1'
   if j==3:p+=' 30m 1 30.02m 0 60m 0 60.02m 1 65m 1 65.02m 0 105m 0 105.02m 1'
   p+=')'
  rg=n*(632.4 if k=='cold' else 607.6)
  # OUT capacitor behind limiter. Charge source emulates CV clamp, not CC/TS state machine.
  a+=f"""V{s} p{s} 0 {v}
R{s} p{s} pre{s} {r}
Rg{s} pre{s} pad{s} {rg}
Vplug{s} sw{s} 0 {p}
Bs{s} pad{s} c{s} I=v(pad{s},c{s})*(2*v(sw{s})+1n)
Co{s} c{s} 0 2.2u
D{s} c{s} aon OR8
"""
  if k=='charge':
   a+=f"""Vcv{s} cv{s} 0 4.221
Bc{s} cv{s} c{s} I=v(cmd)*min(.020,max(0,v(cv{s},c{s})/3))
"""
 label=f'L{n}{k}{h}'
 w=solve(label,a,'v(aon) v(rail) v(cRR) '+' '.join('i(V'+s+')'for s in slots),.210,h*10e-6,model='Power')
 t,mon,bus=w[:3];idx=lambda ms:np.searchsorted(t,ms/1000)
 events=['four','left_out','both_out','left_out2','both_out2','right_out','recover']
 # State transitions e.g. t=78 RR fitted, LR out. Also right_out at 62.
 times=[29,44,59,78,99,62,209]
 d=dict(case=label,T_C={'cold':-10,'hot':60}.get(k,25),**{u+'_V':mon[idx(ms)]for u,ms in zip(events,times)},first_2V_ms=next((z*1e3 for z,m in zip(t,mon)if m>=2),'NEVER'),monitor_final_V=mon[-1],monitor_pp_last_1ms=np.ptp(mon[t>.209]),usb_on_V=bus[idx(75)],usb_after_veto_V=bus[idx(95)],listener_max_after_92ms_V=max(bus[t>.092]),qualified='NO',shutdown='FAIL' if max(bus[t>.092])>.16 else 'BELOW_FIXTURE')
 return summarize(label,k,n,h,w,[],.15502),d
def main():
 a=[];b=[]
 for n in [1,2]:
  for method,ks in [(hf,['empty','short','reverse','prematch','stray']),(lf,['spread','hot','cold','open','charge','blind','weld','common'])]:
   for k in ks:
    for h in (2,1):
     label=('F'if method==hf else'L')+str(n)+k+str(h)
     if (B/'lab'/(label+'.xz')).exists():
      raise ValueError('Reusing a run requires a new empty replay folder')
     if method==hf:p=method(n,k,h)
     else:p,d=method(n,k,h);b.append(d)
     if h==2:q=p
     else:
      for r,y in zip(p,q):
       for x in (r,y):
        delta=abs(r['abs_mA']-y['abs_mA'])
        x.update(halfstep_delta_mA=delta,spread_pct=100*delta/max(r['abs_mA'],1e-9),convergence='HOLD'if delta>.01 or x['last_ms_pp_mA']>.001 or delta>=abs(x['margin_mA'])else 'SCREEN_ONLY')
      a+=q+p
    print(n,k,round(max(x['abs_mA']for x in p),7),flush=True)
 tab('tb6.csv',a);tab('state.csv',b)
if __name__=='__main__':main()
