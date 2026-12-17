"""Run on an independent, remote-only bare Git directory after archiving. No network writes."""
from seal import *
def verify(rb):
 g=['git','-C',str(rb)]
 def query(*args):return sp.check_output(g+list(args)).decode().strip()
 assert not (P(rb)/'objects/info/alternates').exists()
 a=query('rev-parse','A');c=query('rev-parse','A^');p=query('rev-parse','A^^')
 assert p==parent and query('rev-parse','P')==parent and query('rev-parse','P^{tree}')==T['P_tree']
 assert query('rev-list','--count',p+'..'+a)=='2'
 assert query('log','-1','--format=%P','A')==c and query('log','-1','--format=%P',c)==p
 pc=listdiff(g,p,c);ca=listdiff(g,c,a)
 assert pc==changed() and ca==sorted((D/k).as_posix() for k in filesA)
 assert listdiff(g,p,a)==sorted(pc+ca)
 remote=objects(g,a,ca);bag={P(k).name:v for k,v in remote.items()}
 checks=inspect_pair(bag);z=json.loads(bag[idx]);assert z['C']==c and z['C_tree']==query('rev-parse',c+'^{tree}')
 assert z['P']==p and z['P_tree']==T['P_tree']
 payload=objects(g,c,pc);assert {k:info(b) for k,b in payload.items()}==z['payload']
 assert objects(g,a,pc)==payload
 assert all(P(k).read_bytes()==b for k,b in {**payload,**remote}.items())
 assert json.loads(payload['ce11/T0.json'])==T
 archive=unpack(bag[inner]);v=json.loads(archive[idx])['objects']
 for name,obj in v.items():
  if obj['revision']==c:assert payload[obj['path']]==archive[name]
  else:assert obj['revision']==p and query('rev-parse',p+':'+prefix+obj['path'])==blob(archive[name])
 assert git('ls-remote','origin','refs/heads/'+T['branch']).decode().split()[0]==a
 result=dict(task=T['task'],status='REMOTE_VERIFIED',method='fresh GitHub bare fetch P tree then exact two-commit fast-forward, no local alternates; git cat-file raw bytes at C and A, remote P tree IDs vs ZIP dependencies',remote_head=a,P=p,P_tree=T['P_tree'],C=c,C_tree=z['C_tree'],A=a,A_tree=query('rev-parse','A^{tree}'),compare=dict(P_C=len(pc),C_A=len(ca),P_A=len(pc+ca)),checked=checks,C_bytes=sum(map(len,payload.values())),archive_files={k:info(b) for k,b in bag.items()},central='PENDING',release=False)
 dump(W/'REMOTE_READBACK.json',result);print(enc(result).decode())
if __name__=='__main__':verify(W/'readback.git')
