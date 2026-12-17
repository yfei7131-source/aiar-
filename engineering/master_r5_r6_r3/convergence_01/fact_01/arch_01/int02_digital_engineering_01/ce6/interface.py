"""Passive fitting, schedule bounds and permutations. No access to a device."""
from basis import *
import itertools
def solve():
 a=obj('ce2/ICD.json');p=obj('ce6/FACT.json')['physical']
 labels={};q={};graph=[];wire=[]
 for k,x in a['connector_facts'].items():
  i=int(x['board'][-1]);e=mapf(load(board(i)))[k];pads0={u[1]:u for u in many(e,'pad')if u[1]}
  labels[k]={}
  for n,net,xy in x['pin_net_xy']:
   pad=pads0[n];assert math.dist(world(e,pos(pad,'at')),xy)<1e-5 and net==p[x['board']+':'+k]['nets'][n] and (one(pad ,'net')[-1]if many(pad,'net')else '')==net
   labels[k][int(n)]=net
 for k,r in labels.items():
  for n,name in r.items():
   targets=[c+'.'+str(j)for c,v0 in labels.items()for j,m in v0.items()if name and m==name and c!=k]
   wire.append(dict(end=k+'.'+str(n),net=name,same_label=targets,scope='labels only. Never infer that a shared rail or NC is a mate'))
 assert len(wire)==len(rows("ce5/ends.csv"))
 g={int(r['gpio']):r for r in rows('ce2/GPIO.csv') if r['gpio']}
 allow={i for i,h in g.items() if h['category']=='REVIEW_ONLY' or h['net'].startswith('CAM_')}
 assert allow=={14,15,16,36,37} and not allow&{0,3,45,46,26,27,28,29,30,31,32}
 for ref in ('U1','U2'):
  e=mapf(load(board(1)))[ref]
  for u in many(e,'pad'):
   if u[1]:assert (one(u ,'net')[-1] if many(u,'net')else '')==p['PCB1:'+ref]['nets'][u[1]]
 h=rows('ce3/serial.csv')
 assert len({x['IO']for x in h})==len(h)
 for x in h:
  gpio=x['IO']
  if gpio.isdigit():assert int(gpio)in allow and g[int(gpio)]['pad']==x['pad']
  else:assert (gpio,x['pad'],x['signal'])in [('P7','10','FAULT_N'),('P2','4','SENSE')]
  net=p[x['host']]['nets'][x['pad']]
  assert labels['J_FPC_R2'][int(x['R2_test_conductor'])]==net
  graph.append([gpio,x['signal'],x['R2_test_conductor'],net or 'NC'])
 missing=[r for r in graph if r[-1]=='NC']
 assert len(missing)==3
 # Test both faces by conductor index, separately from a name-matched assignment.
 left=labels['J_FPC_L1'];right=labels['J_FPC_R1']
 straight=[i for i,t in left.items()if right[i]!=t];reverse=[i for i,t in left.items()if right[26-i]!=t]
 assert len(straight)==10 and sum(bool(t)for t in left.values())==17
 table0=[]
 for name,ls in labels.items():
  for j,net in ls.items():
   if not net:continue
   others=next(w['same_label']for w in wire if w['end']==name+'.'+str(j))
   condition=('no rigid spring isometry'if 'POGO'in name else 'tail pin number match only' if 'TAIL'in name else 'face, custom fanout and independent returns'if 'FPC'in name else 'verify mate and states')
   table0.append(dict(local=name,pad=j,net=net,possible=others,proof_missing=condition,physical_authority='NONE'))
 tab('ICD.csv',table0)
 assert labels['J_TAIL_1']==labels['J_TAIL_3']
 key=obj('ce5/ICD.json')['mapping'];h={int(i):j for i,j in obj('ce5/ICD.json')['height'].items()};rules=rows('ce2/contact84.csv')
 assert len(rules)==84 and sorted(key)==list(range(1,9))
 test=[];rmax=math.hypot(1.905,.635);bound=math.degrees(math.asin((.18-.10-.03)/rmax))
 for rule in rules:
  a0,b0=int(rule['a']),int(rule['b']);side=rule['side'];pts=a['pogo'][side]['XY_mm'][2];actual=labels['J_POGO_'+side]
  assert [actual[j]for j in (a0,b0)]==[rule['net_a'],rule['net_b']]
  span=math.dist(pts[key[a0-1]-1],pts[key[b0-1]-1])
  axial=(h[a0]-h[b0])*.001*(1 if rule['event']=='make'else -1)-.05
  test.append(dict(side=side,event=rule['event'],first=actual[a0],second=actual[b0],a=a0,b=b0,axial3_mm=axial-span*math.tan(math.radians(3)),axial_limit_deg=math.degrees(math.atan(axial/span)),radial_limit_deg_excl=bound,signed=rule['physical_signoff']))
 assert sum(t['signed']!='BLOCKED'for t in test)==0
 tab('sequence.csv',test)
 # Independent cut sets. False safety when either common permissive input fails high.
 cases=[];lookup={(tuple(int(r[k])for k in ('power','request','light_ok','det','consent','watch')),int(r['weldmask'])):r for r in rows('ce5/privacy.csv')}
 for state in itertools.product([0,1],repeat=6):
  for mask in range(4):
   lost=[k for k,val in zip(('rail','request','indicator','present','consent','watchdog'),state)if not val]
   danger=bool(lost) and mask==3
   assert danger==(lookup[state,mask]['leak_unsafe']=='True')
   if danger:cases.append(dict(mask=mask,unmet=lost,impact='supply path remains conductive, not evidence of capture',affected='PCB1:PRIVACY_LED_SENSE, U2_INT_N, CAM_PCLK/VSYNC/HREF, unassigned REQUEST and FAULT_N',condition='independent energy removal and hardware data inhibit during common failure'))
 assert len(cases)==63 and len(lookup)==256;tab('privacy63.csv',cases)
 # Budget includes one replay, four header bytes per 256 and 25us dead time per block per transfer.
 size=32768;blocks=math.ceil(size/256);duration=lambda clk:.005+2*(blocks*25e-6+8*(size+4*blocks)/clk)
 freq=16*(size+4*blocks)/(1/15-.005-2*blocks*25e-6)
 # Passive VBUS detector divider remains attached even if VCCP is off. No presumed clamp capability.
 assert p['PCB1:R_VBUS_DET1']['nets']=={'1':'VBUS_5V','2':'VBUS_DET'}and p['PCB1:R_VBUS_DET2']['nets']['2']=='GND'
 limits=[v1*R2/(R1+R2)for v1,R1,R2 in itertools.product([4.75,5.25],[99,101],[148.5,151.5])]
 result=dict(host=p['PCB1:U1']['value'],pins=graph,missing=missing,available=sorted(allow),DVP_shortfall_at_least=12-len(allow),strap_reserve=[0,3,45,46],memory_reserve=list(range(26,33)),frame_8MHz_ms=duration(8e6)*1000,required_MHz=freq*1e-6,assumption='15 fps, 32768 B, one replay. No bridge, source, return or timing approval. TX and CLK would reverse camera outputs. NC never allocated.',
 privacy_denominator=256,dual_fault=len(cases),left_active=sum(bool(x)for x in left.values()),straight_mismatch=straight,flip_mismatch=reverse,tail='10 label equal, physical signoff absent',pogo_signed=0,ideal_axial3=sum(t['axial3_mm']>0 for t in test),axial_max_deg=min(t['axial_limit_deg']for t in test),radial_limit_deg_exclusive=bound,radial_2_mm=.05-rmax*math.sin(math.radians(2)),remaining_travel_mm=.48-max(h.values())/1000,layout='1x8 to 2x4 not rigid. 3 deg axial vs radial uses hypothetical CE5 indexed stagger only. 0.10 + 0.03 mm tolerances and 0.18 mm allowance assumed.',
 vbus_det_open_V=[min(limits),max(limits)],wet='U27.1 push pull vs U2.8 configurable P5. Never drive P5. Verify boot, software fault, wet comparator when 3V3 lost, 3V3/VSYS sequencing and output limits.',sense='U6/U21 GPOUT reach pullup only. U7/8/22/23 STAT/PG NC. No proven CPU cut feedback.')
 record('ICD.json',result);print(missing,straight,reverse,freq,bound,result['ideal_axial3'])
if __name__=='__main__':solve()
