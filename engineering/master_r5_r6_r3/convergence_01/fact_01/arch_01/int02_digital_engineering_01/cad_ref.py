from ed import *
import FreeCAD as App,Part
def bbox(s):
 b=s.BoundBox
 return [round(z,6) for z in (b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax)]
def survey():
 h={}
 for tag in ['master','old']:
  p=D/'delivery'/(tag+'.FCStd')
  assert sha(p.read_bytes()) in [v['sha256']for v in obj('IMPORT.json')['mechanical'].values()]
  d=App.openDocument(str(p))
  rows=[]
  for o in d.Objects:
   if hasattr(o,'Shape'):
    x=o.Shape;rows.append(dict(name=o.Name,label=o.Label,box=bbox(x),solids=len(x.Solids),valid=x.isValid()))
  h[tag]=rows
  print(tag,len(rows),sum(t['valid'] for t in rows),rows[0],flush=True)
  App.closeDocument(d.Name)
 dump('checks/reference_cad.json',h)
if __name__=='__main__':survey()
