"""Pin roles from actual package variants and net-driven EA03 model interface."""
from base3 import *
tags=['RB','RR','LB','LR']
roles={}
def role(i,ref,pn,s):
 roles['PCB%d:'%i+ref]=[pn,{str(j+1):x.split('/') for j,x in enumerate(s.split())}]
for i,q in ((1,13),(2,29)):
 for j in (q,q+3):
  role(i,'U'+str(j),'SGM8199A2XC6G/TR','REF/input GND/power_in VCC/power_in IN+/input IN-/input OUT/output')
  role(i,'U'+str(j+1),'TLV9041IDCKR','IN+/input V-/power_in IN-/input OUT/output V+/power_in')
  role(i,'U'+str(j+2),'MCP6566T-E/LT','OUT/open_collector VSS/power_in IN+/input IN-/input VDD/power_in')
 role(i,'U'+str(12 if i==1 else 26),'REF3312AIDBZR','IN/power_in OUT/power_out GND/power_in')
role(1,'U5','LP5907SNX-1.8/NOPB','OUT/power_out GND/power_in EN/input IN/power_in')
def relabel(s):
 key=parse(s)[1].split(':')[-1].removeprefix('IC01R1C_').replace('_',':',1)
 if key not in roles:return s
 found=set()
 def fix(t):
  p=parse(t);m=v(p,'number');name,ty=roles[key][1][m]
  assert p[1]=='passive';found.add(m)
  return re.sub(r'\(name "[^"]*"',f'(name "{name}"',re.sub(r'^\(pin \S+ ',f'(pin {ty} ',t))
 s=blocks(s,'pin',fix,depth=3)
 assert found==set(roles[key][1])
 return s
def edit():
 check();t=obj('ce3/T0.json')['inputs']
 lib=D/'ecad/symbols/HALO_IC01.kicad_sym'
 plans={lib:blocks(lib.read_text(encoding='utf8'),'symbol',relabel)}
 for i in [1,2]:
  source=board(i,'kicad_sch')
  footprints=mapf(load(board(i)))
  def stamp(z):
   f=parse(z);r=props(f)['Reference'];k='PCB%d:'%i+r
   notes={}
   if k in roles:
    assert props(f)['Value']==roles[k][0]
    notes['EA03_Role']='See ce3/FACT.json. Part marking and connectivity unqualified.'
   elif r.startswith(('R_CSA_','C_FILT_','R_G_','C_FB_')):
    notes['EA03_PCB_MPN']=props(footprints[r])['MPN']
    notes['EA03_Binding']='Use native value only. OD target conflict. No substitution.'
   elif r in ['R_S1','R_S2','R_S3','R_S4']:
    notes['EA03_Binding']='Unresolved shunt. Model sensitivity only. Not released.'
   elif r in ['U10','U25']:
    notes['EA03_Binding']='Native 03. Cell UV and delay unresolved. 00 excluded on REG. HOLD.'
   else:return z
   notes['EA03_UID']=k;x,y=pos(f,'at')[:2];h=z.index('    (property "Datasheet"')
   return z[:h]+''.join(f'    (property "{key}" "{val}" (at {x:g} {y:g} 0) (effects (font (size 1 1)) hide))\n' for key,val in notes.items())+z[h:]
  s=blocks(source.read_text(encoding='utf8'),'symbol',relabel,depth=3)
  plans[source]=blocks(s,'symbol',stamp).replace('CE02 PCB','EA03 PCB').replace('OD367-CE02-r1',version)
 for p,s in plans.items():assert info(p.read_bytes())==t[rel(p)] and s!=p.read_text(encoding='utf8')
 for p,s in plans.items():out(rel(p),s)
 for i in [1,2]:
  native('net%d'%i,linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o',rel(board(i,'net')),rel(board(i,'kicad_sch'))))
  native('erc%d'%i,linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o',f'ce3/erc{i}.json',rel(board(i,'kicad_sch'))),ok=(0,5))
def design():
 old=obj('ce2/native.json')['parts']
 ledger={q['uid']:q for q in rows('ce2/BOM.csv')}
 union={q['uid']:q for q in rows('ce2/UID.csv')}
 lib={s[1]:s for s in many(load(D/'ecad/symbols/HALO_IC01.kicad_sym'),'symbol')}
 a={};rows0=[]
 for i in [1,2,3]:
  s=load(board(i,'kicad_sch'));p=load(board(i));n=load(board(i,'net'))
  nn=netdict(n);pp=pads(p);ff=mapf(p)
  assert {k:x for k,x in pp.items() if x}==nn
  sy={props(q)['Reference']:q for q in many(s,'symbol')}
  ss={q[1]:q for q in many(one(s,'lib_symbols')[:0]+['lib']+one(s,'lib_symbols'),'symbol')}
  nl={v(q,'ref'):q for q in many(many(n,'components')[0],'comp')}
  assert sy.keys()==nl.keys()
  for r,f in ff.items():
   k='PCB%d:'%i+r;u=old[k];props0=props(f);part=props0['Value']
   assert k in union and part==u['part']
   nets={pin:net for (ref,pin),net in pp.items() if ref==r};assert nets==u['nets'],k
   if r in sy:
    z=sy[r];sp0=props(z);assert sp0['Value']==v(nl[r],'value')==part,k
    lid=v(z,'lib_id');pins=pinsym(ss[lid]);assert pins==pinsym(lib[lid.split(':')[-1]]),k
    if k in roles:assert {m:list(u)for m,u in pins.items()}==roles[k][1] and sp0['EA03_UID']==k,k
    if r.startswith(('R_CSA_','R_G_','C_FB_','C_FILT_')):assert sp0['EA03_PCB_MPN']==props0['MPN']
   a[k]=dict(uid=k,ref=r,value=part,sch_uuid=v(sy[r],'uuid') if r in sy else None,pcb_uuid=v(f,'uuid'),pins=pins if r in sy else {},nets=nets,land=f[1],pcb_MPN=props0.get('MPN',U),sch_MPN=props(sy[r]).get('MPN',U) if r in sy else U,od_target=ledger.get(k,{}).get('target','LEGACY'),od_MPN=ledger.get(k,{}).get('ledger_exact_MPN',U),authority='native value and connections, no identity approval')
  rows0.append(dict(PCB=i,netlist=info(board(i,'net').read_bytes()),schematic=info(board(i,'kicad_sch').read_bytes()),footprints=len(ff),symbols=len(sy),nodes=len(nn)))
 assert set(roles)<=a.keys() and [sum(x[k]for x in rows0)for k in ('footprints','symbols','nodes')]==[338,336,1051]
 return a,rows0
if __name__=='__main__':
 if '--edit' in sys.argv:edit()
 a,z=design();print(z)
