"""Independent archived wave, receive and energy checks. Read-only on the designs."""
from j import *
import lzma,numpy as np
def replay():
 r={'physical':False,'scope':'saved outputs, raw samples and code words; no instrument or physical transfer'}
 events=rows(J/'A_intervals.csv');en=rows(J/'A_rail.csv')
 d=defaultdict(float)
 for e in events:
  p=sum(float(v) for k,v in e.items() if k.endswith('_mW') and k!='total_mW')
  assert abs(p-float(e['total_mW']))<1e-6
  d[e['case'],e['pF']]+=p*(float(e['end'])-float(e['start']))/1000
 assert len(d)==len(en)==270
 r['energy_max_abs_mJ']=max(abs(d[x['case'],x['pF']]-float(x['cycle_mJ'])) for x in en)
 assert r['energy_max_abs_mJ']<1e-5
 r['energy_cases']=len(d)
 for b in ['F5','F6']:
  tab0=rows(J/f'A_{b}.csv');files={x['key'] for x in tab0};assert len(files)==28
  err=[];idx=Counter()
  for k in sorted(files):
   f=io.BytesIO(lzma.decompress((J/'wave'/(k+'.xz')).read_bytes()))
   head=f.readline().lower().split();a=np.loadtxt(f);t=a[:,0]
   assert len(head)==9 and abs(t[-1]-.003)<1e-11 and np.all(np.diff(t)>=0) and np.isfinite(a).all()
   for q in [q for q in tab0 if q['key']==k]:
    y=-1000*a[:,head.index(('i(v'+q['slot'].lower()+')').encode())];peak=float(np.abs(y).max())
    err.append(abs(peak-float(q['peak_mA'])))
    assert abs(float(q['lo_mA'])-min(y))<1e-9 and abs(float(q['hi_mA'])-max(y))<1e-9 and abs(np.ptp(y[t>=.002])-float(q['last_ms_pp_mA']))<1e-9
    if peak>=10:assert q['verdict']=='FAIL'
    if q['mesh_ns']=='0.5':idx[q['verdict']]+=1
  assert len(err)==112 and max(err)<1e-9;r[b]=dict(streams=len(files),checks=len(err),delta_max_mA=max(err),both_steps=idx)
 rx=I/'rx';oracle=[int(t[k]) for t in rows(rx/'expected.csv') for k in ['left','right']]
 cases=rows(J/'B_receive.csv');assert len(cases)==15 and len(oracle)==128
 for o in cases:
  k=o['case'];f=rx/(k+'.csv');y=rows(f)
  assert sha((rx/(k+'.edges')).read_bytes())==o['source_sha256'] and sha(f.read_bytes())==o['read_sha256']
  n=sum(int(v['word'])==i and int(v['slot'])==i%2 and int(v['raw24'],16)==(a*64)%2**24 and int(v['signed18'])==a for i,(v,a) in enumerate(zip(y,oracle)))
  assert n==int(o['matched']) and len(y)==int(o['actual']) and (k=='normal')==(len(y)==n==128)
  if k in ['hs_off','no_play','no_permit']:assert not y
 r['receiver']={'words':128,'negative_cases':14}
 def ps(f):return {k:v[0] for k,v in netlist(f).items() if v[0].startswith('/')}
 u=ps('ce11/raw/C11b.net');assert len(u)==834
 for key,file in [('M12','mobile'),('S3','s3')]:
  p=ps(J/f'raw/{key}.net');r[key]=dict(kept=sum(u[k]==p[k] for k in u.keys()&p.keys()),remap=sum(u[k]!=p[k] for k in u.keys()&p.keys()),added=len(p.keys()-u.keys()),removed=len(u.keys()-p.keys()),old=len(u),new=len(p))
  bo={q['ref']:q['mpn'] for q in rows(I/file/'BOM.csv')}
  assert all(bo['L'+str(i)]=='LPS4018-683MRC' and bo['R'+str(i)]=='RC0201FR-07680RL' for i in range(200,216))
  for x in rows(J/'N_points.csv'):
   if x['study']==('4' if file=='mobile' else '5'):assert bo[x['kicad']]==x['mpn_source']
 elapsed=Counter();counts=Counter()
 for f in (J/'log').glob('*.json'):
  o=get(f)
  if isinstance(o,dict) and 'category' in o and 's' in o:
   elapsed[o['category']]+=o['s'];counts[o['category']]+=1
 for x in cases:elapsed['P0']+=float(x['s']);counts['P0']+=1
 r['timed_calls']=counts;r['call_duration_s']=elapsed;r['scope_resource']='log/*.json with s and category plus B_receive. Native CLI includes some P0 booked conservatively as P1. Zero-value untimed calls excluded from any effort claims. No whole-run inference.'
 print(r)
 if '--record' in sys.argv:dump(J/'D_replay.json',r)
if __name__=='__main__':replay()
