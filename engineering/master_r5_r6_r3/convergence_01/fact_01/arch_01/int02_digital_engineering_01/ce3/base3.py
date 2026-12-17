"""EA03. Run from the existing candidate root. Assertions are required."""
import sys
sys.path.insert(0,'.')
from geo import *
from joint import graph,netdict,pads,edges,pinsym
import gzip,lzma,struct,copy
B=D/'ce3';tmp=B/'_run'
task='HALO-INT02-ENERGY-ARCH-03';version='OD367-EA03-r1'
P='2f1e24fe75e1498344050406b4d4bcc8aa5da42a';central='7fd0329aaa6c49d67d46f4995939fd0ad1fb61ed';repo='yfei7131-source/aiar-'
fixed=[{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-03/ENERGY_ARCH_EXECUTION_CONTRACT_AND_PROMPT_QA.md","rev":"7fd0329aaa6c49d67d46f4995939fd0ad1fb61ed","blob":"e0f781390863691345a0361a150ce9e7bbfaf3db"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-03/CENTRAL_REVIEW_DEC205_210.md","rev":"7fd0329aaa6c49d67d46f4995939fd0ad1fb61ed","blob":"bd3cc430179fb92fe58e2d403a7402e61531458b"},{"rev":"0523f7e22528b91302a8f2d18cbeddac17978845","path":"research/GOVERNANCE/RD-REFORM-V1/CORE_ENGINEERING_FIRST_V1.0.md","blob":"cffcd70677f5316088534f452477815a2933a7c8"},{"rev":"0523f7e22528b91302a8f2d18cbeddac17978845","path":"research/PROMPT-QA/PROMPT_ENGINEERING_STANDARD_V3.0.md","blob":"114ac210b372a00e3e0e00364ce01b3768821680"},{"rev":"834727a3b6d740f8565d3add6e7e6a2c434242a9","path":"research/GOVERNANCE/RD-REFORM-V1/AGENT_OUTPUT_SYNC_V1.0.md","blob":"fbb1f6df2121d3040141d09ff82019c6f2f94d92"}]
refs={"ce2/HANDOFF.md":"b6556f409847a89cc6a07faac312282e0e450e0c","ce2/decisions.md":"56e68d9c600a059d8e6f03642c55a92399409495","ce2/acceptance.csv":"542d69ad191509981b139b448f4dbeae17f3d52b","ce2/energy.json":"94d2a63fdb23055e3d45f203e6f6fcfdaf893f83","ce2/load_window.json":"68214087c2bd7f2132efdecffa9113f0e32d6ef0","ce2/filter_gap.json":"008b56fe3b877e6821f61784727d663e25d8ae88","ce2/slots.json":"6001df9ad865b07aa6012457cc3fe82fa8cdc531","ce2/native.json":"13ee001e7ee4f59710b644d1c46034846e9e264b","ce2/assembly.json":"2f6f16489ab153b262423b60c1649d9fa5cb5573","ce2/V.json":"88ff26ffa744d093fd5d13e76b79e163a627e39e","ce2/T0.json":"589bdb30b30c592d5d9ccf013c3c047dfb21e29b","ce2/ICD.json":"022a520e96ddd406871102a619db1fa7180e3091","ce2/FACT.json":"fcfcb5e9a24e0375cfdbab5cb33ec1ff3a88e1a9","ce2/UID.csv":"a1043f9bed334e6a93ac494ba940786b5f3039ec","ce2/waves/index.json":"049ac87bfa6fa423045b81f334bd40c635fb6cbc","deliveries/CORE-ENGINEERING-02/ENGINEERING_INDEX.json":"48c45e44c7b4594e701106acce35c0e409bfd3b7"}
def info(b):return dict(bytes=len(b),sha256=sha(b),git_blob=blob(b))
def record(n,x):dump('ce3/'+n,x)
def emit(n,s):out('ce3/'+n,s)
def rows(n):return list(csv.DictReader((D/n).read_text(encoding='utf8').splitlines()))
def tab(n,x):table('ce3/'+n,x)
def check():
 assert Path.cwd()==D==root/scope and git('rev-parse','HEAD').decode().strip()==P
 assert git('branch','--show-current').decode().strip()==branch
 assert all(x[3:].startswith(tuple(scope+'/'+k for k in ('ce3/','ecad/','mechanical/'))) for x in git('status','--porcelain=v1','-uall').decode().splitlines())
def native(name,cmd,ok=(0,),timeout=300):
 a=[s.replace(C['linux']+'/delivery/runtime','/proc/self/cwd/ce3/_run') for s in cmd]
 n='ce3/log/'+name+'.json'
 assert not (D/n).exists(),name
 r=execute(a,timeout=timeout)
 dump(n,r)
 print(name,r['rc'],r['elapsed_s'],flush=True)
 if ok and r['rc'] not in ok:raise RuntimeError(str([r['stderr'][-580:],r['stdout'][-500:]]))
 return r
