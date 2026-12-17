"""Independent result ledger. No design changes. Run from engineering root in a disposable copy."""
from j import *
def erc(p):return [a for s in get(p)['sheets'] for a in s['violations']]
def ledger():
 gate=rows(J/'C_gate.csv'); by={(int(r['board']),r['net']):r for r in gate}
 assert len(by)==len(gate)==234 and all(q['trial_eligible']==q['route_authorized']=='NO' for q in gate)
 tags=[];oc=defaultdict(Counter);wires=0
 for i in range(1,4):
  b=get(f'ce11/raw/F{i}P.json');a=get(J/f'raw/K{i}P.json')
  for k in ('kicad_version','included_severities','ignored_checks','coordinate_units'):assert a[k]==b[k]
  assert a['kicad_version']=='10.0.8'
  pcb=next((I/'k12/ecad/kicad_project').glob('PCB%d*.kicad_pcb'%i))
  pr=I/'parent'/pcb.relative_to(I/'k12')
  assert copper(read(pcb))==copper(read(pr))
  wires+=len(copper(read(pcb)))
  for key in ['erc','violations','schematic_parity','unconnected_items']:
   old,new=(erc(f'ce11/raw/F{i}S.json'),erc(J/f'raw/K{i}S.json')) if key=='erc' else (b[key],a[key])
   def sig(q):return (q['type'],q['severity'],' '.join(sorted(t['uuid'] for t in q['items'])))
   def net(q):
    d=re.search(r'\[([^\]]+)\]',q['items'][0]['description']) if key!='erc' else None
    return d[1] if d else ''
   if key=='unconnected_items':
    for st,items in zip(('before','after'),(old,new)):
     for q in items:oc[(i,net(q))][st]+=1
   L,R=[[sig(q) for q in data] for data in [old,new]]
   seen=Counter()
   for s in sorted(set(L+R)):
    for n in range(max(L.count(s),R.count(s))):
     l,r=[next(iter([q for q in data if sig(q)==s][n:]),{}) for data in [old,new]]
     mode='kept' if l and r else 'lost' if l else 'new'
     tags.append(dict(board=i,test=key,issue=s[0],severity=s[1],uuid_set=s[2],ordinal=n+1,old_net=net(l) if l else '',new_net=net(r) if r else '',change=mode,before=l.get('description',''),after=r.get('description',''),credit='NO_LINK_CREDIT' if key=='unconnected_items' else 'scope only'))
 assert wires==98
 print('untracked net keys',set(oc)-set(by));assert set(oc)<=set(by)
 for k,q in by.items():
  z=oc[k];q.update(before=z['before'],after=z['after'],net_gain=z['before']-z['after'],physical_connections=0)
 for k in sorted(set(q['test'] for q in tags)):print(k,Counter(q['change'] for q in tags if q['test']==k))
 print([(k,v) for k,v in oc.items() if v['before']!=v['after']])
 assert sum(t['before'] for t in by.values())==812 and sum(t['after'] for t in by.values())==815
 tab(J/'C_items.csv',tags);tab(J/'C_nets.csv',by.values())
 data=rows('ce11/D_power.csv')
 assert {r['uuid'] for r in data}=={q['uuid_set'] for q in tags if q['test']=='erc' and q['change']=='kept'}
 d=[]
 for p in [P('ce11/raw/C11b.json'),J/'raw/M12.json',J/'raw/S3.json']:
  m=netlist(p.with_suffix('.net'));v0={}
  for q in erc(p):
   z,=q['items'];key=tuple(z['description'].split(' [')[0].split()[1::2])
   assert q['type']=='power_pin_not_driven';v0[key]=(m[key][0],z['uuid'])
  d.append(v0)
 assert set(d[0])==set(d[1])==set(d[2]) and len(d[0])==13
 tab(J/'B_erc.csv',[dict(endpoint='.'.join(k),rev2=d[0][k][0],Mobile12=d[1][k][0],S3RX12=d[2][k][0],rev2_uuid=d[0][k][1],M12_uuid=d[1][k][1],S3_uuid=d[2][k][1],gap='Source unproven. No ERC waiver.') for k in sorted(d[0])])
 old=rows('ce11/C_blocks.csv')
 updates={'X60':'No ID to attach inference. ADDR strap and SDA/SCL pulls, reset-low U90 request, dry interlock. Stuck-high/false firmware permit still possible.',
 'X65':'OE_N fail-disabled with OD. ESD, VBUS sequencing and isolation unproven.',
 'X68':'Mobile12 clock gate and muted OE added. nRF52840 timing FAIL. S3RX12 replaces discrete generation by U91, pins only. No executed target I2S.',
 'X69':'Add two 33R, 100K bleed, decoupling and conditional OE. Unpowered clamp and skew unknown.',
 'X70':'PLAY plus interpreted enable. Privacy sense, loss of bias and power sequence unproven.',
 'X71':'Camera OE pull to HS33 via OD. Sensor timing, direction and off injection unproven.'}
 for t in old:
  x=t['id'];n=int(x[1:])
  note=updates.get(x,'No new device evidence. Prior restriction retained.')
  if n in (1,2,4,5,7,8,10,11):note='F5/F6 parasitic and stress model only. No measured clamp guarantee.'
  for ver in ('mobile','s3'):
   dest=rows(I/ver/'BOM.csv')
   pins={q['ref']:q['mpn'] for q in dest if q['block_origin']==x or q['ref'] in t['refs'].split()}
   if x=='X68' and ver=='s3':pins['U91']='ESP32-S3FH4R2 (I2S replacement)'
   t[ver+'_scope']=' | '.join(k+'='+v for k,v in pins.items())
  t.update(j12=note,j12_status=t['review'],complete='NO')
 print('44 baseline',Counter(t['review'] for t in old));assert len(old)==44
 tab(J/'B_blocks.csv',old)
