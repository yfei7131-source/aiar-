"""Mobile11 isolated functional netlist. Pinned symbols keep their identities and review mapping."""
from j import *
I=I/'rev2'
base=P('ce10/iso');pre=read(base/'Mobile10.kicad_sch');old=get(base/'Mobile10_nodes.json')
bom={r['ref']:r for r in rows(base/'Mobile10_BOM.csv')}
sc=parse(pre);root=v(sc,'uuid');lib=read(base/'Mobile10.kicad_sym')
parts={ref(parse(t)):t for t in blocks(pre,'symbol')}
assert len(parts)==179 and len(old)==744
names={r:r if re.fullmatch('[A-Z]+[0-9]+',r) else r[0]+str(1000+i) for i,r in enumerate(parts)}
assert len(set(names.values()))==179
original={v(t,'lib_id').split(':')[1]:t for t in many(sc,'symbol')}
# old graphical pin -> physical pin. No power symbols, exclusions or ERC suppressions.
changes={'TUSB320LAI':{3:5,4:3,5:4,6:7,7:8,8:9,9:6},'TS3USB221A':{1:8,2:7,3:5,4:3,5:4,7:2,8:1},'TCA9517':{5:6,6:7,7:5},'SN74LV4040A':{1:7,2:6,3:5,4:3,5:2,6:4,7:13,12:1,13:15,14:14,15:12}}
def ren(s,k,kind):
 m=changes.get(k,{})
 pat=r'(\('+kind+r' ")(\d+)"'
 return re.sub(pat,lambda a:a[1]+str(m.get(int(a[2]),int(a[2])))+'"',s)
def tag(s,k):
 for a,b in {'TUSB320LAI':{'CURRENT_MODE':'ADDR','OUT1':'SDA_OUT1','OUT2':'SCL_OUT2','INT_N':'INT_N_OUT3'},'SiT8021':{'ST_N':'ST'},'SN74LV4040A':{'Q11':'QL','Q10':'QK','Q9':'QJ','Q8':'QI'}}.get(k,{}).items():
  s=s.replace('(name "'+a+'"','(name "'+b+'"')
 if k=='TPS62840':
  s=re.sub(r'\(pin power_in line [^\n]+\(name "EP"[^\n]*\n','',s)
 return ren(s,k,'number')
sch=pre
for t in blocks(lib,'symbol'):
 k=parse(t)[1];new=tag(t,k);lib=lib.replace(t,new)
 t1=t.replace('(symbol "'+k+'"','(symbol "Mobile10:'+k+'"',1)
 assert t1 in sch,k
 sch=sch.replace(t1,tag(t1,k))
pins={q[1].split(':')[1]:{v(t,'number'):t for a in many(q,'symbol') for t in many(a,'pin')} for q in many(one(sc,'lib_symbols'),'symbol')}
def xy(q):return tuple(round(float(x),4) for x in q[1:3])
wires={xy(one(parse(z),'pts')[1]):z for z in blocks(pre,'wire')}
labs={xy(one(parse(z),'at')):z for z in blocks(pre,'label')}
mod={'U71B.11':'HS33','U71B.14':'RET','U63.9':'REMOVED','U64B.9':'REMOVED','U60A.3':None,'U60A.12':'LP3','U68A.1':'RET','U70B.1':'HS33'}
for ix,slot in enumerate(['RB','RR','LB','LR']):
 mod[f'X{3*ix+1}.1']=slot+'_VETO';mod[f'X{3*ix+2}.1']=slot+'_N2'
