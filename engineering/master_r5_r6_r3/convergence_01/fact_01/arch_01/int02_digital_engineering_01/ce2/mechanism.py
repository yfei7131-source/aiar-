"""FreeCAD OCC incremental edit and independent section probes. FreeCAD Python in WSL."""
from core import *
from cad_ref import App,Part,bbox
from itertools import combinations,product
V=App.Vector
native_data=obj('ce2/native.json');facts=obj('FACT_COST.json');previous=obj('checks/assembly.json')
base=D/'mechanical';orig=base/'HALO.FCStd';work=D/'delivery/ce2/fit2.FCStd'
step=B/'Interface_gauges.step';old=obj('checks/reference_cad.json')
def xyz(p,x,y,z):
 a,b,h,d=previous['transform'][p];return V(a+d*z,b-x,d*(y-h))
def elbow(hand,R=3,th=.20,width=3.8):
 # Neutral line from lateral brow datum lying at y=1.85 to a trial straight tail. Axis Z.
 s=1 if hand=='R' else -1;cx=(68.20 if hand=='R' else 68.05)-R;cy=1.85-R
 def v(x,y):return V(s*x,y,-width/2)
 def pts(r):return [v(64,cy+r),v(cx,cy+r),v(cx+r/math.sqrt(2),cy+r/math.sqrt(2)),v(cx+r,cy),v(cx+r,-19.5)]
 a=pts(R+th/2);b=pts(R-th/2)
 line=Part.makeLine
 edges=[line(a[0],a[1]),Part.Arc(*a[1:4]).toShape(),line(a[3],a[4]),line(a[4],b[4]),line(b[4],b[3]),Part.Arc(*b[3:0:-1]).toShape(),line(b[1],b[0]),line(b[0],a[0])]
 f=Part.Face(Part.Wire(edges)).extrude(V(0,0,width))
 assert f.isValid() and len(f.Solids)==1 and abs(f.Volume-(cx-64+math.pi*R/2+cy+19.5)*th*width)<1e-6
 return f
def gauge(h,k):
 return f'CE02_{h}_{k}'
def assemble():
 assert sha(orig.read_bytes())==previous['files'][orig.name] and not work.exists()
 d=App.openDocument(str(orig));d.Label='HALO  /  CE02  /  SECTION STUDIES ONLY  /  NOT FOR FAB'
 for o in d.Objects:
  o.CandidateVersion=version
  if o.CandidateUID in native_data['mechanical']:o.BoardSHA256=native_data['mechanical'][o.CandidateUID]['native_sha256']
  if o.CandidateUID in facts['identity_quarantine']:
   o.addProperty('App::PropertyString','PlacementStatus','Trace');o.PlacementStatus='IDENTITY HOLD'
 group=d.addObject('App::DocumentObjectGroup','InterfaceGauges');group.Label='Clearance & exploded axes • unsigned interfaces'
 params=d.addObject('App::VarSet','StudyVars')
 for k,val in [('Pitch',1.27),('Recess',.18),('Stroke',.48),('WitnessRadius',.12),('StackGauge',.20)]:
  params.addProperty('App::PropertyLength',k,'Study');setattr(params,k,val)
 def add(kind,key):
  o=d.addObject(kind,'Study');o.Label=key;group.addObject(o)
  for k,val in [('CandidateUID',key),('CandidateVersion',version),('Status','Geometric probe only. No pin mapping, no physical signoff.')]:
   o.addProperty('App::PropertyString',k,'Trace');setattr(o,k,val)
  return o
 for hand,pcb in [('R','PCB3'),('L','PCB2')]:
  o=add('Part::Feature',gauge(hand,'HINGE'));o.Shape=elbow(hand)
  s=1 if hand=='R' else -1
  rows=obj('ce2/ICD.json')['connector_facts']['J_POGO_'+hand]['pin_net_xy']
  for layer in range(4):
   for j,(_,net,xy) in enumerate(rows):
    # 0 and 1 board and flex axes. 2 and 3 unassigned plug and reflected target field.
    name=['BOARD','FLEX','SPRING_UNBOUND','TARGET_UNBOUND'][layer]
    o=add('Part::Cylinder',gauge(hand,name+'_'+str(j+1)))
    p=xyz(pcb,*xy,.80+layer*.7)
    if layer>=2:
     p.y=xyz(pcb,xy[0],3.70,0).y
     p.z=0
    o.Placement=App.Placement(p,App.Rotation(V(0,0,1),V(s,0,0)))
    o.setExpression('Radius','StudyVars.WitnessRadius')
    o.setExpression('Height','StudyVars.Stroke - StudyVars.Recess' if layer==2 and j==6 else 'StudyVars.Stroke')
    if layer>=2:
     o.setExpression('Placement.Base.y',f'{p.y} mm + StudyVars.Pitch * {(j%4-1.5)*(1 if layer==2 else -1)}')
     o.setExpression('Placement.Base.z',f'StudyVars.Pitch * {(j//4-.5)*s}')
 for key in ['J_FPC_R1','J_FPC_R2','J_FPC_L1','J_TAIL_1','J_TAIL_3']:
  w=obj('ce2/ICD.json')['connector_facts'][key];p=w['board'];z=-.2 if w['side']=='B.Cu' else .8
  q=[xyz(p,*t[2],z) for t in w['pin_net_xy']]
  lo=[min(x[n] for x in q) for n in range(3)];hi=[max(x[n] for x in q) for n in range(3)]
  if p=='PCB2':lo[0]-=.2
  o=add('Part::Box','CE02_AXIS_'+key);o.Width=hi[1]-lo[1]+.1;o.Height=hi[2]-lo[2]+.1;o.Placement=App.Placement(V(*lo)-V(0,.05,.05),App.Rotation())
  o.setExpression('Length','StudyVars.StackGauge')
 d.recompute()
 assert all(t.Shape.isValid() and t.Shape.Volume>0 and 'Invalid' not in t.State for t in group.Group)
 d.saveAs(str(work));App.closeDocument(d.Name)
