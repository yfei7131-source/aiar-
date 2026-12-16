"""Read only. Compare all ratlines to fixed rows. Each report must itself span all and only its own islands."""
from basis import *
from ast import literal_eval
from collections import defaultdict
import itertools
def centered(i):
 assert info(board(int(i)).read_bytes())==obj('ce6/T0.json')['inputs'][rel(board(int(i)))]
 g=obj('ce6/copper.json')[i];assert g==obj('ce5/copper.json')[i]
 a=load(board(int(i)));m={q[1]:q[2]for q in many(a,'net')}
 xy={};net={};label={};rep={};by=defaultdict(lambda:defaultdict(list))
 for t in many(a,'segment'):
  j=v(t,'uuid');xy[j]=[pos(t,h)[:2]for h in ('start','end')];net[j]=m[v(t,'net')];label[j]='track.'+j[:8]
 for r,f in mapf(a).items():
  for t in many(f,'pad'):
   if not one(t,'net'):continue
   j=v(t,'uuid');net[j]=one(t,'net')[1];label[j]=r+'.'+t[1];xy[j]=[world(f,pos(t,'at'))]
 rep.update({j:j for j in net})
 for cl in g['groups']:
  for j in cl:
   if j in rep:rep[j]=cl[0]
 for j,n in net.items():by[n][rep[j]].append(j)
 assert len({k for n in by for k in by[n]})==sum(map(len,by.values()))
 return xy,net,label,rep,by
def key(x):return tuple(sorted(x))
def validate(edges,net,rep,by):
 par={k:k for k in rep.values()}
 def find(a):
  while par[a]!=a:a=par[a]
  return a
 for j,k in edges:
  assert net[j]==net[k]
  a,b=find(rep[j]),find(rep[k]);assert a!=b;par[a]=b
 assert all(len({find(k)for k in gr})==1 for gr in by.values())
def reconcile(src,dst,rep,net):
 # Matching is for accounting only. Never equate two distinct physical islands.
 islands=lambda p:key(rep[x]for x in p)
 pool={key(t):(j,t) for j,t in enumerate(dst,1)};assert len(pool)==len(dst)
 rem=[];answer={}
 for j,t in enumerate(src,1):
  if key(t) in pool:
   q,p=pool.pop(key(t));answer[j]=(q,'same'if t==p else 'order_only',p)
  else:rem.append((j,t))
 for j,t in rem:
  k=min((k for k in pool if net[k[0]]==net[t[0]]),key=lambda k:(islands(k)!=islands(t),-len(set(islands(k))&set(islands(t))),-len(set(k)&set(t)),k))
  q,p=pool.pop(k);answer[j]=(q,'island_anchor' if islands(t)==islands(p) else 'alternate_tree',p)
 assert not pool and len(answer)==len(src)
 return answer
