"""Derive power paths from exported terminals. No implicit net union, no inferred DC through capacitors."""
from basis import *
from ast import literal_eval
def reports():
 index={};comparisons=[];parity=[]
 for i in '123':
  boardno=int(i);d=netdict(load(board(boardno,'net')))
  for prefix in ['pre','post','tenpre','tenpost']:
   er=obj(f'ce6/{prefix}erc{i}.json');dr=obj(f'ce6/{prefix}drc{i}.json')
   E={}
   for h in er['sheets']:
    for x in h['violations']:
     assert x['type']=='power_pin_not_driven'
     r,p=re.search(r'Symbol (\S+) Pin (\w+)',x['items'][0]['description']).groups()
     n=d[r,p];assert n not in E
     E[n]=r+'.'+p
   index[i,prefix]=E
   W=dr['schematic_parity']
   if prefix.startswith('ten'):
    pcb=load(board(boardno));pins={v(z,'uuid'):(r,z[1],one(z,'net'))for r,f in mapf(pcb).items() for z in many(f,'pad')}
    assert len(many(load(board(boardno,'kicad_sch')),'no_connect'))==sum(t['type']=='net_conflict'for t in W)
    for t in W:
     u=t['items'][0]['uuid'];m=t['description']
     if t['type']=='net_conflict':
      r,p,num=pins[u]
      assert not num and (r,p) not in d and 'unconnected-('+r+'-' in m and m.endswith('-Pad'+p+'))'),(r,p,num,m)
      cause='generated NC singleton vs blank pad. Verify intent separately'
     else:
      assert t['type']=='footprint_symbol_field_mismatch'and 'Missing symbol field' in m
      cause='schematic metadata absent in footprint. Preserve history and no PCB writes'
     parity.append(dict(board=i,stage=prefix,id=u,kind=t['type'],description=m,object=t['items'][0]['description'],basis=cause))
   comparisons.append(dict(board=i,run=prefix,version=dr['kicad_version'],drc=Counter(x['type']for x in dr['violations']),unconnected=len(dr['unconnected_items']),ERC=E,separate_parity=Counter(x['type']for x in W)))
  for ver in ('','ten'):
   a,b=[obj('ce6/'+ver+s+'drc'+i+'.json')for s in ('pre','post')]
   for t in ('violations','schematic_parity'):
    sig=lambda z:Counter((q['type'],tuple(sorted(h['uuid']for h in q['items'])))for q in z[t])
    assert sig(a)==sig(b)
   assert set(index[i,ver+'pre'])==set(index[i,ver+'post'])
 tab('parity.csv',parity);record('native.json',comparisons)
 return index
