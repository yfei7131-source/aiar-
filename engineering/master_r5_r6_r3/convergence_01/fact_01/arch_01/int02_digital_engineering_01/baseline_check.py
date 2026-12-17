from ed import *
from joint import netdict,load
guard()
before=obj('NATIVE.json')
a={}
for i in [1,2,3]:
 f=D/f'delivery/pre{i}.net';a[i]=dict(raw_sha256=sha(f.read_bytes()),node_hash=sha(enc(sorted(netdict(load(f)).items()))))
dump('checks/netlist_baseline.json',a)
run('V_stage_labels',['python','-B','joint.py'])
after=obj('NATIVE.json')
assert before['parts']==after['parts'] and before['mechanical']==after['mechanical']
edge=obj('PACKAGE_IDENTITY.json')
for i in [1,2,3]:
 k=f'PCB{i}'
 pre=after['statistics'][k]['reports']['pre'];post=after['statistics'][k]['reports']['post']
 print(k,pre['unconnected'],post['unconnected'],sum(pre['drc'].values()),sum(post['drc'].values()))
 for tag,r in [('pre',pre),('persist',post),('orient' if i<3 else 'post',post)]:
  q=obj(f'checks/{tag}{i}_drc.json')
  assert r['drc']==Counter(t['type']for t in q['violations']) and r['unconnected']==len(q['unconnected_items'])
 assert before['statistics'][k]['reports']['post']==post
 before['statistics'][k]['reports']['pre']=pre
 assert before['statistics'][k]==after['statistics'][k]
 assert edge['files'][rel(board(i))]['after']==after['mechanical'][k]['native_sha256']
assert sum(sum(t['reports']['pre']['drc'].values())for t in after['statistics'].values())==189
assert sum(t['reports']['pre']['unconnected']for t in after['statistics'].values())==815
run('P1_persist_assembly',linux(F+'/bin/python','-B','rebind.py','cad',cad=True))
run('V_persist_checks',['python','-B','validate.py','--record'])
