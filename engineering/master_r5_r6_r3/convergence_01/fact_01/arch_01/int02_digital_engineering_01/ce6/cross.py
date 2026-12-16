"""CR06 independent readback. Does not import any evidence generator. Run inside the fixed candidate with P accessible."""
from basis import *
from ast import literal_eval
from collections import defaultdict
import numpy as np
from guards import strict
def pinned(path):
 return git('show',P+':'+scope+'/'+path)
def central_inputs():
 for f in fixed[-2:]:
  n=tmp/Path(f['path']).name
  if not n.exists():
   tmp.mkdir(exist_ok=True)
   b=sp.check_output(['gh','api','-H','Accept: application/vnd.github.raw+json','repos/'+repo+'/git/blobs/'+f['sha']])
   assert blob(b)==f['sha']
   with n.open('xb')as stream:stream.write(b)
  assert blob(n.read_bytes())==f['sha']
def pair(a,b):return frozenset([a,b])
def refuse(fn,*args):
 try:fn(*args)
 except (AssertionError,ValueError,KeyError):return True
 raise ValueError('negative control escaped')
def accept(r):
 assert r['grade']=='A' and r['nominate']=='YES' and all(r[k]=='SIGNED'for k in ('source','ground','part','clearance','DFM','interface','fault','verification'))
def indexed(edges):
 q={(r['board'],int(r['source_row'])):r['net']for r in edges}
 assert len(q)==len(edges)==812 and set(q)=={(b,j)for b,n in zip('123',(441,311,60))for j in range(1,n+1)}
 return q
