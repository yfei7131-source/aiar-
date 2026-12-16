"""Apply ONLY to clean P schematics. Same devices and circuit functions. Never writes board."""
from base7 import *
def blk(s,what):
 j=s.index(what);e=j;depth=0
 for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]',s[j:]):
  depth+=(m[0]=='(')-(m[0]==')')
  if not depth:return s[j:j+m.end()]
def pinupdate(s,stem,pins):
 t=s
 for num,(name,typ)in pins.items():
  a=[m for m in re.finditer(r'\(pin \w+ line[^()]*\(at [^\)]+\) \(length [^\)]+\)\s*\(name "[^"]+" .*?\n\s*\(number "(\d+)"',t)if m[1]==num]
  assert len(a)==1,(stem,num)
  z=a[0]; w=re.sub(r'\(pin \w+ line','(pin '+typ+' line',z[0])
  w=re.sub(r'\(name "[^"]+"','(name "'+name+'"',w)
  t=t[:z.start()]+w+t[z.end():]
 if len(pins)==2:
  # Schottky, K at left, A at right
  lines=[[(-7.62,0),(-1.27,0)],[(-1.27,0),(1.27,1.27),(1.27,-1.27),(-1.27,0)],[(1.27,0),(7.62,0)],[(-1.9,0.85),(-1.9,1.27),(-1.27,1.27),(-1.27,-1.27),(-.64,-1.27),(-.64,-.85)]]
  x='\n'.join('        (polyline (pts '+' '.join(f'(xy {a} {b})'for a,b in line)+') (stroke (width 0.254) (type default)) (fill (type none)))'for line in lines)
  t=t.replace('(rectangle',x+'\n        (rectangle',1).replace('(fill (type background))','(fill (type none))')
 assert pinsym(parse(t))==pins
 return t
def design():
 guard7()
 bom={x['uid']:x for x in rows('ce6/BOM.csv')}
 names={'DMM-4026-B-I2S-R':('LR CONFIG VDD GND WS SCK SD','input input power_in power_in input input tri_state','mic p6'),
 'NST3946DXV6T1G':('E_N B_N C_P E_P B_P C_N','passive '*6,'nst Rev4 p1 Q1 PNP Q2 NPN'),
 'RB521CM-30T2R':('K A','passive passive','rb Rev006 p1')}
 lib=D/'ecad/symbols/HALO_IC01.kicad_sym'
 common=old(rel(lib)).decode(); assert common==lib.read_bytes().decode()
 changes=[];edits={}
 for i in [1,2,3]:
  sch=board(i,'kicad_sch');s=old(rel(sch)).decode();assert s==sch.read_bytes().decode()
  a=parse(s);g={v(h,'uuid'):h for h in many(a,'global_label')};lines={tuple(map(float,x[1:])):tuple(map(float,y[1:]))for q in many(a,'wire') for x,y in [many(many(q,'pts')[0],'xy')]}
  nn=net(load(B/f'check/pre{i}.net'))
  for q in many(a,'symbol'):
   u=props(q);r=u['Reference'];part=u['Value']
   if part not in names:continue
   uid=f'PCB{i}:{r}';assert part==bom[uid]['pcb_MPN'] and (part==bom[uid]['OD_ledger_MPN'] or (r.startswith('D_BEN_') and bom[uid]['OD_ledger_MPN']=='EXCLUDED'))
   pn,pt,src=names[part];pins={str(j):pair for j,pair in enumerate(zip(pn.split(),pt.split()),1)}
   key=v(q,'lib_id');stem=key.split(':')[1]
   x,y,angle=pos(q,'at');assert angle==0
   orig=blk(s,'(symbol "'+key+'"');ob=parse(orig)
   clib=blk(common,'(symbol "'+stem+'"')
   assert pinsym(ob)==pinsym(parse(clib))
   s=s.replace(orig,pinupdate(orig,stem,pins));common=common.replace(clib,pinupdate(clib,stem,pins))
   inst=blk(s,'(symbol (lib_id "'+key+'"')
   assert 'MPN' not in u
   if not r.startswith('D_BEN_'):s=s.replace(inst,inst.replace('(property "Datasheet"',f'(property "MPN" "{part}" (at {x} {y} 0) (effects (font (size 1 1)) hide))\n    (property "Datasheet"'))
   for p in [pin for z in many(ob,'symbol')for pin in many(z,'pin')]:
    num=v(p,'number');j=int(num);before=nn[r,num]
    after=before
    if part.startswith('DMM'):after=['3V3'if i==1 else 'GND','GND','3V3','GND','I2S_LRCLK','I2S_BCLK','I2S_DIN'][j-1]
    if part.startswith('NST'):after=nn[r,str((j+2)%6+1)]
    dx,dy,_=pos(p,'at');xy=lines[round(x+dx,3),round(y-dy,3)]
    h,=[w for w in g.values()if tuple(pos(w,'at')[:2])==xy]
    assert h[1]==before
    if before!=after:
     m,=[t for t in re.finditer(r'\(global_label "[^"]+" \(shape passive\) \(at ([\d.]+) ([\d.]+) ',s)if (float(t[1]),float(t[2]))==xy]
     s=s[:m.start()]+m[0].replace('"'+before+'"','"'+after+'"')+s[m.end():]
    changes.append(dict(uid=uid,MPN=part,pin=num,source=src,old_name=v(p,'name'),old_type=p[1],new_name=pins[num][0],new_type=pins[num][1],board_and_pre=before,post=after,parity_hold=before!=after,label_uuid=v(h,'uuid'),symbol_uuid=v(q,'uuid')))
  s=s.replace('CR06 PCB','CR07 PCB').replace('OD367-CR06-r1','OD367-CR07-r1').replace('Original labels retained.','MIC and Q pin correction. BOARD MISMATCH. DO NOT ENERGIZE.')
  assert len(many(parse(s),'symbol'))==len(many(a,'symbol'))
  edits[sch]=s
 edits[lib]=common
 print(len(changes),sum(x['parity_hold']for x in changes),len({x['uid']for x in changes}))
 tab('eco.csv',changes)
 for p,s in edits.items():out(rel(p),s)
def checkpost():
 guard7()
 ch=rows('ce7/eco.csv');diff={}
 for i in range(1,4):
  p=board(i,'kicad_sch')
  u=net(load(B/f'check/pre{i}.net'));nn=net(load(B/f'check/post{i}.net'))
  assert u.keys()==nn.keys() and set(u.values())==set(nn.values())
  d={k:(n,nn[k])for k,n in u.items()if n!=nn[k]}
  assert d=={(q['uid'].split(':')[1],q['pin']):(q['board_and_pre'],q['post'])for q in ch if q['parity_hold']=='True' and q['uid'].startswith(f'PCB{i}:')}
  print(i,len(d));diff[str(i)]={'.'.join(k):z for k,z in d.items()}
  # Preserve native post reports and netlists directly exported from checked copies.
  out(rel(board(i,'net')),(B/f'check/post{i}.net').read_bytes())
 put('net_delta.json',diff)
if __name__=='__main__':design()

