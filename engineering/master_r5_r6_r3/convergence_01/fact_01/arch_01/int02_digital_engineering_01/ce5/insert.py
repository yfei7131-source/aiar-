"""Isolated EA05 network. Mount options P and A are exclusive on bench. No route to main loads."""
from basis import *
sys.path.append('ce2')
import fixture as f
f.ns=uuid.uuid5(f.ns,version+"limit")
part=f.part;note=f.note;rc=f.passive
def plan():
 note(12,12,'EA05    /    SERIES INTERPOSER   •   DIGITAL FIT ONLY    /    NOT FOR FAB',3)
 note(12,23,'Substitute for S101, 201, 301 and 401 only. Land to tip. Feedthrough capacitors stay upstream. Break after resistor. Added body has no verified parasitic limit.',1.8)
 for j,t in enumerate(slots,1):
  x=36+(j-1)*222
  note(x-23,36,t+'   /    option T',2.0)
  part(x,53,'J'+str(j),'Bracket','S'+str(j)+'01 replacement','IN OUT',['LAND_'+t,'TIP_'+t])
  rc(x+64,53,'R'+str(j),'470','LAND_'+t,'DROP_'+t)
  part(x+128,53,'S'+str(j),'Contact','0.1us make','B LAND',['DROP_'+t,'TIP_'+t])
 note(12,77,'470 ohm ±1% external series trial. Same probes and stress waveforms as Sentinel. No product BOM change. Must not rely on uncontrolled pin resistance.',1.6)
def build(tag='limit'):
 check();plan()
 assert all(len(g)>1 for g in f.links.values()),[k for k,u in f.links.items() if len(u)<2]
 sch=f'(kicad_sch (version 20231120) (generator "EA05") (uuid "{f.uid("sheet")}") (paper "User" 905 100) (lib_symbols\n'+'\n'.join(f.lib.values())+')\n'+'\n'.join(f.elements).replace('(project "ports"','(project "Limit"')+'\n(sheet_instances (path "/" (page "1"))))\n'
 emit('Limit.kicad_sch',sch.replace('"Study:','"Limit:'));record('Limit.kicad_pro',dict(meta=dict(filename='Limit.kicad_pro',version=1)))
 emit('sym-lib-table','(sym_lib_table (version 7) (lib (name "Sentinel")(type "KiCad")(uri "${KIPRJMOD}/Sentinel.kicad_sym")(options "")(descr "")) (lib (name "Limit")(type "KiCad")(uri "${KIPRJMOD}/Limit.kicad_sym")(options "")(descr "")))')
 emit('Limit.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "EA05")\n'+'\n'.join(f.lib.values()).replace('"Study:','"')+')\n')
 native(tag+'net',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce5/Limit.net','ce5/Limit.kicad_sch'))
 native(tag+'erc',linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o','ce5/limiterc.json','ce5/Limit.kicad_sch'),(0,5))
 r=readnet();assert all(p['pins']==r[x]['pins'] and p['value']==r[x]['value']for x,p in f.ports.items())
 record('limit.json',r);print(len(r),len(f.links),sum(len(x) for x in f.links.values()),Counter(t['type']for h in obj('ce5/limiterc.json')['sheets']for t in h['violations']))
def readnet():
 s=load(B/'Limit.kicad_sch');n=load(B/'Limit.net');w=netdict(n)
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
