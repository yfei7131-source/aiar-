"""Available power upper envelope only. All 4 independent isolated harvesters, no impedance averaging."""
from sp9 import *
def pwl(v):
 return 'pwl('+' '.join(f'{t:.9g}m {x:.10g}'for t,x in v)+')'
def trial(kind,g='G01',h=20):
 key=f'L{kind}_{g}_{h}'
 corner={'cold':'cold_aged','hot':'unequal','full':'full_event_only'}.get(kind,'mid')
 eta=dict(cold=.74,hot=.82,full=.9).get(kind,.85)
 cap=110 if kind=='cold'else 220
 b=[e for e in rows('ce7/battery.csv')if e['state']=='four'and e['corner']==corner]
 assert [e['slot']for e in b]==slots
 z='';ve=[]
 for i,e in enumerate(b):
  s=e['slot'];en=[(0,0),(1,1)]
  if s=='RR'and kind=='open':en=[(0,0)]
  if (s=='LR'and kind in ['left','both','sync'])or (s=='RR'and kind in ['right','both','sync']):
   t=105 if s=='LR'and kind=='both'else 90
   en+=[(t,1),(t+.01,0),(140,0),(140.01,1),(140.02,0),(140.04,1)]
  z+=f"""V{s} a{s} 0 {e['OCV_V']}
R{s} a{s} b{s} {e['DCIR_ohm']}
Vdet{s} d{s} 0 {pwl(en)}
Bi{s} b{s} 0 I=.00646*v(d{s})*min(1,max(0,(3.61-v(bus))*100))
Bharv{s} 0 bus I={eta}*max(0,v(b{s})-.12)*(-i(V{s}))/max(1,v(bus))
"""
  ve.append('i(V'+s+')')
 usb=kind in ('unplug','weld','veto','dual')
 # demand for 2 x 22uF, even on LP only. Charge once with a 5-ms ramp before service.
 boot=5 if kind=='early'else 55
 t0=boot+5
 p=[(0,0)];arr=[e for e in rows('ce9/rails.csv') if (e['phase'],e['id'],e['route'],e['scenario'])==('A0',g,'F','mid')]
 assert abs(sum(float(e['dt_ms']) for e in arr)-10)<1e-6
 for t in range(t0,220,10):
  for e in arr:
   a=t+float(e['t0_ms']);v=float(e['total_mW'])-2
   p.extend([(a,p[-1][1]),(a+.0005,v*.001)])
 # USB input only after external qualification. 5->3.6 effective 100mA, reverse blocked.
 # A fault in first permit channel at 30ms. Second veto should block charging. Dual shared failure is unsafe.
 m=int(kind in ('veto','weld','dual'));k=int(kind=='dual')
 z+=f"""Cstore bus 0 {cap}u ic=0
Vusb usb 0 {pwl([(0,0),(2,0),(3,5),(90,5),(90.02,0)]) if usb else 0}
Binput 0 bus I=.10*min(1,max(0,(3.6-v(bus))*20))*min(1,max(0,v(usb)-4))
Vfault fault 0 pwl(0 0 30m 0 30.01m 1)
Bcharge ch 0 V=.00646*min(1,max(0,v(usb)-4))*v(fault)*{m}*{k}
Bwet wet 0 V=v(fault)*{int(kind in ['weld','veto','dual'])}
Bok ok 0 V=1-v(wet)*{int(kind=='veto')}
Vreq req 0 {pwl(p)}
Varm arm 0 pwl(0 0 {boot}m 0 {t0}m 1)
Vena ena 0 pwl(0 0 {boot}m 0 {boot+.001}m 1 {t0}m 1 {t0+.001}m 0)
Bfrac f 0 V=min(1,max(0,(v(bus)-2.95)*20))*v(ok)
Bout3 out3 0 V=3*v(arm)*v(f)
Bout33 out33 0 V=3.3*v(arm)*v(f)
C3 out3 0 22u
C33 out33 0 22u
Bdem bus 0 I=(.002*min(1,max(0,v(bus)))+(v(req)+.087516*v(arm)*v(ena))*v(f))/max(.5,v(bus))
"""
 if kind=='early':
  key+='lag'
  z=z.replace("Bfrac f 0","Bfrac fcmd 0")+"Rlag fcmd f 1k\nClag f 0 1n\n"
 if (B/f'lab/{key}.xz').exists():
  assert z in (B/f'iso/lab/{key}.cir').read_text();w=archived(key)
 else:w=solve(key,z,'v(bus) v(req) v(f) v(usb) v(ch) v(out3) v(out33) '+' '.join(ve),.21,h*1e-6,extra='uic',model='POWER')
 t,v,req,f,us,ch,r3,r33=w[:8];I=-w[8:]*1e3
 q=t>=t0*.001+1e-6;a=t>.190+1e-9
 idx=np.flatnonzero(q&(f<.999));du=np.trapezoid(req*(1-f),t)*1000
 diff=lambda t:cap*.0005*(np.interp(t,w[0],v)**2-np.interp(t-.01,w[0],v)**2)
 assert t[-1]>=.209999 and min(v)>-1e-7
 ans=dict(key=key,kind=kind,g=g,corner=corner,T_C=b[0]['T_C'],cap_uF=cap,step_us=h,eta=eta,ramp_mJ=.5*22*.001*(9+3.3**2),start_ms=boot,reserve_at_start_V=np.interp(boot*.001,t,v),first_brownout_ms=t[idx[0]]*1000 if len(idx) else'none',min_active_V=min(v[q]),final_V=v[-1],min3V=min(r3[q]),min33V=min(r33[q]),unserved_mJ=du,USB_final=us[-1],false_charge_mA=max(ch)*1000,unsafe_business=bool(kind in ('dual','weld') and max(f[q])>.001),penultimate_mJ=diff(.2),last_cycle_mJ=diff(.21),tail_min_V=min(v[a]),tail_max_V=max(v[a]),last_s=t[-1],tail_after_last_detach_ms=69.96,peak_mA_by_slot=np.max(abs(I),axis=1).tolist(),status='REJECT' if len(idx) or kind in ('weld','dual') else 'ENERGY_ENVELOPE_ONLY')
 print(key,*[round(float(ans[x]),5)for x in ['min_active_V','unserved_mJ','last_cycle_mJ']],flush=True)
 return ans
def run():
 a=[]
 for g in ['G01','G11']:
  for k in (['nom','unplug','left','right','both','sync','open','cold','hot','full','early','veto','weld','dual'] if g=='G01'else ['nom','unplug']):
   x=trial(k,g);a.append(x)
   if k in ['nom','unplug','both','cold','early']:
    y=trial(k,g,10);a.append(y)
    for t in [x,y]:
     t.update(step_shift_minV=abs(x['min_active_V']-y['min_active_V']),step_shift_unserved_mJ=abs(x['unserved_mJ']-y['unserved_mJ']))
   else:x.update(step_shift_minV='NA',step_shift_unserved_mJ='NA')
 tab('LF.csv',a)
if __name__=='__main__':run()
