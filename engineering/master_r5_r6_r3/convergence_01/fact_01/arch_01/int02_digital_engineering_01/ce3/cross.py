"""V, read-only by default. Run python -B ce3/cross.py from the candidate or expanded engineering package."""
from base3 import *
import bind,sweep,keeper,interlock,charge3,bounds,trace
from guards import strict
from facts import tags
def d(n):return strict((B/n).read_bytes())
def compare(a,b):
 if a!=b:raise ValueError('native binding mismatch')
def audit_source(fx):
 rc=rows('ce3/RC.csv');assert len(rc)==16 and all(float(x['ratio'])==10 for x in rc)
 assert bind.reject(fx)==rows('ce3/rejections.csv') and len(bind.reject(fx))==36
 lib=(B/'native.lib').read_text()
 assert d('T0.json')['inputs']['spice/od.lib']==info((D/'spice/od.lib').read_bytes())
 assert d('T0.json')['inputs']['ce2/waves/stagger.cir']==info((D/'ce2/waves/stagger.cir').read_bytes())
 mistakes=[]
 for t in tags:
  z=fx['branches'][t];assert z['sign']==-1 and abs(z['tau_s']-220.9e-6)<1e-14
  assert len(z['device_chain'])==42
  q=next(x for x in lib.splitlines()if x.startswith('R_CSA_'+t+' '))
  w=next(x for x in lib.splitlines()if x.startswith('C_FILT_'+t+' '))
  assert q==f'R_CSA_{t} CSA_{t} ERR_INP_{t} {{47000.0*kr}}'
  assert w==f'C_FILT_{t} ERR_INP_{t} 0 {{4.7e-09*kc}}'
  x=q.replace('47000.0','4700.0');y=w.replace('4.7e-09','4.7e-10')
  for fault,faulty in [('10x',lib.replace(q,x)),('100x',lib.replace(q,x).replace(w,y)),('units',lib.replace(q,q.replace('47000.0','47m'))),('swap',lib.replace(q,q.replace(' CSA_'+t,' CSA_'+tags[(tags.index(t)+1)%4]))),('missing',lib.replace(w,''))]:
   try:compare(faulty,bind.build_lib(fx))
   except ValueError:mistakes.append(t+'-'+fault)
   else:raise AssertionError(t)
  deck=sweep.contact('smooth',fx,**sweep.cases['smooth'])[0]
  try:compare(deck.replace('Vcell'+t+' v'+t+' 0','Vcell'+t+' 0 v'+t),deck)
  except ValueError:mistakes.append(t+'-direction')
  else:raise AssertionError(t)
 assert len(mistakes)==24
 return mistakes
