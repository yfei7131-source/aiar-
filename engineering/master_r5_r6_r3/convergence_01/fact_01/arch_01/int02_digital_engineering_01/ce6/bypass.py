"""Proposed bypass network only. Harness port numbers refer to test ports, never production pin numbers."""
from basis import *
sys.path.append('ce2')
import fixture as f
f.ns=uuid.uuid5(f.ns,version+'Rails')
def plan():
 f.note(12,12,'CR06   /   DECOUPLING  •  11 LOCAL REQUIREMENTS   /   ISOLATED TEST PORTS   /   NOT FOR FAB',2.6)
 f.note(12,24,'Each row is a separate local port. Names scoped per load. BAT returns through isolated match proof, never attach a discharged capacitor to a live cell.',1.6)
 for i,a in enumerate(rows('ce6/caps.csv')):
  x=40+168*(i//4);y=50+39*(i%4);pin=a['function']+'.'+a['pad'];n='P'+a['board']+'_'+a['net']+'_'+a['id'];rt='RET_'+a['id']
  f.note(x-26,y-10,'PCB'+a['board']+'    '+pin+'    '+a['net']+'    local GND',1.65)
  f.part(x,y,'J'+str(i+1),'Probe','LOAD '+pin,'RAIL RTN',[n,rt])
  f.passive(x+76,y,a['id'],a['isolated_nominal'],n,rt)
 f.note(350,158,'C101 is AFTER L1. Compare U4 1uH validated matrix.',1.6)
 f.note(350,169,'C102 / C103 require drift and ESR proof.',1.6)
 f.note(350,180,'C104-C111 require precharge and reverse isolation.',1.6)
def build(tag='bypass'):
 check();plan()
 assert all(len(g)>1 for g in f.links.values()),[k for k,u in f.links.items() if len(u)<2]
 sch=f'(kicad_sch (version 20231120) (generator "CR06") (uuid "{f.uid("sheet")}") (paper "User" 537 202) (lib_symbols\n'+'\n'.join(f.lib.values())+')\n'+'\n'.join(f.elements).replace('(project "ports"','(project "Bypass"')+'\n(sheet_instances (path "/" (page "1"))))\n'
 emit('Bypass.kicad_sch',sch.replace('"Study:','"Bypass:'));record('Bypass.kicad_pro',dict(meta=dict(filename='Bypass.kicad_pro',version=1)))
 emit('sym-lib-table','(sym_lib_table (version 7) (lib (name "Bypass")(type "KiCad")(uri "${KIPRJMOD}/Bypass.kicad_sym")(options "")(descr "")))')
 emit('Bypass.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "CR06")\n'+'\n'.join(f.lib.values()).replace('"Study:','"')+')\n')
 native(tag+'net',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce6/Bypass.net','ce6/Bypass.kicad_sch'))
 native(tag+'erc',linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o','ce6/bypasserc.json','ce6/Bypass.kicad_sch'),(0,5))
 r=readnet();assert all(p['pins']==r[x]['pins'] and p['value']==r[x]['value']for x,p in f.ports.items())
 record('bypass.json',r);print(len(r),len(f.links),sum(len(x) for x in f.links.values()),Counter(t['type']for h in obj('ce6/bypasserc.json')['sheets']for t in h['violations']))
def readnet():
 s=load(B/'Bypass.kicad_sch');n=load(B/'Bypass.net');w=netdict(n)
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
