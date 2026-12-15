"""Passive fitting, schedule bounds and permutations. No access to a device."""
from basis import *
import itertools
def solve():
 a=obj('ce2/ICD.json');p=obj('ce5/FACT.json')['physical']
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
 tab('ends.csv',wire)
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
 trials=list(itertools.permutations(sorted(allow)))
 # Existing PCLK/VSYNC/HREF are all camera outputs. Even treating all three as reusable needs three additions.
 assert sum(not x['nets']['10'] for x in [p['PCB1:U2']])==1
 def t(b,hz=8e6,replay=1):return .005+(1+replay)*((b+4*math.ceil(b/256))*8/hz+math.ceil(b/256)*25e-6)
 def maxB(hz):
  lo,hi=0,2**20
  while hi-lo>1:
   m=(lo+hi)//2
   if t(m,hz)<=1/15:lo=m
   else:hi=m
  return [lo,t(lo,hz)*1e3,t(hi,hz)*1e3]
 # Position seven is the shorter spring on a separate grid. Keep it assigned to DET5. Search pin permutation AND height tiers.
 rules=rows('ce2/contact84.csv');assert len(rules)==84
 xy=a['pogo']['R']['XY_mm'][2];assert xy==a['pogo']['L']['XY_mm'][2]
 edges=[(int(r['a']),int(r['b'])) for r in rules if r['event']=='make'and r['side']=='R']
 level={7:3,8:3,3:2,1:1,2:1,4:1,6:1,5:0}
 pitch=lambda key,i,j:math.dist(xy[key[i-1]-1],xy[key[j-1]-1])
 # Each order inequality h_i >= h_j + tilt + tolerance. Solve DAG backwards, then quantize UP.
 options=[u for u in itertools.permutations(range(1,9))if u[4]==7]
 def opt(angle,reserve):
  def path(key):
   height={5:0}
   for i in [1,2,4,6,3,7,8]:
    height[i]=max(height[j]+math.ceil(1000*(pitch(key,i,j)*math.tan(math.radians(angle))+.05+reserve)) for a,j in edges if i==a)
   return (max(height.values()),sum(height.values()),key,height)
  span,_,key,h=min(map(path,options));return dict(angle=angle,margin=reserve,span=span/1000,remaining=.48-span/1000,key=key,heights=h)
 tests=[opt(angle,margin)for angle in [2,3]for margin in [0,.005,.010]]
 spec=tests[4];best=spec['key'];height=spec['heights'];tol=[]
 for angle in [0,1,2,3]:
  for r in rules:
   i,j=int(r['a']),int(r['b']);dx=pitch(best,i,j);delta=(height[i]-height[j])*.001*(1 if r['event']=='make'else -1)
   tol.append(dict(side=r['side'],event=r['event'],first=i,second=j,spring_a=best[i-1],spring_b=best[j-1],angle_deg=angle,axial_mm=delta-.05-dx*math.tan(math.radians(angle)),original_order='unverified'))
 tab('spring.csv',tol)
 low=tests[1];assert low['key']==best
 lost=[{**q,'relief_mm':q['axial_mm']-.001*((height[q['first']]-low['heights'][q['first']])-(height[q['second']]-low['heights'][q['second']]))*(1 if q['event']=='make'else -1)}for q in tol if q['angle_deg']==3]
 tab('thin_stroke.csv',lost)
 # Solve left breakout by name. Keep rails redundant, forbid NC and duplicated source.
 cross=[];used=set()
 for j,net in labels['J_FPC_L1'].items():
  matches=[(end,id)for end in ('R1','R2')for id,x in labels['J_FPC_'+end].items() if net and net==x and (end,id) not in used]
  src=min(matches,key=lambda t:(t[0]!='R1',t[1]!=j,abs(j-t[1]))) if matches else None
  if net:assert src;used.add(src)
  cross.append(dict(L1=j,net=net or 'NC',from_port=src[0] if src else '-',pin=src[1]if src else '-',straight_R1=labels['J_FPC_R1'][j],same_pin=src==('R1',j),authority='ISOLATED FANOUT ONLY'))
 tab('fanout.csv',cross)
 # Local hardware vetoes needed even if the MCU requests a frame. Enumerate single welds and loss of light continuity.
 truth=[]
 for state in itertools.product([0,1],repeat=6):
  pgood,request,light,det,consent,clock=state
  for weld in (0,1,2,3):
   a=all(state) or bool(weld&1);b=all(state) or bool(weld&2)
   truth.append(dict(power=pgood,request=request,light_ok=light,det=det,consent=consent,watch=clock,weldmask=weld,gateA=a,gateB=b,rail_connected=a and b,leak_unsafe=a and b and not all(state),data_enable=a and b and all(state)))
 tab('privacy.csv',truth)
 assert not any(x['leak_unsafe'] for x in truth if x['weldmask']!=3)
 # Two possible remedies have explicit transport bounds. No data sampled.
 limits=[]
 for clk in [4,8,12]:
  for size in [24576,27672,32768]:
   for retry in [0,1,2]:
    limits.append(dict(MHz=clk,bytes=size,replay=retry,block=256,available_ms=1000/15,margin_ms=(1/15-t(size,clk*1e6,retry))*1000))
 tab('timing.csv',limits)
 # Editable plan. Nonconnecting drawings to prevent a study pinout from being imported as a live netlist.
 svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 650"><rect width="1120" height="650" fill="#101e30"/><g fill="#eef5fd" font-family="Consolas, monospace">']
 def text(x,y,s,c='#eef5fd',size=16):svg.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}">{s}</text>')
 text(34,44,'A0   /   R2  •  SERIAL TRIAL                 2 × 4   /   INDEXED ADAPTER     +Z',size=22)
 for i,(io,k,n,net) in enumerate(graph):text(34,110+40*i,f'{io:>3}   {k:8}   R2.{n:2}    {net}'.replace(' ','&#160;'),'#ffbf86'if net=='NC'else'#98eadf')
 for n in range(1,9):
  x,y=xy[best[n-1]-1];x=585+x*104;y=150+y*102
  svg.append(f'<circle cx="{x}" cy="{y}" r="33" fill="#214360" stroke="#87e5ce"/>')
  text(x-25,y+4,f'P{best[n-1]}:{n}');text(x-40,y+60,f'+{height[n]*.001:.3f} mm','#ffbf86')
 for i,s in enumerate(['P = spring index. Right number = logical contact. Both sides need a keyed fanout.', 'GND 7/8 → BAT− 3 → signals 1/2/4/6 → DET 5. Reverse order on removal.', 'R1.11 with R2.25 cannot certify a module feed. New supply and return, local veto and off proof required.', 'Missing permission, invalid light, detach or power loss → both gates off, bus isolated, discard data.', 'DIGITAL GEOMETRY ONLY    /    NOT FOR FAB    /    NO CAPTURE']):text(34,421+i*42,s,'#fff3ce' if i==4 else '#c3d9eb')
 emit('ICD.svg','\n'.join(svg+['</g></svg>']))
 result=dict(host=p['PCB1:U1']['value'],SPI_trials=len(trials),existing_missing=3,approved=0,io=graph,DVP8_timing_XCLK_min=12,available=len(allow),reserve='Quad flash + PSRAM GPIO26..32, straps 0/3/45/46 and all unrelated nets fixed. No use of P7 for immediate safety. No NC assignments made.',at_15fps_B_ms_nextms={str(n):maxB(n*1e6)for n in (4,8)},ms_32768=[1e3*t(32768,replay=i)for i in [0,1]],limit='ce3/ICD.json timing assumptions. 2 buffers before memory reserves. 136mA x 3.3V reference active already exceeds four-source ceiling. No proof of voltage, lens, delay, bus or indicator.',cable_ends=len(wire),tail_identity=[x for x in obj('ce3/ICD.json')['tail_transform'] if x['same_number_max_mm']<1e-5],R1_L1_different_at_same_index=[j for j in labels['J_FPC_L1'] if labels['J_FPC_R1'][j]!=labels['J_FPC_L1'][j]],rigid_pogo=False,reason='1x8 collinear cannot map 2x4. Need handed interposer and signed mate. DET5 on spring 7.',permutations=len(options),mapping=best,trial=tests,thin_at3=sum(x["relief_mm"]>0 for x in lost),left_contacts=len(used),controller_missing=[r for r in graph if r[-1]=='NC'],unsafe_common=sum(int(x['leak_unsafe'])for x in truth),height=height,pass_vs_angle={str(i):sum(x['axial_mm']>0 for x in tol if x['angle_deg']==i)for i in range(4)},min_2deg_mm=min(x['axial_mm']for x in tol if x['angle_deg']==2),radial_margin_mm=.18-.10-.03-math.hypot(1.905,.635)*math.sin(math.radians(2)),physical_pass=0,reference='ce3/order.csv, ce2/contact84.csv, ce3/privacy.csv. No signoff of stroke, wear, mating, alignment, reset or timing.')
 record('ICD.json',result);print(result['at_15fps_B_ms_nextms'],best,tests,result['pass_vs_angle'],result['min_2deg_mm'],result['radial_margin_mm'])
if __name__=='__main__':solve()
