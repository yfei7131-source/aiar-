"""FreeCAD/OCC, actual HALO transforms. Source solids remain intact. No tessellation, no production exports."""
from j import *
import FreeCAD as A,Part
V=A.Vector
src0=P('mechanical/HALO.FCStd');assert blob(src0.read_bytes())==T['inputs'][src0.as_posix()]
doc=A.openDocument(str(src0.absolute()))
allitems={o.CandidateUID:o.Shape for o in doc.Objects if hasattr(o,'CandidateUID')}
assert len(allitems)==114 and all(t.isValid() for t in allitems.values())
study=A.newDocument('Mic12')
def add(k,q):
 t=study.addObject('Part::Feature',k);t.Label=k+' ISO NOT FOR FAB';t.Shape=q;assert q.isValid()
def vol(a,b):return round(a.common(b).Volume,8) if a.BoundBox.intersect(b.BoundBox) else 0
def hit(a,items):return {k:z for k,b in items.items() if (z:=vol(a,b))>1e-8}
out=[];pairs=[]
for i,sg,face,H in [(1,1,68.55,7.8),(2,-1,-68.4,7.4)]:
 s='R' if i==1 else 'L';b=f'PCB{i}';ref1='MK'+str(i);port='H_'+ref1+'_ACOUSTIC'
 p=next((I/'k12/ecad/kicad_project').glob(f'{b}*.kicad_pcb'));fps=fptexts(read(p));q=parse(fps[ref1]);u=parse(fps[port]);x,y=map(float,one(q,'at')[1:3]);xp,yp=map(float,one(u,'at')[1:3]);assert xp+1==x and yp==y and float(v(one(u,'pad'),'drill'))==.6
 Y=-17-x;Z=sg*(y-H/2);axis=V(sg,0,0);ap=-17-xp
 assert abs(face-(allitems[b].BoundBox.XMin if i==1 else allitems[b].BoundBox.XMax))<.001
 pcb=allitems[b];ux=V(face-.1*sg,ap,Z)
 drilled=pcb.cut(Part.makeCylinder(.30,1.1,ux,axis))
 add(b+'Drill',drilled)
 other={k:w for k,w in allitems.items() if k not in [b,b+':'+ref1]}
 keys=[k for k in other if 'FPC' in k or 'AXIS_' in k or 'HINGE' in k.upper() or 'PIVOT' in k.upper() or 'SHAFT' in k.upper()]
 for k in ['REF_A0_Temple_'+s+'_Inner_Cover','REF_Thermal_Skin_Liner_'+s]:
  if k in other:add(k,other[k])
 for case,L,B,H0,st,offset,e,hole,apd in [('nom',4,3,1,.07,0,0,.60,.25),('max',4.1,3.1,1.10,.12,.05,.075,.52,.30),('drillMax',4.1,3.1,1.10,.12,-.05,.075,.73,.30),('xyMax',4.1,3.1,1.10,.12,.05,.075*2**.5,.52,.30),('mirror',4.1,3.1,1.10,.12,2.,0,.60,.30)]:
  body=Part.makeBox(H0,L,B,V(face-sg*st-(H0 if sg>0 else 0),Y-L/2-(0 if case=='mirror' else offset),Z-B/2))
  ray=Part.makeCylinder(apd/2,3.8,V(face,ap-offset,Z),axis)
  gasket=Part.makeCylinder(1.10,.35,V(face+sg*.8,ap,Z),axis).cut(Part.makeCylinder(.38,.35,V(face+sg*.8,ap,Z),axis))
  test=pcb.cut(Part.makeCylinder(hole/2,1.1,V(face-.10*sg,ap+e,Z),axis))
  p0=hit(body,other);p1=hit(ray,other);p2=hit(gasket,other)
  p1['PCB_web']=vol(ray,test)
  if case=='nom':
   add(ref1,body);add('Ray'+s,ray);add('Boot'+s,gasket)
   for k in keys:pairs.append(dict(side=s,object=k,package_gap_mm=round(body.distToShape(other[k])[0],6),boot_gap_mm=round(gasket.distToShape(other[k])[0],6),package_intersection=vol(body,other[k]),boot_intersection=vol(gasket,other[k])))
  if case=='max':add('BodyLimit'+s,body)
  g=round(.66-hole/2-e,6);margin=round((hole-apd)/2-abs(offset)-e,6)
  out.append(dict(side=s,case=case,x=x,y=y,ap_y=ap,ap_z=Z,body_mm3=body.Volume,body_common_mm3=json.dumps(p0),ray_common_mm3=json.dumps(p1),gasket_common_mm3=json.dumps(p2),nominal_ID=1.32,hole=hole,port=apd,radial_margin=margin,hole_copper_mm=g,land_width=.165,geom_exit='FAIL' if p0 or sum(p1.values()) or p2 or g<.2 or margin<=0 else 'CONDITIONAL'))
  print(s,case,p0,p1,p2,g,margin,flush=True)
for k,t in allitems.items():
 if 'FPC' in k or 'AXIS_' in k or k=='PCB3':add(k,t)
study.recompute();dest=I/'cad';dest.mkdir(exist_ok=True)
model=W/'Mic12.FCStd';study.saveAs(str(model.absolute()));A.closeDocument(study.Name)
d=A.openDocument(str(model.absolute()));assert all(x.Shape.isValid() for x in d.Objects)
solid=Part.makeCompound([x.Shape for x in d.Objects]);solid.exportBrep(str((dest/'Study.brep').absolute()));ck=Part.read(str((dest/'Study.brep').absolute()));assert ck.isValid()
tab(J/'D_cad.csv',out);tab(J/'D_interfaces.csv',pairs)
# Native FreeCAD files use a ZIP container. Deliver editable XML/BRep streams, no nested archives.
for src,dirname in [(model,'Mic12'),(src0,'HALO')]:
 with zipfile.ZipFile(src) as z:
  assert not z.testzip()
  for name in z.namelist():
   assert not P(name).is_absolute() and '..' not in P(name).parts
   if not name.endswith('/'):put(dest/dirname/name,z.read(name))
dump(J/'D_OCC.json',dict(source=sha(src0.read_bytes()),transforms='PCB1/2: Y=-17-x, Z=sign*(y-height/2); normal through PCB sign*X',objects=len(allitems),reopened=len(d.Objects),v=A.Version()[:3],OCC=Part.OCC_VERSION,solid_count=len(ck.Solids),limits='measured none. Existing reference solids only, no connector flex/bend solution implied.'))
