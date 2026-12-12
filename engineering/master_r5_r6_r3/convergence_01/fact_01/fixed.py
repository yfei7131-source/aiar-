"""Operate only on the current authorized directory, at named Git objects. No checkout, lazy fetch or peer HEAD."""
import sys,io,json,hashlib,re,csv,os,subprocess as sp,datetime,collections,functools
from pathlib import Path
from collections import Counter,defaultdict
here=Path(__file__).resolve().parent
def obj(n):return json.loads((here/n).read_bytes())
access=obj('ADMISSION.json')
branch=access['commands'][0]['output'];parent=access['commands'][1]['output']
master=branch=='agent/master-r5-r6-r3'
scope='engineering/master_r5_r6_r3/convergence_01/fact_01' if master else 'sourcing/convergence_01/evidence_01'
task='HALO-CONV-01-'+('FACT-00' if master else 'EVIDENCE-05')
root=here.parents[len(Path(scope).parts)-1]
base=root.parent
folders=['aiar_master_r5r6r3','aiar-fw-02','_halo_me02_wt','aiar-scm-02']
assert here==Path.cwd()==root/scope and root.name==folders[0 if master else 3] and not sys.flags.optimize
os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1')
pins={i+1:p for i,p in enumerate(access['preflight_reuse']['verified_14'])}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(x):return hashlib.sha256(x).hexdigest()
def blob(x):return hashlib.sha1(b'blob '+str(len(x)).encode()+b'\0'+x).hexdigest()
def enc(x):return (json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf8')
def dump(n,x):(here/n).write_bytes(enc(x))
def rows(b):return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'),newline=''),strict=True))
def call(args,cwd=here):
 a=sp.run(args,cwd=cwd,capture_output=True,timeout=120)
 return dict(argv=list(map(str,args)),cwd=os.path.relpath(cwd,here).replace('\\','/'),rc=a.returncode,stdout=a.stdout.decode('utf8','replace').strip(),stderr=a.stderr.decode('utf8','replace').strip())
def git(i,*args):return sp.check_output(['git','-C',base/folders[i],*args])
def ls(i,c,path):
 return {a.split('\t')[1]:a.split()[2] for a in git(i,'ls-tree','-r',c,'--',path).decode().splitlines()}
inputs={}
@functools.lru_cache(None)
def read(i,c,f,expect=None):
 assert re.fullmatch('[0-9a-f]{40}',c) and '..' not in f
 d=git(i,'cat-file','blob',c+':'+f)
 h=blob(d)
 if expect:assert expect==h,(f,h)
 inputs[h]=dict(commit=c,path=f,blob=h,sha256=sha(d),bytes=len(d),cmd=['git','-C',folders[i],'cat-file','blob',c+':'+f],rc=0)
 return d
def src(k):return read({9:1,10:2,11:3,12:3,13:3}.get(k,0),*pins[k])
def doc(k):return json.loads(src(k))
def aux(k,name):
 c,p,_=pins[k];i={9:1,10:2,11:3,12:3,13:3}.get(k,0)
 return read(i,c,p.rsplit('/',1)[0]+'/'+name)
def ax(k,n):return json.loads(aux(k,n))
def verify_aux(k):
 m=ax(k,'MANIFEST.json')
 for it in m['files']:
  for v in inputs.values():
   if v['commit']==pins[k][0] and v['path']==pins[k][1].rsplit('/',1)[0]+'/'+it['path']:assert it['sha256']==v['sha256']
U='UNKNOWN'
