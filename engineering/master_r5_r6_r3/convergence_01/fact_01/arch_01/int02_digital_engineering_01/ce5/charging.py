"""Input cutoff alone leaves charged DC. Test second bilateral barrier at BAT. No charger selection."""
from sweep import *
def trial(name,dt):
 label=name
 if name=='gearlock':name='skipclose'
 reset=name in ('gear','trap')
 base='v_reset155' if reset else 'fine_primary'
 s=seed('charge/'+base)
 if name in ['trap','qualify','prelock','skipclose','anti','release','disarmed']:s=s.replace('method=gear reltol=2e-5','method=trap reltol=2e-7')
 if label=='gearlock':s=s.replace('method=trap','method=gear')
 if name=='guardhot':s=s.replace('10000.0+(0.1-10000.0)','10000.0+(500-10000.0)')
 if name=='auxloss':s=change(s,'Vaux','Vaux aux 0 PWL(0 1.8 52m 1.8 52.01m 0)')
 if name in ['skip','skipweld','noPre','normal','guardhot','fullcell','auxloss']:
  if name!='guardhot':s=change(s,'Verr','Verr err 0 0')
 if name=='normal':s=s.replace('method=gear reltol=2e-5','method=trap reltol=2e-7')
 for j,k in enumerate(slots,1):
  if reset:continue
  ref=lambda x:f'{x[0]}{j}{x[1:]}'
  a,b,r=ref('S04'),ref('S07'),ref('R14')
  assert val(ref('R07'))==val(ref('R08'))==560 and part(a)==f'P_{k} PAIR_{k} MATCH_{k}' and part(b)==f'PAIR_{k} BAT_{k} ALLOW_{k}'
  assert dev[ref('U03')]['pins'][3]==('BAT_'+k if j%2==0 else 'Z')
  if name=='fullcell':s=change(s,'V'+k,f'V{k} chem_{k} N_{k} '+('4.35' if j%2==0 else '4.20'))
  if name in ['skip','skipweld','noPre','prelock','skipclose']:
   s=change(s,'VPRE_'+k,f'VPRE_{k} PRE_{k} 0 0')
  if name in ['skip','skipweld','skipclose']:
   s=change(s,'VMATCH_'+k,f'VMATCH_{k} MATCH_{k} 0 PWL(0u 0 300u 0 300.05u 1)')
  # Gate 2 only latches fresh voltage coincidence after VETO proof. Does not require firmware.
  s=change(s,'B'+a,f'B{a} P_{k} PAIR_{k} I=v(P_{k},PAIR_{k})*1e-12*exp(29.5281411008*v(MATCH_{k}))')
  cmd='1' if name in ['skipweld','weldB'] else f'v(ALLOW_{k})'
  s+=f'''B{b} PAIR_{k} BAT_{k} I=v(PAIR_{k},BAT_{k})*1e-12*exp(29.5281411008*({cmd}))
Bproof{k} 0 arm{k} I=.001*min(1,max(0,2-1000*abs(v(P_{k},BAT_{k}))))*v(VETO_{k})*max(0,1-v(arm{k}))
Cproof{k} arm{k} 0 10n
Rproof{k} arm{k} 0 1T
Bcontrol{k} ALLOW_{k} 0 V=min(1,2*v(arm{k}))*v(VETO_{k})*min(1,max(0,(v(aux)-1.5)*10))
{r} ALLOW_{k} 0 {val(r)}
'''
  if name in ('qualify','prelock','skipclose','release','anti','disarmed'):
   # DC held off until terminal match and independent proof. U*04 monitors BAT,P and DC. No automatic retry after revocation.
   if name=='release':s=change(s,'Verr','Verr err 0 0') if j==1 else s
   if name=='anti':s=change(s,'Vaux','Vaux aux 0 PWL(0 1.8 52m 1.8 52.01m 0)') if j==1 else s
   if name=='disarmed':s=change(s,'Vqual'+k,f'Vqual{k} qual{k} 0 0')
   s=s.replace(f'*(v(OK_{k}))',f'*(v(OK_{k})*v(ALLOW_{k}))')
   assert f'*(v(OK_{k})*v(ALLOW_{k}))'in s
  if name=='disable':s=change(s,'Bgate'+k,f'Bgate{k} VETO_{k} 0 V=0')
  if name=='early':
   s=change(s,'VOK_'+k,f'VOK_{k} OK_{k} 0 1')
 tag=label+str(dt)
 stop=2500 if name=='skipweld'else 110000
 extra=' '.join(f'v(bat_{k.lower()})' for k in slots)+' v(dc_rb) v(p_rb) v(ts_rb)'+(''if reset else ' v(allow_rb) v(veto_rb)')
 c,m=measure(tag,s,stop,dt,extra,True)
 t=c['time'];m.update(seed=base,details={})
 for j,k in enumerate(slots,1):
  p='i(v'+k.lower()+')';w=c[p];y=c['v(bat_'+k.lower()+')'];ix=max(range(len(w)),key=lambda h:abs(w[h]))
  a=bisect_left(t,.052);b=bisect_left(t,.041)
  row=dict(peak_time_us=t[ix]*1e6,at_peak_mA=w[ix]*1000,maxBAT=max(y),slot_limit=[4.20,4.35][(j-1)%2])
  if stop>52000:
   row.update(pre_mA=1000*max(w[b:a]),latched_uC=1e6*integral(t[a:],list(map(lambda x:max(x,0),w[a:]))),tail_below_10uA_us=after(c,p,52000,1e-5),end_mA=w[-1]*1e3,at_51ms_mA=w[bisect_left(t,.051)]*1e3)
  m['details'][k]=row
 if stop>52000:m.update(cap52_uJ=1.1*at(c,'dc_rb',52000)**2,capend_uJ=1.1*c['v(dc_rb)'][-1]**2,peak_dc=max(c['v(dc_rb)']),veto_at_finish=None if reset else c['v(veto_rb)'][-1])
 print(tag,round(max(x['abs_peak_mA']for x in m['branches']),7),*[round(m['details']['RB'].get(k,0)or 0,6)for k in ['maxBAT','at_51ms_mA','latched_uC','tail_below_10uA_us']])
 return tag,m
def second():
 lineage();p=obj('ce5/charge/campaign.json')
 for name in ['qualify','skipclose','gearlock','anti','release','disarmed']:
  for dt in ([5000,2500]if name in ['qualify','gearlock']else[5000]):
   k,r=trial(name,dt);p[k]=r;record('charge/campaign.json',p)
if __name__=='__main__':
 batch({'gear':[5000,2500],'trap':[5000,2500],'skipweld':[100,50],'guard':[5000,2500],'skip':[5000,2500],'weldB':[5000,2500],'normal':[5000],'guardhot':[5000],'auxloss':[5000],'disable':[5000],'fullcell':[5000],'early':[5000]},'charge',trial)
 second()
