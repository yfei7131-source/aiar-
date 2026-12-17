"""EA03 isolated design sheet. No footprint assignment or executable control. KiCad 9."""
from base3 import *
sys.path.append('ce2')
import fixture as f
from facts import tags
part=f.part;note=f.note;rc=f.passive
def build(run='lab'):
 check()
 f.ns=uuid.uuid5(f.ns,version)
 note(16,11,'HALO    /    A0    +    ISOLATED EXPERIMENTS    /    EA03        •        NOT FOR FAB',3.4)
 note(16,19,'01     CHARGE      /      Supply and supervisor are test ports.  Require safe IO before VIN, default isolated BAT links, independent thermal return and external reset.  No fitted parts.',1.9)
 part(43,39,'J1','Service','External safe source','VBUS VIO GND SDA SCL nRST',['VB5','SAFE18','COM','BUS_D','BUS_C','MR_N'])
 part(112,39,'U1','TCA9546A','0x70 / one-hot required','A0 A1 nRST SD0 SC0 SD1 SC1 GND SD2 SC2 SD3 SC3 A2 SCL SDA VCC',
 ['COM','COM','MR_N','SD_RB','SC_RB','SD_RR','SC_RR','COM','SD_LB','SC_LB','SD_LR','SC_LR','COM','BUS_C','BUS_D','SAFE18'])
 for j,v0 in enumerate(['BUS_D','BUS_C','MR_N']):rc(180+j*60,39,'R'+str(j+1),'10k','SAFE18',v0)
 rc(360,39,'C1','100n','SAFE18','COM')
 note(407,34,'TCA9546A permits multiple selections.  Read mask and verify one branch before any write.  Assert MR_N low through loss of supervisory power.',1.7)
 note(407,42,'BAT match before link.  A shorted CE pin still requires the external switch to stay open.  A welded switch defeats the BAT inrush barrier.',1.7)
 for j,t in enumerate(tags):
  x=40+j*226;n=j*100+100
  def ref(c,i):return c+str(n+i)
  def a(u):return u+'_'+t
  def pp(col,y,c,i,value,u,v):rc(x+55*col,y,ref(c,i),value,u,v)
  note(x-25,63,f'{t}      /      {4.35 if j%2 else 4.20:.2f} V    •    7.5 mA trial    •    mask {1<<j:02X}    •    PCM option {("03" if j%2 else "00")} held',2.2)
  part(x,89,ref('U',1),'BQ25155','YFP  /  0x6B','IN PMID BAT GND PG PMID BAT TS MR CE NC ADCIN VDD INT LP LS VIO SDA SCL VINLS',
       ['VB5',a('PM'),a('BAT'),'COM',None,a('PM'),a('BAT'),a('TS'),None,a('CE'),None,None,a('VDD'),None,'SAFE18',a('PM'),'SAFE18',a('SD'),a('SC'),a('PM')])
  part(x+55,89,ref('U',2),'Permit','Independent veto required','VB5 VIO COM nCE TS BAT CELL RET PRE LINK OK',
       ['VB5','SAFE18','COM',a('CE'),a('TS'),a('BAT'),a('CELL'),a('RET'),a('PRE'),a('LINK'),a('OK')])
  part(x+110,83,ref('J',1),'Proof','Session / reset witness','SDA SCL nRST MASK_OK GND',[a('SD'),a('SC'),'MR_N',a('OK'),'COM'])
  part(x+165,83,ref('J',2),'Thermal','Dedicated return','RT COM',[a('RT'),'COM'])
  for i,(k,z) in enumerate([('SD','10k'),('SC','10k'),('CE','47k')]):pp(2+i%2,101+15*(i//2),'R',i+1,z,'SAFE18',a(k))
  for i,(k,z) in enumerate([('VB5','1u_eff'),(a('PM'),'22u_eff'),(a('BAT'),'1u_eff'),(a('VDD'),'2u2_eff')]):pp(i,132,'C',i+1,z,k,'COM')
  pp(0,149,'R',4,'10k',a('TS'),'COM');pp(1,149,'R',5,'NTC 10k',a('TS'),a('RT'))
  part(x+165,149,ref('J',3),'Pack','Cell edge only','P N',[a('CELL'),a('RET')])
  part(x,168,ref('S',1),'Bidir','NO precharge','A B EN GND',[a('CELL'),a('PR1'),a('PRE'),'COM'])
  pp(1,168,'R',6,'560',a('PR1'),a('PR2'));pp(2,168,'R',7,'560',a('PR2'),a('BAT'))
  part(x+165,168,ref('S',2),'Bidir','NO run','A B EN GND',[a('CELL'),a('BAT'),a('LINK'),'COM'])
  part(x,192,ref('U',3),'BQ2970x','PCM under review','NC COUT DOUT VSS BAT VM',[None,a('CH'),a('DS'),a('RET'),a('BP'),a('VM')])
  part(x+55,192,ref('Q',1),'CSD85301','common drain','S1 G1 D1 S2 G2 D2',['COM',a('CH'),a('MID'),a('RET'),a('DS'),a('MID')])
  pp(2,186,'R',8,'330',a('CELL'),a('BP'));pp(3,186,'R',9,'2k2','COM',a('VM'));pp(2,203,'C',5,'100n',a('BP'),a('RET'))
  note(x-25,220,'RET is pack negative. RT uses an independent Kelvin return to COM.  No VSS strap.',1.35)
 # Use real YFP numbers in the cached symbol, symbol instances and independent terminal list.
 lut={str(i+1):k+v0 for i,(k,v0) in enumerate(itertools.product('ABCDE','1234'))}
 def number(s):return re.sub(r'(\((?:number|pin) ")(\d+)(")',lambda m:m[1]+lut[m[2]]+m[3],s)
 f.lib['BQ25155']=number(f.lib['BQ25155'])
 f.elements[:]=[number(s) if '(lib_id "Study:BQ25155")' in s else s for s in f.elements]
 for rr in f.links.values():
  for p in rr:
   if f.ports[p[0]]['kind']=='BQ25155':p[1]=lut[p[1]]
 note(15,243,'02     RETENTION ONLY      /      Separate test sources and reference.   No path to ESP32 or charging.   Any energy, state or reverse fault requires a new grant.',2)
 for j,t in enumerate(tags):
  x=42+j*226;n=500+j*100
  part(x,261,ref('J',1),'Source','Independent '+t,'P N ISO',[a('SRC'),'ZERO',a('ISO')])
  pp(1,261,'R',1,'499 1%',a('SRC'),a('K1'));pp(2,261,'R',2,'499 1%',a('K1'),a('K2'))
  part(x+165,261,ref('S',1),'Bidir','Test disconnect','A B EN GND',[a('K2'),a('K3'),a('ISO'),'ZERO'])
  pp(0,280,'D',1,'Dpass',a('K3'),a('K4'));pp(1,280,'D',2,'Dreserve',a('K4'),'KEEP')
 rc(42,306,'C2','47u','KP','ZERO');rc(97,306,'R4','0R1','KEEP','KP')
 for j,(k,z) in enumerate([('LO','450k'),('HI','499k')]):
  rc(152+j*55,300,'R'+str(5+2*j),z,'KEEP',k);rc(152+j*55,316,'R'+str(6+2*j),'100k',k,'ZERO')
 part(262,306,'U2','TPS3700','DDC','OUTA GND INA+ INB- VDD OUTB',['UV_N','ZERO','LO','HI','KEEP','RDY_N'])
 rc(317,299,'R9','100k','KEEP','UV_N');rc(317,315,'R10','100k','KEEP','RDY_N')
 part(372,306,'U3','Guard','POR + latched fault','V GND UV_N RDY_N REQ PERMIT',['KEEP','ZERO','UV_N','RDY_N','TEST','ARM'])
 part(427,306,'J2','Pulse','130u + test load','V GND REQ ARM',['KEEP','ZERO','TEST','ARM'])
 note(15,343,'03     SERIAL INTERFACE     /     Functional allocation only.  No physical camera, data acquisition or power.  Both independent series breaks default open.',2)
 part(42,373,'J3','Host','S3 quad only','IO14 IO15 IO16 IO36 IO37 P7 P2 GND',['CLK','TX','RX','CS_N','REQUEST','FAULT_N','SENSE','DG'])
 part(110,373,'U4','FailOff','Independent guard','CONSENT REVOKE LIGHT_OK REQUEST SENSE FAULT_N VETO1 VETO2 GND',['YES','STOP','L_OK','REQUEST','SENSE','FAULT_N','A_OK','B_OK','DG'])
 part(178,373,'J4','Manual','Local / hardware','YES STOP L_OK SENSE GND',['YES','STOP','L_OK','SENSE','DG'])
 part(246,373,'U5','Boundary','Isolation and level hold','CLK TX RX CS_N VETO1 VETO2 GND CK DI DO SS_N',['CLK','TX','RX','CS_N','A_OK','B_OK','DG','CK','DI','DO','SS_N'])
 part(314,373,'J5','Sink','Unpowered serial port','CK DI DO SS_N GND',['CK','DI','DO','SS_N','DG'])
 note(365,370,'No route on current FPC. IO36, IO37 and P7 are unconnected on the candidate. P2 remains a witness only.',1.6)
 note(365,378,'All supervisor and switch symbols represent required functions.  Passive ERC does not test silicon, power or safety.',1.6)
 s=f'(kicad_sch (version 20231120) (generator "EA03") (uuid "{f.uid("sheet")}") (paper "User" 910 405) (lib_symbols\n'+'\n'.join(f.lib.values())+')\n'+'\n'.join(f.elements).replace('(project "ports"','(project "Lab"')+'\n(sheet_instances (path "/" (page "1"))))\n'
 assert all(len(q)>1 for q in f.links.values())
 emit('Study.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "EA03")\n'+'\n'.join(f.lib.values()).replace('"Study:','"')+')\n')
 emit('sym-lib-table',(D/'ce2/sym-lib-table').read_bytes())
 emit('Lab.kicad_sch',s);record('Lab.kicad_pro',dict(meta=dict(filename='Lab.kicad_pro',version=1)))
 native(run+'_net',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce3/Lab.net','ce3/Lab.kicad_sch'))
 native(run+'_erc',linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o','ce3/lab_erc.json','ce3/Lab.kicad_sch'),ok=(0,5))
 nn=netdict(load(B/'Lab.net'));target={(r,p):k for k,g in f.links.items()for r,p in g}
 st=Counter(t['type'] for h in obj('ce3/lab_erc.json')['sheets']for t in h['violations'])
 print(len(f.ports),len(target),len(f.links),st)
 assert {k:t.lstrip('/')for k,t in nn.items() if k in target}==target
 record('lab.json',dict(links=f.links,parts=f.ports,balls=lut,erc=st))
if __name__=='__main__':build()