def wave(m,category,ev):
 b=trace.unpack(B/m['raw'])
 assert info(b)==m['uncompressed'] and sha((B/m['deck']).read_bytes())==m['deck_sha256']
 head,body=b.split(b'Binary:\n',1)
 names=[s.split()[1].decode()for s in head.split(b'Variables:\n')[-1].splitlines() if s.strip()]
 assert names==m['variables'] and names[0]=='time'
 n=len(names);N=len(body)//(8*n);assert N==m['samples']
 ids=[names.index('i(v'+{'native':'cell','keeper':'','charge':'pack'}[category]+k.lower()+')')for k in tags]if category!='ramp' else [1,2]
 sgn=1 if category=='charge' else -1
 expected=([m['branches'][t]for t in tags] if isinstance(m['branches'],dict)else m['branches'])if 'branches'in m else []
 last=-1;maxstep=0;hi=[-1e99]*len(ids);lo=[1e99]*len(ids);end=[];idx=-1;found=[[0]*len(ids)for _ in ev];first=[None]*len(ids);onsets=[None]*len(ids)
 # Full double stream, independently integrating time in violation by linear crossing interpolation.
 duration=[0.]*len(ids);source_uJ=heat_uJ=load_uJ=0;prev_balance=None
 for row in struct.iter_unpack('<'+'d'*n,body):
  t=row[0];cur=[sgn*row[k]*1000 for k in ids]
  assert t>last and all(map(math.isfinite,row))
  if last>=0:maxstep=max(maxstep,t-last)
  while idx+1<len(ev) and t>=ev[idx+1][0]*1e-6:idx+=1
  for j,i in enumerate(cur):
   if i>hi[j]:hi[j]=i
   if i<lo[j]:lo[j]=i
   if idx>=0:found[idx][j]=max(found[idx][j],abs(i))
   if abs(i)>=10 and first[j] is None:first[j]=t*1e6
   if abs(i)>=10 and idx>=0 and onsets[j] is None:onsets[j]=t*1e6
   if last>=0 and (abs(i)>=10 or abs(end[j])>=10):
    x,y=sorted([i,end[j]])
    ratio=1 if x==y else 1-max(0,min(y,10)-max(x,-10))/(y-x)
    duration[j]+=ratio*(t-last)*1e6
  if category=='native':
   q=m['input'];pt=sum(v0*j for v0,j in zip(q['volts'],cur));ph=sum(r*j*j*.001 for r,j in zip(q['dc'],cur));pl=1000*row[5]**2/q['load']
   if prev_balance:
    dt=(t-last)*500;source_uJ+=(pt+prev_balance[0])*dt;heat_uJ+=(ph+prev_balance[1])*dt;load_uJ+=(pl+prev_balance[2])*dt
   prev_balance=(pt,ph,pl)
  last=t;end=cur
 assert abs(last-m['stop_s'])<1e-12 and abs(maxstep-m['maxstep_s'])<1e-12
 peak=[max(abs(x),abs(y))for x,y in zip(lo,hi)]
 for j,a in enumerate(expected):
  assert max(abs(a[k]-v0)for k,v0 in [('min_mA',lo[j]),('max_mA',hi[j]),('abs_peak_mA',peak[j]),('last_mA',end[j])])<1e-8
 if ev:
  assert ev==[r['edge']for r in m['events']] and max(abs(x-y)for a,z in zip(found,m['events'])for x,y in zip(a,z['peak_mA']))<1e-7
  assert m['strict_sampled']==(max(peak)<10)
 if category=='native':
  assert abs(last*1e6-ev[-1][1]-1000)<1e-6 and max(peak)>=10 and names[5]=='v(busr)'
  assert all(abs(v0['source_balance_nJ'])<.0001 for v0 in m['probe_detail'].values())
 if category=='ramp':assert abs(m['buck_cap_peak_mA']-peak[0])<1e-8 and abs(m['ldo_cap_peak_mA']-peak[1])<1e-8
 if 'detail' in m:assert all(abs(peak[j]-m['detail'][tag]['peak_mA'])<1e-8 for j,tag in enumerate(tags))
 r=dict(file=m['raw'],points=N,variables=n,sha256=sha(b),bytes=len(b),stop_us=last*1e6,step_max_us=maxstep*1e6,peak_abs_mA=peak,first_sample_ge10_us=first,first_ge10_after_edge_us=onsets,last_mA=end,time_ge10_linear_us=duration,events=len(ev))
 if category=='native':
  r.update(source_uJ=source_uJ,source_R_uJ=heat_uJ,load_uJ=load_uJ,unallocated_uJ=source_uJ-heat_uJ-load_uJ)
 return r
def all_waves(fx):
 a=[];root0=d('native/results.json');assert set(root0)==set(sweep.cases)-{'balanced','equal'}
 for k,m in root0.items():
  deck,mode,events,stop=sweep.contact(k,fx,**sweep.cases[k]);compare(deck,(B/m['deck']).read_text())
  assert abs(m['stop_s']*1e6-stop)<1e-6 and len(events)==(2 if k=='stuck'else 9)
  a.append(wave(m,'native',events))
 for rev,db in enumerate([d('keeper.json')['cases'],d('lock.json')['test'],d('por.json')['cases']]):
  for k,m in db.items():
   tag=Path(m['deck']).stem
   s,ev=interlock.reinforced(tag,keeper.trials[k],rev)if rev else keeper.deck(tag,**keeper.trials[k])
   compare(s,(B/m['deck']).read_text())
   a.append(wave(m,'keeper',ev))
 a.append(wave(d('lock.json')['output_charge_trial'],'ramp',[]))
 for k,m in d('charge.json')['tests'].items():
  compare(charge3.experiment('chg'+k,**m['input']),(B/m['deck']).read_text());a.append(wave(m,'charge',[]))
 for k,x in [('detail_nom',10),('detail_hi',10.5)]:
  m=d('reset.json')[k];compare(bounds.reset(k,x),(B/m['deck']).read_text());a.append(wave(m,'charge',[]))
  assert max(t['worst_mA_difference']for t in m['detail'].values())<.00006
 path='native/balanced.partial.raw.bp.xz';q=d('native/balanced.partial.json')
 raw=trace.unpack(B/path)
 assert info(raw)==q['raw'] and q['complete']==False and 'Timestep too small' in d('log/balanced.json')['stderr'] and d('log/equal.json')['rc']!=0
 assert abs(trace.cols(raw)['time'][-1]-q['until_s'])<1e-13
 assert set([u['file']for u in a]+[path])=={str(t.relative_to(B).as_posix())for p in ['keeper','charge','native']for t in (B/p).glob('*.raw.bp.xz')}
 assert len(a)==36
 return a
