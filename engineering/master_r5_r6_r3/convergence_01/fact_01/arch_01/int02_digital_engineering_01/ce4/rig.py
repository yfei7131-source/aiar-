"""Isolated EA04 network. Mount options P and A are exclusive on bench. No route to main loads."""
from ea import *
sys.path.append('ce2')
import fixture as f
f.ns=uuid.uuid5(f.ns,version)
part=f.part;note=f.note;rc=f.passive
def plan():
 note(14,12,'ZYD HALO      /     04      •      DUAL RELEASE       /      ISOLATED DIGITAL STUDY      •      NOT FOR FAB',3.5)
 note(14,21,'01   /   PACK-142 monitors.   P = fit both 499 Ω, omit A.   A = fit 75 Ω and sense servo, omit P.   Neither option feeds the host.   Cpar before all barriers is included.',1.9)
 for j,t in enumerate(slots):
  x=38+222*j;n=(j+1)*100
  ref=lambda s,k:s+str(n+k)
  a=lambda k:k+'_'+t
  def R(col,y,s,k,v,p,z):rc(x+55*col,y,ref(s,k),v,p,z)
  note(x-24,34,t+'    /    '+['Base     •     4.20 V','Removable     •     4.35 V'][j%2],2)
  part(x,48,ref('J',1),'Cell','OCV + DCIR','POS NEG',[a('B'),'G'])
  part(x+55,48,ref('S',1),'Contact','Detachable' if j%2 else 'Base','B LAND',[a('B'),a('TIP')])
  R(2,48,'C',1,'8p',a('TIP'),'G');R(3,48,'R',4,'100Meg',a('TIP'),'G')
  R(0,67,'R',1,'499',a('TIP'),a('MID'));R(1,67,'R',2,'499',a('MID'),a('JCT'))
  R(2,67,'R',3,'75',a('TIP'),a('SNS'))
  part(x+165,67,ref('U',1),'Servo','A only / 450mV','IP IM OUT RET',[a('TIP'),a('SNS'),a('JCT'),'G'])
  part(x,86,ref('S',2),'Break','Bilateral','IN OUT',[a('JCT'),a('ISO')])
  R(1,86,'D',1,'D1trial',a('ISO'),a('REV'));R(2,86,'D',2,'D2trial',a('REV'),'RAW')
  note(x-25,103,'Break and contact driven by independent fault schedule. G is the power bench return.',1.25)
  note(x-25,255,t+'    /    '+['4.20 V     BQ29700','4.35 V     BQ29703'][j%2]+'    •    SOA HOLD',2)
  part(x,272,ref('J',2),'Pack','Cell port','POS NEG',[a('P'),a('N')])
  part(x+55,272,ref('U',2),'PCM','BQ2970'+str(3*(j%2)),'NC CO DO VSS BAT VM',[None,a('CH'),a('DS'),a('N'),a('BP'),a('VM')])
  part(x+110,272,ref('Q',1),'Pair','CSD85301Q2','S1 G1 D1 S2 G2 D2',['Z',a('CH'),a('F'),a('N'),a('DS'),a('F')])
  R(3,272,'R',5,'330',a('P'),a('BP'));R(0,291,'C',2,'100n',a('BP'),a('N'));R(1,291,'R',6,'2.2k',a('VM'),'Z')
  part(x+110,291,ref('S',3),'Link','NO pre','P B ON',[a('P'),a('PR'),a('PRE')])
  R(3,291,'R',7,'560',a('PR'),a('M'))
  R(0,310,'R',8,'560',a('M'),a('BAT'))
  part(x+55,310,ref('S',4),'Link','NO match','P B ON',[a('P'),a('BAT'),a('MATCH')])
  part(x+110,310,ref('S',5),'Link','NO input A','P B ON',['VBUS',a('PATH'),a('OK')])
  part(x+165,310,ref('S',6),'Link','NO input B','P B ON',[a('PATH'),a('DC'),a('VETO')])
  part(x,334,ref('U',3),'LTC4126','DC only','NTC EN PBEN VSEL ACPR CHRG ACIN BAT ST2 ST1 VCC OUT EP',[a('TS'),'Z',None,a('BAT') if j%2 else 'Z',None,None,'Z',a('BAT'),None,None,a('DC'),a('OUT'),'Z'])
  R(1,330,'C',3,'1u',a('BAT'),'Z');R(2,330,'C',4,'2.2u',a('OUT'),'Z');R(3,330,'C',5,'2.2u',a('DC'),'Z')
  R(1,348,'R',9,'10k',a('DC'),a('TS'));R(2,348,'R',10,'10k',a('TS'),a('TR'))
  part(x+165,348,ref('J',3),'Return','TS1 Kelvin','TR Z',[a('TR'),'Z'])
  R(0,367,'R',11,'10k','AUX',a('NT'));R(1,367,'R',12,'10k',a('NT'),a('TR2'))
  part(x+110,367,ref('J',4),'Return','TS2 Kelvin','TR Z',[a('TR2'),'Z'])
  part(x,390,ref('U',4),'Sequence','Independent sequencer','P BAT DC Z PRE MATCH OK AUX',[a('P'),a('BAT'),a('DC'),'Z',a('PRE'),a('MATCH'),a('OK'),'AUX'])
  part(x+75,390,ref('U',5),'Window','Independent thermal veto','NT TR RES VETO Z AUX',[a('NT'),a('TR2'),a('N'),a('VETO'),'Z','AUX'])
  R(3,388,'R',13,'100k',a('DC'),'Z')
 note(15,120,'02   /   Local supervision only. Two independent vetoes, no retained software permission. The probe draws a bounded diagnostic load, not an application supply.',1.85)
 for j,(val,z)in enumerate([('47u','RAW'),('47u','RAW'),('1u','RAW'),('100n','RAW'),('2.2u','V18'),('100n','V18'),('100n','V18')]):rc(38+55*j,134,'C'+str(j+1),val,z,'G')
 part(425,134,'U1','TPS7A02','DBV 1V8','IN GND EN NC OUT',['RAW','G','RAW',None,'V18'])
 part(490,134,'U2','TPS3840PL','2V5 trial','nRST VDD GND MR CT',['PG','RAW','G','RAW',None])
 part(555,134,'U3','TPS3431','200ms nominal','VDD CWD EN GND SET1 WDI WDO ENOUT',['RAW','WDSET','PG','G','RAW','HEART','WD','READY'])
 for j,k in enumerate(['WDSET','WD','READY']):rc(620+59*j,134,'R'+str(j+1),'10k'if not j else '100k','RAW',k)
 for j,(val,u,z) in enumerate([('365k','V18','HOT'),('100k','HOT','G'),('100k','V18','OPEN'),('400k','OPEN','G')]):rc(38+j*55,156,'R'+str(4+j),val,u,z)
 for j,t in enumerate('RL'):
  x=38+232*j
  rc(x,178,'R'+str(8+2*j),'24.9k','V18','SK'+t);rc(x+56,178,'R'+str(9+2*j),'10k','SK'+t,'G')
  part(x+117,178,'U'+str(4+j),'TLV7032','Open + hot / '+t,'OA A- A+ VEE B+ B- OB VCC',['H'+t,'HOT','SK'+t,'G','OPEN','SK'+t,'O'+t,'V18'])
 part(521,178,'U6','Local','Latched test request','VDD GND PG READY BEAT ENA WET REQ',['V18','G','PG','READY','HEART','AEN','WET','REQ'])
 part(603,178,'U7','Cut','Dominant reset latch','VDD GND HR OR HL OL WD PG WET REQ ENB',['RAW','G','HR','OR','HL','OL','WD','PG','WET','REQ','BEN'])
 part(689,178,'S1','Link','Break A','P B ON',['V18','JOIN','AEN'])
 part(750,178,'S2','Link','Break B','P B ON',['JOIN','PROBE','BEN'])
 part(812,178,'J1','Probe','Test + wet input','D G W',['PROBE','G','WET'])
 rc(689,199,'C8','100n','PROBE','G');rc(750,199,'R12','10k','PROBE','G');rc(812,199,'R13','8.2k','PROBE','G')
 note(14,221,'03   /   Separate DC charging study. Z is charger return. N floats on PCM trip. Local TS and second window each require their own pack thermistor and dedicated return.',1.9)
 part(42,235,'J2','DC','Bench 5V + isolated logic','USB AUX GND',['VBUS','AUX','Z'])
 note(115,236,'S3 closes through two resistors before S4. Both input breaks remain open until hardware proof. EN disables only the integrated buck. No charge enable assumed. ACIN to Z.',1.5)
 note(14,412,'Ports are analytical functions. No physical interconnection, no production parts, no acquisition. See rig.json for actual netlist binding and study assumptions.',1.6)
