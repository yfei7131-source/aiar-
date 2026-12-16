"""Scoped reconciliation. Reject swapped terminals and same-name cross-board matches."""
from base7 import *
import itertools
def erc(i,tag):
 j=read(f'check/{tag}{i}erc.json');assert j['kicad_version']=='10.0.8'
 t=net(load(B/f'check/{tag}{i}.net'));d={}
 for e in j['sheets'][0]['violations']:
  assert e['type']=='power_pin_not_driven'and e['severity']=='error'
  x=e['items'][0];_,r,_,p,*_=x['description'].split();name=t[r,p];assert name not in d
  d[name]=r+'.'+p
 return d
def graphcheck(i):
 a=obj('ce6/partitions.json')[str(i)]
 groups={p['id']:(n,c,p['endpoint'])for n,x in a.items()for c,y in x.items()for p in y}
 pcb=load(board(i));ids={v(q,'uuid') for f in mapf(pcb).values() for q in many(f,'pad')}|{v(q,'uuid')for q in many(pcb,'segment')}
 assert set(groups)<=ids
 z=[x for x in rows('ce6/reconciliation.csv')if int(x['board'])==i]
 assert all(x['route_authorized']=='NO'for x in z)
 history={tuple(sorted([x['UUID1'],x['UUID2']]))for x in z}
 def withislands(p):
  (n,b,_),(m,c,_)=[groups[t] for t in p];assert n==m and b!=c
  return n,*sorted([b,c])
 def tree(pairs):
  links={k:{}for k in a}
  for p in pairs:
   n,b,c=withislands(p);g=links[n]
   def root7(v):
    while v in g:v=g[v]
    return v
   r=root7(b);l=root7(c);assert r!=l;g[r]=l
  assert all(len(links[n])+1==len(a[n]) for n in a)
 tree(history);pairs={'EA05_screen':history};out7={}
 for tag in ['tenpost','pre','post']:
  d=obj(f'ce6/tenpostdrc{i}.json') if tag=='tenpost'else read(f'check/{tag}{i}drc.json')
  assert d['kicad_version']=='10.0.8'
  q={tuple(sorted(w['uuid']for w in p['items']))for p in d['unconnected_items']}
  assert len(q)==len(z)==len(d['unconnected_items'])
  tree(q);pairs[tag]=q
 for s,t in [('EA05_screen','post'),('tenpost','post'),('pre','post')]:
  x=pairs[s];y=pairs[t]
  def describe(q):return [dict(uuids=p,net_and_islands=withislands(p),ends=[groups[k][2]for k in p])for p in sorted(q)]
  out7[s+'_to_'+t]=dict(old_only=describe(x-y),new_only=describe(y-x),same_edges=len(x&y),same_island_edges=set(map(withislands,x))==set(map(withislands,y)))
 return out7
