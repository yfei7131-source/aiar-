"""One live PCB union, native-to-target fit audit. No replacement or sourcing authority."""
from bind import checked
from base3 import *
sys.path.append('ce2')
from fitcheck import contacts,stroke
from space import sweep
def supply():
 check()
 p=checked()['physical'];u={e['uid']:e for e in rows('ce2/UID.csv')};ledger={e['uid']:e for e in rows('ce2/BOM.csv')}
 assert len(u)==383 and set(u)==p.keys()|ledger.keys() and len(ledger)==367
 changes=obj('ce3/placement.json');trial=[];space=[];outp=[];erc=[];drc=[]
 small=load(next((D/'ecad').rglob('PASSIVE_0402_1005M_IPC.kicad_mod')))+[['at','0','0']]
 assert rect(small)==(-.82,-.36,.82,.36)
 # Supplier DS30259 p4 land trial. Pin numbering follows the existing local library. No production selection.
 land='''(footprint "SOT523_DS30259_trial" (version 20240108) (generator "EA03") (layer "F.Cu")
 (descr "EA03 only. DS30259 rev 17-2 p4 | orientation, paste and final courtyard held. NOT FOR FAB")
 (attr smd exclude_from_pos_files exclude_from_bom)
 (fp_rect (start -0.85 -0.425) (end 0.85 0.425) (stroke (width 0.05) (type default)) (fill none) (layer "F.Fab"))
 (fp_rect (start -0.95 -1.0) (end 0.95 1.0) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
'''
 for pin,x,y in [(1,-.5,-.645),(2,.5,-.645),(3,0,.645)]:
  land+=f' (pad "{pin}" smd rect (at {x} {y}) (size 0.4 0.51) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
 land+=')\n'
 emit('Section.pretty/SOT523_DS30259_trial.kicad_mod',land)
 diode=parse(land)+[['at','0','0']]
 assert len(many(diode,'pad'))==3 and rect(diode)==(-.95,-1,.95,1)
 active={};typ=Counter()
 for i in (1,2,3):
  prefix=f'PCB{i}:';b=load(board(i));f=mapf(b);fn,boxes,radius,side=contacts(b)
  for r,x in f.items():
   k=prefix+r;active[k]=x
   if k not in p:raise AssertionError(k)
   assert p[k]['pcb_uuid']==v(x,'uuid')
   s=u[k]
   if s['state']=='EXCHANGE_PARAMETER_DELTA' and '0402:' in s['pkg_target']:g=small
   elif r.startswith('D_SUP_'):g=diode
   else:continue
   x0,y0=pos(x,'at')[:2];cl=stroke(g)*.5
   for deg in [0,90]:
    a,c=rect(g)[2:];a,c=(a,c)if not deg else (c,a)
    bb=(x0-a,y0-c,x0+a,y0+c)
    near=sorted((round(gap(bb,box)-radius[j]-cl,6),j) for j,box in boxes.items() if j!=r and side[j]==side[r])
    trial.append(dict(uid=k,angle=deg,screen_body=g[1],clearance_mm=near[0][0],offenders=[n for d,n in near if d<.05],can_clear_neighbors=near[0][0]>=.05,applied=False))
   typ[g[1]]+=1
  W,H=[None,(42,7.8),(30,7.4),(0,0)][i]
  if i<3:
   for face in ['F.Cu','B.Cu']:
    obs=[(z,(radius[n]+.02+.05)/math.sqrt(2)) for n,z in boxes.items() if side[n]==face]
    for height,width in [(2.1,2.56),(2.56,2.1),(.72,1.64),(1.64,.72),(1.30,2.20),(2.20,1.30)]:
     space.append(dict(i=i,face=face,height=height,width=width,optimistic_site=sweep(width,height,W,H,obs)))
  a=obj(f'ce3/eco{i}.json' if i<3 else 'ce2/ki/final3.json')
  st=obj(f'ce3/erc{i}.json'if i<3 else 'ce2/ki/erc3.json')
  drc.append(dict(pcb=i,track_segments=len(many(b,'segment')),vias=len(many(b,'via')),errors=[r['type']for r in a['violations']if r['severity']=='error'],warnings=Counter(r['type']for r in a['violations']if r['severity']=='warning'),unconnected=len(a['unconnected_items']),parity=len(a['schematic_parity']),courtyard=fn()))
  for sh in st['sheets']:
   for v0 in sh['violations']:
    if v0['severity']!='error':continue
    z=v0['items'][0];r,n=re.search(r'Symbol (\S+) Pin (\S+)',z['description']).groups();uid=prefix+r
    net=p[uid]['nets'][n];role='External power entry or transfer' if net.startswith(('VSYS','VBUS','GND','3V3'))else 'isolated pack return and sense'if net.startswith(('BQ_','BAT_'))else 'diode-fed local rail'
    links=[k+'.'+q for k,o in p.items() if k.startswith(prefix) for q,nn in o['nets'].items() if nn==net and o['pins'].get(q,['',''])[1]=='power_out']
    erc.append(dict(uid=uid,pin=n,net=net,diagnostic=v0['type'],drivers=links,review=role,action='verify real energy source, off state and connector boundaries. No flag or severity change.'))
 for k,s in u.items():
  native=p.get(k,{});h=ledger.get(k,{})
  assert (k in active)==(s['state']!='ABSENT_IN_NATIVE')
  assert (k in ledger)==(s['state']!='LEGACY_KEEP')
  x=active.get(k)
  if x:assert native['value']==s['native_value'] and x[1]==s['native_land']
  m0=h.get('ledger_exact_MPN','EXCLUDED');mp=native.get('pcb_MPN','ABSENT')
  qty=int(k in ledger and s['state']!='BOARD_FEATURE')
  outp.append(dict(version=version,uid=k,native_present=int(x is not None),present_SMT=int(bool(x)and s['state']!='BOARD_FEATURE'),native_value=native.get('value','ABSENT'),pcb_MPN=mp,sch_MPN=native.get('sch_MPN','ABSENT'),native_land=s['native_land'],origin_xy_deg=pos(x,'at')if x else [],side=v(x,'layer') if x else '-',sch_uuid=native.get('sch_uuid','-'),pcb_uuid=native.get('pcb_uuid','-'),OD_qty_SMT=qty,OD_intent=s['od_target'],OD_ledger_MPN=m0,OD_land=s['pkg_target'],state=s['state'],same_text_exact_only=(mp==m0 and m0 not in [U,'-', 'EXCLUDED']),hold=s['action'],PO_qty=U,tax_ship_cash_CNY=U,release=False))
 assert len(trial)==40 and len(erc)==21
 tab('BOM.csv',outp);tab('fit.csv',trial);tab('drivers.csv',erc)
 assert sum(r['track_segments']for r in drc)==98 and sum(r['unconnected']for r in drc)==812
 miss=Counter(t['uid'] for t in trial if t['can_clear_neighbors'])
 cfg=dict(version=version,by_board=drc,ERC=len(erc),target_state=Counter(r['state'] for r in outp),ledger_unknown=sum(r['OD_ledger_MPN']==U for r in outp),native_unknown=sum(r['pcb_MPN']==U for r in outp),same_mpn_text_only=sum(r['same_text_exact_only'] for r in outp),OD_SMT=sum(r['OD_qty_SMT']for r in outp),native_SMT=sum(r['present_SMT']for r in outp),fixed_centers_two_axis=dict(considered=typ,clears_at_least_once=miss),extra_one_only=space,limits='Optimistic fixed obstacles. Null excludes a rectangular site under CE02 relaxed swept clearances. A witness is not a usable component site. No height, mask, drill or escape implied. SOT523 vendor 0.4x0.51 pitch pair 1.00 and row separation 1.29 vs actual 0.28x0.34 separation 1.20. Body max 1.70x1.75 extends beyond existing courtyard 1.64 square. Test 1.90x2.00 envelope not a rule. Three back SOT523 instances and one back J_BAT_LB have same local Y as front library. Linked D_SUP_RR, LR and J_BAT_LB may not be mirrored in place. Confirm footprint, pad 1 and mate before ECO. No forced library refresh.',physical=obj('ce2/DFM.json')['stack'],plating=obj('ce2/DFM.json')['ordinary_through'],risk=obj('ce2/DFM.json')['u1'])
 assert cfg['ledger_unknown']==217
 record('DFM.json',cfg)
 costs=dict(currency='CNY',fixed_once={'consumables':240,'reserve':150},historical_model_only=2636.89,real_quotes=0,actual_cash=U,terms='sum over released groups ceil(max(MOQ, units_per_kit*kit_count)/increment)*increment*price_incl_tax + net shipping once per shipment + PCB, tooling, assembly, housing, tests + fixed_once. No identity pooling across conflicting MPN or alternatives. No costs assigned to unapproved studies.',model_sensitivity=[])
 for cap in [2000,1500]:
  rem=cap-390
  for nonparts in [0,300,600]:
   costs['model_sensitivity'].append(dict(cap=cap,remaining_after_fixed=rem,illustrative_other_cost=nonparts,max_parts_cash=rem-nonparts,gap_to_old_model=round(2636.89-cap,2),required_savings_nonfixed_ratio=1-rem/(2636.89-390)))
 record('cost.json',costs)
 print(cfg['OD_SMT'],cfg['native_SMT'],cfg['same_mpn_text_only'],miss,len([x for x in space if x['width']*x['height']>5 and x['optimistic_site']]))
if __name__=='__main__':supply()

