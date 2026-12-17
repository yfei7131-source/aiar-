"""FreeCAD OCC 1.1.3, in the existing assembly only. Trial section, no signed transforms."""
from base3 import *
from cad_ref import App,Part,bbox
V=App.Vector
old=obj('checks/assembly.json')
file=D/'mechanical/HALO.FCStd';work=tmp/'section.FCStd'
anchor=obj('ce2/assembly.json')['assembly'];assert info(file.read_bytes())==anchor
orig=obj('ce2/native.json')['mechanical'];dg=obj('checks/reference_cad.json')
i,j=orig['PCB1']['drills'][0]['xy']
x0,y0,z0=68.55,-17-i,j-3.9
target=next(t['box']for t in dg['old']if t['label']=='CTX_H_MK1_ACOUSTIC_BORE_0p90')
assert abs((target[1]+target[4])/2-y0)<1e-6
z1=(target[2]+target[5])/2
def inspect(d):return {o.CandidateUID:o for o in d.Objects if hasattr(o,'CandidateUID')}
def model():
 d=App.openDocument(str(file));aa=inspect(d)
 assert len(aa)==107 and abs(z1-z0-3.60)<1e-6
 d.Label='HALO    /    A0    •    EA03 DIGITAL SECTION    /    NOT FOR FAB'
 for k,o in aa.items():
  o.CandidateVersion=version
  if k in orig:o.BoardSHA256=sha(board(int(k[-1])).read_bytes())
 g=d.addObject('App::DocumentObjectGroup','VentTrial');g.Label='EA03   /   Right mic • unsigned clearance trial'
 p=d.addObject('App::VarSet','VentDims');g.addObject(p)
 for k,m in [('Depth',.56),('Wall',.14),('Duct',1.10),('ExitRadius',.45),('Seal',.20)]:
  p.addProperty('App::PropertyLength',k,'Trial');setattr(p,k,m)
 def create(tp,k):
  o=d.addObject('Part::'+tp,'EA03'+k);g.addObject(o)
  o.Label='Section  /  '+k
  return o
 def box(k,ext):
  o=create('Box',k)
  o.setExpression('Length','VentDims.Depth' if ext else 'VentDims.Depth - VentDims.Wall + 0.01 mm')
  q='VentDims.Duct + 2 * VentDims.Seal' if ext else 'VentDims.Duct'
  o.setExpression('Width',q);o.setExpression('Height',q+' + 3.6 mm')
  o.setExpression('Placement.Base.x',f'{x0} mm - VentDims.Depth'+('' if ext else ' + VentDims.Wall'))
  o.setExpression('Placement.Base.y',f'{y0} mm - ({q}) / 2')
  o.setExpression('Placement.Base.z',f'{z0} mm - ({q}) / 2')
  return o
 ext=box('Gasket',True);slot=box('AirChannel',False)
 out0=create('Cylinder','Outlet')
 out0.Placement=App.Placement(V(0,y0,z1),App.Rotation(V(0,0,1),V(1,0,0)))
 out0.setExpression('Placement.Base.x',f'{x0} mm - VentDims.Depth - 0.01 mm')
 out0.setExpression('Radius','VentDims.ExitRadius');out0.setExpression('Height','VentDims.Wall + 0.02 mm')
 cut=create('Cut','Channel');cut.Base=ext;cut.Tool=slot
 end=create('Cut','AcousticGuide');end.Base=cut;end.Tool=out0
 for x in [ext,slot,cut,out0]:x.Visibility=False
 for k,val in [('CandidateUID','EA03_VENT_TRIAL'),('CandidateVersion',version),('Status','Rigid clearance gauge only. FPC exit, microphone housing, seal and acoustic response unqualified.')]:
  end.addProperty('App::PropertyString',k,'Trace');setattr(end,k,val)
 d.recompute()
 assert end.Shape.isValid() and len(end.Shape.Solids)==1 and abs(end.Shape.Volume-(.56*1.5*5.1-.42*1.1*4.7-.14*math.pi*.45**2))<1e-6
 assert not work.exists()
 d.saveAs(str(work));App.closeDocument(d.Name)
