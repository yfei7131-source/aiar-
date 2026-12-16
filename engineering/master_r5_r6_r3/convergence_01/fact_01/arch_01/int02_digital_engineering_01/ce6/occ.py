"""Second OCC read, using the saved study witness and original assembly only."""
from basis import *
from cad_ref import App,Part
doc=App.openDocument(str(D/'mechanical/HALO.FCStd'));g=App.openDocument(str(B/'Check.FCStd'));g.recompute()
mech={o.CandidateUID:o.Shape for o in doc.Objects if hasattr(o,'CandidateUID')}
a=mech['PCB1:ANT1'];w=mech['REF_A0_Temple_R_Outer_Body'];p=mech['PCB1']
r=Part.read(str(B/'Check.step'));assert r.isValid() and g.TrialOnly.Shape.isValid()
d1=p.distToShape(g.BendWitness.Shape)[0];d2=a.common(w).Volume;d3=a.distToShape(r)[0]
assert abs(d1-.16856444)<1e-7 and abs(d2-1.224)<1e-7 and abs(d3-.2)<1e-7
assert abs(r.Volume-g.TrialOnly.Shape.Volume)<1e-6
assert abs(p.Volume-p.common(g.BoardEnvelope.Shape).Volume)<1e-6
print(json.dumps(dict(witness=d1,intrusion=d2,relief_nominal=d3,trial_volume=r.Volume)))
for o in [g,doc]:App.closeDocument(o.Name)
