import sys,shutil,uuid,ast, tempfile
sys.path.insert(0,'.')
from joint import *
P='f2b6f3c7e3961ce5b16cd7ab2c5c4108f04523f7'
Z='c2de5d3dc7a1849dfde250c566b97120716f5c19'
B=D/'ce9';temp=B/'_run'
def rows(n):return list(csv.DictReader((D/n).read_text(encoding='utf-8-sig').splitlines()))
def tab(n,t):table('ce9/'+n,t)
def emit(n,x):out('ce9/'+n,x)
def put(n,x):dump('ce9/'+n,x)
def read(n):return obj('ce9/'+n)
def info(b):return dict(blob=blob(b),sha256=sha(b),bytes=len(b))
def old(n):return git('show',P+':'+scope+'/'+n)
def execute9(label,argv,cwd=D,rc=(0,),group='P0',mod='ECAD',limit=200):
 t=time.time(); tt=now()
 p=sp.run(argv,cwd=cwd,capture_output=True,timeout=limit)
 def clean(b):return b.decode('utf8','replace').replace(str(root),'$ROOT').replace(str(Path.home()),'$HOME').replace(str(D).replace('\\','/'),'$D')
 d=dict(start=tt,s=round(time.time()-t,4),argv=[clean(str(k).encode())for k in argv],cwd=rel(cwd),rc=p.returncode,task_priority=group,module=mod,stdout=clean(p.stdout),stderr=clean(p.stderr) if not p.stderr.startswith(b'w\x00') else p.stderr.split(b'\n\0',1)[0].decode('utf-16le','replace')[:90]+'\n'+clean(p.stderr.partition(b'\n\0')[2]))
 pth=B/f'log/{label}.json'
 assert not pth.exists(),label
 put('log/'+label+'.json',d)
 if p.returncode not in rc:raise ValueError((label,p.returncode,d['stdout'][-160:],d['stderr'][-220:]))
 return d
def net(e):
 return {k:n for k,n in netdict(e).items()if not n.startswith('unconnected-')}
K=os.getenv('KICAD_CLI',str(Path(sys.executable).with_name('kicad-cli.exe')))
def runnative(tag,i,p,pcb=True):
 u=f'{tag}{i}';a=B/'check'/u
 execute9(u+'net',[K,'sch','export','netlist','--format','kicadsexpr','-o',rel(a)+'.net',rel(p)])
 for mode,task,args in [('sch','erc',[]),('pcb','drc',['--schematic-parity','--all-track-errors'])][:2 if pcb else 1]:
  execute9(u+task,[K,mode,task,*args,'--format','json','--severity-all','--exit-code-violations','-o',rel(a)+task+'.json',rel(p.with_suffix('.kicad_'+mode))],rc=(0,5))
  j=obj(str(a)+task+'.json')
  print(u,task,j['kicad_version'],Counter(w['type']for w in (j['violations']if task=='drc'else j['sheets'][0]['violations'])),len(j.get('unconnected_items',[])),len(j.get('schematic_parity',[])),flush=True)

def scope9():
 assert Path.cwd()==D and git('rev-parse','HEAD').decode().strip()==P and git('branch','--show-current').decode().strip()==branch
 for w in git('status','--porcelain','-uall').decode().splitlines():assert w[3:].startswith((scope+'/ce9/',scope+'/ecad/')),w
def extract(s,start):
 level=0
 for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]',s[start:]):
  level+=(m[0]=='(')-(m[0]==')')
  if not level:return s[start:start+m.end()]
 raise AssertionError(start)
def blocks(s,tag):
 return [extract(s,m.start())for m in re.finditer(r'\('+tag+r'(?=\s)',s)]
def replaceone(s,x,y):
 assert s.count(x)==1,x[:66]
 return s.replace(x,y,1)
def uid9(x):return str(uuid.uuid5(uuid.NAMESPACE_URL,'ZYD/HALO/09/'+str(x)))
def pre(n):
 return old(rel(n)).decode()
def pbparts(s):
 return {props(parse(m))['Reference']:m for m in blocks(s,'footprint') if m.startswith('(footprint "')}
def sibling(label):
 r=temp/label
 assert not r.exists()
 shutil.copytree(D/'ecad',r/'ecad')
 return r
def coords(e):return tuple(round(x,6)for x in pos(e,'at')[:2])
def writecopy(r,p,x):
 q=r/rel(p);assert r.is_relative_to(temp) and q.is_relative_to(r)
 q.write_bytes(x.encode()if isinstance(x,str)else x)
def netcheck(i,post):
 raw0=load(board(i,'net'));t=load(B/('check/'+post+str(i)+'.net'))
 assert netdict(raw0)==netdict(t)
 return net(t)
