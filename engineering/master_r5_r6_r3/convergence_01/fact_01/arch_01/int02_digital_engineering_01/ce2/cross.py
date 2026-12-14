"""Read-only local V cross-check against archived results. No writes unless --record at the fixed parent."""
from core import *
import struct,lzma,gzip
def rows(n):return list(csv.DictReader((B/n).read_text(encoding='utf8').splitlines()))
def cross():
 z=obj('ce2/recovery.json')['cases'];index=obj('ce2/waves/index.json');sums={}
 assert len(index)==len(z)==8
 for k,spec in index.items():
  # Read four current byte planes independently from the decompressed XZ stream.
  b=lzma.decompress((B/f'waves/{k}.raw.bp.xz').read_bytes())
  h,x=b.split(b'Binary:\n',1);N=z[k]['points']
  assert len(x)==N*15*8 and b'No. Variables: 15' in h
  data=bytearray(len(x))
  for plane in range(120):data[plane::120]=x[plane*N:(plane+1)*N]
  assert sha(h+b'Binary:\n'+data)==spec['uncompressed']['sha256']
  peaks=[0]*4;minima=[math.inf]*4;maxima=[-math.inf]*4;tail=0;cnt=0
  t0=-1
  for t,a,b1,c,d in struct.iter_unpack('<5d80x',data):
   assert t>t0;t0=t
   currents=(a,b1,c,d)
   for j,v in enumerate(currents):
    if v>maxima[j]:maxima[j]=v
    if v<minima[j]:minima[j]=v
   if t>=spec['events_us'][-1][1]*1e-6:cnt+=1;tail=max(tail,abs(a),abs(b1),abs(c),abs(d))
  peaks=[max(-m,M)*1000 for m,M in zip(minima,maxima)]
  assert peaks==[q['absolute_mA'] for q in z[k]['branches'].values()] and max(peaks)>=10
  assert t0*1e6>=spec['events_us'][-1][1]+999.999 and cnt>0 and tail>=.01
  sums[k]=dict(mA=peaks,post_last_peak_mA=tail*1000,last_s=t0)
 # Direction, equality, observability negatives.
 H=[[1,1,0,0],[0,0,1,1]];M=obj('ce2/energy.json')['observations']['nonidentifiable_mA']
 f=lambda a:[sum(x*y for x,y in zip(row,a)) for row in H]
 accept=lambda a:max(map(abs,a))<10
 assert f(M[0])==f(M[1]) and accept(M[0]) and not any(map(accept,[M[1],[0,-10],[10,0],[1,11]]))
 assert not any(k['model_envelope_only']==False for k in obj('ce2/load_window.json')['preauthorized_pulse_study'])
 assert obj('ce2/energy.json')['models']['single_override']['strict_current_model_only']==False
 s=obj('ce2/slots.json')['slots'];x=obj('ce2/native.json')['parts']
 assert len(s)==4
 for k,r in s.items():
  uid=r['charger'][:5]
  assert float(x[uid+'R_ISET_'+k]['part'].split('k')[0])*1e3==r['ISET_ohm']
  assert float(x[uid+'R_VSET_'+k]['part'].split('k')[0])*1e3==r['VSET_ohm']
  assert 10<r['CC_mA'][0]<r['CC_mA'][2]<50
  for suffix,ovp in [('00',4275000),('03',4425000)]:
   q=r['PCM_screen'][suffix][1]
   vr=int(round(r['programmed_V']*1e6))
   assert (ovp-20000-vr*1008//1000)/1000==q['ovpmin_minus_regmax_mV']
   assert (ovp+20000-vr*992//1000)/1000==q['ovpmax_minus_regmin_mV']
  if k.endswith('R'):assert r['hold'] and r['PCM_screen']['00'][1]['ovpmax_minus_regmin_mV']==-20.2
 assert len(rows('contact84.csv'))==84 and len(rows('GPIO.csv'))==57 and len(rows('drivers.csv'))==16
 g=rows('GPIO.csv')
 assert {r['gpio'] for r in g if r['category']=='REVIEW_ONLY'}=={'36','37'}
 L=obj('ce2/ICD.json')
 assert not L['capture'] and len(L['delta_pads'])==50
 for r in rows('privacy.csv'):
  if r['counterexample']=='True':assert r['fault'] in ('both_weld_common','clock_pin_backfeed')
 assert len(rows('identity.csv'))==19 and len(rows('UID.csv'))==383 and len(rows('BOM.csv'))==367 and sum(int(x['quantity']) for x in rows('quote_input.csv'))==357
 assert all(r['procurement']=='HOLD' for r in rows('BOM.csv') if r['assembly'].startswith('MOUNTED'))
 stats=obj('ce2/native.json')['statistics']
 fields='footprints symbols netlist_nodes logical_pins physical_numbered segment_count vias unconnected parity'.split()
 totals={f:sum(q[f] for q in stats.values()) for f in fields}
 assert list(totals.values())==[338,336,1051,1125,1139,98,0,812,0]
 assert len(rows('apertures.csv'))==10 and all(v==.06 for v in stats['PCB1']['skin'].values())
 for i,t in enumerate(stats.values(),1):
  assert info(board(i).read_bytes())['sha256']==obj('ce2/ki/pcbnew.json')[str(i)]['sha256']
  assert t['island_membership_preserved'] and t['unconnected']==len(obj(f'ce2/ki/final{i}.json')['unconnected_items'])
  assert 'PWR_FLAG' not in board(i,'kicad_sch').read_text(encoding='utf8')
 c=obj('ce2/assembly.json')
 assert c['assembly']==info((D/'mechanical/HALO.FCStd').read_bytes()) and c['probe_step']==info((B/'Interface_gauges.step').read_bytes())
 with zipfile.ZipFile(D/'mechanical/HALO.FCStd') as fs:assert fs.testzip() is None
 assert any(r['overlaps'] for r in c['frames']) and all(q['board_intrusion_mm3']==0 for q in c['bends'])
 assert obj('ce2/FACT.json')['actual_cash']==U
 evidence=[]
 for file in sorted((B/'log').glob('*.json')):
  w=json.loads(file.read_bytes())
  if file.stem.startswith('od_') or 'ngspice' in w['argv']:category='P0'
  else:category='P1'
  evidence.append(dict(log=file.name,start=w['start'],rc=w['rc'],elapsed_s=w['elapsed_s'],task_priority=category))
 t=sum(q['elapsed_s']for q in evidence);share={p:sum(q['elapsed_s']for q in evidence if q['task_priority']==p) for p in ['P0','P1','P2','P3']}
 result=dict(task=task,version=version,independent_central=False,verdict='FAIL / REWORK_SCOPED',formal_defects_closed=0,source='V cross.py and ce2/acceptance.csv',totals=totals,peaks=sums,branch_observability_negative=M,preserved=dict(legacy=16,DG01=8,CE02_replay=8,increment_distinct_failures_claimed=False),tool_elapsed_s=share,tool_s=t,tool_share_pct={k:100*x/t for k,x in share.items()},resource_scope='Only native subprocess wall seconds including failed attempts. P0 simulation, P1 other native execution and checks. P2 and P3 outside this sampling frame. All-task resource proportions, rework time, repetition proportions, unit productivity and full telemetry UNKNOWN. No independence claim.',direct_reuse='T0 inputs checked as fixed dependencies; no full historical revalidation. Full reusable universe UNKNOWN.',evidence=evidence,formal_routing_authorized=False,gate='SNAP-1 BLOCKED / FINAL NOT_GENERATED / NOT FOR FAB')
 print(totals,t,share)
 if '--record' in sys.argv:
  check();record('V.json',result)
 else:assert obj('ce2/V.json')==result
if __name__=='__main__':cross()
