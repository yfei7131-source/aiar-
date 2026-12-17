"""EA05 root, local KiCad 9, OCC and ngspice. Fixed P. No deployment."""
import sys
sys.path.insert(0,'.')
from geo import *
from joint import netdict,pads,pinsym
import lzma,struct,copy,shutil
B=D/'ce5';tmp=B/'_run'
P='44a69ae37d09c5a8512bfa30e4f98a6ac0e00056'
central='52dd2dde0b19baac66ec28715720fe39999b46e4';repo='yfei7131-source/aiar-'
task='HALO-INT02-ENERGY-ARCH-05';version='OD367-EA05-r1'
fixed=[{"path":"STATE.md","ref":"52dd2dde0b19baac66ec28715720fe39999b46e4","sha":"95089e1054a7cbd928cd97076b3241059566b726"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-05/EXECUTION.md","ref":"52dd2dde0b19baac66ec28715720fe39999b46e4","sha":"d3f668e27351f338a94fb9d934e12808a105bc51"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-05/PROMPT_QA_V3.md","ref":"52dd2dde0b19baac66ec28715720fe39999b46e4","sha":"b0cb20c0c0f23fbc38f24029bd250cde3eb64522"},{"path":"research/GOVERNANCE/RD-REFORM-V1/CORE_ENGINEERING_FIRST_V1.0.md","ref":"52dd2dde0b19baac66ec28715720fe39999b46e4","sha":"cffcd70677f5316088534f452477815a2933a7c8"},{"path":"research/GOVERNANCE/RD-REFORM-V1/AGENT_OUTPUT_SYNC_V1.0.md","ref":"52dd2dde0b19baac66ec28715720fe39999b46e4","sha":"fbb1f6df2121d3040141d09ff82019c6f2f94d92"},{"path":"research/PROMPT-QA/PROMPT_ENGINEERING_STANDARD_V3.0.md","ref":"52dd2dde0b19baac66ec28715720fe39999b46e4","sha":"114ac210b372a00e3e0e00364ce01b3768821680"},{"path":"STATE.md","ref":"c2d55e790f64746a379fe14d72f1394bd4b1cee9","sha":"f84295b0d8d81fe9fd93632ab55575f1b1c8fe19"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-04/CENTRAL_REVIEW_DEC217_222.md","ref":"c2d55e790f64746a379fe14d72f1394bd4b1cee9","sha":"191658879f26afe13d9bf8a5a71f1a8c6e733862"}]
pins4={"ce4/HANDOFF.md":"68a7506126f255289cbd4c83f009becc57818ff5","ce4/acceptance.csv":"32bb0800bb29c8c029bf9c10d91681db98d728a1","ce4/decisions.md":"d4a3a5402cc08d68edbde6ef08322feebe47f4b1","ce4/FACT.json":"b4d41aab945246cf2c0bc4dd38b0ee743eaf0fd6","ce4/V.json":"87d994903915eef05e47bf476f0e333a68bc0ef8","ce4/BOM.csv":"763e66e7d632e764ed810c575c85c7b29248b9c2"}
slots=['RB','RR','LB','LR']
def info(b):return dict(bytes=len(b),sha256=sha(b),git_blob=blob(b))
def record(k,x):dump('ce5/'+k,x)
def emit(k,s):out('ce5/'+k,s)
def tab(k,l):table('ce5/'+k,l)
def rows(n):return list(csv.DictReader((D/n).read_text(encoding='utf8').splitlines()))
def check():
 assert D==root/scope==Path.cwd() and git('rev-parse','HEAD').decode().strip()==P
 assert branch==git('branch','--show-current').decode().strip()=='agent/master-r5-r6-r3'
 assert all(s[3:].startswith(tuple(scope+'/'+k for k in ('ce5/','ecad/','mechanical/'))) for s in git('status','--porcelain','-uall').decode().splitlines())
def native(name,cmd,ok=(0,),timeout=260):
 a=[u.replace(C['linux']+'/delivery/runtime','/proc/self/cwd/ce5/_run')for u in cmd]
 n='ce5/log/'+name+'.json'
 assert not (D/n).exists(),name
 r=execute(a,timeout=timeout);dump(n,r)
 print(name,r['rc'],r['elapsed_s'],flush=True)
 if ok and r['rc']not in ok:raise RuntimeError(str([r['stderr'][-570:],r['stdout'][-260:]]))
 return r
def baseline():
 check()
 assert git('ls-remote','--refs','origin','refs/heads/'+branch).decode().split()[0]==P
 t,ct=git('rev-parse','HEAD^{tree}','HEAD:'+scope).decode().split()
 assert t=='b44179b4625e773cb8d99ec8ee6da82fafcc594f' and ct=='8192cc592b34ad7de2810cfb8050fdcabbaeabdd'
 tr={r.split('\t')[1]:r.split()[2]for r in git('ls-tree','-r',P+':'+scope).decode().splitlines()}
 assert len(tr)==885 and all(tr[k]==h for k,h in pins4.items())
 assert not any(k.startswith(('ce5/','deliveries/ENERGY-ARCH-05/'))for k in tr)
 inputs={}
 names='ed.py geo.py joint.py guards.py cad_ref.py T0.json GATE_PRESERVATION_MATRIX.json SAFETY_REQUIREMENTS_MATRIX.json log/T0_licenses.json ce2/fixture.py ce2/core.py ce2/fitcheck.py ce2/layout.py ce2/kgraph.py ce2/GPIO.csv ce2/contact84.csv ce2/ICD.json ce2/slots.json ce2/UID.csv ce3/BOM.csv ce3/DFM.json ce3/sources.md ce3/V.json ce3/margins.csv ce4/Ahead.net ce4/Rig.net ce4/Veto.net ce4/ICD.json ce4/CAD.json ce4/ECO.json ce4/cost.json ce4/drivers.csv ce4/service.json ce4/sources.md ce4/rig.json ce4/ahead.json ce4/veto.json ce4/copper.json ce4/ea.py ce4/T0.json'.split()
 assert set(names)<=tr.keys()
 for k in tr:
  if k in names or k in pins4 or k.startswith(('ecad/','mechanical/')):
   inputs[k]=r=info((D/k).read_bytes());assert tr[k]==r['git_blob']
 a=(D/'ce4/_run/ARCHIVE_RECEIPT.json').read_bytes()
 assert sha(a)=='3e7d1c5aedfe16ae0cd489ff76b1752630ade743031e9698657ce86802cabe7c'
 receipt=json.loads(a);r=receipt['archive'];vr=r['verification']
 assert r['commit']==P and r['tree']==t and r['status']=='REMOTE_VERIFIED'
 assert vr['actual']==r['delta'] and r['verified_full_bytes']==85016009 and r['verified_files']==5
 assert all(tr[k]==o['git_blob']for k,o in r['delta'].items())
 emit('EA04_ARCHIVE_RECEIPT.json',a)
 emit('.gitignore','/_run/\n/__pycache__/\n/log/\n')
 for p in ['tmp','config','cache']:(tmp/p).mkdir(parents=True,exist_ok=True)
 emit('_run/kcl.cir','* smoke\nVg s 0 3.7\nRa s q 499\nRb q 0 499\n.op\n.print op v(q)\n.end\n')
 l=native('ng',linux('ngspice','-n','-b','ce5/_run/kcl.cir'));assert '1.850000e+00' in l['stdout'].lower()
 native('sch',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce5/_run/verify.net',rel(board(3,'kicad_sch'))))
 assert netdict(load(tmp/'verify.net'))==netdict(load(board(3,'net')))
 native('release',linux('sh','-c','kicad-cli version && ngspice -v && dpkg-query -W kicad ngspice'))
 a=native('kernel',linux(F+'/bin/python','-B','-c',"import FreeCAD as A, Part; x=Part.makeCylinder(.5,1); assert x.isValid() and abs(x.Volume-0.785398163)<1e-8; print(A.Version()[:3],Part.OCC_VERSION,x.Volume)",cad=True))
 print(a['stdout'][-160:])
 def write_cap():
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w')as z:z.writestr('cap',b'EA05')
  with zipfile.ZipFile(io.BytesIO(b.getvalue()))as z:assert z.testzip()==None and z.read('cap')==b'EA05'
 write_cap()
 record('T0.json',dict(task=task,version=version,at=now(),parent=P,tree=t,candidate_tree=ct,candidate_count=len(tr),central=central,central_tree='81d9a6615766b09a34eb799459b6a3b65a35c98d',binding=fixed,latest_state=fixed[0],inputs=inputs,GitHub='Three git/commits and eight central blob checks, gh API push true, remote==P, initially clean, one worktree on authorized branch, sole writer. No installation or paid resource.',PQ25='OpenAI Codex GPT-6 (declared by host), exact deployment UNKNOWN. Native design automation, numerical and source review only. No physical validation.',PQ26=dict(Python=sys.version,KiCad='9.0.9 Ubuntu native PCB3 netlist match. Central 10.0.8 not installed locally',ngspice='42 1.85V at two equal resistors',FreeCAD=a['stdout'].strip()[-120:],licence='OSS local use only. KiCad GPL, ngspice BSD with bundled notices, FreeCAD LGPL-2.1-or-later, Python PSF, in-tree parser geo.py. dpkg + conda and inherited log/T0_licenses.json. No third-party PDF or vendor model redistribution.'),PQ27=dict(cpu_logical=12,host_KiB=[16495480,1079548],wsl_available_MiB=7200,free_disk=shutil.disk_usage(D).free,quota='UNKNOWN',plan='Serialized ws, bounded one waveform per case, XZ lossless, ZIP CRC smoke. P0 first, measured work separate.'),result='PASS_SCOPED digital only'))
 print('T0',len(inputs),now())
if __name__=='__main__':baseline()