def focus():
 a=obj('ce6/partitions.json')['1']
 nn=net(load(board(1,'net')))
 stats=[]
 for r in rows('ce6/admission.csv'):
  if r['grade']!='B':continue
  n=r['net'];p=a[n]
  pts={x['endpoint']:x['at'][0] for g in p.values()for x in g if not x['endpoint'].startswith('track.')}
  assert sorted(pts)==sorted('.'.join(k)for k,vv in nn.items()if vv==n)
  spans={'~'.join(k):round(math.dist(*[pts[u]for u in k]),5)for k in itertools.combinations(pts,2)}
  if n=='BOOT0':
   role='U1.5 GPIO0 high SPI boot, check GPIO46 and EN. R_BOOT0_PU.2, TP_BOOT0.1'
   t='S1 pp32-33,65. 3ms hold. 10k+1%, 3.3V, 0.75VDD, no internal assist: sink <81.68uA; 50pF load t75=0.700us. EN 10k/1u RC nominal 13.86ms to 75%.'
   block='Probe low across reset changes boot. Unknown TP ESD/leak, slow battery ramp, eFuse, reset pulse integrity. Verify all straps on brownout.'
  elif n=='IMU_INT1':
   role='U3.4 IRQ -> U1.38 GPIO33. S1 p13,17 quad memory SKU, IO domain VDD_SPI/VDD3P3_CPU.'
   t='S2 p109 0x53 POR=0, INT1 output disabled. Require mapped IRQ, polarity, enable and readback. OD without external pullup has no guaranteed rise. For 10k trial & 50pF t75=0.693us.'
   block='No pull-up in two-node net. Push-pull power sequence, leakage at host OFF, VDDIO valid, interrupt latch/minimum pulse and wake latency UNKNOWN.'
  elif n.startswith('U0'):
   role=('U1.49 GPIO43 ROM output -> TP_U0TX'if n=='U0TXD'else 'TP_U0RX -> U1.50 GPIO44 input')+' S1 pp17,22,65'
   t='3.3V VIL<=.825 VIH>=2.475. 115200/921600 8N1 trial: bit 8.681/1.085us. 10% rise screen 0.109us at fast rate; 50pF R<=986 ohm for 10-90%.'
   block=('Default log contention. Do not externally drive TX, protect fixture.'if n=='U0TXD'else 'External injection into unpowered RX, idle state and ROM boot exposure.')+' Fixture level, jitter, pad ESD and return not qualified.'
  else:
   role=('U1.53 Y1.3 C_X2'if n=='XTAL_N'else'U1.54 Y1.1 C_X1')+' S1 p28. differential 40MHz target, 25ns.'
   t='C1*C2/(C1+C2)=4.75..5.25pF with 10p ±5%; 7.5pF catalog CL would require 2.25..2.75pF common stray. 1..4pF stress -> 5.75..9.25pF.'
   block='Y1 7D040000E01 OD identity UNKNOWN. Load/ESR/drive/startup and opposite terminal skew, C_X pair -0.03mm screen; no oscillator qualification.'
  stats.append(dict(board=1,net=n,role=role,check=t,endpoints=pts,straight_span_mm_not_trace=spans,islands=len(p),open_rows=r['rows'],process=r['process'],package=r['component_board_ledger_land_state'],screen=r['negative_screen_mm'],hold=block,common='3V3 and GND ERC, no continuous return proof, keepout and assembly/fixture tolerance unresolved. PCB vs SCH HOLD.',grade='B',nominate='NO',route_authorized='NO'))
 assert len(stats)==6 and sum(int(x['open_rows'])for x in stats)==9
 tab('six.csv',stats)