def inspect():
 d=App.openDocument(str(work));d.recompute()
 a={o.CandidateUID:o for o in d.Objects if hasattr(o,'CandidateUID')}
 assert all(o.Shape.isValid() and o.Shape.Volume>0 and o.CandidateVersion==version for o in a.values())
 s={k:o.Shape for k,o in a.items()}
 assert all(bbox(s[k])==r['box'] for k,r in previous['CAD'].items())
 for k in native_data['mechanical']:assert a[k].BoardSHA256==native_data['mechanical'][k]['native_sha256']
 for hand in 'RL':
  assert abs(a[gauge(hand,'SPRING_UNBOUND_7')].Height.Value-.30)<1e-6
  delta=(a[gauge(hand,'SPRING_UNBOUND_2')].Placement.Base-a[gauge(hand,'SPRING_UNBOUND_1')].Placement.Base).Length
  assert abs(delta-1.27)<1e-6
 case=s['REF_A0_Temple_R_Outer_Body'];antenna=s['PCB1:ANT1'];cen=V(68.95,0,0)
 bore=xyz('PCB1',*native_data['mechanical']['PCB1']['drills'][0]['xy'],.4)
 ref=next(t['box']for t in old['old'] if t['label']=='CTX_H_MK1_ACOUSTIC_BORE_0p90')
 target=V(bore.x,(ref[1]+ref[4])/2,(ref[2]+ref[5])/2)
 tool=Part.makeCylinder(.449,.82,bore-V(.41,0,0),V(1,0,0))
 assert abs(tool.common(s['PCB1']).Volume)<1e-8
 frames=[]
 for deg in (0,180):
  b=App.Rotation(V(0,1,0),deg).multVec(bore-cen)+cen;overlaps=[]
  for k,vv in s.items():
   if k.startswith('PCB1'):
    v=vv.copy();v.rotate(cen,V(0,1,0),deg)
    for name,c in s.items():
     if name.startswith('REF_') and v.BoundBox.intersect(c.BoundBox):
      vol=v.common(c).Volume
      if vol>1e-6:overlaps.append([k,name,vol])
  frames.append(dict(degrees_about_Y=deg,bore_offset_mm=(b-target).Length,overlaps=overlaps,face_inverted=bool(deg)))
 assert abs(frames[0]['bore_offset_mm']-3.6)<1e-6 and abs(antenna.common(case).Volume-1.224)<1e-5
 cases=[]
 for x,y,z in product([-.10,.10],repeat=3):
  ant=antenna.copy();ant.translate(V(x,y,z));cases.append([x,y,z,ant.common(case).Volume])
 flex=[]
 for h in 'RL':
  shell=s['REF_A0_Temple_'+h+'_Outer_Body'];pcb=s['PCB1' if h=='R' else 'PCB2']
  for R in [2,3,4]:
   t=elbow(h,R)
   flex.append(dict(side=h,radius_mm=R,volume_mm3=t.Volume,valid=t.isValid(),strain_outer_geom=.1/R,shell_intrusion_mm3=t.common(shell).Volume,board_intrusion_mm3=t.common(pcb).Volume))
 diagnostics=[x for k,x in s.items() if k.startswith('CE02_')]
 Part.makeCompound(diagnostics).exportStep(str(step));a0=Part.read(str(step))
 assert a0.isValid() and len(a0.Solids)==len(diagnostics)==71
 assert abs(sum(x.Volume for x in diagnostics)-a0.Volume)<1e-4
 oldstep=Part.read(str(base/'HALO_screen.step'))
 assert oldstep.isValid() and len(oldstep.Solids)==25
 d.getObject('StudyVars').Recess=.23;d.recompute()
 assert abs(a[gauge('R','SPRING_UNBOUND_7')].Height.Value-.25)<1e-6
 du=dict(version=version,assembly=info(work.read_bytes()),probe_step=info(step.read_bytes()),base_STEP_unchanged_solids=25,shapes=len(a),gauge_solids=71,valid=True,parameter_test='0.23mm recess gives 0.25mm witness height, in-memory only. Stored 0.18/0.48. Exploded stations, not seated travel.',frames=frames,antenna_corners_xyz_mm_V_mm3=cases,bends=flex,meaning='No production transform selection. Y half-turn about board midplane inverts all faces. Nominal 0.9 mm bore verified clear by 0.898 mm coaxial OCC tool. ±0.1 XYZ is illustrative only. Bend 0.20 x 3.8 section with two tangents, assumed neutral z and trial exit, no conductor layer or qualified dynamic strain. Invalid legacy hinge solids remain excluded. Field witness axes are not a correspondence or production interface. Axis boxes show pad extent plus 0.05 margin only.')
 du['exit_abs_X_mm']={'R':68.20,'L':68.05}
 du['hinge_clearance_to_original_solids_mm']={h:sorted([(v.distToShape(s[gauge(h,'HINGE')])[0],k)for k,v in s.items()if k in previous['CAD']])[:5] for h in 'RL'}
 record('assembly.json',du);print(len(a),frames,flex[:2]);App.closeDocument(d.Name)
if __name__=='__main__':
 if not work.exists():assemble()
 inspect()
