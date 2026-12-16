from sp8 import *
def run(k,factor,esr,h):
 # Characterize passive response. Averaged bounded source, fixed no-load ratio, no feedback correction.
 # Same commanded ramp at 2 ms. Effective load current sourced from G02, A0 TX. Model U5 current balance.
 profiles=[r for r in rows('ce8/events.csv') if r['phase']=='A0' and r['mode']=='phone_plus'and r['id']=='G02' and r['component']=='uplink']
 ev,=profiles;tx=float(ev['P33_mW'])/3300;cam=float(ev['P18_mW'])/1800
 ton=float(ev['dt_ms']);end=.004+ton*.001+.004
 a=f"""Vbus ext 0 pwl(0 0 2m 4.75)
Rusb ext vbus .2
Cin vbus 0 10u
Bave src 0 V=v(vbus)*3.318/4.75
Vs src input 0
Rwind input sw .12
Ltest sw v33 1u
Binput vbus 0 I=.003+max(i(Vs),0)*3.318/4.75/.86
Rlocal v33 near .045
Llocal near in5 4n
Bhead drv 0 V=max(0,min(1.8,v(in5)-.25))
Rs drv out .15
Bcopy in5 0 I=max(0,v(drv,out)/.15)
Vctrl load 0 pulse(0 1 4m 500n 500n {ton}m 100m)
Bcpu v33 0 I={tx}*v(load)
Bcam out 0 I={cam}*v(load)
"""
 nodes=['v33','in5','out'];levels=[3.318,3.318,1.8];mins=[3,2.2,1.71]
 for j,s in enumerate(rows('ce7/slots.csv')):
  i=float(s['hi_mA'])/1000;u=float(s['Vreg'])
  a+=f"""Ri{j} vbus in{j} .1
Bi{j} in{j} 0 I={i}*v(load)
Bc{j} cv{j} 0 V=max(0,min({u},v(in{j})-.2))
Ro{j} cv{j} co{j} .35
Bo{j} co{j} 0 I={i}*v(load)
"""
  nodes+=['in'+str(j),'co'+str(j)];levels +=[4.75,u];mins +=[3,.995*u]
 for j,n in enumerate(nodes):
  c=(22 if j==0 else 2.2)*factor
  a+=f'Resr{j} {n} c{j} {esr}\nCeff{j} c{j} 0 {c}u\n'
 # Force resolution around the two fast load edges and LDO knee via voltage breakpoints.
 tt=sorted({round(e+i*h*.05,6)for e in [4000,4000.5+1000*ton]for i in range(-20,601)})
 a+='Vgrid gr 0 pwl(0 0 '+' '.join(f'{t1}u {j%2}' for j,t1 in enumerate(tt))+')\nRgr gr 0 1meg\n'
 lab=f'cap{k}{h}'
 t,src,*vs=solve(lab,a,'i(Vbus) '+' '.join('v('+n+')'for n in nodes),end,1.0e-6*h,model='Power')
 idx=(t>.0039);ans=[]
 for j,r in enumerate(rows('ce8/caps11.csv')):
  v0=vs[j];y=v0[idx];c=(22 if j==0 else 2.2)*factor;mn=11 if not j else .7 if j<=2 else 1
  ans.append(dict(case=lab,id=r['id'],at=r['at'],load_mA=1000*(tx+cam if not j else cam if j<3 else float(rows('ce7/slots.csv')[(j-3)//2]['hi_mA'])/1000),Ceff_uF=c,minimum_uF=mn,ESR_mOhm=esr*1000,cap_margin_uF=c-mn,ESR_range='5..500'if j in (1,2)else'UNKNOWN',first95_ms=next((1000*x for x,y0 in zip(t,v0)if y0>=.95*levels[j]),'NONE'),start_min_at3ms_mV=1000*(v0[np.searchsorted(t,.003)]-mins[j]),min_after3p9_V=min(y),max_after3p9_V=max(y),pp_mV=np.ptp(y)*1000,threshold_V=mins[j],margin_mV=(min(y)-mins[j])*1000,tail_pp_mV=np.ptp(v0[t>end-.001])*1000,combined_USB_peak_mA=-1000*min(src),window_ms=ton,screen='FAIL' if c<mn or min(y)<mins[j]or -min(src)>.4 else 'CONDITIONAL',loop='UNKNOWN. Passive response only. 1.71 and 99.5% VSET internal screening. No simultaneous charge approval'))
 return ans
if __name__=='__main__':
 data=[]
 for k,eff,r in [('nom',1,.02),('edge',.5,.005),('bias',.8*.85*.90*.5,.25)]:
  a=run(k,eff,r,2);b=run(k,eff,r,1)
  for x,y in zip(a,b):
   for z in (x,y):z.update(pp_delta_mV=abs(x['pp_mV']-y['pp_mV']),peak_delta_mA=abs(x['combined_USB_peak_mA']-y['combined_USB_peak_mA']))
  print(k,[(x['id'],round(x['pp_mV'],2),round(x['margin_mV'],2)) for x in b[:5]],b[0]['combined_USB_peak_mA'],flush=True)
  data+=a+b
 tab('periph.csv',data)
