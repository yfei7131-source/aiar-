"""Read-only numerical/original verifier for extracted C tree. No Git, no board writer."""
from sp8 import *
def close(a,b):assert math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-8),(a,b)
def check():
 assert sys.flags.optimize==0
 facts=read('facts.json');a=read('allowlist.json')
 assert len(a['objects'])==7 and all(len(read(j))==3 and all(r['response']=='REJECT'for r in read(j))for j in ['reject.json','reject2.json'])
 assert info((B/'reverse.patch').read_bytes())==read('rollback.json')['patch']
 for n,x in read('adoption.json')['adopted'].items():assert info((D/n).read_bytes())==x
 assert info((D/'mechanical/HALO.FCStd').read_bytes())==facts['mechanical']
 for f in facts['boards']:
  i=f['board']
  for k,x in [('pcb','kicad_pcb'),('sch','kicad_sch'),('net','net')]:assert info(board(i,x).read_bytes())==f[k]
  assert board(i,'net').read_bytes()==(B/f'check/after{i}.net').read_bytes()
  nn=netdict(load(board(i,'net')));assert len(nn)==f['all']and len(net(load(board(i,'net'))))==f['real_nodes']
  dr=read(f'check/after{i}drc.json');er=read(f'check/after{i}erc.json')
  assert dr['kicad_version']==er['kicad_version']=='10.0.8'
  assert [len(dr[k])for k in ['violations','unconnected_items','schematic_parity']]+[len(er['sheets'][0]['violations'])]==[[32,441,88,11],[18,311,56,11],[3,60,15,3]][i-1]
  p=pbparts(board(i).read_text(encoding='utf8'))
  for x in a['objects']:
   if x['board']!=i:continue
   w=p[x['ref']];assert sha(w.encode())==x['post']
   q=parse(w);assert v(q,'uuid')==x['uuid'] and one(q,'at')==x['pose']
   for pad in many(q,'pad'):
    prev,=[b for b in x['before'] if b['uuid']==v(pad,'uuid')]
    assert prev['net']==one(pad,'net')and prev['net'][1]==nn[x['ref'],pad[1]] and pos(pad,'size')==[.3,.45]
 assert Counter(r['class8']for r in rows('ce8/parity199.csv'))==dict(FIELD_RETAIN=75,EXPLICIT_NC=74,NST_PIN_VIEW=40,MIC_HOLE_HOLD=10)
 for f,n in {'erc25':25,'caps11':11,'chains':20,'pins':88,'pads42':42,'drc53':53,'bom':383,'services':60,'ABCD':4800,'E_boundary':2400,'state':32,'assembly':92,'periph':66,'tb6':208,'historic':32,'thermal':720}.items():assert len(rows('ce8/'+f+'.csv'))==n,f
 nodes={r+'.'+p:n.removeprefix('/')for (r,p),n in net(load(B/'check/iso1.net')).items()}
 assert nodes==read('iso/nodes.json')and len(nodes)==204
 for r in rows('ce8/caps11.csv'):
  assert nodes[r['id']+'.1']==nodes[r['at']]and nodes[r['id']+'.2']=='RET'
 for mode in ('standard','compact'):
  with zipfile.ZipFile(B/f'iso/{mode}.FCStd')as z:assert z.testzip()==None and 'Document.xml'in z.namelist()
  case=[x for x in rows('ce8/assembly.csv')if x['case']==mode]
  assert len(case)==46 and sum(x['kind']=='local' for x in case)==11
  print(mode,'OCC conflicts',sum(x['nominal']!='{}' for x in case),sum(x['tol']!='{}' for x in case))
 for m in rows('ce8/services.csv'):
  q=[x for x in rows('ce8/events.csv')if all(x[k]==m[k]for k in ['id','phase','mode'])]
  close(sum(float(x['dt_ms'])for x in q),m['period_ms'])
  E=sum(float(x['power_mW'])*float(x['dt_ms'])for x in q)
  close(E*.001,m['period_mJ']);close(E/float(m['period_ms']),m['mean_mW']);close(max(float(x['power_mW'])for x in q),m['peak_mW'])
 for r in rows('ce8/ABCD.csv'):
  assert r['sustained_pass']=='NO'
  if r['phase']=='A0' and r['id'] in ('G01','G02','G03','G08','G10','G11'):assert float(r['margin_mJ_per_period'])<0
 print('C native and iso node joins and workload invariants OK')
 log0=read('lab/log.json')
 for f in (B/'lab').glob('*.xz'):
  j=json.loads(log0[f.stem+'.json'])
  assert j['rc']==0 and 'aborted'not in j['stdout'].lower()
  assert f.with_suffix('.cir').is_file()
  raw=lzma.decompress(f.read_bytes());w=np.loadtxt(io.BytesIO(raw),skiprows=1).T;t=w[0]
  assert np.all(np.isfinite(w)) and np.all(np.diff(t)>=0)
  if f.stem.startswith('cap'):
   data=[r for r in rows('ce8/periph.csv')if r['case']==f.stem]
   assert len(data)==11 and t[-1]>.016
   for row,voltage in zip(data,w[2:]):
    close(1000*np.ptp(voltage[t>.0039]),row['pp_mV']);close(-1000*min(w[1]),row['combined_USB_peak_mA'])
  else:
   data=[r for r in rows('ce8/tb6.csv')if r['case']==f.stem]
   assert len(data)==4 and t[-1]>=.003-1e-12
   assert raw.splitlines()[0].split()[-4:]==[('i(V'+q['slot']+')').encode()for q in data]
   for row,x in zip(data,w[-4:]):
    close(np.max(abs(x))*1000,row['abs_mA']);close(-1000*min(x),row['max_mA']);close(-1000*max(x),row['min_mA']);close(t[-1]*1e3,row['end_ms'])
    assert (float(row['abs_mA'])>=10)==(row['status']=='FAIL') and float(row['tail_ms'])>=1
 assert len(log0)==len(list((B/'lab').glob('*.xz')))==58
 assert sum(r['shutdown']=='FAIL'for r in rows('ce8/state.csv'))==4
 print('58 raw runs verified. Retained failures, no waiver. NOT FOR FAB')
if __name__=='__main__':check()
