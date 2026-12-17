"""CR06 root, local KiCad 9, OCC and ngspice. Fixed P. No deployment."""
import sys
sys.path.insert(0,'.')
from geo import *
from joint import netdict,pads,pinsym
import lzma,struct,copy,shutil
B=D/'ce6';tmp=B/'_run'
P='f4533de796385dcfd591ed77f1a08099da2b5856'
central='6ee31cf90be17fcd1488c034fc11780c4a8a37c7';repo='yfei7131-source/aiar-'
task='HALO-INT02-CIRCUIT-ROUTING-06';version='OD367-CR06-r1'
fixed=[{"path":"STATE.md","ref":"6ee31cf90be17fcd1488c034fc11780c4a8a37c7","sha":"79d411f88406527f0d0d85a17ea66f0ff8ed8302"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-CIRCUIT-ROUTING-06/EXECUTION.md","ref":"6ee31cf90be17fcd1488c034fc11780c4a8a37c7","sha":"99e97ef6eea41f8a341e6e542772c5938bf9c54a"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-CIRCUIT-ROUTING-06/PROMPT_QA_V3.md","ref":"6ee31cf90be17fcd1488c034fc11780c4a8a37c7","sha":"9eda15c04b5ee8aa9733db97db170c1125b9e14c"},{"path":"research/GOVERNANCE/RD-REFORM-V1/CORE_ENGINEERING_FIRST_V1.0.md","ref":"6ee31cf90be17fcd1488c034fc11780c4a8a37c7","sha":"cffcd70677f5316088534f452477815a2933a7c8"},{"path":"research/GOVERNANCE/RD-REFORM-V1/AGENT_OUTPUT_SYNC_V1.0.md","ref":"6ee31cf90be17fcd1488c034fc11780c4a8a37c7","sha":"fbb1f6df2121d3040141d09ff82019c6f2f94d92"},{"path":"research/PROMPT-QA/PROMPT_ENGINEERING_STANDARD_V3.0.md","ref":"6ee31cf90be17fcd1488c034fc11780c4a8a37c7","sha":"114ac210b372a00e3e0e00364ce01b3768821680"},{"path":"STATE.md","ref":"beac6a2a332367e0105c75d5329a738a42c70537","sha":"604e574a7f648d62d16eecb4a16e76208e265125"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-05/CENTRAL_REVIEW_DEC224_230.md","ref":"beac6a2a332367e0105c75d5329a738a42c70537","sha":"0b31ddba913cdc0573430493153dc4e1444fe5ca"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-05/ERC_REVIEW.csv","ref":"beac6a2a332367e0105c75d5329a738a42c70537","sha":"d41b9e8616a6d3643da977f9b1ce3df26bfa23a3"},{"path":"research/INT-02/CR01-R5-R6-R3/HALO-INT02-ENERGY-ARCH-05/ROUTING_SCREEN.csv","ref":"beac6a2a332367e0105c75d5329a738a42c70537","sha":"5add843b0e92576f74f299d98589e309ba72386d"}]
pins5={"ce5/HANDOFF.md":"783c67d96ab437269f9697b77823e514445d1649","ce5/acceptance.csv":"68c493e6b1730964a3ca4d18342ae01e3b5f0216","ce5/drivers.csv":"ff573a29b6cec6319d9b3c745652f88367b4cbc7","ce5/edges.csv":"a8574e6bf4baf2f5856cd615781d51a8869978aa","ce5/nets.csv":"08b4936630bd842bcbd7bd8fe0db4ed5ad28fdd2","ce5/V.json":"1b9d0424e4d6719c09e68ab57db9f31c926eb3e8"}
slots=['RB','RR','LB','LR']
def info(b):return dict(bytes=len(b),sha256=sha(b),git_blob=blob(b))
def record(k,x):dump('ce6/'+k,x)
def emit(k,s):out('ce6/'+k,s)
def tab(k,l):table('ce6/'+k,l)
def rows(n):return list(csv.DictReader((D/n).read_text(encoding='utf8').splitlines()))
def check():
 assert D==root/scope==Path.cwd() and git('rev-parse','HEAD').decode().strip()==P
 assert branch==git('branch','--show-current').decode().strip()=='agent/master-r5-r6-r3'
 assert all(s[3:].startswith(tuple(scope+'/'+k for k in ('ce6/','ecad/kicad_project/','ecad/symbols/'))) for s in git('status','--porcelain','-uall').decode().splitlines())
def native(name,cmd,ok=(0,),timeout=260):
 a=[u.replace(C['linux']+'/delivery/runtime','/proc/self/cwd/ce6/_run')for u in cmd]
 n='ce6/log/'+name+'.json'
 assert not (D/n).exists(),name
 r=execute(a,timeout=timeout);dump(n,r)
 print(name,r['rc'],r['elapsed_s'],flush=True)
 if ok and r['rc']not in ok:raise RuntimeError(str([r['stderr'][-570:],r['stdout'][-260:]]))
 return r