def native():
 import pcbnew
 result=[];drc=[]
 for i in range(1,6):
  m=get(J/f'native{i}.json')
  value=lambda tag:get(J/('log/cli_'+tag+'.json'))['response']['value']
  s=value('S5_release' if i==5 else f'S{i}_final')
  r={q['props']['Designator']:q for q in s['net']['components'].values()};assert set(r)==set(m)
  drc.extend(dict(scope=f'S{i}',rule=k[1],severity=k[0],count=n) for k,n in Counter((q['type'],q['rule']) for q in s['drc']).items())
  if i<4:
   b=value(f'P{i}_final');assert set(b['pads'])==set(m)
   load=pcbnew.LoadBoard(str(next((I/'k12/ecad/kicad_project').glob(f'PCB{i}*.kicad_pcb'))))
   drc.extend(dict(scope=f'P{i}',rule=k['name'],severity='DRC',count=sum(len(q['list']) for q in k['list'])) for k in b['drc'])
  nets=netlist(J/'raw'/([None,'K1S','K2S','K3S','M12','S3'][i]+'.net'))
  for name,z in m.items():
   q=r[name];f=z['kicad'];pts={}
   if i>=4 and 'HOLD' not in z['mpn']:assert q['props']['Manufacturer Part']==z['mpn'],name
   if i<4:
    fp=load.FindFootprintByReference(f);assert fp.m_Uuid.AsString()==z['uuid']
    pads={t.GetNumber():t for t in fp.Pads()}
    for pin,n,x,y,l in b['pads'][name]:
     t=pads[pin];a=t.GetPosition()
     dx=x*0.0254-a.x/1e6;dy=(7.8 if i==1 else 7.4)-y*.0254-a.y/1e6
     pts[pin]=(n,l,round(dx,7),round(dy,7),t.m_Uuid.AsString())
     assert n==z['pins'].get(pin,''),(name,pin,n,z['pins'].get(pin,''))
     assert l==(1 if z['layer']=='F.Cu' else 2)
    assert all(t.GetNumber() or not t.GetNetname() for t in fp.Pads())
    assert set(pads)-{''}==set(pts)
   for p in (pts or z['pins']):
    n=z['pins'].get(p,'');actual=q['pinInfoMap'].get(p,{}).get('net','')
    if n:assert n==actual==nets[(f,p)][0].lstrip('/'),(i,f,p,n,actual,nets.get((f,p)))
    net,layer,dx,dy,pid=pts.get(p,('',)*5)
    result.append(dict(study=i,kicad=f,eda=name,mpn_source=z['mpn'],mpn_read=q['props'].get('Manufacturer Part',''),pin=p,valid=bool(n),expected=n,read=actual,pad_net=net,pad_uuid=pid,layer=layer,dx_mm=dx,dy_mm=dy))
  items=[v for v in result if v['study']==i]
  print(i,len(items),sum(v['valid'] for v in items),max(max(abs(v['dx_mm']),abs(v['dy_mm'])) for v in items) if i<4 else '')
 tab(J/'N_points.csv',result);tab(J/'N_checks.csv',drc)
if __name__=='__main__':ledger();native()