def group(a,b):assert a['board']==b['board']and a['net']==b['net']
def boards():
 central_inputs()
 ledger=rows('ce6/admission.csv');L={(x['board'],x['net']):x for x in ledger};assert len(ledger)==len(L)==234
 e=rows('ce6/reconciliation.csv');scr=rows('ce6/_run/ROUTING_SCREEN.csv');assert indexed(scr)==indexed(e)
 assert not rows('ce6/nominees.csv') and all(r['route_authorized']=='NO' and r['nominate']=='NO'and r['grade']in 'BC'for r in ledger)
 assert all(r['route_authorized']=='NO'and r['class']==L[r['board'],r['net']]['grade']for r in e)
 assert all(h['route_authorized']=='NO' for h in rows('ce6/blocked.csv')) and len(rows('ce6/blocked.csv'))==234
 assert sum(any(r[k]for k in ['driver_ERC','space','lib'])for r in e)==370
 assert [sum(bool(r[h])for r in e)for h in ['driver_ERC','space','lib']]==[335,56,11]
 assert [sum(bool(r['driver_ERC'])for r in e if r['board']==i)for i in '123']==[180,122,33]
 triggers={'cross_board':refuse(group,L['1','GND'],L['3','GND']),'omission':refuse(indexed,e[1:]),'duplicate':refuse(indexed,e[1:]+[e[1]]),'unknown':refuse(accept,dict(grade='A',nominate='YES',source='UNKNOWN')),'order_accepted':pair('A','B')==pair('B','A')}
 assert all(triggers.values())
 facts=obj('ce6/FACT.json')['physical'];cf=obj('ce6/partitions.json');erc=rows('ce6/ERC25.csv')
 assert {(h['board'],h['net'],h['uid'],h['pin'])for h in erc}=={(h['board'],h['net'],h['uid'],h['pin'])for h in rows('ce6/_run/ERC_REVIEW.csv')}
 assert len(erc)==25
 lib={h[1]:pinsym(h)for h in many(load(D/'ecad/symbols/HALO_IC01.kicad_sym'),'symbol')}
 result=[];changed=[]
 for i in '123':
  b=int(i);files=[board(b,x)for x in ('kicad_pcb','kicad_pro')]
  for p in files:assert pinned(rel(p))==p.read_bytes()
  s=board(b,'kicad_sch');a=load(s);old=parse(pinned(rel(s)).decode())
  for attr in ('wire','bus','no_connect','label','global_label','junction','text','sheet'):
   assert many(old,attr)==many(a,attr)
  sy={props(t)['Reference']:t for t in many(a,'symbol')}
  assert {props(t)['Reference']:v(t,'uuid')for t in many(old,'symbol')}=={k:v(t,'uuid')for k,t in sy.items()}
  for t in many(['lib']+one(a,'lib_symbols'),'symbol'):
   assert pinsym(t)==lib[t[1].split(':')[1]]
  p=load(files[0]);n=board(b,'net');m=netdict(load(n))
  assert m==netdict(parse(pinned(rel(n)).decode()))=={k:g for k,g in pads(p).items()if g}
  for r,t in sy.items():
   k='PCB'+i+':'+r;j=facts[k];assert props(t)['Value']==j['value']and (props(t).get('MPN')or 'UNKNOWN')==j['sch_MPN']
   assert {a0:list(h)for a0,h in lib[v(t,'lib_id').split(':')[1]].items()}==j['pins']
   changed.extend((k,a0)for a0,h in j['pins'].items()if h!=before[k]['pins'][a0])
  names={q[1]:q[2] for q in many(p,'net')}
  ids={v(z,'uuid'):names[v(z,'net')]for z in many(p,'segment')}
  for r,z in mapf(p).items():
   for t in many(z,'pad'):
    if one(t,'net'):ids[v(t,'uuid')]=m[r,t[1]]
  islands={};by=defaultdict(set)
  for n0,sets in cf[i].items():
   for k,labels in sets.items():
    by[n0].add(k)
    for t in labels:
     u=t['id'];assert u not in islands and ids[u]==n0;islands[u]=k
  assert len(islands)==len(ids) and set(by)=={n0 for h,n0 in L if i==h}
  g=obj('ce6/copper.json')[i]
  assert {frozenset(k for k in group if k in ids) for group in g['groups']if sum(k in ids for k in group)>1}=={frozenset(x['id']for x in l)for sts in cf[i].values()for l in sts.values()if len(l)>1}
  edges=[r for r in e if r['board']==i]
  for stage in ['EA05','pre','post','tenpre','tenpost']:
   path=('ce5/post'if stage=='EA05'else 'ce6/'+stage)
   dr=obj(path+'drc'+i+'.json');er=obj(path+'erc'+i+'.json')
   q=dr['unconnected_items'];assert len(q)==len(edges)
   assert len(dr['violations'])==([32,18,3] if stage.startswith('ten')else [40,22,5])[b-1]
   G=defaultdict(set);seen=set()
   for x in edges:
    row=int(x['source_row'if stage=='EA05'else stage+'_row'])
    assert row not in seen;seen.add(row)
    u,v0=[h['uuid']for h in q[row-1]['items']]
    assert ids[u]==ids[v0]==x['net']and islands[u]!=islands[v0]
    k0='='if stage=='EA05'else x[stage+'_uuid']
    assert pair(u,v0)==(pair(x['UUID1'],x['UUID2'])if k0=='='else frozenset(k0.split(',')))
    G[islands[u]].add(islands[v0]);G[islands[v0]].add(islands[u])
   for nets,cc in by.items():
    take=[next(iter(cc))];reach=set()
    while take:
     el=take.pop();reach.add(el);take.extend(G[el]-reach)
    assert reach==cc and len(cc)-1==int(L[i,nets]['rows'])
   vv=[x for h in er['sheets']for x in h['violations']]
   assert len(vv)==[11,11,3][b-1] and all(t['type']=='power_pin_not_driven'for t in vv)
   assert {m[tuple(h['items'][0]['description'].split()[j]for j in (1,3))]for h in vv}=={x['net']for x in erc if x['board']==i}
  result.append(dict(board=i,symbols=len(sy),footprints=len(mapf(p)),pad_instances=sum(len(many(f,'pad'))for f in mapf(p).values()),tracks=len(many(p,'segment')),vias=len(many(p,'via')),zones=len(many(p,'zone')),nodes=len(m),nets=len(by),islands=sum(len(s0)for s0 in by.values()),trees=5,edges=len(edges),native=info(files[0].read_bytes())))
 assert sum(v0['tracks']for v0 in result)==98
 for h in obj('ce6/pairs7.json'):
  assert h['equivalent_geometry']
  for x in h['equivalent_geometry']:
   assert abs(math.dist(*x['mm'])-h['anchor_distance_mm'])<1e-6
 return dict(boards=result,negative=triggers,pins_changed=len(changed),devices_changed=len(set(a for a,b in changed)),by_net=Counter(x['grade']for x in ledger),by_line=Counter(r['class']for r in e))
