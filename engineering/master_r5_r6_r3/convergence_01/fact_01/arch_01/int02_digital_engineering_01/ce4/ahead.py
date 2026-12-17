"""Isolated EA04 network. Mount options P and A are exclusive on bench. No route to main loads."""
from ea import *
sys.path.append('ce2')
import fixture as f
f.ns=uuid.uuid5(f.ns,version+"ahead")
part=f.part;note=f.note;rc=f.passive
def plan():
 note(14,12,'ZYD HALO      /     04      •      DUAL RELEASE       /      ISOLATED DIGITAL STUDY      •      NOT FOR FAB',3.5)
 note(14,21,'01   /   PACK-142 monitors.   H study.  Both 499 Ω on protected pack ahead of make.   Contact and 80 pF downstream.   Never feeds host.   Compare Ahead.net.',1.9)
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
  note(x-25,103,'Break and contact driven by independent fault schedule. G is the power bench return.',1.25)
 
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

def build(tag='ahead'):
 check();plan()
 assert all(len(g)>1 for g in f.links.values()),[k for k,u in f.links.items() if len(u)<2]
 sch=f'(kicad_sch (version 20231120) (generator "EA04") (uuid "{f.uid("sheet")}") (paper "User" 905 426) (lib_symbols\n'+'\n'.join(f.lib.values())+')\n'+'\n'.join(f.elements).replace('(project "ports"','(project "Ahead"')+'\n(sheet_instances (path "/" (page "1"))))\n'
 emit('Ahead.kicad_sch',sch);record('Ahead.kicad_pro',dict(meta=dict(filename='Ahead.kicad_pro',version=1)))

 native(tag+'net',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce4/Ahead.net','ce4/Ahead.kicad_sch'))
 native(tag+'erc',linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o','ce4/aheaderc.json','ce4/Ahead.kicad_sch'),(0,5))
 r=readnet();assert all(p['pins']==r[x]['pins'] and p['value']==r[x]['value']for x,p in f.ports.items())
 record('ahead.json',r);print(len(r),len(f.links),sum(len(x) for x in f.links.values()),Counter(t['type']for h in obj('ce4/aheaderc.json')['sheets']for t in h['violations']))
def readnet():
 s=load(B/'Ahead.kicad_sch');n=load(B/'Ahead.net');w=netdict(n)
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

