"""Native internal trial, mm. A length-conserving distributed tangent arc instead of rigid-body rotation of the brow."""
from basis import *
from cad_ref import App,Part,bbox
V=App.Vector
file=D/'mechanical/HALO.FCStd'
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
def run_study():
 a=info(file.read_bytes());assert a==obj('ce5/CAD.json')['assembly']
 d=App.openDocument(str(file));d.recompute();m=inspect(d);s={k:o.Shape for k,o in m.items()}
 for i in (1,2,3):assert m[f'PCB{i}'].BoardSHA256==sha(board(i).read_bytes())
 assert len(m)==114 and all(t.isValid()for t in s.values())
 base=s['PCB1'];ant=s['PCB1:ANT1'];wall=s['REF_A0_Temple_R_Outer_Body'];prior=wall.cut(d.Keepout05.Shape)
 a3=s['REF_TAIL_FPC_10P_R'];duct=s['EA03_VENT_TRIAL'];x,y,z=obj('ce3/section.json')['exit_xyz']
 study=App.newDocument('CR06')
 def put(label,shape):
  ob=study.addObject('Part::Feature',label);ob.Label=label+'   /   gauge only';ob.Shape=shape;return ob
 src=put('OuterReference',wall);device=put('ANT1',ant)
 gauge=study.addObject('Part::Box','ReliefTool')
 gauge.addProperty('App::PropertyLength','Budget','Margin');gauge.Budget=.20
 # Limit removal to wall at RF. Body is only an envelope, not a verified wireless keepout.
 bb=ant.BoundBox
 for key,vv,d0 in zip(('Length','Width','Height'),[bb.XLength,bb.YLength,bb.ZLength],[bb.XMin,bb.YMin,bb.ZMin]):
  gauge.setExpression(key,f'{vv} mm + 2 * Budget')
  gauge.setExpression('Placement.Base.'+{'Length':'x','Width':'y','Height':'z'}[key],f'{d0} mm - Budget')
 cut=study.addObject('Part::Cut','TrialOnly');cut.Base=src;cut.Tool=gauge
 study.recompute();assert cut.Shape.isValid() and len(cut.Shape.Solids)==1
 rf=[]
 for delta in itertools.product([-.1,0,.1],repeat=3):
  q=ant.copy();q.translate(V(*delta))
  rf.append(dict(d=delta,wall=test(wall,q),pocket05=test(prior,q),trial=test(cut.Shape,q),board=test(base,q)))
 assert rf[13]['wall'][1]==1.224
 vent=[]
 for shift in [.2,.18,.16,.14,.12,.10,.08,0]:
  f=a3.copy();f.translate(V(.15,0,.15))
  for error in [-.03,.03]:
   ray=Part.makeCylinder(.212,2.4,V(65.6,y,z+shift+error),V(1,0,0))
   vent.append(dict(shift=shift,drift=error,clear=test(ray,f),duct=test(duct,f),rim=.45-.212-shift-abs(error)))
   if shift==.2 and error>0:put('VentWitness',ray)
 put('ShiftedTail',f)
 r=[]
 for hand,sg,pcb,ax in [('R',1,'PCB1',68.2),('L',-1,'PCB2',68.05)]:
  axis=V(sg*ax,-13.4,0);st=s[pcb]
  for deg in [-5,0,5]:
   for dx in [-.10,.10]:
    q,tip,length=fixed(hand,deg,dx)
    moving=st.copy();moving.rotate(axis,V(0,0,1),sg*deg)
    expected=App.Placement(axis,App.Rotation(V(0,0,1),sg*deg)).multVec(fixed(hand,0,dx)[1]-axis)
    r.append(dict(side=hand,angle=deg,dx=dx,fixed_board=test(q,st),moving_board=test(q,moving),end_drift=(tip-expected).Length,brow=test(q,s['REF_BROW_FPC_2L']),body=test(q,s['REF_A0_Temple_'+hand+'_Outer_Body'])))
    if hand=='R'and deg==5 and dx>0:p=q
 assert min(t['fixed_board'][0]for t in r)==.16856444
 put('BendWitness',p);put('BoardEnvelope',base)
 extra=[]
 for d1 in [0,.10,.16,.17,.2]:
  t=base.copy();t.translate(V(-d1,0,0));extra.append(dict(inward_mm=d1,hit=test(t,p)))
 between={a+b:test(s[a],s[b])for a,b in itertools.combinations(['PCB1','PCB2','PCB3'],2)}
 step=B/'Check.step';cf=B/'Check.FCStd';study.recompute()
 study.saveAs(str(cf));cut.Shape.exportStep(str(step));back=Part.read(str(step))
 assert back.isValid() and abs(back.Volume-cut.Shape.Volume)<1e-5
 k=wall.Volume-cut.Shape.Volume;skin=wall.BoundBox.XMax-gauge.Shape.BoundBox.XMax
 App.closeDocument(study.Name);rd=App.openDocument(str(cf));rd.recompute()
 assert abs(back.Volume-rd.TrialOnly.Shape.Volume)<1e-5
 for doc in (d,rd):App.closeDocument(doc.Name)
 assert info(file.read_bytes())==a
 print(between,rf[13],min(j['trial'][0]for j in rf),extra,k,skin,min(t['clear'][0]for t in vent if t['shift']==.2))
 record('fit.json',dict(original=a,assembly_unchanged=True,between=between,poses=r,rf=rf,occupied_removed_trial_mm3=k,outer_bbox_residual_x_mm=skin,extra=extra,vent=vent,axes='mm. Original boards never translated in candidate. Added inward d1 in geometry stress only. Vent shift=0.20 per EA05. Other offsets ray test only. Duct not recut. Pocket bounded by box only, NOT a shell strength, skin or RF approval.',cad=info(cf.read_bytes()),step=info(step.read_bytes())))
if __name__=='__main__':run_study()
