"""EA04 root, local KiCad 9, OCC and ngspice. Fixed P. No deployment."""
import sys
sys.path.insert(0,'.')
from geo import *
from joint import netdict,pads,pinsym
import lzma,struct,copy,shutil
B=D/'ce4';tmp=B/'_run'
P='3cc79dc911df03c196988e2709d4dc5c9f2a99a5'
central='085f4afc19f2a9a75e95664ce2065131699650ce';repo='yfei7131-source/aiar-'
task='HALO-INT02-ENERGY-ARCH-04';version='OD367-EA04-r1'
fixed=[{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-04/EXECUTION.md","ref":"085f4afc19f2a9a75e95664ce2065131699650ce","sha":"29cbc2eff135d531e957817a28651b3d7ef6ce16"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-04/CENTRAL_REVIEW_DEC211_216.md","ref":"085f4afc19f2a9a75e95664ce2065131699650ce","sha":"99b4b847c6fb2a837443a1e8e056c5a99886662f"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-04/PROMPT_QA_V3.md","ref":"085f4afc19f2a9a75e95664ce2065131699650ce","sha":"3bcfff27e47ce6b22aab2bdc91f420663f0b2914"},{"path":"research/GOVERNANCE/RD-REFORM-V1/CORE_ENGINEERING_FIRST_V1.0.md","ref":"085f4afc19f2a9a75e95664ce2065131699650ce","sha":"cffcd70677f5316088534f452477815a2933a7c8"},{"path":"research/GOVERNANCE/RD-REFORM-V1/AGENT_OUTPUT_SYNC_V1.0.md","ref":"085f4afc19f2a9a75e95664ce2065131699650ce","sha":"fbb1f6df2121d3040141d09ff82019c6f2f94d92"},{"path":"research/PROMPT-QA/PROMPT_ENGINEERING_STANDARD_V3.0.md","ref":"085f4afc19f2a9a75e95664ce2065131699650ce","sha":"114ac210b372a00e3e0e00364ce01b3768821680"},{"path":"STATE.md","ref":"085f4afc19f2a9a75e95664ce2065131699650ce","sha":"89894417efc7671d5f94230679bb15cf3e8a981f"}]
pins3={"ce3/HANDOFF.md":"9e789d7937f3f89037954509cbc50337d23f6078","ce3/acceptance.csv":"b5a2b14a730eb131b6c35f04c06b64969aabe047","ce3/decisions.md":"f19ef7745acdc1498c1dd8adbcf2f02ef5bca5df","ce3/FACT.json":"1c4bbf3062e7d712a5f288f271c90f27eccc88de","ce3/modes.csv":"0c843fe1f5195e637dcaaba0bc30335ca474f3e0","ce3/native.lib":"1f48cf0ce40bd75acad9e88d1acd1995d5f6b67a"}
slots=['RB','RR','LB','LR']
def info(b):return dict(bytes=len(b),sha256=sha(b),git_blob=blob(b))
def record(k,x):dump('ce4/'+k,x)
def emit(k,s):out('ce4/'+k,s)
def tab(k,l):table('ce4/'+k,l)
def rows(n):return list(csv.DictReader((D/n).read_text(encoding='utf8').splitlines()))
def check():
 assert D==root/scope==Path.cwd() and git('rev-parse','HEAD').decode().strip()==P
 assert branch==git('branch','--show-current').decode().strip()=='agent/master-r5-r6-r3'
 assert all(s[3:].startswith(tuple(scope+'/'+k for k in ('ce4/','ecad/','mechanical/'))) for s in git('status','--porcelain','-uall').decode().splitlines())
def native(name,cmd,ok=(0,),timeout=260):
 a=[u.replace(C['linux']+'/delivery/runtime','/proc/self/cwd/ce4/_run')for u in cmd]
 n='ce4/log/'+name+'.json'
 assert not (D/n).exists(),name
 r=execute(a,timeout=timeout);dump(n,r)
 print(name,r['rc'],r['elapsed_s'],flush=True)
 if ok and r['rc']not in ok:raise RuntimeError(str([r['stderr'][-570:],r['stdout'][-260:]]))
 return r
def baseline():
 check()
 assert git('ls-remote','--refs','origin','refs/heads/'+branch).decode().split()[0]==P
 t,ct=git('rev-parse','HEAD^{tree}','HEAD:'+scope).decode().split()
 assert t=='6861f3174f6ffa1b4b2684c9ab264bb06187d366' and ct=='5ffcac6cce04a51e96834da7566ecf3ef8169184'
 tr={r.split('\t')[1]:r.split()[2]for r in git('ls-tree','-r',P+':'+scope).decode().splitlines()}
 assert len(tr)==635 and all(tr[k]==h for k,h in pins3.items())
 assert not any(k.startswith(('ce4/','deliveries/ENERGY-ARCH-04/'))for k in tr)
 inputs={}
 names='ed.py geo.py joint.py guards.py cad_ref.py T0.json GATE_PRESERVATION_MATRIX.json SAFETY_REQUIREMENTS_MATRIX.json log/T0_licenses.json ce2/fixture.py ce2/core.py ce2/fitcheck.py ce2/layout.py ce2/kgraph.py ce2/GPIO.csv ce2/contact84.csv ce2/ICD.json ce2/ki/erc3.json ce2/ki/final3.json ce2/ki/pcbnew.json ce2/slots.json ce2/UID.csv ce3/keeper.json ce3/budget.json ce3/BOM.csv ce3/DFM.json ce3/ICD.json ce3/section.json ce3/native/results.json ce3/native/balanced.partial.json ce3/sources.md ce3/trace.py ce3/placement.json ce3/erc1.json ce3/erc2.json ce3/eco1.json ce3/eco2.json ce3/copper.json ce3/V.json ce3/margins.csv ce3/charge3.py ce3/section.py ce3/serial.csv ce3/RC.csv'.split()
 assert set(names)<=tr.keys()
 for k in tr:
  if k in names or k in pins3 or k.startswith(('ecad/','mechanical/')):
   inputs[k]=r=info((D/k).read_bytes());assert tr[k]==r['git_blob']
 a=(D/'ce3/_run/ARCHIVE_RECEIPT.json').read_bytes()
 assert sha(a)=='639447c8763b313cf208a9d6250f0a8f083182478820b4f2139362d399a414cb'
 receipt=json.loads(a);r=receipt['archive'];vr=r['verification']
 assert r['commit']==P and r['tree']==t and r['status']=='REMOTE_VERIFIED'
 assert vr==obj('ce3/_run/Adelta-verified.json') and vr['actual']==r['delta'] and sha((D/'ce3/_run/Adelta-fetch.log').read_bytes())==vr['log_sha256']
 assert all(tr[k]==o['git_blob']for k,o in r['delta'].items())
 record('EA03_archive.json',dict(original_receipt_sha256=sha(a),archive=r,verified_utc=receipt['verified_utc'],note='Exact A subsection of the original out-of-package receipt. Includes full-byte hash readback. No prior archive retransmission or status change. Central review pending.'))
 emit('.gitignore','/_run/\n/__pycache__/\n')
 for p in ['tmp','config','cache']:(tmp/p).mkdir(parents=True,exist_ok=True)
 emit('_run/kcl.cir','* smoke\nVg s 0 3.7\nRa s q 499\nRb q 0 499\n.op\n.print op v(q)\n.end\n')
 l=native('ng',linux('ngspice','-n','-b','ce4/_run/kcl.cir'));assert '1.850000e+00' in l['stdout'].lower()
 native('sch',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce4/_run/verify.net',rel(board(3,'kicad_sch'))))
 assert netdict(load(tmp/'verify.net'))==netdict(load(board(3,'net')))
 a=native('kernel',linux(F+'/bin/python','-B','-c',"import FreeCAD as A, Part; x=Part.makeCylinder(.5,1); assert x.isValid() and abs(x.Volume-0.785398163)<1e-8; print(A.Version()[:3],Part.OCC_VERSION,x.Volume)",cad=True))
 print(a['stdout'][-160:])
 def write_cap():
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w')as z:z.writestr('cap',b'EA04')
  with zipfile.ZipFile(io.BytesIO(b.getvalue()))as z:assert z.testzip()==None and z.read('cap')==b'EA04'
 write_cap()
 record('T0.json',dict(task=task,version=version,at=now(),parent=P,tree=t,candidate_tree=ct,candidate_count=len(tr),central=central,central_tree='71c6c8e58338aeac18bdcfddc6515f4fe45685f4',binding=fixed,latest_state=['c642175b6bc313df8a329de099dccd24dad9e112','314124d738d44492a72d9c80e0d66ab6385def2d','user-confirmed 1/1, contract fixed'],inputs=inputs,GitHub='Two git/commits and seven central blob checks, gh API push true, public unprotected, remote==P, initially clean, one worktree on authorized branch, sole writer. No installation or paid resource.',PQ25='OpenAI Codex GPT-6 (declared by host), exact deployment UNKNOWN. Native design automation, numerical and source review only. No physical validation.',PQ26=dict(Python=sys.version,KiCad='9.0.9 Ubuntu native PCB3 netlist match. Central 10.0.8 not installed locally',ngspice='42 1.85V at two equal resistors',FreeCAD=a['stdout'].strip()[-120:],licence='OSS local use only. KiCad GPL, ngspice BSD with bundled notices, FreeCAD LGPL-2.1-or-later, Python PSF, in-tree parser geo.py. dpkg + conda and inherited log/T0_licenses.json. No third-party PDF or vendor model redistribution.'),PQ27=dict(cpu_logical=12,host_KiB=[16495480,1359928],wsl_available_MiB=7177,free_disk=shutil.disk_usage(D).free,quota='UNKNOWN',plan='Serialized ws, bounded one waveform per case, XZ lossless, ZIP CRC smoke. P0 first, measured work separate.'),result='PASS_SCOPED digital only'))
 print('T0',len(inputs),now())
if __name__=='__main__':baseline()

