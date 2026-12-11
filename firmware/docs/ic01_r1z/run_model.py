from preflight import *
import tempfile
assert window==1 and obj('PREFLIGHT.json')['task']==task
runs=[]
with tempfile.TemporaryDirectory(dir=here) as d:
 exe=Path(d).name+'/host'
 for call in [['wsl.exe','-e','gcc','-std=c11','-O2','-Wall','-Wextra','-Werror','admission_model.c','-o',exe],['wsl.exe','-e','./'+exe],['C:/codex-tools/glasses-idf/unpacked/xtensa-esp-elf/bin/xtensa-esp-elf-gcc.exe','-std=c11','-Wall','-Wextra','-Werror','-fsyntax-only','admission_model.c']]:
  r=cmd(call);runs.append(r);dump('MODEL_COMMANDS.json',runs);print(r['rc'],r['stdout'],r['stderr'][:250]);assert r['rc']==0
assert 'eligible=16 denied=786416' in runs[1]['stdout']