def audit():
 screen=rows('ce6/_run/ROUTING_SCREEN.csv');prior=rows('ce5/edges.csv');nets=rows('ce5/nets.csv')
 assert len(screen)==len(prior)==812 and len(nets)==234
 for r in fixed[-2:]:assert blob((tmp/Path(r['path']).name).read_bytes())==r['sha']
 proof={};edges=[];pairs=[];delta=[];allcu={}
 for i in '123':
  xy,net,label,rep,by=centered(i);print(i,len(net),len(by))
  allcu[i]={n:{h:[dict(id=k,endpoint=label[k],at=xy[k])for k in ks]for h,ks in d.items()}for n,d in by.items()}
  checks=[h for h in nets if h['board']==i];assert len(by)==len(checks)==[127,90,17][int(i)-1]
  for h in checks:
   groups=by[h['net']];ends=sorted(label[j]for g in groups.values()for j in g if not label[j].startswith('track.'))
   assert len(groups)==int(h['islands'])==1+int(h['debt'])and ends==literal_eval(h['ends']) and len(ends)==int(h['pads'])
  runs={'EA05':'ce5/post',**{q:'ce6/'+q for q in ['pre','post','tenpre','tenpost']}}
  reports={};maps={}
  for tag,f in runs.items():
   v0=obj(f+'drc'+i+'.json');L=[tuple(t['uuid']for t in r['items'])for r in v0['unconnected_items']]
   validate(L,net,rep,by);reports[tag]=L
   maps[tag]=reconcile(reports['EA05'],L,rep,net)
  for f,t in [('EA05','pre'),('EA05','tenpre'),('pre','post'),('tenpre','tenpost'),('post','tenpost')]:
   p,q=reports[f],reports[t];old,new=set(map(key,p)),set(map(key,q));audit_map=reconcile(p,q,rep,net)
   delta.append(dict(board=i,source=f,dest=t,scope='unconnected UUID pairs, not nets',counts=Counter(x[1]for x in audit_map.values()),absent=sorted(old-new),added=sorted(new-old),islands_split=0,islands_merged=0,nets_added=[],nets_gone=[],electrical_changes=0))
  for a,h in zip(screen,prior):
   if i!=a['board']:continue
   row=int(a['source_row']);x,y=reports['EA05'][row-1];n=net[x]
   assert i==h['board'] and row==int(h['row']) and n==h['net']==a['net'] and (x,y)==(h['A_id'],h['B_id'])
   assert (label[x],label[y])==(h['A'],h['B'])==(a['end1'],a['end2'])
   assert all(sorted(label[k]for k in by[n][rep[u]])==literal_eval(h['Cu_'+j])for j,u in [('A',x),('B',y)])
   assert all(bool(h[j])==(j in a['flags'].split('+'))for j in ['driver_ERC','space','lib','legacy','identity'])
   r={**a,'UUID1':x,'UUID2':y,'Cu1':rep[x],'Cu2':rep[y],**{j:h[j]for j in ['Cu_A','Cu_B','space','lib','identity','legacy','driver_ERC']}}
   for tag,m in maps.items():
    if tag=='EA05':continue
    rr,ty,ids=m[row]
    r.update({tag+'_row':rr,tag+'_pair':ty,tag+'_uuid':','.join(ids) if ty!='same'else '='})
   edges.append(r)
   if 'pair_diff'in a['flags']:
    # Distinct UUID owners of the exact same nearest anchor in the observed pair.
    options=[]
    for u1,u2 in itertools.product(by[n][rep[x]],by[n][rep[y]]):
     for c,d in itertools.product(xy[u1],xy[u2]):options.append((math.dist(c,d),u1,u2,c,d))
    distance=min(g[0]for g in options if g[1:3]==(x,y))
    seq=[g for g in options if abs(g[0]-distance)<1e-6]
    alts=[dict(pair=[g[1],g[2]],end=[label[g[1]],label[g[2]]],mm=g[3:])for g in seq if g[1:3]!=(x,y)]
    cases={tag:dict(pair=m[row][2],row=m[row][0],kind=m[row][1])for tag,m in maps.items()}
    pairs.append(dict(board=i,row=row,net=n,EA05=[label[x],label[y]],islands=[rep[x],rep[y]],anchor_distance_mm=distance,equivalent_geometry=alts,observed=cases,order_only_observed=any(z['kind']=='order_only'for z in cases.values()),changed_UUID_observed=any(z['kind'] in ['island_anchor','alternate_tree']for z in cases.values()),central_other_UUID='UNKNOWN. Screen provides prior pair and flag only',assessment='Distinct owner at equal distance on identical islands is possible, not attribution to central. No net/partition delta in any execution. Request original central JSON.' if alts else 'Central other pair absent. Same partition. Cannot infer numeric tie.',route_authorized='NO'))
 assert len(pairs)==7 and len(edges)==len(set((e['board'],e['source_row'])for e in edges))==812
 assert sum(any(r[k]for k in ('driver_ERC','lib','space'))for r in edges)==370
 print([(p['row'],len(p['equivalent_geometry']),p['changed_UUID_observed'])for p in pairs]);print([q['counts']for q in delta if q['source'] in ('pre','tenpre')])
 record('pairs7.json',pairs);record('partitions.json',allcu);record('delta.json',delta)
 return edges,allcu
if __name__=='__main__':audit()