def adm():
 check()
 assert len(refs)==16
 ts=git('rev-parse','HEAD^{tree}','HEAD:'+scope,'HEAD^','HEAD^^{tree}').decode().split()
 assert ts==['64b3484ac1c3eaf5a96030b7cabbf1642555f7b0','2a741bd7a21929e683d561ce56eeb6354e3c8d20','0b915408cc53cf75b71701d6751599906bc71da5','1bd110e486a2b23f11db6c50225955ac0f3097fe']
 tr={r.split('\t')[1]:r.split()[2] for r in git('ls-tree','-r',P+':'+scope).decode().splitlines()}
 assert len(tr)==425 and all(tr[k]==v for k,v in refs.items())
 extra='ed.py geo.py joint.py guards.py cad_ref.py T0.json GATE_PRESERVATION_MATRIX.json SAFETY_REQUIREMENTS_MATRIX.json ce2/BOM.csv ce2/identity.csv ce2/drivers.csv ce2/GPIO.csv ce2/DFM.json ce2/contact84.csv ce2/sources.md ce2/FPC.csv ce2/kgraph.py ce2/ki/pcbnew.json ce2/port_graph.json ce2/fixture.py ce2/RFQ.md ce2/mechanism.py ce2/space.py ce2/apertures.csv spice/od.lib spice/inputs.json ce2/waves/stagger.cir ce2/waves/stuck_open.cir ce2/waves/early_shed.cir'.split()
 inputs={}
 for k in tr:
  if k in refs or k in extra or k.startswith(('ecad/','mechanical/','ce2/ki/final','ce2/ki/erc')):
   inputs[k]=w=info((D/k).read_bytes());assert w['git_blob']==tr[k],k
 assert set(extra)<=inputs.keys()
 proof=obj('delivery/ce2/ARCHIVE_RECEIPT.json')
 assert sha((D/'delivery/ce2/ARCHIVE_RECEIPT.json').read_bytes())=='9819ca6c552a157dabb4624ad66337121e39586e836c1d5ccfba056d4057b118'
 a=proof['archive'];assert a['commit']==P and a['tree']==ts[0] and a['status']=='REMOTE_VERIFIED'
 prev=obj('delivery/ce2/Adelta-verified.json')
 assert prev==a['verification'] and prev['actual']==a['delta'] and prev['rc']==0 and sha((D/'delivery/ce2/Adelta-fetch.log').read_bytes())==prev['log_sha256']
 for k,w in prev['actual'].items():
  assert w['git_blob']==tr[k]
  if k.endswith('.zip'):assert obj(next(k0 for k0 in refs if 'ENGINEERING_INDEX' in k0))['sealed'][Path(k).name]==w
 record('CE02_A_evidence.json',dict(receipt_sha256=sha((D/'delivery/ce2/ARCHIVE_RECEIPT.json').read_bytes()),verified_at=proof['verified_utc'],archive=a,notes='Exact archive subsection of existing out-of-package A receipt, including direct remote object cache readback and checksums. No CE02 object retransferred. Original receipt and central judgement untouched.'))
 emit('.gitignore','/_run/\n/__pycache__/\n')
 for p in ('tmp','config','cache'):(tmp/p).mkdir(exist_ok=True,parents=True)
 record('T0.json',dict(task=task,version=version,at=now(),central=central,central_tree='e2704eeee030c6e79deee19cbffbca8f70d295dc',state='883905cd088645ea2024ff0120b530e6e4742297',binding=fixed,repo=repo,branch=branch,parent=P,tree=ts[0],candidate_tree=ts[1],payload02=ts[2],payload02_tree=ts[3],git='GitHub API and ls-remote match fixed local parent. 425 files, clean worktree prior to ce3, one checkout, public repo, push true, unprotected. Single 00 MASTER. No authorization outside scope.',scope=scope,inputs=inputs,model='GPT-6 family via Codex host. Exact deployed model ID, time and quota UNKNOWN',resource_snapshot=dict(RAM_KiB=16495480,free_host_KiB=2236584,WSL_available_MiB=7188,disk_free_bytes=59992743936),tools=obj('ce2/T0.json')['tools'],actual='dpkg KiCad 9.0.9 ngspice 42, conda FreeCAD 1.1.3, Ubuntu 24.04, Python '+sys.version+' unchanged. CE02 license evidence and smoke tests inherited. WSL localhost proxy warning, offline native tools only.',result='PASS_SCOPED digital engineering only'))
 print(len(inputs),now())
if __name__=='__main__':adm()
