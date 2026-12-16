from base7 import *
from cad_ref import App,Part,bbox
doc=App.openDocument(str(D/'mechanical/HALO.FCStd'))
m={o.CandidateUID:o for o in doc.Objects if hasattr(o,'CandidateUID')}
s={k:q.Shape for k,q in m.items()}
for i in (1,2,3):assert m[f'PCB{i}'].BoardSHA256==sha(board(i).read_bytes())
assert all(x.isValid()for x in s.values())
put('cad_boxes.json',{k:bbox(x)for k,x in s.items()})
print(len(m),App.Version()[:3],Part.OCC_VERSION)
