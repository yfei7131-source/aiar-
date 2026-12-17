"""Reconstitute FreeCAD containers only under ce12/_run, never in an archive."""
from j import *
def rebuild():
 out={}
 for name,expect in [('HALO',114),('Mic12',23)]:
  d=I/'cad'/name;dest=W/'cad_streams'/(name+'.FCStd');dest.parent.mkdir(exist_ok=True,parents=True)
  parts={p.relative_to(d).as_posix():p.read_bytes() for p in d.rglob('*') if p.is_file()}
  if not dest.exists():
   with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
    order=['Document.xml']+re.findall('file="([^"]+)"',parts['Document.xml'].decode())
    assert set(order)==set(parts) and len(order)==len(parts)
    z.comment=b'FreeCAD Document'
    for k in order:z.writestr(k,parts[k])
  with zipfile.ZipFile(dest) as z:assert not z.testzip() and set(z.namelist())==set(parts) and all(z.read(k)==v for k,v in parts.items())
  info=dict(entries=len(parts),source=name,streams_identical=True)
  if '--occ' in sys.argv:
   import FreeCAD as A,Part
   a=A.openDocument(str(dest.absolute()));s=[q for q in a.Objects if (hasattr(q,'CandidateUID') if name=='HALO' else hasattr(q,'Shape'))]
   info.update(objects=len(a.Objects),selected=len(s),nonempty=sum(not q.Shape.isNull() for q in s),invalid=[q.Name for q in s if q.Shape.isNull() or not q.Shape.isValid()])
   A.closeDocument(a.Name);assert len(s)==expect and not info['invalid'],(name,info)
  out[name]=info
 print(out)
 if '--occ' in sys.argv:dump(J/'log/restore.json',out)
if __name__=='__main__':rebuild()
