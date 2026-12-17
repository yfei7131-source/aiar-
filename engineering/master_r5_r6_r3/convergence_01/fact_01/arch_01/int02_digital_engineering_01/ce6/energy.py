"""Compute KVL bounds and re-integrate primary current channels directly."""
from basis import *
import numpy as np
import tarfile
from guards import strict,unique
from itertools import product
def raw(path,proof):
 buf=lzma.decompress(path.read_bytes());h,b=buf.split(b'Binary:\n',1)
 lines=h.splitlines()
 n,m=[int(next(z.split(b':')[1] for z in lines if z.startswith(s))) for s in (b'No. Variables:',b'No. Points:')]
 assert n*m*8==len(b)
 names=[s.split()[1].decode('ascii') for s in lines if len(s.split())>2 and s.split()[0].isdigit()]
 assert len(set(names))==n and names[0]=='time'
 w=np.frombuffer(b,dtype='u1').reshape(n*8,m).T.copy()
 if proof is not None:assert info(h+b'Binary:\n'+w.tobytes())==proof
 a=w.view('<f8');assert np.isfinite(a).all() and np.diff(a[:,0]).min()>0 and a[0,0]==0
 return {k:a[:,i]for i,k in enumerate(names)}

def deck_test(s,cc):
 t={r.split()[0]:r.split()[1:]for r in s.splitlines()[1:] if r.strip()}
 for j,k in enumerate(['RB','RR','LB','LR'],1):
  o='chem_'+k if cc else 'oc'+k
  assert t['V'+k][:2]==[o,'N_'+k if cc else '0']
  assert t['Rcell'+k][0:2]==[o,('P_' if cc else 'B_')+k]
  if cc:
   assert t['Bcc'+k][0:2]==['DC_'+k,'BAT_'+k] and float(t[f'C{j}03'][2])==1e-6
   assert float(t[f'R{j}07'][2])==554.4 and float(t[f'R{j}08'][2])==554.4
   if f'BS{j}07' in t:
    assert t[f'BS{j}07'][:2]==['PAIR_'+k,'BAT_'+k] and t[f'BS{j}04'][:2]==['P_'+k,'PAIR_'+k]
  else:
   assert t[f'C{j}06'][:2]==['B_'+k,'LAND_'+k] and float(t[f'C{j}01'][2])==8e-11
   assert t[f'R{j}01'][:2]==['B_'+k,'MID_'+k] and t[f'R{j}02'][:2]==['MID_'+k,'LAND_'+k]
   assert 494<=float(t[f'R{j}02'][2])<=504
   if 'Rinsert'+str(j)in t:
    assert t['Rinsert'+str(j)][:2]==['LAND_'+k,'DROP_'+k] and t[f'BS{j}01'][0]=='DROP_'+k
   else:assert t[f'BS{j}01'][0]=='LAND_'+k
 return float(t['.tran'][1][:-1])*1e-6
def window(a,end):
 assert abs(float(a['time'][-1])-end)<1e-10
