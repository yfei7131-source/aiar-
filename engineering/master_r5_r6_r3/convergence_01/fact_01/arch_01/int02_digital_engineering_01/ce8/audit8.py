"""Reconstruct board, ERC, fields and retained unconnected spanning trees by UUID rather than translated labels."""
from base8 import *
def return_patch():
 scope8()
 env=dict(os.environ,GIT_INDEX_FILE=str(temp/'patch.index'))
 def exe(*a,input=None):return sp.check_output(['git',*a],cwd=root,env=env,input=input)
 exe('read-tree',P)
 exe('add','--',scope+'/ecad')
 t=exe('write-tree').decode().strip()
 delta=exe('diff','--binary','--full-index','--no-renames',t,P,'--',scope+'/ecad')
 assert delta.count(b'diff --git ')==10
 exe('apply','--cached','--check','--whitespace=nowarn','-',input=delta)
 exe('apply','--cached','--whitespace=nowarn','-',input=delta)
 orig=exe('write-tree').decode().strip()
 assert orig==exe('rev-parse',P+'^{tree}').decode().strip()
 emit('reverse.patch',delta)
 put('rollback.json',dict(before=t,after=orig,paths=10,rollback='Only for isolated C review, clean originals and no subsequent edits. git apply --check --binary then git apply --binary from root on a copy. Never rewind the branch.',trial='Private detached temporary index. Exact P tree after rollback.',patch=info(delta)))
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
 be=tree(obj(f'ce7/check/post{i}drc.json')['unconnected_items']);af=tree(j['unconnected_items'])
 return dict(board=i,retained_Cu=True,all_endpoints_same_island_by_uuid=len(pieces),rows=len(af),different_pairs_each_way=len(set(be)-set(af)),removed=[(p,be[p])for p in sorted(set(be)-set(af))],added=[(p,af[p])for p in sorted(set(af)-set(be))],same_island_edges=set(be.values())==set(af.values()),all_graphs_acyclic_spanning=True)
