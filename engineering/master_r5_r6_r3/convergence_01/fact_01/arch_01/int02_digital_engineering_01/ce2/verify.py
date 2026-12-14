from fitcheck import *
from joint import pads,graph,netdict,edges,pinsym
def land(e):
 return sorted((v(p,'uuid'),r,p[1],world(f,pos(p,'at')),pos(p,'size'),(pos(p,'at')+[0])[2]%360,v(p,'net'),one(p,'layers'),p[3],float(v(p,'roundrect_rratio',0))) for r,f in mapf(e).items()for p in many(f,'pad'))
def seg(e):
 return {v(x,'uuid'):[pos(x,'start'),pos(x,'end'),v(x,'layer'),v(x,'net'),float(v(x,'width'))]for x in many(e,'segment')}
def keynames(e):
 return {(t[0],t[1]):k for k,L in e.items() for t in L}
def reason(i,n):
 if n.startswith('BAT_'):return 'Cell negative. '+('External pogo and BAT_N return' if n[5]=='R' else 'Base pack terminal')+'. Switched return through separate discharge/charge FETs. No ground short or artificial drive.'
 if n.startswith('BQ_BAT_'):return 'Sense through R_BP_'+n[-2:]+' (330 ohm), C_BP 100n to battery negative. Driver upstream is external pack / charger OUT. Not an independent supply output.'
 return dict(VBUS_5V='J_USB PCB3.2/11/13/15 to J_TAIL_3.1, J_TAIL_1.1, J_FPC_R1.2, J_FPC_L1.2. External negotiated source absent. V5_POGO is separate switched node.',VSYS='Q_REV per cell to VSYS_SRC, U6/U21 C3 to C2 gauge shunt, cable VSYS to tail. Switching and cold start unverified. U35 VDD depends on this rail.',GND='USB return, pack low side switches and cross-board ground conductors. COUT/DOUT do not drive GND. External return sequence unsigned.',**{'3V3':'U4.2 switching node then L1.1 to L1.2. Passive L1 does not transport KiCad output type. No guaranteed 3.3V in 100% buck dropout.'})[n]
