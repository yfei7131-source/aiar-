"""Whitelist freeze, generate validation copies only. Explicit publish option after native gates."""
from j import *
import pcbnew
def check(ok,why):
 if not ok:raise ValueError(why)
def reviewed(i):
 s=read(W/'base'/bd(i));a=parse(s);m=fptexts(s)
 nets={t[1]:t[2] for t in many(a,'net')}
 sch={ref(t):t for t in many(parse(read(bd(i,'kicad_sch'))),'symbol')}
 raw=get(J/f'raw/D{i}P.json')
 parity={q['items'][0]['uuid']:q for q in raw['schematic_parity']}
 xml=netlist(J/f'raw/D{i}S.net')
 assert blob(s.encode())==T['inputs'][bd(i).as_posix()] and blob(bd(i,'kicad_sch').read_bytes())==T['inputs'][bd(i,'kicad_sch').as_posix()]
 assert len(parity)==[0,88,56,15][i]
 cand=[];nextid=max(map(int,nets))+1
 for r in rows('ce10/t04_parity159.csv'):
  if int(r['board'])!=i:continue
  ref0,p,f=r['ref'],r['pin'],r['field'];x,y=parse(m[ref0]),sch[ref0]
  assert v(x,'uuid')==r['fp_uuid'] and v(y,'uuid')==r['sch_uuid'] and props(y)['Footprint']==x[1],(i,ref0)
  q=parity.pop(r['item_uuid'])
  o=dict(board=i,index=r['index08'],cause=r['cause'],ref=ref0,fp_uuid=v(x,'uuid'),sch_uuid=v(y,'uuid'),fp_sha256=sha(m[ref0]),board_blob=blob(s.encode()),item_uuid=r['item_uuid'],pin=p,pin_uuid='',before='',after='',netcode='',field='',field_uuid='',old_sha256='',geometric_change='NONE')
  if f:
   assert q['type']=='footprint_symbol_field_mismatch' and f in q['description'] and f not in props(x) and props(y)[f]==r['SCH_value']
   # KiCad lists only the first missing property per footprint. Include only missing audit fields on that same reviewed object.
   for key,val in props(y).items():
    if key in props(x) or key in ('Reference','Footprint','Value','Datasheet','Description'):continue
    assert re.fullmatch('EA03_(Binding|PCB_MPN|Role|UID)|EA04_basis|DG_(Disputed_MPN|ModelPort|Status|UID)|CE2_(Hold|Charge|Camera|Supply|OVP|Mate)',key)
    cand.append(dict(o,field=key,field_uuid=uid(str(i)+'/'+ref0+'/'+key),before='ABSENT',after=val,old_sha256=sha(m[ref0])))
  else:
   pads=[z for z in blocks(m[ref0],'pad') if parse(z)[1]==p]; assert len(pads)==1
   pd=parse(pads[0]);sn,ty,fn=xml[ref0,p];pn=nets.get(v(pd,'net'),'') or 'NO_NET'
   assert q['type']=='net_conflict' and v(pd,'uuid')==r['item_uuid'] and pn==r['PCB_value'] and sn==r['SCH_value'],(i,r,sn,pn)
   if r['cause']=='MIC_HOLE_HOLD': continue
   assert 'no_connect' in ty and sn.startswith('unconnected-(') and sn not in nets.values() and pn=='NO_NET' and not many(pd,'net')
   assert sum(u[0]==sn for u in xml.values())==1
   pin,=[t for t in many(y,'pin') if t[1]==p]
   cand.append(dict(o,pin_uuid=v(pin,'uuid'),before=pn,after=sn,netcode=str(nextid),old_sha256=sha(pads[0])));nextid+=1
 assert not parity
 return cand
def patch(i,s,wl):
 m=fptexts(s);toadd=[];fields=defaultdict(list)
 for r in wl:
  ft=m[r['ref']];x=parse(ft)
  check(v(x,'uuid')==r['fp_uuid'] and sha(ft)==r['fp_sha256'],'uuid/hash')
  for k in ['board_blob','item_uuid','old_sha256']:check(bool(r[k]),k)
  if r['field']:
   check(r['field'] not in props(x) and sha(ft)==r['old_sha256'],'field')
   fields[r['ref']].append('\n\t\t(property "%s" %s (at 0 0 0) (layer "%s.Fab") (hide yes) (uuid "%s") (effects (font (size 0.4 0.4) (thickness 0.08))))'%(r['field'],json.dumps(r['after'],ensure_ascii=False),v(x,'layer')[0],r['field_uuid']))
  else:
   pd,=[q for q in blocks(ft,'pad') if v(parse(q),'uuid')==r['item_uuid']]
   check(parse(pd)[1]==r['pin'] and sha(pd)==r['old_sha256'] and not many(parse(pd),'net'),'pad')
   entry='(net %s "%s")'%(r['netcode'],r['after'])
   toadd.append(entry);check(s.count(pd)==1,'identity')
   s=s.replace(pd,pd.replace('(uuid ',entry+'\n\t\t\t(uuid ',1),1)
 for ref0,lines in fields.items():
  key='(uuid "'+v(parse(m[ref0]),'uuid')+'")';check(s.count(key)==1,'footprint')
  s=s.replace(key,key+''.join(lines),1)
 anchor=list(blocks(s,'net'))[-1];return s.replace(anchor,anchor+'\n\t'+'\n\t'.join(toadd),1)
def validate(i,s,wl,proposed):
 check(copper(s)==copper(proposed),'copper')
 check(wl==reviewed(i),'UUID, old hash, pin or net mismatch')
 check(patch(i,s,wl)==proposed,'unlisted bytes')