def physical(fx):
 lab=d('lab.json');net=netdict(load(B/'Lab.net'));want={(r,p):k for k,g in lab['links'].items()for r,p in g}
 assert {k:x.lstrip('/')for k,x in net.items() if k in want}==want and len(want)==488 and lab['erc']=={}
 for i,t in enumerate(tags):
  k='U'+str((i+1)*100+1)
  for pin,n in {'A1':'VB5','A3':'BAT_'+t,'B3':'BAT_'+t,'B4':'TS_'+t,'C2':'CE_'+t,'D4':'PM_'+t,'E4':'PM_'+t,'E1':'SAFE18','E2':'SD_'+t,'E3':'SC_'+t}.items():assert want[(k,pin)]==n
  assert ('U1',str([4,6,9,11][i]))in want and want[('U1',str([4,6,9,11][i]))]=='SD_'+t
 assert len(rows('ce3/charge_logic.csv'))==84 and sum(q['common_cause_counterexample']=='True' for q in rows('ce3/charge_logic.csv'))==4
 assert all(float(w['ovpmax_minus_regmin_mV'])<0 for w in rows('ce3/margins.csv') if w['slot']in ['RR','LR']and w['PCM_trial']=='00')
 assert not d('budget.json')['cap_connections']['3V3'] and not d('budget.json')['cap_connections']['1V8']
 assert d('ICD.json')['capture']==False and d('ICD.json')['physical_verified']==0 and len(rows('ce3/order.csv'))==252
 assert d('section.json')['assembly']==info((D/'mechanical/HALO.FCStd').read_bytes()) and d('section.json')['section']==info((B/'AcousticSection.step').read_bytes())
 for k,q in d('copper.json').items():
  assert info(board(int(k)).read_bytes())==q['source'] and q['same_islands']and q['roundtrip_equal_as_multiset']
 assert info(board(3).read_bytes())==d('T0.json')['inputs'][rel(board(3))]
 f=d('DFM.json');bb=f['by_board']
 assert [sum(x[k]for x in bb)for k in ('unconnected','track_segments','parity')]==[812,98,0] and sum(len(x['courtyard'])for x in bb)==8
 assert sum(len([x for h in d('erc%d.json'%i)['sheets']for x in h['violations']if x['severity']=='error'])for i in [1,2])+sum(x['severity']=='error' for h in obj('ce2/ki/erc3.json')['sheets']for x in h['violations'])==len(rows('ce3/drivers.csv'))==21
 bom=rows('ce3/BOM.csv');assert len(bom)==len(set(x['uid']for x in bom))==383
 for x in bom:
  if x['native_present']=='1':
   v0=fx['physical'][x['uid']];assert v0['value']==x['native_value'] and x['pcb_MPN']==v0['pcb_MPN'] and v0['pcb_uuid']==x['pcb_uuid']
  assert x['release']=='False'
 for k,x in d('CE02_A_evidence.json')['archive']['verification']['actual'].items():assert x==d('CE02_A_evidence.json')['archive']['delta'][k]
 return dict(boards=len(bb),native=[sum(q[k]for q in fx['boards'])for k in ['symbols','footprints','nodes']],trials=len(lab['parts']),terminals=len(want),BOM_union=len(bom),ERC=21,unconnected=812,tracks=98,remaining_courtyard=8)
def run():
 fx=bind.checked();a=audit_source(fx);print('E2 checked',len(a),flush=True)
 p=physical(fx);print(p,flush=True)
 w=all_waves(fx);print(len(w),sum(t['points']for t in w),flush=True)
 logs=[strict(v.read_bytes())for v in (B/'log').glob('*.json')]
 cost=Counter()
 for r in logs:
  kind='SPICE' if 'ngspice'in r['argv'] else 'CAD' if any('section.py'in n for n in r['argv'])else 'ECAD'
  cost[kind]+=r['elapsed_s']
 evid=dict(version=version,task=task,T0_parent=P,role='executor only',physical=p,negative_parameter_controls=36,mutated_netlist_refusals=a,complete_raw=len(w),total_points=sum(t['points'] for t in w),unpacked_bytes=sum(t['bytes']for t in w),excluded=['equal timeout','balanced truncated at 550us'],native_TB6_failure='10/10 evaluated waveforms. Coupled controls, no new independent defect count.',readback='streamed all double samples and checked peaks and original byte hashes, event windows, native bindings. Unallocated energy includes storage, path, bias and macro errors. Not a closed total model.',tools_wall_s_by_logged_process=cost,resources='Includes failed runs and native commands only, excludes human pause, packaging, network, CPU planning and unstamped research. Quota, efficiency multipliers and total time by priority UNKNOWN. No implied 70/20/7/3 attainment.',SNAP_1='BLOCKED',FINAL='NOT_GENERATED',formal_routing_authorized=False,formal_defects_closed=0,engineering='REWORK_SCOPED / NOT FOR FAB',decision='HOLD')
 if sys.argv[1:]==['--write']:
  check();record('peaks.json',w);record('V.json',evid)
 else:
  assert not sys.argv[1:]
  assert d('peaks.json')==w and d('V.json')==evid
 print('Scans complete. HOLD. No product clearance.')
if __name__=='__main__':run()

