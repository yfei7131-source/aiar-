"""Isolated EA05 network. Mount options P and A are exclusive on bench. No route to main loads."""
from basis import *
sys.path.append('ce2')
import fixture as f
f.ns=uuid.uuid5(f.ns,version+"sentinel")
part=f.part;note=f.note;rc=f.passive
def plan():
 note(14,12,'ZYD HALO      /     05      •      DUAL RELEASE       /      ISOLATED DIGITAL STUDY      •      NOT FOR FAB',3.5)
 note(14,21,'01   /   PACK-142 monitors.   H study.  Both 499 Ω on protected pack ahead of make.   Contact and 80 pF downstream.   Never feeds host.   Measure cell current upstream.',1.9)
 for j,t in enumerate(slots):
  x=38+222*j;n=(j+1)*100
  ref=lambda s,k:s+str(n+k)
  a=lambda k:k+'_'+t
  def R(col,y,s,k,v,p,z):rc(x+55*col,y,ref(s,k),v,p,z)
  note(x-24,34,t+'    /    '+['Base     •     4.20 V','Removable     •     4.35 V'][j%2],2)
  part(x,48,ref('J',1),'Cell','OCV + DCIR','POS NEG',[a('B'),'G'])
  part(x+55,48,ref('S',1),'Contact','Detachable' if j%2 else 'Base','B LAND',[a('LAND'),a('TIP')])
  R(2,48,'C',1,'80p',a('TIP'),'G');R(3,48,'R',4,'100Meg',a('TIP'),'G')
  R(0,67,'R',1,'499',a('B'),a('MID'));R(1,67,'R',2,'499',a('MID'),a('LAND'))
  part(x,86,ref('S',2),'Break','Bilateral','IN OUT',[a('TIP'),a('ISO')])
  R(1,86,'D',1,'D1trial',a('ISO'),a('REV'));R(2,86,'D',2,'D2trial',a('REV'),'RAW')
  R(3,86,'C',6,'2p',a('B'),a('LAND'))
  note(x-25,103,'Break and contact driven by independent fault schedule. G is the power bench return.',1.25)
 
 note(15,120,'02   /   Local supervision only. Two independent sentineles, no retained software permission. The probe draws a bounded diagnostic load, not an application supply.',1.85)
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

 rc(36,201,'R14','100k','AEN','G');rc(95,201,'R15','100k','BEN','G')
 part(158,201,'S3','Link','Local inhibit','P B ON',['PROBE','G','KILL'])
 part(229,201,'U8','Stop','Trip mirror','RAW G PG WD BEN AEN KILL',['RAW','G','PG','WD','BEN','AEN','KILL'])
 note(310,201,'C106…406 is a feedthrough stress, not a measured value. S3 is an independent probe clamp. Observe at battery, upstream of all capacitors.',1.6)
 note(15,226,'04   /   Isolated DC sentinel change. TS1 pull switches from AUX proof to DC tracking. NO gate latched until a fresh proof. Study only. NOT FOR FAB.',2.4)
 part(42,235,'J2','DC','Bench 5V + isolated logic','USB AUX GND',['VBUS','AUX','Z'])
 for j,t in enumerate(slots):
  x=38+222*j;n=(j+1)*100
  ref=lambda s,k:s+str(n+k)
  a=lambda k:k+'_'+t
  def R(col,y,s,k,v,p,z):rc(x+55*col,y,ref(s,k),v,p,z)
  note(x-25,255,t+'    /    '+['4.20 V     BQ29700','4.35 V     BQ29703'][j%2]+'    •    SOA HOLD',2)
  part(x,272,ref('J',2),'Pack','Cell port','POS NEG',[a('P'),a('N')])
  part(x+55,272,ref('U',2),'PCM','BQ2970'+str(3*(j%2)),'NC CO DO VSS BAT VM',[None,a('CH'),a('DS'),a('N'),a('BP'),a('VM')])
  part(x+110,272,ref('Q',1),'Pair','CSD85301Q2','S1 G1 D1 S2 G2 D2',['Z',a('CH'),a('F'),a('N'),a('DS'),a('F')])
  R(3,272,'R',5,'330',a('P'),a('BP'));R(0,291,'C',2,'100n',a('BP'),a('N'));R(1,291,'R',6,'2.2k',a('VM'),'Z')
  part(x+110,291,ref('S',3),'Link','NO pre','P B ON',[a('P'),a('PR'),a('PRE')])
  R(3,291,'R',7,'560',a('PR'),a('M'))
  R(0,310,'R',8,'560',a('M'),a('BAT'))
  part(x+55,310,ref('S',4),'Link','NO match','P B ON',[a('P'),a('PAIR'),a('MATCH')])
  part(x+110,310,ref('S',5),'Link','NO input A','P B ON',['VBUS',a('PATH'),a('OK')])
  part(x+165,310,ref('S',6),'Link','NO input B','P B ON',[a('PATH'),a('DC'),a('VETO')])
  part(x,334,ref('U',3),'LTC4126','DC only','NTC EN PBEN VSEL ACPR CHRG ACIN BAT ST2 ST1 VCC OUT EP',[a('TS'),'Z',None,a('BAT') if j%2 else 'Z',None,None,'Z',a('BAT'),None,None,a('DC'),a('OUT'),'Z'])
  R(1,330,'C',3,'1u',a('BAT'),'Z');R(2,330,'C',4,'2.2u',a('OUT'),'Z');R(3,330,'C',5,'2.2u',a('DC'),'Z')
  R(1,348,'R',9,'10k',a('BIAS'),a('TS'));R(2,348,'R',10,'10k',a('TS'),a('TR'))
  part(x+165,348,ref('J',3),'Return','TS1 Kelvin','TR Z',[a('TR'),'Z'])
  R(0,367,'R',11,'10k','AUX',a('NT'));R(1,367,'R',12,'10k',a('NT'),a('TR2'))
  part(x+110,367,ref('J',4),'Return','TS2 Kelvin','TR Z',[a('TR2'),'Z'])
  part(x,390,ref('U',4),'Sequence','Independent sequencer','P BAT DC Z PRE MATCH OK AUX',[a('P'),a('BAT'),a('DC'),'Z',a('PRE'),a('MATCH'),a('OK'),'AUX'])
  part(x+75,390,ref('U',5),'Sentinel','Dual window latch','NT TR RES VETO Z AUX TS DC BIAS',[a('NT'),a('TR2'),a('N'),a('VETO'),'Z','AUX',a('TS'),a('DC'),a('BIAS')])
  R(3,388,'R',13,'100k',a('DC'),'Z')
  part(x,413,ref('S',7),'Link','Series NO','P B ON',[a('PAIR'),a('BAT'),a('ALLOW')])
  part(x+63,413,ref('U',6),'Admit','Fresh match + veto','P BAT VETO AUX Z ALLOW',[a('P'),a('BAT'),a('VETO'),'AUX','Z',a('ALLOW')])
  R(3,412,'R',14,'1Meg',a('ALLOW'),'Z')
 note(15,440,'05   /   Independent BAT barrier. Deny until settled. Revoke on latched temperature fault. Z and G remain on separate test benches. Never couple simulations as product rails.',1.9)
