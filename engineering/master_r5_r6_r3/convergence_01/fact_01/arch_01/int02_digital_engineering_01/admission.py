C={"repo":"yfei7131-source/aiar-","central":"79e7cb6001596d641ad804a1daf587e9d3413e7f","ctree":"142c97cdb571d26b0b09df1d7b04f5fc1c019eeb","file":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-DIGITAL-ENGINEERING-01/DIGITAL_ENGINEERING_EXECUTION_CONTRACT_AND_PROMPT_QA.md","blob":"8dc76bbb88df3a136577c887ca442ca0bcf64207","spec":"research/GOVERNANCE/RD-REFORM-V1/HALO_UNIFIED_ENGINEERING_CANDIDATE_V1.0.md","specblob":"4b000c84cf69b6f4d61588fd815a6acb7dc2d266","branch":"agent/master-r5-r6-r3","parent":"44335f47532618ae3ec6d2f1f2b09656720e0c93","ptree":"84103786ba02473ab178a04e7a71d479ce65b278","scope":"engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01","scm":"6413ffaf2c5bbd38785ba6894979b796e631a1f4","me":"7889353b38a07405ac89578a6fae5d43aa3c576d","root":"D:/AI-AR眼镜/产品设计/AI眼镜/aiar_master_r5r6r3","locks":[["79e7cb6001596d641ad804a1daf587e9d3413e7f","research/INT-02/CR01-R5-R6-R3/HALO-INT02-DIGITAL-ENGINEERING-01/DIGITAL_ENGINEERING_EXECUTION_CONTRACT_AND_PROMPT_QA.md","8dc76bbb88df3a136577c887ca442ca0bcf64207"],["79e7cb6001596d641ad804a1daf587e9d3413e7f","research/GOVERNANCE/RD-REFORM-V1/HALO_UNIFIED_ENGINEERING_CANDIDATE_V1.0.md","4b000c84cf69b6f4d61588fd815a6acb7dc2d266"],["a8871830a0295694ddad0be297a879d4a3d58944","research/INT-02/CR01-R5-R6-R3/HALO-INT02-DIGITAL-ENGINEERING-01/DIGITAL_ENGINEERING_CONTRACT_DRAFT.md","413964685ea051c0488b577851fdc9d783793b91"],["a8871830a0295694ddad0be297a879d4a3d58944","research/INT-02/CR01-R5-R6-R3/HALO-INT02-CONVERGENCE-01/CENTRAL_REVIEW_DEC192_193.md","2b5281e94213bc1620dd45652eee6cba4fca45de"],["a8871830a0295694ddad0be297a879d4a3d58944","research/GOVERNANCE/RD-REFORM-V1/HALO_STAGE_DRIVEN_RD_V1.0.md","860b07468168fe72cdc58b7d3021db15e277c949"],["a8871830a0295694ddad0be297a879d4a3d58944","research/GOVERNANCE/RD-REFORM-V1/WBS_EVIDENCE_V1.json","32cd8f6694ea3dfe0cd87172c4df9befa0a1718d"],["a8871830a0295694ddad0be297a879d4a3d58944","research/INT-02/CR01-R5-R6-R3/HALO-INT02-CONVERGENCE-01/STAGE_EXECUTION_CONTRACT_AND_PROMPT_QA.md","14411c4560a2215748acd109bd100fd9de36fdf4"]],"pre":"a8871830a0295694ddad0be297a879d4a3d58944","ec":"engineering/master_r5_r6_r3/eco_staging_candidate/","arch":"engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/","old":"engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_convergence_01/","linux":"/mnt/d/AI-AR眼镜/产品设计/AI眼镜/aiar_master_r5r6r3/engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_digital_engineering_01"}
from pathlib import Path
import hashlib,base64,subprocess as sp,sys,datetime,time,os,json,re,io,zipfile
R=Path.cwd()
S=R/C['scope']
assert sys.flags.optimize==0 and R.as_posix()==C['root'] and not S.exists()
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
log=[];t0=utc()
def run(a,binary=False):
 t=time.perf_counter();x=sp.run(a,capture_output=True,timeout=80);b=x.stdout
 l=dict(argv=a,start_offset='sequence '+str(len(log)),elapsed_s=round(time.perf_counter()-t,3),rc=x.returncode,stderr=x.stderr.decode('utf8','replace'))
 if binary:l.update(bytes=len(b),sha256=sha(b))
 else:l['stdout']=b.decode('utf-8').strip()
 log.append(l)
 assert x.returncode==0,l
 return b if binary else l['stdout']
def g(*a):return run(['git',*a])
def api(p):return json.loads(run(['gh','api','--method','GET','repos/'+C['repo']+'/'+p],True))
P=C['parent'];branch=C['branch'];M=C['me'];SC=C['scm']
assert g('rev-parse','HEAD')==P and g('rev-parse','HEAD^{tree}')==C['ptree'] and g('branch','--show-current')==branch
assert not g('status','--porcelain=v1','-uall') and not g('ls-tree','-r',P,'--',C['scope'])
assert g('remote','get-url','origin')==g('remote','get-url','--push','origin')=='https://github.com/'+C['repo']+'.git'
g('--version')
assert g('ls-remote','--exit-code','origin','refs/heads/'+branch).split()[0]==P
assert run(['gh','repo','view',C['repo'],'--json','viewerPermission','--jq','.viewerPermission']) in ('ADMIN','WRITE','MAINTAIN')
assert json.loads(run(['gh','api','--method','GET','repos/'+C['repo']+'/rules/branches/'+branch.replace('/','%2F'),'--jq','[.[]|.type]']))==[]
trees={C['central']:C['ctree'],C['pre']:'0a42194d727db429ac25c3a4a4c3cfda104e18f7',P:C['ptree'],SC:'406d6aea15d4c6e8edbe8bd4edffc7f9aca50219',M:'340de60218311db7309977e715d576e78cd094d7'}
for rev,t in trees.items():
 m=api('git/commits/'+rev);assert m['sha']==rev and m['tree']['sha']==t
assert g('rev-parse',M+'^{tree}')==trees[M] and g('-C','../aiar-scm-02','rev-parse',SC+'^{tree}')==trees[SC]
gov={};inputs={}
def pin(k,rev,path,h,b):
 assert k not in inputs and blob(b)==h and not b.startswith(b'version https://git-lfs'),(path,blob(b),h)
 inputs[k]=dict(rev=rev,path=path,blob=h,sha256=sha(b),size=len(b))
 return b
for key,(rev,path,h) in zip(['contract','unified','draft','review','standard','wbs','previous'],C['locks']):
 data=api('contents/'+path+'?ref='+rev)
 assert data['sha']==h and data['path']==path
 gov[key]=pin(key,rev,path,h,base64.b64decode(data['content'])).decode()
print('central locks',list(gov),flush=True)
def local(k,path,h,rev=P):
 b=run(['git','-C','../aiar-scm-02' if rev==SC else '.','cat-file','blob',rev+':'+path],True)
 return pin(k,rev,path,h,b)
def table(k):return dict(re.findall(r'^- (\S+) ([0-9a-f]{40})\s*$',gov[k],re.M))
ec={};me={}
for path,h in table('contract').items():
 if path.startswith(('mechanical/','engineering/me/')):me[path]=h
 else:ec[path]=h
assert len(ec)==49 and len(me)==9,(len(ec),len(me))
for p,h in ec.items():local('ec/'+p,C['ec']+p,h)
for p,h in me.items():local('me/'+'/'.join(p.split('/')[-2:]),p,h,M)
assert len(table('draft'))==19 and len(table('review'))==53
old={l.split('\t')[1][len(C['old']):]:l.split()[2] for l in g('ls-tree','-r',P,'--',C['old']).splitlines()}
assert old==table('review') and set(table('draft').items())<=set(old.items())
for p,h in old.items():
 b=local('prev/'+p,C['old']+p,h)
 assert (R/C['old']/p).read_bytes()==b
 if p=='T0.json':prior=json.loads(b)
for k in ['FACT','BOM','HW','evidence','rfq','ARCH','conflicts','factsources','cash','s3/POWER_FEASIBILITY.json','s4/SAFETY_CONTRACT_DRAFT.json']:
 v=prior['fixed'][k]
 if k in ('FACT','BOM','HW','evidence','rfq'):assert v['blob'] in gov['draft']
 local(k,v['path'],v['blob'],SC if k in ('rfq','evidence','cash') else P)
ps="""$ErrorActionPreference='Stop'
$me=[System.Security.Principal.WindowsIdentity]::GetCurrent()
$ids=@($me.User.Value)+@($me.Groups|ForEach-Object {$_.Value})
$a=@()
$common=git rev-parse --path-format=absolute --git-common-dir
foreach($p in @('engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01',(git rev-parse --absolute-git-dir),(Join-Path $common 'objects'),(Join-Path $common 'refs/heads'))){
 if ((Get-Item -Force -LiteralPath $p).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'reparse'}
 $acl=(Get-Acl -LiteralPath $p).GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier])|Where-Object {$_.IdentityReference.Value -in $ids -and ($_.FileSystemRights -band 6)}
 $allow=@($acl|Where-Object {$_.AccessControlType -eq 'Allow' -and ($_.FileSystemRights -band 6) -eq 6})
 $deny=@($acl|Where-Object {$_.AccessControlType -eq 'Deny'})
 if(!$allow.Count -or $deny.Count){throw 'ACL'}
 $a+=@([pscustomobject]@{area=(Split-Path -Leaf $p);grants=$allow.Count;denies=$deny.Count})
}
[pscustomobject]@{ACL=$a;totalKiB=(Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;freeKiB=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;free_disk=(Get-PSDrive D).Free;cpu=[Environment]::ProcessorCount}|ConvertTo-Json -Compress"""
m=json.loads(run([os.environ['HOSTPS'],'-NoProfile','-Command',ps]))
assert m['freeKiB']>160000 and m['free_disk']>200*1024**2,m
assert not S.exists() and not g('status','--porcelain=v1','-uall') and g('rev-parse','HEAD')==P
t=dict(pre_write_failure="First inline input index refused duplicate key me/SIGNOFF.json, rc 1 at line 35. Both digests agreed. Namespace corrected to use parent folder and basename. No writes.",start=t0,end=utc(),executor='Codex 00 MASTER',runtime_model='UNKNOWN',quota='UNKNOWN',telemetry_cost='UNKNOWN',python=sys.version,resources=m,source_locks=trees,inputs=inputs,commands=log,config=C,permission='Candidate only. T0 native tests recorded separately.',scope_absent=True)
print('source counts',len(ec),len(me),len(old),len(inputs),'resources',m,flush=True)
S.mkdir()
(S/'T0.json').write_text(json.dumps(t,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
