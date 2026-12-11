from preflight import *
import tempfile
assert window==2
log=[]
a=next(q for q in obj('FIXED_INPUT_INDEX.json')['files'] if q['commit']==pcb and 'PCB1_' in q['path'])
with tempfile.TemporaryDirectory(dir=here) as d:
 f=Path(d).name+'/PCB1.kicad_pcb'
 Path(f).write_bytes(raw(0,a['path'],pcb))
 t=cmd(['wsl.exe','-e','python3','-B','ki_witness.py',f])
 log.append(t);dump('NATIVE_ME.json',log);print(t['rc'],t['stdout'],t['stderr'][-450:]);assert t['rc']==0
 assert sha(Path(f).read_bytes())==obj('KICAD_WITNESS.json')['sha256']==a['sha256']
