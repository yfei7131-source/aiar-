from geo import *
from collections import Counter
def netdict(e):
 a={}
 for q in many(many(e,'nets')[0],'net'):
  for t in many(q,'node'):
   k=(v(t,'ref'),v(t,'pin'));assert k not in a
   a[k]=v(q,'name')
 return a
def pads(e):
 n={x[1]:x[2] for x in many(e,'net')};mp={}
 for r,f in mapf(e).items():
  for t in many(f,'pad'):
   if not t[1]:continue
   key=r,t[1];name=n.get(v(t,'net'),'')
   assert mp.setdefault(key,name)==name
 return mp
def graph(e):
 n={x[1]:x[2] for x in many(e,'net')}
 return Counter((r,t[1],n.get(v(t,'net'),''),v(t,'uuid')) for r,f in mapf(e).items() for t in many(f,'pad') if t[1])
def edges(e):
 return [dict(type=q[0],start=pos(q,'start'),mid=pos(q,'mid'),end=pos(q,'end'))for q in e[1:] if type(q)==list and q[0] in ['gr_arc','gr_line'] and v(q,'layer')=='Edge.Cuts']
def pinsym(x):return {v(p,'number'):(v(p,'name'),p[1]) for a in many(x,'symbol') for p in many(a,'pin')}
def check(i,parts,frames,stats):
 pre='PCB%d'%i;bb=str(i);e=load(board(i));s=load(board(i,'kicad_sch'));f=mapf(e)
 raw0=lambda p:raw('ec/kicad_project/'+p.name)
 b=parse(raw0(board(i)).decode());net=load(board(i,'net'));nn=netdict(net);pd=pads(e)
 assert netdict(parse(raw0(board(i,'net')).decode()))==nn=={k:q for k,q in pd.items() if q}
 p0=D/f'delivery/pre{i}.net';att=D/'checks/netlist_baseline.json'
 if p0.exists():assert nn==netdict(load(p0))
 if att.exists():
  base=obj(att)[bb];assert sha(enc(sorted(nn.items())))==base['node_hash']
  if p0.exists():assert sha(p0.read_bytes())==base['raw_sha256']
 else:assert p0.exists()
 assert graph(e)==graph(b) and edges(b)==edges(e) and len(f)==len(many(e,'footprint'))
 for x in ['setup','layers','general','via','zone','net']:assert many(b,x)==many(e,x)
 for x in ['kicad_pro','kicad_dru']:assert raw0(board(i,x))==board(i,x).read_bytes()
 assert not [q for q in many(b,'segment') if q not in many(e,'segment')]
 a=readback[bb];assert set(a['parts'])==set(f) and sha(board(i).read_bytes())==a['source_sha256']
 comp={v(q,'ref'):q for q in many(many(net,'components')[0],'comp')}
 lp={v(q,'part'):q for q in many(many(net,'libparts')[0],'libpart')}
 sym={props(x)['Reference']:x for x in many(s,'symbol')};local={x[1].split(':')[1]:x for x in many(many(s,'lib_symbols')[0],'symbol')}
 assert set(sym)==set(comp)==set(f)-{r for r in f if r.startswith('H_MK')} and len(sym)==len(many(s,'symbol'))
 assert all(x[2:]==lib[key][2:]for key,x in local.items())
 drills=[];ratio=0;bad=[]
 for r,g in f.items():
  name=pre+':'+r;z=props(g);y=a['parts'][r];ft=g[1];val=z['Value'];lid,pid=ft.split(':')
  assert (D/'ecad/footprints'/(lid+'.pretty')/(pid+'.kicad_mod')).is_file()
  assert y['lib']==ft and y['value']==val
  native=Counter((t[0],t[1],*(round(q,5) for q in t[2:6]))for t in y['pads'])
  direct=Counter((t[1],pd.get((r,t[1]),''),*(round(q,5) for q in world(g,pos(t,'at'))+pos(t,'size'))) for t in many(g,'pad'))
  assert native==direct,(r,native-direct,direct-native)
  ns={k[1]:q for k,q in pd.items() if k[0]==r};fn={}
  if r in sym:
   sch=sym[r];q=comp[r];l=v(sch,'lib_id').split(':')[1]
   assert val==v(q,'value')==props(sch)['Value'] and ft==v(q,'footprint')==props(sch)['Footprint'],name
   fn=pinsym(local[l]);full={v(t,'num'):(v(t,'name'),v(t,'type')) for t in many(many(lp[l],'pins')[0],'pin')}
   assert full==fn and set(ns)==set(fn)==set(t[1] for t in many(sch,'pin')),name
   if name in delta['identity_hold']:assert props(sch)['MPN']==z['MPN']==U
   if name in delta['model_ports']:assert props(sch)['DG_ModelPort']==delta['model_ports'][name]
   if not r[-1].isdigit():bad.append(r)
  for t in many(g,'pad'):
   if one(t,'drill'):drills.append(dict(uid=name,pin=t[1],xy=world(g,pos(t,'at')),angle=(pos(t,'at')+[0])[2],drill=one(t,'drill')))
  paste=[q for q in many(g,'pad') if list(one(q,'layers'))==['F.Paste']]
  if paste:ratio+=len(paste)
  parts[name]=dict(ref=r,part=val,property_mpn=z.get('MPN',U),land=ft,side=v(g,'layer'),at=pos(g,'at'),nets=ns,functions=fn,model=delta['model_ports'].get(name,'-'),apertures=len(paste))
 frames[pre]=dict(thickness=a['thickness'],layers=a['layers'],edges=edges(e),drills=drills,native_sha256=a['source_sha256'])
 reports={}
 for label in ['pre','post']:
  cur='orient' if label=='post' and i<3 and (D/f'checks/orient{i}_drc.json').exists() else ('final' if label=='post' and i<3 else label)
  if label=='post' and (D/f'checks/persist{i}_drc.json').exists():cur='persist'
  dr=obj('checks/'+cur+bb+'_drc.json');er=obj('checks/'+label+bb+'_erc.json')
  errs=[t for x in er['sheets'] for t in x['violations']]
  reports[label]=dict(drc=Counter(t['type'] for t in dr['violations']),unconnected=len(dr['unconnected_items']),parity=len(dr['schematic_parity']),erc=Counter(t['type']for t in errs),drc_errors_excluding_unconnected=sum(t['severity']=='error'for t in dr['violations']),erc_rc=obj('log/'+label+bb+'_erc.json')['rc'],drc_rc=obj('log/'+cur+bb+'_drc.json')['rc'])
 assert reports['post']['parity']==0
 stats[pre]=dict(footprints=len(f),symbols=len(sym),total_nets=len(many(e,'net'))-1,netlist_nodes=len(nn),numbered_pad_instances=sum(graph(e).values()),logical_pins=len(pd),unnamed_or_NC=len(pd)-len(nn),old_segments=len(many(b,'segment')),segments=len(many(e,'segment')),vias=len(many(e,'via')),paste_only=ratio,graph_SHA256=sha(enc(sorted(graph(e).items()))),stackup_explicit=bool(many(many(e,'setup')[0],'stackup')),reports=reports,non_numeric_ref_suffix=bad,annotation='CLI warning persists. Reference identities kept, no renumbering or production acceptance.')
 print(pre,len(f),len(sym),len(nn),len(pd),ratio,reports['post'])
if __name__=='__main__':
 delta=obj('ECAD_DELTA.json');readback=obj('checks/pcbnew.json')
 lib={x[1]:x for x in many(load(D/'ecad/symbols/HALO_IC01.kicad_sym'),'symbol')}
 parts={};frames={};stats={}
 for i in range(1,4):check(i,parts,frames,stats)
 assert len(parts)==338 and len(lib)==336
 dump('NATIVE.json',dict(version=version,statistics=stats,parts=parts,mechanical=frames))
