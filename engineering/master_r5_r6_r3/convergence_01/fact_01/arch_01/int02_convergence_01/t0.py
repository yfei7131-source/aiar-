import datetime,os,sys,io,hashlib,csv,json,zipfile,subprocess as sp,base64,pathlib,time
C={"repo":"yfei7131-source/aiar-","central":"d4685a3cfa43650ed197d48c686c12bdbbcae3e1","tree":"c3769d4c9b5cdf69f47e8cd8bfa6a8c51b409aaf","file":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-CONVERGENCE-01/STAGE_EXECUTION_CONTRACT_AND_PROMPT_QA.md","blob":"14411c4560a2215748acd109bd100fd9de36fdf4","branch":"agent/master-r5-r6-r3","parent":"14478d6e5f73535b280206c7b9297110ed45e1ca","ptree":"3309cc7ea7b8719077dc3d34edd9f61324da7bed","scope":"engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01/int02_convergence_01","scm":"6413ffaf2c5bbd38785ba6894979b796e631a1f4"}
P=[["d4685a3cfa43650ed197d48c686c12bdbbcae3e1","research/INT-02/CR01-R5-R6-R3/HALO-INT02-CONVERGENCE-01/STAGE_EXECUTION_CONTRACT_AND_PROMPT_QA.md","14411c4560a2215748acd109bd100fd9de36fdf4"],["9dc822680374be8992b45f0b98b0854212cabd1e","research/INT-02/CR01-R5-R6-R3/HALO-INT02-CONVERGENCE-01/STAGE_CONTRACT_AND_PROMPT_QA_DRAFT.md","e7b36890810137466ad075909ae0cc72472b3b1b"],["9dc822680374be8992b45f0b98b0854212cabd1e","research/INT-02/CR01-R5-R6-R3/IC01-CONV-04/CENTRAL_REVIEW_DEC188_189.md","c4ca4069602cc52522a1acb33f24d74ebc07730d"],["9dc822680374be8992b45f0b98b0854212cabd1e","research/GOVERNANCE/RD-REFORM-V1/HALO_STAGE_DRIVEN_RD_V1.0.md","860b07468168fe72cdc58b7d3021db15e277c949"],["9dc822680374be8992b45f0b98b0854212cabd1e","research/GOVERNANCE/RD-REFORM-V1/WBS_EVIDENCE_V1.json","32cd8f6694ea3dfe0cd87172c4df9befa0a1718d"],["9dc822680374be8992b45f0b98b0854212cabd1e","research/INT-02/CR01-R5-R6-R3/IC01-CONV-04/SAFETY_ICD_01_CONTRACT_AND_PROMPT_QA.md","0c12dd69c5bbf983bac61202de6d4f30058c0f82"],["9dc822680374be8992b45f0b98b0854212cabd1e","STATE.md","119f3fba23ddbcd49636bcd6d88d84866a4bac70"]]
safety={"COMMANDS_AND_EVIDENCE.json":"3df280eb63200c4e366c31f6505f4fec98558dba","EDA_KNOWLEDGE_REVIEW.json":"5265b6c50824786e5023c1d2e1b220199cb56f9c","MANIFEST.json":"ec9199e022307959a18158dbdaf332b071acbf8e","NEXT_ACTIONS.json":"a51f495bfbfe02b573eee3eb2568b4e75a96dff8","README.md":"a3d0a78555e39e6c440b4b3b1b0fda59298d8a70","SAFETY_CONTRACT_DRAFT.json":"18b2d26044af0386c3daebf420b08591cfc4b7ca","SHA256SUMS.txt":"79015a89285dafd679dec489aa450133c214eb48","SIGNOFF.json":"0fb4b660f7240e78b15621ac939b5da8393edb7e","SOURCE_INDEX.json":"67b63ecdf27bf7a2941ed19660cdf5f3a8890caa","SYSTEM_ICD.json":"1b56fddde4c0a785139312a184cabb584579d9b0","VALIDATION_RESULTS.json":"eadddcb6251f175c813eb09f42d132d49ee74832","VENDOR_EVIDENCE.json":"e26e8d3d004f9ab8e934b45f68a006bf1843125d","candidate_validators.py":"a997ce49917f98dbf2082c2d11b007f505010114","run_all_safety_icd_01_verify.py":"5beb495cfab93e9c7022a5994adc70d5100d06b6","scripts/build_safety_icd_01_docs.py":"9e43e4de27e8767feaeba3df321bbb03f1c47531","scripts/seal_safety_icd_01_delivery.py":"25e00d8c7e181f09b1fbabc64993f30a554658f8","scripts/test_safety_icd_01_candidates.py":"cb16f1e10b97c62a7ea46be4d962c5cdbd3277fc"}
root=pathlib.Path.cwd()
repo=C['repo'];branch=C['branch'];parent=C['parent'];scope=C['scope']
prev=scope.rsplit('/',1)[0]
assert root.name=='aiar_master_r5r6r3' and not (root/scope).exists()
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
start=utc()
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

assert g('rev-parse','HEAD^{tree}')==C['ptree']
assert g('-C','../aiar-scm-02','rev-parse',C['scm']+'^{tree}')=='406d6aea15d4c6e8edbe8bd4edffc7f9aca50219'
assert g('ls-remote','--exit-code','origin','refs/heads/'+branch).split()[0]==parent
assert run(['gh','repo','view',repo,'--json','viewerPermission','-q','.viewerPermission']) in ('ADMIN','WRITE','MAINTAIN')
assert json.loads(run(['gh','api','--method','GET','repos/'+repo+'/rules/branches/'+branch.replace('/','%2F'),'--jq','[.[]|.type]']))==[]
ps="""$ErrorActionPreference='Stop'
$me=[System.Security.Principal.WindowsIdentity]::GetCurrent()
$ids=@($me.User.Value)+@($me.Groups | ForEach-Object { $_.Value })
$acl=@()
$existing='engineering/master_r5_r6_r3/convergence_01/fact_01/arch_01'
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

def api(p):
 return json.loads(run(['gh','api','--method','GET','repos/'+repo+'/'+p],True))
central=[]
for commit,tree in [(C['central'],C['tree']),(P[1][0],'198b3b90371a0b1a904d52c2bad0e9dfadd567d0'),(parent,C['ptree']),(C['scm'],'406d6aea15d4c6e8edbe8bd4edffc7f9aca50219')]:
 d=api('git/commits/'+commit)
 assert d['sha']==commit and d['tree']['sha']==tree
 central.append(dict(commit=commit,tree=tree,command=len(cmds)-1))
records={}
for j,(commit,path,expect) in enumerate(P):
 d=api('contents/'+path+'?ref='+commit)
 b=base64.b64decode(d['content'])
 assert d['path']==path and d['sha']==blob(b)==expect,(path,d['sha'],expect)
 records[['contract','draft','review','standard','wbs','prior_contract','state'][j]]=dict(commit=commit,path=path,blob=expect,sha256=h(b),size=len(b),cmd=len(cmds)-1)
def fixed(key,path,bid=None,scm=False):
 commit=C['scm'] if scm else parent
 b=run(['git','-C','../aiar-scm-02'if scm else '.','cat-file','blob',commit+':'+path],True)
 if bid:assert blob(b)==bid,(path,blob(b),bid)
 records[key]=dict(commit=commit,path=path,blob=blob(b),sha256=h(b),size=len(b),cmd=len(cmds)-1)
 return b
for dirname,prefix,count in [('safety_icd_01','s4',17),('req_conv_01','s3',15)]:
 folder=prev+'/'+dirname+'/'
 tree={s.split('\t')[1][len(folder):]:s.split()[2] for s in g('ls-tree','-r',parent,'--',folder).splitlines()}
 assert len(tree)==count
 if prefix=='s4':assert safety==tree
 for f,bid in tree.items():
  b=fixed(prefix+'/'+f,folder+f,bid)
  assert b==(root/folder/f).read_bytes()
base='engineering/master_r5_r6_r3/eco_staging_candidate/'
for i,(n,bid) in enumerate(zip(['Right_Main','Left_Sub_30mm','Right_Tail_USBC'],['cc85d8f231caffcf8fc77f240ef3c4381471e574','4b9fa2617576c4371237c44a9699523b06524c46','5c1229831b08d19bab4e262dec9dfa7efde3292d']),1):
 fixed('PCB'+str(i),base+'kicad_project/PCB'+str(i)+'_'+n+'_r6r3_eco_staging.kicad_pcb',bid)
fixed('BOM',base+'BOM_r6r3_master_integrated.csv','31fa2b224b00cc8f411888c92701ef4c16b10da8')
fixed('HW','contracts/HARDWARE_INTERFACE.json','c6495ce0f35e95f24d615539b78a0b999a9f93be')
for name,key,bid in [('FACT_01_LEDGER','FACT','9c0896df6ee6e1076247539109fcc621fbfddc87'),('FACT_01_CONFLICTS','conflicts',None),('FACT_01_SOURCE_INDEX','factsources',None)]:fixed(key,prev.rsplit('/',1)[0]+'/'+name+'.json',bid)
fixed('ARCH',prev+'/ARCH_01_REVIEW.json')
for name,key,bid in [('EVIDENCE_01_REGISTER','evidence','780179fe4406f81b2ab49832366b95b8d52dac96'),('RFQ_01_05_READINESS','rfq','b2414d8d76b470dac3d2500fcdb912c85b7087db'),('CASH_EVIDENCE_DELTA','cash',None),('EVIDENCE_01_SOURCE_INDEX','eindex',None)]:fixed(key,'sourcing/convergence_01/evidence_01/'+name+'.json',bid,True)
assert not (root/scope).exists() and not g('status','--porcelain=v1','-uall')
print(json.dumps(dict(start=start,end=utc(),repo=repo,cwd=str(root),branch=branch,parent=parent,scope=scope,targetAbsent=True,environment=stats,python=sys.version,ram_zip_csv_json_sha256=h(data),fixed=records,remoteTrees=central,commands=cmds),ensure_ascii=True))