before=obj('ce5/FACT.json')['physical']
def native_raw(path,proof):
 z=lzma.decompress(path.read_bytes());h,d=z.split(b'Binary:\n',1)
 count=int(re.search(rb'No. Points:\s+(\d+)',h)[1]);fields=[r.split()[1].decode()for r in h.split(b'Variables:\n')[-1].splitlines()if r.strip()]
 assert len(d)==8*count*len(fields)
 data=np.frombuffer(d,dtype=np.uint8).reshape(-1,count).T.copy()
 if proof:assert info(h+b'Binary:\n'+data.tobytes())==proof
 values=data.view('<f8')
 assert np.isfinite(values).all()and fields[0]=='time' and min(np.diff(values[:,0]))>0
 return dict(zip(fields,values.T))
def endpoint(a,stop):assert abs(a['time'][-1]-stop)<1e-10
def waves():
 rec={};bad=[];ne=0;energy=obj('ce6/energy.json')
 for k in obj('ce6/lab/index.json'):
  q=obj('ce6/lab/'+k+'.json');z=native_raw(B/q['raw'],q['uncompressed']);t=z['time']
  s=(B/q['deck']).read_text();assert sha(s.encode())==q['deck_sha256'] and obj('ce6/log/'+k+'.json')['rc']==0
  end=float(re.search(r'(?m)^\.tran \S+ ([.\deE+-]+)u',s)[1])*1e-6;endpoint(z,end)
  cc='chem_RB' in s
  for j,u in enumerate(slots,1):
   assert ('V'+u+' '+('chem_'+u+' N_'+u if cc else 'oc'+u+' 0')+' ')in s
   assert ('Rcell'+u+' '+('chem_'+u+' P_'+u if cc else 'oc'+u+' B_'+u)+' ')in s
  w=np.array([z['i(v'+u.lower()+')']for u in slots])*(1000 if cc else -1000)
  peaks=abs(w).max(axis=1);pk=float(peaks.max())
  assert np.allclose([[x['min_mA'],x['max_mA'],x['abs_peak_mA']]for x in q['branches']],np.stack([w.min(axis=1),w.max(axis=1),peaks],1),rtol=0,atol=1e-8)
  assert abs(pk-energy['rows']['C/'+k]['worst_mA'])<1e-8
  ev=q['events'];assert end-ev[-1]['edge'][1]*1e-6>.001
  for j,event in enumerate(ev):
   low=t.searchsorted(event['edge'][0]*1e-6);hi=t.searchsorted(ev[j+1]['edge'][0]*1e-6) if j+1<len(ev)else len(t)
   assert np.max(abs(abs(w[:,low:hi]).max(axis=1)-event['peak_mA']))<1e-7;ne+=4
  if pk>=10:bad.append(k)
  if k.startswith('running'):
   assert z['v(raw)'][t>.651].min()>=2.5375 and z['v(raw)'][t<.559].max()>2.60
   assert len(np.where(np.diff((z['v(req)'][t>.651]>.5).astype(int))==1)[0])==14
   assert abs(np.interp(1.26,t,z['v(raw)'])-np.interp(1.31,t,z['v(raw)']))<1e-6
  if k=='all20':
   ix=abs(w[1]).argmax();ohm=1e3*(z['v(b_rr)'][ix]-z['v(land_rr)'][ix])/(494.01+.000499)
   assert abs(ohm-q['R202_mA'])<1e-5 and abs(w[1,ix]-(4.35-z['v(b_rr)'][ix])*1e3/.55)<1e-7
  if k=='short25':assert 0<3.8/.82-pk*1e-3<.03
  rec[k]=dict(n=len(t),end=end,pk=pk)
 for k,row in obj('ce6/clamp.json').items():
  q=row['proof'];z=native_raw(B/q['raw'],q['uncompressed']);endpoint(z,.08)
  for j,h in enumerate(row['points']):
   if h['uncoupled_control']or not h['det10k']:continue
   V=(3.3-h['drop'])*(1./100010+1./10010);bus=V/(1./h['QOD']+1./100010+1./10010)
   assert abs(bus-z['v(v5_'+str(j)+')'][-1])<1e-6 and z['v(pad'+str(j)+')'][-1]<1.65
  rec[k]=dict(n=len(z['time']),end=.08,pk=None)
 assert len(rec)==len(list((B/'lab').glob('*.raw.bp.xz')))==32
 assert obj('ce6/log/settle20000.json')['rc']!=0 and 'settle20000' not in rec
 truncated=native_raw(D/'ce3/native/balanced.partial.raw.bp.xz',None);assert refuse(endpoint,truncated,.001601)
 v0=obj('ce5/V.json');h=obj('ce4/V.json')
 assert len(h['EA03'])==10 and len(h['absolute_over_or_equal'])==10 and h['complete_raw']==63 and v0['complete_raw']==62 and len(v0['failed_sampling'])==6 and v0['excluded']==['skipclose2500']
 return dict(complete_raw=len(rec),records=rec,failed_sampling=bad,windows=ne,negative_truncated_end=float(truncated['time'][-1]),excluded=['settle20000'],history='EA03 10 failures, EA04 10/63, EA05 6/62. Preserve skipclose2500, EA03 truncated and listening veto.')
