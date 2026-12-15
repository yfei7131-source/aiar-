"""Independent read-only numerical review. Never calls stimulus, power, KiCad or archive builders."""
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
from logs import native_logs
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
def checks():
 logs={k[:-5]:json.loads(b)for k,b in native_logs().items()}
 rec={};non=[];edges=0;controls=[];groups={};bench={}
 for name,n in [('Sentinel',188),('Limit',12)]:
  net=load(B/(name+'.net'));pins=netdict(net);m=obj('ce5/'+name.lower()+'.json')
  assert len(m)==n and not any(h['violations']for h in obj('ce5/'+name.lower()+'erc.json')['sheets'])
  for t in many(many(net,'components')[0],'comp'):
   k=v(t,'ref');assert v(t,'value')==m[k]['value']
   for j,label in enumerate(m[k]['pins'],1):assert (pins[k,str(j)]=='/'+label if label else pins[k,str(j)].startswith('unconnected-('+k+'-'))
  bench[name]=[len(m),len(pins)]
 for g in ['power','charge']:
  cc=g=='charge';sgn=1 if cc else -1
  for tag,q in obj('ce5/'+g+'/campaign.json').items():
   z=B/q['raw'];s=(B/q['deck']).read_text();assert sha(s.encode())==q['deck_sha256']
   end=deck_test(s,cc)
   x=raw(z,q['uncompressed']);window(x,end);t=x['time']
   assert logs[tag]['rc']==0 and len(t)==q['samples']
   w=np.array([x[f'i(v{k})'] for k in ['rb','rr','lb','lr']])*sgn*1000
   branch=np.max(abs(w),axis=1);peak=float(branch.max())
   assert np.max(abs(np.array([[r['min_mA'],r['max_mA'],r['abs_peak_mA']]for r in q['branches']])-np.stack([w.min(axis=1),w.max(axis=1),branch]).T))<1e-7
   if peak>=10:non.append(tag)
   ev=q['events']
   for h in ev:
    u=np.searchsorted(t,h['edge'][0]*1e-6);j=np.searchsorted(t,h['through_us']*1e-6-1e-13)+1
    assert np.max(abs(np.max(abs(w[:,u:j]),axis=1)-h['peak_mA']))<1e-7
    edges+=4
   assert end-ev[-1]['edge'][0]*1e-6>=.001
   item=dict(n=len(t),window_s=end,peak_mA=peak,signed_mA=[float(w[i,j])for i,j in enumerate(np.argmax(abs(w),axis=1))],sampled_below=bool(peak<10))
   if tag in ('dual40000','defer40000','brief40000','sag50000','cold50000','interlock40000','double40000','collapse50000'):
    idx=t>=.56;rr=x['v(raw)'];out=x['v(v18)'];assert max(abs(float(np.min(rr[idx]))-q['min_RAW']),abs(float(np.min(out[idx]))-q['min_V18']))<1e-6
    item.update(minRAW=float(min(rr[idx])),minOut=float(min(out[idx])))
    if tag in ('defer40000','brief40000'):
     masks=(t>1.26)&(t<1.31)
     endpoints=np.r_[1.26,t[masks],1.31]
     mean=[float(np.trapezoid(np.interp(endpoints,t,row),endpoints)/.05)for row in w]
     # Interpolate endpoints rather than estimating from first or final output samples.
     def delta(v,c):
      a,b=np.interp([1.26,1.31],t,v);return float(.5*c*(b*b-a*a))
     src=[3.30,4.35,3.30,4.35]
     item.update(dUraw_uJ=delta(rr,34),dUout_uJ=delta(out,.7),Imean_mA=mean,source_uJ=float(np.dot(mean,src)*50))
   if tag in ('qualify2500','weldB2500','anti5000','guard2500'):
    j=np.searchsorted(t,.052)
    tails=np.trapezoid(w[:,j:].clip(0),t[j:],axis=1)*1000;item['tail_uC']=tails.tolist()
    assert np.max(abs(tails-np.array([q['details'][p]['latched_uC'] for p in slots])))<1e-7
   rec[tag]=item;groups.setdefault(tag.rstrip('0123456789'),[]).append([q['step_ns'],peak,tag])
 assert sum(len(list((B/g).glob('*.raw.bp.xz')))for g in ['charge','power'])==len(rec)==62
 assert logs['skipclose2500']['rc']!=0 and not (B/'charge/skipclose2500.raw.bp.xz').exists()
 pairs={k:dict(coarse=max(a),fine=min(a),abs_delta_mA=abs(a[0][1]-a[1][1]))for k,a in groups.items() if len(a)==2}
 hist=obj('ce4/V.json');assert len(hist['EA03'])==10 and hist['complete_raw']==63 and len(hist['absolute_over_or_equal'])==10
 prior={}
 for k in ['v_skip2','v_reset155','fine_primary']:
  x=raw(D/('ce4/charge/'+k+'.raw.bp.xz'),None)
  peak=max(float(np.max(abs(x[f'i(v{p.lower()})']))*1000) for p in slots)
  assert abs(peak-hist['records'][k]['peak_mA'])<1e-6;prior[k]=peak
  if k=='v_skip2':
   j=np.argmin(x['i(vrb)']);calc=(3.8-x['v(bat_rb)'][j])/(.44+.04+.04+.15)
   assert abs(calc-peak*.001)<.02;prior['KVL_A']=float(calc)
  if k=='fine_primary':
   j=np.searchsorted(x['time'],.052);prior['RB_tail_uC']=float(np.trapezoid(x['i(vrb)'][j:].clip(0),x['time'][j:])*1e6)
 s=(B/'power/brief40000.cir').read_text()
 def rejects(name,fn):
  try:fn()
  except (KeyError,AssertionError,ValueError,lzma.LZMAError):controls.append(name);return
  raise AssertionError(name)
 for p,q,name in [('503.99','5039.9','x10'),('503.99','50399','x100'),('8e-11','80','pF'),('VRB ocRB 0','VRB 0 ocRB','direction'),('R101 B_RB','R101 B_LB','swap'),('R201 ','MISSING ','required')]:
  assert p in s;rejects(name,lambda:deck_test(s.replace(p,q),False))
 prev=raw(D/'ce3/native/balanced.partial.raw.bp.xz',None);rejects('truncated',lambda:window(prev,.00155))
 rejects('new cut',lambda:window({'time':x['time'][:-2]},float(x['time'][-1])))
 return dict(complete_raw=len(rec),raw_samples=sum(m['n']for m in rec.values()),records=rec,failed_sampling=non,excluded=['skipclose2500'],pairs=pairs,branch_windows=edges,negative=controls,history=prior,EA03_fail=len(hist['EA03']),EA04_fail=hist['absolute_over_or_equal'],native_bench=bench)
