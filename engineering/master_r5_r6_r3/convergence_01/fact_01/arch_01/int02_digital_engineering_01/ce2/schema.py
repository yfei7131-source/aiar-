"""Apply verified terminal roles to the embedded and native libraries, then regenerate actual exports."""
from layout import *
from ports import pinsIO
pinmap={}
def add(key,s):
 pinmap[key]={str(i+1):list(pair.split('/')) for i,pair in enumerate(s.split())}
add('PCB1_U4','GND/power_in SW/output VIN/power_in EN/input FB/input PG/no_connect')
add('PCB1_U2','RESET_N/input P0/bidirectional P1/bidirectional P2/bidirectional P3/bidirectional GND/power_in P4/bidirectional P5/bidirectional P6/bidirectional P7/no_connect INT_N/open_collector SCL/input SDA/bidirectional VCCP/power_in VCCI/power_in ADDR/input')
add('PCB3_U35','CC1/bidirectional CC2/bidirectional PORT/input VBUS_DET/input ADDR/no_connect INT_N_OUT3/no_connect SDA_OUT1/no_connect SCL_OUT2/no_connect ID/no_connect GND/power_in EN_N/input VDD/power_in')
u=pinmap['PCB1_U1']={}
for pad,n in [(2,'VDD3P3'),(3,'VDD3P3'),(20,'VDD3P3_RTC'),(46,'VDD3P3_CPU'),(55,'VDDA'),(56,'VDDA')]:
 u[str(pad)]=[n,'power_in']
u.update({'4':['CHIP_PU','input'],'29':['VDD_SPI','passive'],'1':['LNA_IN','passive']})
for pad,g in pinsIO.items():
 k=str(pad);name='GPIO'+str(g);t='bidirectional'
 if not obj('NATIVE.json')['parts']['PCB1:U1']['nets'][k]:
  t='no_connect'
  if 26<=g<=32:name=['SPICS1_PSRAM','SPIHD','SPIWP','SPICS0','SPICLK','SPIQ','SPID'][g-26]
  elif g in (3,45,46):name+='_STRAP'
 u[k]=[name,t]
for side,num in [('R',3),('L',2)]:
 add('PCB%d_J_POGO_%s'%(num,side),' '.join(t+'/passive' for t in ('5V_AUX','CELL_P','CELL_N','TS','DET','WET','GND_A','GND_B')))
for side,num in [('R',1),('L',2)]:
 add('PCB%d_J_BAT_%sB'%(num,side),'CELL_P/passive CELL_N/passive TS/passive')
def libpart(z):
 k=parse(z)[1].split(':')[-1].removeprefix('IC01R1C_')
 if k not in pinmap:return z
 matched=set()
 def fix(p):
  q=parse(p);num=v(q,'number')
  if num not in pinmap[k]:return p
  name,t=pinmap[k][num];matched.add(num)
  assert q[1] in ['passive','no_connect'] and (q[1]=='no_connect')==(t=='no_connect'),(k,num,q[1])
  p=re.sub(r'^\(pin \S+ ',f'(pin {t} ',p)
  return re.sub(r'\(name "[^"]*"',f'(name "{name}"',p)
 z=blocks(z,'pin',fix,depth=3)
 assert matched==set(pinmap[k]),(k,matched)
 return z
def stamp(q,i):
 f=parse(q);r=props(f)['Reference'];key=f'PCB{i}:'+r;x,y=pos(f,'at')[:2]
 notes={}
 if r in ('U7','U8','U22','U23'):
  notes['CE2_Charge']='Low current RC open. Four-slot comparison only. See ce2/slots.json'
 if r in ('U10','U25'):notes['CE2_OVP']='00 incompatible at 4V35. 03 UVP unapproved. HOLD'
 if key in obj('FACT_COST.json')['identity_quarantine']:notes['CE2_Hold']='See ce2/identity.csv. No order or placement release'
 if r.startswith(('J_POGO','J_FPC','J_TAIL','J_BAT')):notes['CE2_Mate']='Board side only. No conductor or contact sequence approved'
 if r=='U1':notes['CE2_Camera']='DVP8 insufficient pins. No new allocation. Capture prohibited'
 if r=='U35':notes['CE2_Supply']='CC and cold-start state unproven with VSYS absent'
 if not notes:return q
 b=''.join(f'    (property "{key}" "{value}" (at {x:g} {y:g} 0) (effects (font (size 1 1)) hide))\n' for key,value in notes.items())
 h=q.index('    (property "Datasheet"');return q[:h]+b+q[h:]
def export(i):
 s=rel(board(i,'kicad_sch'));n=rel(board(i,'net'))
 native('net'+str(i),linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o',n,s))
 path=f'ce2/ki/erc{i}.json'
 native('erc'+str(i),linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o',path,s),ok=(0,5))
 print(Counter(r['type'] for h in obj(path)['sheets'] for r in h['violations']))
 drc('final',i)
if __name__=='__main__':
 check();lib=D/'ecad/symbols/HALO_IC01.kicad_sym'
 todo={lib:blocks(source(lib),'symbol',libpart)}
 for i in (1,2,3):
  p=board(i,'kicad_sch');s=source(p)
  s=s.replace('(paper "A0")',f'(paper "User" 1240 {1300 if i==1 else 1000 if i==2 else 240})').replace('DG01 PCB','CE02 PCB').replace('OD367-DG01-r1',version)
  s=blocks(s,'symbol',libpart,depth=3)
  s=blocks(s,'symbol',lambda t:stamp(t,i));todo[p]=s
 for p,s in todo.items():assert sha(p.read_bytes())==sha(source(p).encode())
 record('terminals.json',pinmap)
 for p,s in todo.items():out(rel(p),s)
 for i in (1,2,3):export(i)
