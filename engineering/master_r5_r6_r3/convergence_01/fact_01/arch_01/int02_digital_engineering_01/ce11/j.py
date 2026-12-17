"""JOINT-11 tools. Invoke from the authorized engineering root. No checkout or push here."""
import io,os,re,sys,uuid,csv,json,hashlib,subprocess as sp,time,math,shutil,datetime,collections,itertools,zipfile
from pathlib import Path as P
from collections import Counter,defaultdict
J=P('ce11'); I=J/'iso'; W=J/'_run'; E=P('ecad/kicad_project')
T=json.loads((J/'T0.json').read_bytes())
parent=T['P']
def read(p):return P(p).read_bytes().decode('utf-8-sig')
def get(p):return json.loads(read(p))
def rows(p):return list(csv.DictReader(io.StringIO(read(p))))
def sha(x):return hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()
def blob(x):return hashlib.sha1(b'blob '+str(len(x)).encode()+b'\0'+x).hexdigest()
def put(p,t):
 p=P(p); assert p.is_relative_to(J) and '..' not in p.parts
 p.parent.mkdir(parents=True,exist_ok=True)
 p.write_bytes(t if type(t)==bytes else t.encode())
def dump(p,x):put(p,json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def tab(p,r):
 r=list(r);f=io.StringIO(); w=csv.DictWriter(f,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);put(p,f.getvalue())
def uid(k):return str(uuid.uuid5(uuid.NAMESPACE_URL,T['task']+'/'+k))
def git(*a):return sp.check_output(['git',*a])
def src(p):return git('cat-file','blob',parent+':'+git('rev-parse','--show-prefix').decode().strip()+P(p).as_posix())
def bd(i,ext='kicad_pcb'):return next(E.glob('PCB%d*.%s'%(i,ext)))
def tidy(s):
 if isinstance(s,bytes):
  if s.startswith(b'w\x00s\x00'):
   a,_,b=s.partition(b'\n\x00');s=a.decode('utf-16le','replace')+'\n'+b.decode('utf8','replace')
  else:s=s.decode('utf8','replace')
 for path,key in [(P.cwd(),'$D'),(P.home(),'$HOME')]:
  s=s.replace(str(path),key).replace(path.as_posix(),key)
 return s
def run(label,cmd,accept=(0,),level='P0',cwd='.',limit=360):
 cmd=list(map(str,cmd));t=time.time()
 l=J/'log'/(label+'.json');n=0
 while l.exists():n+=1;l=l.with_name(label+'_r%d.json'%n)
 z=sp.run(cmd,cwd=cwd,capture_output=True,timeout=limit)
 dump(l,dict(cmd=list(map(tidy,cmd)),cwd=str(cwd),start_utc=datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat(),s=round(time.time()-t,4),category=level,rc=z.returncode,out=tidy(z.stdout),err=tidy(z.stderr)))
 if z.returncode not in accept: raise RuntimeError((l,z.returncode,tidy(z.stderr)[-500:]))
 return z
def parse(s):
 stack=[[]]
 for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+',s):
  t=m[0]
  if t=='(':stack.append([])
  elif t==')':
   x=stack.pop();stack[-1].append(x)
  else:stack[-1].append(json.loads(t) if t.startswith('"') else t)
 assert len(stack)==len(stack[0])==1
 return stack[0][0]
def blocks(s,k):
 stack=[]
 for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]',s):
  if m[0]=='(':stack.append(m.start())
  elif m[0]==')':
   a=stack.pop()
   if len(stack)==1 and s.startswith('('+k,a) and s[a+len(k)+1].isspace():yield s[a:m.end()]
 assert not stack
def many(e,k):return [x for x in e[1:] if isinstance(x,list) and x[0]==k]
def one(e,k):
 a=many(e,k);assert len(a)==1,(k,len(a));return a[0]
def v(e,k,d=''):return one(e,k)[1] if many(e,k) else d
def props(e):return {a[1]:a[2] for a in many(e,'property')}
def ref(e):return props(e)['Reference']
def netlist(p):
 n={}
 for net in many(one(parse(read(p)),'nets'),'net'):
  for q in many(net,'node'):
   key=(v(q,'ref'),v(q,'pin'));assert key not in n
   n[key]=(v(net,'name'),v(q,'pintype'),v(q,'pinfunction'))
 return n
K=P(sys.executable).with_name('kicad-cli.exe')
def ktest(label,path,pcb=False):
 o=J/'raw';o.mkdir(exist_ok=True)
 if pcb:what=['pcb','drc','--schematic-parity','--all-track-errors']
 else:
  what=['sch','erc']
  run(label+'_net',[K,'sch','export','netlist','--format','kicadsexpr','-o',o/(label+'.net'),path])
 out=o/(label+'.json')
 run(label,[K,*what,'--format','json','--severity-all','--exit-code-violations','-o',out,path],(0,5),'P1' if pcb else 'P0')
 b=get(out);assert b['kicad_version']=='10.0.8'
 return b if pcb else [a for s in b['sheets'] for a in s['violations']]
def fptexts(s):return {ref(parse(x)):x for x in blocks(s,'footprint')}
def copper(s):
 return [(k,sha(t)) for k in ['segment','via','arc','zone'] for t in blocks(s,k)]
def cp(p,q):put(q,P(p).read_bytes())
def snapshot():
 for path,oid in T['inputs'].items():assert blob(P(path).read_bytes())==oid
 for p in [*E.glob('*.kicad_*'),E/'sym-lib-table',E/'fp-lib-table',*P('ecad/symbols').glob('*.kicad_sym'),*P('ecad/footprints').glob('*/*.kicad_mod')]:
  q=W/'base'/p;cp(p,q)
  assert q.read_bytes()==p.read_bytes()
 for i in [1,2,3]:
  print(i,len(ktest('D%dS'%i,W/'base'/bd(i,'kicad_sch'))))
  z=ktest('D%dP'%i,W/'base'/bd(i),True)
  print(i,[len(z[x]) for x in ('violations','unconnected_items','schematic_parity')])
if __name__=='__main__':snapshot()
