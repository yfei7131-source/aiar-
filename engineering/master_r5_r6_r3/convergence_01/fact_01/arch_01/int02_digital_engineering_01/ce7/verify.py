"""Independent read-only evidence checks. Run from candidate root, python -B ce7/verify.py. No checkout, simulation or writes unless --record at producer."""
from base7 import *
import lzma,io,numpy as np
def raw7(tag):
 q=np.loadtxt(io.BytesIO(lzma.decompress((B/f'lab/{tag}.xz').read_bytes())),skiprows=1).T
 assert q.shape[1]>10 and np.all(np.isfinite(q))and np.all(np.diff(q[0])>0)
 assert read('log/'+tag+'.json')['rc']==0
 return q
def samples(a,end,last):
 assert a[0,-1]>=end-1e-12 and a[0,-1]-last>=.001-1e-12
 return np.max(np.abs(a[-4:]),axis=1)*1e3
def fails(fn):
 try:fn()
 except (AssertionError,ValueError,KeyError):return True
 raise AssertionError('missing rejection')
def eq(x,y,tol=1e-7):
 assert abs(float(x)-float(y))<tol,(x,y)
def main():
 r=rows('ce7/net_hold.csv')
 def hold(h):
  assert len(h)==len({(x['board'],x['net'])for x in h})==234 and all(x['nominate']==x['route_authorized']=='NO'for x in h)
  assert sum(int(x['rows'])for x in h)==812 and Counter(x['grade']for x in h)=={'B':6,'C':228}
 hold(r);fails(lambda:hold(r[1:]));fails(lambda:hold([*r[:-1],r[0]]));fails(lambda:hold([*r[:-1],dict(r[-1],route_authorized='YES')]))
 data=read('facts.json')
 assert info((D/'mechanical/HALO.FCStd').read_bytes())==data['assembly']
 assert info((D/'ecad/symbols/HALO_IC01.kicad_sym').read_bytes())==data['symbol_library']
 pset={};parity=0
 for i,f in enumerate(data['boards'],1):
  x=read(f'check/post{i}drc.json')
  assert info(board(i).read_bytes())==f['pcb'] and info(board(i,'kicad_sch').read_bytes())==f['sch']and info(board(i,'net').read_bytes())==f['net']
  actual=load(board(i));pd={};netnames={q[1]:q[2]for q in many(actual,'net')}
  for foot in many(actual,'footprint'):
   ref=props(foot)['Reference']
   for p in many(foot,'pad'):
    n=netnames.get(v(p,'net'),'')
    if n:pd[ref,p[1]]=n
  assert pd==net(load(B/f'check/pre{i}.net'))
  a=net(load(board(i,'net')));assert a.keys()==pd.keys() and set(a.values())==set(pd.values())
  issues={'.'.join(k):[v1,a[k]]for k,v1 in pd.items()if v1!=a[k]}
  assert issues==read('net_delta.json')[str(i)]
  parity+=len(issues)
  assert len(x['schematic_parity'])-len(read(f'check/pre{i}drc.json')['schematic_parity'])==len(issues)
  if i<3:
   assert [a['MK'+str(i),str(j)] for j in range(1,8)]==['3V3'if i==1 else'GND','GND','3V3','GND','I2S_LRCLK','I2S_BCLK','I2S_DIN']
   for side in ['R'if i==1 else 'L']:
    for kind in 'BR':
     h=side+kind
     assert [a['Q_OFF_'+h,str(j)]for j in range(1,7)]==['GND','N_BN_'+h,'N_QPC_'+h,'VSYS_SRC_'+side,'N_BP_'+h,'N_CN_'+h]
    assert a['Q_SHED_'+side,'6']=='SDMODE_'+side
  for n in ['3V3','GND','VSYS','VBUS_5V']:
   pset[i,n]=set(k for k in a if a[k]==n)
  assert len(x['unconnected_items'])==[441,311,60][i-1]and len(x['violations'])==[32,18,3][i-1]
 assert parity==50 and pset[1,'3V3']!=pset[2,'3V3']
 for tag,n in [('iso1','nodes'),('boost1','boost_nodes')]:
  m=net(load(B/f'check/{tag}.net'))
  assert {'.'.join(k):w.removeprefix('/') for k,w in m.items()}==read('iso/'+n+'.json')
 assert len(rows('ce7/ERC25.csv'))==25 and sum(q['ERC']for q in data['boards'])==25
 f=rows('ce7/budgets.csv'); c=rows('ce7/curves.csv');assert len(f)==30
 for row in f:
  t=[x for x in c if x['id']==row['id'] and x['phase']==row['phase']]
  val=sum(sum(float(x[h])for h in ['P33_mW','P18_mW','ldo_loss_mW','VSYS_audio_mW','display_mW','monitor_mW'])*(float(x['t1_ms'])-float(x['t0_ms']))for x in t)/float(row['period_ms'])
  eq(row['average_mW'],val);eq(row['energy_mWh'],val*float(row['duration_s'])/3600)
 assert len(rows('ce7/routes.csv'))==2400 and len(rows('ce7/runtime.csv'))==600
 for rr in rows('ce7/routes.csv'):
  eq(float(rr['margin_mW'])*float(next(q['period_ms']for q in f if q['id']==rr['id']))/1000,rr['net_storage_mJ_per_period'])
 assert len(rows('ce7/caps.csv'))==11 and len(rows('ce7/bom.csv'))==383
 tr=rows('ce7/transport.csv')
 assert [(r0['phase'],r0['id'])for r0 in tr if r0['original']=='FAIL_EVEN_RAW']==[('A0','G01'),('AR','G01')]
 adjusted={(r0['phase'],r0['id']):float(r0['average_mW'])for r0 in f}
 for rr in tr:
  if rr['id']=='G01':eq(rr['revised_event_ms'],.64);eq(rr['revised_average_mW'],208.49874)
  if rr['id']=='G08':eq(rr['if_camera_serial_MHz'],11.265444287729196)
  adjusted[rr['phase'],rr['id']]=float(rr['revised_average_mW'])
 variants=rows('ce7/route_runtime.csv');assert len(variants)==2400
 for rr,proof in zip(rows('ce7/routes.csv'),variants):
  assert all(rr[tag]==proof[tag]for tag in ['phase','id','corner','state','route'])
  eq(proof['margin_mW'],float(rr['ceiling_rail_mW'])-adjusted[rr['phase'],rr['id']])
  if rr['state']=='both_out'and rr['corner']=='mid'and rr['id'].startswith('G'):assert float(proof['margin_mW'])<0
 totals={};z=[];files=set()
 for n in ('hf','ladder','power','boost'):
  a=rows('ce7/'+n+'.csv');hf=n in ('hf','ladder')
  for case in sorted({r['case']for r in a}):
   q=raw7(case);files.add(case);chg=case.startswith('chg')
   peak=samples(q,.004 if chg else .003 if hf else 2.4,.002401 if chg else .000012 if hf else 1.802)
   relevant=[x for x in a if x['case']==case and (hf or x['window']=='all')]
   for j,k in enumerate(['RB','RR','LB','LR']):
    y=next(v0 for v0 in relevant if v0['slot']==k)['abs_mA'] if hf else relevant[0][k+'_abs_mA']
    eq(y,peak[j])
   if not hf:
    row=relevant[0];t,vr,va,run,wat=q[:5]
    eq(row['delivered_mJ'],np.trapezoid(run*wat,t)*1000)
    assert np.min(vr)>-1e-4 and np.max(vr)<4.5
   key=case[:-1]if hf else re.sub(r'(50|100)$','',case)
   fine=case.endswith('1'if hf else '50')
   totals.setdefault(key,{})[fine]=(max(peak),float(np.min(q[1])),float(q[1,-1]),case)
 for k,j in totals.items():
  coarse,fine=j[False],j[True]
  z.append(dict(scenario=k,coarse=coarse[3],fine=fine[3],peak_coarse_mA=coarse[0],peak_fine_mA=fine[0],peak_difference_mA=abs(fine[0]-coarse[0]),delta_min_V=abs(fine[1]-coarse[1]),delta_end_V=abs(fine[2]-coarse[2]),evidence='FAIL' if fine[0]>=10 or k=='chg' else 'MODEL_ONLY',numeric='difference only, no guaranteed bound'))
 for r0 in rows('ce7/bjt.csv'):
  case=r0['case']+'Q'+r0['h_ns'];files.add(case);t,hw,rt,l,g,_,iv=raw7(case)
  for n0,q in [('R_50us',rt),('L_50us',l)]:eq(r0[n0],np.interp(.00105,t,q))
  eq(r0['peak_SRC_mA'],max(abs(iv))*1e3)
 for h in (10,20):
  key='cap'+str(h);files.add(key);m=raw7(key)
  for r0,y in zip([r for r in rows('ce7/cap_step.csv')if int(r['dt_ns'])==h],m[1:]):eq(r0['min_V'],min(y))
 assert files=={p.stem for p in (B/'lab').glob('*.cir')}-{'hfbase2'}
 a=raw7('hfbase2');t=a[0];assert max(np.diff(t)[(t[:-1]<11870e-9)&(t[1:]>11740e-9)])>1.1e-9
 fails(lambda:samples(a[:,a[0]<.00055],.003,.000012))
 assert not max(abs(v)for v in [-.1,10])<10 and max(0,.1)<10
 assert len([x for x in z if x['evidence']=='FAIL'])==4
 timer=Counter();sec=Counter()
 for fp in (B/'log').glob('*.json'):
  v0=obj(fp);timer[v0['task_priority']]+=v0['s'];sec[v0['module']]+=v0['s']
 report=dict(valid_waves=len(files),rejected=['hfbase2: 8ns pre-edge gap, retained not used; continuous break grid replaced it'],negative_control=['truncated 550us','allow','missing','duplicate','strict equality / wrong polarity'],support='window internal cross-check, no independent acceptance',timed_by_priority_s=timer,timed_by_module_s=sec,sec=sum(timer.values()),post_conflict=parity,closed=0)
 if '--record'in sys.argv:tab('numeric.csv',z);put('validation.json',report)
 print(report)
if __name__=='__main__':main()

