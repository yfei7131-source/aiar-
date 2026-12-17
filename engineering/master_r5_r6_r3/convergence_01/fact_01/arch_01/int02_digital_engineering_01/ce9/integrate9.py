from adopt9 import *
def ledger():
 ko=obj('ce8/facts.json');er=[];pt=[];nets=[];links=[];bom=rows('ce8/bom.csv');facts={};tables={};ow=rows('ce6/reconciliation.csv')
 assert len(ow)==812 and all(x['route_authorized']=='NO' for x in ow)
 sy={u[1]:pinsym(u)for u in many(load(libfile),'symbol')}
 for i in [1,2,3]:
  dr=read(f'check/new{i}drc.json');ec=read(f'check/new{i}erc.json')
  s=load(board(i,'kicad_sch'));lib={u[1]:pinsym(u)for u in many(many(s,'lib_symbols')[0],'symbol')}
  fp=mapf(load(board(i)));parts={props(q)['Reference']:q for q in many(s,'symbol')}
  raw=board(i).read_bytes();assert raw==old(rel(board(i)))
  pc=load(board(i));pr=parse(old(rel(board(i))).decode())
  g=graph(pc);assert g==graph(pr)
  signed={v(t,'uuid'):(r,t[1],v(t,'net'))for r,x in fp.items()for t in many(x,'pad')}
  nt=netdict(load(board(i,'net')));n=netcheck(i,'new');tables[i]=n
  assert nt==netdict(parse(old(rel(board(i,'net'))).decode()))
  if i<=2:chain(n)
  facts[i]=dict(pcb=info(raw),sch=info(board(i,'kicad_sch').read_bytes()),net=info(board(i,'net').read_bytes()),nodes=len(n),all=len(nt),pads=len(signed),segments=len(many(pc,'segment')),vias=len(many(pc,'via')),zones=len(many(pc,'zone')),symbols=len(parts),footprints=len(fp),violations=len(dr['violations']),unconnected=len(dr['unconnected_items']),parity=len(dr['schematic_parity']),erc=len(ec['sheets'][0]['violations']))
  pins={};mm={}
  for r,q in parts.items():
   key=f'PCB{i}:'+r;prior=ko['parts'][key];pins[r]=lib[v(q,'lib_id')]
   assert prior['symbol']==v(q,'uuid')and prior['fp']==v(fp[r],'uuid') and props(q)==prior['props']
   assert pins[r]==sy[v(q,'lib_id').split(':')[1]]
   for j,pt0 in pins[r].items():
    assert prior['pins'][j][1:]==[pt0[1],n.get((r,j),'NC')]
    mm[r,j]=v(next(t for t in many(q,'pin')if t[1]==j),'uuid')
   if r.startswith(('J_FPC','J_TAIL','J_POGO')):
    for p,(pn,kind) in pins[r].items():
     links.append(dict(board=i,port=r,pin=p,name=pn,uid=mm[r,p],net=n.get((r,p),'NC'),type=kind))
  old0={r['net']:r for r in rows('ce8/erc25.csv') if r['board']==str(i)}
  for q in ec['sheets'][0]['violations']:
   item=q['items'][0];z=item['description'].split();r,p=z[1],z[3];name=n[r,p]
   ob=old0[name];lst=[(a+'.'+b,pins[a][b][1])for (a,b),m in n.items()if m==name]
   assert item['uuid']==mm[r,p]and not any(k=='power_out'for a,k in lst)
   assert q['type']=='power_pin_not_driven'
   er.append(dict(board=i,net=name,P_endpoint=ob['after'],P_uuid=ob['uuid'],current=r+'.'+p,symbol=v(parts[r],'uuid'),pin_uuid=mm[r,p],actual=pins[r][p],on=ob['source'],ret=ob['return_path'],off=ob['off_or_reverse'],feedthrough=ob['action'],exit=ob['exit'],net_endpoints=lst,change=[x['wire']for x in rows('ce9/loops.csv')if x['board']==str(i)and x['net']==name],verdict='RETAIN. No unconditional independent source.'))
  hist={x['uuid']:x for x in rows('ce8/parity199.csv')if x['board']==str(i)and x['state']=='INHERITED'}
  for q in dr['schematic_parity']:
   uuid0=q['items'][0]['uuid'];x=hist.get(uuid0);field='';symval='';pcbval=''
   if q['type']=='footprint_symbol_field_mismatch':
    field=q['description'].split("'")[1]
    x,=[t for t in rows('ce8/parity199.csv') if t['uuid']==uuid0 and t['field']==field]
    r=x['ref'];symval=props(parts[r])[field];pcbval=props(fp[r]).get(field,'ABSENT');assert pcbval=='ABSENT'
    why='Historical metadata on SCH only. Keep intact. PCB property binding requires a board revision.'
   else:
    r,p,pid=signed[uuid0];symval=nt[r,p];pcbval=dict((a[1],a[2])for a in many(pc,'net')).get(pid,'NO_NET')
    assert x['post_pin']==p and symval==x['required_after']
    if x['class8']=='EXPLICIT_NC':
     assert pcbval=='NO_NET'and symval.startswith('unconnected-')
     why='Independent open vs no-net pad. Keep explicit NC and avoid fabricating copper nets.'
    else:
     assert r.startswith('MK')and symval!=pcbval
     why='Physical conflict. Isolated ECN only. No remap on fixed PCB.'
   pt.append(dict(board=i,index08=x['CR07index'],ref=r,uuid=uuid0,sch_uuid=v(parts[r],'uuid'),fp_uuid=v(fp[r],'uuid'),pin=x['post_pin'],field=field,SCH=symval,PCB=pcbval,cause=x['class8'],decision=why,report=q['description'],status='INHERITED'))
  for q in rows('ce7/net_hold.csv'):
   if int(q['board'])!=i:continue
   name=q['net'];sel=[t for t in ow if t['board']==str(i)and t['net']==name]
   assert len(sel)==int(q['rows'])
   cp=[t['wire']for t in rows('ce9/loops.csv')if t['net']==name and t['board']==str(i)]
   n0=[r+'.'+p for (r,p),m in n.items()if m==name]
   grade=q['grade']
   why=next((r['hold']for r in rows('ce7/six.csv')if r['net']==name and i==1),sel[0]['reason'] if sel else 'P inherited, no release')
   nets.append(dict(board=i,net=name,grade=grade,rows=len(sel),affected=cp,source='ce6/reconciliation.csv and ce7/net_hold.csv + J08 islands. Representatives may differ.',nodes=n0,change='REVIEW'if cp else'INHERIT',ERC=name in old0,stop=why,exit='Reconcile supply/return, interface & DFM, all opens and parity, independent ruling',nominate='NO',route_authorized='NO'))
  for x in bom:
   if not x['uid'].startswith('PCB'+str(i)+':'):continue
   r=x['uid'].split(':')[1]
   if r in fp:assert x['pcb_uuid']==v(fp[r],'uuid')and x['native_land']==fp[r][1]
   x.update(version='J09',parent=P,delta_units=0,sch_after=info(board(i,'kicad_sch').read_bytes())['blob'],pcb_after=blob(raw))
 for t in links:
  x=t['net'];p=t['port']
  t['same_name_remote']=[w['port']+'.'+w['pin']for w in links if w['board']!=t['board']and w['net']==x and x!='NC']
  t['qualification']='HOLD. Same name cannot establish harness pin sequence, loop impedance, flex fatigue or mating.'
 assert (len(er),len(pt),len(nets),len(bom))==(25,159,234,383)
 put('facts.json',dict(boards=facts,symbol_library=info(libfile.read_bytes()),mech=info((D/'mechanical/HALO.FCStd').read_bytes()),pair_changes=[r['different_pairs_each_way']for r in read('islands.json')],prior_pairs={'central_vs_EA05':7,'central_vs_tenpost':9,'J08_vs_J07':[23,8,0]},release=False))
 for file,data in [('erc25',er),('parity159',pt),('admission',nets),('interfaces',links),('bom',bom)]:tab(file+'.csv',data)
 print('joined',Counter(q['cause']for q in pt),len(er),len(links),Counter(x['grade']for x in nets),sum(bool(x['affected'])for x in nets))
if __name__=='__main__':ledger()