values={'R63_VS':('52.3k 1% 3V trial','OPEN_52K3'),'R64_VS':('267k 1% 3V3 trial','OPEN_267K'),'C9':('220u effective needed / FAIL','UNRESOLVED_STORE'), 'U68A':('SiT8021 3.072MHz ST low','SiT8021 ordering code HOLD')}
for idx in (1,2):values['MK'+str(idx)]=('DMM-4026-B-I2S-R','DMM-4026-B-I2S-R')
nodes={};connections=[];pinlog=[]
for r,t in parts.items():
 a=parse(t);b=bom[r];k=b['symbol'];newref=names[r];new=ren(t,k,'pin')
 new=new.replace('"Reference" "'+r+'"','"Reference" "'+newref+'"').replace('(reference "'+r+'")','(reference "'+newref+'")')
 if r in values:
  for prop,idx in [('Value',0),('MPN',1)]:
   new=new.replace(f'"{prop}" "{props(a)[prop]}"',f'"{prop}" "{values[r][idx]}"')
  b['value'],b['mpn']=values[r]
 if r=='C9' or r.startswith('J'):b['package']='UNFROZEN';b['mpn']='BOUNDARY_HOLD' if r.startswith('J') else b['mpn']
 if r.startswith('J') or r=='C9':
  for kind,field in [('Package','package'),('MPN','mpn')]:new=re.sub(r'\(property "'+kind+'" "[^"]*"',f'(property "{kind}" "{b[field]}"',new)
 if k=='TPS62840':
  new=re.sub(r'\(pin "9" \(uuid "[^"]+"\)\)','',new);b['total_pins']=8;b['connected_pins']=8
 if r=='U71B':b['connected_pins']=int(b['connected_pins'])+1
 sch=sch.replace(t,new,1)
 b['ref']=newref;b['legacy_ref']=r;b['datasheet_rev_page']='see C_sources.csv, C_blocks.csv; inherited claims withdrawn'
 for p in many(a,'pin'):
  no=p[1];source=r+'.'+no;key=newref+'.'+str(changes.get(k,{}).get(int(no),int(no)) if no.isnumeric() else no)
  before=old.get(source);after=mod.get(source,before)
  if source in mod:
   u,w=xy(one(a,'at'));x,y=xy(one(pins[k][no],'at'))
   pos=round(u+x,4),round(w-y,4)
   if source=='U71B.14':
    nc,=[nc for nc in blocks(pre,'no_connect') if xy(one(parse(nc),'at'))==pos]
    sch=sch.replace(nc,f'(label "RET" (at {pos[0]} {pos[1]} 0) (effects (font (size 1 1)) (justify left bottom)) (uuid "{uid(source)}"))')
   else:
    edge=wires[pos];label=labs[xy(one(parse(edge),'pts')[2])]
    assert parse(label)[1]==before
    if after=='REMOVED':
     sch=sch.replace(edge,'',1).replace(label,'',1)
    elif after is None:
     sch=sch.replace(edge,f'(no_connect (at {pos[0]} {pos[1]}) (uuid "{uid(source)}"))',1).replace(label,'',1);b['connected_pins']=str(int(b['connected_pins'])-1)
    else:sch=sch.replace(label,label.replace('"'+before+'"','"'+after+'"',1),1)
  if after and after!='REMOVED':nodes[key]=after
  connections.append(dict(origin=b['block_origin'],legacy=source,physical=key,old=before or 'NC',new=after or 'NC',pin_remap=no!=key.split('.')[1],net_changed=before!=after,uuid=v(p,'uuid')))
sch=sch.replace('(paper "User" 1220 1040)','(paper "User" 1220 1450)')
sch=sch.replace('J10 / Mobile10 ISOLATED COMPONENTIZED SCHEMATIC | 24/44 X DEVICE-CLOSED, 20/44 HONESTLY RETAINED_X','J11 / Mobile11 rev2 | 44 UNDER REVIEW | F4 / F ONLY | FAIL-CLOSED USB STUDY').replace('True-RCB blocking path','USB HOLD, no validated sink permit').replace('GPIO26-32 PSRAM/Flash conflict-free','GPIO26-32 reserved; board timing open').replace('0.8mW Audio Clock','Audio Clock study')
def add(r,k,value,x,y,left,right,origin,section,package):
 pos=f'{x:.2f} {y:.2f}'
 t=f'(symbol (lib_id "Mobile10:{k}") (at {pos} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid(r)}")'
 for n,val,dy in [('Reference',r,-3.81),('Value',value,3.81)]:
  t+=f' (property "{n}" "{val}" (at {x:.2f} {y+dy:.2f} 0) (effects (font (size 1.27 1.27))))'
 for i,net in enumerate([left,right],1):
  key=f'{r}.{i}';u,w=xy(one(pins[k][str(i)],'at'));assert w==0
  t+=f' (pin "{i}" (uuid "{uid(key)}"))'
  X=x+u;Y=y-w;Z=X+math.copysign(3.81,u)
  extra.append(f'(wire (pts (xy {X:.2f} {Y:.2f}) (xy {Z:.2f} {Y:.2f})) (stroke (width 0) (type default)) (uuid "{uid(key+"W")}"))')
  extra.append(f'(label "{net}" (at {Z:.2f} {Y:.2f} {180 if u<0 else 0}) (effects (font (size 1 1)) (justify {"right" if u<0 else "left"} bottom)) (uuid "{uid(key+"L")}"))')
  nodes[key]=net;connections.append(dict(origin=origin,legacy='ADD',physical=key,old='',new=net,pin_remap=False,net_changed=True,uuid=uid(key)))
 extra.append(t+f' (instances (project "Mobile10" (path "/{root}" (reference "{r}") (unit 1)))))')
 bom[r]=dict(section=section,ref=r,value=value,symbol=k,block_origin=origin,mpn='RETAINED_X' if k=='Guard' else 'MPN_UNPROVED',package=package,datasheet_rev_page='B.py F4 / C_sources.csv',connected_pins=2,total_pins=2,production='NO_ISOLATED_STUDY',legacy_ref='ADD')
