from basis import *
def reports(stage):
 check()
 for i in (1,2,3):
  f=rel(board(i,'kicad_sch'));net=board(i,'net')
  if stage=='post':
   old=netdict(load(net))
   native('net%d'%i,linux('kicad-cli','sch','export','netlist','--format','kicadsexpr','-o',rel(net),f))
   assert old==netdict(load(net))
  for k in ('erc','drc'):
   tag=stage+k+str(i);opts=['sch','erc'] if k=='erc' else ['pcb','drc','--schematic-parity','--all-track-errors']
   native(tag,linux('kicad-cli',*opts,'--format','json','--severity-all','--exit-code-violations','-o','ce5/'+tag+'.json',f if k=='erc'else rel(board(i))),ok=(0,5))
   a=obj('ce5/'+tag+'.json');print(i,Counter(x['type']for h in a.get('sheets',[a])for x in h['violations']),len(a.get('unconnected_items',[])),len(a.get('schematic_parity',[])))

if __name__=='__main__':reports(sys.argv[1])