def baseline():
 check()
 assert git('ls-remote','--refs','origin','refs/heads/'+branch).decode().split()[0]==P
 t,ct=git('rev-parse','HEAD^{tree}','HEAD:'+scope).decode().split()
 assert t=='f1c4065e25c5a95671e9fa6397d403eab9433e2e' and ct=='d70a60b52302355cf92072451817c41921dd703d'
 tr={r.split('\t')[1]:r.split()[2]for r in git('ls-tree','-r',P+':'+scope).decode().splitlines()}
 assert len(tr)==1104 and all(tr[k]==h for k,h in pins5.items())
 assert not any(k.startswith(('ce6/','deliveries/CIRCUIT-ROUTING-06/'))for k in tr)
 inputs={}
 names='ed.py geo.py joint.py guards.py cad_ref.py T0.json GATE_PRESERVATION_MATRIX.json SAFETY_REQUIREMENTS_MATRIX.json log/T0_licenses.json ce2/core.py ce2/fitcheck.py ce2/layout.py ce2/kgraph.py ce2/GPIO.csv ce2/contact84.csv ce2/ICD.json ce2/slots.json ce2/DFM.json ce2/UID.csv ce3/sources.md ce3/serial.csv ce3/V.json ce4/V.json ce4/sources.md ce5/T0.json ce5/ECO.json ce5/FACT.json ce5/BOM.csv ce5/energy.json ce5/sources.md ce5/cost.json ce5/copper.json ce5/CAD.json ce5/ICD.json ce5/trace.json ce5/ports.csv ce5/Limit.net ce5/Sentinel.net ce5/limit.json ce5/sentinel.json ce5/charge/campaign.json ce5/power/campaign.json ce5/flex.py ce5/fanout.csv ce5/privacy.csv ce5/Envelope.step ce5/postdrc1.json ce5/postdrc2.json ce5/postdrc3.json ce5/posterc1.json ce5/posterc2.json ce5/posterc3.json'.split()
 assert set(names)<=tr.keys()
 for k in tr:
  if k in names or k in pins5 or k.startswith(('ecad/','mechanical/')):
   inputs[k]=r=info((D/k).read_bytes());assert tr[k]==r['git_blob']
 a=(D/'ce5/_run/ARCHIVE_RECEIPT.json').read_bytes()
 assert sha(a)=='d21a1745ee1a85247ec76af6f7aecf7522016550fb02e6d7e46926596ddc7351'
 receipt=json.loads(a);r=receipt['archive'];vr=r['verification']
 assert r['commit']==P and r['tree']==t and r['status']=='REMOTE_VERIFIED'
 assert vr['actual']==r['delta'] and r['verified_full_bytes']==44067940 and r['verified_files']==5
 assert all(tr[k]==o['git_blob']for k,o in r['delta'].items())
 emit('EA05_ARCHIVE_RECEIPT.json',a)
 emit('.gitignore','/_run/\n/__pycache__/\n')
 for p in ['tmp','config','cache']:(tmp/p).mkdir(parents=True,exist_ok=True)
 emit('_run/kcl.cir','* smoke\nVg s 0 3.7\nRa s q 499\nRb q 0 499\n.op\n.print op v(q)\n.end\n')
 for meta in fixed[-2:]:
  b=sp.check_output(['gh','api','repos/'+repo+'/contents/'+meta['path']+'?ref='+meta['ref'],'-H','Accept: application/vnd.github.raw+json'],timeout=75)
  assert blob(b)==meta['sha']
  emit('_run/'+Path(meta['path']).name,b)
 l=native('ng',linux('ngspice','-n','-b','ce6/_run/kcl.cir'));assert '1.850000e+00' in l['stdout'].lower()
 native('sch',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce6/_run/verify.net',rel(board(3,'kicad_sch'))))
 assert netdict(load(tmp/'verify.net'))==netdict(load(board(3,'net')))
 native('release',linux('sh','-c','kicad-cli version && ngspice -v && dpkg-query -W kicad ngspice'))
 a=native('kernel',linux(F+'/bin/python','-B','-c',"import FreeCAD as A, Part; x=Part.makeCylinder(.5,1); assert x.isValid() and abs(x.Volume-0.785398163)<1e-8; print(A.Version()[:3],Part.OCC_VERSION,x.Volume)",cad=True))
 print(a['stdout'][-160:])
 def write_cap():
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w')as z:z.writestr('cap',b'CR06')
  with zipfile.ZipFile(io.BytesIO(b.getvalue()))as z:assert z.testzip()==None and z.read('cap')==b'CR06'
 write_cap()
 record('T0.json',dict(task=task,version=version,at=now(),parent=P,tree=t,candidate_tree=ct,candidate_count=len(tr),central=central,central_tree='2a8a654187332448dac2f78fec0d5aef871f6007',binding=fixed,latest_state=fixed[0],inputs=inputs,GitHub='Three git/commits and ten central blob checks, gh API push true, remote==P, initially clean, one worktree on authorized branch, sole writer. No installation or paid resource.',PQ25='OpenAI Codex GPT-6 (declared by host), exact deployment UNKNOWN. Native design automation, numerical and source review only. No physical validation.',PQ26=dict(Python=sys.version,KiCad='9.0.9 Ubuntu native PCB3 netlist match. Central 10.0.8 not installed locally',ngspice='42 1.85V at two equal resistors',FreeCAD=a['stdout'].strip()[-120:],licence='OSS local use only. KiCad GPL, ngspice BSD with bundled notices, FreeCAD LGPL-2.1-or-later, Python PSF, in-tree parser geo.py. dpkg + conda and inherited log/T0_licenses.json. No third-party PDF or vendor model redistribution.'),PQ27=dict(cpu_logical=12,host_KiB=[16495480,787064],wsl_available_MiB=7108,free_disk=shutil.disk_usage(D).free,quota='UNKNOWN',plan='Serialized ws, bounded one waveform per case, XZ lossless, ZIP CRC smoke. P0 first, measured work separate.'),result='PASS_SCOPED digital only'))
 print('T0',len(inputs),now())
if __name__=='__main__':baseline()
