"""Run python -B ce2/<script>.py at candidate root. Do not run DG01 writers."""
import sys
sys.path.insert(0,'.')
from ed import *
B=D/'ce2'
task='HALO-INT02-CORE-ENGINEERING-02'
version='OD367-CE02-r1'
P='5f8c55e622e475298a5d53fe1bc768d731205d46'
central='930682963290b819080a22096136d3390a5c660f'
repo='yfei7131-source/aiar-'
fixed=[{"rev":"930682963290b819080a22096136d3390a5c660f","path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-CORE-ENGINEERING-02/CORE_ENGINEERING_EXECUTION_CONTRACT_AND_PROMPT_QA.md","blob":"060c57e6c306c202e012c99ae3b6719794968805"},{"rev":"930682963290b819080a22096136d3390a5c660f","path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-CORE-ENGINEERING-02/CENTRAL_REVIEW_DEC200_204.md","blob":"8e458339933cd0abbb7da00828dfc74894dc0cc7"},{"rev":"0523f7e22528b91302a8f2d18cbeddac17978845","path":"research/GOVERNANCE/RD-REFORM-V1/CORE_ENGINEERING_FIRST_V1.0.md","blob":"cffcd70677f5316088534f452477815a2933a7c8"},{"rev":"0523f7e22528b91302a8f2d18cbeddac17978845","path":"research/PROMPT-QA/PROMPT_ENGINEERING_STANDARD_V3.0.md","blob":"114ac210b372a00e3e0e00364ce01b3768821680"},{"rev":"834727a3b6d740f8565d3add6e7e6a2c434242a9","path":"research/GOVERNANCE/RD-REFORM-V1/AGENT_OUTPUT_SYNC_V1.0.md","blob":"fbb1f6df2121d3040141d09ff82019c6f2f94d92"}]
def check():
 assert Path.cwd()==D==root/scope and git('rev-parse','HEAD').decode().strip()==P
 assert git('branch','--show-current').decode().strip()==branch
 assert all(x[3:].startswith(scope+'/') for x in git('status','--porcelain=v1','-uall').decode().splitlines())
def record(n,x):dump('ce2/'+n,x)
def native(name,cmd,ok=(0,),timeout=300):
 a=[s.replace(C['linux']+'/delivery/runtime','/proc/self/cwd/delivery/ce2') for s in cmd]
 n='ce2/log/'+name+'.json'
 assert not (D/n).exists()
 r=execute(a,timeout=timeout)
 dump(n,r)
 print(name,r['rc'],r['elapsed_s'],flush=True)
 if ok and r['rc'] not in ok:raise RuntimeError(str([r['stderr'][-450:],r['stdout'][-400:]]))
 return r
def info(b):return dict(bytes=len(b),sha256=sha(b),git_blob=blob(b))
if __name__=='__main__':
 check()
 assert git('ls-remote','origin','refs/heads/'+branch).split()[0].decode()==P
 ts=git('rev-parse','HEAD^{tree}','HEAD:'+scope).decode().split()
 assert ts==['b75ff598e71499417a91671833c3333de9b10815','ac04cc4a3d61aec262feb5c1d5ea331b485c614f']
 files={}
 idx=obj('VERSION_INDEX.json')['assets']
 refs={x.split(None,3)[3]:x.split()[2] for x in git('ls-tree','-r',P+':'+scope).decode().splitlines()}
 keys='SIGNOFF.json HANDOFF.md POWER.json ICD.json DFM.json FACT_COST.json VERSION_INDEX.json INT02_EXIT_ASSESSMENT.json GATE_PRESERVATION_MATRIX.json'.split()
 assert [refs[k] for k in keys]=='8cfd1f026561247b0075e2e0ee1264a29ab91fc6 66bb5977706d8e7e8e92a74c258149ee1ff0bcee 756ab46776bb2351a724a93dd75d0230545543ee 3a2d76c1785618f906b93a8c34cd241e485179d7 c5acd9da47a19a95596932ce1fae8516a0172713 eebeb556d356d780b538761efd009bc735e2936d bb23004bf1fc87e19c8a34981abea1ad3f93c341 2a576415c5c2fc5ff2212409b706eaf3db1eacf4 a1aa207e11ab70ed860137706904e17e0dcd0dd5'.split()
 for k in refs:
  if k in keys or k.startswith(('ecad/','mechanical/','checks/persist','checks/post','checks/assembly')) or (k.startswith('spice/') and not k.endswith('.gz')) or k in 'ed.py ktools.py T0.json SAFETY_REQUIREMENTS_MATRIX.json TOOL_ADMISSION.json log/T0_licenses.json NATIVE.json BOM_OD367.csv REPRICE_OD.csv CONTACT_ORDER.csv PACKAGE_IDENTITY.json'.split():
   files[k]=m=info((D/k).read_bytes())
   assert m['git_blob']==refs[k] and (k not in idx or m==idx[k]),k
 dep={k:pins[k] for k in ['ARCH','FACT','HW','cash','s3/POWER_FEASIBILITY.json','s4/SAFETY_CONTRACT_DRAFT.json','prev/SAFETY_AND_INTERFACE_DELTA.json','prev/PUBLIC_READS.json']}
 for k in dep:raw(k)
 for p in ('tmp','config','cache'):(D/'delivery/ce2'/p).mkdir(exist_ok=True,parents=True)
 record('T0.json',dict(task=task,time=now(),executor='single 00 MASTER Codex, GPT-6 family per host description, exact deployed ID and quota/time UNKNOWN',central=central,central_tree='58d20368af5c755bbc46436c06af1f73757cc52f',state_blob='403a4748a7965186f41aad1b0db391ed418e2911',binding=fixed,parent=P,trees=ts,branch=branch,scope=scope,git='Clean before ce2, one checkout of branch, no concurrent edits observed. GitHub branch unprotected, repo public, permissions.push true. Recheck at push.',tools=obj('TOOL_ADMISSION.json'),versions='WSL Ubuntu 24.04 dpkg KiCad 9.0.9 ngspice 42, conda FreeCAD 1.1.3 unchanged, prior tests/licenses reused. stdlib Python '+sys.version,resources=dict(host_free_KiB_snapshot=2041544,host_total_KiB=16495480,WSL_available_MiB=7293,disk_free_bytes_snapshot=62190571520,concurrency='one solver at a time'),inputs=files,ancestors=dep,status='PASS_SCOPED offline digital engineering only'))
 print(len(files))
