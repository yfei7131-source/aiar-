"""Native internal trial, mm. A length-conserving distributed tangent arc instead of rigid-body rotation of the brow."""
from basis import *
from cad_ref import App,Part,bbox
V=App.Vector
file=D/'mechanical/HALO.FCStd';work=tmp/'Flex05.FCStd'
def fixed(hand,deg,dx=0,R=3,th=.2,w=3.8,L=6):
 a=math.radians(deg);sg=1 if hand=='R' else -1
 x0=(68.2 if sg==1 else 68.05)-.55+dx;cx=x0-R;cy=1.85-R;y=-13.4+L/2;tail=6.1-L/2
 def v(x,y):return V(sg*x,y,-w/2)
 def side(d):
  r=R+d
  m=[v(64,cy+r),v(cx,cy+r),v(cx+r/math.sqrt(2),cy+r/math.sqrt(2)),v(x0+d,cy),v(x0+d,y)]
  for f in [.5,1.]:
   b=a*f;m.append(v(x0+d*math.cos(b)+(L*(1-math.cos(b))/a if a else 0),y-(L*math.sin(b)/a if a else f*L)+d*math.sin(b)))
  m.append(m[-1]+V(sg*tail*math.sin(a),-tail*math.cos(a),0))
  return m
 A,B=side(th/2),side(-th/2)
 line=Part.makeLine
 def arc(x):return Part.Arc(*x).toShape()
 def seg(x):return arc(x) if a else line(x[0],x[-1])
 edges=[line(A[0],A[1]),arc(A[1:4]),line(A[3],A[4]),seg(A[4:7]),line(A[6],A[7]),line(A[7],B[7]),line(B[7],B[6]),seg(B[6:3:-1]),line(B[4],B[3]),arc(B[3:0:-1]),line(B[1],B[0]),line(B[0],A[0])]
 solid=Part.Face(Part.Wire(edges)).extrude(V(0,0,w));length=cx-64+math.pi*R/2+cy+19.5
 assert solid.isValid() and len(solid.Solids)==1 and abs(solid.Volume-length*w*th)<1e-6
 return solid,(A[-1]+B[-1])*.5+V(0,0,w/2),length
def inspect(d):return {o.CandidateUID:o for o in d.Objects if hasattr(o,'CandidateUID')}
def test(a,b):
 return [round(a.distToShape(b)[0],8),round(a.common(b).Volume,9)if a.BoundBox.intersect(b.BoundBox)else 0]
def update():
 assert info(file.read_bytes())==obj('ce4/CAD.json')['assembly'] and not work.exists()
 d=App.openDocument(str(file));aa=inspect(d);assert len(aa)==110
 d.Label='HALO    /    A0    •    EA05    /    NOT FOR FAB'
 for k,o in aa.items():
  o.CandidateVersion=version
  if k in ['PCB1','PCB2','PCB3']:o.BoardSHA256=sha(board(int(k[-1])).read_bytes())
 p=d.VentDims;p.ExitRadius=.212;p.OffsetZ=.20
 g=d.addObject('App::DocumentObjectGroup','Fit05');g.Label='EA05    /   fit studies only    /    hidden'
 for h in 'RL':
  for deg,key in [(-5,'Neg'),(5,'Pos')]:
   o=d.addObject('Part::Feature','Flex05'+h+key);g.addObject(o);o.Shape=fixed(h,deg)[0]
   for name,val in [('CandidateUID','EA05_'+h+key),('CandidateVersion',version),('Status','Alternative only. Regenerate from flex.py. 6 mm active length. No proven flex life.')]:
    o.addProperty('App::PropertyString',name,'Trace');setattr(o,name,val)
   o.Visibility=False
 # Pocket gauge; Boolean sample on standalone local shape only. Leave shell completely unchanged.
 tool=d.addObject('Part::Box','Keepout05');g.addObject(tool);tool.Length=1.65;tool.Width=3.7;tool.Height=2.1
 tool.Placement.Base=V(69.25,-21.6,-2.8);tool.Label='ANT1   /   relief limit   /   study';tool.Visibility=False
 d.recompute()
 assert all('Invalid' not in o.State for o in d.Objects)
 d.saveAs(str(work));App.closeDocument(d.Name)