def audit():
 parts={};par=[];facts=[];er=[];dr=[];cc=[];ids=[];libfile=D/'ecad/symbols/HALO_IC01.kicad_sym'
 lib={t[1]:pinsym(t)for t in many(load(libfile),'symbol')}
 oldfacts=obj('ce7/facts.json')
 for i in [1,2,3]:
  b=board(i);sc=board(i,'kicad_sch');nt=board(i,'net')
  pd=mapf(load(b));bef=read('allowlist.json')['boards'][rel(b)]
  oq=parse(old(rel(b)).decode());prev=mapf(oq);sch=load(sc);n=net(load(nt));alls=netdict(load(nt));ns=netdict(parse(old(rel(nt)).decode()))
  assert ns==alls and nt.read_bytes()==(B/f'check/after{i}.net').read_bytes()
  assert len(pd)==len(prev)and {r:v(z,'uuid')for r,z in pd.items()}=={r:v(z,'uuid')for r,z in prev.items()}
  for r,z in pd.items():
   assert one(z,'at')==one(prev[r],'at') and v(z,'layer')==v(prev[r],'layer')
   if not r.startswith(('Q_SHED_','Q_OFF_')):assert z==prev[r]
  sim={q[1]:pinsym(q) for q in many(many(sch,'lib_symbols')[0],'symbol')}
  up={}
  for t in many(sch,'symbol'):
   r=props(t)['Reference'];z=sim[v(t,'lib_id')]
   assert lib[v(t,'lib_id').split(':')[1]]==z
   key=f'PCB{i}:'+r
   assert oldfacts['parts'][key]['uid']==v(t,'uuid')
   assert props(t)['Footprint']==pd[r][1],r
   parts[key]=dict(props=props(t),symbol=v(t,'uuid'),fp=v(pd[r],'uuid'),pins={k:[*h,n.get((r,k),'NC')]for k,h in z.items()})
   up.update({(r,k):j for k,j in z.items()})
  report=read(f'check/after{i}drc.json');before=obj(f'ce7/check/post{i}drc.json')
  def vkey(q):return q['type'],q['severity'],tuple(sorted(j['uuid']for j in q['items']))
  def pk(q):return vkey(q),q['description']
  left=Counter(map(pk,report['schematic_parity']))
  assert not left-Counter(map(pk,before['schematic_parity']))
  def locate(fm):
   u={v(t,'uuid'):(r,'',None)for r,t in fm.items()}
   for r,f in fm.items():
    for p in many(f,'pad'):u[v(p,'uuid')]=r,p[1],(one(p,'net')[1]if one(p,'net')else'NO_NET')
   return u
  om=locate(prev);pm=locate(pd)
  for no,q in enumerate(before['schematic_parity']):
   h=q['items'][0]['uuid'];r,oldpin,net0=om[h];r1,pin,net1=pm[h]
   assert r==r1 and net0==net1
   field=''if pin else q['description'].split("'")[1]
   cls='FIELD_RETAIN'if field else'EXPLICIT_NC'if net0=='NO_NET'else'MIC_HOLE_HOLD'if r.startswith('MK')else'NST_PIN_VIEW'
   st='INHERITED' if left[pk(q)]else'CANDIDATE_REMOVED'
   if left[pk(q)]:left[pk(q)]-=1
   if pin:assert (net1==alls[r,pin])==(st=='CANDIDATE_REMOVED')
   assert (cls=='NST_PIN_VIEW')==(st=='CANDIDATE_REMOVED')
   par.append(dict(board=i,CR07index=no+1,type=q['type'],ref=r,fp=v(pd[r],'uuid'),uuid=h,field=field,pre_pin=oldpin,post_pin=pin,board_before=net0,board_after=net1,required_before=ns.get((r,oldpin),''),required_after=alls.get((r,pin),''),class8=cls,state=st,reason=q['description'],release='NO'))
  assert not +left
  assert Counter(map(vkey,report['violations']))==Counter(map(vkey,before['violations']))
  for q in report['violations']:dr.append(dict(board=i,kind=q['type'],severity=q['severity'],objects=q['items'],before_after='INHERITED by type and UUID',description=q['description']))
  ids.append(islands(i,report))
  e=read(f'check/after{i}erc.json')
  assert e['ignored_checks']==obj(f'ce7/check/post{i}erc.json')['ignored_checks']
  old0={x['net']:x for x in rows('ce7/ERC25.csv') if x['board']==str(i)}
  for q in e['sheets'][0]['violations']:
   item=q['items'][0];tok=item['description'].split();rep=(tok[1],tok[3]);rail=n[rep];z=old0.pop(rail)
   assert q['type']=='power_pin_not_driven'and up[rep][1]=='power_in'
   ends={'.'.join(k):up[k]for k,l in n.items()if l==rail}
   assert not any(v0[1]=='power_out'for v0 in ends.values())
   er.append(dict(board=i,net=rail,before=z['post'],after='.'.join(rep),uuid=item['uuid'],inputs=ends,driven_here=0,source=z['source_path_HOLD'],return_path=z['return_HOLD'],off_or_reverse=z['off_reverse'],action='Trace actual source through connector and isolation, require off-state clamp proof'if z['category']=='interface / source'else 'Prove passive transfer and EN, low-side and reverse paths. No forced electrical type.',exit=z['exit'],state='INHERITED'))
  assert not old0
  for x in rows('ce7/caps.csv'):
   if x['board']!=str(i):continue
   net0=x['net'];r,k=x['target'].split('.');assert n[r,k]==net0
   direct=[r0 for r0 in pd if r0.startswith('C')and {n.get((r0,'1')),n.get((r0,'2'))}=={net0,'GND'}]
   assert not direct
   cc.append(dict(id=x['id'],board=i,net=net0,at=x['target'],fp=v(pd[r],'uuid'),pin_uuid=next(v(p,'uuid')for p in many(pd[r],'pad')if p[1]==k),direct=direct,requirement=x['spec'],shared_sep_mm=x['same_net_other_pad_mm'],trial='iso/Power08.kicad_sch',approval='HOLD'))
  facts.append(dict(board=i,original=bef,pcb=info(b.read_bytes()),sch=info(sc.read_bytes()),net=info(nt.read_bytes()),real_nodes=len(n),all=len(alls),unchanged_traces=len(many(oq,'segment')),pads=sum(len(many(z,'pad'))for z in pd.values()),parity=[len(before['schematic_parity']),len(report['schematic_parity'])],violations=len(report['violations']),opens=len(report['unconnected_items']),erc=len(e['sheets'][0]['violations'])))
 assert len(par)==199 and len(er)==25 and len(cc)==11 and len(dr)==53 and len(parts)==336
 tab('parity199.csv',par);tab('erc25.csv',er);tab('caps11.csv',cc);tab('drc53.csv',dr)
 put('islands.json',dict(CR07_to_now=ids,central_vs_EA05=7,central_vs_tenpost=9,earlier='separate historical comparisons only, central original UUID report still UNKNOWN',six='ce7/six.csv @P. Unchanged and no candidates for routing.',routes='ce7/net_hold.csv @P all 234 NO'))
 put('facts.json',dict(boards=facts,parts=parts,lib=info(libfile.read_bytes()),mechanical=info((D/'mechanical/HALO.FCStd').read_bytes()),cad_boundary='HALO.FCStd is P physical reference only. PCB revisions in facts, no placement change.'))
 print(Counter(x['class8']for x in par),[z['different_pairs_each_way']for z in ids])
if __name__=='__main__':audit();return_patch()

