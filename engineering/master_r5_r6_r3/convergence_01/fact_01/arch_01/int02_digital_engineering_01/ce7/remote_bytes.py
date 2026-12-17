"""Fetch immutable blob IDs directly into empty object store. No shared objects."""
import sys,subprocess as sp,os,hashlib,json,time
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
repo='https://github.com/yfei7131-source/aiar-.git'
def git(*args,cwd=None):return sp.check_output(['git',*args],cwd=cwd)
def read(label,paths,ref,work):
 assert not any(os.getenv(k) for k in ('GIT_DIR','GIT_OBJECT_DIRECTORY','GIT_ALTERNATE_OBJECT_DIRECTORIES'))
 store=work/label; store.mkdir(parents=True,exist_ok=False)
 git('init','--bare','-q',cwd=store)
 paths={n:git('rev-parse',ref+':'+git('rev-parse','--show-prefix').decode().strip()+n).decode().strip()for n in paths}
 assert not (store/'objects/info/alternates').exists()
 cmd=['git','-c','protocol.version=2','-c','http.version=HTTP/1.1','-c','fetch.unpackLimit=1','fetch','--no-tags','--no-write-fetch-head','--no-auto-maintenance','--progress',repo,*dict.fromkeys(paths.values())]
 t=time.time()
 with (work/(label+'.log')).open('xb') as f:
  z=sp.run(cmd,cwd=store,stdout=f,stderr=f,timeout=450)
 print(label,z.returncode,time.time()-t,flush=True)
 r={}
 for n,h in paths.items():
  b=git('cat-file','blob',h,cwd=store)
  assert b==Path(n).read_bytes() and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==h
  r[n]=dict(blob=h,bytes=len(b),sha256=H(b))
 (work/(label+'.json')).write_text(json.dumps(dict(ref=ref,repo=repo,method='empty bare git fetch explicit blob oids, compare all bytes',rc=z.returncode,files=r),indent=2))
 return r
if __name__=='__main__':
 paths=[p.as_posix() for p in Path('deliveries/CIRCUIT-ROUTING-06').glob('*.zip')]
 r=read('cr06',paths,'a2dd92d06d83b518617a3233446f665858d3fb0d',Path('ce7/_run'))
 for p,m in r.items():assert Path(p+'.sha256').read_text().split()[0]==m['sha256']
 print(r)