def prove():
 d=App.openDocument(str(work));d.recompute();aa=inspect(d);s={k:o.Shape for k,o in aa.items()}
 assert len(s)==114 and all(q.isValid()for q in s.values())
 scene={k:s[k]for k in obj('checks/assembly.json')['CAD']};assert all(bbox(t)==obj('checks/assembly.json')['CAD'][k]['box']for k,t in scene.items())
 for i in (1,2,3):assert aa['PCB'+str(i)].BoardSHA256==sha(board(i).read_bytes())
 fpc=s['REF_TAIL_FPC_10P_R'];duct=s['EA03_VENT_TRIAL'];x,y,z=obj('ce3/section.json')['exit_xyz']
 assert abs(duct.Volume-(.47*1.50*5.1-.33*1.10*4.70-.14*math.pi*.212**2))<1e-6
 vent=[]
 for dz in [-.15,0,.10,.15]:
  for err in [-.03,0,.03]:
   f=fpc.copy();f.translate(V(.15,0,dz))
   path=Part.makeCylinder(.212,2.4,V(65.6,y,z+.20+err),V(1,0,0))
   vent.append(dict(shift=dz,drill_error=err,gap_hit=test(path,f),solid_gap_hit=test(duct,f),radial_margin=.45-.212-.20-abs(err)))
 tool=d.Keepout05.Shape;wall=s['REF_A0_Temple_R_Outer_Body'];ant=s['PCB1:ANT1'];relief=wall.cut(tool);assert relief.isValid()
 rf=[]
 for dx,dy,dz in itertools.product([-.1,0,.1],repeat=3):
  q=ant.copy();q.translate(V(dx,dy,dz));rf.append(dict(offset=[dx,dy,dz],wall=test(q,wall),cut_trial=test(q,relief),pcb=test(q,s['PCB1'])))
 results=[];solids=[]
 for h,sg,pcb,ax in [('R',1,'PCB1',68.2),('L',-1,'PCB2',68.05)]:
  axis=V(sg*ax,-13.4,0)
  for n in range(-10,11):
   deg=n/2
   for dx in [-.1,0,.1]:
    q,tip,length=fixed(h,deg,dx);nominal=fixed(h,0,dx)[1]
    pose=App.Placement(axis,App.Rotation(V(0,0,1),sg*deg))
    expected=pose.multVec(nominal-axis)
    if abs(n)==10 and dx==0:
     w=s['EA05_'+h+('Pos' if n>0 else 'Neg')];assert abs(q.common(w).Volume-q.Volume)<1e-6;solids.append(w)
    moving=s[pcb].copy();moving.rotate(axis,V(0,0,1),sg*deg)
    shell=s['REF_A0_Temple_'+h+'_Outer_Body'];turn=shell.copy();turn.rotate(axis,V(0,0,1),sg*deg)
    hits={k:round(q.common(t).Volume,8)for k,t in scene.items()if q.BoundBox.intersect(t.BoundBox)}
    results.append(dict(hand=h,angle=deg,dx=dx,board=test(q,s[pcb]),moving_board=test(q,moving),moving_wall=test(q,turn),wall=test(q,shell),brow=test(q,s['REF_BROW_FPC_2L']),tip=[tip.x,tip.y,tip.z],end_drift=(tip-expected).Length,neutral_mm=length,outer_fibre_dynamic=abs(math.radians(deg))*.1/6,other={k:a for k,a in hits.items()if a>1e-7}))
 step=B/'Envelope.step';q=Part.makeCompound(solids+[duct,tool]);q.exportStep(str(step));rd=Part.read(str(step));assert rd.isValid()and len(rd.Solids)==6 and abs(rd.Volume-q.Volume)<1e-5
 bounds={k:[min(r[k][0]for r in results),max(r[k][1]for r in results)]for k in ['board','moving_board','moving_wall','wall','brow']}
 outp=dict(version=version,assembly=info(work.read_bytes()),shapes=len(s),original_fixed_boxes=len(scene),projection=vent,area=math.pi*.212**2,vent_min=min(t['gap_hit'][0] for t in vent),angles=results,bounds=bounds,max_brow_gap=max(t['brow'][0] for t in results),max_drift=max(t['end_drift']for t in results),others=sorted(set(k for t in results for k in t['other'])),rf=rf,relief_removed=wall.Volume-relief.Volume,model_skin_x=71.5-70.90,step=info(step.read_bytes()),trial='Gauges only. Constant length with angle at each fabrication offset. Poses mutually exclusive. FPC strain neutral axis, receiver, RF and acoustics unresolved. Relief not applied.')
 print(bounds,outp['vent_min'],outp['max_brow_gap'],outp['max_drift'],outp['others'],rf[13],outp['relief_removed'],flush=True)
 record('CAD.json',outp);App.closeDocument(d.Name)
if __name__=='__main__':update();prove()
