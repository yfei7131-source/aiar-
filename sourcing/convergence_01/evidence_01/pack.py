"""Local delivery builder. Project manifest covers tracked payload. Package adds an authenticated-by-digest Git receipt and reindexes the union. No mutation of source during verification."""
from fixed import *
window=0 if master else 3
role='FACT_00' if master else 'EVIDENCE_05'
def cmd(args,wd):return call(args,wd)
def write(n,s):Path(n).write_bytes((s.strip()+'\n').encode())
def outside():
 assert all(v['rc']==0 for v in access['commands'])
 assert root==Path(access['cwd'])
 assert not [v for v in git(window,'status','--porcelain=v1','-uall').decode().splitlines() if not v[3:].startswith(scope+'/')]

import zipfile, collections, posixpath, unicodedata
Z='ZYD_HALO_CONV_01_'+role
out=here/'delivery'
def index(files):
 assert 'MANIFEST.json' not in files and 'SHA256SUMS.txt' not in files
 m=dict(task=task,scope=scope,exclusions=['MANIFEST.json','SHA256SUMS.txt'],file_count=len(files),files=[dict(path=f,bytes=len(b),sha256=sha(b)) for f,b in sorted(files.items())])
 files['MANIFEST.json']=(json.dumps(m,indent=2,ensure_ascii=False)+'\n').encode()
 files['SHA256SUMS.txt']=''.join(sha(b)+'  '+n+'\n' for n,b in sorted(files.items())).encode()
 return files
def payload():
 return {f.relative_to(here).as_posix():f.read_bytes() for f in here.rglob('*') if f.is_file() and out not in f.parents}
def checks(fs):
 m=json.loads(fs['MANIFEST.json'])
 assert m['file_count']==len(m['files'])==len(fs)-2
 assert {i['path'] for i in m['files']}==set(fs)-{'SHA256SUMS.txt','MANIFEST.json'}
 for i in m['files']:
  b=fs[i['path']];assert len(b)==i['bytes'] and sha(b)==i['sha256']
 assert fs['SHA256SUMS.txt']==''.join(sha(b)+'  '+n+'\n' for n,b in sorted(fs.items()) if n!='SHA256SUMS.txt').encode()
 for n,b in fs.items():
  if n.endswith('.json'):json.loads(b)
 names=['ADMISSION.json','SIGNOFF.json','COMMANDS.json']+(['FACT_01_LEDGER.json','FACT_01_CONFLICTS.json','FACT_01_SOURCE_INDEX.json','validate_fact_ledger.py','VALIDATION_RESULTS.json'] if master else ['EVIDENCE_01_REGISTER.json','EVIDENCE_01_SOURCE_INDEX.json','RFQ_01_05_READINESS.json','CASH_EVIDENCE_DELTA.json'])
 assert all(n in fs for n in names)
 if master:assert json.loads(fs['VALIDATION_RESULTS.json'])['all_expected']
def seal():
 outside()
 assert obj('SIGNOFF.json')['task']==task
 fs=payload()
 for f in ['MANIFEST.json','SHA256SUMS.txt']:fs.pop(f,None)
 index(fs);checks(fs)
 for f in ['MANIFEST.json','SHA256SUMS.txt']:Path(f).write_bytes(fs[f])
 print('SEALED',len(fs))
def zipit(path,fs):
 with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for n,b in sorted(fs.items()):z.writestr(n,b)
def unpack(path):
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  seen=set()
  for item in z.infolist():
   n=item.filename
   assert item.orig_filename==n and '\\' not in n and ':' not in n and not n.startswith('/') and not item.is_dir() and (item.external_attr>>16)&0o170000!=0o120000
   assert all(p not in ('','.','..') and p==p.rstrip('. ') and not re.fullmatch('(?i)(con|prn|aux|nul|com[0-9]|lpt[0-9])',p.split('.')[0]) for p in n.split('/'))
   key=unicodedata.normalize('NFKC',n).casefold();assert key not in seen;seen.add(key)
  return {n:z.read(n) for n in z.namelist()}
