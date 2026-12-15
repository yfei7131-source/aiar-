"""FreeCAD readback from the actual in-place artifact. Does not import flex geometry."""
from basis import *
from cad_ref import App,Part
d=App.openDocument(str(D/'mechanical/HALO.FCStd'));d.recompute()
u={o.CandidateUID:o for o in d.Objects if hasattr(o,'CandidateUID')};assert len(u)==114
for j in (1,2,3):assert u['PCB'+str(j)].BoardSHA256==sha(board(j).read_bytes())
assert all(o.Shape.isValid()for o in u.values())
ref=Part.read(str(B/'Envelope.step'));assert ref.isValid() and len(ref.Solids)==6
forms=[v.Shape for k,v in u.items()if k.startswith('EA05_')]+[d.Keepout05.Shape,u['EA03_VENT_TRIAL'].Shape]
for q in forms:
 assert len(q.Solids)==1;q=q.Solids[0]
 assert sum(abs(g.Volume-q.Volume)<1e-5 and (g.CenterOfMass-q.CenterOfMass).Length<1e-5 for g in ref.Solids)==1
shell=u['REF_A0_Temple_R_Outer_Body'].Shape;antenna=u['PCB1:ANT1'].Shape
assert abs(shell.common(antenna).Volume-1.224)<1e-6
for hand in 'RL':
 for sign in ['Neg','Pos']:
  q=u['EA05_'+hand+sign].Shape;brow=u['REF_BROW_FPC_2L'].Shape;board0=u['PCB1'if hand=='R'else 'PCB2'].Shape
  assert q.distToShape(brow)[0]<1e-7 and q.common(brow).Volume<1e-7 and q.distToShape(board0)[0]>.16 and q.common(board0).Volume<1e-7
  print(hand,sign,q.Volume,q.distToShape(board0)[0])
print('identities',len(u),'matched STEP solids',len(forms),'untouched intersection',shell.common(antenna).Volume)
App.closeDocument(d.Name)
