"""Isolated EA04 network. Mount options P and A are exclusive on bench. No route to main loads."""
from ea import *
sys.path.append('ce2')
import fixture as f
f.ns=uuid.uuid5(f.ns,version+'veto')
part=f.part;note=f.note;rc=f.passive
def plan():
 note(15,226,'04   /   Isolated DC veto change. TS1 pull switches from AUX proof to DC tracking. NO gate latched until a fresh proof. Study only. NOT FOR FAB.',2.4)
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
  part(x+55,310,ref('S',4),'Link','NO match','P B ON',[a('P'),a('BAT'),a('MATCH')])
  part(x+110,310,ref('S',5),'Link','NO input A','P B ON',['VBUS',a('PATH'),a('OK')])
  part(x+165,310,ref('S',6),'Link','NO input B','P B ON',[a('PATH'),a('DC'),a('VETO')])
  part(x,334,ref('U',3),'LTC4126','DC only','NTC EN PBEN VSEL ACPR CHRG ACIN BAT ST2 ST1 VCC OUT EP',[a('TS'),'Z',None,a('BAT') if j%2 else 'Z',None,None,'Z',a('BAT'),None,None,a('DC'),a('OUT'),'Z'])
  R(1,330,'C',3,'1u',a('BAT'),'Z');R(2,330,'C',4,'2.2u',a('OUT'),'Z');R(3,330,'C',5,'2.2u',a('DC'),'Z')
  R(1,348,'R',9,'10k',a('BIAS'),a('TS'));R(2,348,'R',10,'10k',a('TS'),a('TR'))
  part(x+165,348,ref('J',3),'Return','TS1 Kelvin','TR Z',[a('TR'),'Z'])
  R(0,367,'R',11,'10k','AUX',a('NT'));R(1,367,'R',12,'10k',a('NT'),a('TR2'))
  part(x+110,367,ref('J',4),'Return','TS2 Kelvin','TR Z',[a('TR2'),'Z'])
  part(x,390,ref('U',4),'Sequence','Independent sequencer','P BAT DC Z PRE MATCH OK AUX',[a('P'),a('BAT'),a('DC'),'Z',a('PRE'),a('MATCH'),a('OK'),'AUX'])
  part(x+75,390,ref('U',5),'Veto','Dual window latch','NT TR RES VETO Z AUX TS DC BIAS',[a('NT'),a('TR2'),a('N'),a('VETO'),'Z','AUX',a('TS'),a('DC'),a('BIAS')])
  R(3,388,'R',13,'100k',a('DC'),'Z')
def build(tag='veto'):
 check();plan()
 assert all(len(g)>1 for g in f.links.values()),[k for k,u in f.links.items() if len(u)<2]
 sch=f'(kicad_sch (version 20231120) (generator "EA04") (uuid "{f.uid("sheet")}") (paper "User" 905 426) (lib_symbols\n'+'\n'.join(f.lib.values())+')\n'+'\n'.join(f.elements).replace('(project "ports"','(project "Veto"')+'\n(sheet_instances (path "/" (page "1"))))\n'
 emit('Veto.kicad_sch',sch.replace('"Study:','"Veto:'));record('Veto.kicad_pro',dict(meta=dict(filename='Veto.kicad_pro',version=1)))
 emit('sym-lib-table','(sym_lib_table (version 7) (lib (name "Study")(type "KiCad")(uri "${KIPRJMOD}/Study.kicad_sym")(options "")(descr "")) (lib (name "Veto")(type "KiCad")(uri "${KIPRJMOD}/Veto.kicad_sym")(options "")(descr "")))')
 emit('Veto.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "EA04")\n'+'\n'.join(f.lib.values()).replace('"Study:','"')+')\n')
 native(tag+'net',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce4/Veto.net','ce4/Veto.kicad_sch'))
 native(tag+'erc',linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o','ce4/vetoerc.json','ce4/Veto.kicad_sch'),(0,5))
 r=readnet();assert all(p['pins']==r[x]['pins'] and p['value']==r[x]['value']for x,p in f.ports.items())
 record('veto.json',r);print(len(r),len(f.links),sum(len(x) for x in f.links.values()),Counter(t['type']for h in obj('ce4/vetoerc.json')['sheets']for t in h['violations']))
def readnet():
 s=load(B/'Veto.kicad_sch');n=load(B/'Veto.net');w=netdict(n)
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

