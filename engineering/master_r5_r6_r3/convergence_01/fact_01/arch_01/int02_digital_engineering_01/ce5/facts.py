"""Reconcile actual exported netlists against revised symbols, boards, CAD and historical intent."""
from eco import *
sys.path.append('ce2')
from fitcheck import contacts
def collect():
 l={x[1]:x for x in many(load(lib),'symbol')}
 phys={};design=[];issues=[];domains=[];delta=[];changes=obj('ce5/ECO.json')
 for i in (1,2,3):
  x=str(i);prefix='PCB'+x+':';sch=load(board(i,'kicad_sch'));p=load(board(i));net=load(board(i,'net'))
  f=mapf(p);pp=pads(p);nn=netdict(net)
  assert nn=={k:m for k,m in pp.items() if m}
  sy={props(t)['Reference']:t for t in many(sch,'symbol')};ls={t[1]:t for t in many(['lib']+one(sch,'lib_symbols'),'symbol')}
  nc={v(t,'ref'):t for t in many(many(net,'components')[0],'comp')};assert nc.keys()==sy.keys()
  seen=set()
  for r,z in f.items():
   k=prefix+r;h=bom[k];m=copy.deepcopy(u[k]);assert h['pcb_uuid']==v(z,'uuid') and h['native_value']==props(z)['Value'] and h['native_land']==z[1]
   assert {pin:w for (ref,pin),w in pp.items() if ref==r}==m['nets']
   pn=props(z).get('MPN','UNKNOWN') or 'UNKNOWN'
   if r in sy:
    a=sy[r];lid=v(a,'lib_id')
    assert v(nc[r],'value')==props(a)['Value']==h['native_value']and h['sch_uuid']==v(a,'uuid')
    ps=pinsym(ls[lid]);assert ps==pinsym(l[lid.split(':')[1]])
    if k in roles:
     assert {j:list(q)for j,q in ps.items()}=={**m['pins'],**{j:q.split('/')for j,q in roles[k].items()}}
     m.update(pins=ps)
    else:assert enc(ps)==enc(m['pins'])
    if k in roles:assert props(a)['MPN']==pn==u[k]["value"];h['sch_MPN']=m['sch_MPN']=pn
    for j,q in ps.items():
     if q[1] in ('power_in','power_out'):
      domains.append(dict(uid=k,pin=j,name=q[0],type=q[1],net=m['nets'][j]))
   if k in newmpn or k in roles:
    delta.append(dict(uid=k,roles=roles.get(k,{}),MPN_now=pn,xyz_before=h['origin_xy_deg'],xyz_after=pos(z,'at'),same_all_nets=True,uuid_held=True))
   m['pcb_MPN']=pn;h.update(pcb_MPN=pn,origin_xy_deg=str(pos(z,'at')),same_text_exact_only=str(bool(pn!='UNKNOWN'and pn==h['OD_ledger_MPN'])))
   phys[k]=m
  d=obj('ce5/postdrc'+x+'.json');erc=obj('ce5/posterc'+x+'.json')
  before=obj('ce5/predrc'+x+'.json')
  stats=lambda f0:dict(count=Counter(y['type']for y in f0['violations']),drc=len(f0['violations']),unlinked=len(f0['unconnected_items']),parity=len(f0['schematic_parity']))
  prior={h['net']for h in rows('ce4/drivers.csv')if h['uid'].startswith(prefix)}
  for sheet in erc['sheets']:
   for y in sheet['violations']:
    assert y['type']=='power_pin_not_driven'
    r,j=re.search(r'Symbol (\S+) Pin (\w+)',y['items'][0]['description']).groups()
    n=phys[prefix+r]['nets'][j];seen.add(n)
    endpoints=[a+'.'+c for(a,c),z in nn.items() if z==n]
    detail=('Ground continuity across pack switching/USB and local returns' if n=='GND' else 'USB-C source role, upstream protection and off-state' if n=='VBUS_5V'else 'charger or cell across 330 ohm sense filter' if 'BQ_BAT'in n else 'floating pack negative behind low-side PCM' if 'BAT_'in n else 'D_SUP rectified bias, startup dependency and hold-up' if 'CMP'in n else 'protected branches to gauge C3, BAT-SRX integrated shunt to VSYS. Gauge not a driver' if 'SRC'in n else 'buck through L, no direct DC power output pin' if n=='3V3' else 'verify interboard VSYS/gauge, returns, loss of power')
    issues.append(dict(board=i,uid=prefix+r,pin=j,net=n,change='EA04_exposure' if (prefix+r,j)in [('PCB1:U6','C3'),('PCB2:U21','C3'),('PCB2:U27','5'),('PCB3:U37','1')] else 'prior',power_outputs=[w['uid'] for w in domains if w['net']==n and w['type']=='power_out'and w['uid'].startswith(prefix)],endpoints=endpoints,check=detail,state='OPEN'))
  assert seen>=prior
  design.append(dict(pcb=i,files={rel(board(i,r)):info(board(i,r).read_bytes())for r in ('kicad_sch','kicad_pcb','net')},symbols=len(sy),lands=len(f),endpoints=len(nn),local9_before=stats(before),local9_after=stats(d),erc_before=len(prior),erc_now=len(seen),gap_screen=contacts(p)[0](),six_or_four_layers=obj('ce4/copper.json')[x]['layers']))
  assert len(seen)==len([r for r in issues if r['board']==i])
 for k,r in bom.items():
  r.update(version=version,source=('ce5/sources.md' if k in roles or k in newmpn else 'ce4/FACT.json + ce2/UID.csv'),quote_validated='NO')
  assert bool(int(r['native_present']))==(k in phys)
 tab('BOM.csv',list(bom.values()));tab('pins.csv',domains);tab('drivers.csv',issues);tab('changes.csv',delta)
 record('FACT.json',dict(version=version,boards=design,physical=phys,assembly=info((D/'mechanical/HALO.FCStd').read_bytes())))
 old=obj('ce3/cost.json');fixed=sum(old['fixed_once'].values())
 status=Counter(t['state'] for t in bom.values())
 d0=obj('ce2/DFM.json')
 print('weight keys',d0.keys())
 cash=dict(version=version,rollup=status,ledger_unknown=sum(h['OD_ledger_MPN']=='UNKNOWN'for h in bom.values()),native_unknown=sum(x['pcb_MPN']=='UNKNOWN'for x in phys.values()),same_text=sum(h['same_text_exact_only']=='True' for h in bom.values()),real_quotes=0,fixed_allocation=old['fixed_once'],if_fixed_spent_remaining=[m-fixed for m in [2000,1500]],total_actual='UNKNOWN',QTY1_CNY_bounds=['390 only conditional on fixed allocation','UNKNOWN, no verified upper bound'],total_formula=old['terms'],prior_cost_is_not_a_quote=old['historical_model_only'],mass=dict(actual_g='UNKNOWN',old_model=39.1037,if_optics_additive_g=[45.1037,47.1037],max_nonoptical_8g=[42,'<32'],physical_basis='ce2/DFM.json. Optical overlap not established. Need weighed assemblies or densities, validated stack and component masses.'),thermal='At 35C, 4 x 5.25V to 3V at trial 8.5mA = 76.5mW ignoring IQ. Coupled one-node bound 78.43 K/W before other heat. Does not demonstrate G26.',scope='No pooling, no selection change. Only current design in BOM, new studies excluded. Cell SOA and UL charging envelopes unknown.')
 record('cost.json',cash);print(status,cash['native_unknown'],cash['ledger_unknown'],cash['same_text']);print([(h['pcb'],h['symbols'],h['erc_now'],h['local9_after']['drc']) for h in design])
if __name__=='__main__':collect()
