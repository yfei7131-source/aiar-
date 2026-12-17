"""One-scope candidate publisher. Keep logs outside the Git snapshot to avoid self-reference."""
from ed import *
from verify_delivery import (INDEX,BRANCH,CENTRAL,CONTRACT,INNER,M,OUTER,PARENT,PTREE,RECEIPT,REPO,S,SCOPE,SIDE,
                             TASK,ghblob,innercheck,parse_index,readback,sidefile,validate)
from guards import strict,ensure,unique,unzip
import zipfile
BASE=set(obj(INDEX)["assets"])|{INDEX}
delivery=D/'delivery'
journal=delivery/'TRANSFER.json'
ref='refs/heads/'+branch
def regular(p):
 ensure(not p.is_symlink() and not getattr(p.lstat(),'st_file_attributes',0)&1024,'link or reparse point')
def create(p,b):
 ensure(p.parent in (D,delivery) and not p.exists() and not p.is_symlink(),'new files only '+p.name)
 with p.open('xb') as out:out.write(b)
 ensure(p.read_bytes()==b,'write mismatch '+p.name)
def source(sealed):
 fs={}
 def walk(d):
  for p in sorted(d.iterdir()):
   regular(p)
   if p==delivery:continue
   if p.is_dir():walk(p)
   else:
    ensure(p.is_file() and p.stat().st_nlink==1,'not a regular independent file')
    fs[rel(p)]=p.read_bytes()
 walk(D)
 unique(list(fs))
 ensure(set(fs)==(BASE|{M,S} if sealed else BASE),'unexpected member set')
 return fs