extra=[]
for ix,s in enumerate(['RB','RR','LB','LR']):
 y=round((1060+90*ix)/1.27)*1.27
 for pol,letter in enumerate('PN'):
  for st in range(2):
   j=ix*4+pol*2+st;x=1.27*(80+pol*320+st*140)
   start=s+letter if st==0 else s+'_'+letter+'1';end=s+'_'+letter+str(st+1)
   origin=f'X{3*ix+1+pol}'
   add('L'+str(200+j),'Coil','68u DCR 2R7 proxy',x,y,start,end,origin,s,'UNVERIFIED')
   add('R'+str(200+j),'Res','1k8 damp',x,y+15.24,start,end,origin,s,'0201 trial')
 add(f'R{300+ix}','Res','100k bias trial',1016,y+15.24,'AON','TEMP'+s,f'X{40+ix}',s,'0201 trial')
 add(f'X{100+ix}','Guard','F4 monitor and veto X',1016,y,s+'_P2',s+'_VETO',f'X{3*ix+1}',s,'NO SILICON')
for j,(k,net,val,origin) in enumerate([('Cap','STORE','4u7 VIN U63','X63'),('Cap','STORE','4u7 VIN U64','X64'),('Cap','HS33','1u VIN camera','X66'),('Cap','CAM18','1u VOUT camera','X66'),('Res','SCL1','4k7 pull-up trial','X71'),('Res','SDA1','4k7 pull-up trial','X71')]):
 add(('C' if k=='Cap' else 'R')+str(260+j),k,val,101.6+j*152.4,1412.24,net,'RET' if k=='Cap' else 'HS33',origin,'control','0201/0402 TBD')
extra.append(f'(text "05 / F4 impedance trial. X100-103 represent unresolved independent hardware. Winding capacitance in SPICE only. No TB6 sign-off." (exclude_from_sim no) (at 15 1020 0) (effects (font (size 2 2))) (uuid "{uid("title")}"))')
sch=sch.replace('(sheet_instances','\n'.join(extra)+'\n(sheet_instances').replace('Mobile10','Mobile11').replace('HALO_JOINT10','HALO_JOINT11')
lib=lib.replace('HALO_JOINT10','HALO_JOINT11')
for k,s in [('kicad_sch',sch),('kicad_sym',lib),('kicad_pro','{}\n')]:
 p=I/('Mobile11.'+k)
 if p.exists():assert read(p)==s
 else:put(p,s)
put(I/'sym-lib-table',read(base/'sym-lib-table').replace('Mobile10','Mobile11').replace('J10','J11'))
tab(I/'Mobile11_BOM.csv',bom.values());tab(J/'C2_endpoints.csv',connections);dump(J/'C2_refs.json',names)
erc=ktest('C11b',I/'Mobile11.kicad_sch') if not (J/'raw/C11b.json').exists() else get(J/'raw/C11b.json')['sheets'][0]['violations']
actual={'.'.join(k):v[0].removeprefix('/') for k,v in netlist(J/'raw/C11b.net').items() if not v[0].startswith('unconnected-')}
assert actual==nodes,(set(actual.items())-set(nodes.items()),set(nodes.items())-set(actual.items()))
print('parts/nodes',len(bom),len(nodes),'erc',Counter(r['type'] for r in erc))
print(get(J/'log/C11b_net.json')['out'][:180],get(J/'log/C11b_net.json')['err'][:100])
print('remapped',sum(x['pin_remap'] for x in connections),'net changes',sum(x['net_changed'] and x['legacy']!='ADD' for x in connections))
print([x['description'] for x in erc if x['type']!='power_pin_not_driven'][:5])
