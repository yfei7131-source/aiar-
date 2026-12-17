"""ARCH-01 fixed object loader. No access to dynamic peer branches."""
import os,sys,json,hashlib,collections,datetime,re,subprocess as sp
from collections import Counter,defaultdict
from pathlib import Path
from functools import lru_cache
D=Path(__file__).resolve().parent
def obj(n):return json.loads((D/n).read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def dump(n,o):(D/n).write_bytes((json.dumps(o,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
ad=obj('ADMISSION.json')
pins={p['id']:p for p in ad['fixed']}
parent=ad['parent'];scope=ad['scope'];branch=ad['branch'];root=D.parents[len(Path(scope).parts)-1]
assert D==root/scope and not sys.flags.optimize
os.environ.update(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1')
extra={}
def read(commit,f,wd=root):
 assert re.fullmatch('[0-9a-f]{40}',commit) and '..' not in f
 return sp.check_output(['git','cat-file','blob',commit+':'+f],cwd=wd)
@lru_cache(None)
def raw(i):
 p=pins[i]
 b=read(p['commit'],p['path'],root.parent/'aiar-scm-02' if 6<=i<=9 else root)
 assert sha(b)==p['sha256'] and blob(b)==p['blob']
 return b
@lru_cache(None)
def doc(i):return json.loads(raw(i))
def aux(n):
 f=pins[1]['path'].rsplit('/',1)[0]+'/'+n
 b=read(parent,f)
 extra[n]=dict(commit=parent,path=f,blob=blob(b),sha256=sha(b),cmd=['git','cat-file','blob',parent+':'+f],rc=0)
 return b
U='UNKNOWN'
V=['OD-367','PP-363']

@lru_cache(None)
def inherited(leaf):
 v,=[t for t in doc(3)['objects'].values() if t['path'].endswith('/'+leaf)]
 wd=root.parent/v['cmd'][2]
 b=read(v['commit'],v['path'],wd)
 assert blob(b)==v['blob'] and sha(b)==v['sha256']
 extra[leaf]={**v,'via':'I03.objects'}
 return b