def zipbytes(mapping):
 unique(list(mapping));f=io.BytesIO()
 dt=datetime.datetime.fromisoformat(obj('SIGNOFF.json')['time_utc'])
 with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for n,b in sorted(mapping.items()):
   info=zipfile.ZipInfo(n,dt.timetuple()[:6]);info.create_system=3
   info.external_attr=0o100644<<16
   z.writestr(info,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
 data=f.getvalue()
 ensure(unzip(data)==mapping,'ZIP byte comparison')
 return data
def snapshot(info):
 # Scratch journal belongs to this execution, never a member of either ZIP.
 if journal.exists():
  regular(journal);ensure(journal.stat().st_nlink==1,'journal alias')
  ensure(obj(journal)['task']==task and obj(journal)['seal_code_sha256']==sha((D/'seal.py').read_bytes()),'foreign journal')
 p=delivery/('state_'+str(time.time_ns())+'.json')
 create(p,enc(info));p.replace(journal)
def record(j,k,args,timeout=120):
 if k in j['commands']:
  ensure(k.startswith(('remote_','blob_','post_status')),'command already recorded '+k)
  j.setdefault('previous_readback',[]).append(j['commands'].pop(k))
 t=execute(args,root,timeout)
 j['commands'][k]=t;snapshot(j)
 print(k,'rc',t['rc'],'seconds',t['elapsed_s'],flush=True)
 if t['rc']!=0:raise RuntimeError(k+' '+str(t['rc'])+' '+t['stderr'][:300])
 return t['stdout'].strip()
def g(j,k,*a):return record(j,k,['git',*a])
def api(j,k,path,query=None):
 argv=['gh','api','--method','GET','repos/'+REPO+'/'+path]
 if query:argv+=['--jq',query]
 return strict(record(j,k,argv))
def check_remote(j,key,target):
 ensure(g(j,key,'ls-remote','--exit-code','origin',ref).split()==[target,ref],'remote branch drift')
def ready(j):
 ensure(j['task']==task and j['seal_code_sha256']==sha((D/'seal.py').read_bytes()),'journal mismatch')
 fs=source(True);blobs=innercheck(fs)
 ensure(j['frozen']==blobs,'changed since freeze')
 return fs,blobs
def initialize():
 guard()
 ensure(not journal.exists() and not any((delivery/n).exists() for n in (INNER,SIDE,RECEIPT,OUTER,'CHECKPOINT.json')),'existing transfer')
 fs=source(False)
 ensure(not git('diff','--cached','--name-only'),'existing staged work')
 ensure(git('remote','get-url','origin').decode().strip()=='https://github.com/'+REPO+'.git','wrong remote')
 ensure(git('rev-parse','HEAD^{tree}').decode().strip()==PTREE,'wrong base')
 table=[dict(path=n,bytes=len(b),sha256=sha(b),git_blob=blob(b)) for n,b in sorted(fs.items())]
 fs[M]=enc(dict(task=task,scope=scope,branch=branch,parent=parent,tree_of_parent=PTREE,contract_blob=CONTRACT,file_count=len(table),total_bytes=sum(r['bytes'] for r in table),files=table,exclude=[M,S]))
 fs[S]=(''.join(sha(fs[n])+'  '+n+'\n' for n in sorted(fs))).encode('utf8')
 blobs=innercheck(fs)
 ensure(not git('ls-files','-z','--cached','--',scope+'/'),'already tracked')
 ensure({p.decode() for p in git('ls-files','--others','--exclude-standard','-z','--',scope+'/').split(b'\0') if p}=={scope+'/'+n for n in BASE},'untracked boundary')
 create(D/M,fs[M]);create(D/S,fs[S])
 ensure(source(True)==fs,'freeze changed')
 j=dict(task=task,seal_code_sha256=sha(fs['seal.py']),started=now(),frozen=blobs,commands={},git=dict(repository=REPO,branch=branch,parent=parent,base_tree=PTREE,commit=None,tree=None,local_verified=False,remote_verified=False,status='BLOCKED',blocker='publication not executed'),phase='FROZEN',events=[])
 for p in sorted(delivery.glob('RESUME_*.json')):
  t=obj(p)
  if t['argv']==['git','ls-remote','--exit-code','origin',ref] and t['stdout'].split()==[parent,ref] and t['rc']==0:j['commands'][p.stem]=t
 snapshot(j)
 print('Candidate freeze',len(table),'manifest entries',len(fs)-1,'checksums',len(fs),'members',sum(map(len,fs.values())),'bytes')
def added(text,blobs):
 lines=text.splitlines()
 ensure(len(lines)==len(blobs) and set(lines)=={'A\t'+k for k in blobs},'diff not additions under authorized directory')
def commit(j,fs,blobs):
 guard()
 ensure(j['phase']=='FROZEN','check transfer state')
 ensure(g(j,'before_branch','branch','--show-current')==branch and g(j,'before_commit','rev-parse','HEAD')==parent and g(j,'before_tree','rev-parse','HEAD^{tree}')==PTREE,'base drift')
 ensure(g(j,'before_remote','remote','get-url','origin')=='https://github.com/'+REPO+'.git','remote drift')
 ensure(not g(j,'before_index','diff','--cached','--name-only'),'index not empty')
 check_remote(j,'before_remote_ref',parent)
 targets=[scope+"/"]
 g(j,'scoped_add','-c','core.autocrlf=false','add','--',*targets)
 added(g(j,'index_delta','diff','--cached','--name-status','--no-renames',parent),blobs)
 ix=g(j,'index_blobs','ls-files','--stage','--',scope+'/').splitlines()
 ensure(len(ix)==len(blobs) and set(ix)=={'100644 '+h+' 0\t'+n for n,h in blobs.items()},'index mismatch')
 ensure(not g(j,'before_commit_drift','diff','--name-only') and source(True)==fs,'unstaged drift')
 guard()
 g(j,'commit','-c','core.autocrlf=false','commit','--only','-m','DEC-197 INT-02 digital engineering OD367 partial candidate, NOT FOR FAB','--',*targets)
 j['phase']='LOCAL_COMMIT_CREATED';snapshot(j)
 local(j,fs,blobs)
def local(j,fs,blobs):
 ensure(j['phase']=='LOCAL_COMMIT_CREATED','no local commit')
 h,t,p=g(j,'local_head','show','-s','--format=%H %T %P','HEAD').split()
 ensure(p==parent and h!=parent,'parent drift')
 added(g(j,'local_compare','diff','--name-status','--no-renames',parent,h),blobs)
 ensure(parse_index(g(j,'local_blobs','ls-tree','-r',h,'--',scope+'/'))==blobs,'Git object bytes')
 ensure(not g(j,'worktree_after_commit','status','--porcelain=v1','-uall'),'workspace drift')
 j['git'].update(local_verified=True,tree=t,commit=h,status='LOCAL_ONLY',blocker='No verified GitHub receipt yet.')
 j['phase']='LOCAL_VERIFIED';snapshot(j)
 print('Local',h,t,'all scoped',len(blobs),flush=True)
def push(j,fs,blobs):
 ensure(j['phase']=='LOCAL_VERIFIED' and j['git']['local_verified'],'unverified commit')
 h=j['git']['commit']
 ensure(g(j,'push_branch','branch','--show-current')==branch and g(j,'push_head','rev-parse','HEAD')==h,'local drift')
 ensure(g(j,'push_target','remote','get-url','--push','origin')=='https://github.com/'+REPO+'.git','push URL')
 ensure(not g(j,'push_status','status','--porcelain=v1','-uall') and source(True)==fs,'drift before push')
 check_remote(j,'push_precondition',parent)
 g(j,'push','-c','push.followTags=false','push','--porcelain','origin',h+':'+ref)
 j['phase']='PUSHED';j['git'].update(status='REMOTE_UNVERIFIED',blocker='awaiting independent read commands')
 snapshot(j)
def remote(j,fs,blobs):
 ensure(j['phase']=='PUSHED','no successful push recorded')
 v=j['git'];h=v['commit'];t=v['tree']
 check_remote(j,'remote_ref',h)
 c=api(j,'remote_commit','git/commits/'+h,'{sha:.sha,tree:.tree.sha,parents:[.parents[].sha]}')
 ensure(c==dict(sha=h,tree=t,parents=[parent]),'parent or tree discrepancy')
 api(j,'remote_tree','git/trees/'+t+'?recursive=1','{sha:.sha,truncated:.truncated,files:[.tree[]|select(.path|startswith("'+scope+'/"))|{path:.path,mode:.mode,type:.type,sha:.sha,size:.size}]}')
 api(j,'remote_compare','compare/'+parent+'...'+h,'{base:.base_commit.sha,merge_base:.merge_base_commit.sha,head:.commits[-1].sha,status:.status,ahead_by:.ahead_by,behind_by:.behind_by,total_commits:.total_commits,files:[.files[]|{filename:.filename,status:.status,sha:.sha}]}')
 for tag,name in [('manifest',M),('sums',S),('signoff','SIGNOFF.json'),('candidate_land','ecad/footprints/HALO_R6R3_REAL.pretty/WSON6_CSD85301Q2_IPC.kicad_mod'),('transient','spice/stagger.cir')]:
  api(j,'blob_'+tag,'git/blobs/'+blobs[scope+'/'+name],'{sha:.sha,size:.size,encoding:.encoding,content:.content}')
 g(j,'post_status','status','--porcelain=v1','-uall')
 candidate=dict(v,status='REMOTE_VERIFIED',remote_verified=True,remote_files=len(blobs),blocker=None)
 readback(candidate,j['commands'],fs,blobs)
 j['git']=candidate;j['phase']='REMOTE_VERIFIED';snapshot(j)
 print('Remote hash, parent, tree and Compare confirmed',h,t,len(blobs))
def pack(j,fs,blobs):
 v=j['git'];ensure(j['phase']=='REMOTE_VERIFIED' or (j.get('error') and not v['remote_verified']),'unresolved transfer')
 readback(v,j['commands'],fs,blobs)
 ensure(source(True)==fs,'changed')
 def save(n,b):
  p=delivery/n
  if p.exists():
   regular(p);ensure(p.read_bytes()==b,'existing artifact differs '+n)
  else:create(p,b)
 save(INNER,zipbytes(fs))
 b=(delivery/INNER).read_bytes()
 ensure(unzip(b)==fs,'persisted inner')
 innercheck(unzip(b))
 save(SIDE,sidefile(b))
 sign=strict(fs['SIGNOFF.json'])
 inner=dict(name=INNER,bytes=len(b),sha256=sha(b),members=len(fs),sidecar=SIDE,manifest_sha256=sha(fs[M]),sums_sha256=sha(fs[S]))
 names=sorted([INNER,SIDE,RECEIPT])
 if 'receipt_time' not in j:j['receipt_time']=now();snapshot(j)
 receipt=dict(task=task,decision='DEC-195..197',candidate=version,unified=pins['unified'],time_utc=j['receipt_time'],scope=scope,contract=pins['contract'],trees=ad['source_locks'],fixed_input_sha256=sha(fs['T0.json']),source_index_sha256=sha(fs[INDEX]),inner=inner,outer_members=names,git=v,commands=j['commands'],publisher_steps=j['events'],failed_attempts=j.get('failed_attempts',[]),previous_readback=j.get('previous_readback',[]),tests=sign['tests'],verdict=sign['stage_exit'],review=sign['review'],release=False,scope_note='Only inner candidate files committed. Receipt records transport. Outer integrity rechecked after closure outside its own bytes.')
 save(RECEIPT,enc(receipt))
 save(OUTER,zipbytes({n:(delivery/n).read_bytes() for n in names}))
 result=validate(delivery/OUTER,fs)
 ensure(unzip((delivery/OUTER).read_bytes())=={n:(delivery/n).read_bytes()for n in names},'outer/independent on disk members')
 save('CHECKPOINT.json',enc(result))
 print(json.dumps(result,ensure_ascii=False,indent=2))
def main():
 regular(delivery)
 ensure(D==Path.cwd() and task==TASK and scope==SCOPE and parent==PARENT and branch==BRANCH and C['repo']==REPO,'location')
 ensure(len(sys.argv)==2,'explicit single operation')
 op=sys.argv[1]
 if op=='--freeze':initialize();return
 ensure(op in ('--commit','--push','--readback','--pack'),'operation')
 j=obj(journal);fs,blobs=ready(j)
 if op=='--pack':
  pack(j,fs,blobs);return
 ensure(not (delivery/OUTER).exists(),'already delivered')
 j['events'].append(dict(utc=now(),argv=['python','-B','seal.py',op],from_phase=j['phase']))
 try:
  {'--commit':commit,'--push':push,'--readback':remote}[op](j,fs,blobs)
 except Exception as e:
  j['error']=str(e);j['git']['blocker']=str(e)
  j.setdefault('failed_attempts',[]).append(dict(utc=now(),step=op,phase=j['phase'],error=str(e)))
  snapshot(j);raise
if __name__=='__main__':main()
