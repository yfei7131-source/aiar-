"""Shared, bounded native command and pinned input access for the DEC-197 candidate."""
import os,sys,subprocess as sp,json,io,hashlib,csv,datetime,time,base64,math,re,zipfile
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
D=Path(__file__).resolve().parent
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def obj(n):return json.loads((D/n).read_bytes())
def enc(x):return (json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
def out(n,b,mode='wb'):
 p=(D/n);assert p.resolve().is_relative_to(D) and not p.is_symlink()
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open(mode) as f:f.write(b.encode() if type(b)==str else b)
def dump(n,x):out(n,enc(x))
def table(n,rs):
 f=io.StringIO(newline='');w=csv.DictWriter(f,fieldnames=list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);out(n,f.getvalue())
ad=obj('T0.json');C=ad['config'];pins=ad['inputs'];scope=C['scope'];parent=C['parent'];root=D.parents[len(Path(scope).parts)-1];branch=C['branch'];U='UNKNOWN'
task='HALO-INT02-DIGITAL-ENGINEERING-01';version='OD367-DG01-r1'
assert not sys.flags.optimize and parent=='44335f47532618ae3ec6d2f1f2b09656720e0c93' and scope=='engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01'
os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
def git(*a,cwd=root):return sp.check_output(['git',*a],cwd=cwd,timeout=120)
def guard():
 assert D==root/scope and Path.cwd()==D and git('rev-parse','HEAD').decode().strip()==parent
 assert git('branch','--show-current').decode().strip()==branch
 assert all(s[3:].startswith(scope+'/') for s in git('status','--porcelain=v1','-uall').decode().splitlines())
@lru_cache(None)
def raw(k):
 r=pins[k];assert r['rev'] in (parent,C['me'],C['scm'])
 b=git('cat-file','blob',r['rev']+':'+r['path'],cwd=root if r['rev']!=C['scm'] else root.parent/'aiar-scm-02')
 assert blob(b)==r['blob'] and sha(b)==r['sha256']
 return b
@lru_cache(None)
def doc(k):return json.loads(raw(k))
def prev(k):return doc('prev/'+k+'.json')
prj=D/'ecad'/'kicad_project'
def board(i,ext='kicad_pcb'):
 return next(prj.glob(f'PCB{i}_*.'+ext))
def rel(p):return p.relative_to(D).as_posix()
F='/mnt/d/ZYD-Toolchain/freecad'
def linux(*a,cad=False):
 h=C['linux']+'/delivery/runtime'
 env=['HOME='+h,'XDG_CACHE_HOME='+h+'/cache','XDG_CONFIG_HOME='+h+'/config','TMPDIR='+h+'/tmp','PYTHONDONTWRITEBYTECODE=1','LC_ALL=C.UTF-8','QT_QPA_PLATFORM=offscreen','OPENBLAS_NUM_THREADS=1','OMP_NUM_THREADS=1']
 if cad:env+=['LD_LIBRARY_PATH='+F+'/lib','PYTHONPATH='+F+'/lib','FREECAD_USER_HOME='+h]
 return ['wsl.exe','-d','Ubuntu-24.04','--exec','env',*env,*a]
def execute(args,cwd=D,timeout=160):
 t=time.perf_counter();start=now()
 try:
  p=sp.run(args,cwd=cwd,capture_output=True,timeout=timeout)
  rc=p.returncode;b=p.stdout;e=p.stderr
 except sp.TimeoutExpired as x:rc=None;b=x.stdout or b'';e=(x.stderr or b'')+b' timeout'
 r=dict(start=start,elapsed_s=round(time.perf_counter()-t,4),cwd=os.path.relpath(cwd,D).replace('\\','/'),argv=args,rc=rc,stdout=b.decode('utf8','replace'),stderr=e.decode('utf8','replace'))
 for n,v in [('stdout',b),('stderr',e)]:
  if b'\0' in v:
   r[n+'_raw_b64']=base64.b64encode(v).decode()
   head,_,tail=v.partition(b'\n\x00')
   r[n]=head.decode('utf-16le','replace')+'\n'+tail.decode('utf8','replace')
 return r
def run(tag,args,ok=(0,),timeout=160):
 assert re.fullmatch('[a-zA-Z0-9_-]+',tag)
 p='log/'+tag+'.json';assert not (D/p).exists()
 r=execute(args,timeout=timeout)
 r['scripts']={n:sha((D/n).read_bytes()) for n in args if n.endswith('.py') and (D/n).is_file()}
 dump(p,r)
 print(tag,r['rc'],r['elapsed_s'],r['stdout'][-270:],r['stderr'][-330:] if r['rc']!=0 else '',flush=True)
 if ok is not None:assert r['rc']in ok,tag
 return r
if __name__=='__main__':
 guard();r=run(sys.argv[1],['python','-B',*sys.argv[2:]],None,500);sys.exit(r['rc'] if r['rc']!=None else 1)
