"""Separate revision of retention-only fixture. Explicit POR guard and sticky request failure."""
from keeper import *
def reinforced(n,config,rev=1):
 s,ev=deck(n,**config)
 for t in tags:
  s=s.replace(f'Dpass{t} p{t} keep dpass',f'Dpass{t} p{t} h{t} dpass\nDreserve{t} h{t} keep dpass')
 s=s.replace('Rrev pRB keep','Rrev pRB hRB')
 s=s.replace('Bextra keep', '''* Stored trip. A request below UV release latches; there is no automatic reset.
Cmemory memo 0 1n
Rret memo 0 1e10
Bset 0 memo I=max(0,1-v(memo))*1e-3*v(req)*(1-v(granted))
Ballow act 0 V=v(granted)*max(0,1-2*v(memo))*min(1,max(0,(time-1m)*1e5))
Bextra keep''').replace('*V(granted)*V(req)','*V(act)*V(req)').replace('v(lo)\nquit','v(lo) v(act) v(memo) v(req)\nquit')
 if rev==2:
  s=s.replace('Cmemory memo', '''Bvalid valid 0 V=max(0,min(1,(v(keep)-1.8)*1000))
Rdel valid pg 100k
Cdel pg 0 10n
Bclear pg 0 I=V(pg)*(1-v(valid))*.01
Cmemory memo''').replace('*(1-v(granted))','*max(0,1-2*v(granted))').replace('max(0,1-2*v(memo))*min(1,max(0,(time-1m)*1e5))','min(1,max(0,2-4*v(memo)))*min(1,max(0,(v(pg)-.5)*100))').replace('v(memo) v(req)','v(memo) v(req) v(pg)')
 return s,ev
def ramp():
 # Output filter must be added before a release. This trial is a charge accounting boundary, not a converter macro.
 k='ldoramp'
 s='''* U4/U5 uninstalled capacitor demand under an imposed linear ramp. No regulator stability claim.
Vsw sw 0 PWL(0 0 1m 3.318)
Rd sw a .05
Ctest a 0 22u
Vlow l 0 PWL(0 0 .6m 0 1m 1.8)
Rl l b .05
Cl b 0 1u
'''+control(k,500,2000,['i(vsw)','i(vlow)','v(a)','v(b)'])
 c,r=run('keeper',k,s,2000)
 r.update(buck_cap_peak_mA=-min(c['i(vsw)'])*1e3,ldo_cap_peak_mA=-min(c['i(vlow)'])*1e3,upper_dual_3p7_uJ_over_1ms=74,charge_energy_uJ=1e6*integral(c['time'],[-i*v-j*w for i,v,j,w in zip(c['i(vsw)'],c['v(a)'],c['i(vlow)'],c['v(b)'])]))
 return r
if __name__=='__main__':
 check();results={};rev=2 if '--por' in sys.argv else 1
 for name in ('one_left','overload','return','dropout','barrier_short'):
  k=('por_' if rev==2 else 'lock_')+name;s,ev=reinforced(k,trials[name],rev);c,z=run('keeper',k,s,230000);t=c['time']
  keys=['i(v'+h.lower()+')'for h in tags]
  for q in keys:c[q]=[-i for i in c[q]]
  z.update(summary(c,keys,ev))
  z.update(trial=trials[name],min_hold_V=min(x for x,y in zip(c['v(keep)'],t) if .09<=y<=.16),enable_ms=[a*1e3 for a,b,d in zip(t[1:],c['v(act)'][1:],c['v(act)']) if b>.5 and d<=.5],memory_end=c['v(memo)'][-1],grant_end=c['v(act)'][-1],kept_alive_after_90ms=min(x for x,y in zip(c['v(keep)'],t) if y>.09)>1.8)
  results[name]=z;print(name,z['min_hold_V'],z['enable_ms'],z['memory_end'],z['branches'][0]['min_mA'])
 if rev==2:
  assert all(len(z['enable_ms'])<=1 and z['strict_sampled'] for z in results.values())
  assert results['one_left']['grant_end']>.99 and results['overload']['grant_end']<.01
  record('por.json',dict(cases=results,design='Revision 2 replaces the leaky continuous trigger with a qualifying comparator, removes 0.179V false latch drift, and derives enable from 100k/10n low-pass after valid 1.8V crossing with rapid discharge. 693us ideal delay, tolerances, POR, memory and switch models unqualified. See lock.json for prior limits.'))
  sys.exit()
 record('lock.json',dict(test=results,output_charge_trial=ramp(),limits='Switch for bilateral disconnect, Schottky forward drop and memory all conditional. Single short of first diode does not remove another junction. Leakage nonzero. Start-up allowance 1ms from cold, below threshold controller needs 450us after real rail validity, not verified. Memory is a mathematical latch surrogate, not retained through power loss. Receiver must enforce OFF on POR, independent re-arm, sense failure and overcurrent. No controller supply budget guarantee.'))

