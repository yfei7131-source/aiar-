"""Native stage insert in ME02 coordinate frame. Right-side handedness test only, never a production assembly."""
from cad_ref import *
from itertools import combinations
A=App.Vector
cfg=obj('NATIVE.json');bodies=obj('FACT_COST.json')['bodies'];ref=obj('checks/reference_cad.json')
P=D/'mechanical';P.mkdir(exist_ok=True)
path=P/'HALO.FCStd';step=P/'HALO_screen.step'
# Positive x of board toward tail, z toward outside. Native board Y down. Cross(x,y) = -outward.
datum={'PCB1':(68.55,-17,3.9,1),'PCB2':(-68.4,-17,3.7,-1),'PCB3':(67.6,-81,3.7,1)}
def xyz(p,u,v,z=0):
 x,y,h,s=datum[p];return A(x+s*z,y-u,s*(v-h))
def plate(p,s):
 edges=[];vec=lambda q:xyz(p,*q)
 for r in s['edges']:
  a,b=vec(r['start']),vec(r['end'])
  edges.append(Part.Arc(a,vec(r['mid']),b).toShape() if r['mid'] else Part.makeLine(a,b))
 chains=Part.sortEdges(edges);assert len(chains)==1
 w=Part.Wire(chains[0]);assert w.isClosed()
 sh=Part.Face(w).extrude(A(s['thickness']*datum[p][3],0,0));initial=sh.Volume;removed=0
 for r in s['drills']:
  a,b=r['xy'];h=r['drill'];r0=float(h[-2] if len(h)>1 else h[0])/2
  ll=float(h[-1])-2*r0
  assert r['angle']==0 and ll>=0
  x=min(xyz(p,a,b).x,xyz(p,a,b,s['thickness']).x)-.1
  u=xyz(p,a,b);z=u.z
  cyl=lambda center:Part.makeCylinder(r0,s['thickness']+.2,A(x,u.y,center),A(1,0,0))
  tool=cyl(z)
  if ll:tool=cyl(z-ll/2).fuse(cyl(z+ll/2)).fuse(Part.makeBox(s['thickness']+.2,2*r0,ll,A(x,u.y-r0,z-ll/2)))
  removed+=s['thickness']*(math.pi*r0*r0+2*r0*ll);sh=sh.cut(tool).removeSplitter()
 assert abs(initial-sh.Volume-removed)<1e-5 and sh.isValid() and len(sh.Solids)==1
 return sh
def tag(t,k):
 t.Label=k;t.addProperty('App::PropertyString','CandidateUID','Trace');t.CandidateUID=k
 t.addProperty('App::PropertyString','CandidateVersion','Trace');t.CandidateVersion=version
def create():
 d=App.newDocument('HALO_DG01');d.Label='OD367 partial | handedness test | NOT FOR FAB'
 old=App.openDocument(str(D/'delivery/master.FCStd'))
 # Reuse only fixed context, no old PCB packages and no invalid hinge solids.
 for ob in old.Objects:
  if ob.Label.startswith(('A0_Temple_','Thermal_APG','Thermal_Skin','BROW_FPC_','TAIL_FPC_','L_QR_FPC_')):
   assert ob.Shape.isValid()
   t=d.addObject('Part::Feature','Context');tag(t,'REF_'+ob.Label);t.Shape=ob.Shape.copy()
 App.closeDocument(old.Name)
 for p,frame in cfg['mechanical'].items():
  t=d.addObject('Part::Feature','EdgeCuts');tag(t,p);t.Shape=plate(p,frame)
  t.addProperty('App::PropertyString','BoardSHA256','Trace');t.BoardSHA256=frame['native_sha256']
 for k,g in bodies.items():
  p=k.split(':')[0];q=cfg['parts'][k];u,v,ang=(q['at']+[0])[:3]
  assert ang%90==0
  w,h,z=g['mm']
  if ang%180:w,h=h,w
  cen=xyz(p,u,v,(.8+z/2) if q['side']=='F.Cu' else -z/2)
  t=d.addObject('Part::Box','Body');tag(t,k)
  t.Length=z;t.Width=w;t.Height=h;t.Placement=App.Placement(cen-A(z/2,w/2,h/2),App.Rotation())
  t.addProperty('App::PropertyString','Package','Trace');t.Package=g['mpn']
 d.recompute();assert len(d.Objects)>25
 d.saveAs(str(path));App.closeDocument(d.Name)
