"""Editable Mobile12 F6 study. Generate from locked rev2; changes only by actual pin."""
from j import *
D=I/'mobile';B=P('ce11/iso/rev2')
pre=read(B/'Mobile11.kicad_sch');s=pre;lib=read(B/'Mobile11.kicad_sym')
sc=parse(pre);root=v(sc,'uuid');bom={q['ref']:q for q in rows(B/'Mobile11_BOM.csv')}
assert len(bom)==225 and blob(pre.encode())==T['inputs'][str(B/'Mobile11.kicad_sch').replace('\\','/')]
old=netlist('ce11/raw/C11b.net')
nodes={'.'.join(k):a[0].removeprefix('/') for k,a in old.items() if not a[0].startswith('unconnected-')}
initial=nodes.copy();assert len(nodes)==834
def xy(q):return tuple(round(float(x),4) for x in q[1:3])
parts={ref(parse(t)):t for t in blocks(pre,'symbol')}
pins={q[1].split(':')[1]:{v(t,'number'):t for a in many(q,'symbol') for t in many(a,'pin')} for q in many(one(sc,'lib_symbols'),'symbol')}
wires={xy(one(parse(z),'pts')[1]):z for z in blocks(pre,'wire')}
labs={xy(one(parse(z),'at')):z for z in blocks(pre,'label')}
ncs={xy(one(parse(z),'at')):z for z in blocks(pre,'no_connect')}
changes={'U1079.5':'RET','U1079.7':'SDA','U1079.8':'SCL','U90.U1':'SINK_REQ','U1084.2':'SINK_DENY','U1084.4':'SINK_GATE','U1085.1':'SINK_GATE','U65.6':'USB_OE_N','U1148.1':'CLK_STOP','U1150.11':'AUD_OE_N','U69.7':'AUD_OE_N','MK1.7':'SD_R','MK2.7':'SD_L'}
for key,net in changes.items():
 r,p=key.split('.');t=parse(parts[r]);u,w=xy(one(t,'at'));x,y=xy(one(pins[bom[r]['symbol']][p],'at'));pos=round(u+x,4),round(w-y,4)
 if key in nodes:
  wire=wires[pos];l=labs[xy(one(parse(wire),'pts')[2])];assert parse(l)[1]==nodes[key]
  s=s.replace(l,l.replace('"'+nodes[key]+'"','"'+net+'"',1),1)
 else:
  assert pos in ncs
  s=s.replace(ncs[pos],f'(label "{net}" (at {pos[0]} {pos[1]} {180 if x<0 else 0})(effects(font(size 1 1))(justify {"right" if x<0 else "left"} bottom))(uuid "{uid(key+"net")}"))',1)
  bom[r]['connected_pins']=int(bom[r]['connected_pins'])+1
 nodes[key]=net
def repl(r,val,mpn,pkg=None):
 global s
 q=bom[r];t=parts[r];a=parse(t);h=t
 for field,new in [('Value',val),('MPN',mpn),('Package',pkg)]:
  if new and field in props(a):h=h.replace(f'(property "{field}" "{props(a)[field]}"',f'(property "{field}" "{new}"')
 assert t in s;s=s.replace(t,h,1);parts[r]=h
 q.update(value=val,mpn=mpn,package=pkg or q['package'],datasheet_rev_page='sources.csv / Mobile12 digital study')
for j in range(16):
 repl('R'+str(200+j),'680R 1% damp','RC0201FR-07680RL','0201')
 repl('L'+str(200+j),'68u 13MHz typ SRF','LPS4018-683MRC','4x4 family SPACE FAIL')
for j in range(4):repl('X'+str(100+j),'F6 monitor and veto X','RETAINED_X')
for x in ['C51','C52']:repl(x,'100n','GRM033R61A104KE15D','0201')
g='SN74AUP1G04';od='SN74LVC1G06'
def clone(doc):
 sym,=[a for a in blocks(doc,'symbol') if parse(a)[1].split(':')[-1]==g]
 return sym,sym.replace(g,od).replace('(pin output line','(pin open_collector line')
