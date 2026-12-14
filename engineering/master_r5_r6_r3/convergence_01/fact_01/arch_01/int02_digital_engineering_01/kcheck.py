from ktools import *
stage=sys.argv[1]
assert stage in ['pre','post']
(D/'checks').mkdir(exist_ok=True)
for i in range(1,4):
 s=rel(board(i,'kicad_sch'));b=rel(board(i))
 name=stage+str(i)
 net='delivery/'+name+'.net' if stage=='pre' else str(Path(s).with_suffix('.net')).replace('\\','/')
 run(name+'_net',ki('sch','export','netlist','--format','kicadsexpr','-o',net,s))
 assert (D/net).stat().st_size>1000
 for kind,test,file,extra in [('sch','erc',s,[]),('pcb','drc',b,['--schematic-parity','--all-track-errors'])]:
  n='checks/'+name+'_'+test+'.json'
  r=run(name+'_'+test,ki(kind,test,'--format','json','--severity-all',*extra,'--exit-code-violations','-o',n,file),ok=(0,5))
  a=obj(n);print({k:len(v) for k,v in a.items() if isinstance(v,list)})
