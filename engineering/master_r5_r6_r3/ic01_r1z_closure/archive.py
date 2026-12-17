"""Local delivery builder. Project manifest covers tracked payload. Package adds an authenticated-by-digest Git receipt and reindexes the union. No mutation of source during verification."""
from preflight import *
import zipfile, collections, posixpath, unicodedata
Z='ZYD_HALO_IC01_R1_Z_'+role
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
 for pref in ('Z0_','Z1_','Z2_','SIGNOFF.json','GATE_AND_DEFECT_MATRIX.json','FIXED_INPUT_INDEX.json','NATIVE_COMMAND_EXECUTION_LOG.json'):
  assert len([x for x in fs if x.startswith(pref)])==1,pref
def outside():
 for f,h in obj('PREFLIGHT.json')['prior_outside_scope'].items():assert sha((root/f).read_bytes())==h
def seal():
 details=obj('OUTCOME.json')
 for stage in ['PREFLIGHT.json','FIXED_INPUT_INDEX.json']:assert obj(stage)['task']==task
 outside()
 meta=dict(task=task,branch=branch,parent=parent,path=scope,decision='DEC-139..144 / DEC-135 stop',serial=True,central=central[0][0],signer='Codex local research self-check only',production_change=False,formal='SNAP-1 BLOCKED | NOT FROZEN / NOT FOR FAB | FINAL absent',WBS='36/100 primary, 75 historical, formal 2/11=18.18% unchanged',remaining=details,actual_commit='See GIT_RECEIPT.json inside closed package; post-commit receipt avoids self-reference.',validation=dict(local=details['test'],manufacturer='LIMITED_REFERENCES_ONLY / CRITICAL GUARANTEES BLOCKED',independent_native='NOT_RUN',physical='NOT_RUN'))
 dump('SIGNOFF.json',meta)
 dump('GATE_AND_DEFECT_MATRIX.json',dict(task=task,inherited='All 38 gates and DEC-01..144 preserved. No closure by inheritance. '+meta['formal'],WBS=meta['WBS'],roots=details['roots'],M09='FAIL',T02='OPEN',TB6='per branch absolute reverse <10 mA legacy test; unqualified absolute peak cannot be signed; forward SOA OPEN',PVT='BLOCKED incl DCIR, effective C, SOA, DET/CMRR, low OD MAX',unfrozen='D08-B/35ms/2ms/4ms/135/155mW',cost='2000 hard / 1500 goal, 240+150, BLOCKED',mechanical='≤50g hard / <40g target, 8% once, binocular optics 6–8 g final only, 0.8 mm ordinary TH. NO board, appearance, APG or acoustic change',PCB='338/86/0/815/189 unchanged',product='A0 no display. Four cells, USB-C, independent charging, two quick releases, brow FPC, rear interface, near-ear audio, dual mics, identifiable flush camera and privacy state, no brow light retained.',other='01 isolated, 03 HOLD, 06 read-only, INFRA BLOCKED, no PERF, no ECO/routing/merge/purchase/deploy/energize/stage change'))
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
 run('git','-c','core.autocrlf=false','commit','-m',task+' '+obj('OUTCOME.json')['title'],'--',scope+'/')
 commit=run('git','rev-parse','HEAD')
 assert run('git','rev-parse',commit+'^')==parent and set(run('git','diff','--name-only',parent,commit).splitlines())==set(delta)
 verify_tree(commit);outside()
 out.mkdir()
 dump(out/'CHECKPOINT.json',dict(stage='LOCAL_COMMIT',commit=commit,parent=parent,delta=delta))
 run('git','push','origin',commit+':refs/heads/'+branch,required=False)
 remote=run('git','ls-remote','origin','refs/heads/'+branch,required=False).split()
 api=run('gh','api','repos/yfei7131-source/aiar-/commits/'+commit,'--jq','.sha',required=False)
 receipt=dict(task=task,commit=commit,parent=parent,branch=branch,remote=remote[0] if remote else 'UNKNOWN',github_api=api,delta=delta,authorized_only=True,commands=log,tracked_sha256={n:sha(b) for n,b in fs.items()},coverage='Inner manifest and sums reindexed to include this post-commit receipt. Tracked manifest and sums identified above. All other tracked bytes unchanged.')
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
