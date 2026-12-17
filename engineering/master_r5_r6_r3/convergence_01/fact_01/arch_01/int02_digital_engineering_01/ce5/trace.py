"""Enumerate actual copper components. A ratsnest edge is a routing debt, not a missing schematic signal."""
from basis import *
def run():
 u=obj('ce5/FACT.json');bill={q['uid']:q for q in rows('ce5/BOM.csv')};domains=rows('ce5/drivers.csv');pairs=[];counts=[];audit=[]
 for i in [1,2,3]:
  a=str(i);pr='PCB'+a+':';p=load(board(i));names={r[1]:r[2]for r in many(p,'net')}
  graph=obj('ce5/copper.json')[a]
  data={v(t,'uuid'):(names[v(t,'net')],'track.'+v(t,'uuid')[:8])for t in many(p,'segment')}
  for ref,z in mapf(p).items():
   for t in many(z,'pad'):
    if one(t,'net'):data[v(t,'uuid')]=(one(t,'net')[1],ref+'.'+t[1])
  assert len({(n,r)for n,r in data.values() if not r.startswith('track.')})==len(netdict(load(board(i,'net'))))
  ids={m:m for m in data}
  for group in graph['groups']:
   for m in group:
    if m in ids:ids[m]=group[0]
  by={}
  for m,(n,r)in data.items():by.setdefault(n,{}).setdefault(ids[m],[]).append(r)
  reports={}
  for s in ['pre','post']:
   d=obj('ce5/'+s+'drc'+a+'.json');e=obj('ce5/'+s+'erc'+a+'.json')
   reports[s]={'DRC':d['violations'],'ERC':[h for sheet in e['sheets']for h in sheet['violations']],'UNC':d['unconnected_items']}
  for name,V in reports['post'].items():
   def key(t):return(t['type'],tuple(sorted(y['uuid'] for y in t['items'])),t['description'])
   X,Y=(Counter(map(key,reports[s][name]))for s in ['pre','post'])
   audit.append(dict(board=i,kind=name,before=X.total(),after=Y.total(),added=(Y-X).total(),removed=(X-Y).total(),retained=(X&Y).total(),split=0,merged=0,before_pairs=[],after_pairs=[]))
   if X!=Y:
    assert name=='UNC'
    audit[-1].update(before_pairs=[list(k[1])for k in X-Y],after_pairs=[list(k[1])for k in Y-X])
   if name=='UNC':retained=X&Y
  libs=[h['items'][0]['description'].split()[1] for h in reports['post']['DRC'] if 'mismatch'in h['type']]
  mech={r for _,l,h in u['boards'][i-1]['gap_screen']for r in (l,h)}
  nets={h['net']:h['uid']+'.'+h['pin'] for h in domains if h['board']==a}
  uf={t:t for t in ids.values()}
  def root0(x):
   while uf[x]!=x:x=uf[x]
   return x
  for idx,t in enumerate(reports['post']['UNC'],1):
   m,o=[z['uuid']for z in t['items']];n,x=data[m];n2,y=data[o];assert n==n2 and root0(ids[m])!=root0(ids[o])
   uf[root0(ids[m])]=root0(ids[o])
   l,r=[sorted(by[n][ids[z]])for z in [m,o]]
   refs=sorted({z.split('.')[0] for z in l+r if not z.startswith('track.')})
   def flag(state):return ' '.join(z for z in refs if bill[pr+z]['state']==state)
   pairs.append(dict(board=i,row=idx,net=n,A=x,B=y,A_id=m,B_id=o,Cu_A=l,Cu_B=r,reason='unrouted between distinct copper islands',driver_ERC=nets.get(n,''),lib=' '.join(sorted(set(refs)&set(libs))),space=' '.join(sorted(set(refs)&mech)),identity=flag('IDENTITY_HOLD'),legacy=flag('LEGACY_KEEP'),review='interface' if any(r.startswith('J')for r in refs)else 'local',delta='same_pair' if retained[key(t)] else 'alternate ratline'))
  for n,groups in by.items():
   assert len({root0(x)for x in groups})==1,(i,n,groups)
   ends=[t for g in groups.values()for t in g if not t.startswith('track.')]
   counts.append(dict(board=i,net=n,islands=len(groups),debt=len(groups)-1,pads=len(ends),ERC=nets.get(n,''),ends=sorted(ends),topology='singleton review' if len(ends)<2 else 'multiple endpoints'))
 assert sum(q['debt']for q in counts)==len(pairs)==812
 tab('edges.csv',pairs);tab('nets.csv',counts);tab('comparison.csv',audit)
 d={k:sum(bool(t[k])for t in pairs)for k in ['driver_ERC','lib','space','identity','legacy']};print(d)
 # Input paths must match the actually exported node list, including both ends of every interconnect.
 f=u['physical']
 def route(s):
  path=[]
  for r in s.split():
   k,pin=r.rsplit('.',1);q=f[k]['nets'][pin];assert q;path.append([r,q])
  return path
 chains={}
 for j,side in enumerate('RL',1):
  for unit,b in zip('BR',range(2)):
   slot=side+unit;k=4*j-1+b;root=f'PCB{j}:'
   chains[slot]=route(' '.join(root+r for r in [f'R_S{1+2*(j-1)+b}.1',f'R_S{1+2*(j-1)+b}.2',f'Q{k}.2',f'Q{k}.3',f'Q_REV_{slot}.3',f'Q_REV_{slot}.2',f'U{6+15*(j-1)}.C3',f'U{6+15*(j-1)}.C2']))
   h=chains[slot];assert all(h[i][1]==h[i+1][1]for i in [1,3,5]) and h[7][1]=='VSYS'
 chains['Lsense']=route('PCB1:U4.3 PCB1:U4.2 PCB1:L1.1 PCB1:L1.2 PCB1:J_FPC_R1.11 PCB2:J_FPC_L1.11 PCB2:U27.5 PCB2:U27.1 PCB2:U28.3')
 chains['Rwet']=route('PCB3:J_USB.2 PCB3:J_USB.11 PCB3:J_USB.13 PCB3:J_USB.15 PCB3:U37.1 PCB3:U37.6 PCB3:J_POGO_R.1 PCB3:U37.3 PCB3:U36.1 PCB3:U36.5')
 # Divider, pull up, dry/open indistinguishable. Rwet to ground, neglect hysteresis and bias for this static ambiguity.
 scenarios=[]
 for j,side in [(2,'L'),(3,'R')]:
  for r in [f'R_WET_SNS_{side}',f'R_VTH_{side}1',f'R_VTH_{side}2']:assert f[f'PCB{j}:'+r]['value'].startswith('100k')
  for rw in [0,90000,100000,110000,1e12]:
   lo=rw/(rw+101000)-101/200;hi=rw/(rw+99000)-99/200
   scenarios.append(dict(side=side,ohms=rw,ideal_input_fraction_min=lo,max=hi,logic='allowed including open'if lo>0 else 'tie/uncertain' if hi>=0 else 'deny',supply_lost='UNKNOWN. comparator output invalid'))
 tab('wet.csv',scenarios)
 record('trace.json',dict(paths=chains,flags_nonexclusive=d,audit=audit,singletons=sum(x['pads']==1 for x in counts),domains=len(domains),board_nets=len(counts),total=sum(q['debt']for q in counts)))
 print(len(counts),[(x['board'],x['net'],x['debt'])for x in counts if x['net'] in ['3V3','VSYS','VBUS_5V','VSYS_SRC_R','VSYS_SRC_L']])
if __name__=='__main__':run()
