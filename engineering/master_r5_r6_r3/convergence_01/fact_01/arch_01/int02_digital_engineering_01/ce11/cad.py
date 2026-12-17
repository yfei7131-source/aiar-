"""FreeCAD / OCC assembly recheck, subtract only a virtual bore in a new section model."""
from j import *
import FreeCAD as App,Part
V=App.Vector
source=P('mechanical/HALO.FCStd')
assert sha(source.read_bytes())==get('ce10/t05_cad_summary.json')['source_cad']['sha256']
q=App.openDocument(str(P('ce10/iso/MicSection10.FCStd').absolute()))
print('prior section',len(q.Objects),flush=True);assert all(o.Shape.isValid() for o in q.Objects if hasattr(o,'Shape'))
doc=App.openDocument(str(source.absolute()))
full={o.CandidateUID:o.Shape for o in doc.Objects if hasattr(o,'CandidateUID')}
assert len(full)==114 and all(s.isValid() for s in full.values())
d=App.newDocument('Section11')
def add(name,shape):
 a=d.addObject('Part::Feature',name);a.Label=name+' ISO ONLY';a.Shape=shape;assert a.Shape.isValid()
def volume(a,b):
 if not a.BoundBox.intersect(b.BoundBox):return 0.
 return round(a.common(b).Volume,8)
def contact(a,items):return {k:u for k,b in items.items() if (u:=volume(a,b))>1e-8}
results=[]
for i,sg,X,Y,Z in [(1,1,68.55,-45.5,-1.8),(2,-1,-68.4,-41.5,1.7)]:
 side='R' if i==1 else 'L';mic=f'PCB{i}:MK{i}'
 keys=['REF_A0_Temple_'+side+'_Inner_Cover','REF_Thermal_Skin_Liner_'+side]
 others={k:q for k,q in full.items() if k!=mic}
 near=min(sg*(X-(full[k].BoundBox.XMax if sg>0 else full[k].BoundBox.XMin)) for k in keys)
 print(side,len(others),near,[(k,str(full[k].BoundBox)) for k in keys])
 # Knowles p6 AP offset 1.75-0.981=0.769. Rotate land +90 relative to device view, Y=-17-x.
 # Offsets are sensitivity assumptions, not vendor or fab guarantees.
 axis=V(-sg,0,0);yc=Y+.769
 bore=Part.makeCylinder(.70,6,V(X,yc,Z),axis)
 cut={k:q.cut(bore) if k in keys else q for k,q in others.items()}
 for k in keys:
  add(k+'_BORE',cut[k]);print('bore removed',k,volume(full[k],bore))
 add('ReferencePCB'+side,full[f'PCB{i}']);add('BoreGauge'+side,bore)
 for name,st,h,l,w,dy,dz,rad in [('nominal',.07,.85,3.50,2.65,0,0,.25),('min_solder',.04,.75,3.4,2.55,0,0,.225),('max_solder',.12,.95,3.6,2.75,0,0,.275),('ecc_plus',.12,.95,3.6,2.75,.15,.15,.275),('ecc_minus',.12,.95,3.6,2.75,-.15,-.15,.275),('mirror',.12,.95,3.6,2.75,-1.538,0,.275),('blocked',.12,.95,3.6,2.75,0,0,.275)]:
  x=X-sg*st-(h if sg>0 else 0);pkg=Part.makeBox(h,l,w,V(x,Y-l/2+(dy if name.startswith('ecc') else 0),Z-w/2+dz))
  p=V(X-sg*(h+st),yc+dy,Z+dz);duct=Part.makeCylinder(rad,6-st-h,p,axis)
  chk=others if name=='blocked' else cut
  hp=contact(pkg,chk);hd=contact(duct,chk)
  if name=='max_solder':
   add('MaxPackage'+side,pkg);add('AcousticRay'+side,duct)
   clip=Part.makeBox(8,.20,9,V(min(X-6*sg,X)-1,yc-.1,Z-4.5))
   add('CrossSection'+side,Part.makeCompound([a.common(clip) for a in [pkg,*[cut[k] for k in keys],full[f'PCB{i}']] if volume(a,clip)>0]))
  margin=.70-rad-math.hypot(dy,dz)
  results.append(dict(side=side,mode=name,all_context=len(others),total_height=h+st,inner_clearance=round(near-h-st,5),port_radial_clearance=round(margin,6),package_collisions=json.dumps(hp),path_collisions=json.dumps(hd),solid_overlap_mm3=sum(hp.values())+sum(hd.values()),target='ZERO',verdict='FAIL' if hp or hd or margin<=0 or near<=h+st else 'CONDITIONAL_GEOMETRY_ONLY'))
  print(name,hp,hd)
d.recompute();target=I/'Section11.FCStd';d.saveAs(str(target.absolute()));App.closeDocument(d.Name)
c=App.openDocument(str(target.absolute()));assert all(o.Shape.isValid() for o in c.Objects)
tab(J/'E_section.csv',results);dump(J/'E_cad.json',dict(source_sha256=sha(source.read_bytes()),v=App.Version()[:3],OCC=Part.OCC_VERSION,valid_on_reload=len(c.Objects),sha256=sha(target.read_bytes()),context=list(full),blocked_by='M4 PCB placement, vendor DFM, gasket and acoustic response, PDM chain. Cover and liner bores are isolated hypotheses only. No original CAD modified.'))