def assess():
 check();data=obj('NATIVE.json');data['version']=version;N=data['parts'];stats={};errors=[];A=obj('ce2/local.json')
 kdata=obj('ce2/ki/pcbnew.json');lib={x[1]:x for x in many(load(D/'ecad/symbols/HALO_IC01.kicad_sym'),'symbol')}
 conn=obj('ce2/ICD.json');moved=[]
 for i in [1,2,3]:
  pre=f'PCB{i}';E=load(board(i));old=parse(source(board(i)));rt=load(D/f'delivery/ce2/round{i}.kicad_pcb')
  sch=load(board(i,'kicad_sch'));net=load(board(i,'net'));before=netdict(parse(source(board(i,'net'))));after=netdict(net);pd=pads(E)
  assert graph(E)==graph(old)==graph(rt) and before==after=={k:z for k,z in pd.items() if z}
  assert edges(E)==edges(old)==edges(rt) and land(E)==land(rt) and seg(E)==seg(rt)
  for key in ('net','layers','general','via','zone','setup'):assert many(old,key)==many(E,key)
  for ext in ['kicad_pro','kicad_dru']:assert board(i,ext).read_bytes()==source(board(i,ext)).encode()
  rows=seg(old);ch=seg(E);assert rows.keys()==ch.keys()
  for q,r in rows.items():
   assert ch[q]==(r[:4]+[.18] if q in A['width'] else r)
  f=mapf(E);oldf=mapf(old);k=kdata[str(i)]
  assert k['sha256']==sha(board(i).read_bytes()) and k['pre_groups']==k['groups'] and k['geometry_match_pre']
  for tag in ['kicad_pcb','kicad_sch','net']:
   assert board(i,tag).stat().st_size>1000
  sym={props(x)['Reference']:x for x in many(sch,'symbol')}
  cached={x[1].split(':')[-1]:x for x in many(many(sch,'lib_symbols')[0],'symbol')}
  assert set(sym)==set(f)-{t for t in f if t.startswith('H_MK')}
  assert all(o[2:]==lib[key][2:] for key,o in cached.items())
  for r,o in f.items():
   u=pre+':'+r;entry=N[u];v0=k['parts'][r]
   assert v0['value']==props(o)['Value']==entry['part'] and v0['lib']==o[1]==entry['land']
   assert props(o)==props(oldf[r])
   native=Counter((a,b,round(x,5),round(y,5),w,h,t%360) for a,b,x,y,w,h,t,_ in v0['pads'])
   direct=Counter((p[1],pd.get((r,p[1]),''),*(round(q,5) for q in world(o,pos(p,'at'))),*pos(p,'size'),(pos(p,'at')+[0])[2]%360)for p in many(o,'pad'))
   assert native==direct,u
   if r in sym:
    assert props(sym[r])['Value']==entry['part'] and props(sym[r])['Footprint']==o[1]
    ns={pin:val for (ref,pin),val in pd.items() if ref==r}
    assert entry['nets']==ns
    fn=pinsym(cached[v(sym[r],'lib_id').split(':')[-1]])
    assert set(fn)==set(ns)
    entry['functions']=fn
   entry['at']=pos(o,'at')
   if r in conn['connector_facts']:
    for t in conn['connector_facts'][r]['pin_net_xy']:
     p=next(x for x in many(o,'pad') if x[1]==t[0]);xy=world(o,pos(p,'at'))
     assert pd[r,t[0]]==t[1]
     if xy!=t[2]:
      assert r in ('J_FPC_R1','J_FPC_R2') and all(abs(a-b-d)<1e-6 for a,b,d in zip(xy,t[2],A['shift'][u]))
      moved.append([r,t[0],t[1],t[2],xy]);t[2]=xy
  data['mechanical'][pre]['native_sha256']=k['sha256']
  dr=obj(f'ce2/ki/final{i}.json');er=obj(f'ce2/ki/erc{i}.json')
  assert not dr['schematic_parity'] and all(r['severity']=='warning' for r in dr['violations'])
  for sub in er['sheets']:
   for t in sub['violations']:
    assert t['type']=='power_pin_not_driven'
    ref,num=re.search(r'Symbol (\S+) Pin (\S+)',t['items'][0]['description']).groups()
    n=after[ref,num]
    errors.append(dict(PCB=i,net=n,example=ref+'.'+num,scope='exposed' if (i,n) in [(1,'3V3'),(3,'GND'),(3,'VSYS')] else 'inherited',endpoints=' '.join(r+'.'+p for (r,p),N0 in pd.items() if N0==n),trace=reason(i,n),release=False))
  scr,box,w,s=contacts(E)
  skin={r:round(gap(box[r],box['TH_SKIN_R'])-w[r]-w['TH_SKIN_R'],6) for r in ('J_FPC_R1','J_FPC_R2')} if i==1 else {}
  assert all(z>=.05 for z in skin.values())
  stats[pre]=dict(footprints=len(f),symbols=len(sym),total_nets=len(many(E,'net'))-1,netlist_nodes=len(after),logical_pins=len(pd),physical_numbered=sum(graph(E).values()),segment_count=len(ch),vias=len(many(E,'via')),unconnected=len(dr['unconnected_items']),warnings=Counter(q['type']for q in dr['violations']),parity=0,stackup_explicit=bool(many(many(E,'setup')[0],'stackup')),islands=len(k['groups']),island_membership_preserved=True,readback='identical by UUID, absolute pad geometry with angle mod360, nets, edges and segments. Raw array order and signed angles may differ.',skin=skin,violations_mm=scr(),layers=k['layers'],thickness=k['thickness'])
  print(i,len(after),len(scr()),skin)
 assert len(errors)==16 and len(moved)==50
 # A complete independent comparison of the new local analysis netlist, no inferred wiring.
 x=netdict(load(B/'ports.net'));x={k:q.lstrip('/') for k,q in x.items() if not q.startswith('unconnected-')}
 y=keynames(obj('ce2/port_graph.json')['links'])
 assert x==y,(len(x),len(y),list(x.items())[:4])
 assert not any(h['violations']for h in obj('ce2/ki/bench_link.json')['sheets'])
 conn.update(delta_pads=moved,bench_signal_endpoints=len(x),checked='50 shifted contacts compared by number, XY and assignment. Untouched pin swap tests inherited. DRAWINGS BLOCKED.')
 for key in ['J_FPC_R1','J_FPC_R2']:
  z={str(n):N for r,n,N,_,_ in moved if r==key}
  for j in range(1,25):
   if z[str(j)]!=z[str(j+1)]:
    bad=z.copy();bad[str(j)],bad[str(j+1)]=bad[str(j+1)],bad[str(j)]
    assert bad!=dict(N['PCB1:'+key]['nets'])
 data['statistics']=stats;record('native.json',data);record('ICD.json',conn);table('ce2/drivers.csv',errors)
if __name__=='__main__':assess()
