"""Coupled clearance adjustment of floating footprints only, from EA03 input P. No copper edits."""
from base3 import *
sys.path.append('ce2')
from fitcheck import contacts
from layout import angle
plan={1:{'R_INPT_RB':(-.015,0),'R_VM_RR':(.015,0),'C_U19_VDD':(0,.015),'R_CSA_RR':(0,.02)},2:{'C5':(0,-.04),'U26':(0,.04),'C_INMB_LR':(0,.03),'R_ISET_LB':(0,.03),'C_BOOT_LR':(-.02,0)}}
def edit(i,src):
 e=parse(src);f=mapf(e);a,b,c,d=contacts(e);before=a();done={}
 prior=obj('ce2/ki/pcbnew.json')[str(i)]
 connected=set(itertools.chain(*prior['groups']))
 def patch(s):
  g=parse(s);r=props(g)['Reference']
  if r not in plan[i]:return s
  uid=f'PCB{i}:'+r
  assert not v(g,'locked') and uid not in obj('checks/assembly.json')['CAD'] and uid not in obj('FACT_COST.json')['identity_quarantine']
  assert all(v(p,'uuid') not in connected for p in many(g,'pad'))
  dx,dy=plan[i][r];x,y,t=(pos(g,'at')+[0])[:3]
  w=angle(s,x+dx,y+dy,t);new=rect(parse(w));W,H=[None,(42,7.8),(30,7.4)][i]
  assert min(*new[:2],W-new[2],H-new[3])>=.299999
  for q in many(e,'segment'):
   m,n=pos(q,'start'),pos(q,'end')
   if d[r]==v(q,'layer'):assert gap(new,(*map(min,m,n),*map(max,m,n)))>=.25
  done[r]=dict(before=pos(g,'at'),after=pos(parse(w),'at'),delta=[dx,dy],uuid=v(g,'uuid'))
  return w
 new=blocks(src,'footprint',patch)
 ne=parse(new);a2,b2,c2,d2=contacts(ne);after=a2()
 assert done.keys()==plan[i].keys() and c2==c and d==d2 and set(map(tuple,after))<set(map(tuple,before))
 for k in ['setup','segment','via','zone','net','gr_line','gr_arc','gr_rect']:assert many(e,k)==many(ne,k)
 def dist(x,y):return round(gap(b2[x],b2[y])-c[x]-c[y],6)
 neighbors={x:sorted([(dist(x,y),y)for y in b2 if y!=x and d[y]==d[x]])[:3] for x in done}
 assert min(z[0][0] for z in neighbors.values())>=.05
 if i==1:assert dist('J_FPC_R1','J_FPC_R2')>=.06
 return new,dict(moves=done,before=before,after=after,nearest_mm=neighbors)
def apply(tag='eco'):
 check();outp={};inputs=obj('ce3/T0.json')['inputs'];changes={}
 for i in [1,2]:
  path=board(i);src=path.read_bytes();assert inputs[rel(path)]==info(src)
  w,dt=edit(i,src.decode());changes[i]=w;outp[str(i)]=dict(**dt,current=info(w.encode()));print(i,dt['after'])
 for i in [1,2]:
  path=board(i);out(rel(path),changes[i]);n=f'ce3/{tag}{i}.json'
  native(tag+str(i),linux('kicad-cli','pcb','drc','--format','json','--severity-all','--schematic-parity','--all-track-errors','--exit-code-violations','-o',n,rel(path)),ok=(0,5))
  a=obj(n);last=obj(f'ce2/ki/final{i}.json')
  def stat(q):return Counter((x['severity'],x['type'])for x in q['violations']),len(q['unconnected_items']),len(q['schematic_parity'])
  print(i,stat(a),stat(a)==stat(last))
  outp[str(i)]['drc_vs_ce2_aggregate_unchanged']=stat(a)==stat(last)
 record('placement.json',outp)
if __name__=='__main__':apply()

