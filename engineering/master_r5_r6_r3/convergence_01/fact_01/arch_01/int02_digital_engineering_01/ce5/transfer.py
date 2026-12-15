from pathlib import Path
import sys
sys.path[:0]=['ce5','.']
from seal05 import *
import urllib.request as rq,urllib.parse as up
ref='refs/heads/'+branch
web='https://github.com/'+repo
def remote():
 s=git('ls-remote','--exit-code','--refs','origin',ref).decode().split()
 assert len(s)==2 and s[1]==ref
 return s[0]
def he():
 return git("rev-parse","HEAD").decode().strip()
def path(k):return tmp/(k+'.json')
def read(k):return strict(path(k).read_bytes())
def put(k,x):out(rel(path(k)),enc(x),'xb')
def safe():
 assert git('remote','get-url','--push','origin').decode().strip()==web+'.git'
 assert git('remote','get-url','origin').decode().strip()==web+'.git'
 assert git('branch','--show-current').decode().strip()==branch=='agent/master-r5-r6-r3'
 assert D==root/scope==Path.cwd() and P=='44a69ae37d09c5a8512bfa30e4f98a6ac0e00056'
def tree(c):
 return {q.split('\t')[1]:q.split()[2]for q in git('ls-tree','-r',c+':'+scope).decode().splitlines()}
def stage(k):
 safe()
 p=P if k=='C' else read('C-readback')['commit']
 assert he()==p and remote()==p
 assert not git('diff','--cached','--name-only')
 if k=='C':
  check();assert not arc.exists()
  assert obj('ce5/V.json')['complete_raw']==62
  assert not git('diff','--check')
  git('add','--',scope+'/ce5',scope+'/ecad',scope+'/mechanical/HALO.FCStd')
 else:
  assert read('C-readback')['status']in ['REMOTE_VERIFIED','PARTIAL']
  verify()
  git('add','--',scope+'/'+folder)
 data=git('diff','--cached','--no-renames','--name-status',p).decode().splitlines()
 valid={rel(board(i,t))for i in [1,2,3]for t in ['kicad_pcb','kicad_sch','net']}|{'mechanical/HALO.FCStd','ecad/symbols/HALO_IC01.kicad_sym'}
 staged={q.split('\t')[1]:q.split('\t')[0]for q in data}
 assert all(n.startswith(scope+'/')and t in ('A','M')for n,t in staged.items())
 staged={n[len(scope)+1:]:t for n,t in staged.items()}
 if k=='C':
  assert {r for r,t in staged.items()if t=='M'}==valid
  assert all(n.startswith('ce5/') and not n.startswith(('ce5/_run/','ce5/__pycache__'))for n,t in staged.items()if t=='A')
  from logs import compare
  compare()
  assert {rel(x)for x in B.rglob('*')if x.is_file()and not x.is_relative_to(tmp)and not x.is_relative_to(B/'log')and '__pycache__' not in x.parts}=={n for n,v0 in staged.items() if v0=='A'}
  assert len(staged)<300
  unique([archived(n)for n in staged])
 else:
  assert set(staged)=={folder+n for n in [inner,outer,inner+'.sha256',outer+'.sha256',index]} and all(t=='A'for t in staged.values())
 ct=git('write-tree').decode().strip()
 tr=tree(ct)
 assert len(tr)==len(tree(p))+list(staged.values()).count('A')
 for n in staged:
  data1=(D/n).read_bytes()
  assert len(data1)<100*1024**2 and tr[n]==blob(data1),(n,tr[n],blob(data1))
 assert remote()==p and he()==p
 print('Staged',k,Counter(staged.values()),ct,now(),flush=True)
 msg='Trace three-board copper and power, bound safety service and independent isolation, anchor flex sweep' if k=='C' else 'Seal EA05 engineering originals, nested delivery and independent digests'
 print(git('commit','-m',task+' '+k+' | '+msg+' | NOT FOR FAB').decode()[:160],flush=True)
 assert not git('status','--porcelain','-uall')
 assert git('rev-parse','HEAD^','HEAD^{tree}').decode().split()==[p,ct]
 put(k+'-local',dict(commit=he(),parent=p,tree=ct,changes=Counter(staged.values()),at=now()))
def push(k,tag='',proto='HTTP/1.1'):
 safe();r=read(k+'-local');c=r['commit'];p=r['parent']
 assert not path(k+'-push'+tag).exists()
 assert remote()==p and he()==c and not git('status','--porcelain','-uall')
 assert git('rev-parse',c+'^').decode().strip()==p
 start=now();n=tmp/(k+'-stream'+tag+'.log')
 print('Starting normal FF push',k,c,start,flush=True)
 args=['git','-c','http.version='+proto,'-c','http.postBuffer=100663296','-c','http.lowSpeedLimit=128','-c','http.lowSpeedTime=600','-c','http.keepAliveIdle=10','-c','http.keepAliveInterval=5','-c','http.keepAliveCount=9','-c','pack.threads=2','-c','push.followTags=false','-c','push.recurseSubmodules=no','push','--porcelain','--progress','origin',c+':'+ref]
 with n.open('xb')as f:
  pr=sp.run(args,cwd=root,stderr=f,stdout=sp.PIPE,timeout=4500)
 tail=n.read_bytes();q=dict(commit=c,tree=r['tree'],parent=p,rc=pr.returncode,start=start,end=now(),stdout=pr.stdout.decode(errors='replace')[-420:],stderr=tail.decode(errors='replace')[-950:],stream_log_sha256=sha(tail),protocol='git fixed length '+proto+' requested, FF only')
 if tag:q['prior_failure']=dict(reason='See previous transport result',attempt=read(k+'-push'))
 put(k+'-push'+tag,q)
 print('push',k,pr.returncode,now(),q['stdout'],q['stderr'][-220:],flush=True)
 assert remote()==c
if __name__=='__main__' and sys.argv[1:] in [['submit','C'],['submit','A']]:
 k=sys.argv[2];stage(k);push(k)