def build(tag='sentinel'):
 check();plan()
 assert all(len(g)>1 for g in f.links.values()),[k for k,u in f.links.items() if len(u)<2]
 sch=f'(kicad_sch (version 20231120) (generator "EA05") (uuid "{f.uid("sheet")}") (paper "User" 905 459) (lib_symbols\n'+'\n'.join(f.lib.values())+')\n'+'\n'.join(f.elements).replace('(project "ports"','(project "Sentinel"')+'\n(sheet_instances (path "/" (page "1"))))\n'
 emit('Sentinel.kicad_sch',sch.replace('"Study:','"Sentinel:'));record('Sentinel.kicad_pro',dict(meta=dict(filename='Sentinel.kicad_pro',version=1)))
 emit('sym-lib-table','(sym_lib_table (version 7) (lib (name "Sentinel")(type "KiCad")(uri "${KIPRJMOD}/Sentinel.kicad_sym")(options "")(descr "")))')
 emit('Sentinel.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "EA05")\n'+'\n'.join(f.lib.values()).replace('"Study:','"')+')\n')
 native(tag+'net',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce5/Sentinel.net','ce5/Sentinel.kicad_sch'))
 native(tag+'erc',linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o','ce5/sentinelerc.json','ce5/Sentinel.kicad_sch'),(0,5))
 r=readnet();assert all(p['pins']==r[x]['pins'] and p['value']==r[x]['value']for x,p in f.ports.items())
 record('sentinel.json',r);print(len(r),len(f.links),sum(len(x) for x in f.links.values()),Counter(t['type']for h in obj('ce5/sentinelerc.json')['sheets']for t in h['violations']))
def readnet():
 s=load(B/'Sentinel.kicad_sch');n=load(B/'Sentinel.net');w=netdict(n)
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