def check_back():
 d=App.openDocument(str(work));d.recompute();aa=inspect(d)
 assert len(aa)==108 and all(q.Shape.isValid() and q.CandidateVersion==version for q in aa.values())
 for k in orig:assert aa[k].BoardSHA256==sha(board(int(k[-1])).read_bytes())
 s={k:a.Shape for k,a in aa.items()};scene={k:s[k] for k in old['CAD']}
 assert all(bbox(sh)==old['CAD'][k]['box']for k,sh in scene.items())
 fpc=scene['REF_TAIL_FPC_10P_R'];ant=scene['PCB1:ANT1'];wall=scene['REF_A0_Temple_R_Outer_Body']
 g=aa['EA03_VENT_TRIAL'];step=B/'AcousticSection.step'
 g.Shape.exportStep(str(step));r=Part.read(str(step));assert len(r.Solids)==1 and r.isValid() and abs(r.Volume-g.Shape.Volume)<1e-6
 length=68.55-67.85
 study=[]
 for depth in [.47,.56,.60,.70,.75]:
  d.VentDims.Depth=depth;d.recompute();sh=g.Shape
  assert sh.isValid() and len(sh.Solids)==1
  vol={k:t.common(sh).Volume for k,t in scene.items() if t.BoundBox.intersect(sh.BoundBox)}
  study.append(dict(depth_mm=depth,volume_mm3=sh.Volume,area_mm2=(depth-.14)*1.10,nominal_gap_mm=sh.distToShape(fpc)[0],signed_at_stack_0p15_mm=length-depth-.15,interferences_mm3={k:v for k,v in vol.items()if v>1e-6}))
 d.VentDims.Depth=.56;d.recompute()
 # Axial outlet projection continues across the tail FPC, independent of cavity optimisation.
 outlet=Part.makeCylinder(.45,2.25,V(65.60,y0,z1),V(1,0,0))
 shadow=outlet.common(fpc).Volume/2.25
 axial=[]
 for bias in [-.10,0,.10]:
  q=fpc.copy();q.translate(V(0,0,bias));axial.append([bias,outlet.common(q).Volume/outlet.Volume])
 assert 0<shadow<math.pi*.45**2 and study[1]['nominal_gap_mm']>.139 and study[-1]['interferences_mm3']
 hinge=[]
 for h,pcb,m in [('R','PCB1',1),('L','PCB2',-1)]:
  c=s['CE02_'+h+'_HINGE'];a=V(m*(68.2 if h=='R' else 68.05),-13.4,0)
  for theta in [-5,-2,0,2,5]:
   q=c.copy();q.rotate(a,V(0,0,1),theta*m)
   def hit(v):return [q.distToShape(v)[0],q.common(v).Volume]
   hinge.append(dict(side=h,assumed_axis_xyz=list(a),angle=theta*m,PCB_gap_mm_volume_mm3=hit(s[pcb]),shell=hit(scene['REF_A0_Temple_'+h+'_Outer_Body']),brow_end_gap_volume=hit(scene['REF_BROW_FPC_2L'])))
 antenna=[]
 for shift in [0,-.1,-.2,-.25,-.3]:
  q=ant.copy();q.translate(V(shift,0,0))
  antenna.append([shift,q.common(wall).Volume,q.distToShape(wall)[0],q.common(scene['PCB1']).Volume])
 assert abs(antenna[0][1]-1.224)<1e-6
 App.closeDocument(d.Name)
 du=dict(version=version,sha_parent=anchor['sha256'],assembly=info(work.read_bytes()),uid_shapes=108,unchanged_preexisting_bounds=len(scene),section=info(step.read_bytes()),trial_Gasket_depth=.56,source_xyz=[x0,y0,z0],exit_xyz=[x0-.56,y0,z1],designs=study,projected_FPC_blockage_area_mm2=shadow,offset_mm_vs_blocked_fraction=axial,antenna_inboard_shift_wall_volume_gap_board_volume=antenna,hinge=hinge,limits='No external geometry change. Offset guide and outlet line-of-sight cross-section only. Existing reference bore, assumed inner path. No microphone collision guarantee, sound attenuation, gasket compression or waterproofing data. 0.15 mm combined tolerance challenge is hypothetical. Inboard translation of ANT alone checks displaced volume, not a valid placement. Tangent flex treated as rigid about a trial axis at shell nose. Brow separation invalidates any inference of dynamic fit. CE02 alternative inversion and clearance counterexamples stand.')
 assert info(file.read_bytes())==anchor
 out(rel(file),work.read_bytes());record('section.json',du)
 print('OCC',study[1],axial,antenna,flush=True)
if __name__=='__main__':
 if not work.exists():model()
 check_back()

