"""Affected data only. Confirm KiCad pad geometry invariance and propagate both board hashes."""
from ed import *
if len(sys.argv)>1 and sys.argv[1]=='cad':
 from assembly import App,path,check,bbox,cfg
 d=App.openDocument(str(path))
 for o in d.Objects:
  if o.CandidateUID in cfg['mechanical']:
   o.BoardSHA256=cfg['mechanical'][o.CandidateUID]['native_sha256']
 d.recompute();q=D/'delivery'/('linked_'+sha((D/'NATIVE.json').read_bytes())[:12]+'.FCStd')
 if not q.exists():d.saveAs(str(q))
 App.closeDocument(d.Name)
 d=App.openDocument(str(q));d.recompute()
 old=obj('checks/assembly.json')
 for t in d.Objects:
  if t.CandidateUID in cfg['mechanical']:assert t.BoardSHA256==cfg['mechanical'][t.CandidateUID]['native_sha256']
  assert old['CAD'][t.CandidateUID]['box']==bbox(t.Shape)
 App.closeDocument(d.Name)
 assert path.resolve().parent==D/'mechanical' and not path.is_symlink() and not q.is_symlink()
 q.replace(path);check()
 a=obj('checks/assembly.json')
 assert all(old[x]==a[x] for x in ['CAD','near_0p30_mm','intersection_mm3','bore_registration','step_count'])
 print('CAD and contact geometry unchanged. STEP unchanged',a['files']['HALO_screen.step']==old['files']['HALO_screen.step'])
else:
 guard()
 info=obj('LAND_FRAME_DELTA.json');p='checks/pcbnew.json'
 old=obj(p);prior=sha((D/p).read_bytes())
 run('P1_reopen',linux('/usr/bin/python3','-B','native.py'))
 new=obj(p);counts=Counter()
 for i,x in old.items():
  y=new[i]
  if i not in info['files']:assert x==y
  else:assert x['source_sha256']==info['files'][i]['before'] and y['source_sha256']==info['files'][i]['after']
  for k in ['layers','tracks','thickness','connected_new']:assert x[k]==y[k]
  assert set(x['parts'])==set(y['parts'])
  for r,b in x['parts'].items():
   c=y['parts'][r]
   assert b['value']==c['value'] and b['lib']==c['lib'] and len(b['pads'])==len(c['pads'])
   for u,v in zip(b['pads'],c['pads']):
    assert u[:6]==v[:6] and (u[6]-v[6])%180==0 and u[7:]==v[7:],(r,u,v)
    counts['all_pads_including_paste_and_npth']+=1
    if u[6]!=v[6]:counts['rotated_180']+=1
  if i=='3':continue
  dr=obj(f'checks/orient{i}_drc.json');a=obj(f'checks/final{i}_drc.json')
  assert not dr['schematic_parity'] and len(dr['unconnected_items'])==len(a['unconnected_items'])
  remaining={'PCB'+i+':'+z['items'][0]['description'].removeprefix('Footprint ')for z in dr['violations']if z['type']=='lib_footprint_mismatch'}
  assert remaining=={k for k in info['held'] if k.startswith('PCB'+i+':')}
  def issues(q):return Counter((r['type'],tuple(sorted(t['uuid']for t in r['items']))) for r in q['violations'] if r['type']!='lib_footprint_mismatch')
  assert issues(a)==issues(dr)
 print('KiCad native readback',counts,prior,sha((D/p).read_bytes()))
 dump('checks/frame_invariance.json',dict(counts=counts,prior_native=prior,current_native=sha((D/p).read_bytes()),normalization='180 degrees only. All pads and routing connectivity preserved.',same_other_DRC_types_and_UUID_pairs=True))
 before=obj('NATIVE.json')
 run('V_remap',['python','-B','joint.py'])
 after=obj('NATIVE.json')
 for name,b in before['parts'].items():
  if name in info['changes']:
   c=info['changes'][name]
   assert b['at'][:2]==c['origin'] and (b['at']+[0])[2]==c['before']
   b['at']=[*c['origin'],c['after']]
  assert b==after['parts'][name]
 run('P1_relink',linux(F+'/bin/python','-B','rebind.py','cad',cad=True))
 run('P1_dfm_link',['python','-B','dfm.py'])
 run('V_link',['python','-B','validate.py','--record'])
