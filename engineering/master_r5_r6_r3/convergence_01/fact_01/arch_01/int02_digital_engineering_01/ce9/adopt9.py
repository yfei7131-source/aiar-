from sheet9 import *
def validate(i,a,b):
 assert netdict(a)==netdict(b)
def signature(j,src):
 t=netdict(src)
 return Counter((q['type'],q['severity'],t[tuple(q['items'][0]['description'].split()[k]for k in (1,3))])for q in j['sheets'][0]['violations'])
def inhibit(i,checksum,ids,body):
 if checksum!=obj('ce8/facts.json')['boards'][i-1]['pcb']['sha256']:raise ValueError('STALE')
 if sha(body)!=checksum:raise ValueError('CU')
 if ids!={v(f,'uuid')for f in many(parse(body.decode()),'footprint')}:raise ValueError('UUID')
def chain(t):
 for (r,p),n in t.items():
  if r in ('U9','U10','U24','U25')and p=='5':
   suffix=n.split('_')[-1];cap='C_BP_'+suffix;fet={'RB':'Q1','RR':'Q2','LB':'Q5','LR':'Q6'}[suffix]
   if t.get((r,'4'))!=t.get((cap,'2')) or t.get((fet,'4'))!='BAT_'+suffix+'_N' or t.get((fet,'1'))!='GND':raise ValueError('NO_RETURN')
   if t.get((fet,'2'))!=t.get((r,'2')) or t.get((fet,'5'))!=t.get((r,'3')) or t.get((cap,'1'))!=n:raise ValueError('PIN')
def preflight():
 scope9();base=temp/'valid';neg=[];plan={}
 def test(i,code,func,*args):
  try:func(*args)
  except ValueError as ex:
   assert str(ex)==code;neg.append(dict(board=i,control=code,result='REJECT',memory='unpublished only'))
  else:raise AssertionError(code)
 for i in (1,2,3):
  path=board(i);raw=path.read_bytes();assert raw==old(rel(path))==(base/rel(path)).read_bytes()
  h=sha(raw);ids={v(q,'uuid')for q in many(load(path),'footprint')};inhibit(i,h,ids,raw)
  test(i,'STALE',inhibit,i,'f'*64,ids,raw);test(i,'UUID',inhibit,i,h,ids|{uid9('invalid')},raw)
  # Only feed a duplicate of existing bytes into the hash comparator. No write or routing interface.
  test(i,'CU',inhibit,i,h,ids,raw+blocks(raw.decode(),'segment')[0].encode())
  f=board(i,'kicad_sch');prev=load(f);after=load(base/rel(f))
  def pinmeta(g):
   sy={q[1]:pinsym(q)for q in one(g,'lib_symbols')}
   return {v(q,'uuid'):(props(q),{p:t for p,(_,t) in sy[v(q,'lib_id')].items()},sorted((t[1],v(t,'uuid'))for t in many(q,'pin')))for q in many(g,'symbol')}
  assert pinmeta(prev)==pinmeta(after)
  nn=netcheck(i,'trial')
  j=read(f'check/trial{i}erc.json');before=obj(f'ce8/check/after{i}erc.json')
  assert signature(j,load(B/f'check/trial{i}.net'))==signature(before,load(board(i,'net'))) and before['ignored_checks']==j['ignored_checks']
  if i<3:
   chain(nn);q='Q1'if i==1 else'Q5'
   t=nn.copy();t[q,'2'],t[q,'5']=t[q,'5'],t[q,'2'];test(i,'PIN',chain,t)
   t=nn.copy();del t[q,'4'];test(i,'NO_RETURN',chain,t)
 for p in [libfile]+[board(i,'kicad_sch')for i in (1,2,3)]:
  raw0=p.read_bytes();assert raw0==old(rel(p))
  plan[rel(p)]=dict(before=info(raw0),after=info((base/rel(p)).read_bytes()))
 put('controls.json',neg);put('adopt.json',dict(at=now(),files=plan,authority='DEC258. candidate only, identical pin numbers, properties and networks including NC.'))
 for n,q in plan.items():
  assert info((D/n).read_bytes())==q['before']
  out(n,(base/n).read_bytes())
def islands(i,j):
 a=obj('ce6/partitions.json')[str(i)]
 pieces={u['id']:(n,g)for n,m in a.items()for g,t in m.items()for u in t}
 cur=load(board(i));pads1={v(q,'uuid'):v(q,'net') for f in many(cur,'footprint')for q in many(f,'pad')};pads1.update({v(q,'uuid'):v(q,'net')for q in many(cur,'segment')})
 netid={p[1]:p[2]for p in many(cur,'net')}
 assert all(netid[pads1[uid]]==n for uid,(n,g)in pieces.items())
 def tree(z):
  u=defaultdict(dict);h={}
  for q in z:
   y=tuple(sorted(p['uuid']for p in q['items']));(n,l),(n1,m)=[pieces[t]for t in y];assert l!=m and n==n1 and y not in h
   h[y]=(n,*sorted([l,m]));d=u[n]
   def top(x):
    while x in d:x=d[x]
    return x
   lo=top(l);hi=top(m);assert lo!=hi;d[lo]=hi
  assert all(len(u[n])==len(x)-1 for n,x in a.items())
  return h
 be=tree(obj(f'ce8/check/after{i}drc.json')['unconnected_items']);af=tree(j['unconnected_items'])
 return dict(board=i,retained_Cu=True,all_endpoints_same_island_by_uuid=len(pieces),rows=len(af),different_pairs_each_way=len(set(be)-set(af)),removed=[(p,be[p])for p in sorted(set(be)-set(af))],added=[(p,af[p])for p in sorted(set(af)-set(be))],same_island_edges=set(be.values())==set(af.values()),all_graphs_acyclic_spanning=True)
def regression(resume=False):
 scope9();r=temp/'post' if resume else sibling('post');tests=[]
 for i in (1,2,3):
  assert board(i,'kicad_sch').read_bytes()==(r/rel(board(i,'kicad_sch'))).read_bytes()
  if not (B/f'check/new{i}drc.json').exists():runnative('new',i,r/rel(board(i,'kicad_sch')))
  netcheck(i,'new')
  d=read(f'check/new{i}drc.json');oldj=obj(f'ce8/check/after{i}drc.json')
  tests.append(islands(i,d));assert tests[-1]['same_island_edges'] and len(d['unconnected_items'])==len(oldj['unconnected_items'])
  for k in ('violations','schematic_parity'):
   def key(q):return q['type'],q['severity'],tuple(sorted(a['uuid']for a in q['items'])),q['description'] if k=='schematic_parity'else ''
   assert Counter(map(key,d[k]))==Counter(map(key,oldj[k])),(i,k)
  assert board(i).read_bytes()==old(rel(board(i)))
 put('islands.json',tests)
 for i in (1,2,3):out(rel(board(i,'net')),(B/f'check/new{i}.net').read_bytes())
if __name__=='__main__':preflight();regression()
