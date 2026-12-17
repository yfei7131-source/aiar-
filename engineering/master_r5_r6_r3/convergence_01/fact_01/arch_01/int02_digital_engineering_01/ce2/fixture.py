"""One isolated analysis sheet. Native KiCad symbols with numbered ports. No PCB project or orderable parts."""
import core
from geo import *
from core import *
ns=uuid.UUID('da5f9467-1d52-45c0-9c3b-5e8a7c842816')
def uid(s):return str(uuid.uuid5(ns,s))
lib={};elements=[];ports={};links={}
fx='(effects (font (size 1.016 1.016)))'
def note(x,y,s,h=1.45):
 elements.append(f'(text "{s}" (exclude_from_sim no) (at {x} {y} 0) (effects (font (size {h} {h})) (justify left bottom)) (uuid "{uid(s+str(x)+str(y))}"))')
def part(x,y,ref,kind,val,names,nets):
 x=round(round(x/1.27)*1.27,3);y=round(round(y/1.27)*1.27,3)
 names=names.split()
 assert len(names)==len(nets) and ref not in ports
 height=math.ceil(len(names)/2)
 half=max(2.54,height*1.27)
 pr=''.join(f'(property "{a}" "{b}" (at 0 {d} 0) {fx})' for a,b,d in [('Reference',re.match('[A-Z]+',ref)[0],half+2),('Value',kind,-half-2)])
 pins='';w='';stub=''
 for j,(name,net) in enumerate(zip(names,nets)):
  left=j<height;side=-1 if left else 1
  off=round((height-1)*1.27-j%height*2.54,4);num=j+1
  pins+=f'(pin passive line (at {side*10.16} {off} {0 if left else 180}) (length 2.54) (name "{name}" {fx}) (number "{num}" {fx}))\n'
  stub+=f'(pin "{num}" (uuid "{uid(ref+"p"+str(num))}"))'
  x0=x+side*10.16;x1=x+side*15.24;y0=y-off;id0=ref+'_'+str(num)
  if not net:
   w+=f'(no_connect (at {x0:g} {y0:g}) (uuid "{uid("nc"+id0)}"))\n';continue
  w+=f'(wire (pts (xy {x0:g} {y0:g}) (xy {x1:g} {y0:g})) (stroke (width 0) (type default)) (uuid "{uid("w"+id0)}"))\n'
  w+=f'(label "{net}" (at {x1:g} {y0:g} {180 if left else 0}) (effects (font (size 1.016 1.016)) (justify {"right" if left else "left"} bottom)) (uuid "{uid("n"+id0)}"))\n'
  links.setdefault(net,[]).append([ref,str(num)])
 t=f'''(symbol "Study:{kind}" (in_bom no) (on_board yes) {pr}
 (symbol "{kind}_0_1" (rectangle (start -7.62 {half}) (end 7.62 {-half}) (stroke (width 0.254) (type default)) (fill (type background))))
 (symbol "{kind}_1_1" {pins}))'''
 assert lib.setdefault(kind,t)==t
 props0=''.join(f'(property "{a}" "{b}" (at {x} {y+d} 0) {fx})' for a,b,d in [('Reference',ref,-half-2),('Value',val,half+2)])
 elements.append(f'''(symbol (lib_id "Study:{kind}") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom no) (on_board yes) (dnp no)
 (uuid "{uid(ref)}") {props0} {stub}
 (instances (project "ports" (path "/{uid('sheet')}" (reference "{ref}") (unit 1)))))\n'''+w)
 ports[ref]=dict(kind=kind,value=val,pins=nets)
def passive(x,y,ref,val,a,b):
 kind={'C':'C','R':'R','D':'Rectifier'}[ref[0]]
 part(x,y,ref,kind,val,'A K' if ref[0]=='D' else 'A B',[a,b])
