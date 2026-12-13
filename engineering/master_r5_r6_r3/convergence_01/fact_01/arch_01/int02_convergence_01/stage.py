"""DEC-191 immutable inputs. Only local Git object reads and scoped outputs."""
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
import sys,json,csv,io,hashlib,re,math,time,datetime,os,subprocess as sp
D=Path(__file__).resolve().parent
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def enc(x):return (json.dumps(x,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode('utf8')
def dump(n,x):
 f=D/n
 assert f.resolve().is_relative_to(D) and not f.is_symlink()
 f.write_bytes(enc(x))
def obj(n):return json.loads((D/n).read_bytes())
ad=obj('T0.json')
pins=ad['fixed'];scope=ad['scope'];parent=ad['parent'];branch=ad['branch']
root=D.parents[len(Path(scope).parts)-1]
task='HALO-INT02-CONVERGENCE-01'
U='UNKNOWN'
assert not sys.flags.optimize
assert parent=='14478d6e5f73535b280206c7b9297110ed45e1ca' and branch=='agent/master-r5-r6-r3'
assert scope=='engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_convergence_01'
os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
def git(*a,cwd=root):return sp.check_output(['git',*a],cwd=cwd,timeout=100)
@lru_cache(None)
def raw(k):
 t=pins[k];c=t['commit']
 assert c in (parent,'6413ffaf2c5bbd38785ba6894979b796e631a1f4')
 b=git('cat-file','blob',c+':'+t['path'],cwd=root if c==parent else root.parent/'aiar-scm-02')
 assert blob(b)==t['blob'] and sha(b)==t['sha256']
 return b
@lru_cache(None)
def doc(k):return json.loads(raw(k))
def guard():
 assert root/scope==D and Path.cwd()==D and git('rev-parse','HEAD').decode().strip()==parent
 assert git('branch','--show-current').decode().strip()==branch
 assert not [s for s in git('status','--porcelain=v1','-uall').decode().splitlines() if not s[3:].startswith(scope+'/')]
def execute(argv,wd=D,timeout=120):
 t=time.perf_counter();start=now()
 try:
  cp=sp.run(argv,cwd=wd,capture_output=True,timeout=timeout)
  rc=cp.returncode;out=cp.stdout;err=cp.stderr
 except sp.TimeoutExpired as e:rc=None;out=e.stdout or b'';err=(e.stderr or b'')+b' timed out'
 return dict(start=start,elapsed_s=round(time.perf_counter()-t,4),argv=argv,cwd=os.path.relpath(wd,D).replace('\\','/'),rc=rc,stdout=out.decode('utf8','replace'),stderr=err.decode('utf8','replace'))
if __name__=='__main__':
 guard()
 name=sys.argv[1];assert re.fullmatch('[a-zA-Z0-9_-]+',name)
 dest='RUN_'+name+'.json'
 assert not (D/dest).exists()
 r=execute(['python','-B',*sys.argv[2:]],timeout=180)
 r['source_sha256']=sha((D/sys.argv[2]).read_bytes())
 r['fixed_parent']=parent
 dump(dest,r);print(r['stdout'],r['stderr'],flush=True);sys.exit(r['rc'] if r['rc']!=None else 1)
