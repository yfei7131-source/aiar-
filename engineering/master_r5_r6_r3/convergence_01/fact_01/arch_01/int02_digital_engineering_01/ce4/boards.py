"""Six exact package-specific pinouts and eight binding records. No PWR_FLAG, exceptions, route or net edits."""
from ea import *
sys.path.append('ce2')
from fitcheck import contacts
lib=D/'ecad/symbols/HALO_IC01.kicad_sym'
u=obj('ce3/FACT.json')['physical'];bom={x['uid']:x for x in rows('ce3/BOM.csv')}
roles={}
for key,x in u.items():
 pn=x['value']
 if pn=='BQ27427YZFR':
  roles[key]=dict(zip('A1 A2 A3 B1 B2 B3 C1 C2 C3'.split(),'GPOUT/open_collector SDA/bidirectional SCL/bidirectional BIN/input VSS/power_in VDD/power_out VSS/power_in SRX/input BAT/power_in'.split()))
 if pn=='TPS22919DCKR':roles[key]=dict(zip('123456','IN/power_in GND/power_in ON/input NC/no_connect QOD/passive VOUT/power_out'.split()))
 if pn=='TLV7031DCKR':roles[key]=dict(zip('12345','OUT/output V-/power_in IN+/input IN-/input V+/power_in'.split()))
newmpn={k:x['value'] for k,x in u.items() if x['value'] in ('SGM8199A2XC6G/TR','TPS22919DCKR','REF3312AIDBZR')}
assert len(newmpn)==8 and len(roles)==6
for k,n in newmpn.items():
 h=bom[k];assert h['state']=='FORMAL_SOURCE_MATCH' and h['OD_ledger_MPN']==h['native_value']==n and h['OD_land']==h['native_land'] and h['pcb_MPN']=='UNKNOWN'
def pinout(s):
 k=parse(s)[1].split(':')[-1].removeprefix('IC01R1C_').replace('_',':',1)
 if k not in roles:return s
 seen=set()
 def f(t):
  sym=parse(t);n=v(sym,'number');name,kind=roles[k][n].split('/');seen.add(n)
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
  notes={'EA04_basis':'ce4/sources.md / native value mapping only. IDENTITY HOLD' if bom[k]['state']=='IDENTITY_HOLD' else 'ce4/sources.md / native package, verify electrical envelope. NOT FOR FAB'}
  if k in newmpn:notes['MPN']=newmpn[k];assert not p.get('MPN')
  x,y=pos(z,'at')[:2];idx=s.index('    (property "Datasheet"')
  return s[:idx]+''.join(f'    (property "{j}" "{v0}" (at {x:g} {y:g} 0) (effects (font (size 1 1)) hide))\n' for j,v0 in notes.items())+s[idx:]
 sch=blocks(board(i,'kicad_sch').read_text('utf8'),'symbol',pinout,depth=3)
 sch=blocks(sch,'symbol',stamp)
 sch=re.sub(r'((?:title "|rev "))(EA03|CE02) PCB',r'\1EA04 PCB',sch)
 sch=re.sub('OD367-(CE02|EA03)-r1',version,sch).replace('(date "2026-12-14")','(date "2026-12-15")')
 old=board(i).read_text('utf8');before=parse(old)
 def fp(s):
  z=parse(s);p=props(z);k=key+p['Reference']
  if k in newmpn:
   assert not p.get('MPN')and p['Value']==newmpn[k],(k,p)
   uid=str(uuid.uuid5(uuid.UUID(v(z,'uuid')),'MPN'))
   s=s.replace('(property "Datasheet"',f'(property "MPN" "{newmpn[k]}" (at 0 0 0) (layer "{v(z,"layer")[0]}.Fab") (hide yes) (uuid "{uid}") (effects (font (size 0.3 0.3) (thickness 0.05))))\n\t\t(property "Datasheet"',1)
  if k=='PCB2:D_SUP_LB':
   linked=set(itertools.chain(*obj('ce2/ki/pcbnew.json')['2']['groups']))
   assert v(z,'layer')=='B.Cu' and k not in obj('checks/assembly.json')['CAD'] and all(v(b,'uuid') not in linked for b in many(z,'pad'))
   for x in ('-0.5','0.5'):s=s.replace(f'(at {x} -0.6)',f'(at {x} 0.6)')
   s=s.replace('(at 0 0.6)','(at 0 -0.6)').replace('(at 25.55 4.099999)','(at 25.52 4.079999)')
   top=load(D/'ecad/footprints/HALO_R6R2.pretty/BAT54CT_SOT523.kicad_mod')
   assert all(pos(y,'at')==[pos(x,'at')[0],-pos(x,'at')[1]]and x[1]==y[1] for x,y in zip(many(top,'pad'),many(parse(s),'pad')))
  return s
 pcb=blocks(old,'footprint',fp);after=parse(pcb)
 assert pads(before)==pads(after)
 for k in ('net','segment','setup','via','zone','gr_line','gr_arc','gr_rect'):assert many(before,k)==many(after,k)
 delta={k for k,t in mapf(after).items()if t!=mapf(before)[k]}
 assert delta=={x.split(':')[1]for x in newmpn if x.startswith(key)}|({'D_SUP_LB'}if i==2 else set()),delta
 if i==2:
  for x in [before,after]:
   a,b,c,d=contacts(x);r='D_SUP_LB'
   print('D_SUP_LB',sorted([(gap(b[r],b[y])-c[r]-c[y],y)for y in b if y!=r and d[r]==d[y]])[:4])
  print(contacts(before)[0](),contacts(after)[0]());assert set(map(tuple,contacts(before)[0]()))>=set(map(tuple,contacts(after)[0]()))
 assert sch!=board(i,'kicad_sch').read_text('utf8')and pcb!=old
 return {board(i,'kicad_sch'):sch,board(i):pcb}
def apply():
 check();edits={lib:blocks(lib.read_text('utf8'),'symbol',pinout)}
 for i in (1,2,3):edits.update(process(i))
 t=obj('ce4/T0.json')['inputs']
 for k,s in edits.items():assert info(k.read_bytes())==t[rel(k)] and s!=k.read_text('utf8')
 for k,s in edits.items():out(rel(k),s)
 record('ECO.json',dict(roles=roles,part_numbers=newmpn,mirror='PCB2:D_SUP_LB. F library local (x,y) to B (x,-y). Floating only. Origin delta -30,-20um. Geometry size and polarity remain HOLD.',edited=[rel(k) for k in edits]))
def run():
 for i in (1,2,3):
  f=rel(board(i,'kicad_sch'));net=board(i,'net')
  old=netdict(load(net))
  native('net%d'%i,linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o',rel(net),f))
  assert old==netdict(load(net))
  for k in ('erc','drc'):
   tag=k+str(i);opts=['sch','erc'] if k=='erc' else ['pcb','drc','--schematic-parity','--all-track-errors']
   native(tag,linux('kicad-cli',*opts,'--format','json','--severity-all','--exit-code-violations','-o','ce4/'+tag+'.json',f if k=='erc'else rel(board(i))),ok=(0,5))
   a=obj('ce4/'+tag+'.json');print(i,Counter(x['type']for h in a.get('sheets',[a])for x in h['violations']),len(a.get('unconnected_items',[])),len(a.get('schematic_parity',[])))
if __name__=='__main__':apply();run()
