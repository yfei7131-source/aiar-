import sys,shutil,uuid,ast, tempfile
sys.path.insert(0,'.')
from joint import *
P='a2dd92d06d83b518617a3233446f665858d3fb0d'
Z='9e1b019f3bdbe001925cd026614e82e4c56898e4'
B=D/'ce7';temp=B/'_run'
def rows(n):return list(csv.DictReader((D/n).read_text(encoding='utf-8-sig').splitlines()))
def tab(n,t):table('ce7/'+n,t)
def emit(n,x):out('ce7/'+n,x)
def put(n,x):dump('ce7/'+n,x)
def read(n):return obj('ce7/'+n)
def info(b):return dict(blob=blob(b),sha256=sha(b),bytes=len(b))
def old(n):return git('show',P+':'+scope+'/'+n)
def guard7():
 assert git('branch','--show-current').decode().strip()==branch and git('rev-parse','HEAD').decode().strip()==P and Path.cwd()==D
 for x in git('status','--porcelain','-uall').decode().splitlines():
  assert x[3:].startswith((scope+'/ce7/',scope+'/ecad/kicad_project/',scope+'/ecad/symbols/')),x
 for i in [1,2,3]:assert old(rel(board(i)))==board(i).read_bytes()
def execute7(label,argv,cwd=D,rc=(0,),group='P0',mod='ECAD',limit=200):
 t=time.time(); tt=now()
 p=sp.run(argv,cwd=cwd,capture_output=True,timeout=limit)
 def clean(b):return b.decode('utf8','replace').replace(str(root),'$ROOT').replace(str(Path.home()),'$HOME').replace(str(D).replace('\\','/'),'$D')
 d=dict(start=tt,s=round(time.time()-t,4),argv=[clean(str(k).encode())for k in argv],cwd=rel(cwd),rc=p.returncode,task_priority=group,module=mod,stdout=clean(p.stdout),stderr=clean(p.stderr) if not p.stderr.startswith(b'w\x00') else p.stderr.decode('utf-16le','replace')[:118])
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
 execute7(u+'net',[K,'sch','export','netlist','--format','kicadsexpr','-o',rel(a)+'.net',rel(p)])
 for mode,task,args in [('sch','erc',[]),('pcb','drc',['--schematic-parity','--all-track-errors'])][:2 if pcb else 1]:
  execute7(u+task,[K,mode,task,*args,'--format','json','--severity-all','--exit-code-violations','-o',rel(a)+task+'.json',rel(p.with_suffix('.kicad_'+mode))],rc=(0,5))
  j=obj(str(a)+task+'.json')
  print(u,task,j['kicad_version'],Counter(w['type']for w in (j['violations']if task=='drc'else j['sheets'][0]['violations'])),len(j.get('unconnected_items',[])),len(j.get('schematic_parity',[])),flush=True)
def native(tag):
 guard7();r=temp/tag
 shutil.copytree(D/'ecad',r/'ecad')
 for i in (1,2,3):
  runnative(tag,i,r/rel(board(i,'kicad_sch')))
  m=net(load(B/f'check/{tag}{i}.net'))
  if tag=="pre":assert m==net(parse(old(rel(board(i,'net'))).decode()))=={k:q for k,q in pads(load(board(i))).items()if q}
if __name__=='__main__':native(sys.argv[1])

