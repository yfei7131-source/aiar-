import sys,os,shutil,zipfile,io
sys.path.insert(0,'.')
from joint import *
S=Path(__file__).parent
def run7(*a):
 t=time.time()
 q=sp.run(a,capture_output=True,timeout=75)
 r=dict(cmd=[str(x).replace(str(S),'$TMP').replace(str(Path.home()),'$HOME') for x in a],rc=q.returncode,s=round(time.time()-t,3),out=q.stdout.decode('utf8','replace').replace(str(S),'$TMP').replace(str(Path.home()),'$HOME'),err=q.stderr.decode('utf-16le' if q.stderr.startswith(b'w\x00') else 'utf8','replace')[:500])
 logs.append(r);print(r['rc'],r['out'][:160],r['err'][-60:],flush=True)
 (S/'t0.json').write_bytes(enc(logs))
 assert q.returncode==0
 return r['out']
logs=[]
central='9e1b019f3bdbe001925cd026614e82e4c56898e4'
g='e4d9f9950a927db466087dab8c5d41d4a874b5e2'
p='a2dd92d06d83b518617a3233446f665858d3fb0d'
task='HALO-INT02-CIRCUIT-COMPLETION-07'
td='research/INT-02/CR01-R5-R6-R3/'+task+'/'
assert git('rev-parse','HEAD','HEAD^{tree}',central+'^{tree}',central+'^',g+'^{tree}').decode().split()==[p,'78844c91347f90697af6093c57804bf5bb35cfca','d3e64dc302945c5bf66a0efe32736123f96ac7a6',g,'92a59b50b9d0e20f7de164b1ce044dc499360732']
assert git('branch','--show-current').decode().strip()==branch and not git('status','--porcelain','-uall')
assert git('ls-remote','--refs','origin','refs/heads/'+branch,'refs/heads/main').decode().split()[::2]==[p,central]
assert not (D/'ce7').exists() and not (D/'deliveries/CIRCUIT-COMPLETION-07').exists()
data={}
for ref,paths in [(central,['STATE.md',td+'EXECUTION.md',td+'CENTRAL_REVIEW_DEC232_243.md',td+'PROMPT_QA_V3.md']),(g,["research/GOVERNANCE/RD-REFORM-V1/CORE_ENGINEERING_FIRST_V1.0.md","research/GOVERNANCE/RD-REFORM-V1/AGENT_OUTPUT_SYNC_V1.0.md","research/PROMPT-QA/PROMPT_ENGINEERING_STANDARD_V3.0.md"]),(p,[scope+'/ce6/'+n for n in 'HANDOFF.md caps.csv ERC25.csv admission.csv acceptance.csv V.json'.split()])]:
 for n in paths:
  b=git('show',ref+':'+n);data[n]=[ref,blob(b),sha(b),len(b)]
  if ref==p:assert b==(root/n).read_bytes()
assert [x[1]for x in data.values()]=='5d53fc2de12965dd674fe95d8032fe30555ea0a3 e53c23e1bb362d5105bafc8c637f8b4df8120394 c8279a1d9cfdbc2b64fa264d3707d8a85448d163 dc87f8715c0214818f7f920502073d16826ea9f6 cffcd70677f5316088534f452477815a2933a7c8 fbb1f6df2121d3040141d09ff82019c6f2f94d92 114ac210b372a00e3e0e00364ce01b3768821680 86c5b3ebd53dc7c2a6ddd564595ec3266d09fe21 a2099f9da67f0b57d761be414737c3ebb981dbd5 5f70a04222589f895ee6d0837d4b08c33d2cd985 5109df1b2523880dc881e2db6461682bd7217a58 30313fcf22cf00a3fc57a967434a93e33c552ff9 a8eb52b7290c0e3faa7eb3fffbf70c1584ff02d3'.split()
logs.append(dict(task=task,at=now(),bindings=data,branch=branch,clean=True,one_writer='00 MASTER; no other checkout or pending change; recheck before push',cpu=os.cpu_count(),ram_KiB=[16495480,1134084],wsl_MiB=[7806,7266],disk_free=shutil.disk_usage('.').free,python=sys.version,parser='geo.py + joint.py @P, internal Git, PSF Python',model='host Codex GPT-6; deployment, wall time, token quota UNKNOWN. Conditional single process batches. GitHub push permission per gh repo. No physical operations.'))
import numpy as np
K=Path(sys.executable).with_name('kicad-cli.exe')
assert '10.0.8' in run7(K,'version')
assert 'GPLv3' in (K.parent.parent/'COPYRIGHT.txt').read_text(encoding='utf8')
shutil.copytree(D/'ecad',S/'T0'/'ecad',dirs_exist_ok=True)
run7(K,'sch','export','netlist','--format','kicadsexpr','-o',S/'p.net',S/'T0'/rel(board(3,'kicad_sch')))
def cut(p):return {k:n for k,n in netdict(load(p)).items()if not n.startswith('unconnected-')}
assert cut(S/'p.net')==cut(board(3,'net'))
r=run7('wsl.exe','-e','sh','-c','ngspice -v; head -n 24 /usr/share/doc/ngspice/copyright; free -m')
(S/'s.cir').write_text('* unit\nV1 n 0 3.6\nR1 n a 1000\nR2 a 0 2000\n.op\n.print op v(a)\n.end\n')
assert '2.400000e+00' in run7('wsl.exe','-e','ngspice','-n','-b','/mnt/d/AI-AR眼镜/cr07work/s.cir').lower()
fc=next(Path('D:/ZYD-Toolchain/freecad/conda-meta').glob('freecad-*.json'))
logs.append(dict(cad_license=json.loads(fc.read_bytes())['license'],numpy=np.__version__,KiCad='GPLv3+ COPYRIGHT.txt',ngspice='local Debian copyright, mixed BSD-like',zlib=zipfile.zlib.ZLIB_VERSION))
args=obj('ce6/log/kernel.json')['argv']
assert '7.9' in run7(*[x.replace('/proc/self/cwd/ce6/_run','/mnt/d/AI-AR眼镜/cr07work')for x in args[:-1]],'import FreeCAD as A,Part; x=Part.makeBox(2,3,4);assert abs(x.Volume-24)<1e-8;print(A.Version()[:3],Part.OCC_VERSION,x.Volume)')
z=io.BytesIO()
with zipfile.ZipFile(z,'w',8)as f:f.writestr('p',enc(data))
assert zipfile.ZipFile(z).read('p')==enc(data)
logs.append(dict(PQ25='scoped digital: fixed Git, original net parser and arithmetic checked',PQ26='native trial and license records; no tool distribution',PQ27='sequential local only, ZIP round trip, 0 paid; unobserved limits UNKNOWN',result='ADMIT_DIGITAL_ONLY'))
(S/'t0.json').write_bytes(enc(logs))
print('ADMIT')
