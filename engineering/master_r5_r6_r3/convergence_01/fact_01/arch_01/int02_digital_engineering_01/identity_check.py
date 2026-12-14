from ed import *
guard()
p='checks/pcbnew.json';old=obj(p);saved='delivery/before_id.json'
if not (D/saved).exists():out(saved,(D/p).read_bytes(),'xb')
assert sha((D/saved).read_bytes())==obj('PACKAGE_IDENTITY.json')['prior_readback']
old=obj(saved)
if not (D/'log/P1_persist_read.json').exists():run('P1_persist_read',linux('/usr/bin/python3','-B','native.py'))
new=obj(p);check=obj('checks/frame_invariance.json')
for i,q in old.items():
 assert new[i]['source_sha256']==sha(board(i).read_bytes())
 q['source_sha256']=new[i]['source_sha256']
 assert new[i]==q
check['orientation_readback']=check['current_native']
check['current_native']=sha((D/p).read_bytes())
check['description_only_invariant']=True
dump('checks/frame_invariance.json',check)
before=obj('NATIVE.json')
run('V_persist_map',['python','-B','joint.py'])
after=obj('NATIVE.json')
assert before['parts']==after['parts'] and before['statistics']==after['statistics']
for p,b in before['mechanical'].items():
 b['native_sha256']=after['mechanical'][p]['native_sha256']
 assert b==after['mechanical'][p]
run('P1_persist_assembly',linux(F+'/bin/python','-B','rebind.py','cad',cad=True))
run('V_persist_checks',['python','-B','validate.py','--record'])
print('Identity, geometry, pins, DRC, native track map, CAD, waves and fail controls retained.')
