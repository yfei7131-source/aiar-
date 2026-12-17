"""Read only from extracted package or C. Neither KiCad installation nor Git/DLL required for this layer."""
from sp9 import *
def check():
 from adopt9 import islands,chain,signature
 import iso9
 def eq(a,b,tol=1e-7):assert abs(float(a)-float(b))<=tol,(a,b)
 def data(stem):return rows('ce9/'+stem+'.csv')
 def raw(d):return (D/d).read_bytes()
 def f(n):return read(n+'.json')
 for n,e in f('adopt')['files'].items():assert e['after']==info(raw(n))
 assert len(f('adopt')['files'])==4 and len(f('controls'))==13 and all(t['result']=='REJECT'for t in f('controls'))
 assert f('rollback')['patch']==info(raw('ce9/reverse.patch'))
 g=f('facts');assert info(raw('mechanical/HALO.FCStd'))==g['mech']
 for i,cn in enumerate([(11,32,441,88),(11,18,311,56),(3,3,60,15)],1):
  b=g['boards'][str(i)]
  for ext,k in [('kicad_sch','sch'),('kicad_pcb','pcb'),('net','net')]:
   assert info(board(i,ext).read_bytes())==b[k]
  assert b['pcb']['sha256']==obj('ce8/facts.json')['boards'][i-1]['pcb']['sha256']
  after=netcheck(i,'new');assert after==net(load(D/f'ce8/check/after{i}.net'))
  if i<3:chain(after)
  erc=f(f'check/new{i}erc');drc=f(f'check/new{i}drc');before=obj(f'ce8/check/after{i}erc.json')
  assert signature(erc,load(board(i,'net')))==signature(before,load(D/f'ce8/check/after{i}.net'))
  assert erc['ignored_checks']==before['ignored_checks'] and erc['kicad_version']==drc['kicad_version']=='10.0.8'
  assert (len(erc['sheets'][0]['violations']),len(drc['violations']),len(drc['unconnected_items']),len(drc['schematic_parity']))==cn
  assert json.loads(enc(islands(i,drc)))==f('islands')[i-1]
 iso9.verify();assert len(f('iso/nodes'))==521
 k=f('iso/nodes')
 assert k['U90.B5']==k['U90.E24']=='DC4' and 'U90.N24' not in k and 'U91.28' not in k
 assert len({k['U91.'+str(i)] for i in (6,7,9,10,11,12,13,14)})==8
 assert k['MK1.1']=='AUD33' and k['MK2.1']=='RET'
 assert len(data('erc25'))==25 and len(data('parity159'))==159 and len(data('symbols'))==44 and len(data('loops'))==52
 assert len(data('admission'))==234 and all(q['route_authorized']==q['nominate']=='NO'for q in data('admission'))
 assert Counter(r['grade']for r in data('admission'))=={'B':6,'C':228}
 for e in f('spice_paths').values():assert info(raw(e['final']))['blob']==e['blob']
 for run in {r['label']for r in data('HF')}:
  w=archived(run);assert w[0,-1]>=.003-1e-12
  for s,t in zip(slots,w[-4:]):
   v0=next(q for q in data('HF')if (q['label'],q['slot'])==(run,s))
   eq(v0['peak_mA'],1000*max(abs(t)));eq(v0['min_mA'],-1000*max(t));eq(v0['max_mA'],-1000*min(t))
   assert (float(v0['peak_mA'])<10)==(v0['status']=='SAMPLE_ONLY')
 assert len(data('HF'))==96 and sum(t['status']=='FAIL'for t in data('HF'))==6
 assert len(data('LF'))==23 and archived('Learly_G01_20')[0,-1]<.015
 for q in data('LF'):
  w=archived(q['key']);assert w[0,-1]>=.21-1e-12
  eq(q['final_V'],w[1,-1]);eq(q['unserved_mJ'],np.trapezoid(w[2]*(1-w[3]),w[0])*1000)
 for q in data('E2'):
  r=np.loadtxt(io.BytesIO(lzma.decompress(raw(q['raw']))),skiprows=1)
  eq(q['abs_mA'],max(abs(r[:,2+slots.index(q['slot'])]))*1000)
 assert len(data('services'))==360 and len(data('margin'))==7200
 rails=defaultdict(list);ix=lambda t:tuple(t[k]for k in ['phase','id','route','scenario'])
 for t in data('rails'):
  eq(t['total_mW'],sum(float(t[k])for k in list(t)[7:15]))
  rails[ix(t)].append(float(t['total_mW'])*float(t['dt_ms']))
 for t in data('services'):eq(t['mean_mW'],sum(rails[ix(t)])/float(t['window_ms']))
 assert len(data('conflicts'))==92 and all(r['changed_overlap']=='[]' for r in data('conflicts'))
 assert len(data('section'))==4 and len(data('lands'))==14
 for r in data('port'):
  if r['case']=='limits':assert float(r['acoustic'])<0 and float(r['copper'])>0 and float(r['paste_outer'])<0
 for q in ['outer','inner']:
  d=f('J08_READBACK')[q];assert d['verified'] and d['actual']==d['expected']
 print('REPRODUCED: 3 immutable PCB, 44 symbols, 52 wires, 13 rejects; ERC25 DRC53 opens812 parity159; 234 HOLD. 360 loads, 24 HF, 23 LF, one truncated rejected. F2 FAIL. NOT FOR FAB')
if __name__=='__main__':check()