def build(tag='rig'):
 check();plan()
 assert all(len(g)>1 for g in f.links.values()),[k for k,u in f.links.items() if len(u)<2]
 sch=f'(kicad_sch (version 20231120) (generator "EA04") (uuid "{f.uid("sheet")}") (paper "User" 905 426) (lib_symbols\n'+'\n'.join(f.lib.values())+')\n'+'\n'.join(f.elements).replace('(project "ports"','(project "Rig"')+'\n(sheet_instances (path "/" (page "1"))))\n'
 emit('Rig.kicad_sch',sch);record('Rig.kicad_pro',dict(meta=dict(filename='Rig.kicad_pro',version=1)))
 emit('Study.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "EA04")\n'+'\n'.join(f.lib.values()).replace('"Study:','"')+')\n');emit('sym-lib-table',(D/'ce2/sym-lib-table').read_bytes())
 native(tag+'net',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce4/Rig.net','ce4/Rig.kicad_sch'))
 native(tag+'erc',linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o','ce4/rigerc.json','ce4/Rig.kicad_sch'),(0,5))
 r=readnet();assert all(p['pins']==r[x]['pins'] and p['value']==r[x]['value']for x,p in f.ports.items())
 record('rig.json',r);print(len(r),len(f.links),sum(len(x) for x in f.links.values()),Counter(t['type']for h in obj('ce4/rigerc.json')['sheets']for t in h['violations']))
def readnet():
 s=load(B/'Rig.kicad_sch');n=load(B/'Rig.net');w=netdict(n)
 a={props(g)['Reference']:g for g in many(s,'symbol')}
 r={}
 for z in many(many(n,'components')[0],'comp'):
  k=v(z,'ref');g=a[k];assert v(z,'value')==props(g)['Value']
  pins=[]
  for j in range(len(many(g,'pin'))):
   name=w.get((k,str(j+1)),'')
   pins.append(name[1:] if name.startswith('/') else None)
  r[k]=dict(pins=pins,kind=v(g,'lib_id').split(':')[1],value=v(z,'value'),uuid=v(g,'uuid'))
 assert len(a)==len(r)
 return r
if __name__=='__main__':build()

