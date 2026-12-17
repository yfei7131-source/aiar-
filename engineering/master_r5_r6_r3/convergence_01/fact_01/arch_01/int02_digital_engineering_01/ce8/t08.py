"""One admission, run from fixed parent with this file in an external working directory."""
import sys,os,shutil,zipfile,io
sys.path.insert(0,'.')
from joint import *
import numpy as np, pcbnew as pcb
S=Path(__file__).resolve().parent
Z='9332f577fa08e9f741ef3f98564673d2e68b1104'
P='059e660a88b96d23ec223d5aec40f205037a8703'
G='3d583feaaeac5528a94cae62455582adf650acb5'
H='0fed0ab903af0a1ec535cde73a9c005a573ead43'
task='HALO-INT02-JOINT-08'
td='research/INT-02/CR01-R5-R6-R3/'+task+'/'
assert git('rev-parse','HEAD','HEAD^{tree}',Z+'^{tree}',Z+'^',G+'^{tree}',H+'^','HEAD^').decode().split()==[P,'22254dbc4b6531c89a2b2fe5de485ae8e4adde36','39af44104a5a5053dc9708aec4a1b25abeaf6466',G,'319b6b00b849d3791f413252db2665fed461c50b',Z,'52c6c31f7377df7f6b847cc5f4e7a56bda232fb7']
assert git('branch','--show-current').decode().strip()==branch and not git('status','--porcelain','-uall')
assert git('worktree','list','--porcelain').decode().splitlines().count('branch refs/heads/'+branch)==1
assert git('ls-remote','--refs','origin','refs/heads/'+branch,'refs/heads/main').decode().split()[::2]==[P,H]
assert git('diff','--name-only',Z,H).decode().strip()=='STATE.md'
assert not (D/'ce8').exists() and not (D/'deliveries/JOINT-08').exists()
data={}
for ref,paths in [(Z,['STATE.md',td+'EXECUTION.md',td+'PROMPT_QA_V3.md',td+'JOINT_REVIEW.md',td+'A0_MARGIN.csv']),(G,['research/GOVERNANCE/RD-REFORM-V1/CORE_ENGINEERING_FIRST_V1.0.md','research/GOVERNANCE/RD-REFORM-V1/AGENT_OUTPUT_SYNC_V1.0.md','research/PROMPT-QA/PROMPT_ENGINEERING_STANDARD_V3.0.md','research/PROMPT-QA/PROMPT_QA_V1.0.md']),(P,[scope+'/ce7/'+n for n in 'HANDOFF.md caps.csv net_delta.json ERC25.csv acceptance.csv trace.csv'.split()])]:
 for n in paths:
  b=git('show',ref+':'+n);data[n]=[ref,blob(b),sha(b),len(b)]
  if ref==P:assert b==(root/n).read_bytes()
  if ref==G:assert len(b.decode())>1500 and ('门禁'in b.decode() or '准入'in b.decode())
  if ref==Z and n.endswith(('JOINT_REVIEW.md','A0_MARGIN.csv')):assert git('show',G+':'+n)==b
