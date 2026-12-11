"""IC01-R1-Z. Run with python -B from this authorized research directory, using the four sibling repositories at fixed objects."""
from pathlib import Path
import subprocess as sp, hashlib, sys, os, json, csv, io, re, datetime as dt, shutil
window=2
roles=[["aiar_master_r5r6r3","ee3afb9047511f90f721842d8a38535f746364a5","engineering/master_r5_r6_r3/ic01_r1y_closure","engineering/master_r5_r6_r3/ic01_r1z_closure","agent/master-r5-r6-r3","00_MASTER"],["aiar-fw-02","c9eb00fadb57df8638746f88c568bddbc5ca0fff","firmware/docs/ic01_r1y","firmware/docs/ic01_r1z","agent/fw-02","02_FW"],["_halo_me02_wt","fc87a044cb28d9666f4b2b67eabf18cf1f6850e2","engineering/me/ic01_r1x","engineering/me/ic01_r1z","agent/me-02","04_ME"],["aiar-scm-02","001fd2a2ccd0e1c0116f87d5d6874956dc61fe17","sourcing/ic01_r1x","sourcing/ic01_r1z","agent/scm-02","05_SCM"]]
central=[["bac36330b54efba88e126e4b0e221e3ad867aebb","STATE.md","d068c4353e9e92467b1ff261b7a997bd01622676"],["bac36330b54efba88e126e4b0e221e3ad867aebb","research/INT-02/CR01-R5-R6-R3/IC01-R1-Z/TASK_PLAN_AND_PROMPTS.md","d9a7a1b5f33faff8e6bbb7df3f6eee3857949452"],["bac36330b54efba88e126e4b0e221e3ad867aebb","research/INT-02/CR01-R5-R6-R3/IC01-R1-Z/CODEX_SINGLE_WINDOW_OVERRIDE.md","3387157fa2a01152ba5e9cbe4fc9b193d7596cb1"],["bac36330b54efba88e126e4b0e221e3ad867aebb","research/INT-02/CR01-R5-R6-R3/IC01-R1-Z/PROMPT_QA_REPORT.md","094efff1024f700bb496571c3699a300f64f1b05"],["bac36330b54efba88e126e4b0e221e3ad867aebb","research/INT-02/CR01-R5-R6-R3/IC01-R1-Y/CENTRAL_REVIEW.md","fba9513592febddb7a77157f92058286d5f15945"],["98622a5ba2def0882f2a435cea3d8b994c524ea1","research/PROMPT-QA/PROMPT_QA_V1.0.md","dd034304425696daa5f3883c36d4a04ef03fffae"],["15effdf8c90ffaaa5c177022637c9a337e193d42","research/GOVERNANCE/RD-REFORM-V1/CONVERGENCE_AND_PATH_V1.md","9a0b63dba69f8709f379a81345996e5386f6fa5e"],["b519e93d2c0675047263241965c16aa751276254","research/PRODUCT/COST_GATE_V2.0.md","bda91732430b008ec65e8c088b14aa2df4f63731"],["95d4b341e091c31ddc45ce35d80e5cfa8e9bc463","research/INT-02/CR01-R5-R6-R3/IC01-R1-Y/TASK_PLAN_AND_PROMPTS.md","f5a4eb77fc899537b2153dd34e0c4307598287c7"]]
here=Path(__file__).resolve().parent
name,parent,old,scope,branch,role=roles[window]
root=here.parents[len(Path(scope).parts)-1]
assert here==root/scope and Path.cwd()==here and not sys.flags.optimize
base=root.parent
task='IC01-R1-Z-'+role[:2]
pcb='1db37ef340f7be0386f54af3e274f8d554732c5b'
fw='0ca5e6a92f374685f47fc159b5b1de563b187904'
prod='research/INT-01/R0/extracted/INT-01F/WORKLOAD_ESTIMATE.csv'
freecad='/mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd'
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def sha(x):return hashlib.sha256(x).hexdigest()
def dump(n,x):Path(n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
def obj(n):return json.loads(Path(n).read_bytes())
def write(n,s):Path(n).write_text(s.strip()+'\n',encoding='utf8',newline='\n')
def table(n,rows):
 with open(n,'w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def csvread(d):return list(csv.DictReader(io.StringIO(d.decode('utf-8-sig'))))
def git(i,*args):return sp.check_output(['git','-C',base/roles[i][0],*args])
def raw(i,path,c=None):return git(i,'show',(c or roles[i][1])+':'+path)
def prev(i,f):return raw(i,roles[i][2]+'/'+f)
def oldjson(i,f):return json.loads(prev(i,f))
def cmd(args,wd=here,env=None):
 cp=sp.run(args,cwd=wd,capture_output=True,timeout=150,env=env)
 def txt(b):return b.decode('utf-16le' if b[:4]==b'w\x00s\x00' else 'utf-8',errors='replace').strip()
 return dict(argv=list(map(str,args)),cwd=os.path.relpath(wd,here).replace('\\','/'),rc=cp.returncode,stdout=txt(cp.stdout),stderr=txt(cp.stderr))
def ls(i,c,path):
 return {a.split('\t')[1]:a.split()[2] for a in git(i,'ls-tree','-r',c,'--',path).decode().splitlines()}
def checked(i,c,path,expect=None):
 b=raw(i,path,c)
 h=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
 if expect:assert expect==h,(path,expect,h)
 return dict(commit=c,path=path,blob=h,sha256=sha(b),bytes=len(b))
def preflight():
 assert not list(here.glob('ZYD*')) and not list(base.glob('ZYD_HALO_IC01_R1_Z_'+role+'*'))
 logs=[]
 def check(*a,wd=here,env=None,required=True):
  x=cmd(a,wd,env);logs.append(x)
  if required:assert x['rc']==0,x
  return x['stdout']
 assert check('git','branch','--show-current')==branch
 assert check('git','rev-parse','HEAD')==parent
 assert check('git','remote','get-url','origin')=='https://github.com/yfei7131-source/aiar-.git'
 assert check('git','ls-remote','origin','refs/heads/'+branch).split()[0]==parent
 assert check('gh','repo','view','yfei7131-source/aiar-','--json','viewerPermission','-q','.viewerPermission') in ('WRITE','MAINTAIN','ADMIN')
 assert not check('git','diff','--cached','--name-only',wd=root)
 assert not check('git','ls-tree','-r',parent,scope,wd=root)
 status=check('git','status','--porcelain=v1','-uall',wd=root)
 status=git(window,'status','--porcelain=v1','-uall').decode()
 prior={s[3:]:sha((root/s[3:]).read_bytes()) for s in status.splitlines() if not s[3:].startswith(scope+'/') and (root/s[3:]).is_file()}
 assert window==2 or not prior,prior
 check('git','push','--dry-run','origin',parent+':refs/heads/'+branch,wd=root)
 check('python','-V')
 for a in [['ngspice','--version'],['kicad-cli','version'],['gcc','-dumpfullversion'],['g++','-dumpfullversion'],['python3','-B','-c','import pcbnew; print(pcbnew.GetBuildVersion())'],[freecad,'-c','import FreeCAD; print(FreeCAD.Version()[:3])'],['free','-m']]:
  check('wsl.exe','-e',*a)
 check('C:/codex-tools/kicad-10.0.7/bin/kicad-cli.exe','version')
 s='C:/codex-tools/glasses-idf'
 env=dict(os.environ,IDF_PATH=s+'/sdk/esp-idf-v5.4.3',IDF_PYTHON_ENV_PATH=s+'/venv',IDF_TOOLS_PATH=s,PYTHONUTF8='1')
 check(s+'/venv/Scripts/python.exe','-B',env['IDF_PATH']+'/tools/idf.py','--version',env=env,required=False)
 check(s+'/unpacked/xtensa-esp-elf/bin/xtensa-esp-elf-gcc.exe','--version',required=False)
 check('powershell.exe','-NoProfile','-Command','Get-CimInstance Win32_OperatingSystem | Select-Object TotalVisibleMemorySize,FreePhysicalMemory | ConvertTo-Json')
 assert shutil.disk_usage(here).free>100*1024**2
 ix=[checked(0,c,f,h) for c,f,h in central]
 ix.append(checked(0,central[-1][0],prod))
 assert 'PQ-07' in raw(0,central[5][1],central[5][0]).decode()
 anchors=set(re.findall('[a-f0-9]{40}',b'\n'.join(raw(0,f,c) for c,f,h in central if f.endswith(('TASK_PLAN_AND_PROMPTS.md','CENTRAL_REVIEW.md'))).decode()))
 reports=[]
 for i,(folder,c,d,*_) in enumerate(roles):
  tree=ls(i,c,d)
  # git archive not used. Batch reads preserve object bytes including existing CRLF.
  q=sp.check_output(['git','-C',base/folder,'cat-file','--batch'],input=''.join(h+'\n' for h in tree.values()).encode())
  stream=io.BytesIO(q); records={}
  for path,h in tree.items():
   head=stream.readline().split();assert head[0].decode()==h and head[1]==b'blob'
   data=stream.read(int(head[2]));assert stream.read(1)==b'\n'
   assert hashlib.sha1(b'blob '+head[2]+b'\0'+data).hexdigest()==h
   rec=dict(commit=c,path=path,blob=h,sha256=sha(data),bytes=len(data),contract_anchor=h in anchors)
   ix.append(rec);records[path]=rec
  m=oldjson(i,'MANIFEST.json')
  errs=[]
  for row in m['files']:
   f=row.get('rel_path',row.get('path',''));f=f if f.startswith(d+'/') else d+'/'+f
   if records.get(f,{}).get('sha256')!=row['sha256']:errs.append(f)
  pins=[x['path'] for x in records.values() if x['contract_anchor']]
  assert len(pins)>=[6,4,6,5][i],pins
  reports.append(dict(fixed=c,files=len(records),pinned=len(pins),manifest_count=len(m['files']),historical_manifest_differences=errs))
 for f,h in {(t['source_path'],t['source_blob']) for t in oldjson(0,'Y0_UNIFIED_REFDES_LEDGER.json')['rows'] if t['in_formal_338']}:
  ix.append(checked(0,pcb,f,h))
 for x in oldjson(1,'FIXED_INPUT_INDEX.json')['pinned_inputs']:
  if x['commit']==fw:ix.append(checked(1,fw,x['path'],x['git_blob_sha1']))
 assert len([x for x in ix if x['commit']==pcb])==3 and any(x['commit']==fw for x in ix)
 dump('FIXED_INPUT_INDEX.json',dict(task=task,branch=branch,parent=parent,scope=scope,central=central[0][0],dynamic_Z_consumed=False,read_method='git ls-tree -r <commit> -- <scope> + git cat-file --batch + git show <commit>:<path>, raw SHA-1 blob and SHA-256 recomputed. Exact commands in preflight.py.',reports=reports,files=ix))
 dump('PREFLIGHT.json',dict(task=task,time=now(),serial=1,commands=logs,prior_outside_scope=prior,disk_free_bytes=shutil.disk_usage(here).free,logical_processors=os.cpu_count(),idf_environment={k:env[k] for k in ['IDF_PATH','IDF_PYTHON_ENV_PATH','IDF_TOOLS_PATH']},idf_limit='Initial unconfigured idf.py reported missing default python_env. Existing venv only, version smoke test, dirty SDK. No build or deployment.',PQ07='PASS scoped fixed-object analysis • '+['3V3 direct only; 3.00 V hard / 3.05 V margin; reverse per branch strictly <10 mA, forward SOA separate; compare matched envelopes only','proactive gate only; no polling as protection; 6 CE retained; fail closed on unknowns','fixed UID and body vs land vs courtyard; 0.8 mm ordinary TH; no route generation','mounted demand separate from MOQ and delivered cash; 240+150 once; quotes must be attributable'][window],PQ10='PASS only for listed available local research tools and isolated path, remote read + push dry run. Target/hardware NOT_RUN. Quotes/vendor guarantees unverified.'))
 print(task,reports,prior)
if __name__=='__main__':preflight()