def drivers(i):
 erc=get(J/f'raw/D{i}S.json')['sheets'][0]['violations']
 n=netlist(J/f'raw/D{i}S.net')
 for r in rows('ce10/t04_erc25.csv'):
  if int(r['board'])!=i:continue
  assert any(v['items'][0]['uuid']==r['pin_uuid'] and v['type']=='power_pin_not_driven' for v in erc)
  assert n[tuple(r['endpoint'].split('.'))][:2]==(r['net'],'power_in')
  ports=[a+'.'+b+'('+fn+'/'+ty+')' for (a,b),(w,ty,fn) in n.items() if w==r['net']]
  assert not any('/power_out)' in a for a in ports)
  yield dict(board=i,net=r['net'],uuid=r['pin_uuid'],endpoint=r['endpoint'],source_P=r['source_chain'],return_P=r['return_chain'],all_live_endpoints=' '.join(ports),local_power_out=0,status='FAIL_NO_PROVEN_SOURCE; cross-board continuity remains conditional',ECN='D04 verify isolated harness, converter and return before any source declaration')
def audit(i,wl,g):
 a,b=map(parse,[read(W/'base'/bd(i)),read(g)]);other=lambda e:[x for x in e[1:] if x[0] not in ['footprint','net']]
 assert other(a)==other(b)
 fa,fb=[{ref(x):x for x in many(y,'footprint')} for y in [a,b]];assert fa.keys()==fb.keys()
 for r in wl:
  t=fb[r['ref']]
  if r['field']:
   q,=[p for p in many(t,'property') if p[1]==r['field']];assert q[2]==r['after'] and v(q,'uuid')==r['field_uuid'];t.remove(q)
  else:
   p,=[p for p in many(t,'pad') if v(p,'uuid')==r['item_uuid']];q=one(p,'net');assert q[1:]==[r['netcode'],r['after']];p.remove(q);b.remove(q)
 assert a==b
 def native(p):
  b=pcbnew.LoadBoard(str(p));pads={(f.GetReference(),p.m_Uuid.AsString()):(p.GetNumber(),p.GetPosition().x,p.GetPosition().y,p.GetSize().x,p.GetSize().y,p.GetNetname()) for f in b.GetFootprints() for p in f.Pads()}
  return pads,len(b.GetTracks()),len(b.Zones())
 n,t,z=native(W/'base'/bd(i));k,u,y=native(g);assert (t,z)==(u,y)
 for r in wl:
  if r['pin']:
   key=r['ref'],r['item_uuid'];assert n[key][-1]=='' and k[key][-1]==r['after'];k[key]=(*k[key][:-1],'')
 assert n==k
 return dict(board=i,pads=len(n),tracks_vias=t,zones=z,copper_sha256=sha(json.dumps(copper(read(g)))),unchanged_after_removing_exact_additions=True,pcbs_sha256=sha(g.read_bytes()))
def build():
 full=sum([reviewed(i) for i in (1,2,3)],[]);print('objects',Counter(r['cause'] for r in full))
 assert sum(bool(r['pin']) for r in full)==74 and len({r['fp_uuid'] for r in full if r['field']})==75
 tab(J/'D_allow.csv',full)
 tab(J/'D_power.csv',itertools.chain.from_iterable(drivers(i) for i in (1,2,3)))
 gates=[];negative=[]
 for i in [1,2,3]:
  wl=[r for r in rows(J/'D_allow.csv') if int(r['board'])==i]
  assert wl==[dict(r,board=str(i)) for r in full if r['board']==i]
  for r in wl:r['board']=i
  s=read(W/'base'/bd(i));new=patch(i,s,wl);validate(i,s,wl,new)
  for k in ['fp_uuid','old_sha256','pin','after','copper_digest']:
   try:
    if k=='copper_digest':check([('segment','INVALID')] + copper(s)[1:]==copper(new),'copper')
    else:
     bad=[r.copy() for r in wl];next(r for r in bad if r['pin'])[k]='INVALID';validate(i,s,bad,new)
   except ValueError as e:negative.append(dict(board=i,mutation=k,rejected=str(e)));continue
   raise AssertionError(k)
  g=W/'test'/bd(i)
  for p in (W/'base'/'ecad').rglob('*'):
   if p.is_file() and not p.name.endswith('.kicad_prl') and not (W/'test'/p.relative_to(W/'base')).exists():cp(p,W/'test'/p.relative_to(W/'base'))
  put(g,new);gates.append(audit(i,wl,g))
 dump(J/'D_controls.json',negative);dump(J/'D_invariance.json',gates);print(gates)
def verify():
 for i in (1,2,3):
  p=W/'test'/bd(i);s=ktest(f'F{i}S',p.with_suffix('.kicad_sch'));b=ktest(f'F{i}P',p,True)
  print(i,len(s),[len(b[k]) for k in ('violations','unconnected_items','schematic_parity')])
def publish():
 assert git('rev-parse','HEAD').decode().strip()==parent and git('ls-remote','origin','refs/heads/'+T['branch']).decode().split()[0]==parent
 for i in [1,2,3]:
  g=W/'test'/bd(i);assert bd(i).read_bytes()==src(bd(i))==(W/'base'/bd(i)).read_bytes()
  validate(i,read(bd(i)),reviewed(i),read(g))
  assert audit(i,reviewed(i),g)==get(J/'D_invariance.json')[i-1]
  assert get(J/'F_delta.json')[i-1]['publish_ok']
 for i in [1,2,3]:
  p=bd(i);check(p.read_bytes()==src(p),'drift');p.write_bytes((W/'test'/p).read_bytes())
if __name__=='__main__':dict(build=build,verify=verify,publish=publish)[sys.argv[1]]()
