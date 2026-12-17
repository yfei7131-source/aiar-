"""Independent re-read of native traces, endpoints and object locks. No hardware actions."""
from j import *
import lzma,numpy as np
def measurements():
 ledger=[];records=defaultdict(list)
 for kind in ['hf','lf','stress']:
  for r in rows(J/f'B_{kind}.csv'):records[r['key']].append(r)
 assert len(records)==85
 for key,slots in sorted(records.items()):
  c=I/'spice'/(key+'.cir');p=J/'wave'/(key+'.xz');raw=lzma.decompress(p.read_bytes())
  header=raw.splitlines()[0].decode().split()
  assert len(slots)==4 and header[-4:]==['i(V'+s['slot']+')' for s in slots]
  a=np.loadtxt(io.BytesIO(raw),skiprows=1)
  assert np.isfinite(a).all() and np.all(np.diff(a[:,0])>=0)
  peaks=np.amax(abs(a[:,-4:]),axis=0)*1000
  for w,r in zip(peaks,slots):assert abs(float(r.get('peak_mA',r.get('peak_abs_mA')))-w)<1e-7
  end=float(a[-1,0]);assert abs(end-float(re.search(r'^tran \S+ (\S+)',read(c),re.M)[1]))<1e-10
  if 'CUT' in key:assert end<.001 and all(z['verdict']=='TRUNCATED_REJECT' for z in slots)
  elif '_FULL' in key:assert end>=.003-1e-12 and min(float(z['tail_ms']) for z in slots)>=1
  else:assert min(float(z['last_transition_tail_ms']) for z in slots)>=1
  ledger.append(dict(key=key,raw_bytes=len(raw),raw_sha256=sha(raw),compressed_sha256=sha(p.read_bytes()),deck_sha256=sha(c.read_bytes()),end_ms=end*1000,rows=len(a),max_mA=max(peaks),recomputed_slots=4))
 assert len({p.stem for p in (J/'wave').glob('*.xz')})==len(ledger)
 tab(J/'B_wave_inventory.csv',ledger)
 for r in rows('ce10/t02_hf.csv'):
  if r['slot']!='RR' or r['label'] not in ['F1_return_h1','F2_bothcaps_h1','F2_common_h1','F3_choke_short_h1','F3_common_h1']:continue
  wave=lzma.decompress(P('ce10/lab/'+r['label']+'.xz').read_bytes());a=np.loadtxt(io.BytesIO(wave),skiprows=1)
  pk=max(abs(a[:,-3]))*1000;assert abs(pk-float(r['peak_mA']))<1e-5
  assert abs(pk-float(records['B_'+r['label']+'_FULL3ms'][1]['peak_mA']))<1e-5
 assert float(lzma.decompress(P('ce10/lab/F3_stray_h2.xz').read_bytes()).splitlines()[-1].split()[0])==.000015
 print('Full trace readback',len(ledger),sum(t['rows'] for t in ledger),'rows; all slots, end points and 5 reference traces')
def budget():
 ev=defaultdict(list)
 for r in rows(J/'A_events.csv'):ev[r['case']].append(r)
 for a in rows(J/'A_cycles.csv'):
  t=ev[a['case']];assert abs(sum(float(r['mJ']) for r in t)-float(a['cycle_mJ']))<1e-8
  for variant in ['mid','F4','ideal_exclusive']:
   z=np.array([float(r['mJ'])-float(r['ms'])*float(a[variant+'_source_mW'])/1000 for r in t])
   ck=max(max(np.r_[0,np.cumsum(np.roll(z,k))]) for k in range(len(z)))
   assert abs(ck-float(a[variant+'_max_cyclic_mJ']))<1e-8
 print('Cyclic budgets',len(ev),'profiles x 3 bounds')
def boards():
 for i in [1,2,3]:
  origin=src(bd(i)).decode();now=read(bd(i))
  assert blob(origin.encode())==T['inputs'][bd(i).as_posix()] and sha(now)==get(J/'D_invariance.json')[i-1]['pcbs_sha256']
  assert copper(origin)==copper(now)
  assert list(many(parse(origin),'net'))==many(parse(now),'net')[:len(many(parse(origin),'net'))]
  assert blob(bd(i,'kicad_sch').read_bytes())==T['inputs'][bd(i,'kicad_sch').as_posix()]
  assert netlist(J/f'raw/F{i}S.net')==netlist(J/f'raw/D{i}S.net')
  if i<3:assert copper(read(I/f'PUI{i}'/bd(i).name))==copper(now)
 for rev,q in [('','C11'),('2','C11b')]:
  n=netlist(J/f'raw/{q}.net')
  assert {'.'.join(k):t[0].removeprefix('/') for k,t in n.items() if not t[0].startswith('unconnected-')}=={r['physical']:r['new'] for r in rows(J/f'C{rev}_endpoints.csv') if r['new'] not in ['REMOVED','NC']}
 nets=rows(J/'F_nets.csv');assert len(nets)==234 and sum(int(x['after']) for x in nets)==812 and all(x['nominate']==x['route_authorized']=='NO' for x in nets)
 print('PCB 3/3, 2 isolated reject trials, two Mobile revisions, 812/234 coverage')
if __name__=='__main__':
 measurements();budget();boards()