def build():
 check()
 note(15,12,'CE02   /   Isolated design checks     •     NOT FOR FAB     •     No host, no image capture, no battery connection',2.6)
 note(15,20,'C2     /     Compare low-current set ports, charger return and independent protection. Device references follow the partial layout. U10 and U25 remain on hold.',1.65)
 p=obj('NATIVE.json')['parts']
 for i,(k,r) in enumerate(obj('ce2/slots.json')['slots'].items()):
  x=50+135*i
  def fitted(y,field,kind,names):
   name=r[field];row=p[name];n=row['nets'];ref=row['ref'];val=row['part']
   part(x,y,ref,kind,val+(' HOLD' if field=='protector' and r['hold'] else ''),names,[n[str(j+1)] for j in range(len(n))])
  note(x-28,31,f"{k}     {r['programmed_V']:.2f} V     /     {r['CC_mA'][1]:.2f} mA nominal",1.9)
  fitted(48,'charger','BQ25170','IN ISET TS GND STAT PG VSET OUT EP')
  for j,(nm,net,vv) in enumerate([('I','ISET',r['ISET_ohm']),('V','VSET',r['VSET_ohm'])]):
   passive(x+62,42+12*j,f'R{10*i+j+1}',f'{vv/1000:g}k',net+'_'+k,'GND')
  passive(x,70,f'R{10*i+3}','1k study','ISET_'+k,'RC_'+k)
  passive(x+62,70,f'C{10*i+1}','10n study','RC_'+k,'GND')
  fitted(93,'protector','BQ2970x','NC COUT DOUT VSS BAT VM')
  fitted(93+28,'FET','CSD85301','S1 G1 D2 S2 G2 D1')
  cellneg='BAT_'+k+'_N';plus='VBAT_SW_'+k
  passive(x+62,86,f'R{10*i+4}','330',plus,'BQ_BAT_'+k)
  passive(x+62,99,f'C{10*i+2}','100n','BQ_BAT_'+k,cellneg)
  passive(x+62,112,f'R{10*i+5}','2k2','BQ_VM_'+k,'GND')
  part(x+62,129,'J'+str(i+1),'CellPorts','Pack return unresolved','POS NEG TS',[plus,cellneg,'NTC_'+k])
 note(15,145,'Each NTC port has no proven return. BAT_N must not be bridged to ground. The 1k + 10n series branch is an AC hypothesis only. See c2/iset4.cir and c2/protect4.cir.')
 note(15,159,'C1     /     Passive precharge counterexample     •     Separate port names     •     See c2/passive.cir for voltage steps and switched 30 mW load',1.9)
 part(43,188,'J5','ColdSource','OCV input ports','RB RR LB LR RET',['S0','S1','S2','S3','RET'])
 for i in range(4):
  passive(110,173+12*i,'R'+str(51+i),'560','S'+str(i),'A'+str(i))
  passive(179,173+12*i,'D'+str(i+1),'blocking model','A'+str(i),'BUF')
 passive(247,181,'C50','262u','BUF','RET')
 passive(247,199,'R50','1Meg','BUF','RET')
 part(314,188,'J6','LoadPort','Bus monitor / load','BUS RET',['BUF','RET'])
 part(430,188,'J7','USBPort','IN test boundary','IN RET',['VBUS_5V','GND'])
 note(15,228,'C3     /     Board-side observation only. Test points represent the breakout. No target pin or mirror assignment. DET on 5 cannot establish a recessed seventh contact.',1.9)
 for j,side in enumerate('LR'):
  n=p[f'PCB{2+j}:J_POGO_{side}']['nets']
  for m in range(2):
   part(47+136*j+66*m,250,f'J{10+2*j+m}','PogoTest',side+(' probe' if m else ' board'),'5V CELL_P CELL_N TS DET WET GND1 GND2',[side+'_'+v for v in n.values()])
 for j in range(2):
  part(360+88*j,250,f'J{20+j}','CameraMonitor',['Host observation','FPC boundary only'][j],'PCLK VSYNC HREF SDA SCL SENSE',['CAM_PCLK','CAM_VSYNC','CAM_HREF','I2C1_SDA','I2C1_SCL','PRIVACY_LED_SENSE'])
 note(15,271,'No camera rails, data bus, sensor clocks or acquisition. No virtual source flags. Bench symbols are passive test ports. Only the three native board projects define the assembly.')
 s=f'(kicad_sch (version 20231120) (generator "CE02") (uuid "{uid("sheet")}") (paper "A2") (lib_symbols\n'+'\n'.join(lib.values())+')\n'+'\n'.join(elements)+'\n(sheet_instances (path "/" (page "1"))))\n'
 assert all(len(v)>1 for v in links.values()),[k for k,u in links.items() if len(u)<2]
 out('ce2/Study.kicad_sym','(kicad_symbol_lib (version 20231120) (generator "CE02")\n'+'\n'.join(lib.values()).replace('"Study:','"')+')\n')
 out('ce2/sym-lib-table','(sym_lib_table (version 7) (lib (name "Study")(type "KiCad")(uri "${KIPRJMOD}/Study.kicad_sym")(options "")(descr "Bench only, no PCB or manufacturing authority")))\n')
 out('ce2/ports.kicad_sch',s);record('port_graph.json',dict(ports=ports,links=links))
 native('grid_net',linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o','ce2/ports.net','ce2/ports.kicad_sch'))
 native('grid_erc',linux('kicad-cli','sch','erc','--format','json','--severity-all','--exit-code-violations','-o','ce2/ki/grid.json','ce2/ports.kicad_sch'),ok=(0,5))
 print(len(ports),len(links),Counter(t['type'] for h in obj('ce2/ki/grid.json')['sheets'] for t in h['violations']))
if __name__=='__main__':build()
