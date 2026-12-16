from base8 import *
from cad_ref import App,Part,bbox
doc=App.openDocument(str(D/'mechanical/HALO.FCStd'))
m={q.CandidateUID:q for q in doc.Objects if hasattr(q,'CandidateUID')}
s={k:q.Shape for k,q in m.items()}
for i in (1,2,3):
 assert m[f'PCB{i}'].BoardSHA256==read('allowlist.json')['boards'][rel(board(i))]['sha256']
assert all(q.isValid()for q in s.values())
V=App.Vector
def overlap(q,o):
 a=q.BoundBox;b=o.BoundBox
 if not a.intersect(b):return 0.
 return round(q.common(o).Volume,7)
def evaluate(name):
 d=App.newDocument(name)
 for key,vv in s.items():
  if key.startswith('EA')or key.startswith('CE02'):continue
  t=d.addObject('Part::Feature','Legacy');t.Label=key;t.Shape=vv
 a=[];prior={}
 for r in rows('ce8/envelopes.csv'):
  if r['case']!=name:continue
  i=int(r['board']);hand='R' if i==1 else'L';sg=1 if i==1 else -1
  x,y,l,w,h=[float(r[k])for k in ('x','y','L','W','H')]
  X=69.35 if i==1 else -69.2;Y=-17-x;Z=sg*(y-(3.9 if i==1 else 3.7))
  pos=V(X-(h if i==2 else 0),Y-l/2,Z-w/2)
  f=d.addObject('Part::Box','Test'+r['tag']);f.Length=h;f.Width=l;f.Height=w
  f.Placement=App.Placement(pos,App.Rotation());f.Label='HOLD '+r['tag']
  f.addProperty('App::PropertyString','Purpose');f.Purpose='ASSEMBLY GAUGE ONLY. CONFLICT. NO BOARD UPDATE.'
  q=Part.makeBox(h,l,w,pos)
  film=s['REF_Thermal_APG_Spreader_'+hand];shell=s['REF_A0_Temple_'+hand+'_Outer_Body']
  loose=Part.makeBox(h+.15,l+.2,w+.2,pos+V(-.15 if i==2 else 0,-.1,-.1))
  def collisions(q0):
   rr={}
   for k,o in {**s,**prior}.items():
    if k in ['PCB1','PCB2','PCB3']or k.startswith(('CE02','EA0')):continue
    v0=overlap(q0,o)
    if v0>0:rr[k]=v0
   return rr
  a.append(dict(case=name,board=i,tag=r['tag'],kind=r['kind'],nom_xyz=[X,Y,Z],h=h,volume=q.Volume,APG_gap=q.distToShape(film)[0],wall_gap=q.distToShape(shell)[0],APG_volume=overlap(q,film),shell_volume=overlap(q,shell),APG_tol=overlap(loose,film),wall_tol=overlap(loose,shell),nominal=collisions(q),tol=collisions(loose),XY_fail=r['fit'],decision='HOLD'))
  prior['E2_'+r['tag']]=q
 d.recompute();N=len(d.Objects)
 target=str(B/('iso/'+name+'.FCStd'))
 d.saveAs(target);App.closeDocument(d.Name);z=App.openDocument(target)
 assert len(z.Objects)==N and all(q.Shape.isValid()for q in z.Objects)
 assert len(a)==46 and all(abs(z.getObject('Test'+r['tag']).Shape.Volume-r['volume'])<1e-6 for r in a)
 App.closeDocument(z.Name)
 print(name,N,len(a),sum(bool(t['nominal'])for t in a),sum(bool(t['tol'])for t in a))
 return a
a=evaluate('standard')+evaluate('compact')
tab('assembly.csv',a);put('cad.json',dict(native=len(s),App=App.Version()[:3],OCC=Part.OCC_VERSION,before=read('allowlist.json')['boards'],changed=read('facts.json')['boards'],v_P_mm3=[s['PCB'+str(i)].Volume for i in (1,2,3)],note='P bodies only. SWAP OCCUPANCY TEST. No approval of P board bindings or side contacts. XY PAD corrections do not move package envelopes.',antenna_overlap_mm3=overlap(s['PCB1:ANT1'],s['REF_A0_Temple_R_Outer_Body'])))
