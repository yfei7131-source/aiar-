"""Run in the KiCad 9 Python environment. Inspect copper islands using immutable CE02 visitor."""
from ea import *
import pcbnew as k
import ast
source=(D/'ce2/kgraph.py').read_text()
assert info(source.encode())==obj('ce3/T0.json')['inputs']['ce2/kgraph.py']
visitor=next(s for s in ast.parse(source).body if isinstance(s,ast.FunctionDef) and s.name=='inspect')
exec(compile(ast.Module(body=[visitor],type_ignores=[]),'inspect-from-fixed-CE02','exec'))
e={}
for i in (1,2,3):
 delta=obj('ce3/placement.json').get(str(i),{}).get('moves',{});old=obj('ce2/ki/pcbnew.json')[str(i)]
 b=k.LoadBoard(str(board(i)));r=inspect(b)
 path=tmp/f'pcb{i}.kicad_pcb'
 k.SaveBoard(str(path),b)
 a=inspect(k.LoadBoard(str(path)))
 for k0 in ['groups','tracks','layers','thickness']:assert r[k0]==old[k0]
 reorder=[]
 for x,q in a['parts'].items():
  if q!=r['parts'][x]:
   reorder.append(x)
   assert sorted(q['pads'])==sorted(r['parts'][x]['pads'])
   q['pads']=r['parts'][x]['pads']
 assert a==r
 if i==2:delta['D_SUP_LB']={'delta':[-.03,-.02]}
 assert {x for x,v0 in r['parts'].items()if old['parts'][x]!=v0}==delta.keys()
 for x,z in delta.items():
  q=copy.deepcopy(old['parts'][x])
  for p in q['pads']:p[2]=round(p[2]+z['delta'][0],6);p[3]=round(p[3]+z['delta'][1],6)
  if x=='D_SUP_LB':
   for p in q['pads']:p[3]=round(2*4.079999-p[3],6)
  assert q==r['parts'][x],(q,r['parts'][x])
 e[str(i)]=dict(source=info(board(i).read_bytes()),island_sha=sha(enc(r['groups'])),islands=len(r['groups']),segments=r['tracks'],n=len(r['parts']),layers=r['layers'],thickness=r['thickness'],same_islands=True,roundtrip_equal_as_multiset=True,reordered=reorder,changed={x:r['parts'][x] for x in delta})
record('copper.json',e)
