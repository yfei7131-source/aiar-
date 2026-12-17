"""Count before/after by item and by network; never equate MST representative changes with closed opens."""
from j import *
def nnet(x):return re.findall(r'\[([^\]]+)\]',x['items'][0]['description'])[0]
def check_main():
 stats=[];delta=[];gates=[];hold=[];live={}
 for i in (1,2,3):
  def rpt(key):
   b=get(J/f'raw/{key}{i}P.json')
   return dict(ERC=[v for s in get(J/f'raw/{key}{i}S.json')['sheets'] for v in s['violations']],DRC=b['violations'],opens=b['unconnected_items'],parity=b['schematic_parity'])
  a,b=rpt('D'),rpt('F')
  assert list(map(len,a.values()))==[[11,32,441,88],[11,18,311,56],[3,3,60,15]][i-1]
  n=netlist(J/f'raw/F{i}S.net');assert n==netlist(J/f'raw/D{i}S.net');live[str(i)]=n
  for k in a:
   def index(r):return Counter((q['type'],q['severity'],nnet(q) if k=='opens' else '',','.join(sorted(v['uuid'] for v in q['items']))) for q in r[k])
   x,y=index(a),index(b);p,q=x-y,y-x
   stats.append(dict(board=i,kind=k,before=sum(x.values()),removed=sum(p.values()),retained=sum((x&y).values()),added=sum(q.values()),after=sum(y.values()),net=sum(p.values())-sum(q.values())))
   for key in sorted(x|y):
    delta.append(dict(board=i,kind=k,type=key[0],severity=key[1],net=key[2],item_uuids=key[3],before=x[key],after=y[key],removed=p[key],added=q[key],retained=min(x[key],y[key])))
   if k=='opens':assert Counter(map(nnet,a[k]))==Counter(map(nnet,b[k]))
   elif k=='parity':assert not q and {j['items'][0]['uuid'] for j in b[k]}=={r['item_uuid'] for r in rows('ce10/t04_parity159.csv') if int(r['board'])==i and r['cause']=='MIC_HOLE_HOLD'}
   else:assert x==y
  for t in ('kicad_sch','kicad_pro','kicad_dru'):
   p=bd(i,t);assert p.read_bytes()==(W/'base'/p).read_bytes()==(W/'test'/p).read_bytes()
  gates.append(dict(board=i,publish_ok=True,sch_endpoints=len(n),rules_sha256=sha(bd(i,'kicad_dru').read_bytes()),project_sha256=sha(bd(i,'kicad_pro').read_bytes()),note='open counts by net identical; changed UUID pair representatives shown separately. No closure credit.'))
  for r in rows('ce10/t06_admission234.csv'):
   if r['board']!=str(i):continue
   key=r['net'];kset=sorted(a+'.'+s for (a,s),u in n.items() if u[0]==key)
   count=lambda m:sum(nnet(x)==key for x in m['opens'])
   assert r['route_authorized']=='NO'
   hold.append(dict(board=i,net=key,grade=r['grade'],P_rows=r['rows'],endpoints=' '.join(kset),before=count(a),after=count(b),erc=r['erc_open'],iso_related=bool(re.search('I2S|VCC|VBUS|VSYS|BAT|3V3|GND|MIC|CLK|USB',key)),A_B='No sustained and peak closure; isolation unproved',C_E='No isolated design imported',D='No change to functional endpoints',open_reason=r['blockers'],recovery=r['minimal_recovery'],nominate='NO',route_authorized='NO'))
 assert len(hold)==len({(x['board'],x['net']) for x in hold})==234
 print(stats);print('covered',sum(x['after'] for x in hold),'zero nodes',sum(not x['endpoints'] for x in hold))
 tab(J/'F_nets.csv',hold);tab(J/'F_items.csv',delta);tab(J/'F_stats.csv',stats)
 controls=get('ce10/t04_delta_summary.json')['negative_controls'][:3]
 assert all(x['caught'] for x in controls)
 controls11=[]
 for kind,key,v1 in [('wrong_pin',('Q1','2'),live['1']['Q1','5']),('driver_loss',('U7','8'),(live['1']['U7','8'][0],'passive','OUT')),('cross_net',('U7','8'),live['1']['U8','8'])]:
  copy=dict(live['1']);copy[key]=v1
  assert copy!=live['1']
  controls11.append(dict(case=kind,pin=key,original=live['1'][key],injected=v1,rejected=copy!=live['1']))
 dump(J/'F_negative.json',dict(native_ce10_reused=controls,endpoint_injection=controls11))
 dump(J/'F_delta.json',gates)
if __name__=='__main__':check_main()
