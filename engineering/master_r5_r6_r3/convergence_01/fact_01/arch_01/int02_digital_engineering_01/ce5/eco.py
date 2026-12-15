"""EA05. Resolve native NC capability confusion. Preserve explicit no-connects, every real net, copper and footprint."""
from basis import *
from native5 import reports
lib=D/'ecad/symbols/HALO_IC01.kicad_sym'
u=obj('ce4/FACT.json')['physical'];bom={x['uid']:x for x in rows('ce4/BOM.csv')}
roles={};newmpn={};board_notes={}
for k,x in u.items():
 pn=x['value']
 if pn=='BQ25170DSGR':roles[k]={'5':'STAT/open_collector','6':'PG/open_collector'}
 if pn=='TCA6408ARSVR':roles[k]={'10':'P7/bidirectional'}
 if pn=='TPS62A01DRLR':roles[k]={'6':'PG/open_collector'}
 if pn=='DMG2301L-7':
  roles[k]={'1':'G/input','2':'S/passive','3':'D/passive'};newmpn[k]=pn
 if pn=='TUSB320LAIRWBR':
  assert x['nets']['3']=='GND' and x['nets']['5']==''
  roles[k]={'5':'ADDR/input','6':'INT_N_OUT3/open_collector','7':'SDA_OUT1/open_collector','8':'SCL_OUT2/open_collector','9':'ID/open_collector'}
 if k in roles:
  board_notes[k]={'DMG2301L-7':'G1 S2 D3. Body diode D to S. NOT a bidirectional isolator','TUSB320LAIRWBR':'PORT=L UFP. ADDR open GPIO mode. OUT pins floating. No negotiated current evidence','TCA6408ARSVR':'P7 starts as input, pad NC. Not a wired camera signal','TPS62A01DRLR':'Open drain PG not routed. No startup qualification','BQ25170DSGR':'STAT and PG open drain, intentionally NC. No charge safety feedback'}[pn]
  if k not in newmpn:assert x['pcb_MPN']==pn and x['sch_MPN']=='UNKNOWN'
assert len(newmpn)==4 and len(roles)==11
for k,n in newmpn.items():
 h=bom[k];assert h['state']=='FORMAL_SOURCE_MATCH' and h['OD_ledger_MPN']==h['native_value']==n and h['OD_land']==h['native_land'] and h['pcb_MPN']=='UNKNOWN'
def pinout(s):
 k=parse(s)[1].split(':')[-1].removeprefix('IC01R1C_').replace('_',':',1)
 if k not in roles:return s
 seen=set()
 def f(t):
  sym=parse(t);n=v(sym,'number')
  if n not in roles[k]:return t
  name,kind=roles[k][n].split('/');seen.add(n)
  assert sym[1] in ('passive','no_connect')
  return re.sub(r'\(name "[^"]*"',f'(name "{name}"',re.sub(r'^\(pin \S+ ',f'(pin {kind} ',t))
 s=blocks(s,'pin',f,depth=3);assert seen==roles[k].keys()
 return s
def process(i):
 key=f'PCB{i}:'
 def stamp(s):
  z=parse(s);p=props(z);k=key+p['Reference']
  if k not in newmpn and k not in roles:return s
  assert p['Value']==u[k]['value']
  notes={'EA05_basis':board_notes[k],'MPN':xpn} if (xpn:=p['Value']) else {}
  assert not p.get('MPN') and notes['MPN']==bom[k]['OD_ledger_MPN']
  x,y=pos(z,'at')[:2];idx=s.index('    (property "Datasheet"')
  return s[:idx]+''.join(f'    (property "{j}" "{v0}" (at {x:g} {y:g} 0) (effects (font (size 1 1)) hide))\n' for j,v0 in notes.items())+s[idx:]
 sch=blocks(board(i,'kicad_sch').read_text('utf8'),'symbol',pinout,depth=3)
 sch=blocks(sch,'symbol',stamp)
 sch=re.sub(r'((?:title "|rev "))(EA04) PCB',r'\1EA05 PCB',sch)
 sch=re.sub('OD367-(CE02|EA03)-r1',version,sch).replace('(date "2026-12-15")','(date "2026-12-16")')
 old=board(i).read_text('utf8');before=parse(old)
 def fp(s):
  z=parse(s);p=props(z);k=key+p['Reference']
  if k in newmpn:
   assert not p.get('MPN')and p['Value']==newmpn[k],(k,p)
   uid=str(uuid.uuid5(uuid.UUID(v(z,'uuid')),'MPN'))
   s=s.replace('(property "Datasheet"',f'(property "MPN" "{newmpn[k]}" (at 0 0 0) (layer "{v(z,"layer")[0]}.Fab") (hide yes) (uuid "{uid}") (effects (font (size 0.3 0.3) (thickness 0.05))))\n\t\t(property "Datasheet"',1)

  if k in board_notes:
   uid=str(uuid.uuid5(uuid.UUID(v(z,'uuid')),'EA05_basis'))
   s=s.replace('(property "Datasheet"',f'(property "EA05_basis" "{board_notes[k]}" (at 0 0 0) (layer "{v(z,"layer")[0]}.Fab") (hide yes) (uuid "{uid}") (effects (font (size 0.3 0.3) (thickness 0.05))))\n\t\t(property "Datasheet"',1)
  return s
 pcb=blocks(old,'footprint',fp);after=parse(pcb)
 def stripped(t):
  def rec(z):
   if not isinstance(z,list):return z
   return [rec(a)for a in z if not(isinstance(a,list) and a[0]=='property' and a[1] in ('EA05_basis','MPN'))]
  return rec(t)
 assert stripped(before)==stripped(after)
 assert {k for k,t in mapf(after).items()if t!=mapf(before)[k]}=={x.split(':')[1] for x in roles if x.startswith(key)}
 return {board(i,'kicad_sch'):sch,board(i):pcb}
def apply():
 check();edits={lib:blocks(lib.read_text('utf8'),'symbol',pinout)}
 for i in (1,2,3):edits.update(process(i))
 t=obj('ce5/T0.json')['inputs']
 for k,s in edits.items():assert info(k.read_bytes())==t[rel(k)] and s!=k.read_text('utf8')
 for k,s in edits.items():out(rel(k),s)

 record('ECO.json',dict(roles=roles,pcb_mpn=newmpn,sch_mpn={k:u[k]['value']for k in roles},constraints=board_notes,edited=[rel(k)for k in edits],no_geometry_or_rule_edits=True))
if __name__=='__main__':apply();reports('post')