orig,new=clone(next(blocks(pre,'lib_symbols')));s=s.replace(orig,orig+'\n'+new,1)
orig,new=clone(lib);lib=lib.replace(orig,orig+'\n'+new,1)
pins[od]=pins[g]
repl('U1158',od+'DCKR',od+'DCKR','SC70-5 (DCK)')
s=s.replace(parts['U1158'],parts['U1158'].replace('Mobile11:'+g,'Mobile11:'+od));bom['U1158']['symbol']=od
extra=[]
def add(r,k,value,x,y,links,origin,mpn,pkg):
 pos=f'{x:.2f} {y:.2f}';h=8.89 if k in [g,od] else 3.81
 t=f'(symbol (lib_id "Mobile11:{k}") (at {pos} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid(r)}")'
 for name,val,dy,hid in [('Reference',r,-h,''),('Value',value,h,''),('MPN',mpn,h+2,'(hide yes)'),('Package',pkg,h+4,'(hide yes)')]:
  t+=f' (property "{name}" "{val}" (at {x:.2f} {y+dy:.2f} 0) (effects(font(size 1.27 1.27)){hid}))'
 assert set(pins[k])==set(map(str,range(1,len(links)+1)))
 for j,net in enumerate(links,1):
  key=f'{r}.{j}';u,w=xy(one(pins[k][str(j)],'at'));t+=f'(pin "{j}" (uuid "{uid(key)}"))'
  X=x+u;Y=y-w;Z=X+math.copysign(5.08,u)
  if not net:continue
  extra.append(f'(wire (pts(xy {X:.2f} {Y:.2f})(xy {Z:.2f} {Y:.2f}))(stroke(width 0)(type default))(uuid "{uid(key+"W")}"))')
  extra.append(f'(label "{net}" (at {Z:.2f} {Y:.2f} {180 if u<0 else 0})(effects(font(size 1 1))(justify {"right" if u<0 else "left"} bottom))(uuid "{uid(key+"L")}"))')
  nodes[key]=net
 extra.append(t+f' (instances (project "Mobile11" (path "/{root}" (reference "{r}") (unit 1)))))')
 bom[r]=dict(section='J12',ref=r,value=value,symbol=k,block_origin=origin,mpn=mpn,package=pkg,datasheet_rev_page='sources.csv / schematic R12',connected_pins=sum(bool(z) for z in links),total_pins=len(links),production='NO_ISOLATED_STUDY',legacy_ref='ADD')
for j,(k,a,z,o) in enumerate([(g,'SINK_REQ','SINK_DENY','X60'),(od,'USB_EN','USB_OE_N','X65'),(g,'AUD_EN','CLK_STOP','X68'),(od,'AUD_EN','AUD_OE_N','X69')]):
 add('U'+str(1201+j),k,k+'DCKR',1.27*(90+j*200),1473.2,[None,a,'RET',z,'AON'],o,k+'DCKR','SC70-5 (DCK)')
for j,(a,b,value,o) in enumerate([('SD_R','ADI','33R','X69'),('SD_L','ADI','33R','X69'),('ADI','RET','100K','X69'),('LP3','AUD_OE_N','10K','X69'),('HS33','CAM_OE_N','10K','X71'),('HS33','USB_OE_N','10K','X65'),('PLAY','RET','100K','X70'),('MUTE','RET','100K','X70'),('SINK_REQ','RET','100K','X60'),('LP3','SCL','4K7','X60'),('LP3','SDA','4K7','X60'),('BCLK_1V8','RET','100K','X68'),('SDI','RET','100K','X69'),('SDO','RET','100K','X69')]):
 add('R'+str(1201+j),'Res',value,1.27*(80+120*(j%7)),1.27*(1180+22*(j//7)),[a,b],o,'RC0201FR-07'+value+'L','0201')
for j,(a,o) in enumerate([('AON','X60'),('AON','X65'),('AON','X68'),('AON','X69'),('LP3','X69'),('LP3','X68'),('AON','X71')]):
 add('C'+str(1201+j),'Cap','100n',1.27*(80+120*j),1.27*1224,[a,'RET'],o,'GRM033R61A104KE15D','0201')
extra.append(f'(text "06 / Mobile12 - control ECO. Active-high MUTE is legacy RUN permission input. Request, power, clock, data and bias. No firmware or hardware approval." (exclude_from_sim no) (at 15 1444 0) (effects(font(size 2 2)))(uuid "{uid("ECO")}"))')
s=s.replace('(sheet_instances','\n'.join(extra)+'\n(sheet_instances').replace('1220 1450','1220 1610').replace('Mobile11','Mobile12').replace('J11 / Mobile12 rev2','J12 / Mobile12 rev1').replace('F4 / F ONLY','F6 / F STUDY').replace('05 / F4','05 / F6').replace('HALO_JOINT11','HALO_JOINT12')
for k,b in [('Mobile12.kicad_sch',s),('Mobile12.kicad_sym',lib.replace('HALO_JOINT11','HALO_JOINT12')),('Mobile12.kicad_pro','{}\n'),('sym-lib-table',read(B/'sym-lib-table').replace('Mobile11','Mobile12').replace('J11','J12'))]:put(D/k,b)
tab(D/'BOM.csv',bom.values())
erc=ktest('M12',D/'Mobile12.kicad_sch')
actual={'.'.join(k):a[0].removeprefix('/') for k,a in netlist(J/'raw/M12.net').items() if not a[0].startswith('unconnected-')}
print(len(bom),len(actual),Counter(q['type'] for q in erc),[q['description'] for q in erc if q['type']!='power_pin_not_driven'][:3])
assert actual==nodes,(list(set(actual.items())-set(nodes.items()))[:6],list(set(nodes.items())-set(actual.items()))[:6])
tab(J/'B_endpoints.csv',[dict(pin=q,old=initial.get(q,'NC' if q in changes else 'NEW'),new=net,action='same' if initial.get(q)==net else 'change' if q in initial else 'add',block=bom[q.split('.')[0]]['block_origin']) for q,net in sorted(actual.items())])
for r,q in bom.items():assert int(q['connected_pins'])==sum(x.startswith(r+'.') for x in actual),r