def check():
 d=App.openDocument(str(path));d.recompute()
 objs={o.CandidateUID:o.Shape for o in d.Objects}
 assert len(objs)==len(d.Objects) and all(o.CandidateVersion==version for o in d.Objects)
 assert all(x.isValid() and len(x.Solids)>0 for x in objs.values())
 assert set(k for k in objs if not k.startswith('REF_'))==set(datum)|set(bodies)
 specs={k:dict(box=bbox(x),volume_mm3=x.Volume,solids=len(x.Solids)) for k,x in objs.items()}
 close=[];paired=0
 for (a,x),(b,y) in combinations(sorted(objs.items()),2):
  if a.startswith('REF_') and b.startswith('REF_'):continue
  if a[:4]==b[:4] and len(a)==4:continue
  if (a.startswith('PCB2') and b.startswith('PCB1')) or (b.startswith('PCB2') and a.startswith('PCB1')):continue
  paired+=1
  if not x.BoundBox.intersect(y.BoundBox) and x.BoundBox.Center.distanceToPoint(y.BoundBox.Center)>x.BoundBox.DiagonalLength/2+y.BoundBox.DiagonalLength/2+1:continue
  sep=x.distToShape(y)[0]
  if sep<.3:
   common=x.common(y).Volume if x.BoundBox.intersect(y.BoundBox) else 0
   close.append((a,b,round(sep,6),round(common,7)))
 bores=[]
 for i in [1,2]:
  p='PCB'+str(i);xy=cfg['mechanical'][p]['drills'][0]['xy']
  v=xyz(p,*xy);lab=f'CTX_H_MK{i}_ACOUSTIC_BORE_0p90'
  b=next(r['box']for r in ref['old'] if r['label']==lab)
  bores.append(dict(pcb=p,new_yz=[v.y,v.z],historical_yz=[(b[1]+b[4])/2,(b[2]+b[5])/2],axis_delta_mm=math.hypot(v.y-(b[1]+b[4])/2,v.z-(b[2]+b[5])/2)))
 pack=[v for k,v in objs.items() if not k.startswith('REF_')]
 if not step.exists():Part.makeCompound(pack).exportStep(str(step))
 a=Part.read(str(step));vol=sum(t.Volume for t in pack)
 assert len(a.Solids)==len(pack) and a.isValid() and abs(a.Volume-vol)<1e-4
 data=dict(version=version,files={q.name:sha(q.read_bytes())for q in (path,step)},CAD=specs,step_count=len(a.Solids),volume_delta_mm3=a.Volume-vol,screened_pairs=paired,near_0p30_mm=close,intersection_mm3=[t for t in close if t[-1]>1e-6],bore_registration=bores,transform=datum,body_count=len(bodies),scope='Nominal retained ME02 datum. u toward tail, v down, +normal out. Historical right datum +outward, -Y, -Z mapping reverses handedness. Evaluate proper orientation with v toward +Z only on right. No keyed mating or signed flex transform. STEP boards + partial envelopes only, FCStd also holds fixed context. Excludes solder, tape, swelling, bend and true body profiles. No mass/skin or physical clearance credit.',invalid_fixed_shapes={k:[s['label'] for s in v if not s['valid']] for k,v in ref.items()})
 print('objects',len(objs),'intersections',len(data['intersection_mm3']),bores)
 dump('checks/assembly.json',data)
 App.closeDocument(d.Name)
if __name__=='__main__':
 if not path.exists():create()
 check()
