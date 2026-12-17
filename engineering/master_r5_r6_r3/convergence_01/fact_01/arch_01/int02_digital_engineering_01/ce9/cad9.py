from base9 import *
from cad_ref import App,Part,bbox
V=App.Vector
doc=App.openDocument(str(D/'mechanical/HALO.FCStd'))
s={o.CandidateUID:o.Shape for o in doc.Objects if hasattr(o,'CandidateUID')}
def common(a,b):
 if not a.BoundBox.intersect(b.BoundBox):return 0.
 return round(a.common(b).Volume,7)
def hits(a,others):return {k:v for k,q in others.items() if (v:=common(a,q))>0}
def save(d,path):
 d.recompute();n=len(d.Objects);assert all(t.Shape.isValid() and t.Shape.Volume>0 for t in d.Objects)
 p=str(B/('iso/'+path+'.FCStd'));d.saveAs(p);App.closeDocument(d.Name)
 z=App.openDocument(p);assert len(z.Objects)==n and all(t.Shape.isValid()for t in z.Objects)
 App.closeDocument(z.Name)
def reconcile():
 t=[];stats={}
 for case in ('standard','compact'):
  f=D/f'ce8/iso/{case}.FCStd';d=App.openDocument(str(f));assert blob(f.read_bytes())==blob(old(rel(f))) if os.name=='nt' else True
  records=[r for r in rows('ce8/assembly.csv')if r['case']==case]
  gauges={r['tag']:d.getObject('Test'+r['tag']).Shape for r in records}
  caps={k:v for k,v in gauges.items()if any(r['tag']==k and r['kind']=='local' for r in records)}
  assert len(caps)==11
  for r in records:
   k=r['tag'];q=gauges[k];assert q.isValid() and abs(q.Volume-float(r['volume']))<1e-6
   oldhits=ast.literal_eval(r['nominal']);err=[]
   for ident,v0 in oldhits.items():
    ref=gauges[ident[3:]] if ident.startswith('E2_')else s[ident]
    if abs(common(q,ref)-v0)>1e-5:err.append(ident)
   pair=next(h for h in rows('ce8/assembly.csv')if h['case']!=case and h['tag']==k)
   v=ast.literal_eval(pair['nominal']);local=k in caps
   h2=hits(q,{j:u for j,u in caps.items()if j!=k})if local else {}
   t.append(dict(case=case,tag=k,board=r['board'],kind=r['kind'],parent_shape_sha256=sha(q.exportBrepToString().encode()),nominal=oldhits,tol=r['tol'],changed_overlap=err,old_set_minus_other_case=sorted(set(oldhits)-set(v)),other_minus_current=sorted(set(v)-set(oldhits)),state_vs_other=[bool(oldhits),bool(v)],xy=r['XY_fail'],caps_only_pair_mm3=h2,legacy_caps_only_mm3={a:b for a,b in oldhits.items() if not a.startswith('E2_')}if local else 'NA',result='HOLD; both sets. F2 new macros unplaced'))
  stats[case]=dict(count=len(records),legacy_blob=blob(f.read_bytes()),positive=sum(bool(ast.literal_eval(r['nominal'])) for r in records),tol=sum(bool(ast.literal_eval(r['tol'])) for r in records),local_pair_check=len(caps),legacy_only_with_local=sum(bool(r['legacy_caps_only_mm3'] or r['caps_only_pair_mm3'])for r in t if r['case']==case and r['kind']=='local'))
  App.closeDocument(d.Name)
 tab('conflicts.csv',t);assert len(t)==92 and not any(r['changed_overlap'] for r in t)
 return stats
def sections(check=False):
 a=[];d=App.newDocument('MIC_ECN09')
 def shape(key,g):
  f=d.addObject('Part::Feature',key);f.Label=key+' / HOLD';f.Shape=g
 for i,sg,X,x,y in [(1,1,69.35,35.9,2.1),(2,-1,-69.2,24.5,2.0)]:
  hand='R' if sg>0 else 'L';Y=-17-x;Z=sg*(y-(3.9 if sg>0 else 3.7));axis=V(sg,0,0)
  def box(dx,dy,dz,start):
   return Part.makeBox(dx,dy,dz,V(X+sg*start-dx*(sg<0),Y-dy/2,Z-dz/2))
  def cyl(r,l,t):return Part.makeCylinder(r,l,V(X+sg*t,Y+1,Z),axis)
  def ann(r1,r2,l,t):return cyl(r2,l,t).cut(cyl(r1,l+.02,t-.01))
  apg=s['REF_Thermal_APG_Spreader_'+hand];wall=s['REF_A0_Temple_'+hand+'_Outer_Body']
  mic='PCB'+str(i)+':MK'+str(i);print(mic, mic in s,flush=True)
  other={k:q for k,q in s.items()if not k.startswith(('CE02','EA0')) and k not in (mic,'PCB'+str(i))}
  duct=cyl(.35,2.2,-3.0);seal=ann(.45,.85,.3,-1.10)
  for mode,l,w,h,st in [('nom',4,3,1,.07),('worst',4.2,3.2,1.1,.12)]:
   g=box(h,l,w,st);front=box(3,l,w,0).common(wall).BoundBox
   a.append(dict(mic=mic,mode=mode,outer_X=X,center_Y=Y,aperture_Y=Y+1,center_Z=Z,apg_separation_mm=apg.distToShape(g)[0],shell_separation_mm=wall.distToShape(g)[0],signed_APG_mm=sg*((apg.BoundBox.XMin if sg==1 else apg.BoundBox.XMax)-X)-h-st,signed_shell_mm=sg*((front.XMin if sg==1 else front.XMax)-X)-h-st,collisions_mm3=hits(g,other),duct_swept_2p2_mm3=hits(duct,other),gasket_mm3=hits(seal,other),frozen_native_bbox=bbox(s[mic]) if mic in s else 'MISSING; injected package gauge only',pcb_bbox=bbox(s['PCB'+str(i)]),status='HOLD, inlet to ambient and stack not approved'))
  # Physical half section with material volumes on retained (+Z) side, no changes to source solids.
  cut=Part.makeBox(7,5,1.8,V(X-3.5,Y-2.5,Z))
  for label,o in [('PCB',box(.8,4.6,3.35,-.8).cut(cyl(.35,.84,-.82))),('GND4',ann(.525,.825,.07,0)),('Mic',box(1,4,3,.07).cut(cyl(.125,.3,.02))),('Gasket',seal),('APG',apg),('Wall',wall),('DuctGauge',duct)]:
   print(label,flush=True);r=o.common(cut)
   if not r.isNull() and r.Volume>1e-7:shape(hand+label,r)
  p=d.addObject('Part::Cylinder',hand+'WorstBore')
  p.Radius=.375;p.Height=.8;p.Placement=App.Placement(V(X-.8*sg,Y+6,Z),App.Rotation(V(0,0,1),axis));p.Label=hand+' max bore gauge / separate from section'
 if check:App.closeDocument(d.Name)
 else:save(d,'MicSection09')
 tab('section.csv',a)
assert all(q.isValid() for q in s.values())
check=(B/'iso/MicSection09.FCStd').exists()
stat=read('cad.json')['reconciliation'] if check else reconcile();print(stat,flush=True);sections(check);put('cad.json',dict(reconciliation=stat,version=App.Version()[:3],OCC=Part.OCC_VERSION,native=len(s),CAD=info((D/'mechanical/HALO.FCStd').read_bytes()),sections='HOLD / sectioned study only'))

