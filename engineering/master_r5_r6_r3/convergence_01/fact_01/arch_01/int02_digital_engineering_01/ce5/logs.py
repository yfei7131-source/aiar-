"""Lossless protocol records in one evidence stream. Per-call JSON bytes remain recoverable verbatim."""
from basis import *
import tarfile
def native_logs():
 d={}
 with tarfile.open(B/'native_logs.tar.xz','r:xz') as z:
  for t in z:
   assert t.isfile()and t.name not in d and re.fullmatch(r'[\w.-]+\.json',t.name)
   d[t.name]=z.extractfile(t).read()
 return d
def compare():
 assert native_logs()=={p.name:p.read_bytes()for p in (B/'log').glob('*.json')}
if __name__=='__main__':
 check()
 with tarfile.open(B/'native_logs.tar.xz','x:xz',preset=1) as z:
  for p in sorted((B/'log').glob('*.json')):
   b=p.read_bytes();t=tarfile.TarInfo(p.name);t.size=len(b);z.addfile(t,io.BytesIO(b))
 compare()
 print(len(native_logs()))