def evaluate():
 E=reports();design=obj('ce6/FACT.json')['physical'];old=obj('ce5/FACT.json')['physical']
 nc={str(i):netdict(load(board(i,'net'))) for i in (1,2,3)}
 def test(i,r,*pins):
  for j,n in enumerate(pins,1):
   if n:assert nc[str(i)][r,str(j)]==n,(i,r,j,n)
 test(3,'J_USB','GND','VBUS_5V','CC1','USB_DP','USB_DM',None,None,'USB_DM','USB_DP','CC2','VBUS_5V','GND','VBUS_5V','GND','VBUS_5V','GND')
 for i,r in [(1,'J_TAIL_1'),(3,'J_TAIL_3')]:test(i,r,'VBUS_5V','VSYS','GND','USB_DP','USB_DM','VBAT_SW_RR','NTC_RR','DET_R_REM','WET_INT','BAT_RR_N')
 for i,r in [(1,'J_FPC_R1'),(2,'J_FPC_L1')]:test(i,r,'VSYS','VBUS_5V','GND',*([None]*7),'3V3')
 test(1,'U4','GND','SW_3V3','VSYS','VSYS','FB_3V3')
 test(1,'L1','SW_3V3','3V3');test(1,'U5','1V8','GND','3V3','3V3')
 test(1,'R_FB_3V3_1','3V3','FB_3V3');test(1,'R_FB_3V3_2','FB_3V3','GND')
 paths={};caps=[]
 def cap(i,r,p,n,value):
  a=[k for k,x in design.items() if k.startswith(f'PCB{i}:C')and set(x['nets'].values())=={n,'GND'}]
  assert not a,(r,n,a)
  caps.append(dict(id='C'+str(101+len(caps)),board=i,function=r,pad=p,net=n,ret='GND',present=len(a),isolated_nominal=value,required='prove effective C after bias, ESR, loop, inrush and discharge. No product change'))
 # The buck output is after L1. Pad belongs to L1, functional requirement to U4.
 cap(1,'L1',2,'3V3','22u');cap(1,'U5',4,'3V3','1u');cap(1,'U5',1,'1V8','1u')
 for j,s in enumerate(slots):
  i=1+j//2;l=s[0];a,b,c,f,g=[(7,9,3,1,6),(8,10,4,2,6),(22,24,7,5,21),(23,25,8,6,21)][j]
  vb='VBAT_SW_'+s;neg='BAT_'+s+'_N';ns='VSYS_SRC_'+l;rs=f'R_S{j+1}'
  test(i,f'U{a}','VBUS_5V','ISET_'+s,'NTC_'+s,'GND',None,None,'VSET_'+s,vb,'GND')
  test(i,f'Q{f}','GND','G_CHG_'+s,'PROT_MID_'+s,neg,'G_DSG_'+s,'PROT_MID_'+s)
  test(i,f'U{b}',None,'G_CHG_'+s,'G_DSG_'+s,neg,'BQ_BAT_'+s,'BQ_VM_'+s)
  test(i,'R_BP_'+s,vb,'BQ_BAT_'+s);test(i,'C_BP_'+s,'BQ_BAT_'+s,neg);test(i,'R_VM_'+s,'BQ_VM_'+s,'GND')
  test(i,rs,vb,'CSA_IN_'+s);test(i,'Q'+str(c),'GATE_'+s,'CSA_IN_'+s,'DRAIN_'+s)
  test(i,'Q_REV_'+s,'GATE_REV_'+s,ns,'DRAIN_'+s)
  test(i,'D_SUP_'+s,'DRAIN_'+s,ns,'VCC_CMP_'+s)
  test(i,'C_CMP_'+s,'VCC_CMP_'+s,'GND')
  test(i,'R_GSREV_'+s,'GATE_REV_'+s,'VSYS')
  assert nc[str(i)]['U'+str(g),'C3']==ns and nc[str(i)]['U'+str(g),'C2']=='VSYS'
  if s[1]=='B':
   test(i,'J_BAT_'+s,vb,neg,'NTC_'+s);src='J_BAT_'+s+'.1';ret='J_BAT_'+s+'.2'
  else:
   test(3 if l=='R'else 2,'J_POGO_'+l,'V5_POGO_'+l,vb,neg,'NTC_'+s)
   src='PCB3:J_POGO_R.2 via TAIL.6' if l=='R' else 'J_POGO_L.2'
   ret='TAIL.10 to PCB3:J_POGO_R.3' if l=='R' else 'J_POGO_L.3'
  paths[s]=dict(board=i,src=src+f' or U{a}.8 from VBUS_5V',high=f'{vb} > {rs}.1-2 (xxxX UNKNOWN ohm) > Q{c}.2-3 > Q_REV_{s}.3-2 > {ns} > U{g}.C3-C2 > VSYS',low=f'GND > Q{f}.1-6 > PROT_MID_{s} > Q{f}.3-4 > '+ret,control=f'U{b}.2/.3 > Q{f}.2/.5, U{b}.4 VSS, R_VM_{s} to .6',sense=f'{vb} > R_BP_{s} 330R > U{b}.5 / C_BP_{s} 100n to {neg}',off='Q forward S2-D3 blocks ideal out when off. Its D3->S2 diode can backfeed cell. Q_REV D3->S2 diode can energize gauge. Both off required. R_GSREV to VSYS not source. Low-side PCM can float VSS. Check external NTC/GND bypass and Q weld.')
  cap(i,'U'+str(a),1,'VBUS_5V','1u');cap(i,'U'+str(a),8,vb,'1u')
 record('paths.json',paths);tab('caps.csv',caps)
 outrows=[];prev={(a['board'],a['net']):a for a in rows('ce5/drivers.csv')};pins=rows('ce6/pins.csv')
 for a in rows('ce6/_run/ERC_REVIEW.csv'):
  i,n=a['board'],a['net'];h=prev[i,n];k=a['uid'];r=a['pin']
  assert k==h['uid'] and r==h['pin']and design[k]['pins'][r][1]=='power_in'
  ends=sorted(f'{s}.{t}' for(s,t),m in nc[i].items()if m==n);assert ends==sorted(literal_eval(h['endpoints']))
  G=[d for d in pins if d['uid'].startswith('PCB'+i+':')and d['net']==n];assert not any(d['type']=='power_out'for d in G)
  local=[s for s in slots if str(paths[s]['board'])==i] if i!='3'else slots[:2]
  sl=next((s for s in local if s in n.split('_')),None);w=[sl]if sl else local
  rtn=' | '.join(paths[s]['low'] for s in w);feed=' | '.join(paths[s]['src']+' > '+paths[s]['high'] for s in w)
  off='PCM open, diode and gauge reverse paths. Test both currents incl loss of reference.';kind='conditional / no direct pin source';need='shunt MPN, DCIR, startup, reverse isolation and TB6'
  if n.startswith('VCC_CMP'):
   feed+=f' / DRAIN & VSYS_SRC > D_SUP_{sl}.1,2 to common K3 > C_CMP_{sl} 10n'
   off='Both anodes cold removes comparison. VSYS_SRC through .2 alone can sustain comparator and back-bias controls.'
   need='diode VF and 10n hold vs MCP6566 supply, invalid output until started, off-state pull and delay'
  elif n.startswith('BQ_BAT'):
   feed=paths[sl]['src']+' > '+paths[sl]['sense'];rtn=paths[sl]['control']+' | '+rtn
   off='Cell remains across BAT and VSS after low-side trip. Host charger may still bias BAT. RC nominal 33us.'
   need='VSS separation, cell SOA, BAT/VM stress and latch recovery'+(' / 03 identity HOLD'if sl.endswith('R')else ' / 00 threshold validation')
  elif n.startswith('BAT_'):
   feed='cell negative into VSS, not global ground. '+paths[sl]['control'];kind='isolated return'
   off='VSS floats relative to host on PCM trip. Shared NTC, pogo moisture and VM input may form sneak return.'
   need='prove PCM body diode polarity and leakage, no shared NTC return bypass'
  elif n=='GND':
   feed='local reference joining sinks and '+{'1':'J_TAIL_1.3, J_FPC_R1.3/25 and J_FPC_R2.25','2':'J_FPC_L1.3/25 and J_POGO_L.7/8','3':'J_USB.1/12/14/16/S1-4 and J_POGO_R.7/8'}[i]
   if i=='3':rtn='J_TAIL_3.3 to PCB1 or USB cable | '+rtn
   off='Opening return before signal can force clamp current. Chassis shields tied at USB. Check host vs PCM ground isolation.'
   need='contact sequence, continuity, impedance and split rail backfeed';kind='external return and missing physical bonds'
  elif n=='VBUS_5V':
   feed='PCB3:J_USB.2/11/13/15 external 5V conditional > '+{'1':'TAIL.1 to U7/U8.1 and FPC_R1.2','2':'TAIL.1 > FPC_R1.2 to FPC_L1.2 > U22/U23.1 plus U28.1','3':'D2.5 and U37.1 > .6 switched pogo, R_TUSB_VBUS to U35.4, TAIL.1 unswitched'}[i]
   rtn='USB GND.1/12/14/16'+(' via TAIL.3'if i!='3'else '')+(' and FPC.3/25'if i=='2'else '')
   off='VBUS may exist without VSYS or wet comparator. Check QOD, ESD, charger reverse and USB accessory backfeed.'
   need='wet fail-off and attached current budget, four IN and OUT caps with precharge, default inhibit, TB6';kind='external, no proven default inhibit'
  elif n=='3V3':
   feed='PCB1 '+('U6/U21 via VSYS > U4.3/.4 > SW.2 > L1.1-2 > 3V3' if i=='1'else 'U4.2 > L1.2 > FPC_R1.11 to FPC_L1.11 > U27.5')
   off='Buck dropout at low battery. No PG path. I2C, audio, detector or WET may inject across open FPC.'
   need='prove LC and U5 decoupling, supply floor, ramp/load and reset, FPC and unpowered pads';kind='passive L path + actual missing output capacitor'
  elif n=='VSYS':
   feed+= {'1':' and possible left FPC.1','2':' and possible right FPC.1','3':' to J_TAIL_1.2 then J_TAIL_3.2 to U35/U36'}[i]
   if i=='3':rtn='TAIL.3 | '+rtn
   need+=' + two gauge current sharing, cross-board return, wet and audio state'
  else:assert n.startswith('VSYS_SRC')
  who={y:E[i,y][n] for y in ('pre','post','tenpre','tenpost')}
  change=[p for p in design if p.startswith('PCB'+i+':')and n in design[p]['nets'].values() and old[p]!=design[p]]
  outrows.append(dict(**a,prior_type='power_in / no power_out',reported=who,source=feed,return_path=rtn,loss_or_reverse=off,root=kind,real_block_reopen=need,ends=ends,directions=[y['uid']+'.'+y['pin']+'/'+y['type']for y in G],touch=change,delta='changes.csv pin/MPN only where listed. Same terminal set and driver gap. No exception.',proof='paths.json + native.json + caps.csv + changes.csv at fixed C. Review both polarities before any proposal.',verdict='OPEN / route NO'))
 assert len(prev)==len(outrows)==25
 tab('ERC25.csv',outrows)
if __name__=='__main__':evaluate()