def audit():
 changes=rows('ce7/eco.csv');hist=rows('ce6/ERC25.csv');trace=[];summary=[];pairs={};bom=rows('ce6/BOM.csv');phys={};nets=[];rev={}
 sym={p[1]:pinsym(p)for p in many(load(D/'ecad/symbols/HALO_IC01.kicad_sym'),'symbol')}
 for i in [1,2,3]:
  b=load(board(i));s=load(board(i,'kicad_sch'));bs=str(i);u=net(load(B/f'check/pre{i}.net'));t=net(load(board(i,'net')))
  assert t==net(load(B/f'check/post{i}.net')) and u.keys()==t.keys()and set(u.values())==set(t.values())
  assert {k:z for k,z in pads(b).items()if z}==u and old(rel(board(i)))==board(i).read_bytes()
  for ext in ['kicad_pro','kicad_dru']:assert board(i,ext).read_bytes()==old(rel(board(i,ext)))
  pins={x[1]:pinsym(x)for x in many(many(s,'lib_symbols')[0],'symbol')};pd={}
  osch=parse(old(rel(board(i,'kicad_sch'))).decode())
  oldsym={props(q)['Reference']:q for q in many(osch,'symbol')}
  assert len(oldsym)==len(many(s,'symbol'))
  for q in many(s,'symbol'):
   ref=props(q)['Reference'];oid=f'PCB{i}:'+ref;oldq=oldsym[ref]
   assert v(oldq,'uuid')==v(q,'uuid') and one(q,'at')==one(oldq,'at') and v(q,'lib_id')==v(oldq,'lib_id')
   typ=pins[v(q,'lib_id')];assert typ==sym[v(q,'lib_id').split(':')[1]],ref
   pd.update({(ref,num):pt for num,pt in typ.items()})
   phys[oid]=dict(properties=props(q),uid=v(q,'uuid'),pins={k:[*vv,t.get((ref,k),'NC')]for k,vv in typ.items()})
  diffs={k:(u[k],t[k])for k in u if u[k]!=t[k]}
  assert len(diffs)==[27,23,0][i-1]
  for r in changes:
   if not r['uid'].startswith('PCB'+bs+':'):continue
   k=(r['uid'].split(':')[1],r['pin']);assert pd[k]==(r['new_name'],r['new_type']) and (u[k],t[k])==(r['board_and_pre'],r['post'])
  src=erc(i,'pre');dst=erc(i,'post')
  assert src.keys()==dst.keys()=={x['net']for x in hist if x['board']==bs}
  # Reconstruct direct drivers, source chain components and returns in the fresh paired netlists.
  def verify(r,d):
   for k,n in d.items():assert t[r,str(k)]==n,(r,k,n)
  if i==1:
   verify('U4',{1:'GND',2:'SW_3V3',3:'VSYS',4:'VSYS',5:'FB_3V3'});verify('L1',{1:'SW_3V3',2:'3V3'})
   verify('U5',{1:'1V8',2:'GND',3:'3V3',4:'3V3'})
  for j,k in enumerate(['RB','RR','LB','LR']):
   if i!=1+j//2:continue
   suf=k[0];rail='VSYS_SRC_'+suf
   verify(['U6','U21'][i-1],{'B2':'GND','C1':'GND','C3':rail,'C2':'VSYS'})
   verify(['U7','U8','U22','U23'][j],{1:'VBUS_5V',3:'NTC_'+k,4:'GND',8:'VBAT_SW_'+k,9:'GND'})
   verify(['U9','U10','U24','U25'][j],{2:'G_CHG_'+k,3:'G_DSG_'+k,4:'BAT_'+k+'_N',5:'BQ_BAT_'+k,6:'BQ_VM_'+k})
   verify('D_SUP_'+k,{1:'DRAIN_'+k,2:rail,3:'VCC_CMP_'+k})
   verify('Q_REV_'+k,{1:'GATE_REV_'+k,2:rail,3:'DRAIN_'+k})
   verify('Q_OFF_'+k,{1:'GND',2:'N_BN_'+k,3:'N_QPC_'+k,4:rail,5:'N_BP_'+k,6:'N_CN_'+k})
   verify(['Q1','Q2','Q5','Q6'][j],{1:'GND',4:'BAT_'+k+'_N',3:'PROT_MID_'+k,6:'PROT_MID_'+k})
   verify('R_S'+str(j+1),{1:'VBAT_SW_'+k,2:'CSA_IN_'+k})
   verify(['Q3','Q4','Q7','Q8'][j],{2:'CSA_IN_'+k,3:'DRAIN_'+k})
   assert {t['R_BP_'+k,str(h)]for h in (1,2)}=={'VBAT_SW_'+k,'BQ_BAT_'+k}
  if i==3:verify('J_USB',{**dict.fromkeys([2,11,13,15],'VBUS_5V'),**dict.fromkeys([1,12,14,16],'GND')});verify('U35',{3:'GND',4:'TUSB_VBUS_DET',10:'GND',11:'GND',12:'VSYS'})
  for r in hist:
   if r['board']!=bs:continue
   n=r['net'];ends={'.'.join(k):pd[k]for k,x in t.items()if x==n}
   assert not any(h[1]=='power_out'for h in ends.values()) and ends[dst[n]][1]=='power_in'
   family='sense filter'if n.startswith('BQ_')else'PCM reference'if n.startswith('BAT_')else'passive diode bias'if n.startswith('VCC_')else'interface / source'if n in ('GND','VBUS_5V')else'passive stage or remote path'
   gap='Q_OFF release curve and physical pad conflict'if 'VSYS'in n or 'VCC'in n else 'Mic remap. Do not back-power through FPC. Board differs'if n in ['3V3','GND']and i<3 else 'PD/CC presence does not prove stable 5V, hard cutoff missing'if n=='VBUS_5V'else 'Loss, return and tolerance unresolved'
   trace.append(dict(board=i,net=n,pre=src[n],post=dst[n],evidence='10.0.8 check/pre+post ERC, net, ../ce6/ERC25.csv @P',category=family,drivers=0,pins=ends,source_path_HOLD=r['source'],return_HOLD=r['return_path'],off_reverse=r['loss_or_reverse'],CR07=gap,study='A+Study.C'if n=='VBUS_5V' else'Study.B after verified protection, no retroactive source',exit=r['real_block_reopen'],closed='NO'))
  pairs[bs]=graphcheck(i)
  a=read(f'check/pre{i}drc.json');d=read(f'check/post{i}drc.json')
  assert a['ignored_checks']==d['ignored_checks'] and a['violations']==d['violations']
  for q in rows('ce6/admission.csv'):
   if q['board']!=bs:continue
   n=q['net'];before={'.'.join(k)for k in u if u[k]==n};after={'.'.join(k)for k in t if t[k]==n}
   nets.append(dict(board=bs,net=n,grade=q['grade'],rows=q['rows'],previous_only=sorted(before-after),new_only=sorted(after-before),in_scope=before!=after or n in src or q['grade']=='B',nominate='NO',route_authorized='NO'))
  summary.append(dict(board=i,pcb=info(board(i).read_bytes()),sch=info(board(i,'kicad_sch').read_bytes()),net=info(board(i,'net').read_bytes()),segments=len(many(b,'segment')),vias=len(many(b,'via')),zones=len(many(b,'zone')),pads=sum(len(many(f,'pad'))for f in many(b,'footprint')),nodes=len(t),changed=len(diffs),ERC=len(dst),DRC=len(a['violations']),opens=len(a['unconnected_items']),parity_before=len(a['schematic_parity']),parity_after=len(d['schematic_parity'])))
 assert len(trace)==25 and len(nets)==234 and len(bom)==383 and len(phys)==336
 for r in bom:
  k=r['uid'];r['version']='CR07';r['CR06_sch_MPN']=r['sch_MPN']
  if k in phys:r['sch_MPN']=phys[k]['properties'].get('MPN','UNKNOWN')
  r['pins_changed']=sum(x['uid']==k and x['parity_hold']=='True'for x in changes)
  r['release']='NO'
 tab('bom.csv',bom);tab('ERC25.csv',trace);tab('net_hold.csv',nets)
 put('facts.json',dict(boards=summary,parts=phys,assembly=info((D/'mechanical/HALO.FCStd').read_bytes()),symbol_library=info((D/'ecad/symbols/HALO_IC01.kicad_sym').read_bytes())))
 put('pairs.json',dict(central_vs_EA05=7,central_vs_tenpost=9,source='CENTRAL_REVIEW_DEC232_243.md DEC234. CE6 pairs7 only includes historical UUID alternatives. Central JSON not supplied, alternative cannot be inferred.',local=pairs))
 focus()
 print('pins',sum(q['nodes']for q in summary),'nets directly changed',sum(bool(r['previous_only']or r['new_only'])for r in nets), 'audited',sum(q['in_scope'] for q in nets),'same',[[len(x['new_only'])for x in y.values()] for y in pairs.values()])
if __name__=='__main__':audit()