def inspect():
 b=boards();w=waves()
 bill=rows('ce6/BOM.csv');assert len(bill)==len({r['uid']for r in bill})==383
 assert all(r['version']==version and r['quote_validated']=='NO'for r in bill)
 assert [sum(x[y]=='UNKNOWN' for x in bill if (x['native_present']=='1' if y=='pcb_MPN'else bool(x['sch_uuid']) if y=='sch_MPN'else True))for y in ('pcb_MPN','sch_MPN','OD_ledger_MPN')]==[157,294,217]
 for r in rows('ce6/caps.csv'):
  i=int(r['board']);m=netdict(load(board(i,'net')))
  assert m[r['function'],r['pad']]==r['net']
  bare={a for (a,p),n in m.items()if a.startswith('C')and n==r['net']}
  assert not bare&{a for (a,p),n in m.items()if n=='GND'}
 assert len(netdict(load(B/'Bypass.net')))==44
 assert all(not h['violations']for h in obj('ce6/bypasserc.json')['sheets'])
 oc=json.loads(obj('ce6/log/occ.json')['stdout'].strip().splitlines()[-1]);fit=obj('ce6/fit.json')
 assert info((B/'Check.FCStd').read_bytes())==fit['cad']and info((B/'Check.step').read_bytes())==fit['step']
 assert abs(oc['witness']-min(d['fixed_board'][0]for d in fit['poses']))<1e-6
 assert len(rows('ce6/sequence.csv'))==84 and all(x['signed']=='BLOCKED'for x in rows('ce6/sequence.csv'))
 assert len({h['unmet'] for h in rows('ce6/privacy63.csv')})==2**6-1
 assert info((B/'EA05_ARCHIVE_RECEIPT.json').read_bytes())['sha256']=='d21a1745ee1a85247ec76af6f7aecf7522016550fb02e6d7e46926596ddc7351'
 return dict(version=version,**b,**w,OCC=oc,rollup=Counter(r['state'] for r in bill),formal_defects_closed=0,numpy=np.__version__,status='FAIL / REWORK_SCOPED',route_authorized='NO')
if __name__=='__main__':
 if sys.argv[1:]==['inputs']:central_inputs();sys.exit()
 m=inspect()
 if sys.argv[1:]==['--record']:record('V.json',m)
 else:assert m==obj('ce6/V.json')
 print({k:v for k,v in m.items()if k not in ['records','boards']})
