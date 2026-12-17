"""CR06 logical corrections only. Preserve pad UUIDs, nets, explicit NC and all board bytes."""
from basis import *
from native6 import reports
lib=D/'ecad/symbols/HALO_IC01.kicad_sym'
u=obj('ce5/FACT.json')['physical'];bom={x['uid']:x for x in rows('ce5/BOM.csv')}
roles={};mpn={};reason={}
def target(k,pairs,why):
 roles[k]=pairs;reason[k]=why
def allpins(k,s,why):
 target(k,{str(i):z for i,z in enumerate(s.split(),1)},why)
for k,x in u.items():
 pn=x['value'];h=bom[k]
 if pn=='MAX98357AETE+T':
  allpins(k,'DIN/input GAIN_SLOT/input GND/power_in SD_MODE/input NC/no_connect NC/no_connect VDD/power_in VDD/power_in OUTP/output OUTN/output GND/power_in NC/no_connect NC/no_connect LRCLK/input GND/power_in BCLK/input EP_GND/passive','ADI p15 TQFN. EP thermal GND, BTL active pair. No grounded speaker pin.')
 if pn=='BMI270':
  assert x['nets']['12']=='3V3' and x['nets']['1']=='GND'
  allpins(k,'SDO_ADDR/input ASDx/bidirectional ASCx/bidirectional INT1/bidirectional VDDIO/power_in GNDIO/power_in GND/power_in VDD/power_in INT2/bidirectional OCSB/input OSDO/output CSB/input SCx/input SDx/bidirectional','Bosch p135 strapped I2C mode. VDD and VDDIO are sinks. Optional DNC pads remain NC in design.')
 if pn=='USBLC6-2SC6':
  allpins(k,'IO1/passive GND/passive IO2/passive IO2/passive VBUS/passive IO1/passive','ST p1. Clamp 1-6 and 3-4. No logic or supply driver.')
 if pn=='TLV9022DSGR':
  target(k,{'7':'OUT2/open_collector'},'TI p4. Channel B is open drain and intentionally not wired.')
 if pn=='NTS4101PT1G':
  allpins(k,'G/input S/passive D/passive','onsemi p1. D to S parasitic diode. Not an independent power output.')
 if pn=='BAT54CT-7-F':
  allpins(k,'A1/passive A2/passive K_COMMON/passive','Diodes p1. Common cathode bias only. Keep passive.')
 if k=='PCB1:U1':
  target(k,{j:x['pins'][j][0]+'/bidirectional' for j in ('8','41','42','51','52')},'Espressif pp21-22. GPIO capability only. Strap and unattached GPIO still NC, never allocated.')
 if (k in roles or pn in ('CSD85301Q2','BQ27427YZFR','BQ29700DSER','LP5907SNX-1.8/NOPB'))and h['sch_MPN']=='UNKNOWN'and h['OD_ledger_MPN']==h['pcb_MPN']==pn and h['state']=='FORMAL_SOURCE_MATCH'and h['native_land']==h['OD_land']:
  mpn[k]=pn
assert len(roles)==15 and len(mpn)==23,(len(roles),len(mpn))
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
  if k not in mpn:return s
  assert p['Value']==mpn[k] and not p.get('MPN')
  x,y=pos(z,'at')[:2];idx=s.index('    (property "Datasheet"')
  return s[:idx]+f'    (property "MPN" "{mpn[k]}" (at {x:g} {y:g} 0) (effects (font (size 1 1)) hide))\n'+s[idx:]
 sch=blocks(board(i,'kicad_sch').read_text('utf8'),'symbol',pinout,depth=3)
 sch=blocks(sch,'symbol',stamp).replace('EA05 PCB','CR06 PCB').replace('OD367-EA04-r1',version)
 return sch
def apply():
 check();edits={lib:blocks(lib.read_text('utf8'),'symbol',pinout)}
 for i in (1,2,3):edits[board(i,'kicad_sch')]=process(i)
 for p,s in edits.items():
  assert info(p.read_bytes())==obj('ce6/T0.json')['inputs'][rel(p)] and s!=p.read_text('utf8')
  a=load(p);b=parse(s)
  if p!=lib:
   for path in ['no_connect','junction','wire','label','global_label','bus','bus_entry']:assert many(a,path)==many(b,path)
   assert [v(t,'uuid')for t in many(a,'symbol')]==[v(t,'uuid')for t in many(b,'symbol')]
 for p,s in edits.items():out(rel(p),s)
 record('ECO.json',dict(roles=roles,sch_mpn=mpn,source=reason,edited=[rel(k)for k in edits],no_geometry_or_rule_edits=True))
if __name__=='__main__':apply();reports('post');reports('tenpost')