assert [x[1] for x in data.values()]=='fa6c27388309886f60ef5cf2de432dd9bf6f3de5 6204ec7de2271afc8c789f53496e196a6445bf24 4fc13901309216589144da59ba9a5a2e468a7c24 a3495489a022afa08060bab763803463923cdcb3 8cb795753d0726964af8dd6afa60de90713626c8 cffcd70677f5316088534f452477815a2933a7c8 fbb1f6df2121d3040141d09ff82019c6f2f94d92 114ac210b372a00e3e0e00364ce01b3768821680 dd034304425696daa5f3883c36d4a04ef03fffae 5cf1621d1b8a1dec8a73f6e6109b4b8729478bea 33fd58c17410c9dceefe0cd95916e16f8856e524 7657c7f7c216b253fcc06e8be7c42468cf8658bf e6e3367ddb8b816e5f568cb11146fa3ac32a9882 7b25fc2bad2997e8dc660473c29fd1c3b43c6a21 470500ccb837b6952f0b4243c56993364f56329b'.split()
live=git('show',H+':STATE.md')
rights=json.loads(sp.check_output(['gh','api','repos/yfei7131-source/aiar-','--jq','{visibility,push:.permissions.push,pull:.permissions.pull}']))
assert rights['push'] and rights['pull'] and b'SUBMITTED_USER_CONFIRMED'in live
logs=[dict(task=task,at=now(),bindings=data,main_registration=[H,blob(live),'STATE.md only'],branch=branch,clean=True,access=rights,one_writer='00 MASTER, exactly one checkout for this branch',cpu=os.cpu_count(),ram_KiB=json.loads(os.environ['JRAM']),disk_free=shutil.disk_usage('.').free,python=sys.version,parser='geo + joint @ P and independent SWIG PCBNew '+pcb.GetBuildVersion(),model='host Codex GPT-6, independent arithmetic, pin and shape checks. No external agents, no physical action. Token quota and wall limits UNKNOWN. Sequential bounded runs.')]
def run(*args):
 p=sp.run(args,capture_output=True,timeout=85)
 clean=lambda x:str(x).replace(str(Path.home()),'$HOME').replace(str(S),'$TMP')
 r=dict(argv=[clean(a) for a in args],rc=p.returncode,out=clean(p.stdout.decode('utf8','replace')),err=clean(p.stderr.decode('utf-16le'if p.stderr.startswith(b'w\x00')else'utf8','replace'))[:130])
 logs.append(r);print(r['rc'],r['out'][:140],flush=True);(S/'t0.json').write_bytes(enc(logs))
 assert not p.returncode
 return r['out']
K=Path(sys.executable).with_name('kicad-cli.exe')
assert '10.0.8'in run(K,'version')and 'GPLv3'in(K.parent.parent/'COPYRIGHT.txt').read_text(encoding='utf8')
p=board(3,'kicad_sch');shutil.copyfile(p,S/p.name)
run(K,'sch','export','netlist','--format','kicadsexpr','-o',S/'p.net',S/p.name)
assert netdict(load(S/'p.net'))==netdict(load(board(3,'net')))
assert len(list(pcb.LoadBoard(str(board(1))).GetFootprints()))==len(many(load(board(1)),'footprint'))
a=run('wsl.exe','-e','sh','-c','ngspice -v; head -n 24 /usr/share/doc/ngspice/copyright; free -m')
(S/'s.cir').write_text('* unit\nV1 n 0 3.6\nR1 n a 1000\nR2 a 0 2000\n.op\n.print op v(a)\n.end\n')
assert '2.400000e+00'in run('wsl.exe','-e','ngspice','-n','-b','/mnt/d/AI-AR眼镜/jh08work/s.cir').lower()
fc=next(Path('D:/ZYD-Toolchain/freecad/conda-meta').glob('freecad-*.json'))
logs.append(dict(cad_license=json.loads(fc.read_bytes())['license'],numpy=np.__version__,KiCad='GPLv3+',ngspice='local Debian copyright, mixed BSD-like',zlib=zipfile.zlib.ZLIB_VERSION))
args=obj('ce6/log/kernel.json')['argv']
assert '7.9' in run(*[x.replace('/proc/self/cwd/ce6/_run','/mnt/d/AI-AR眼镜/jh08work')for x in args[:-1]],'import FreeCAD as A,Part; x=Part.makeBox(2,3,4);assert abs(x.Volume-24)<1e-8;print(A.Version()[:3],Part.OCC_VERSION,x.Volume)')
z=io.BytesIO()
with zipfile.ZipFile(z,'w',8)as f:f.writestr('p',enc(data))
assert zipfile.ZipFile(z).read('p')==enc(data)
logs.append(dict(PQ25='Scoped pin, geometry, script and arithmetic verification',PQ26='Native trials and licenses recorded, no tools redistributed',PQ27='sequential local, RAW ZIP test, no spend, unknown limits remain',result='ADMIT_DIGITAL_ONLY'))
(S/'t0.json').write_bytes(enc(logs))
print('ADMIT',logs[0]['ram_KiB'],logs[0]['disk_free'],a[-220:])