def physical():
 facts=obj('ce5/FACT.json');bom=rows('ce5/BOM.csv')
 assert len(bom)==383 and sum(r['OD_ledger_MPN']=='UNKNOWN'for r in bom)==217
 phys={r['uid']:r for r in bom if r['native_present']=='1'}
 assert sum(r['pcb_MPN']=='UNKNOWN' for r in phys.values())==157
 ee=rows('ce5/edges.csv');assert len(ee)==812 and len(rows('ce5/drivers.csv'))==25
 parts=tracks=0;native=[]
 for i in [1,2,3]:
  n=str(i);p=load(board(i));f=mapf(p);nn=netdict(load(board(i,'net')))
  assert nn=={k:t for k,t in pads(p).items()if t}
  ncmp=0
  pp=pads(p)
  for k,t in f.items():
   key='PCB'+n+':'+k;assert phys[key]['pcb_uuid']==v(t,'uuid') and phys[key]['pcb_MPN']==(props(t).get('MPN')or 'UNKNOWN')
   assert facts['physical'][key]['nets']=={a:q for(r,a),q in pp.items()if r==k};ncmp+=1
  parts+=ncmp;tracks+=len(many(p,'segment'));assert not many(p,'via')
  for stage in ['pre','post']:
   q=obj('ce5/'+stage+'drc'+n+'.json');e=obj('ce5/'+stage+'erc'+n+'.json')
   totals=[len(q['violations']),len(q['unconnected_items']),sum(len(h['violations']) for h in e['sheets'])]
   assert totals==[[40,441,11],[22,311,11],[5,60,3]][i-1]
   if stage=='post':
    assert [sorted(y['uuid']for y in a['items']) for a in q['unconnected_items']]==[sorted([x['A_id'],x['B_id']])for x in ee if x['board']==n]
    native.append(totals)
  # Independent equality of all copper definitions and footprint body graphics at P.
  old=parse(git('show',P+':'+scope+'/'+rel(board(i))).decode())
  def strip(z):
   if isinstance(z,list):return [strip(t)for t in z if not(isinstance(t,list)and t[0]=='property'and t[1]in ('MPN','EA05_basis'))]
   return z
  assert strip(p)==strip(old)
  for attr in ['no_connect','wire','label','junction']:
   assert many(load(board(i,'kicad_sch')),attr)==many(parse(git('show',P+':'+scope+'/'+rel(board(i,'kicad_sch'))).decode()),attr)
 assert tracks==98 and parts==338
 ic=obj('ce5/ICD.json');rules=rows('ce2/contact84.csv')
 xy=obj('ce2/ICD.json')['pogo']['R']['XY_mm'][2];h=ic['height'];key=ic['mapping'];assert key[4]==7 and set(key)==set(range(1,9))
 vals=[]
 for r in rules:
  i,j=r['a'],r['b']
  vals.append((h[i]-h[j])*.001*(1 if r['event']=='make'else -1)-.05-math.dist(xy[key[int(i)-1]-1],xy[key[int(j)-1]-1])*math.tan(math.radians(3)))
 assert min(vals)>.005 and len(vals)==84
 assert len([t for t in rows('ce5/fanout.csv') if t['from_port']!='-'])==17
 assert len([x for x in ic['io']if x[-1]=='NC'])==3 and ic['radial_margin_mm']<0
 cad=obj('ce5/CAD.json');assert cad['assembly']==facts['assembly']==info((D/'mechanical/HALO.FCStd').read_bytes())
 assert obj('ce5/occ_readback.json')['rc']==0
 assert cad['step']==info((B/'Envelope.step').read_bytes()) and len(cad['angles'])==126
 assert abs(cad['max_drift']-2*.55*math.sin(math.radians(2.5)))<.02 and not cad['others']
 assert abs(min(aa['gap_hit'][0]for aa in cad['projection'])-(2-.212-.03-1.75))<1e-8
 return dict(counts=native,lands=parts,tracks=tracks,axial3_min_mm=min(vals))
def review():
 a=checks();a.update(physical=physical(),version=version,numpy=np.__version__,formal_defects_closed=0,status='FAIL / REWORK_SCOPED')
 return a
if __name__=='__main__':
 a=review()
 if sys.argv[1:]==['--record']:record('V.json',a)
 else:assert a==obj('ce5/V.json')
 print(a['raw_samples'],a['failed_sampling'],len(a['pairs']),a['branch_windows'],a['negative'],a['physical'],a['history'])
 print(a['records']['brief40000'])
