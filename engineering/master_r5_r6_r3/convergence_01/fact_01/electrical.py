"""Read-only S-expression extraction. A formal symbol witnesses the source revision only."""
from fixed import *
def parse(buf):
 stack=[[]]
 for t in re.findall(r'"(?:[^"\\]|\\.)*"|\(|\)|[^()\s"]+',buf.decode('utf-8-sig')):
  if t=='(':
   a=[];stack[-1].append(a);stack.append(a)
  elif t==')':stack.pop()
  else:stack[-1].append(t[1:-1].replace('\\"','"') if t[0]=='"' else t)
 assert len(stack)==1 and len(stack[0])==1
 return stack[0][0]
def children(a,key):return [b for b in a[1:] if isinstance(b,list) and b and b[0]==key]
def child(a,key):return next(iter(children(a,key)),[])
def v(a,key):
 t=child(a,key)
 return t[1] if len(t)>1 else U
def props(a):return {t[1]:t[2] for t in children(a,'property') if len(t)>2}
def extract(y):
 boards={};trace={};idx={}
 for r in y:
  if r['in_formal_338'] and r['source_path'].endswith('.kicad_pcb'):
   boards[r['board']]=(r['source_commit'],r['source_path'],r['source_blob'])
 assert len(boards)==3
 for pcb,(c,path,h) in sorted(boards.items()):
  def load(suffix):
   b=read(0,c,path.replace('.kicad_pcb',suffix),h if suffix=='.kicad_pcb' else None)
   idx.setdefault(pcb,{})[suffix]=blob(b)
   return parse(b)
  k=load('.kicad_pcb');s=load('.kicad_sch');n=load('.net')
  sym={props(t).get('Reference'):t for t in children(s,'symbol') if child(t,'lib_id')}
  comps={v(t,'ref'):t for t in children(child(n,'components'),'comp')}
  nodes=defaultdict(dict)
  for net in children(child(n,'nets'),'net'):
   for t in children(net,'node'):
    a=nodes[v(t,'ref')];key=v(t,'pin')
    assert key not in a
    a[key]=[v(net,'name'),v(t,'pinfunction'),v(t,'pintype')]
  for fp in children(k,'footprint'):
   prop=props(fp);ref=prop['Reference'];uid=pcb+':'+ref
   assert uid not in trace
   inst=sym.get(ref,[]);comp=comps.get(ref,[])
   lib=child(comp,'libsource');sid=v(inst,'lib_id')
   label=v(lib,'lib')+':'+v(lib,'part') if lib else U
   p=[[pad[1],child(pad,'net')[-1] if child(pad,'net') else U] for pad in children(fp,'pad')]
   cn=nodes.get(ref,{})
   pads={str(i):net for i,net in p if i and net!=U}
   differences=dict(missing_in_netlist=sorted(set(pads)-set(cn)),missing_connected_pad=sorted(set(cn)-set(pads)),different_net=[i for i in sorted(pads.keys() & cn.keys()) if pads[i]!=cn[i][0]])
   values=[prop.get('Value',U),props(inst).get('Value',U),v(comp,'value')]
   land=[fp[1],props(inst).get('Footprint',U),v(comp,'footprint')]
   same=lambda ls:len(set(ls))==1 and U not in ls
   check='MATCH' if same(values) and same(land) and sid==label!=U and not any(differences.values()) else ('NO_SYMBOL_OR_NETLIST' if not comp or not inst else 'CHECK')
   trace[uid]=dict(board_source=pcb,ref=ref,sch_symbol=sid,net_symbol=label,symbol_uuid=v(inst,'uuid'),pcb_uuid=v(fp,'uuid'),values_pcb_sch_net=values,footprint_pcb_sch_net=land,pin_net_function_type=cn or U,pcb_pad_net=p or U,net_differences=differences,crosscheck=check,scope='Only fixed staging source. No proof of as-built or exchanged pin equivalence.')
  print('native files',pcb,len(children(k,'footprint')),len(sym),len(comps),len(nodes))
 assert len(trace)==338,len(trace)
 return trace,idx
if __name__=='__main__':
 t,ix=extract(doc(5)['rows'])
 print(Counter(v['crosscheck'] for v in t.values()))
 print(list(k for k,v in t.items() if v['crosscheck']=='CHECK')[:12])
 print(t['PCB1:R_SHED_V1'])