def verify():
 outer=out/(Z+'_DELIVERY.zip');inside=Z+'.zip';aux=inside+'.sha256'
 fs=unpack(outer);assert set(fs)=={inside,aux}
 for n,b in fs.items():assert b==(out/n).read_bytes()
 assert fs[aux]==(sha(fs[inside])+'  '+inside+'\n').encode()
 inner=unpack(io.BytesIO(fs[inside]));checks(inner)
 receipt=json.loads(inner['GIT_RECEIPT.json'])
 tracked=payload();checks(tracked)
 assert set(inner)==set(tracked)|{'GIT_RECEIPT.json'}
 for n,b in tracked.items():
  assert sha(b)==receipt['tracked_sha256'][n]
  if n not in ['MANIFEST.json','SHA256SUMS.txt']:assert b==inner[n]
 assert git(window,'rev-parse',receipt['commit']+'^').decode().strip()==parent
 outside()
 assert set(git(window,'diff','--name-only',parent,receipt['commit']).decode().splitlines())==set(receipt['delta'])
 assert all(ls_tmp==blob(tracked[path[len(scope)+1:]]) for path,ls_tmp in ls(window,receipt['commit'],scope).items())
 return dict(task=task,stage='ARCHIVED',commit=receipt['commit'],parent=parent,remote=receipt['remote'],github_api=receipt['github_api'],delta=len(tracked),outside=0,inner_files=len(inner),inner_sha256=sha(fs[inside]),outer_sha256=sha(outer.read_bytes()),path=str(outer),CRC='PASS both',manifest_sha_paths_duplicates='PASS',prior_files='preserved',release=False)
def publish():
 assert not out.exists()
 outside();fs=payload();checks(fs)
 log=[]
 def run(*args,required=True):
  t=cmd(args,root);log.append(t)
  if required:assert t['rc']==0,t
  return t['stdout'].strip()
 assert run('git','rev-parse','HEAD')==parent and run('git','branch','--show-current')==branch
 assert run('git','ls-remote','origin','refs/heads/'+branch).split()[0]==parent
 assert not run('git','diff','--cached','--name-only')
 run('git','-c','core.autocrlf=false','add','--',scope+'/')
 delta=run('git','diff','--cached','--name-only').splitlines()
 assert set(delta)=={scope+'/'+k for k in fs},(delta,set(fs))
 def verify_tree(rev):
  tree=ls(window,rev,scope)
  assert set(tree)==set(delta)
  for n,b in fs.items():assert tree[scope+'/'+n]==hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),n
 verify_tree(run('git','write-tree'))
 run('git','-c','core.autocrlf=false','commit','-m',task+' '+obj('SIGNOFF.json')['title'],'--',scope+'/')
 commit=run('git','rev-parse','HEAD')
 assert run('git','rev-parse',commit+'^')==parent and set(run('git','diff','--name-only',parent,commit).splitlines())==set(delta)
 verify_tree(commit);outside()
 out.mkdir()
 dump(out/'CHECKPOINT.json',dict(stage='LOCAL_COMMIT',commit=commit,parent=parent,delta=delta))
 run('git','push','origin',commit+':refs/heads/'+branch,required=False)
 remote=run('git','ls-remote','origin','refs/heads/'+branch,required=False).split()
 api=run('gh','api','repos/yfei7131-source/aiar-/commits/'+commit,'--jq','.sha',required=False)
 receipt=dict(task=task,commit=commit,parent=parent,branch=branch,remote=remote[0] if remote else 'UNKNOWN',github_api=api,delta=delta,authorized_only=True,commands=log,tracked_sha256={n:sha(b) for n,b in fs.items()},coverage='Inner manifest and sums reindexed to include this post-commit receipt. Tracked manifest and sums identified above. All other tracked bytes unchanged.')
 receipt['readback_ok']=receipt['remote']==receipt['github_api']==commit
 dump(out/'GIT_RECEIPT.json',receipt)
 fs.pop('MANIFEST.json');fs.pop('SHA256SUMS.txt')
 fs['GIT_RECEIPT.json']=(out/'GIT_RECEIPT.json').read_bytes();index(fs);checks(fs)
 ip=out/(Z+'.zip');zipit(ip,fs);checks(unpack(ip))
 aux=out/(ip.name+'.sha256');write(aux,sha(ip.read_bytes())+'  '+ip.name)
 assert aux.read_text().split()==[sha(ip.read_bytes()),ip.name]
 zipit(out/(Z+'_DELIVERY.zip'),{p.name:p.read_bytes() for p in (ip,aux)})
 rec=verify();dump(out/'CHECKPOINT.json',rec);print(json.dumps(rec,ensure_ascii=False))
if __name__=='__main__':
 if sys.argv[1]=='seal':seal()
 elif sys.argv[1]=='verify':print(json.dumps(verify(),ensure_ascii=False))
 elif sys.argv[1]=='publish':publish()
