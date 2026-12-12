import datetime,os,sys,io,hashlib,csv,json,zipfile,subprocess as sp,base64,pathlib,time
P=[["08ec3b7b9fc9417b6ee7d754c1715c036daec95d","engineering/master_r5_r6_r3/convergence_01/fact_01/FACT_01_LEDGER.json","9c0896df6ee6e1076247539109fcc621fbfddc87"],["08ec3b7b9fc9417b6ee7d754c1715c036daec95d","engineering/master_r5_r6_r3/convergence_01/fact_01/FACT_01_CONFLICTS.json","323e2be2298ca70d1fafbd73b50903223e126cbc"],["08ec3b7b9fc9417b6ee7d754c1715c036daec95d","engineering/master_r5_r6_r3/convergence_01/fact_01/FACT_01_SOURCE_INDEX.json","b1c065202aa2072c56adb7b9f8f4acd2b44d4c7f"],["08ec3b7b9fc9417b6ee7d754c1715c036daec95d","engineering/master_r5_r6_r3/convergence_01/fact_01/validate_fact_ledger.py","92f9b6c94a13d31c36e34a5ac545dab51de1bf1d"],["08ec3b7b9fc9417b6ee7d754c1715c036daec95d","engineering/master_r5_r6_r3/convergence_01/fact_01/VALIDATION_RESULTS.json","fe88a303dde170d29096ef0c325742a429cf242b"],["6413ffaf2c5bbd38785ba6894979b796e631a1f4","sourcing/convergence_01/evidence_01/EVIDENCE_01_REGISTER.json","780179fe4406f81b2ab49832366b95b8d52dac96"],["6413ffaf2c5bbd38785ba6894979b796e631a1f4","sourcing/convergence_01/evidence_01/EVIDENCE_01_SOURCE_INDEX.json","ba4b441b15e19e66620356ee7ea57d74c5644b78"],["6413ffaf2c5bbd38785ba6894979b796e631a1f4","sourcing/convergence_01/evidence_01/CASH_EVIDENCE_DELTA.json","5aa59cd594d08d4c4d9325749ac0ce1882ffea60"],["6413ffaf2c5bbd38785ba6894979b796e631a1f4","sourcing/convergence_01/evidence_01/RFQ_01_05_READINESS.json","b2414d8d76b470dac3d2500fcdb912c85b7087db"],["d1cd3a86388016a6d096040155975e49e383674a","engineering/master_r5_r6_r3/ic01_r1z_closure/Z0_FUNCTION_POWER_DOMAIN_CONTRACT.json","ae0b771967d1fd5f09a2dc91d89b33e4ee4822ae"],["d1cd3a86388016a6d096040155975e49e383674a","engineering/master_r5_r6_r3/ic01_r1z_closure/Z1_ENERGY_AND_SAFETY_FEASIBILITY.json","0b4cc40d93c94bf5c29f3e4deb44e4eded14f014"],["39f49b5d626d61816af25beea0b21a4319105ee5","research/GOVERNANCE/RD-REFORM-V1/DEC-160_165_SIMPLIFICATION.md","9cc4ba3637801962902c90d7c23b5e021add92b9"],["98622a5ba2def0882f2a435cea3d8b994c524ea1","research/PROMPT-QA/PROMPT_QA_V1.0.md","dd034304425696daa5f3883c36d4a04ef03fffae"],["83baa4157eb2c09a72e2a367e8540275b40b68e3","research/INT-02/CR01-R5-R6-R3/IC01-CONV-02/ARCH_01_CONTRACT_AND_PROMPT_QA.md","62e30b23c4733743fb8f40dd18da7e43fd4a559a"],["83baa4157eb2c09a72e2a367e8540275b40b68e3","research/INT-02/CR01-R5-R6-R3/IC01-CONV-01/CENTRAL_REVIEW.md","c49ced094bfca1a2b82f4c9b2ae0212cb67201ca"]]
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
start=utc()
repo='yfei7131-source/aiar-'
parent=P[0][0];branch='agent/master-r5-r6-r3'
scope='engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01'
root=pathlib.Path.cwd()
assert not (root/scope).exists() and root.name=='aiar_master_r5r6r3'
def h(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
cmds=[]
def run(a,raw=False):
 s=sp.run(a,capture_output=True,timeout=45)
 rec=dict(argv=a,rc=s.returncode,stderr=s.stderr.decode('utf8','replace')[:600])
 cmds.append(rec)
 if s.returncode:raise RuntimeError(rec)
 if raw:
  rec.update(bytes=len(s.stdout),sha256=h(s.stdout))
  return s.stdout
 rec['output']=s.stdout.decode('utf8').strip()
 return rec['output']
def g(*args):return run(['git',*args])
assert g('branch','--show-current')==branch and g('rev-parse','HEAD')==parent and not g('status','--porcelain=v1','-uall')
assert g('remote','get-url','origin')=='https://github.com/'+repo+'.git'
assert g('rev-parse','--show-toplevel').replace('\\','/')==root.as_posix()
assert not g('ls-tree','-r','--name-only',parent,'--',scope)
g('--version');g('worktree','list','--porcelain')
assert g('rev-parse','HEAD^{tree}')=='cf60ca7b79a1915296bbf8536c4247eefd4aefbc'
assert g('-C','../aiar-scm-02','rev-parse',P[5][0]+'^{tree}')=='406d6aea15d4c6e8edbe8bd4edffc7f9aca50219'
assert g('ls-remote','--exit-code','origin','refs/heads/'+branch).split()[0]==parent
assert run(['gh','repo','view',repo,'--json','viewerPermission','-q','.viewerPermission']) in ('ADMIN','WRITE','MAINTAIN')
assert json.loads(run(['gh','api','--method','GET','repos/'+repo+'/rules/branches/'+branch.replace('/','%2F'),'--jq','[.[]|.type]']))==[]
receipt_path=pathlib.Path(scope).parent/'delivery/GIT_RECEIPT.json'
r=json.loads(receipt_path.read_bytes())
assert r['commit']==r['remote']==r['github_api']==parent and r['branch']==branch and any(t['argv'][1]=='push' and t['rc']==0 for t in r['commands'])
ps="""$ErrorActionPreference='Stop'
$me=[System.Security.Principal.WindowsIdentity]::GetCurrent()
$ids=@($me.User.Value)+@($me.Groups | ForEach-Object { $_.Value })
$acl=@()
$existing='engineering/master_r5_r6_r3/convergence_01/fact_01'
$g=git rev-parse --absolute-git-dir
$c=git rev-parse --path-format=absolute --git-common-dir
foreach($item in @($existing,$g,(Join-Path $c 'objects'),(Join-Path $c 'refs/heads'))){
 $attr=Get-Item -Force -LiteralPath $item
 if($attr.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'reparse'}
 $a=(Get-Acl -LiteralPath $item).GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier]) | Where-Object {$_.IdentityReference.Value -in $ids}
 $grants=@($a | Where-Object { $_.AccessControlType -eq 'Allow' -and ($_.FileSystemRights -band 6) -eq 6 -and ($_.PropagationFlags -band 2) -eq 0 })
 $inherit=@($a | Where-Object { $_.AccessControlType -eq 'Allow' -and (([int]$_.FileSystemRights -band 0x50000000) -or ([int]$_.FileSystemRights -band 6) -eq 6) -and ([int]$_.InheritanceFlags -band 3) -eq 3 })
 $denies=@($a | Where-Object {$_.AccessControlType -eq 'Deny' -and ($_.FileSystemRights -band 6)})
 $acl+=@([pscustomobject]@{location=$attr.Name;allowed=$grants.Count;inheritable=$inherit.Count;deny=$denies.Count})
 if(!$grants.Count -or !$inherit.Count -or $denies.Count){throw 'ACL'}
}
[pscustomobject]@{ACL=$acl;freeKiB=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory;driveFreeBytes=(Get-PSDrive D).Free;cpu=[Environment]::ProcessorCount}|ConvertTo-Json -Depth 5 -Compress"""
stats=json.loads(run([r'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1209-1414-0_26.1209.1414.0_x64__3k8sg7r9htsxt\dependencies\native\powershell\pwsh.exe','-NoProfile','-Command',ps]))
assert stats['freeKiB']>131072 and stats['driveFreeBytes']>67108864
data=json.dumps(list(csv.reader(['x,y']))).encode()
fp=io.BytesIO()
with zipfile.ZipFile(fp,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('data',data)
with zipfile.ZipFile(fp) as z:assert z.testzip()==None and json.loads(z.read('data'))==[['x','y']] and h(z.read('data'))==h(data)
records=[];extra={}
for i,(c,f,bid) in enumerate(P,1):
 if i in (12,14,15):
  d=json.loads(run(['gh','api','--method','GET','repos/'+repo+'/contents/'+f+'?ref='+c],True))
  assert d['sha']==bid and d['path']==f
  b=base64.b64decode(d['content'])
  if i==12:extra['principles']=b.decode('utf-8-sig')
 else:b=run(['git','-C','../aiar-scm-02' if 6<=i<=9 else '.','cat-file','blob',c+':'+f],True)
 assert blob(b)==bid,(f,bid,blob(b))
 records.append(dict(id=i,commit=c,path=f,blob=bid,sha256=h(b),bytes=len(b),command=len(cmds)-1))
assert not (root/scope).exists() and not g('status','--porcelain=v1','-uall')
print(json.dumps(dict(start=start,end=utc(),repo=repo,cwd=str(root),branch=branch,parent=parent,scope=scope,targetAbsent=True,environment=stats,python=sys.version,ram_zip_csv_json_sha256=h(data),fixed=records,priorReceipt=dict(path=receipt_path.as_posix(),sha256=h(receipt_path.read_bytes()),push_rc=0),commands=cmds,**extra),ensure_ascii=True))
