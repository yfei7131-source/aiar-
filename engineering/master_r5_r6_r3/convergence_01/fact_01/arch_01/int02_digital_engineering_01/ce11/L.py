"""Low-frequency envelope with F4 losses and A load steps; separate from HF fault peaks."""
from B import *
from A import cycle
def pwl(events):
 return 'pwl('+' '.join(f'{x:.10g}m {v:.11g}' for x,v in events)+')'
def lf(case,g,h):
 d={'cold':('cold_aged',.74,110,14.54),'unequal':('unequal',.82,220,11.30),'full':('full_event_only',.9,220,9.14)}
 corner,eta,cap,dcr=d.get(case,('mid',.85,220,11.30))
 b=[r for r in rows('ce7/battery.csv') if r['corner']==corner and r['state']=='four'];assert [e['slot'] for e in b]==slots
 sel='tx_overlap' if case=='overlap' else 'stagger'
 prof,timeline=cycle('A0',g,'F_SCHED',sel)
 T=prof['T_ms']; start=65.;count=max(3,math.ceil(220/T)+2);stop=start+count*T
 events=[(0,0)];body='';usb=case in ('usb_loss','monitor_loss')
 for e in b:
  s=e['slot'];en=[(0,0),(1,1)]
  if (s=='RR' and case in ['right','both','sync']) or (s=='LR' and case in ['left','both','sync']):
   dt=105 if s=='LR' and case=='both' else 90
   en+=[(dt,1),(dt+.01,0),(140,0),(140.01,1),(140.02,0),(140.04,1)]
  if case=='open' and s=='RR':en=[(0,0)]
  body+=f"""V{s} a{s} 0 {e['OCV_V']}
R{s} a{s} b{s} {float(e['DCIR_ohm'])+dcr}
Vdet{s} d{s} 0 {pwl(en)}
Bi{s} b{s} 0 I=0.00646*v(d{s})*min(1,max(0,(3.61-v(bus))*100))
Bharv{s} 0 bus I={eta}*max(0,v(b{s})-0.12)*(-i(V{s}))/max(1,v(bus))
"""
 for k in range(count):
  for e in timeline:
   x=start+T*k+e['start_ms'];p=.001*max(0.,e['total_mW']-2.)
   if abs(p-events[-1][-1])>1e-12:events.extend([(x,events[-1][-1]),(x+.0001,p)])
 # 2 x 22uF startup supplied explicitly from store, precharge over 5 ms, finite isolation response.
 body+=f"""Cstore bus 0 {cap}u ic=0
Vusb usb 0 {pwl([(0,0),(2,0),(3,5),(90,5),(90.02,0)]) if usb else 0}
Binput 0 bus I=0.10*min(1,max(0,(3.6-v(bus))*20))*min(1,max(0,v(usb)-4))
Vok ok 0 {'pwl(0 1 90m 1 90.01m 0)' if case=='monitor_loss' else '1'}
Vreq req 0 {pwl(events)}
Vboot boot 0 pwl(0 0 60m 0 60.001m 1 64.999m 1 65m 0)
Bfrac f 0 V=min(1,max(0,(v(bus)-2.95)*20))*v(ok)
Bdem bus 0 I=(.002*min(1,max(0,v(bus)))+(v(req)+0.087516*v(boot))*v(f))/max(0.5,v(bus))
"""
 key=f'L_{g}_{case}_{h}us'
 a=simulate(key,body,'v(bus) v(req) v(f) v(usb) '+' '.join('i(V'+s+')' for s in slots),stop/1000,h*1e-6,True)
 t,v,p,f=a[:4];t=t*1000;active=t>=start+.0002;ix=np.where(active&(f<.999))[0]
 u=np.trapezoid(p*(1-f),t)
 # compare settled state at equal phases, including every load boundary and uniform grid
 q=stop-T+np.array(sorted(set(np.linspace(0,T,401))|{e['start_ms'] for e in timeline}));dv=max(abs(np.interp(q,t,v)-np.interp(q-T,t,v)))
 out=[]
 for s,current in zip(slots,-1000*a[-4:]):
  out.append(dict(case=case,g=g,slot=s,key=key,step_us=h,source=corner,cap_uF=cap,R_extra_ohm=dcr,cycles=count,stop_ms=stop,last_transition_tail_ms=stop-events[-1][0],last_cycle_shift_V=dv,precharge_V=np.interp(60,t,v),min_V=min(v[active]),first_loss_ms=t[ix[0]] if len(ix) else 'NONE',unserved_mJ=u,peak_abs_mA=max(abs(current)),diff_peak_mA=0,diff_min_V=0,diff_unserved_mJ=0,verdict='FAIL' if len(ix) else 'CONDITIONAL'))
 return out
if __name__=='__main__':
 data=[]
 for g,cases,dt in [('G08','nom left right both sync open full cold unequal usb_loss monitor_loss',20),('G11','nom',10),('G02','nom overlap',100)]:
  for c in cases.split():
   a=lf(c,g,dt);b=lf(c,g,dt//2)
   for x,y in zip(a,b):
    for z in [x,y]:
     for k,p in [('peak_mA','peak_abs_mA'),('min_V','min_V'),('unserved_mJ','unserved_mJ')]:z['diff_'+k]=abs(x[p]-y[p])
     if z['verdict']!='FAIL' and (z['last_transition_tail_ms']<1 or z['last_cycle_shift_V']>.001 or z['diff_min_V']>.001 or z['diff_peak_mA']>.01):z['verdict']='UNRESOLVED'
   print(g,c,b[0]['min_V'],b[0]['unserved_mJ'],b[0]['last_cycle_shift_V'],b[0]['last_transition_tail_ms'])
   data+=a+b;tab(W/'lf_partial.csv',data)
 tab(J/'B_lf.csv',data)