def quantify():
 old={k:(g,q) for g in ['power','charge'] for k,q in obj('ce5/'+g+'/campaign.json').items()}
 new={k:obj('ce6/lab/'+k+'.json')for k in obj('ce6/lab/index.json')}
 result={};pairs=[];storage={};notes=[]
 def observe(k,m,base):
  path=base/m['raw'];sim=(base/m['deck']).read_text();assert sha(sim.encode())==m['deck_sha256']
  cc=m['signs']=='into';stop=deck_test(sim,cc)
  a=raw(path,m['uncompressed']);t=a['time'];window(a,stop)
  w=np.stack([a[f'i(v{x.lower()})']for x in slots])*(1000 if cc else -1000)
  hi=abs(w).max(axis=1);sel=w[np.arange(4),abs(w).argmax(axis=1)]
  assert max(abs(hi-[r['abs_peak_mA']for r in m['branches']]))<1e-7
  r=dict(artifact=rel(path),samples=len(t),signed_peak_mA=sel.tolist(),worst_mA=float(max(hi)),positive_mA=w.max(axis=1).tolist(),negative_mA=w.min(axis=1).tolist(),end_s=float(t[-1]),last_1ms_range_mA=np.ptp(w[:,t>=t[-1]-.001],axis=1).tolist(),mean_is_not_gate=True,relative_to_cell=m['signs'],sampled_below=bool(max(hi)<10))
  if cc and stop>.1:
   j=np.searchsorted(t,.052)
   r.update(positive_uC_after52=np.trapezoid(w[:,j:].clip(0),t[j:],axis=1).tolist(),on40to64_mA=float(abs(w[:,(t>=.04)&(t<.064)]).max()),reEnable70_mA=float(abs(w[:,t>=.07]).max()),DC52_V=float(a['v(dc_rb)'][j]),DCend_V=float(a['v(dc_rb)'][-1]))
   r['positive_uC_after52']=[v*1e3 for v in r['positive_uC_after52']]
  if not cc and stop>1:
   x,y=a['v(raw)'],a['v(v18)']
   r.update(post560_minV=[float(v[t>=.56].min())for v in (x,y)],maxRAW_V=float(x.max()),lastV=[float(x[-1]),float(y[-1])],maxProbe=float(a['v(probe)'].max()))
   if k.startswith('running'):
    mask=t>=.651;r.update(hold_min_V=float(min(x[mask])),ready_min=float(min(a['v(ready)'][mask])),trip_max=float(max(a['v(trip)'][mask])),pre_request_max_RAW=float(x[t<.559].max()),post_sag_pulses=int(np.sum(np.diff((a['v(probe)'][mask]>1).astype(int))==1)))
   if k.startswith('running')or k in ('sag50000','cold50000','brief40000','serviceT40000','defer40000'):
    assert 'C1 RAW 0 1.645e-05' in sim and 'C5 V18 0 5e-07'in sim
    times=np.r_[1.26,t[(t>1.26)&(t<1.31)],1.31]
    def du(row,c):
     l,h=np.interp([1.26,1.31],t,row)
     return float(c*.5*(h*h-l*l))
    e=[3.2 if k.startswith('running') or k in ('sag50000','cold50000') else 3.30,4.35,3.2 if k.startswith('running') or k in ('sag50000','cold50000')else 3.30,4.35]
    it=np.stack([np.interp(times,t,z)for z in w]);rx=np.interp(times,t,x);v18=np.interp(times,t,y);probe=np.interp(times,t,a['v(probe)'])
    src=float(1e3*np.trapezoid(np.dot(e,it),times))
    u=du(x,34);v1=du(y,.7);vp=du(a['v(probe)'],.10)
    idle=float(1e6*np.trapezoid(rx*50e-6+v18*(78e-6+v18*(1/465000+1/500000+2/34900)),times))
    pulse=float(1e6*np.trapezoid(probe**2*(1/10000+1/8200),times))
    storage[k]=dict(period_s=[1.26,1.31],cell_input_uJ=src,raw_34uF_delta_uJ=u,V18_700n_delta_uJ=v1,probe_delta_uJ=vp,known_bias_plus_sensors_uJ=idle,test_load_uJ=pulse,remaining_incl_path_loss_and_control_uJ=src-u-v1-vp-idle-pulse,RAW_margin_above_2V5375_at_min_uJ=17*(r['post560_minV'][0]**2-2.5375**2))
  result[('P/' if base!=B else 'C/')+k]=r
 for k in 'cold50000 sag50000 brief40000 serviceT40000 defer40000 cycle40000 double40000 collapse50000 hot50000 leak50000 weld50000 bypass500 barrier500 gear2500 gear5000 trap5000 trap2500 skipweld50 weldB2500 guardhot5000 qualify2500'.split():
  observe(k,old[k][1],D/'ce5')
 for k,m in new.items():observe(k,m,B)
 for a,b in ([(k,k.replace('_500','_250'))for k in new if k.startswith('p')and k.endswith('_500')]+[('extended20000','extended10000'),('running40000','running20000'),('P/bypass500','all20'),('gear5000','gear2500'),('trap5000','trap2500'),('short50','short25'),('P/guardhot5000','hot2500'),('P/weldB2500','tail1250'),('P/gear5000','P/gear2500'),('P/trap5000','P/trap2500')]):
  x,y=[result[n if '/'in n else 'C/'+n] for n in (a,b)]
  pairs.append(dict(coarse=a,fine=b,peak_delta_mA=y['worst_mA']-x['worst_mA'],max_branch_difference_mA=max(abs(abs(t)-abs(u))for t,u in zip(x['signed_peak_mA'],y['signed_peak_mA'])),limit_side_same=x['sampled_below']==y['sampled_below']))
 # Controlled counterfactual sets differ only in solver options and time step.
 factorial=[]
 for j in (2500,5000):
  equal=set()
  for prefix,method,tol in [('P','gear','2e-5'),('C','gear','2e-7'),('P','trap','2e-7'),('C','trap','2e-5')]:
   k=method+str(j);p=Path(str(D/result[prefix+'/'+k]['artifact']).replace('.raw.bp.xz','.cir'));s=p.read_text()
   equal.add('\n'.join(s.splitlines()[2:]).split('write ')[0]);assert f'method={method} reltol={tol}'in s
   r=result[prefix+'/'+k]
   factorial.append(dict(tag=prefix+'/'+k,method=method,reltol=tol,maxstep_ns=j,peak_mA=r['worst_mA'],initial_mA=r['on40to64_mA'],after_reset_mA=r['reEnable70_mA']))
  assert len(equal)==1
 # Network includes 0.44 + 2*0.04 + 2*0.15 ohm, 1u to ground. Initial KVL envelope ignores finite closure.
 currents=[300/r for r in (15,19.1,15,19.1)]
 bound=dict(shunt_series_min_when_one_barrier_short_ohm=4.35/.01,full_CC_nominal_mA=currents,RISET_1pct_only_mA=[[i/1.01,i/.99]for i in currents],charge_30k_spec_mA=[9,11],VSET_V=[4.2,4.35,4.2,4.35],nominal_OVP_V=[4.275,4.425,4.275,4.425],nominal_UVP_V=[2.8,2.3,2.8,2.3],abnormal_RB_A=3.8/.82,RC_RB_us=.82,RB_cap_stored_uJ=.5*3.8**2,match_delta_abs_mV_must_be_less_than=8.2,model_conditions='hypothetical hot short double path, 0.44 ohm DCIR. No lower bound on actual resistance. 8.2mV is only an RC step test, not a release threshold.')
 # KCL before ready. Divider load at 1.773V, no pulse. Solve feedback for 100k startup bias.
 iq=50e-6+78e-6+1.773*(1/465000+1/500000+2/34900)
 req=1013.3123/2
 bound.update(bias_uA=iq*1e6,cold_source_must_exceed_V=.5+2.6+req*(iq+2.6/100000),raw_cold_3V2_V=(3.2-.5-req*iq)/(1+req/1e5),raw_hold_if_ready_idle_V=3.2-.5-req*iq,available_at_cold_threshold_uA=(3.2-.5-2.6)*1e6/req,draw_at_cold_threshold_uA=iq*1e6+26,control='same two bases and drop. No proof of ready pulse or watchdog start.')
 f=obj('ce6/FACT.json')['physical'];assert [f['PCB1:R_FB_3V3_'+j]['value'] for j in '12']==['453k_1pct','100k_1pct']
 assert len(rows('ce6/caps.csv'))==11
 bound.update(buck_target_V=.6*(1+453/100),feedback_PWM_corners_V=[.591*(1+4.53*.99/1.01),.609*(1+4.53*1.01/.99)],ideal_min_nominal_shortfall_V=[.118,.018],hysteresis_SNS_nom_VSYS_V=[1.25*(1+20/13.7+20/10000)-20/10000*w for w in [3.3,0]],caveat='PWM corner excludes FB leakage, losses and bias. In 100% duty Vout<=Vin. No complete LC, target and output tolerance are different. U19 divider assumes stiff 0 or 3.3 feedback and current 20k/13k7 values under hold.')
 record('energy.json',dict(rows=result,paired=pairs,reset=factorial,cycles=storage,bounds=bound))
 print('cold',bound['raw_cold_3V2_V'],bound['cold_source_must_exceed_V'],result['P/cold50000']['maxRAW_V'],result['P/sag50000']['post560_minV'],storage['brief40000']);print('reset',[(a['tag'],a['peak_mA'],a['after_reset_mA'])for a in factorial]);print('tail',result['C/tail1250']['positive_uC_after52'],result['C/hot2500']['positive_uC_after52']);print('peak',max(abs(a['peak_delta_mA'])for a in pairs[:8]))
if __name__=='__main__':quantify()
